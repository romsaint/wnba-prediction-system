"""
Модуль для обучения моделей WNBA
"""

import logging
import pickle
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import pandas as pd
import numpy as np
from datetime import datetime
import joblib

# ML libraries
import lightgbm as lgb
import xgboost as xgb
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import VotingClassifier
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import log_loss, roc_auc_score, accuracy_score
from sklearn.calibration import CalibratedClassifierCV

# Optuna for hyperparameter optimization
import optuna

from utils import (
    log_execution_time, set_random_seed, ensure_dir, save_json, load_json,
    get_env
)

logger = logging.getLogger(__name__)

class ProbabilityConstrainedClassifier:
    """Wrapper для ограничения вероятностей модели"""
    def __init__(self, base_model, min_prob=0.05, max_prob=0.95):
        self.base_model = base_model
        self.min_prob = min_prob
        self.max_prob = max_prob
    
    def predict_proba(self, X):
        proba = self.base_model.predict_proba(X)
        
        # Применяем ограничения на вероятности
        proba[:, 1] = np.clip(proba[:, 1], self.min_prob, self.max_prob)
        proba[:, 0] = 1 - proba[:, 1]
        
        # Дополнительная проверка и сглаживание
        extreme_mask = (proba[:, 1] == self.min_prob) | (proba[:, 1] == self.max_prob)
        if extreme_mask.any():
            logger.info(f"Found {extreme_mask.sum()} extreme probabilities, applying additional smoothing...")
            
            # Для экстремальных значений добавляем небольшой шум для разнообразия
            noise = np.random.normal(0, 0.01, size=extreme_mask.sum())
            proba[extreme_mask, 1] = np.clip(
                proba[extreme_mask, 1] + noise,
                self.min_prob + 0.01,  # Минимальное значение + небольшой отступ
                self.max_prob - 0.01   # Максимальное значение - небольшой отступ
            )
            proba[extreme_mask, 0] = 1 - proba[extreme_mask, 1]
        
        return proba
    
    def predict(self, X):
        proba = self.predict_proba(X)
        return (proba[:, 1] > 0.5).astype(int)

