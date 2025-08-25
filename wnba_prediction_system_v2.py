#!/usr/bin/env python3
"""
WNBA Prediction System V2 - Идеальная система прогнозирования WNBA
Основные возможности:
- Парсинг исторических данных из .txt файлов
- Продвинутая инженерия признаков
- ML модели (XGBoost, LightGBM)
- Интеграция с ESPN API и The Odds API
- Структурированный JSON вывод
- Полное логирование
"""

import os
import sys
import json
import logging
import re
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple, Any
import warnings
warnings.filterwarnings('ignore')

# ML библиотеки
try:
    import xgboost as xgb
    import lightgbm as lgb
    from sklearn.model_selection import cross_val_score, train_test_split
    from sklearn.metrics import accuracy_score, classification_report, roc_auc_score
    from sklearn.preprocessing import StandardScaler
    import optuna
    ML_AVAILABLE = True
except ImportError:
    ML_AVAILABLE = False
    print("⚠️ ML библиотеки недоступны. Установите: pip install xgboost lightgbm scikit-learn optuna")

# API библиотеки
try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    API_AVAILABLE = True
except ImportError:
    API_AVAILABLE = False
    print("⚠️ API библиотеки недоступны. Установите: pip install requests")

# Env loader
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

# Настройка логирования
def setup_logging():
    """Настройка логирования для WNBA V2 системы"""
    log_dir = "logs"
    os.makedirs(log_dir, exist_ok=True)
    
    log_file = os.path.join(log_dir, f"wnba_v2_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
    
    logger = logging.getLogger('WNBA_V2')
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')

    # Main rolling log
    fh = logging.FileHandler(log_file, encoding='utf-8')
    fh.setLevel(logging.INFO)
    fh.setFormatter(formatter)
    logger.addHandler(fh)

    # Overhaul log (as per requirements)
    oh = logging.FileHandler(os.path.join(log_dir, 'overhaul.log'), encoding='utf-8')
    oh.setLevel(logging.INFO)
    oh.setFormatter(formatter)
    logger.addHandler(oh)

    # Errors log (as per requirements)
    eh = logging.FileHandler(os.path.join(log_dir, 'errors.log'), encoding='utf-8')
    eh.setLevel(logging.ERROR)
    eh.setFormatter(formatter)
    logger.addHandler(eh)

    # Console
    sh = logging.StreamHandler(sys.stdout)
    sh.setLevel(logging.INFO)
    sh.setFormatter(formatter)
    logger.addHandler(sh)

    return logger

logger = setup_logging()

@dataclass
class WNBAPrediction:
    """Data class для WNBA прогнозов"""
    timestamp: str
    date: str
    home_team: str
    away_team: str
    predicted_winner: str
    winner_probability: float
    over_under_161_5: str
    over_probability: float
    under_probability: float
    expected_total: float
    bookmaker_odds: Dict[str, Any]
    game_id: str
    confidence_level: str

class WNBAHistoricalDataParser:
    """Парсер исторических данных WNBA из .txt файлов"""
    
    def __init__(self):
        self.logger = logging.getLogger('WNBA_V2.Parser')
        
    def parse_txt_file(self, file_path: str) -> pd.DataFrame:
        """Парсинг .txt файла с данными матчей"""
        try:
            self.logger.info(f"Парсинг файла: {file_path}")
            
            # Читаем файл
            df = pd.read_csv(file_path)
            
            # Проверяем структуру
            expected_columns = ['Date', 'Visitor/Neutral', 'PTS', 'Home/Neutral', 'PTS.1', 'Notes']
            if not all(col in df.columns for col in expected_columns):
                self.logger.warning(f"Неожиданная структура файла {file_path}")
                self.logger.info(f"Доступные колонки: {list(df.columns)}")
            
            # Очищаем и переименовываем колонки
            df = df.rename(columns={
                'PTS': 'away_points',
                'PTS.1': 'home_points',
                'Visitor/Neutral': 'away_team',
                'Home/Neutral': 'home_team'
            })
            
            # Обрабатываем даты
            df['date'] = pd.to_datetime(df['Date'], format='%a %b %d %Y', errors='coerce')
            
            # Убираем строки с невалидными датами
            df = df.dropna(subset=['date'])
            
            # Конвертируем очки в числовой формат
            df['away_points'] = pd.to_numeric(df['away_points'], errors='coerce')
            df['home_points'] = pd.to_numeric(df['home_points'], errors='coerce')
            
            # Убираем строки с невалидными очками
            df = df.dropna(subset=['away_points', 'home_points'])
            
            # Добавляем вычисляемые поля
            df['total_points'] = df['away_points'] + df['home_points']
            df['point_differential'] = df['home_points'] - df['away_points']
            df['winner'] = np.where(df['point_differential'] > 0, 'home', 'away')
            df['over_161_5'] = df['total_points'] > 161.5
            
            # Очищаем названия команд
            df['home_team'] = df['home_team'].str.strip()
            df['away_team'] = df['away_team'].str.strip()
            
            # Сортируем по дате
            df = df.sort_values('date').reset_index(drop=True)
            
            self.logger.info(f"Успешно обработано {len(df)} матчей из {file_path}")
            return df
            
        except Exception as e:
            self.logger.error(f"Ошибка при парсинге {file_path}: {str(e)}")
            raise
    
    def load_all_historical_data(self, base_path: str = ".") -> pd.DataFrame:
        """Загрузка всех исторических данных"""
        try:
            self.logger.info("Загрузка всех исторических данных WNBA")
            
            all_data = []
            
            # Ищем только файлы матчей вида YYYY.txt, игнорируя YYYY-players.txt и прочие
            txt_files = [
                f for f in os.listdir(base_path)
                if re.match(r"^\d{4}\.txt$", f)
            ]
            
            for txt_file in sorted(txt_files):
                file_path = os.path.join(base_path, txt_file)
                year_data = self.parse_txt_file(file_path)
                year_data['season'] = txt_file[:4]
                all_data.append(year_data)
            
            if not all_data:
                raise ValueError("Не найдены .txt файлы с данными")
            
            # Объединяем все данные
            combined_data = pd.concat(all_data, ignore_index=True)
            combined_data = combined_data.sort_values('date').reset_index(drop=True)
            
            self.logger.info(f"Всего загружено {len(combined_data)} матчей")
            self.logger.info(f"Период: {combined_data['date'].min()} - {combined_data['date'].max()}")
            
            return combined_data
            
        except Exception as e:
            self.logger.error(f"Ошибка при загрузке исторических данных: {str(e)}")
            raise

class WNBAFeatureEngineer:
    """Продвинутая инженерия признаков для WNBA"""
    
    def __init__(self):
        self.logger = logging.getLogger('WNBA_V2.Features')
        self.team_stats = {}
        
    def calculate_team_statistics(self, games_df: pd.DataFrame) -> Dict[str, Dict]:
        """Вычисление статистики команд"""
        self.logger.info("Вычисление статистики команд")
        
        team_stats = {}
        all_teams = set(games_df['home_team'].unique()) | set(games_df['away_team'].unique())
        
        for team in all_teams:
            # Матчи команды (домашние и выездные)
            home_games = games_df[games_df['home_team'] == team]
            away_games = games_df[games_df['away_team'] == team]
            
            # Объединяем все матчи команды
            team_games = pd.concat([
                home_games[['date', 'home_team', 'away_team', 'home_points', 'away_points', 'total_points']].rename(columns={
                    'home_team': 'team', 'away_team': 'opponent', 'home_points': 'team_points', 'away_points': 'opponent_points'
                }),
                away_games[['date', 'home_team', 'away_team', 'home_points', 'away_points', 'total_points']].rename(columns={
                    'away_team': 'team', 'home_team': 'opponent', 'away_points': 'team_points', 'home_points': 'opponent_points'
                })
            ]).sort_values('date').reset_index(drop=True)
            
            if len(team_games) == 0:
                continue
                
            # Базовая статистика
            team_stats[team] = {
                'total_games': len(team_games),
                'avg_points_scored': team_games['team_points'].mean(),
                'avg_points_allowed': team_games['opponent_points'].mean(),
                'avg_total_points': team_games['total_points'].mean(),
                'std_points_scored': team_games['team_points'].std(),
                'std_points_allowed': team_games['opponent_points'].std(),
                'std_total_points': team_games['total_points'].std()
            }
            
            # W/L статистика
            team_games['result'] = np.where(team_games['team_points'] > team_games['opponent_points'], 'W', 'L')
            wins = (team_games['result'] == 'W').sum()
            team_stats[team]['wins'] = wins
            team_stats[team]['losses'] = len(team_games) - wins
            team_stats[team]['win_rate'] = wins / len(team_games)
            
            # Домашние/выездные статистики
            home_games = home_games[home_games['home_team'] == team]
            away_games = away_games[away_games['away_team'] == team]
            
            if len(home_games) > 0:
                team_stats[team]['home_avg_points'] = home_games['home_points'].mean()
                team_stats[team]['home_avg_allowed'] = home_games['away_points'].mean()
                team_stats[team]['home_wins'] = (home_games['point_differential'] > 0).sum()
                team_stats[team]['home_games'] = len(home_games)
                team_stats[team]['home_win_rate'] = team_stats[team]['home_wins'] / len(home_games)
            else:
                team_stats[team].update({
                    'home_avg_points': np.nan, 'home_avg_allowed': np.nan,
                    'home_wins': 0, 'home_games': 0, 'home_win_rate': 0.0
                })
                
            if len(away_games) > 0:
                team_stats[team]['away_avg_points'] = away_games['away_points'].mean()
                team_stats[team]['away_avg_allowed'] = away_games['home_points'].mean()
                team_stats[team]['away_wins'] = (away_games['point_differential'] < 0).sum()
                team_stats[team]['away_games'] = len(away_games)
                team_stats[team]['away_win_rate'] = team_stats[team]['away_wins'] / len(away_games)
            else:
                team_stats[team].update({
                    'away_avg_points': np.nan, 'away_avg_allowed': np.nan,
                    'away_wins': 0, 'away_games': 0, 'away_win_rate': 0.0
                })
        
        self.team_stats = team_stats
        self.logger.info(f"Статистика вычислена для {len(team_stats)} команд")
        return team_stats
    
    def create_rolling_features(self, games_df: pd.DataFrame, window_sizes: List[int] = [3, 5, 10]) -> pd.DataFrame:
        """Создание скользящих признаков"""
        self.logger.info("Создание скользящих признаков")
        
        features_df = games_df.copy()
        
        for team in set(games_df['home_team'].unique()) | set(games_df['away_team'].unique()):
            # Матчи команды
            team_games = pd.concat([
                games_df[games_df['home_team'] == team][['date', 'home_points', 'away_points', 'point_differential']].rename(columns={
                    'home_points': 'team_points', 'away_points': 'opponent_points', 'point_differential': 'margin'
                }),
                games_df[games_df['away_team'] == team][['date', 'home_points', 'away_points', 'point_differential']].rename(columns={
                    'away_points': 'team_points', 'home_points': 'opponent_points', 'point_differential': 'margin'
                })
            ]).sort_values('date').reset_index(drop=True)
            
            if len(team_games) == 0:
                continue
                
            # Скользящие средние для разных окон
            for window in window_sizes:
                if len(team_games) >= window:
                    # Очки команды
                    features_df.loc[features_df['home_team'] == team, f'{team}_rolling_{window}_points'] = \
                        team_games['team_points'].rolling(window).mean().iloc[-1]
                    features_df.loc[features_df['away_team'] == team, f'{team}_rolling_{window}_points'] = \
                        team_games['team_points'].rolling(window).mean().iloc[-1]
                    
                    # Разрешенные очки
                    features_df.loc[features_df['home_team'] == team, f'{team}_rolling_{window}_allowed'] = \
                        team_games['opponent_points'].rolling(window).mean().iloc[-1]
                    features_df.loc[features_df['away_team'] == team, f'{team}_rolling_{window}_allowed'] = \
                        team_games['opponent_points'].rolling(window).mean().iloc[-1]
                    
                    # Маржа
                    features_df.loc[features_df['home_team'] == team, f'{team}_rolling_{window}_margin'] = \
                        team_games['margin'].rolling(window).mean().iloc[-1]
                    features_df.loc[features_df['away_team'] == team, f'{team}_rolling_{window}_margin'] = \
                        -team_games['margin'].rolling(window).mean().iloc[-1]
                    
                    # Тотал
                    features_df.loc[features_df['home_team'] == team, f'{team}_rolling_{window}_total'] = \
                        (team_games['team_points'] + team_games['opponent_points']).rolling(window).mean().iloc[-1]
                    features_df.loc[features_df['away_team'] == team, f'{team}_rolling_{window}_total'] = \
                        (team_games['team_points'] + team_games['opponent_points']).rolling(window).mean().iloc[-1]
        
        return features_df
    
    def create_match_features(self, home_team: str, away_team: str, games_df: pd.DataFrame) -> Dict[str, float]:
        """Создание признаков для конкретного матча"""
        if not self.team_stats:
            self.calculate_team_statistics(games_df)
        
        features = {}
        
        # Базовая статистика команд
        for team in [home_team, away_team]:
            if team in self.team_stats:
                stats = self.team_stats[team]
                features[f'{team}_avg_points'] = stats.get('avg_points_scored', 0)
                features[f'{team}_avg_allowed'] = stats.get('avg_points_allowed', 0)
                features[f'{team}_win_rate'] = stats.get('win_rate', 0)
                features[f'{team}_total_games'] = stats.get('total_games', 0)
                
                # Домашние/выездные статистики
                if team == home_team:
                    features[f'{team}_home_avg_points'] = stats.get('home_avg_points', 0)
                    features[f'{team}_home_win_rate'] = stats.get('home_win_rate', 0)
                else:
                    features[f'{team}_away_avg_points'] = stats.get('away_avg_points', 0)
                    features[f'{team}_away_win_rate'] = stats.get('away_win_rate', 0)
            else:
                # Значения по умолчанию для новых команд
                features.update({
                    f'{team}_avg_points': 80.0,
                    f'{team}_avg_allowed': 80.0,
                    f'{team}_win_rate': 0.5,
                    f'{team}_total_games': 0
                })
        
        # Различия между командами
        features['points_diff'] = features.get(f'{home_team}_avg_points', 0) - features.get(f'{away_team}_avg_points', 0)
        features['defense_diff'] = features.get(f'{away_team}_avg_allowed', 0) - features.get(f'{home_team}_avg_allowed', 0)
        features['win_rate_diff'] = features.get(f'{home_team}_win_rate', 0) - features.get(f'{away_team}_win_rate', 0)
        
        # Ожидаемый тотал
        features['expected_total'] = features.get(f'{home_team}_avg_points', 0) + features.get(f'{away_team}_avg_points', 0)
        features['over_161_5_probability'] = 1 / (1 + np.exp(-(features['expected_total'] - 161.5) / 10))
        
        # Уверенность в прогнозе
        total_games = features.get(f'{home_team}_total_games', 0) + features.get(f'{away_team}_total_games', 0)
        features['confidence'] = min(1.0, total_games / 20)  # Максимум уверенности при 20+ играх
        
        return features

class WNBAMLModels:
    """ML модели для WNBA прогнозирования"""
    
    def __init__(self):
        self.logger = logging.getLogger('WNBA_V2.ML')
        self.winner_model = None
        self.totals_model = None
        self.winner_scaler = StandardScaler()
        self.totals_scaler = StandardScaler()
        self.winner_feature_names: List[str] = []
        self.totals_feature_names: List[str] = []
        
    def train_winner_model(self, features_df: pd.DataFrame) -> bool:
        """Обучение модели для прогнозирования победителя"""
        try:
            self.logger.info("Обучение модели победителя")
            
            # Подготовка данных
            X = features_df.select_dtypes(include=[np.number]).fillna(0)
            y = (features_df['winner'] == 'home').astype(int)
            
            # Убираем колонки, которые не должны быть в признаках
            exclude_cols = ['away_points', 'home_points', 'total_points', 'point_differential', 'over_161_5']
            X = X.drop(columns=[col for col in exclude_cols if col in X.columns], errors='ignore')
            
            if len(X.columns) == 0:
                self.logger.error("Нет числовых признаков для обучения")
                return False
            
            # Разделение на train/test
            X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
            
            # Масштабирование
            # Сохраняем порядок признаков для инференса
            self.winner_feature_names = list(X.columns)
            
            X_train_scaled = self.winner_scaler.fit_transform(X_train)
            X_test_scaled = self.winner_scaler.transform(X_test)
            
            # XGBoost модель
            self.winner_model = xgb.XGBClassifier(
                n_estimators=100,
                max_depth=6,
                learning_rate=0.1,
                random_state=42,
                eval_metric='logloss'
            )
            
            # Обучение
            self.winner_model.fit(X_train_scaled, y_train)
            
            # Оценка
            y_pred = self.winner_model.predict(X_test_scaled)
            accuracy = accuracy_score(y_test, y_pred)
            auc = roc_auc_score(y_test, self.winner_model.predict_proba(X_test_scaled)[:, 1])
            
            self.logger.info(f"Модель победителя обучена. Accuracy: {accuracy:.3f}, AUC: {auc:.3f}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка при обучении модели победителя: {str(e)}")
            return False
    
    def train_totals_model(self, features_df: pd.DataFrame) -> bool:
        """Обучение модели для прогнозирования Over/Under"""
        try:
            self.logger.info("Обучение модели тоталов")
            
            # Подготовка данных
            X = features_df.select_dtypes(include=[np.number]).fillna(0)
            y = features_df['over_161_5'].astype(int)
            
            # Убираем колонки, которые не должны быть в признаках
            exclude_cols = ['away_points', 'home_points', 'total_points', 'point_differential', 'winner']
            X = X.drop(columns=[col for col in exclude_cols if col in X.columns], errors='ignore')
            
            if len(X.columns) == 0:
                self.logger.error("Нет числовых признаков для обучения")
                return False
            
            # Разделение на train/test
            X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
            
            # Масштабирование
            # Сохраняем порядок признаков для инференса
            self.totals_feature_names = list(X.columns)
            
            X_train_scaled = self.totals_scaler.fit_transform(X_train)
            X_test_scaled = self.totals_scaler.transform(X_test)
            
            # LightGBM модель
            self.totals_model = lgb.LGBMClassifier(
                n_estimators=100,
                max_depth=6,
                learning_rate=0.1,
                random_state=42,
                verbose=-1
            )
            
            # Обучение
            self.totals_model.fit(X_train_scaled, y_train)
            
            # Оценка
            y_pred = self.totals_model.predict(X_test_scaled)
            accuracy = accuracy_score(y_test, y_pred)
            auc = roc_auc_score(y_test, self.totals_model.predict_proba(X_test_scaled)[:, 1])
            
            self.logger.info(f"Модель тоталов обучена. Accuracy: {accuracy:.3f}, AUC: {auc:.3f}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка при обучении модели тоталов: {str(e)}")
            return False
    
    def predict_winner(self, features: Dict[str, float]) -> Tuple[str, float, float]:
        """Прогнозирование победителя"""
        if self.winner_model is None:
            # Fallback на простую логику
            home_win_rate = features.get('home_team_win_rate', 0.5)
            away_win_rate = features.get('away_team_win_rate', 0.5)
            
            home_prob = home_win_rate / (home_win_rate + away_win_rate)
            away_prob = 1 - home_prob
            
            winner = 'home' if home_prob > away_prob else 'away'
            return winner, home_prob, away_prob
        
        try:
            # Преобразуем признаки в вектор согласно обучающим колонкам
            if not self.winner_feature_names:
                raise ValueError("Winner feature names are not set")
            vector_values = []
            for col in self.winner_feature_names:
                vector_values.append(float(features.get(col, 0.0)))
            feature_vector = np.array([vector_values], dtype=float)
            feature_vector_scaled = self.winner_scaler.transform(feature_vector)
            
            # Прогноз
            probs = self.winner_model.predict_proba(feature_vector_scaled)[0]
            home_prob, away_prob = probs[1], probs[0]  # XGBoost порядок
            
            winner = 'home' if home_prob > away_prob else 'away'
            return winner, home_prob, away_prob
            
        except Exception as e:
            self.logger.error(f"Ошибка при прогнозировании победителя: {str(e)}")
            # Fallback
            home_win_rate = features.get('home_team_win_rate', 0.5)
            away_win_rate = features.get('away_team_win_rate', 0.5)
            
            home_prob = home_win_rate / (home_win_rate + away_win_rate)
            away_prob = 1 - home_prob
            
            winner = 'home' if home_prob > away_prob else 'away'
            return winner, home_prob, away_prob
    
    def predict_totals(self, features: Dict[str, float]) -> Tuple[str, float, float, float]:
        """Прогнозирование Over/Under"""
        if self.totals_model is None:
            # Fallback на простую логику
            expected_total = features.get('expected_total', 161.5)
            over_prob = 1 / (1 + np.exp(-(expected_total - 161.5) / 10))
            under_prob = 1 - over_prob
            
            prediction = 'Over' if over_prob > under_prob else 'Under'
            return prediction, over_prob, under_prob, expected_total
        
        try:
            # Преобразуем признаки в вектор согласно обучающим колонкам
            if not self.totals_feature_names:
                raise ValueError("Totals feature names are not set")
            vector_values = []
            for col in self.totals_feature_names:
                vector_values.append(float(features.get(col, 0.0)))
            feature_vector = np.array([vector_values], dtype=float)
            feature_vector_scaled = self.totals_scaler.transform(feature_vector)
            
            # Прогноз
            probs = self.totals_model.predict_proba(feature_vector_scaled)[0]
            under_prob, over_prob = probs[0], probs[1]  # LightGBM порядок
            
            prediction = 'Over' if over_prob > under_prob else 'Under'
            expected_total = features.get('expected_total', 161.5)
            
            return prediction, over_prob, under_prob, expected_total
            
        except Exception as e:
            self.logger.error(f"Ошибка при прогнозировании тоталов: {str(e)}")
            # Fallback
            expected_total = features.get('expected_total', 161.5)
            over_prob = 1 / (1 + np.exp(-(expected_total - 161.5) / 10))
            under_prob = 1 - over_prob
            
            prediction = 'Over' if over_prob > under_prob else 'Under'
            return prediction, over_prob, under_prob, expected_total

class WNBAAPIManager:
    """Менеджер API для WNBA данных"""
    
    def __init__(self):
        self.logger = logging.getLogger('WNBA_V2.API')
        self.session = self._create_session()
        self.odds_api_key = os.getenv('ODDS_API_KEY', '').strip()
        self.odds_base_url = 'https://api.the-odds-api.com/v4/sports'
        
    def _create_session(self) -> requests.Session:
        """Создание сессии с retry логикой"""
        session = requests.Session()
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session
    
    def get_wnba_schedule(self, start_date: str, end_date: str) -> List[Dict]:
        """Получение расписания WNBA из ESPN API"""
        try:
            self.logger.info(f"Получение расписания WNBA с {start_date} по {end_date}")
            
            # ESPN API для WNBA
            url = "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard"
            params = {
                'dates': f"{start_date}-{end_date}",
                'limit': 100
            }
            
            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            games = []
            
            if 'events' in data:
                for event in data['events']:
                    try:
                        game = {
                            'id': event.get('id', ''),
                            'date': event.get('date', ''),
                            'name': event.get('name', ''),
                            'status': event.get('status', {}).get('type', {}).get('name', ''),
                            'home_team': '',
                            'away_team': '',
                            'home_score': None,
                            'away_score': None
                        }
                        
                        # Извлекаем команды
                        if 'competitions' in event and len(event['competitions']) > 0:
                            competition = event['competitions'][0]
                            if 'competitors' in competition:
                                for competitor in competition['competitors']:
                                    if competitor.get('homeAway') == 'home':
                                        game['home_team'] = competitor.get('team', {}).get('name', '')
                                        game['home_score'] = competitor.get('score', None)
                                    else:
                                        game['away_team'] = competitor.get('team', {}).get('name', '')
                                        game['away_score'] = competitor.get('score', None)
                        
                        games.append(game)
                        
                    except Exception as e:
                        self.logger.warning(f"Ошибка при обработке события: {str(e)}")
                        continue
            
            self.logger.info(f"Получено {len(games)} игр из ESPN API")
            return games
            
        except Exception as e:
            self.logger.error(f"Ошибка при получении расписания WNBA: {str(e)}")
            return []
    
    def get_bookmaker_odds(self, home_team: str, away_team: str) -> Dict[str, Any]:
        """Получение коэффициентов букмекеров из The Odds API. Без симуляций, NA при недоступности."""
        try:
            self.logger.info(f"Получение коэффициентов для {away_team} @ {home_team}")

            if not self.odds_api_key:
                self.logger.error("ODDS_API_KEY не задан в .env. Возвращаю NA.")
                return {
                    'home_moneyline': 'NA', 'away_moneyline': 'NA',
                    'over_161_5': 'NA', 'under_161_5': 'NA',
                    'spread': 'NA', 'spread_odds': 'NA', 'bookmaker': 'NA'
                }

            url = f"{self.odds_base_url}/basketball_wnba/odds"
            params = {
                'apiKey': self.odds_api_key,
                'regions': 'us',
                'markets': 'h2h,spreads,totals',
                'oddsFormat': 'decimal'
            }
            resp = self.session.get(url, params=params, timeout=15)
            resp.raise_for_status()
            odds_data = resp.json()

            def norm(name: str) -> str:
                return (name or '').lower().replace('.', '').replace('-', ' ').strip()

            home_n, away_n = norm(home_team), norm(away_team)

            best = None
            for game in odds_data:
                g_home = norm(game.get('home_team', ''))
                g_away = norm(game.get('away_team', ''))
                if ({home_n, away_n} == {g_home, g_away}):
                    bookmakers = game.get('bookmakers', [])
                    for bk in bookmakers:
                        markets = {m.get('key'): m for m in bk.get('markets', [])}
                        out = {
                            'home_moneyline': 'NA',
                            'away_moneyline': 'NA',
                            'over_161_5': 'NA',
                            'under_161_5': 'NA',
                            'spread': 'NA',
                            'spread_odds': 'NA',
                            'bookmaker': bk.get('title', 'NA')
                        }
                        # h2h
                        if 'h2h' in markets:
                            for outcome in markets['h2h'].get('outcomes', []):
                                name = norm(outcome.get('name', ''))
                                price = outcome.get('price')
                                if name == home_n:
                                    out['home_moneyline'] = price
                                elif name == away_n:
                                    out['away_moneyline'] = price
                        # spreads
                        if 'spreads' in markets:
                            for outcome in markets['spreads'].get('outcomes', []):
                                name = norm(outcome.get('name', ''))
                                if name == home_n:
                                    out['spread'] = outcome.get('point', 'NA')
                                    out['spread_odds'] = outcome.get('price', 'NA')
                                    break
                        # totals
                        if 'totals' in markets:
                            for outcome in markets['totals'].get('outcomes', []):
                                point = outcome.get('point')
                                price = outcome.get('price')
                                if point is None:
                                    continue
                                try:
                                    if abs(float(point) - 161.5) < 0.6:
                                        # Map over/under
                                        if str(outcome.get('name', '')).lower().startswith('over'):
                                            out['over_161_5'] = price
                                        elif str(outcome.get('name', '')).lower().startswith('under'):
                                            out['under_161_5'] = price
                                except Exception:
                                    continue
                        best = out
                        break
                if best:
                    break

            if not best:
                # Попробуем всё же вернуть ближайшую линию тотала и базовые moneyline, если матч найден без строгого совпадения имён
                try:
                    closest = None
                    for game in odds_data:
                        bookmakers = game.get('bookmakers', [])
                        for bk in bookmakers:
                            markets = {m.get('key'): m for m in bk.get('markets', [])}
                            out = {
                                'home_moneyline': 'NA', 'away_moneyline': 'NA',
                                'over_161_5': 'NA', 'under_161_5': 'NA',
                                'spread': 'NA', 'spread_odds': 'NA', 'bookmaker': bk.get('title', 'NA'),
                                'total_line': 'NA'
                            }
                            # h2h (без жёсткого матчинга имён)
                            if 'h2h' in markets:
                                for outcome in markets['h2h'].get('outcomes', []):
                                    if 'home_team' in game and outcome.get('name') == game['home_team']:
                                        out['home_moneyline'] = outcome.get('price', 'NA')
                                    if 'away_team' in game and outcome.get('name') == game['away_team']:
                                        out['away_moneyline'] = outcome.get('price', 'NA')
                            # totals: ближайшая к 161.5
                            closest_diff = 1e9
                            if 'totals' in markets:
                                for outcome in markets['totals'].get('outcomes', []):
                                    point = outcome.get('point')
                                    if point is None:
                                        continue
                                    try:
                                        diff = abs(float(point) - 161.5)
                                        if diff < closest_diff:
                                            closest_diff = diff
                                            out['total_line'] = float(point)
                                            name = str(outcome.get('name', '')).lower()
                                            price = outcome.get('price')
                                            # сброс
                                            out['over_161_5'] = 'NA'
                                            out['under_161_5'] = 'NA'
                                            if name.startswith('over'):
                                                out['over_161_5'] = price
                                            elif name.startswith('under'):
                                                out['under_161_5'] = price
                                    except Exception:
                                        continue
                            closest = out
                            break
                        if closest:
                            break
                    if closest:
                        return closest
                except Exception:
                    pass
                self.logger.warning("Не найдено совпадение в The Odds API, возвращаю NA")
                return {
                    'home_moneyline': 'NA', 'away_moneyline': 'NA',
                    'over_161_5': 'NA', 'under_161_5': 'NA',
                    'spread': 'NA', 'spread_odds': 'NA', 'bookmaker': 'NA'
                }
            return best

        except Exception as e:
            self.logger.error(f"Ошибка при получении коэффициентов: {str(e)}")
            return {
                'home_moneyline': 'NA', 'away_moneyline': 'NA',
                'over_161_5': 'NA', 'under_161_5': 'NA',
                'spread': 'NA', 'spread_odds': 'NA', 'bookmaker': 'NA'
            }

class WNBAPredictionSystemV2:
    """Основная система WNBA V2"""
    
    def __init__(self):
        self.logger = logging.getLogger('WNBA_V2.System')
        self.parser = WNBAHistoricalDataParser()
        self.feature_engineer = WNBAFeatureEngineer()
        self.ml_models = WNBAMLModels()
        self.api_manager = WNBAAPIManager()
        self.historical_data: Optional[pd.DataFrame] = None
        
        # Создаем необходимые директории
        os.makedirs('data', exist_ok=True)
        os.makedirs('logs', exist_ok=True)
        
        # Файл для прогнозов
        self.predictions_file = 'data/wnba_predictions_v2.json'
        self._initialize_predictions_file()
        
        self.logger.info("WNBA Prediction System V2 инициализирована")
    
    def _initialize_predictions_file(self):
        """Инициализация файла прогнозов"""
        if not os.path.exists(self.predictions_file):
            initial_data = {
                'system_info': {
                    'name': 'WNBA Prediction System V2',
                    'version': '2.0.0',
                    'created_at': datetime.now().isoformat()
                },
                'predictions': []
            }
            
            with open(self.predictions_file, 'w', encoding='utf-8') as f:
                json.dump(initial_data, f, ensure_ascii=False, indent=2)
            
            self.logger.info(f"Файл прогнозов инициализирован: {self.predictions_file}")
    
    def load_and_prepare_data(self) -> pd.DataFrame:
        """Загрузка и подготовка данных"""
        self.logger.info("Загрузка и подготовка данных")
        
        try:
            # Загружаем исторические данные
            historical_data = self.parser.load_all_historical_data()
            
            # Вычисляем статистику команд
            self.feature_engineer.calculate_team_statistics(historical_data)
            
            # Создаем скользящие признаки
            features_data = self.feature_engineer.create_rolling_features(historical_data)
            
            # Кэшируем исторические данные для последующего использования (генерация матчей)
            self.historical_data = historical_data
            self.logger.info(f"Данные подготовлены: {len(features_data)} матчей")
            return features_data
            
        except Exception as e:
            self.logger.error(f"Ошибка при подготовке данных: {str(e)}")
            raise
    
    def train_models(self, features_data: pd.DataFrame) -> bool:
        """Обучение ML моделей"""
        self.logger.info("Обучение ML моделей")
        
        try:
            # Обучаем модель победителя
            winner_success = self.ml_models.train_winner_model(features_data)
            
            # Обучаем модель тоталов
            totals_success = self.ml_models.train_totals_model(features_data)
            
            if winner_success and totals_success:
                self.logger.info("Все модели успешно обучены")
                return True
            else:
                self.logger.warning("Не все модели обучены успешно")
                return False
                
        except Exception as e:
            self.logger.error(f"Ошибка при обучении моделей: {str(e)}")
            return False
    
    def generate_predictions(self, start_date: str, end_date: str) -> List[WNBAPrediction]:
        """Генерация прогнозов для указанного периода"""
        self.logger.info(f"Генерация прогнозов с {start_date} по {end_date}")
        
        try:
            # Получаем расписание
            schedule = self.api_manager.get_wnba_schedule(start_date, end_date)
            
            if not schedule:
                self.logger.warning("Расписание не получено")
                return []
            
            predictions = []
            
            # Используем кэш исторических данных
            if self.historical_data is None:
                self.historical_data = self.parser.load_all_historical_data()

            for game in schedule:
                try:
                    # Создаем признаки для матча
                    features = self.feature_engineer.create_match_features(
                        game['home_team'], game['away_team'], 
                        self.historical_data
                    )
                    
                    # Прогнозируем победителя
                    winner, home_prob, away_prob = self.ml_models.predict_winner(features)
                    
                    # Прогнозируем тоталы
                    totals_pred, over_prob, under_prob, expected_total = self.ml_models.predict_totals(features)
                    
                    # Получаем коэффициенты
                    odds = self.api_manager.get_bookmaker_odds(game['home_team'], game['away_team'])
                    
                    # Определяем уровень уверенности
                    confidence = self._determine_confidence_level(features)
                    
                    # Создаем прогноз
                    prediction = WNBAPrediction(
                        timestamp=datetime.now().isoformat(),
                        date=game['date'][:10],  # YYYY-MM-DD
                        home_team=game['home_team'],
                        away_team=game['away_team'],
                        predicted_winner=game['home_team'] if winner == 'home' else game['away_team'],
                        winner_probability=max(home_prob, away_prob),
                        over_under_161_5=totals_pred,
                        over_probability=over_prob,
                        under_probability=under_prob,
                        expected_total=expected_total,
                        bookmaker_odds=odds,
                        game_id=game['id'],
                        confidence_level=confidence
                    )
                    
                    predictions.append(prediction)
                    
                except Exception as e:
                    self.logger.error(f"Ошибка при создании прогноза для {game.get('name', 'Unknown')}: {str(e)}")
                    continue
            
            self.logger.info(f"Создано {len(predictions)} прогнозов")
            return predictions
            
        except Exception as e:
            self.logger.error(f"Ошибка при генерации прогнозов: {str(e)}")
            return []
    
    def _determine_confidence_level(self, features: Dict[str, float]) -> str:
        """Определение уровня уверенности в прогнозе"""
        confidence_score = features.get('confidence', 0.5)
        
        if confidence_score >= 0.8:
            return 'High'
        elif confidence_score >= 0.6:
            return 'Medium'
        else:
            return 'Low'
    
    def save_predictions(self, predictions: List[WNBAPrediction]):
        """Сохранение прогнозов в JSON файл"""
        try:
            self.logger.info(f"Сохранение {len(predictions)} прогнозов")
            
            # Конвертер numpy -> native Python
            def to_native(obj):
                if isinstance(obj, np.generic):
                    return obj.item()
                if isinstance(obj, np.ndarray):
                    return obj.tolist()
                if isinstance(obj, dict):
                    return {k: to_native(v) for k, v in obj.items()}
                if isinstance(obj, list):
                    return [to_native(v) for v in obj]
                return obj

            # Читаем существующие данные с защитой от повреждений
            data = None
            if os.path.exists(self.predictions_file):
                try:
                    with open(self.predictions_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                except Exception as e:
                    self.logger.error(f"Ошибка чтения существующего JSON, будет переинициализация: {e}")
            if not data:
                data = {
                    'system_info': {
                        'name': 'WNBA Prediction System V2',
                        'version': '2.0.0',
                        'created_at': datetime.now().isoformat()
                    },
                    'predictions': []
                }
            
            # Фильтрация по порогу 60%
            filtered = []
            for prediction in predictions:
                if float(prediction.winner_probability) >= 0.60:
                    filtered.append(prediction)

            # Добавляем новые прогнозы
            for prediction in filtered:
                native_pred = to_native(asdict(prediction))
                data['predictions'].append(native_pred)
            
            # Обновляем метаданные
            data['last_updated'] = datetime.now().isoformat()
            data['total_predictions'] = len(data['predictions'])
            
            # Сохраняем
            with open(self.predictions_file, 'w', encoding='utf-8') as f:
                json.dump(to_native(data), f, ensure_ascii=False, indent=2)

            # Также сохраняем/аппендим XLSX
            xlsx_path = os.path.join('data', 'wnba_predictions_v2.xlsx')
            new_rows = [to_native(asdict(p)) for p in filtered]
            new_df = pd.DataFrame(new_rows)
            if os.path.exists(xlsx_path):
                try:
                    old_df = pd.read_excel(xlsx_path)
                    out_df = pd.concat([old_df, new_df], ignore_index=True)
                except Exception:
                    out_df = new_df
            else:
                out_df = new_df
            out_df.to_excel(xlsx_path, index=False)
            
            self.logger.info(f"Прогнозы сохранены в {self.predictions_file}")
            
        except Exception as e:
            self.logger.error(f"Ошибка при сохранении прогнозов: {str(e)}")
    
    def run_full_pipeline(self, start_date: str, end_date: str) -> bool:
        """Запуск полного пайплайна"""
        try:
            self.logger.info("Запуск полного пайплайна WNBA V2")
            
            # 1. Загрузка и подготовка данных
            features_data = self.load_and_prepare_data()
            
            # 2. Обучение моделей
            if not self.train_models(features_data):
                self.logger.warning("Модели не обучены, используем fallback логику")
            
            # 3. Генерация прогнозов
            predictions = self.generate_predictions(start_date, end_date)
            
            if not predictions:
                self.logger.error("Прогнозы не сгенерированы")
                return False
            
            # 4. Сохранение результатов
            self.save_predictions(predictions)
            
            self.logger.info("Полный пайплайн завершен успешно")
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка в полном пайплайне: {str(e)}")
            return False

def main():
    """Основная функция"""
    print("🏀 WNBA Prediction System V2")
    print("=" * 50)
    
    # Проверяем доступность ML библиотек
    if not ML_AVAILABLE:
        print("❌ ML библиотеки недоступны")
        print("Установите: pip install xgboost lightgbm scikit-learn optuna")
        return
    
    if not API_AVAILABLE:
        print("❌ API библиотеки недоступны")
        print("Установите: pip install requests")
        return
    
    try:
        # Инициализируем систему
        system = WNBAPredictionSystemV2()
        
        # Определяем период для прогнозов (по умолчанию следующие 3 дня)
        horizon_days = int(os.getenv('PREDICTION_DAYS', '3'))
        today = datetime.now()
        start_date = today.strftime('%Y%m%d')
        end_date = (today + timedelta(days=horizon_days)).strftime('%Y%m%d')
        
        print(f"📅 Генерация прогнозов с {start_date} по {end_date}")
        
        # Запускаем полный пайплайн
        success = system.run_full_pipeline(start_date, end_date)
        
        if success:
            print("✅ Прогнозы успешно сгенерированы!")
            print(f"📁 Результаты сохранены в: {system.predictions_file}")
        else:
            print("❌ Ошибка при генерации прогнозов")
            print("Проверьте логи для деталей")
        
    except Exception as e:
        print(f"❌ Критическая ошибка: {str(e)}")
        print("Проверьте логи для деталей")

if __name__ == "__main__":
    main()
