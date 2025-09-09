"""
Модуль для предсказаний WNBA
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json

from utils import (
    log_execution_time, ensure_dir, save_json, load_json,
    calculate_edge, calculate_kelly_stake, expected_value, dynamic_kelly_fraction
)

logger = logging.getLogger(__name__)

class WNBAPredictor:
    """Класс для предсказаний WNBA"""
    
    def __init__(self, models_dir: str = "models"):
        self.models_dir = Path(models_dir)
        self.models = {}
        self.feature_names = []
        self.feature_importance = {}
        self.metadata = {}
        
        # Загружаем модели
        self._load_models()
    
    def _load_models(self) -> None:
        """Загрузка обученных моделей"""
        logger.info("Loading trained models")
        
        if not self.models_dir.exists():
            raise FileNotFoundError(f"Models directory not found: {self.models_dir}")
        
        # Загружаем метаданные
        metadata_path = self.models_dir / "metadata.json"
        if metadata_path.exists():
            self.metadata = load_json(metadata_path)
            self.feature_names = self.metadata.get('feature_names', [])
            self.feature_importance = self.metadata.get('feature_importance', {})
            logger.info(f"Loaded metadata with {len(self.feature_names)} features")
        
        # Загружаем модели с приоритизацией калиброванных
        import joblib
        loaded_models = {}
        for model_file in self.models_dir.glob("*.joblib"):
            if model_file.stem != "metadata":
                model_name = model_file.stem
                loaded_models[model_name] = joblib.load(model_file)
                logger.info(f"Loaded {model_name} model")
        
        if not loaded_models:
            raise RuntimeError("No models loaded")
        
        # Приоритизируем калиброванные модели
        self.models = {}
        
        # 1. Сначала калиброванные модели (высший приоритет)
        for name, model in loaded_models.items():
            if 'calibrated' in name.lower():
                self.models[name] = model
                logger.info(f"Prioritized calibrated model: {name}")
        
        # 2. Затем обычные модели
        for name, model in loaded_models.items():
            if 'calibrated' not in name.lower():
                self.models[name] = model
        
        # Определяем основную модель для предсказаний
        self.primary_model = None
        if 'calibrated_ensemble' in self.models:
            self.primary_model = 'calibrated_ensemble'
            logger.info("Using calibrated_ensemble as primary model")
        elif 'calibrated_lightgbm' in self.models:
            self.primary_model = 'calibrated_lightgbm'
            logger.info("Using calibrated_lightgbm as primary model")
        elif 'calibrated_xgboost' in self.models:
            self.primary_model = 'calibrated_xgboost'
            logger.info("Using calibrated_xgboost as primary model")
        elif 'ensemble' in self.models:
            self.primary_model = 'ensemble'
            logger.info("Using ensemble as primary model")
        else:
            # Берем первую доступную модель
            self.primary_model = list(self.models.keys())[0]
            logger.info(f"Using {self.primary_model} as primary model")
        
        logger.info(f"Loaded {len(self.models)} models, primary: {self.primary_model}")
    
    @log_execution_time
    def predict_games(self, features_df: pd.DataFrame, 
                     odds_df: Optional[pd.DataFrame] = None,
                     config: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
        """Предсказание результатов матчей"""
        logger.info("Making predictions for WNBA games")
        
        if features_df.empty:
            logger.warning("Empty features dataframe provided")
            return pd.DataFrame()
        
        # Копируем данные
        df = features_df.copy()
        
        # Убираем target переменную если есть
        if 'home_win' in df.columns:
            df = df.drop(['home_win'], axis=1)
        
        # Проверяем что все нужные признаки есть
        missing_features = set(self.feature_names) - set(df.columns)
        if missing_features:
            logger.warning(f"Missing features: {missing_features}")
            # Добавляем недостающие признаки как 0
            for feature in missing_features:
                df[feature] = 0
        
        # Оставляем только нужные признаки в правильном порядке
        df = df[self.feature_names]
        
        # Предсказания от каждой модели
        predictions = {}
        for model_name, model in self.models.items():
            try:
                if hasattr(model, 'predict_proba'):
                    y_pred_proba = model.predict_proba(df)[:, 1]
                    predictions[f"{model_name}_prob"] = y_pred_proba
                    predictions[f"{model_name}_pred"] = (y_pred_proba > 0.5).astype(int)
                else:
                    y_pred = model.predict(df)
                    predictions[f"{model_name}_pred"] = y_pred
            except Exception as e:
                logger.error(f"Failed to get predictions from {model_name}: {e}")
        
        # Создаем DataFrame с предсказаниями
        pred_df = pd.DataFrame(predictions)
        
        # Объединяем с исходными данными
        result_df = pd.concat([features_df.reset_index(drop=True), pred_df], axis=1)
        
        # Добавляем основное предсказание (от калиброванной модели)
        if self.primary_model and f"{self.primary_model}_prob" in pred_df.columns:
            result_df['proba_home_win'] = pred_df[f"{self.primary_model}_prob"]
            result_df['prediction'] = pred_df[f"{self.primary_model}_pred"]
            result_df['model_used'] = self.primary_model
            logger.info(f"Primary predictions using {self.primary_model}")
        else:
            # Fallback на ensemble если основная модель недоступна
            if 'ensemble_prob' in pred_df.columns:
                result_df['proba_home_win'] = pred_df['ensemble_prob']
                result_df['prediction'] = pred_df['ensemble_pred']
                result_df['model_used'] = 'ensemble'
                logger.warning("Using ensemble as fallback (calibrated model not available)")
            else:
                logger.error("No valid prediction model available")
                return pd.DataFrame()
        
        # Добавляем ensemble предсказание если есть
        if 'ensemble_prob' in pred_df.columns:
            result_df['ensemble_prob'] = pred_df['ensemble_prob']
            result_df['ensemble_pred'] = pred_df['ensemble_pred']
        
        logger.info(f"Made predictions for {len(result_df)} games using {result_df['model_used'].iloc[0]}")
        return result_df
    
    @log_execution_time
    def calculate_betting_recommendations(self, predictions_df: pd.DataFrame,
                                       odds_df: pd.DataFrame,
                                       config: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
        """Расчет рекомендаций по ставкам"""
        logger.info("Calculating betting recommendations")
        
        if config is None:
            config = {}
        
        # Параметры ставок
        edge_threshold = config.get('EDGE_THRESHOLD', 0.05)
        kelly_fraction = config.get('KELLY_FRAC', 0.25)
        max_stake = config.get('MAX_STAKE', 0.1)
        min_stake = config.get('MIN_STAKE', 0.01)
        
        # Объединяем предсказания с коэффициентами
        # TODO: улучшить логику объединения
        betting_df = predictions_df.copy()
        
        # Добавляем коэффициенты (пока простой способ)
        if not odds_df.empty:
            # Создаем маппинг команд
            team_mapping = {}
            for idx, row in odds_df.iterrows():
                home_team = row['home_team']
                away_team = row['away_team']
                team_mapping[f"{home_team}_{away_team}"] = {
                    'home_odds': row['home_odds'],
                    'away_odds': row['away_odds'],
                    'home_odds_std': row.get('home_odds_std', 0),
                    'away_odds_std': row.get('away_odds_std', 0)
                }
            
            # Добавляем коэффициенты к предсказаниям
            betting_df['home_odds'] = 0.0
            betting_df['away_odds'] = 0.0
            betting_df['home_odds_std'] = 0.0
            betting_df['away_odds_std'] = 0.0
            
            for idx, row in betting_df.iterrows():
                home_team = str(row['home_team'])
                away_team = str(row['away_team'])
                key = f"{home_team}_{away_team}"
                
                if key in team_mapping:
                    odds_data = team_mapping[key]
                    betting_df.loc[idx, 'home_odds'] = odds_data['home_odds']
                    betting_df.loc[idx, 'away_odds'] = odds_data['away_odds']
                    betting_df.loc[idx, 'home_odds_std'] = odds_data['home_odds_std']
                    betting_df.loc[idx, 'away_odds_std'] = odds_data['away_odds_std']
        
        # Выбор вероятности: предпочитаем calibrated_stacking, затем calibrated_ensemble, затем ensemble/среднее
        prob_cols = [col for col in betting_df.columns if col.endswith('_prob')]
        pref_order = ['calibrated_stacking_prob', 'calibrated_ensemble_prob', 'ensemble_prob']
        model_prob = None
        for col in pref_order:
            if col in betting_df.columns:
                model_prob = betting_df[col].copy()
                logger.info(f"Using {col} for model probabilities")
                break
        if model_prob is None:
            if prob_cols:
                model_prob = betting_df[prob_cols].mean(axis=1)
                logger.info(f"Using average of {len(prob_cols)} probability columns")
            else:
                logger.warning("No probability predictions found")
                return betting_df
        
        logger.info(f"Model probabilities shape: {model_prob.shape}")
        logger.info(f"Model probabilities sample: {model_prob.head()}")
        
        # Рассчитываем edge для домашней команды
        logger.info("Calculating implied probabilities and edges...")
        
        # Избегаем деления на ноль
        betting_df['home_implied_prob'] = np.where(
            betting_df['home_odds'] > 0, 
            1.0 / betting_df['home_odds'], 
            0.0
        )
        betting_df['away_implied_prob'] = np.where(
            betting_df['away_odds'] > 0, 
            1.0 / betting_df['away_odds'], 
            0.0
        )
        
        betting_df['home_edge'] = model_prob - betting_df['home_implied_prob']
        betting_df['away_edge'] = (1 - model_prob) - betting_df['away_implied_prob']
        
        # Заменяем inf значения на 0
        betting_df['home_edge'] = betting_df['home_edge'].replace([np.inf, -np.inf], 0.0)
        betting_df['away_edge'] = betting_df['away_edge'].replace([np.inf, -np.inf], 0.0)
        
        logger.info("Edges calculated successfully")
        
        # Рассчитываем Kelly stake
        logger.info("Calculating Kelly stakes...")
        try:
            # Динамический Kelly как функция edge
            betting_df['home_kelly_stake'] = betting_df.apply(
                lambda row: calculate_kelly_stake(
                    float(model_prob.loc[row.name]),
                    row['home_odds'],
                    dynamic_kelly_fraction(row['home_edge'], kelly_fraction)
                ) if row['home_odds'] > 0 else 0.0,
                axis=1
            )
            betting_df['away_kelly_stake'] = betting_df.apply(
                lambda row: calculate_kelly_stake(
                    1.0 - float(model_prob.loc[row.name]),
                    row['away_odds'],
                    dynamic_kelly_fraction(row['away_edge'], kelly_fraction)
                ) if row['away_odds'] > 0 else 0.0,
                axis=1
            )
            logger.info("Kelly stakes calculated successfully")
        except Exception as e:
            logger.error(f"Failed to calculate Kelly stakes: {e}")
            betting_df['home_kelly_stake'] = 0.0
            betting_df['away_kelly_stake'] = 0.0
        
        # Ограничиваем размер ставки
        betting_df['home_kelly_stake'] = betting_df['home_kelly_stake'].clip(
            min_stake, max_stake
        )
        betting_df['away_kelly_stake'] = betting_df['away_kelly_stake'].clip(
            min_stake, max_stake
        )
        
        # Рассчитываем EV
        logger.info("Calculating expected values...")
        try:
            # Применяем функцию к каждой строке
            betting_df['home_ev'] = betting_df.apply(
                lambda row: expected_value(row['ensemble_prob'], row['home_odds']) 
                if row['home_odds'] > 0 else 0.0, 
                axis=1
            )
            betting_df['away_ev'] = betting_df.apply(
                lambda row: expected_value(1 - row['ensemble_prob'], row['away_odds']) 
                if row['away_odds'] > 0 else 0.0, 
                axis=1
            )
            logger.info("Expected values calculated successfully")
        except Exception as e:
            logger.error(f"Failed to calculate expected values: {e}")
            betting_df['home_ev'] = 0.0
            betting_df['away_ev'] = 0.0
        
        # Рекомендации по ставкам
        logger.info("Creating betting recommendations...")
        betting_df['home_bet'] = (betting_df['home_edge'] >= edge_threshold) & (betting_df['home_odds'] > 0)
        betting_df['away_bet'] = (betting_df['away_edge'] >= edge_threshold) & (betting_df['away_odds'] > 0)
        
        # Суммарная рекомендация
        betting_df['bet_recommendation'] = 'NO_BET'
        
        # Используем numpy для индексации
        home_bet_mask = betting_df['home_bet'].fillna(False).values
        away_bet_mask = betting_df['away_bet'].fillna(False).values
        
        betting_df.loc[home_bet_mask, 'bet_recommendation'] = 'HOME'
        betting_df.loc[away_bet_mask, 'bet_recommendation'] = 'AWAY'
        
        logger.info("Betting recommendations created successfully")
        
        logger.info(f"Calculated betting recommendations for {len(betting_df)} games")
        return betting_df
    
    def save_predictions(self, predictions_df: pd.DataFrame, 
                        filepath: str = "data/processed/predictions.csv") -> None:
        """Сохранение предсказаний в файл"""
        filepath = Path(filepath)
        ensure_dir(filepath.parent)
        
        if filepath.suffix == '.csv':
            predictions_df.to_csv(filepath, index=False)
        elif filepath.suffix == '.parquet':
            predictions_df.to_parquet(filepath, index=False)
        else:
            predictions_df.to_csv(filepath.with_suffix('.csv'), index=False)
        
        logger.info(f"Predictions saved to {filepath}")
    
    def generate_report(self, predictions_df: pd.DataFrame, 
                       output_dir: str = "reports") -> str:
        """Генерация отчета по предсказаниям"""
        logger.info("Generating prediction report")
        
        output_path = Path(output_dir)
        ensure_dir(output_path)
        
        # Основные метрики
        total_games = len(predictions_df)
        
        if 'ensemble_prob' in predictions_df.columns:
            accuracy = (predictions_df['ensemble_pred'] == predictions_df.get('home_win', 0)).mean()
        else:
            accuracy = None
        
        # Статистика по ставкам
        if 'bet_recommendation' in predictions_df.columns:
            bet_stats = predictions_df['bet_recommendation'].value_counts()
            home_bets = len(predictions_df[predictions_df['bet_recommendation'] == 'HOME'])
            away_bets = len(predictions_df[predictions_df['bet_recommendation'] == 'AWAY'])
            no_bets = len(predictions_df[predictions_df['bet_recommendation'] == 'NO_BET'])
        else:
            bet_stats = {}
            home_bets = away_bets = no_bets = 0
        
        # Важность признаков
        feature_importance_summary = {}
        if self.feature_importance:
            for model_name, importance in self.feature_importance.items():
                # Топ-10 признаков
                top_features = sorted(importance.items(), key=lambda x: x[1], reverse=True)[:10]
                feature_importance_summary[model_name] = top_features
        
        # Создаем отчет
        report_content = f"""# WNBA Betting Prediction Report

Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Summary
- **Total Games**: {total_games}
- **Models Used**: {', '.join(self.models.keys())}
- **Features**: {len(self.feature_names)}

