#!/usr/bin/env python3
"""
Ultimate WNBA Explain System
Полный explain прогон с реконструкцией фич, per-model вероятностями, 
SHAP анализом, sensitivity анализом и Kelly критерием
"""

import os
import sys
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any
import logging
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# ML Libraries
import xgboost as xgb
import lightgbm as lgb
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import TimeSeriesSplit, cross_val_score
from sklearn.metrics import accuracy_score, roc_auc_score, precision_score, recall_score
from sklearn.preprocessing import StandardScaler
from sklearn.isotonic import IsotonicRegression
import optuna

# SHAP for explainability
try:
    import shap
    SHAP_AVAILABLE = True
except ImportError:
    SHAP_AVAILABLE = False
    print("SHAP not available - install with: pip install shap")

# Add src to path
sys.path.append('src')

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/ultimate_explain.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

class UltimateExplainWNBASystem:
    """Ultimate WNBA Explain System с полным анализом"""
    
    def __init__(self):
        self.base_dir = Path(".")
        self.output_dir = self.base_dir / "predictions" / "explain"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Создаем поддиректории
        self.features_dir = self.output_dir / "features"
        self.models_dir = self.output_dir / "models"
        self.shap_dir = self.output_dir / "shap"
        self.sensitivity_dir = self.output_dir / "sensitivity"
        self.kelly_dir = self.output_dir / "kelly"
        self.reports_dir = self.output_dir / "reports"
        
        for dir_path in [self.features_dir, self.models_dir, self.shap_dir, 
                        self.sensitivity_dir, self.kelly_dir, self.reports_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)
        
        # Инициализируем компоненты
        self.feature_engineer = None
        self.models = {}
        self.scaler = StandardScaler()
        self.feature_names = []
        self.is_trained = False
        
        # Данные
        self.historical_data = None
        self.dataforbet_stats = {}
        self.external_apis = None
        
        # Результаты анализа
        self.feature_importance = {}
        self.shap_values = {}
        self.sensitivity_results = {}
        self.kelly_results = {}
        
        logger.info("Ultimate Explain WNBA System initialized")
    
    def load_data(self):
        """Загрузка всех данных"""
        logger.info("📊 Загрузка данных для explain системы...")
        
        try:
            # Импортируем компоненты
            from src.dataforbet_loader import DataForBetLoader
            from src.external_apis import ExternalAPIs
            
            # Загружаем исторические данные
            loader = DataForBetLoader()
            data = loader.load_all_data()
            
            if 'matches' in data and not data['matches'].empty:
                self.historical_data = data['matches']
                logger.info(f"✅ Загружено {len(self.historical_data)} исторических матчей")
            else:
                # Создаем синтетические данные для демонстрации
                logger.warning("Нет исторических данных, создаем синтетические...")
                self.historical_data = self._create_synthetic_data()
            
            # Загружаем team stats
            team_metrics = loader.compute_team_metrics()
            for _, row in team_metrics.iterrows():
                team = row['team']
                self.dataforbet_stats[team] = {
                    'win_pct': row['win_pct'],
                    'avg_points_for': row['avg_points_for'],
                    'avg_points_against': row['avg_points_against'],
                    'avg_total_points': row['avg_total_points']
                }
            
            # Инициализируем внешние API
            self.external_apis = ExternalAPIs()
            
            logger.info(f"✅ Загружены статистики для {len(self.dataforbet_stats)} команд")
            
        except Exception as e:
            logger.error(f"❌ Ошибка загрузки данных: {e}")
            # Создаем минимальные данные для работы
            self.historical_data = self._create_synthetic_data()
            self.dataforbet_stats = self._create_synthetic_team_stats()
    
    def _create_synthetic_data(self) -> pd.DataFrame:
        """Создание синтетических данных для демонстрации"""
        logger.info("🔧 Создание синтетических данных...")
        
        teams = ['Liberty', 'Sun', 'Aces', 'Storm', 'Mercury', 'Dream', 
                'Wings', 'Mystics', 'Lynx', 'Sky', 'Fever', 'Sparks']
        
        matches = []
        np.random.seed(42)
        
        for i in range(200):  # 200 матчей
            home_team = np.random.choice(teams)
            away_team = np.random.choice([t for t in teams if t != home_team])
            
            # Синтетические очки с учетом силы команд
            home_strength = {'Liberty': 0.75, 'Sun': 0.70, 'Aces': 0.80, 'Storm': 0.65}.get(home_team, 0.6)
            away_strength = {'Liberty': 0.75, 'Sun': 0.70, 'Aces': 0.80, 'Storm': 0.65}.get(away_team, 0.6)
            
            home_score = int(np.random.normal(80 + home_strength * 10, 8))
            away_score = int(np.random.normal(80 + away_strength * 10, 8))
            
            matches.append({
                'date': f"2025-{np.random.randint(1, 13):02d}-{np.random.randint(1, 29):02d}",
                'home_team': home_team,
                'away_team': away_team,
                'home_score': home_score,
                'away_score': away_score,
                'total_points': home_score + away_score,
                'winner': home_team if home_score > away_score else away_team,
                'away_win': away_score > home_score
            })
        
        return pd.DataFrame(matches)
    
    def _create_synthetic_team_stats(self) -> Dict:
        """Создание синтетических статистик команд"""
        teams = ['Liberty', 'Sun', 'Aces', 'Storm', 'Mercury', 'Dream', 
                'Wings', 'Mystics', 'Lynx', 'Sky', 'Fever', 'Sparks']
        
        stats = {}
        for team in teams:
            stats[team] = {
                'win_pct': np.random.uniform(0.3, 0.8),
                'avg_points_for': np.random.uniform(75, 85),
                'avg_points_against': np.random.uniform(75, 85),
                'avg_total_points': np.random.uniform(150, 170)
            }
        
        return stats
    
    def reconstruct_features(self, home_team: str, away_team: str) -> Dict[str, Any]:
        """Реконструкция всех фич с полным explain"""
        logger.info(f"🔧 Реконструкция фич для {away_team} @ {home_team}")
        
        # Инициализируем feature engineer если нужно
        if self.feature_engineer is None:
            from wnba_betting_v3 import WNBAFeatureEngineerV3
            self.feature_engineer = WNBAFeatureEngineerV3()
        
        # Создаем базовые признаки
        features = self.feature_engineer.create_advanced_features(
            home_team, away_team, self.historical_data, self.dataforbet_stats
        )
        
        # Добавляем дополнительные explain признаки
        explain_features = self._create_explain_features(home_team, away_team, features)
        features.update(explain_features)
        
        # Сохраняем детальную информацию о фичах
        feature_explanation = self._explain_features(home_team, away_team, features)
        
        # Сохраняем в файл
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        feature_file = self.features_dir / f"features_{home_team}_{away_team}_{timestamp}.json"
        
        feature_data = {
            'match': f"{away_team} @ {home_team}",
            'timestamp': timestamp,
            'features': features,
            'explanation': feature_explanation,
            'feature_count': len(features),
            'feature_categories': self._categorize_features(features)
        }
        
        with open(feature_file, 'w', encoding='utf-8') as f:
            json.dump(feature_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ Фичи сохранены в {feature_file}")
        return features
    
    def _create_explain_features(self, home_team: str, away_team: str, base_features: Dict) -> Dict:
        """Создание дополнительных explain признаков"""
        
        explain_features = {}
        
        # 1. Полиномиальные признаки
        if 'home_win_pct' in base_features and 'away_win_pct' in base_features:
            explain_features['win_pct_interaction'] = base_features['home_win_pct'] * base_features['away_win_pct']
            explain_features['win_pct_squared_diff'] = (base_features['home_win_pct'] - base_features['away_win_pct']) ** 2
        
        # 2. Логарифмические признаки
        if 'home_avg_points_for' in base_features:
            explain_features['log_home_points'] = np.log(max(1, base_features['home_avg_points_for']))
        if 'away_avg_points_for' in base_features:
            explain_features['log_away_points'] = np.log(max(1, base_features['away_avg_points_for']))
        
        # 3. Статистические признаки
        numeric_features = [v for v in base_features.values() if isinstance(v, (int, float))]
        if numeric_features:
            explain_features['feature_mean'] = np.mean(numeric_features)
            explain_features['feature_std'] = np.std(numeric_features)
            explain_features['feature_range'] = max(numeric_features) - min(numeric_features)
        
        # 4. Временные признаки
        explain_features['is_weekend'] = datetime.now().weekday() >= 5
        explain_features['is_evening'] = datetime.now().hour >= 18
        
        # 5. Сезонные признаки
        month = datetime.now().month
        explain_features['is_playoff_season'] = month >= 8
        explain_features['season_progress'] = min(1.0, month / 12)
        
        return explain_features
    
    def _explain_features(self, home_team: str, away_team: str, features: Dict) -> Dict:
        """Объяснение каждого признака"""
        
        explanation = {
            'team_features': {},
            'interaction_features': {},
            'temporal_features': {},
            'statistical_features': {}
        }
        
        # Объясняем командные признаки
        for key, value in features.items():
            if home_team in key:
                explanation['team_features'][key] = {
                    'value': value,
                    'description': f"Статистика домашней команды {home_team}",
                    'impact': 'positive' if value > 0.5 else 'negative'
                }
            elif away_team in key:
                explanation['team_features'][key] = {
                    'value': value,
                    'description': f"Статистика гостевой команды {away_team}",
                    'impact': 'positive' if value > 0.5 else 'negative'
                }
            elif 'h2h' in key:
                explanation['interaction_features'][key] = {
                    'value': value,
                    'description': f"Head-to-head статистика между {home_team} и {away_team}",
                    'impact': 'high' if abs(value - 0.5) > 0.2 else 'medium'
                }
            elif any(x in key for x in ['rest', 'travel', 'momentum']):
                explanation['temporal_features'][key] = {
                    'value': value,
                    'description': f"Временной фактор: {key}",
                    'impact': 'high' if abs(value) > 1 else 'medium'
                }
            else:
                explanation['statistical_features'][key] = {
                    'value': value,
                    'description': f"Статистический признак: {key}",
                    'impact': 'medium'
                }
        
        return explanation
    
    def _categorize_features(self, features: Dict) -> Dict:
        """Категоризация признаков"""
        
        categories = {
            'team_performance': [],
            'head_to_head': [],
            'momentum': [],
            'rest_travel': [],
            'seasonal': [],
            'interaction': [],
            'statistical': []
        }
        
        for key, value in features.items():
            if any(x in key for x in ['win_pct', 'points', 'games']):
                categories['team_performance'].append(key)
            elif 'h2h' in key:
                categories['head_to_head'].append(key)
            elif any(x in key for x in ['streak', 'recent', 'momentum']):
                categories['momentum'].append(key)
            elif any(x in key for x in ['rest', 'travel', 'distance']):
                categories['rest_travel'].append(key)
            elif any(x in key for x in ['season', 'trend', 'progress']):
                categories['seasonal'].append(key)
            elif any(x in key for x in ['interaction', 'product', 'diff']):
                categories['interaction'].append(key)
            else:
                categories['statistical'].append(key)
        
        return categories
    
    def train_models_with_explain(self, X: pd.DataFrame, y: pd.Series):
        """Обучение моделей с полным explain"""
        logger.info("🏋️ Обучение моделей с explain...")
        
        # Фильтруем признаки
        original_cols = X.columns.tolist()
        filtered_cols = [c for c in original_cols if not any(tkn in c for tkn in self._get_team_tokens())]
        if not filtered_cols:
            filtered_cols = original_cols
        X = X[filtered_cols]
        self.feature_names = filtered_cols
        
        # Масштабирование
        X_scaled = self.scaler.fit_transform(X)
        X_scaled = pd.DataFrame(X_scaled, columns=X.columns)
        
        # Обучение моделей
        models_config = {
            'xgb': {
                'model': xgb.XGBClassifier(n_estimators=200, max_depth=6, learning_rate=0.1, random_state=42),
                'name': 'XGBoost'
            },
            'lgb': {
                'model': lgb.LGBMClassifier(n_estimators=200, max_depth=6, learning_rate=0.1, random_state=42, verbose=-1),
                'name': 'LightGBM'
            },
            'rf': {
                'model': RandomForestClassifier(n_estimators=200, max_depth=10, random_state=42),
                'name': 'Random Forest'
            }
        }
        
        for key, config in models_config.items():
            logger.info(f"🎯 Обучение {config['name']}...")
            config['model'].fit(X_scaled, y)
            self.models[key] = config['model']
            
            # Сохраняем важность признаков
            if hasattr(config['model'], 'feature_importances_'):
                importance = dict(zip(self.feature_names, config['model'].feature_importances_))
                self.feature_importance[key] = importance
        
        self.is_trained = True
        logger.info("✅ Все модели обучены")
    
    def predict_with_per_model_probabilities(self, features: Dict) -> Dict[str, Any]:
        """Прогноз с per-model вероятностями"""
        logger.info("🎯 Прогноз с per-model вероятностями...")
        
        if not self.is_trained:
            raise ValueError("Модели не обучены!")
        
        # Подготовка признаков
        X = self._prepare_features(features)
        X_scaled = self.scaler.transform(X)
        X_scaled = pd.DataFrame(X_scaled, columns=self.feature_names)
        
        # Прогнозы всех моделей
        per_model_probs = {}
        predictions = []
        
        for key, model in self.models.items():
            try:
                prob = model.predict_proba(X_scaled)[0]
                per_model_probs[key] = {
                    'home_prob': float(prob[1]),
                    'away_prob': float(prob[0]),
                    'confidence': float(abs(prob[1] - prob[0])),
                    'model_name': self._get_model_name(key)
                }
                predictions.append(per_model_probs[key]['home_prob'])
            except Exception as e:
                logger.error(f"Ошибка прогноза модели {key}: {e}")
                per_model_probs[key] = {
                    'home_prob': 0.5,
                    'away_prob': 0.5,
                    'confidence': 0.0,
                    'model_name': self._get_model_name(key),
                    'error': str(e)
                }
                predictions.append(0.5)
        
        # Ensemble прогноз
        ensemble_prob = float(np.mean(predictions))
        
        # Определяем победителя
        winner = 'home' if ensemble_prob > 0.5 else 'away'
        home_prob = ensemble_prob
        away_prob = 1 - ensemble_prob
        
        # Сохраняем результаты
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        model_file = self.models_dir / f"per_model_probs_{timestamp}.json"
        
        model_data = {
            'timestamp': timestamp,
            'ensemble_probability': ensemble_prob,
            'winner': winner,
            'home_probability': home_prob,
            'away_probability': away_prob,
            'per_model_probabilities': per_model_probs,
            'feature_names': self.feature_names,
            'feature_values': {k: features.get(k, 0) for k in self.feature_names}
        }
        
        with open(model_file, 'w', encoding='utf-8') as f:
            json.dump(model_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ Per-model вероятности сохранены в {model_file}")
        
        return {
            'ensemble_probability': ensemble_prob,
            'winner': winner,
            'home_probability': home_prob,
            'away_probability': away_prob,
            'per_model_probabilities': per_model_probs
        }
    
    def perform_shap_analysis(self, features: Dict) -> Dict[str, Any]:
        """SHAP анализ для объяснения прогноза"""
        logger.info("🔍 Выполнение SHAP анализа...")
        
        if not SHAP_AVAILABLE:
            logger.warning("SHAP недоступен - пропускаем анализ")
            return {}
        
        if not self.is_trained:
            logger.warning("Модели не обучены - пропускаем SHAP анализ")
            return {}
        
        # Подготовка данных
        X = self._prepare_features(features)
        X_scaled = self.scaler.transform(X)
        X_scaled = pd.DataFrame(X_scaled, columns=self.feature_names)
        
        shap_results = {}
        
        for key, model in self.models.items():
            try:
                # Создаем SHAP explainer
                if hasattr(model, 'predict_proba'):
                    explainer = shap.TreeExplainer(model)
                    shap_values = explainer.shap_values(X_scaled)
                    
                    # Для бинарной классификации берем значения для класса 1 (home win)
                    if len(shap_values) == 2:
                        shap_values = shap_values[1]
                    
                    # Создаем объяснение
                    feature_importance = dict(zip(self.feature_names, shap_values[0]))
                    
                    shap_results[key] = {
                        'model_name': self._get_model_name(key),
                        'shap_values': feature_importance,
                        'base_value': explainer.expected_value[1] if len(explainer.expected_value) == 2 else explainer.expected_value,
                        'prediction': float(model.predict_proba(X_scaled)[0][1]),
                        'top_features': sorted(feature_importance.items(), key=lambda x: abs(x[1]), reverse=True)[:10]
                    }
                    
            except Exception as e:
                logger.error(f"Ошибка SHAP анализа для модели {key}: {e}")
                shap_results[key] = {
                    'model_name': self._get_model_name(key),
                    'error': str(e)
                }
        
        # Сохраняем результаты
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        shap_file = self.shap_dir / f"shap_analysis_{timestamp}.json"
        
        shap_data = {
            'timestamp': timestamp,
            'shap_results': shap_results,
            'feature_names': self.feature_names,
            'feature_values': {k: features.get(k, 0) for k in self.feature_names}
        }
        
        with open(shap_file, 'w', encoding='utf-8') as f:
            json.dump(shap_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ SHAP анализ сохранен в {shap_file}")
        
        return shap_results
    
    def perform_sensitivity_analysis(self, features: Dict, base_prediction: float) -> Dict[str, Any]:
        """Sensitivity анализ и flip-point анализ"""
        logger.info("📊 Выполнение sensitivity анализа...")
        
        if not self.is_trained:
            logger.warning("Модели не обучены - пропускаем sensitivity анализ")
            return {}
        
        sensitivity_results = {}
        
        # Анализируем чувствительность к каждому признаку
        for feature_name in self.feature_names:
            if feature_name not in features:
                continue
                
            original_value = features[feature_name]
            sensitivity_data = []
            
            # Тестируем изменения от -50% до +50%
            for change_pct in [-50, -25, -10, -5, 0, 5, 10, 25, 50]:
                if isinstance(original_value, (int, float)) and original_value != 0:
                    new_value = original_value * (1 + change_pct / 100)
                else:
                    new_value = original_value + change_pct
                
                # Создаем модифицированные признаки
                modified_features = features.copy()
                modified_features[feature_name] = new_value
                
                # Получаем новый прогноз
                try:
                    X = self._prepare_features(modified_features)
                    X_scaled = self.scaler.transform(X)
                    X_scaled = pd.DataFrame(X_scaled, columns=self.feature_names)
                    
                    # Ensemble прогноз
                    predictions = []
                    for model in self.models.values():
                        prob = model.predict_proba(X_scaled)[0]
                        predictions.append(prob[1])
                    
                    new_prediction = float(np.mean(predictions))
                    prediction_change = new_prediction - base_prediction
                    
                    sensitivity_data.append({
                        'change_pct': change_pct,
                        'new_value': new_value,
                        'new_prediction': new_prediction,
                        'prediction_change': prediction_change
                    })
                    
                except Exception as e:
                    logger.error(f"Ошибка sensitivity анализа для {feature_name}: {e}")
                    continue
            
            # Находим flip-point (точку, где прогноз меняется с home на away или наоборот)
            flip_points = []
            for i, data in enumerate(sensitivity_data):
                if i > 0:
                    prev_data = sensitivity_data[i-1]
                    if (prev_data['new_prediction'] < 0.5 and data['new_prediction'] >= 0.5) or \
                       (prev_data['new_prediction'] >= 0.5 and data['new_prediction'] < 0.5):
                        flip_points.append({
                            'change_pct': data['change_pct'],
                            'value': data['new_value'],
                            'prediction': data['new_prediction']
                        })
            
            sensitivity_results[feature_name] = {
                'original_value': original_value,
                'sensitivity_data': sensitivity_data,
                'flip_points': flip_points,
                'max_change': max([abs(d['prediction_change']) for d in sensitivity_data]) if sensitivity_data else 0,
                'sensitivity_score': self._calculate_sensitivity_score(sensitivity_data)
            }
        
        # Сохраняем результаты
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        sensitivity_file = self.sensitivity_dir / f"sensitivity_analysis_{timestamp}.json"
        
        sensitivity_data = {
            'timestamp': timestamp,
            'base_prediction': base_prediction,
            'sensitivity_results': sensitivity_results,
            'most_sensitive_features': sorted(sensitivity_results.items(), 
                                            key=lambda x: x[1]['sensitivity_score'], reverse=True)[:10]
        }
        
        with open(sensitivity_file, 'w', encoding='utf-8') as f:
            json.dump(sensitivity_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ Sensitivity анализ сохранен в {sensitivity_file}")
        
        return sensitivity_results
    
    def _calculate_sensitivity_score(self, sensitivity_data: List[Dict]) -> float:
        """Расчет sensitivity score"""
        if not sensitivity_data:
            return 0.0
        
        changes = [abs(d['prediction_change']) for d in sensitivity_data]
        return float(np.mean(changes))
    
    def apply_kelly_criterion(self, probability: float, odds: float, bankroll: float = 10000) -> Dict[str, Any]:
        """Применение Kelly критерия для расчета размера ставки"""
        logger.info("💰 Применение Kelly критерия...")
        
        if probability <= 0 or odds <= 1:
            logger.warning("Некорректные параметры для Kelly критерия")
            return {
                'kelly_fraction': 0.0,
                'kelly_stake': 0.0,
                'kelly_percentage': 0.0,
                'recommendation': 'NO BET',
                'reason': 'Некорректные параметры'
            }
        
        # Стандартная формула Kelly
        kelly_fraction = (probability * odds - 1) / (odds - 1)
        
        # Ограничиваем ставку разумными пределами
        kelly_fraction = max(0.0, min(0.25, kelly_fraction))  # Максимум 25% от банка
        
        # Рассчитываем размер ставки
        kelly_stake = kelly_fraction * bankroll
        kelly_percentage = kelly_fraction * 100
        
        # Определяем рекомендацию
        if kelly_fraction <= 0:
            recommendation = 'NO BET'
            reason = 'Отрицательное математическое ожидание'
        elif kelly_fraction < 0.02:
            recommendation = 'SMALL BET'
            reason = 'Низкое значение Kelly (< 2%)'
        elif kelly_fraction < 0.05:
            recommendation = 'MEDIUM BET'
            reason = 'Умеренное значение Kelly (2-5%)'
        elif kelly_fraction < 0.10:
            recommendation = 'LARGE BET'
            reason = 'Высокое значение Kelly (5-10%)'
        else:
            recommendation = 'MAXIMUM BET'
            reason = 'Очень высокое значение Kelly (> 10%)'
        
        # Рассчитываем ожидаемую доходность
        expected_return = (probability * (odds - 1) - (1 - probability)) * 100
        
        # Сохраняем результаты
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        kelly_file = self.kelly_dir / f"kelly_analysis_{timestamp}.json"
        
        kelly_data = {
            'timestamp': timestamp,
            'probability': probability,
            'odds': odds,
            'bankroll': bankroll,
            'kelly_fraction': kelly_fraction,
            'kelly_stake': kelly_stake,
            'kelly_percentage': kelly_percentage,
            'expected_return': expected_return,
            'recommendation': recommendation,
            'reason': reason,
            'edge': probability - (1 / odds),
            'implied_probability': 1 / odds
        }
        
        with open(kelly_file, 'w', encoding='utf-8') as f:
            json.dump(kelly_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ Kelly анализ сохранен в {kelly_file}")
        
        return kelly_data
    
    def integrate_live_odds(self, home_team: str, away_team: str) -> Dict[str, Any]:
        """Интеграция живых коэффициентов TheOddsAPI и исторических OddsPortal"""
        logger.info(f"📊 Интеграция коэффициентов для {away_team} @ {home_team}")
        
        odds_data = {
            'live_odds': None,
            'historical_odds': None,
            'best_odds': None,
            'odds_source': None
        }
        
        # Пытаемся получить живые коэффициенты
        if self.external_apis:
            try:
                live_odds = self.external_apis.get_match_odds_detail(home_team, away_team)
                if live_odds:
                    odds_data['live_odds'] = {
                        'home_odds': live_odds.get('home_odds'),
                        'away_odds': live_odds.get('away_odds'),
                        'bookmaker': live_odds.get('bookmaker'),
                        'source': 'TheOddsAPI'
                    }
                    odds_data['best_odds'] = live_odds
                    odds_data['odds_source'] = 'live'
                    logger.info(f"✅ Получены живые коэффициенты: {live_odds}")
            except Exception as e:
                logger.error(f"Ошибка получения живых коэффициентов: {e}")
        
        # Если живых коэффициентов нет, используем исторические
        if not odds_data['live_odds']:
            try:
                historical_odds = self._get_historical_odds(home_team, away_team)
                if historical_odds:
                    odds_data['historical_odds'] = historical_odds
                    odds_data['best_odds'] = historical_odds
                    odds_data['odds_source'] = 'historical'
                    logger.info(f"✅ Использованы исторические коэффициенты: {historical_odds}")
            except Exception as e:
                logger.error(f"Ошибка получения исторических коэффициентов: {e}")
        
        # Если нет никаких коэффициентов, создаем синтетические
        if not odds_data['best_odds']:
            synthetic_odds = self._create_synthetic_odds(home_team, away_team)
            odds_data['synthetic_odds'] = synthetic_odds
            odds_data['best_odds'] = synthetic_odds
            odds_data['odds_source'] = 'synthetic'
            logger.info(f"✅ Созданы синтетические коэффициенты: {synthetic_odds}")
        
        return odds_data
    
    def _get_historical_odds(self, home_team: str, away_team: str) -> Optional[Dict]:
        """Получение исторических коэффициентов из OddsPortal"""
        # Здесь можно добавить логику для загрузки исторических коэффициентов
        # Пока возвращаем None
        return None
    
    def _create_synthetic_odds(self, home_team: str, away_team: str) -> Dict:
        """Создание синтетических коэффициентов на основе силы команд"""
        
        # Базовые силы команд
        team_strengths = {
            'Liberty': 0.75, 'Sun': 0.70, 'Aces': 0.80, 'Storm': 0.65, 'Mercury': 0.60,
            'Dream': 0.55, 'Wings': 0.50, 'Mystics': 0.45, 'Lynx': 0.60, 'Sky': 0.55,
            'Fever': 0.40, 'Sparks': 0.35, 'Valkyries': 0.45
        }
        
        home_strength = team_strengths.get(home_team, 0.5)
        away_strength = team_strengths.get(away_team, 0.5)
        
        # Добавляем домашнее преимущество
        home_strength += 0.05
        
        # Рассчитываем вероятности
        total_strength = home_strength + away_strength
        home_prob = home_strength / total_strength
        away_prob = away_strength / total_strength
        
        # Добавляем маржу букмекера (5%)
        margin = 0.05
        home_prob_adjusted = home_prob * (1 - margin)
        away_prob_adjusted = away_prob * (1 - margin)
        
        # Рассчитываем коэффициенты
        home_odds = 1 / home_prob_adjusted
        away_odds = 1 / away_prob_adjusted
        
        return {
            'home_odds': round(home_odds, 2),
            'away_odds': round(away_odds, 2),
            'home_probability': home_prob,
            'away_probability': away_prob,
            'source': 'synthetic',
            'margin': margin
        }
    
    def generate_comprehensive_report(self, home_team: str, away_team: str) -> Dict[str, Any]:
        """Генерация комплексного отчета"""
        logger.info(f"📋 Генерация комплексного отчета для {away_team} @ {home_team}")
        
        # 1. Реконструкция фич
        features = self.reconstruct_features(home_team, away_team)
        
        # 2. Per-model вероятности
        if self.is_trained:
            per_model_results = self.predict_with_per_model_probabilities(features)
            ensemble_prob = per_model_results['ensemble_probability']
        else:
            # Обучаем модели на лету
            self._train_models_on_the_fly()
            per_model_results = self.predict_with_per_model_probabilities(features)
            ensemble_prob = per_model_results['ensemble_probability']
        
        # 3. SHAP анализ
        shap_results = self.perform_shap_analysis(features)
        
        # 4. Sensitivity анализ
        sensitivity_results = self.perform_sensitivity_analysis(features, ensemble_prob)
        
        # 5. Интеграция коэффициентов
        odds_data = self.integrate_live_odds(home_team, away_team)
        
        # 6. Kelly критерий
        if odds_data['best_odds']:
            best_odds = odds_data['best_odds']
            favorite_prob = ensemble_prob if ensemble_prob > 0.5 else 1 - ensemble_prob
            favorite_odds = best_odds['home_odds'] if ensemble_prob > 0.5 else best_odds['away_odds']
            
            kelly_results = self.apply_kelly_criterion(favorite_prob, favorite_odds)
        else:
            kelly_results = {'recommendation': 'NO BET', 'reason': 'Нет коэффициентов'}
        
        # Создаем комплексный отчет
        comprehensive_report = {
            'match_info': {
                'home_team': home_team,
                'away_team': away_team,
                'match': f"{away_team} @ {home_team}",
                'timestamp': datetime.now().isoformat()
            },
            'features': {
                'count': len(features),
                'categories': self._categorize_features(features),
                'top_features': sorted(features.items(), key=lambda x: abs(x[1]) if isinstance(x[1], (int, float)) else 0, reverse=True)[:10]
            },
            'predictions': per_model_results,
            'shap_analysis': shap_results,
            'sensitivity_analysis': sensitivity_results,
            'odds_integration': odds_data,
            'kelly_criterion': kelly_results,
            'summary': self._create_summary(home_team, away_team, per_model_results, kelly_results)
        }
        
        # Сохраняем отчет
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = self.reports_dir / f"comprehensive_report_{home_team}_{away_team}_{timestamp}.json"
        
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(comprehensive_report, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ Комплексный отчет сохранен в {report_file}")
        
        return comprehensive_report
    
    def _train_models_on_the_fly(self):
        """Обучение моделей на лету"""
        logger.info("🏋️ Обучение моделей на лету...")
        
        # Создаем синтетические данные для обучения
        X, y = self._create_training_data()
        
        # Обучаем модели
        self.train_models_with_explain(X, y)
    
    def _create_training_data(self) -> Tuple[pd.DataFrame, pd.Series]:
        """Создание данных для обучения"""
        
        features_list = []
        labels = []
        
        # Используем исторические данные
        if self.historical_data is not None and not self.historical_data.empty:
            valid_matches = self.historical_data[
                (self.historical_data['home_score'].notna()) & 
                (self.historical_data['away_score'].notna())
            ].copy()
            
            for _, match in valid_matches.iterrows():
                home_team = match['home_team']
                away_team = match['away_team']
                
                # Создаем признаки
                features = self.feature_engineer.create_advanced_features(
                    home_team, away_team, self.historical_data, self.dataforbet_stats
                )
                
                # Определяем label
                winner = 1 if match['home_score'] > match['away_score'] else 0
                
                features_list.append(features)
                labels.append(winner)
        
        # Если данных мало, создаем синтетические
        if len(features_list) < 50:
            logger.warning("Мало данных для обучения, создаем синтетические...")
            synthetic_features, synthetic_labels = self._create_synthetic_training_data()
            features_list.extend(synthetic_features)
            labels.extend(synthetic_labels)
        
        # Создаем DataFrame
        X = pd.DataFrame(features_list)
        y = pd.Series(labels)
        
        logger.info(f"✅ Создано {len(X)} образцов для обучения")
        
        return X, y
    
    def _create_synthetic_training_data(self) -> Tuple[List[Dict], List[int]]:
        """Создание синтетических данных для обучения"""
        
        teams = ['Liberty', 'Sun', 'Aces', 'Storm', 'Mercury', 'Dream', 
                'Wings', 'Mystics', 'Lynx', 'Sky', 'Fever', 'Sparks']
        
        features_list = []
        labels = []
        
        np.random.seed(42)
        
        for i in range(100):
            home_team = np.random.choice(teams)
            away_team = np.random.choice([t for t in teams if t != home_team])
            
            # Создаем синтетические признаки
            features = {
                'home_win_pct': np.random.uniform(0.3, 0.8),
                'away_win_pct': np.random.uniform(0.3, 0.8),
                'home_avg_points_for': np.random.uniform(75, 85),
                'away_avg_points_for': np.random.uniform(75, 85),
                'h2h_home_win_pct': np.random.uniform(0.2, 0.8),
                'home_rest_days': np.random.randint(1, 7),
                'away_rest_days': np.random.randint(1, 7),
                'travel_distance': np.random.uniform(200, 2500),
                'home_season_trend': np.random.uniform(-0.3, 0.3),
                'away_season_trend': np.random.uniform(-0.3, 0.3)
            }
            
            # Определяем label на основе признаков
            home_advantage = 0.05
            home_strength = features['home_win_pct'] + home_advantage
            away_strength = features['away_win_pct']
            
            # Добавляем случайность
            home_strength += np.random.normal(0, 0.1)
            away_strength += np.random.normal(0, 0.1)
            
            winner = 1 if home_strength > away_strength else 0
            
            features_list.append(features)
            labels.append(winner)
        
        return features_list, labels
    
    def _create_summary(self, home_team: str, away_team: str, predictions: Dict, kelly: Dict) -> Dict:
        """Создание краткого резюме"""
        
        favorite = predictions.get('winner', 'home')
        confidence = predictions.get('ensemble_probability', 0.5)
        confidence_pct = round(confidence * 100, 1)
        
        recommendation = kelly.get('recommendation', 'NO BET')
        kelly_pct = kelly.get('kelly_percentage', 0)
        
        return {
            'favorite': favorite,
            'confidence': f"{confidence_pct}%",
            'recommendation': recommendation,
            'kelly_percentage': f"{kelly_pct:.1f}%",
            'key_insights': [
                f"{favorite} является фаворитом с уверенностью {confidence_pct}%",
                f"Рекомендация: {recommendation}",
                f"Размер ставки по Kelly: {kelly_pct:.1f}%"
            ]
        }
    
    # Вспомогательные методы
    def _prepare_features(self, features: Dict) -> pd.DataFrame:
        """Подготовка признаков для прогноза"""
        
        feature_dict = {}
        for feature_name in self.feature_names:
            value = features.get(feature_name, 0.0)
            if isinstance(value, str):
                try:
                    value = float(value)
                except (ValueError, TypeError):
                    value = 0.0
            feature_dict[feature_name] = [value]
        
        if not feature_dict:
            cleaned = {}
            for k, v in features.items():
                if isinstance(v, (int, float)):
                    cleaned[k] = [float(v)]
                else:
                    try:
                        cleaned[k] = [float(v)]
                    except Exception:
                        continue
            return pd.DataFrame(cleaned)
        
        return pd.DataFrame(feature_dict)
    
    def _get_team_tokens(self) -> List[str]:
        """Список токенов команд для фильтрации"""
        return ['Liberty','Sun','Aces','Storm','Mercury','Dream','Wings','Mystics','Lynx','Sky','Fever','Sparks','Valkyries',
                'Atlanta Dream','Chicago Sky','Connecticut Sun','Dallas Wings','Indiana Fever','Las Vegas Aces','Los Angeles Sparks',
                'Minnesota Lynx','New York Liberty','Phoenix Mercury','Seattle Storm','Washington Mystics','Golden State Valkyries']
    
    def _get_model_name(self, key: str) -> str:
        """Получение имени модели"""
        names = {
            'xgb': 'XGBoost',
            'lgb': 'LightGBM',
            'rf': 'Random Forest'
        }
        return names.get(key, key)


def main():
    """Главная функция для запуска полного explain прогона"""
    
    logger.info("🚀 Запуск Ultimate WNBA Explain System")
    
    # Создаем систему
    system = UltimateExplainWNBASystem()
    
    try:
        # Загружаем данные
        system.load_data()
        
        # Примеры матчей для анализа
        test_matches = [
            {'home_team': 'Liberty', 'away_team': 'Sun'},
            {'home_team': 'Aces', 'away_team': 'Storm'},
            {'home_team': 'Mercury', 'away_team': 'Dream'},
            {'home_team': 'Sky', 'away_team': 'Fever'},
            {'home_team': 'Lynx', 'away_team': 'Mystics'}
        ]
        
        logger.info(f"📊 Анализ {len(test_matches)} матчей...")
        
        all_reports = []
        
        for i, match in enumerate(test_matches, 1):
            home_team = match['home_team']
            away_team = match['away_team']
            
            logger.info(f"🎯 Анализ матча {i}/{len(test_matches)}: {away_team} @ {home_team}")
            
            try:
                # Генерируем комплексный отчет
                report = system.generate_comprehensive_report(home_team, away_team)
                all_reports.append(report)
                
                # Выводим краткое резюме
                summary = report['summary']
                logger.info(f"✅ {away_team} @ {home_team}: {summary['favorite']} ({summary['confidence']}) - {summary['recommendation']}")
                
            except Exception as e:
                logger.error(f"❌ Ошибка анализа матча {away_team} @ {home_team}: {e}")
                continue
        
        # Создаем итоговый отчет
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        final_report_file = system.reports_dir / f"ultimate_explain_report_{timestamp}.json"
        
        final_report = {
            'system_info': {
                'name': 'Ultimate WNBA Explain System',
                'version': '1.0.0',
                'timestamp': timestamp,
                'total_matches_analyzed': len(all_reports),
                'features_analyzed': len(system.feature_names) if system.feature_names else 0,
                'models_used': list(system.models.keys()),
                'shap_available': SHAP_AVAILABLE
            },
            'matches_analysis': all_reports,
            'summary_statistics': {
                'total_reports': len(all_reports),
                'successful_analyses': len([r for r in all_reports if 'summary' in r]),
                'average_confidence': np.mean([float(r['summary']['confidence'].replace('%', '')) for r in all_reports if 'summary' in r]) if all_reports else 0,
                'recommendations_distribution': {}
            }
        }
        
        # Статистика рекомендаций
        if all_reports:
            recommendations = [r['summary']['recommendation'] for r in all_reports if 'summary' in r]
            for rec in set(recommendations):
                final_report['summary_statistics']['recommendations_distribution'][rec] = recommendations.count(rec)
        
        # Сохраняем итоговый отчет
        with open(final_report_file, 'w', encoding='utf-8') as f:
            json.dump(final_report, f, indent=2, ensure_ascii=False)
        
        # Создаем Markdown отчет
        markdown_file = system.reports_dir / f"ultimate_explain_report_{timestamp}.md"
        markdown_content = create_markdown_report(final_report)
        
        with open(markdown_file, 'w', encoding='utf-8') as f:
            f.write(markdown_content)
        
        logger.info("="*80)
        logger.info("🎉 ULTIMATE WNBA EXPLAIN SYSTEM - ЗАВЕРШЕН")
        logger.info("="*80)
        logger.info(f"📊 Проанализировано матчей: {len(all_reports)}")
        logger.info(f"📁 Отчеты сохранены в: {system.reports_dir}")
        logger.info(f"📋 Итоговый отчет: {final_report_file}")
        logger.info(f"📄 Markdown отчет: {markdown_file}")
        logger.info("="*80)
        
        # Выводим краткую сводку
        if all_reports:
            logger.info("📈 КРАТКАЯ СВОДКА:")
            for report in all_reports:
                summary = report['summary']
                logger.info(f"  • {report['match_info']['match']}: {summary['favorite']} ({summary['confidence']}) - {summary['recommendation']}")
        
        return system, final_report
        
    except Exception as e:
        logger.error(f"❌ Критическая ошибка в Ultimate Explain System: {e}")
        raise


def create_markdown_report(report_data: Dict) -> str:
    """Создание Markdown отчета"""
    
    md_content = f"""# Ultimate WNBA Explain System Report

**Дата создания:** {report_data['system_info']['timestamp']}  
**Версия системы:** {report_data['system_info']['version']}  
**Проанализировано матчей:** {report_data['system_info']['total_matches_analyzed']}  
**Модели:** {', '.join(report_data['system_info']['models_used'])}  
**SHAP доступен:** {'Да' if report_data['system_info']['shap_available'] else 'Нет'}

## Сводная статистика

- **Всего отчетов:** {report_data['summary_statistics']['total_reports']}
- **Успешных анализов:** {report_data['summary_statistics']['successful_analyses']}
- **Средняя уверенность:** {report_data['summary_statistics']['average_confidence']:.1f}%

### Распределение рекомендаций

"""
    
    for rec, count in report_data['summary_statistics']['recommendations_distribution'].items():
        md_content += f"- **{rec}:** {count}\n"
    
    md_content += "\n## Детальный анализ матчей\n\n"
    
    for i, match_report in enumerate(report_data['matches_analysis'], 1):
        match_info = match_report['match_info']
        summary = match_report['summary']
        
        md_content += f"""### {i}. {match_info['match']}

**Фаворит:** {summary['favorite']}  
**Уверенность:** {summary['confidence']}  
**Рекомендация:** {summary['recommendation']}  
**Kelly процент:** {summary['kelly_percentage']}

#### Ключевые инсайты

"""
        
        for insight in summary['key_insights']:
            md_content += f"- {insight}\n"
        
        md_content += f"""
#### Статистика признаков

- **Всего признаков:** {match_report['features']['count']}
- **Топ признаки:** {', '.join([f[0] for f in match_report['features']['top_features'][:5]])}

#### Per-model вероятности

"""
        
        if 'predictions' in match_report and 'per_model_probabilities' in match_report['predictions']:
            for model_key, model_data in match_report['predictions']['per_model_probabilities'].items():
                md_content += f"- **{model_data['model_name']}:** {model_data['home_prob']:.3f} (уверенность: {model_data['confidence']:.3f})\n"
        
        md_content += "\n---\n\n"
    
    md_content += f"""
## Техническая информация

### Система
- **Название:** {report_data['system_info']['name']}
- **Версия:** {report_data['system_info']['version']}
- **Время создания:** {report_data['system_info']['timestamp']}

### Анализ
- **Модели:** {', '.join(report_data['system_info']['models_used'])}
- **Признаки:** {report_data['system_info']['features_analyzed']}
- **SHAP:** {'Доступен' if report_data['system_info']['shap_available'] else 'Недоступен'}

---
*Отчет создан автоматически системой Ultimate WNBA Explain System*
"""
    
    return md_content


if __name__ == "__main__":
    main()