class WNBAModelTrainer:
    """Класс для обучения моделей WNBA"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        
        # Параметры обучения
        self.random_seed = self.config.get("RANDOM_SEED", 42)
        self.test_size = self.config.get("TEST_SIZE", 0.2)
        self.cv_folds = self.config.get("CV_FOLDS", 5)
        self.n_trials = self.config.get("N_TRIALS", 100)
        
        # Параметры моделей
        self.lgb_params = self.config.get("LGB_PARAMS", {})
        self.xgb_params = self.config.get("XGB_PARAMS", {})
        self.lr_params = self.config.get("LR_PARAMS", {})
        
        # Устанавливаем seed
        set_random_seed(self.random_seed)
        
        # Модели
        self.models = {}
        self.feature_names = []
        self.scaler = None
        
        # Результаты
        self.cv_results = {}
        self.feature_importance = {}
    
    @log_execution_time
    def prepare_data(self, features_df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series]:
        """Подготовка данных для обучения"""
        logger.info("Preparing data for training")
        
        # Убираем target переменную
        if 'home_win' not in features_df.columns:
            raise ValueError("Target variable 'home_win' not found in features")
        
        X = features_df.drop(['home_win'], axis=1)
        y = features_df['home_win']
        
        # Сохраняем названия признаков
        self.feature_names = list(X.columns)
        
        # Проверяем что все признаки числовые
        non_numeric = X.select_dtypes(exclude=[np.number]).columns
        if len(non_numeric) > 0:
            logger.warning(f"Non-numeric columns found: {non_numeric}")
            X = X.select_dtypes(include=[np.number])
            self.feature_names = list(X.columns)
        
        # Сортируем по дате (если есть)
        if 'date' in X.columns:
            X = X.sort_values('date')
            y = y[X.index]
            X = X.drop(['date'], axis=1)
            self.feature_names.remove('date')
        
        # Обрабатываем NaN значения
        logger.info("Handling NaN values...")
        nan_counts = X.isna().sum()
        if nan_counts.sum() > 0:
            logger.warning(f"Found NaN values in features: {nan_counts[nan_counts > 0].to_dict()}")
            
            # Заполняем NaN медианами
            X = X.fillna(X.median())
            logger.info("Filled NaN values with column medians")
        
        # Проверяем на бесконечные значения
        inf_counts = np.isinf(X.select_dtypes(include=[np.number])).sum()
        if inf_counts.sum() > 0:
            logger.warning(f"Found infinite values in features: {inf_counts[inf_counts > 0].to_dict()}")
            
            # Заменяем бесконечные значения на большие числа
            X = X.replace([np.inf, -np.inf], np.nan)
            X = X.fillna(X.median())
            logger.info("Replaced infinite values with column medians")
        
        # Проверяем на константные признаки
        constant_features = []
        for col in X.columns:
            if X[col].nunique() <= 1:
                constant_features.append(col)
        
        if constant_features:
            logger.warning(f"Found constant features: {constant_features}")
            X = X.drop(columns=constant_features)
            self.feature_names = [f for f in self.feature_names if f not in constant_features]
        
        # Финальная проверка
        if X.isna().sum().sum() > 0:
            raise ValueError("Still have NaN values after cleaning")
        
        if np.isinf(X.select_dtypes(include=[np.number])).sum().sum() > 0:
            raise ValueError("Still have infinite values after cleaning")
        
        logger.info(f"Prepared data: X={X.shape}, y={y.shape}")
        logger.info(f"Features: {len(self.feature_names)}")
        logger.info(f"Target distribution: {y.value_counts().to_dict()}")
        
        return X, y
    
    @log_execution_time
    def optimize_hyperparameters(self, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """Оптимизация гиперпараметров с помощью Optuna"""
        logger.info("Optimizing hyperparameters with Optuna")
        
        # Time series cross-validation
        tscv = TimeSeriesSplit(n_splits=self.cv_folds)
        
        def objective(trial):
            # LightGBM параметры
            lgb_params = {
                'objective': 'binary',
                'metric': 'binary_logloss',
                'boosting_type': 'gbdt',
                'num_leaves': trial.suggest_int('num_leaves', 20, 300),
                'learning_rate': trial.suggest_float('learning_rate', 0.01, 0.3),
                'feature_fraction': trial.suggest_float('feature_fraction', 0.4, 1.0),
                'bagging_fraction': trial.suggest_float('bagging_fraction', 0.4, 1.0),
                'bagging_freq': trial.suggest_int('bagging_freq', 1, 7),
                'min_child_samples': trial.suggest_int('min_child_samples', 5, 100),
                'reg_alpha': trial.suggest_float('reg_alpha', 1e-8, 10.0, log=True),
                'reg_lambda': trial.suggest_float('reg_lambda', 1e-8, 10.0, log=True),
                'random_state': self.random_seed,
                'verbose': -1
            }
            
            # XGBoost параметры
            xgb_params = {
                'objective': 'binary:logistic',
                'eval_metric': 'logloss',
                'max_depth': trial.suggest_int('max_depth', 3, 10),
                'learning_rate': trial.suggest_float('xgb_learning_rate', 0.01, 0.3),
                'subsample': trial.suggest_float('subsample', 0.6, 1.0),
                'colsample_bytree': trial.suggest_float('colsample_bytree', 0.6, 1.0),
                'min_child_weight': trial.suggest_int('min_child_weight', 1, 7),
                'reg_alpha': trial.suggest_float('xgb_reg_alpha', 1e-8, 10.0, log=True),
                'reg_lambda': trial.suggest_float('xgb_reg_lambda', 1e-8, 10.0, log=True),
                'random_state': self.random_seed
            }
            
            # Logistic Regression параметры
            lr_params = {
                'C': trial.suggest_float('lr_C', 1e-4, 1e4, log=True),
                'max_iter': 1000,
                'random_state': self.random_seed
            }
            
            # Создаем модели
            lgb_model = lgb.LGBMClassifier(**lgb_params)
            xgb_model = xgb.XGBClassifier(**xgb_params)
            lr_model = LogisticRegression(**lr_params)
            
            # Ensemble
            ensemble = VotingClassifier(
                estimators=[
                    ('lgb', lgb_model),
                    ('xgb', xgb_model),
                    ('lr', lr_model)
                ],
                voting='soft'
            )
            
            # Cross-validation
            scores = []
            for train_idx, val_idx in tscv.split(X):
                X_train, X_val = X.iloc[train_idx], X.iloc[val_idx]
                y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]
                
                ensemble.fit(X_train, y_train)
                y_pred_proba = ensemble.predict_proba(X_val)[:, 1]
                
                # Используем log loss как метрику оптимизации
                score = log_loss(y_val, y_pred_proba)
                scores.append(score)
            
            return np.mean(scores)
        
        # Создаем study
        study = optuna.create_study(
            direction='minimize',
            sampler=optuna.samplers.TPESampler(seed=self.random_seed)
        )
        
        # Запускаем оптимизацию
        study.optimize(objective, n_trials=self.n_trials)
        
        # Получаем лучшие параметры
        best_params = study.best_params
        
        # Разделяем параметры по моделям
        lgb_best = {k: v for k, v in best_params.items() if not k.startswith(('xgb_', 'lr_'))}
        xgb_best = {k.replace('xgb_', ''): v for k, v in best_params.items() if k.startswith('xgb_')}
        lr_best = {k.replace('lr_', ''): v for k, v in best_params.items() if k.startswith('lr_')}
        
        best_params_dict = {
            'lightgbm': lgb_best,
            'xgboost': xgb_best,
            'logistic_regression': lr_best,
            'best_score': study.best_value
        }
        
        logger.info(f"Best CV score: {study.best_value:.4f}")
        logger.info(f"Best parameters: {best_params_dict}")
        
        return best_params_dict
    
    @log_execution_time
    def train_models(self, X: pd.DataFrame, y: pd.Series, best_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Обучение моделей"""
        logger.info("Training models")
        
        # Проверяем на data leakage
        logger.info("Checking for potential data leakage...")
        
        # Проверяем корреляцию признаков с target
        correlations = []
        for col in X.columns:
            corr = abs(X[col].corr(y))
            if corr > 0.95:  # Подозрительно высокая корреляция
                correlations.append((col, corr))
        
        if correlations:
            logger.warning(f"High correlations with target found: {correlations[:5]}")  # Показываем только первые 5
            
            # Удаляем признаки с data leakage
            leakage_features = [col for col, corr in correlations if corr > 0.95]
            logger.warning(f"Removing features with data leakage: {leakage_features}")
            X = X.drop(columns=leakage_features)
            self.feature_names = [f for f in self.feature_names if f not in leakage_features]
        
        # Проверяем на perfect separation
        if len(y.unique()) == 2:
            for col in X.columns:
                if X[col].dtype in ['int64', 'float64']:
                    # Проверяем, можно ли идеально разделить классы по этому признаку
                    unique_vals = sorted(X[col].unique())
                    if len(unique_vals) == 2:
                        # Бинарный признак
                        mask_0 = (X[col] == unique_vals[0]) & (y == 0)
                        mask_1 = (X[col] == unique_vals[1]) & (y == 1)
                        if mask_0.all() or mask_1.all():
                            logger.warning(f"Perfect separation possible with feature: {col}")
        
        # Разделяем на train/validation для ранней остановки
        tscv = TimeSeriesSplit(n_splits=3)
        train_idx, val_idx = list(tscv.split(X))[-1]
        X_train, X_val = X.iloc[train_idx], X.iloc[val_idx]
        y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]
        
        logger.info(f"Train set: {len(X_train)}, Validation set: {len(X_val)}")
        logger.info(f"Train target distribution: {y_train.value_counts().to_dict()}")
        logger.info(f"Val target distribution: {y_val.value_counts().to_dict()}")
        logger.info(f"Final feature count: {len(self.feature_names)}")
        
        # LightGBM
        logger.info("Training LightGBM...")
        lgb_params = {
            'n_estimators': 2000,
            'learning_rate': 0.01,
            'max_depth': 5,
            'subsample': 0.7,
            'colsample_bytree': 0.7,
            # Stronger regularization to reduce overfitting
            'reg_alpha': 0.5,
            'reg_lambda': 0.5,
            # Fewer leaves via num_leaves can reduce complexity as well
            'num_leaves': 15,
            # Control minimum samples in leaves (alias of min_data_in_leaf)
            'min_child_samples': 30,
            'random_state': self.random_seed,
            'verbose': -1
        }
        if best_params and 'lightgbm' in best_params:
            lgb_params.update(best_params['lightgbm'])
        
        lgb_model = lgb.LGBMClassifier(**lgb_params)
        # Используем современный API для LightGBM
        try:
            lgb_model.fit(X_train, y_train, eval_set=[(X_val, y_val)], 
                         eval_metric='logloss', callbacks=[lgb.early_stopping(stopping_rounds=50, verbose=False)])
        except Exception:
            # Fallback без early stopping
            lgb_model.fit(X_train, y_train)
        
        y_pred_proba = lgb_model.predict_proba(X_val)[:, 1]
        lgb_logloss = log_loss(y_val, y_pred_proba)
        lgb_auc = roc_auc_score(y_val, y_pred_proba)
        logger.info(f"LightGBM - Log Loss: {lgb_logloss:.4f}, AUC: {lgb_auc:.4f}")
        
        # Проверяем на overfitting
        if lgb_auc > 0.99:
            logger.warning("⚠️ LightGBM shows suspiciously high AUC (>0.99) - possible overfitting or data leakage")
        
        # XGBoost
        logger.info("Training XGBoost...")
        xgb_params = {
            'n_estimators': 2000,
            'learning_rate': 0.01,
            'max_depth': 5,
            'subsample': 0.7,
            'colsample_bytree': 0.7,
            # Stronger regularization to reduce overfitting
            'reg_alpha': 0.5,
            'reg_lambda': 0.5,
            # Minimum sum of instance weight needed in a child
            'min_child_weight': 10,
            'random_state': self.random_seed,
            'eval_metric': 'logloss'
        }
        if best_params and 'xgboost' in best_params:
            xgb_params.update(best_params['xgboost'])
        
        xgb_model = xgb.XGBClassifier(**xgb_params)
        # Используем современный API для XGBoost
        try:
            xgb_model.fit(X_train, y_train, eval_set=[(X_val, y_val)], 
                         callbacks=[xgb.callback.EarlyStopping(rounds=50, save_best=True)], verbose=False)
        except Exception:
            # Fallback без early stopping
            xgb_model.fit(X_train, y_train)
        
        y_pred_proba = xgb_model.predict_proba(X_val)[:, 1]
        xgb_logloss = log_loss(y_val, y_pred_proba)
        xgb_auc = roc_auc_score(y_val, y_pred_proba)
        logger.info(f"XGBoost - Log Loss: {xgb_logloss:.4f}, AUC: {xgb_auc:.4f}")
        
        # Проверяем на overfitting
        if xgb_auc > 0.99:
            logger.warning("⚠️ XGBoost shows suspiciously high AUC (>0.99) - possible overfitting or data leakage")
        
        # Logistic Regression
        logger.info("Training Logistic Regression...")
        lr_model = LogisticRegression(
            C=1.0,
            max_iter=1000,
            random_state=self.random_seed,
            solver='liblinear'
        )
        lr_model.fit(X_train, y_train)
        y_pred_proba = lr_model.predict_proba(X_val)[:, 1]
        lr_logloss = log_loss(y_val, y_pred_proba)
        lr_auc = roc_auc_score(y_val, y_pred_proba)
        logger.info(f"Logistic Regression - Log Loss: {lr_logloss:.4f}, AUC: {lr_auc:.4f}")
        
        # Проверяем на overfitting
        if lr_auc > 0.99:
            logger.warning("⚠️ Logistic Regression shows suspiciously high AUC (>0.99) - possible overfitting or data leakage")
        
        # Ensemble
        ensemble = VotingClassifier(
            estimators=[
                ('lightgbm', lgb_model),
                ('xgboost', xgb_model),
                ('logistic_regression', lr_model)
            ],
            voting='soft'
        )
        ensemble.fit(X_train, y_train)
        y_pred_proba = ensemble.predict_proba(X_val)[:, 1]
        ensemble_logloss = log_loss(y_val, y_pred_proba)
        ensemble_auc = roc_auc_score(y_val, y_pred_proba)
        logger.info(f"Ensemble - Log Loss: {ensemble_logloss:.4f}, AUC: {ensemble_auc:.4f}")
        
        # Проверяем на overfitting
        if ensemble_auc > 0.99:
            logger.warning("⚠️ Ensemble shows suspiciously high AUC (>0.99) - possible overfitting or data leakage")
        
        # Обучаем на полных данных
        logger.info("Training on full dataset...")
        lgb_model.fit(X, y)
        xgb_model.fit(X, y)
        lr_model.fit(X, y)
        ensemble.fit(X, y)
        
        # Сохраняем модели
        self.models = {
            'lightgbm': lgb_model,
            'xgboost': xgb_model,
            'logistic_regression': lr_model,
            'ensemble': ensemble
        }
        
        # Получаем важность признаков
        self.feature_importance = {
            'lightgbm': dict(zip(self.feature_names, lgb_model.feature_importances_)),
            'xgboost': dict(zip(self.feature_names, xgb_model.feature_importances_)),
            'logistic_regression': dict(zip(self.feature_names, np.abs(lr_model.coef_[0])))
        }
        
        # ПРИНУДИТЕЛЬНАЯ КАЛИБРОВКА
        logger.info("Performing mandatory probability calibration...")
        self.calibrate_probabilities(X, y)
        
        logger.info("Models trained and calibrated successfully")
        return self.models
    
    @log_execution_time
    def calibrate_probabilities(self, X: pd.DataFrame, y: pd.Series) -> None:
        """Калибровка вероятностей"""
        logger.info("Calibrating probabilities")
        
        calibrated = False
        
        # Сначала пробуем калибровать ensemble
        if 'ensemble' in self.models:
            try:
                logger.info("Calibrating ensemble with isotonic regression...")
                calibrated_ensemble = CalibratedClassifierCV(
                    self.models['ensemble'],
                    cv=3,
                    method='isotonic'
                )
                calibrated_ensemble.fit(X, y)
                
                # Проверяем качество калибровки
                y_cal_proba = calibrated_ensemble.predict_proba(X)[:, 1]
                extreme_count = ((y_cal_proba < 0.05) | (y_cal_proba > 0.95)).sum()
                logger.info(f"Calibrated ensemble - extreme probabilities: {extreme_count}/{len(y)}")
                
                # ВСЕГДА применяем ограничения на вероятности для обеспечения реалистичности
                logger.info("Applying probability constraints (0.05-0.95) for realistic predictions...")
                
                constrained_model = ProbabilityConstrainedClassifier(
                    calibrated_ensemble, 
                    min_prob=0.05, 
                    max_prob=0.95
                )
                
                self.models['calibrated_ensemble'] = constrained_model
                logger.info("Applied probability constraints (0.05-0.95)")
                
                calibrated = True
                logger.info("Ensemble calibrated successfully")
                
            except Exception as e:
                logger.warning(f"Failed to calibrate ensemble: {e}")
        
        # Если ensemble не удалось калибровать, пробуем отдельные модели
        if not calibrated:
            logger.info("Trying individual model calibration...")
            
            for model_name in ['lightgbm', 'xgboost']:
                if model_name in self.models:
                    try:
                        logger.info(f"Calibrating {model_name}...")
                        calibrated_model = CalibratedClassifierCV(
                            self.models[model_name],
                            cv=3,
                            method='isotonic'
                        )
                        calibrated_model.fit(X, y)
                        
                        # Применяем ограничения
                        constrained_model = ProbabilityConstrainedClassifier(
                            calibrated_model, 
                            min_prob=0.05, 
                            max_prob=0.95
                        )
                        
                        self.models[f'calibrated_{model_name}'] = constrained_model
                        calibrated = True
                        logger.info(f"{model_name} calibrated with constraints")
                        break
                        
                    except Exception as e:
                        logger.warning(f"Failed to calibrate {model_name}: {e}")
        
        if calibrated:
            logger.info("Probabilities calibrated successfully")
        else:
            logger.warning("Failed to calibrate any models")
    
    @log_execution_time
    def evaluate_models(self, X: pd.DataFrame, y: pd.Series) -> Dict[str, Dict[str, float]]:
        """Оценка моделей"""
        logger.info("Evaluating models")
        
        # Используем очищенные данные для оценки
        X_clean = X.copy()
        
        # Применяем ту же очистку, что и при обучении
        # Убираем признаки с data leakage
        if hasattr(self, 'feature_names'):
            # Оставляем только те признаки, которые использовались при обучении
            missing_features = set(self.feature_names) - set(X_clean.columns)
            if missing_features:
                logger.warning(f"Missing features for evaluation: {missing_features}")
                # Добавляем недостающие признаки как 0
                for feature in missing_features:
                    X_clean[feature] = 0
            
            # Убираем лишние признаки
            extra_features = set(X_clean.columns) - set(self.feature_names)
            if extra_features:
                logger.warning(f"Extra features for evaluation: {extra_features}")
                X_clean = X_clean[self.feature_names]
        
        # Обрабатываем NaN значения
        if X_clean.isna().sum().sum() > 0:
            X_clean = X_clean.fillna(X_clean.median())
        
        results = {}
        
        for name, model in self.models.items():
            try:
                # Предсказания
                if hasattr(model, 'predict_proba'):
                    y_pred_proba = model.predict_proba(X_clean)[:, 1]
                    y_pred = (y_pred_proba > 0.5).astype(int)
                else:
                    y_pred = model.predict(X_clean)
                    y_pred_proba = None
                
                # Метрики
                metrics = {
                    'accuracy': accuracy_score(y, y_pred)
                }
                
                if y_pred_proba is not None:
                    metrics['log_loss'] = log_loss(y, y_pred_proba)
                    metrics['roc_auc'] = roc_auc_score(y, y_pred_proba)
                
                results[name] = metrics
                
            except Exception as e:
                logger.error(f"Failed to evaluate {name}: {e}")
                results[name] = {}
        
        self.cv_results = results
        logger.info("Models evaluated successfully")
        
        return results
    
    def save_models(self, models_dir: str = "models") -> None:
        """Сохранение моделей"""
        logger.info("Saving models")
        
        models_path = Path(models_dir)
        ensure_dir(models_path)
        
        # Сохраняем каждую модель
        for name, model in self.models.items():
            model_path = models_path / f"{name}.joblib"
            joblib.dump(model, model_path)
            logger.info(f"Saved {name} to {model_path}")
        
        # Сохраняем метаданные
        metadata = {
            'feature_names': self.feature_names,
            'feature_importance': self.feature_importance,
            'cv_results': self.cv_results,
            'config': self.config,
            'timestamp': datetime.now().isoformat()
        }
        
        metadata_path = models_path / "metadata.json"
        save_json(metadata, metadata_path)
        logger.info(f"Saved metadata to {metadata_path}")
    
    def load_models(self, models_dir: str = "models") -> None:
        """Загрузка моделей"""
        logger.info("Loading models")
        
        models_path = Path(models_dir)
        
        if not models_path.exists():
            raise FileNotFoundError(f"Models directory not found: {models_path}")
        
        # Загружаем модели
        self.models = {}
        for model_file in models_path.glob("*.joblib"):
            if model_file.stem != "metadata":
                model_name = model_file.stem
                self.models[model_name] = joblib.load(model_file)
                logger.info(f"Loaded {model_name} from {model_file}")
        
        # Загружаем метаданные
        metadata_path = models_path / "metadata.json"
        if metadata_path.exists():
            metadata = load_json(metadata_path)
            self.feature_names = metadata.get('feature_names', [])
            self.feature_importance = metadata.get('feature_importance', {})
            self.cv_results = metadata.get('cv_results', {})
            logger.info(f"Loaded metadata from {metadata_path}")