## Model Performance
"""
        
        if accuracy is not None:
            report_content += f"- **Accuracy**: {accuracy:.3f}\n"
        
        report_content += f"""
## Betting Recommendations
- **Home Bets**: {home_bets}
- **Away Bets**: {away_bets}
- **No Bets**: {no_bets}
- **Bet Rate**: {(home_bets + away_bets) / total_games:.1%}

## Feature Importance (Top 10)
"""
        
        for model_name, top_features in feature_importance_summary.items():
            report_content += f"\n### {model_name.title()}\n"
            for feature, importance in top_features:
                report_content += f"- {feature}: {importance:.4f}\n"
        
        # Добавляем детальную таблицу предсказаний
        if 'bet_recommendation' in predictions_df.columns:
            report_content += f"""
## Detailed Predictions

| Date | Home Team | Away Team | Model Prob | Home Edge | Kelly Stake | Recommendation |
|------|-----------|-----------|------------|-----------|-------------|----------------|
"""
            
            # Показываем только игры с рекомендациями по ставкам
            betting_games = predictions_df[predictions_df['bet_recommendation'] != 'NO_BET']
            
            for _, row in betting_games.head(20).iterrows():  # Показываем первые 20
                date = row.get('date', 'N/A')
                home_team = row.get('home_team', 'N/A')
                away_team = row.get('away_team', 'N/A')
                model_prob = row.get('ensemble_prob', 0)
                home_edge = row.get('home_edge', 0)
                kelly_stake = row.get('home_kelly_stake', 0)
                recommendation = row.get('bet_recommendation', 'N/A')
                
                report_content += f"| {date} | {home_team} | {away_team} | {model_prob:.3f} | {home_edge:.3f} | {kelly_stake:.3f} | {recommendation} |\n"
        
        # Сохраняем отчет
        report_path = output_path / "prediction_report.md"
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report_content)
        
        logger.info(f"Report generated: {report_path}")
        return str(report_path)

def main():
    """Основная функция CLI"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Make WNBA predictions")
    parser.add_argument("--features", required=True, help="Input features CSV file")
    parser.add_argument("--odds", help="Optional odds CSV file")
    parser.add_argument("--models-dir", default="models", help="Models directory")
    parser.add_argument("--output", default="data/processed/predictions.csv", help="Output predictions file")
    parser.add_argument("--report-dir", default="reports", help="Report output directory")
    parser.add_argument("--config", help="Configuration file (JSON)")
    
    args = parser.parse_args()
    
    # Настраиваем логирование
    logging.basicConfig(level=logging.INFO)
    
    try:
        # Загружаем конфигурацию
        config = {}
        if args.config:
            config = load_json(args.config)
        
        # Загружаем данные
        logger.info(f"Loading features from {args.features}")
        features_df = pd.read_csv(args.features)

        # Фильтруем только матчи, которые еще не начались и в ближайшие 3 дня (включая сегодня)
        try:
            now_ts = pd.Timestamp.now()
            start_day = now_ts.normalize()
            end_day = start_day + pd.Timedelta(days=2)

            if 'date' in features_df.columns:
                features_df['date'] = pd.to_datetime(features_df['date'], errors='coerce')
                date_mask = (features_df['date'] >= start_day) & (features_df['date'] <= end_day)
            else:
                date_mask = pd.Series([True] * len(features_df))

            if 'commence_time' in features_df.columns:
                ct = pd.to_datetime(features_df['commence_time'], errors='coerce')
                not_started_mask = (ct.isna()) | (ct > now_ts)
            else:
                # Если нет точного времени начала, предполагаем, что по дате игра еще не началась сегодня
                not_started_mask = features_df['date'].dt.normalize() >= start_day

            pre_len = len(features_df)
            features_df = features_df[date_mask & not_started_mask].reset_index(drop=True)
            logger.info(f"Filtered upcoming (<=3d) not-started games: {len(features_df)} of {pre_len}")
        except Exception as e:
            logger.warning(f"Could not apply upcoming/not-started filter: {e}")
        
        odds_df = pd.DataFrame()
        if args.odds:
            logger.info(f"Loading odds from {args.odds}")
            odds_df = pd.read_csv(args.odds)
        
        # Создаем predictor
        predictor = WNBAPredictor(args.models_dir)
        
        # Делаем предсказания
        predictions_df = predictor.predict_games(features_df)
        
        if not predictions_df.empty:
            # Рассчитываем рекомендации по ставкам если есть коэффициенты
            if not odds_df.empty:
                predictions_df = predictor.calculate_betting_recommendations(
                    predictions_df, odds_df, config
                )
            
            # Сохраняем предсказания
            predictor.save_predictions(predictions_df, args.output)
            
            # Генерируем отчет
            report_path = predictor.generate_report(predictions_df, args.report_dir)
            
            logger.info(f"Predictions completed successfully: {predictions_df.shape}")
            logger.info(f"Report generated: {report_path}")
        else:
            logger.error("Failed to make predictions")
            return 1
        
        return 0
        
    except Exception as e:
        logger.error(f"Prediction failed: {e}")
        return 1

if __name__ == "__main__":
    exit(main())
