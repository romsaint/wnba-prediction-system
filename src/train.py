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
        
        logger.info(f"Prepared data: X={X.shape}, y={y.shape}")
        logger.info(f"Features: {len(self.feature_names)}")
        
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
    def train_models(self, X: pd.DataFrame, y: pd.Series, 
                    best_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Обучение моделей"""
        logger.info("Training models")
        
        if best_params is None:
            # Используем параметры по умолчанию
            best_params = {
                'lightgbm': self.lgb_params,
                'xgboost': self.xgb_params,
                'logistic_regression': self.lr_params
            }
        
        # Создаем модели с лучшими параметрами
        lgb_model = lgb.LGBMClassifier(
            **best_params['lightgbm'],
            random_state=self.random_seed,
            verbose=-1
        )
        
        xgb_model = xgb.XGBClassifier(
            **best_params['xgboost'],
            random_state=self.random_seed
        )
        
        lr_model = LogisticRegression(
            **best_params['logistic_regression'],
            random_state=self.random_seed
        )
        
        # Обучаем модели
        logger.info("Training LightGBM...")
        lgb_model.fit(X, y)
        
        logger.info("Training XGBoost...")
        xgb_model.fit(X, y)
        
        logger.info("Training Logistic Regression...")
        lr_model.fit(X, y)
        
        # Создаем ensemble
        logger.info("Creating ensemble...")
        ensemble = VotingClassifier(
            estimators=[
                ('lightgbm', lgb_model),
                ('xgboost', xgb_model),
                ('logistic_regression', lr_model)
            ],
            voting='soft'
        )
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
        
        logger.info("Models trained successfully")
        return self.models
    
    @log_execution_time
    def calibrate_probabilities(self, X: pd.DataFrame, y: pd.Series) -> None:
        """Калибровка вероятностей"""
        logger.info("Calibrating probabilities")
        
        # Калибруем ensemble модель
        if 'ensemble' in self.models:
            calibrated_ensemble = CalibratedClassifierCV(
                self.models['ensemble'],
                cv=3,
                method='isotonic'
            )
            calibrated_ensemble.fit(X, y)
            self.models['calibrated_ensemble'] = calibrated_ensemble
            
            logger.info("Probabilities calibrated successfully")
    
    @log_execution_time
    def evaluate_models(self, X: pd.DataFrame, y: pd.Series) -> Dict[str, Dict[str, float]]:
        """Оценка моделей"""
        logger.info("Evaluating models")
        
        results = {}
        
        for name, model in self.models.items():
            try:
                # Предсказания
                if hasattr(model, 'predict_proba'):
                    y_pred_proba = model.predict_proba(X)[:, 1]
                    y_pred = (y_pred_proba > 0.5).astype(int)
                else:
                    y_pred = model.predict(X)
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