def main():
    """Основная функция CLI"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Train WNBA models")
    parser.add_argument("--input", required=True, help="Input features CSV file")
    parser.add_argument("--models-dir", default="models", help="Models output directory")
    parser.add_argument("--optimize", action="store_true", help="Run hyperparameter optimization")
    parser.add_argument("--n-trials", type=int, default=100, help="Number of Optuna trials")
    parser.add_argument("--cv-folds", type=int, default=5, help="Cross-validation folds")
    
    args = parser.parse_args()
    
    # Настраиваем логирование
    logging.basicConfig(level=logging.INFO)
    
    try:
        # Загружаем данные
        logger.info(f"Loading features from {args.input}")
        features_df = pd.read_csv(args.input)
        
        # Создаем trainer
        config = {
            "RANDOM_SEED": 42,
            "N_TRIALS": args.n_trials,
            "CV_FOLDS": args.cv_folds
        }
        
        trainer = WNBAModelTrainer(config)
        
        # Подготавливаем данные
        X, y = trainer.prepare_data(features_df)
        
        # Оптимизируем гиперпараметры если нужно
        best_params = None
        if args.optimize:
            best_params = trainer.optimize_hyperparameters(X, y)
        
        # Обучаем модели
        models = trainer.train_models(X, y, best_params)
        
        # Калибруем вероятности
        trainer.calibrate_probabilities(X, y)
        
        # Оцениваем модели
        results = trainer.evaluate_models(X, y)
        
        # Выводим результаты
        logger.info("Training Results:")
        for model_name, metrics in results.items():
            logger.info(f"{model_name}: {metrics}")
        
        # Сохраняем модели
        trainer.save_models(args.models_dir)
        
        logger.info("Training completed successfully")
        return 0
        
    except Exception as e:
        logger.error(f"Training failed: {e}")
        return 1

if __name__ == "__main__":
    exit(main())
