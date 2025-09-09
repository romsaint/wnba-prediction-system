"""
Модуль для инженерии признаков WNBA
"""

import logging
from typing import Dict, List, Optional, Tuple, Any
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path

from utils import (
    calculate_elo_rating, normalize_team_name, log_execution_time,
    set_random_seed
)

logger = logging.getLogger(__name__)

class WNBAFeatureEngineer:
    """Класс для инженерии признаков WNBA"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        
        # Параметры Elo
        self.elo_k_factor = self.config.get("ELO_K_FACTOR", 20.0)
        self.elo_home_advantage = self.config.get("ELO_HOME_ADVANTAGE", 60.0)
        
        # Окна для rolling features
        self.rolling_windows = self.config.get("ROLLING_WINDOWS", [1, 3, 5, 10])
        
        # Минимальные минуты игрока
        self.min_player_minutes = self.config.get("MIN_PLAYER_MINUTES", 10)
        
        # Устанавливаем seed для воспроизводимости
        set_random_seed(self.config.get("RANDOM_SEED", 42))
        
        # Словарь Elo рейтингов команд
        self.elo_ratings = {}
        
        # Кеш для rolling features
        self.rolling_cache = {}
    
    @log_execution_time
    def create_features(self, games_df: pd.DataFrame, odds_df: Optional[pd.DataFrame] = None, require_target: bool = True) -> pd.DataFrame:
        """Создание всех признаков"""
        logger.info("Creating features for WNBA games")
        
        if games_df.empty:
            logger.warning("Empty games dataframe provided")
            return pd.DataFrame()
        
        # Копируем данные
        df = games_df.copy()
        
        # Сортируем по дате
        df['date'] = pd.to_datetime(df['date'])
        df = df.sort_values('date').reset_index(drop=True)
        
        # Создаем базовые признаки
        df = self._create_basic_features(df)
        
        # Создаем Elo рейтинги
        df = self._create_elo_features(df)
        
        # Создаем rolling/EWMA features
        df = self._create_rolling_features(df)
        
        # Создаем head-to-head features
        df = self._create_head_to_head_features(df)
        
        # Создаем временные признаки
        df = self._create_temporal_features(df)
        
        # Создаем признаки коэффициентов если доступны
        if odds_df is not None and not odds_df.empty:
            df = self._create_odds_features(df, odds_df)
        
        # Создаем признаки разницы между командами
        df = self._create_difference_features(df)
        
        # Очищаем и нормализуем признаки
        df = self._clean_and_normalize_features(df, require_target=require_target)
        
        logger.info(f"Created {len(df.columns)} features for {len(df)} games")
        return df
    
    def _create_basic_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Создание базовых признаков"""
        logger.info("Creating basic features")
        
        # Бинарные признаки
        df['is_home'] = 1
        df['is_away'] = 0
        
        # Сезонные признаки
        df['season'] = df['date'].dt.year
        df['month'] = df['date'].dt.month
        df['day_of_week'] = df['date'].dt.dayofweek
        
        # ВАЖНО: удаляем пост-матчевые признаки, чтобы исключить утечки (используем только исторические значения через rolling/EWMA)
        # Эти поля (очки/результат текущего матча) нельзя использовать как входы, оставляем их только если нужен target.
        # Здесь оставим целевой столбец 'home_win' как метку; явные производные по очкам не формируем.
        if 'home_win' in df.columns:
            df['home_win'] = df['home_win'].astype(int)
        # Поля с очками текущей игры не должны участвовать в признаках напрямую
        # Они будут использованы только при построении исторических агрегатов с shift(1)
        
        return df
    
    def _create_elo_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Создание Elo рейтингов"""
        logger.info("Creating Elo features")
        
        # Инициализируем рейтинги
        teams = set(df['home_team'].unique()) | set(df['away_team'].unique())
        for team in teams:
            if team not in self.elo_ratings:
                self.elo_ratings[team] = 1500.0
        
        # Проходим по матчам и обновляем рейтинги
        elo_features = []
        
        for idx, row in df.iterrows():
            home_team = row['home_team']
            away_team = row['away_team']
            home_win = row['home_win']
            
            # Текущие рейтинги
            home_rating = self.elo_ratings[home_team]
            away_rating = self.elo_ratings[away_team]
            
            # Ожидаемая вероятность победы домашней команды
            expected_home_win = 1 / (1 + 10 ** ((away_rating - home_rating - self.elo_home_advantage) / 400))
            
            # Сохраняем признаки
            elo_features.append({
                'elo_home_rating': home_rating,
                'elo_away_rating': away_rating,
                'elo_home_win_prob': expected_home_win,
                'elo_away_win_prob': 1 - expected_home_win,
                'elo_rating_diff': home_rating - away_rating,
                'elo_home_advantage': self.elo_home_advantage
            })
            
            # Обновляем рейтинги
            if home_win:
                result = 1.0
            else:
                result = 0.0
            
            new_home_rating = calculate_elo_rating(
                home_rating, away_rating, result, 
                self.elo_k_factor, self.elo_home_advantage
            )
            new_away_rating = calculate_elo_rating(
                away_rating, home_rating, 1 - result, 
                self.elo_k_factor, 0  # Гостевая команда без преимущества
            )
            
            self.elo_ratings[home_team] = new_home_rating
            self.elo_ratings[away_team] = new_away_rating
        
        # Добавляем Elo признаки к основному DataFrame
        elo_df = pd.DataFrame(elo_features)
        df = pd.concat([df, elo_df], axis=1)
        
        return df
    
    def _create_rolling_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Создание rolling features"""
        logger.info("Creating rolling features")
        
        # Группируем по командам
        rolling_features = []
        
        for team in df['home_team'].unique():
            # Получаем все матчи команды (домашние и гостевые)
            team_games = []
            
            # Домашние матчи
            home_games = df[df['home_team'] == team].copy()
            home_games['team'] = team
            home_games['is_team_home'] = True
            home_games['team_pts_scored'] = home_games['home_pts']
            home_games['team_pts_allowed'] = home_games['away_pts']
            home_games['team_win'] = home_games['home_win']
            team_games.append(home_games)
            
            # Гостевые матчи
            away_games = df[df['away_team'] == team].copy()
            away_games['team'] = team
            away_games['is_team_home'] = False
            away_games['team_pts_scored'] = away_games['away_pts']
            away_games['team_pts_allowed'] = away_games['home_pts']
            away_games['team_win'] = 1 - away_games['home_win']
            team_games.append(away_games)
            
            if team_games:
                team_df = pd.concat(team_games, ignore_index=True)
                team_df = team_df.sort_values('date').reset_index(drop=True)
                
                # Создаем rolling features для разных окон
                for window in self.rolling_windows:
                    if len(team_df) >= window:
                        # Rolling средние (смещаем на 1, чтобы исключить текущую игру и утечки)
                        team_df[f'rolling_{window}_pts_scored'] = team_df['team_pts_scored'].shift(1).rolling(window).mean()
                        team_df[f'rolling_{window}_pts_allowed'] = team_df['team_pts_allowed'].shift(1).rolling(window).mean()
                        team_df[f'rolling_{window}_win_rate'] = team_df['team_win'].shift(1).rolling(window).mean()
                        
                        # Rolling стандартные отклонения (также сдвигаем)
                        team_df[f'rolling_{window}_pts_scored_std'] = team_df['team_pts_scored'].shift(1).rolling(window).std()
                        team_df[f'rolling_{window}_pts_allowed_std'] = team_df['team_pts_allowed'].shift(1).rolling(window).std()
                        
                        # Rolling total points
                        team_df[f'rolling_{window}_total_pts'] = (
                            (team_df['team_pts_scored'].shift(1) + team_df['team_pts_allowed'].shift(1)).rolling(window).mean()
                        )

                # EWMA (экспоненциально взвешенные средние) — более чувствительны к последним играм
                # Используем halflife из конфигурации, по умолчанию 3
                halflife = float(self.config.get("EWM_HALFLIFE", 3))
                if len(team_df) >= 2:
                    # Сдвигаем на 1, чтобы не использовать текущую игру
                    shifted_scored = team_df['team_pts_scored'].shift(1)
                    shifted_allowed = team_df['team_pts_allowed'].shift(1)
                    shifted_win = team_df['team_win'].shift(1)
                    team_df['ewm_pts_scored'] = shifted_scored.ewm(halflife=halflife, adjust=False, min_periods=1).mean()
                    team_df['ewm_pts_allowed'] = shifted_allowed.ewm(halflife=halflife, adjust=False, min_periods=1).mean()
                    team_df['ewm_win_rate'] = shifted_win.ewm(halflife=halflife, adjust=False, min_periods=1).mean()
                
                rolling_features.append(team_df)
        
        if rolling_features:
            rolling_df = pd.concat(rolling_features, ignore_index=True)
            
            # Объединяем с основным DataFrame
            df = df.merge(
                rolling_df[['date', 'team', 'is_team_home'] + 
                          [col for col in rolling_df.columns if col.startswith('rolling_') or col.startswith('ewm_')]],
                left_on=['date', 'home_team'],
                right_on=['date', 'team'],
                how='left',
                suffixes=('', '_home')
            )
            
            df = df.merge(
                rolling_df[['date', 'team', 'is_team_home'] + 
                          [col for col in rolling_df.columns if col.startswith('rolling_') or col.startswith('ewm_')]],
                left_on=['date', 'away_team'],
                right_on=['date', 'team'],
                how='left',
                suffixes=('', '_away')
            )
            
            # Убираем дублирующиеся колонки
            df = df.drop(['team', 'team_away', 'is_team_home', 'is_team_home_away'], axis=1, errors='ignore')
        
        return df
    
    def _create_head_to_head_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Создание head-to-head признаков"""
        logger.info("Creating head-to-head features")
        
        # Создаем пары команд
        df['team_pair'] = df.apply(
            lambda x: tuple(sorted([x['home_team'], x['away_team']])), axis=1
        )
        
        # Группируем по парам команд
        h2h_features = []
        
        for pair in df['team_pair'].unique():
            pair_games = df[df['team_pair'] == pair].copy()
            pair_games = pair_games.sort_values('date').reset_index(drop=True)
            
            for idx, row in pair_games.iterrows():
                if idx == 0:
                    # Первая встреча
                    h2h_features.append({
                        'h2h_home_wins': 0,
                        'h2h_away_wins': 0,
                        'h2h_home_avg_pts': 0,
                        'h2h_away_avg_pts': 0,
                        'h2h_total_games': 0
                    })
                else:
                    # Предыдущие встречи
                    prev_games = pair_games.iloc[:idx]
                    
                    # Считаем победы
                    home_wins = 0
                    away_wins = 0
                    home_pts = []
                    away_pts = []
                    
                    for _, prev_row in prev_games.iterrows():
                        if prev_row['home_team'] == row['home_team']:
                            if prev_row['home_win']:
                                home_wins += 1
                            home_pts.append(prev_row['home_pts'])
                            away_pts.append(prev_row['away_pts'])
                        else:
                            if not prev_row['home_win']:
                                away_wins += 1
                            home_pts.append(prev_row['away_pts'])
                            away_pts.append(prev_row['home_pts'])
                    
                    h2h_features.append({
                        'h2h_home_wins': home_wins,
                        'h2h_away_wins': away_wins,
                        'h2h_home_avg_pts': np.mean(home_pts) if home_pts else 0,
                        'h2h_away_avg_pts': np.mean(away_pts) if away_pts else 0,
                        'h2h_total_games': len(prev_games)
                    })
        
        if h2h_features:
            h2h_df = pd.DataFrame(h2h_features)
            df = pd.concat([df, h2h_df], axis=1)
        
        # Убираем временную колонку
        df = df.drop('team_pair', axis=1, errors='ignore')
        
        return df
    
    def _create_temporal_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Создание временных признаков"""
        logger.info("Creating temporal features")
        
        # Дни отдыха
        df['home_rest_days'] = 0
        df['away_rest_days'] = 0
        
        for team in df['home_team'].unique():
            # Домашние матчи
            home_games = df[df['home_team'] == team].sort_values('date')
            for i in range(1, len(home_games)):
                days_diff = (home_games.iloc[i]['date'] - home_games.iloc[i-1]['date']).days
                df.loc[home_games.index[i], 'home_rest_days'] = days_diff
            
            # Гостевые матчи
            away_games = df[df['away_team'] == team].sort_values('date')
            for i in range(1, len(away_games)):
                days_diff = (away_games.iloc[i]['date'] - away_games.iloc[i-1]['date']).days
                df.loc[away_games.index[i], 'away_rest_days'] = days_diff
        
        # Back-to-back игры
        df['home_back_to_back'] = (df['home_rest_days'] == 1).astype(int)
        df['away_back_to_back'] = (df['away_rest_days'] == 1).astype(int)
        
        # День недели (0=понедельник, 6=воскресенье)
        df['day_of_week'] = df['date'].dt.dayofweek
        
        # Месяц сезона
        df['month'] = df['date'].dt.month
        
        # Сезонные периоды
        df['season_period'] = df['month'].apply(
            lambda x: 'early' if x in [5, 6] else 'mid' if x in [7, 8] else 'late'
        )
        
        return df
    
    def _create_odds_features(self, df: pd.DataFrame, odds_df: pd.DataFrame) -> pd.DataFrame:
        """Создание признаков коэффициентов"""
        logger.info("Creating odds features")
        
        # Нормализуем названия команд в odds_df
        odds_df = odds_df.copy()
        odds_df['home_team_norm'] = odds_df['home_team'].apply(normalize_team_name)
        odds_df['away_team_norm'] = odds_df['away_team'].apply(normalize_team_name)
        
        # Объединяем данные
        df = df.merge(
            odds_df,
            left_on=['home_team', 'away_team'],
            right_on=['home_team_norm', 'away_team_norm'],
            how='left',
            suffixes=('', '_odds')
        )
        
        # Создаем признаки коэффициентов
        if 'home_odds' in df.columns:
            # Подразумеваемые вероятности
            df['implied_home_prob'] = 1 / df['home_odds']
            df['implied_away_prob'] = 1 / df['away_odds']
            
            # Маржа букмекера
            df['bookmaker_margin'] = (df['implied_home_prob'] + df['implied_away_prob'] - 1)
            
            # Edge (разница между моделью и букмекером)
            df['edge_home'] = df['elo_home_win_prob'] - df['implied_home_prob']
            df['edge_away'] = df['elo_away_win_prob'] - df['implied_away_prob']
            
            # Стандартные отклонения коэффициентов
            df['home_odds_std'] = df.get('home_odds_std', 0)
            df['away_odds_std'] = df.get('away_odds_std', 0)
            
            # Количество букмекеров
            df['num_bookmakers'] = df.get('num_bookmakers', 1)
        
        # Убираем дублирующиеся колонки
        df = df.drop(['home_team_norm', 'away_team_norm'], axis=1, errors='ignore')
        
        return df
    
    def _create_difference_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Создание признаков разницы между командами"""
        logger.info("Creating difference features")
        # Удаляем дублирующиеся колонки, которые могли появиться после merge/concat
        if df.columns.duplicated().any():
            df = df.loc[:, ~df.columns.duplicated()].copy()
        
        # Разница в Elo рейтингах
        if 'elo_home_rating' in df.columns and 'elo_away_rating' in df.columns:
            df['elo_rating_diff'] = df['elo_home_rating'] - df['elo_away_rating']
        
        # Разница в rolling features
        for window in self.rolling_windows:
            # Разница в средних очках
            home_pts_col = f'rolling_{window}_pts_scored'
            away_pts_col = f'rolling_{window}_pts_scored_away'
            if home_pts_col in df.columns and away_pts_col in df.columns:
                df[f'rolling_{window}_pts_diff'] = df[home_pts_col] - df[away_pts_col]
            
            # Разница в пропущенных очках
            home_allowed_col = f'rolling_{window}_pts_allowed'
            away_allowed_col = f'rolling_{window}_pts_allowed_away'
            if home_allowed_col in df.columns and away_allowed_col in df.columns:
                df[f'rolling_{window}_pts_allowed_diff'] = df[home_allowed_col] - df[away_allowed_col]
            
            # Разница в win rate
            home_win_col = f'rolling_{window}_win_rate'
            away_win_col = f'rolling_{window}_win_rate_away'
            if home_win_col in df.columns and away_win_col in df.columns:
                df[f'rolling_{window}_win_rate_diff'] = df[home_win_col] - df[away_win_col]

        # Разница в EWMA
        if 'ewm_pts_scored' in df.columns and 'ewm_pts_scored_away' in df.columns:
            df['ewm_pts_diff'] = df['ewm_pts_scored'] - df['ewm_pts_scored_away']
        if 'ewm_pts_allowed' in df.columns and 'ewm_pts_allowed_away' in df.columns:
            df['ewm_pts_allowed_diff'] = df['ewm_pts_allowed'] - df['ewm_pts_allowed_away']
        if 'ewm_win_rate' in df.columns and 'ewm_win_rate_away' in df.columns:
            df['ewm_win_rate_diff'] = df['ewm_win_rate'] - df['ewm_win_rate_away']
        
        # Разница в head-to-head статистике
        if 'h2h_home_wins' in df.columns and 'h2h_away_wins' in df.columns:
            df['h2h_wins_diff'] = df['h2h_home_wins'] - df['h2h_away_wins']
        
        if 'h2h_home_avg_pts' in df.columns and 'h2h_away_avg_pts' in df.columns:
            df['h2h_avg_pts_diff'] = df['h2h_home_avg_pts'] - df['h2h_away_avg_pts']
        
        # Разница в днях отдыха
        df['rest_days_diff'] = df['home_rest_days'] - df['away_rest_days']

        # Разница по метрикам wehoop (дом - выезд), а также простые соотношения
        # Ищем пары колонок вида home_wehoop_* и away_wehoop_*
        home_wehoop_cols = [c for c in df.columns if c.startswith('home_wehoop_')]
        for hcol in home_wehoop_cols:
            suffix = hcol[len('home_'):]
            acol = 'away_' + suffix
            if acol in df.columns:
                diff_col = f'{suffix}_diff'
                ratio_col = f'{suffix}_ratio'
                sum_col = f'{suffix}_sum'
                # Разница
                df[diff_col] = df[hcol] - df[acol]
                # Сумма
                df[sum_col] = df[hcol] + df[acol]
                # Отношение (стабилизируем на малых числах)
                denom = df[acol].replace(0, np.nan)
                df[ratio_col] = (df[hcol] / denom).replace([np.inf, -np.inf], np.nan).fillna(0.0)
        
        return df
    
    def _clean_and_normalize_features(self, df: pd.DataFrame, require_target: bool = True) -> pd.DataFrame:
        """Очистка и нормализация признаков"""
        logger.info("Cleaning and normalizing features")
        
        # Заменяем бесконечности на NaN
        df = df.replace([np.inf, -np.inf], np.nan)
        
        # Заполняем пропуски
        numeric_columns = df.select_dtypes(include=[np.number]).columns
        
        for col in numeric_columns:
            if col in ['home_win', 'away_win', 'is_home', 'is_away']:
                # Бинарные признаки заполняем 0
                df[col] = df[col].fillna(0)
            elif col.startswith('rolling_'):
                # Rolling features заполняем 0
                df[col] = df[col].fillna(0)
            elif col.startswith('wehoop_') or col.startswith('home_wehoop_') or col.startswith('away_wehoop_'):
                # Новые признаки из wehoop могут быть разреженными — заполняем 0
                df[col] = df[col].fillna(0)
            elif col.startswith('elo_'):
                # Elo features заполняем средним значением
                df[col] = df[col].fillna(df[col].mean())
            else:
                # Остальные числовые признаки заполняем медианой
                df[col] = df[col].fillna(df[col].median())
        
        # Сохраняем колонки с датой для идентификации
        # df = df.drop(['date'], axis=1, errors='ignore')
        
        # Сохраняем колонки с названиями команд для идентификации
        # df = df.drop(['home_team', 'away_team'], axis=1, errors='ignore')
        
        # Убираем колонки с источником данных
        df = df.drop(['source'], axis=1, errors='ignore')
        
        # Убираем колонки с ID
        df = df.drop(['id'], axis=1, errors='ignore')
        
        # Убираем колонки с commence_time
        df = df.drop(['commence_time'], axis=1, errors='ignore')
        
        # Убираем колонки с source_odds
        df = df.drop(['source_odds'], axis=1, errors='ignore')
        
        # Убираем дублирующиеся колонки
        df = df.loc[:, ~df.columns.duplicated()]
        
        # Если целевая переменная требуется (режим обучения), проверяем ее наличие
        if require_target:
            if 'home_win' not in df.columns:
                logger.error("Target variable 'home_win' not found in features")
                return pd.DataFrame()
            target = df['home_win']
            features = df.drop(['home_win'], axis=1)
        else:
            # Режим инференса — целевая переменная может отсутствовать
            target = None
            features = df.copy()
        
        # Разделяем на числовые и нечисловые признаки
        numeric_features = features.select_dtypes(include=[np.number])
        non_numeric_features = features.select_dtypes(exclude=[np.number])
        
        if len(non_numeric_features.columns) > 0:
            logger.info(f"Keeping non-numeric columns: {list(non_numeric_features.columns)}")
        
        # Объединяем все признаки
        features = pd.concat([non_numeric_features, numeric_features], axis=1)
        
        # Добавляем target обратно, только если он есть
        if target is not None:
            features['home_win'] = target
        
        logger.info(f"Final feature matrix shape: {features.shape}")
        logger.info(f"Feature columns: {list(features.columns)}")
        
        return features
    
    def get_feature_importance(self, model) -> Dict[str, float]:
        """Получение важности признаков"""
        try:
            if hasattr(model, 'feature_importances_'):
                return dict(zip(self.feature_names, model.feature_importances_))
            elif hasattr(model, 'coef_'):
                return dict(zip(self.feature_names, np.abs(model.coef_[0])))
            else:
                logger.warning("Model does not have feature importance method")
                return {}
        except Exception as e:
            logger.error(f"Failed to get feature importance: {e}")
            return {}
    
    def save_features(self, features_df: pd.DataFrame, filepath: str) -> None:
        """Сохранение признаков в файл"""
        from utils import ensure_dir
        
        filepath = Path(filepath)
        ensure_dir(filepath.parent)
        
        if filepath.suffix == '.csv':
            features_df.to_csv(filepath, index=False)
        elif filepath.suffix == '.parquet':
            features_df.to_parquet(filepath, index=False)
        else:
            features_df.to_csv(filepath.with_suffix('.csv'), index=False)
        
        logger.info(f"Features saved to {filepath}")

def main():
    """Основная функция CLI (для тестирования)"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Create WNBA features")
    parser.add_argument("--input", required=True, help="Input games CSV file")
    parser.add_argument("--output", default="data/processed/wnba_features.csv", help="Output features file")
    parser.add_argument("--odds", help="Optional odds CSV file")
    
    args = parser.parse_args()
    
    # Настраиваем логирование
    logging.basicConfig(level=logging.INFO)
    
    try:
        # Загружаем данные
        games_df = pd.read_csv(args.input)
        odds_df = None
        if args.odds:
            odds_df = pd.read_csv(args.odds)
        
        # Создаем инженер признаков
        engineer = WNBAFeatureEngineer()
        
        # Создаем признаки
        features_df = engineer.create_features(games_df, odds_df)
        
        if not features_df.empty:
            # Сохраняем признаки
            engineer.save_features(features_df, args.output)
            logger.info(f"Features created successfully: {features_df.shape}")
        else:
            logger.error("Failed to create features")
            return 1
        
        return 0
        
    except Exception as e:
        logger.error(f"Failed to create features: {e}")
        return 1

if __name__ == "__main__":
    exit(main())
