#!/usr/bin/env python3
"""
МЕНЕДЖЕР ИСТОРИЧЕСКИХ КОЭФФИЦИЕНТОВ WNBA
Интегрирует исторические данные OddsPortal в систему прогнозирования
"""

import sys
import os
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import logging
import json
from collections import defaultdict

# Добавляем пути для импорта
sys.path.append('.')
sys.path.append('src')

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)
try:
    from src.utils import canonical_team_name  # type: ignore
except Exception:
    canonical_team_name = None  # type: ignore

class HistoricalOddsManager:
    """Менеджер исторических коэффициентов WNBA"""
    
    def __init__(self):
        self.data_dir = Path("data/historical_odds")
        self.cache_dir = Path("data/cache/historical_odds")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Файлы данных
        self.parquet_file = self.data_dir / "wnba_historical_odds_full.parquet"
        self.json_file = self.data_dir / "wnba_historical_odds_full.json"
        self.csv_file = self.data_dir / "wnba_historical_odds_full.csv"
        
        # Кэш для быстрого доступа
        self._odds_cache = {}
        self._team_stats_cache = {}
        
        # Маппинг названий команд между системой прогнозирования (сокращенные) и историческими данными (полные)
        self.team_name_mapping = {
            # Сокращенные названия -> полные названия в исторических данных
            'Aces': 'Las Vegas Aces',
            'Wings': 'Dallas Wings',
            'Lynx': 'Minnesota Lynx',
            'Dream': 'Atlanta Dream',
            'Fever': 'Indiana Fever',
            'Liberty': 'New York Liberty',
            'Mercury': 'Phoenix Mercury',
            'Sky': 'Chicago Sky',
            'Sun': 'Connecticut Sun',
            'Storm': 'Seattle Storm',
            'Mystics': 'Washington Mystics',
            'Sparks': 'Los Angeles Sparks',
            # Полные названия (на случай если система передает полные названия)
            'Las Vegas Aces': 'Las Vegas Aces',
            'Dallas Wings': 'Dallas Wings',
            'Minnesota Lynx': 'Minnesota Lynx',
            'Atlanta Dream': 'Atlanta Dream',
            'Indiana Fever': 'Indiana Fever',
            'New York Liberty': 'New York Liberty',
            'Phoenix Mercury': 'Phoenix Mercury',
            'Chicago Sky': 'Chicago Sky',
            'Connecticut Sun': 'Connecticut Sun',
            'Seattle Storm': 'Seattle Storm',
            'Washington Mystics': 'Washington Mystics',
            'Los Angeles Sparks': 'Los Angeles Sparks',
            # Новые команды (не было в исторических данных)
            'Valkyries': None,  # Новая команда, нет исторических данных
            'Golden State Valkyries': None,  # Новая команда, нет исторических данных
        }
        
        logger.info("HistoricalOddsManager initialized")
    
    def normalize_team_name(self, team_name: str) -> Optional[str]:
        """Нормализовать название команды для поиска в исторических данных"""
        if not team_name:
            return None
        # Сначала общий канонический маппинг (ESPN/TheOddsAPI)
        try:
            if canonical_team_name is not None:
                canon = canonical_team_name(team_name)
                if canon:
                    # Каноническое полное имя должно напрямую соответствовать историческим данным
                    if canon in self.team_name_mapping:
                        return self.team_name_mapping[canon]
                    return canon
        except Exception:
            pass
        # Затем локальные сокращения в исторических данных
        if team_name in self.team_name_mapping:
            return self.team_name_mapping[team_name]
        # Нормализуем простейшие токены (напр., "Sun" -> полное имя)
        key = str(team_name).strip()
        if key in self.team_name_mapping:
            return self.team_name_mapping[key]
        # Новые команды не имеют исторических данных
        return None
    
    def load_historical_data(self) -> pd.DataFrame:
        """Загрузить исторические данные коэффициентов"""
        try:
            # Пробуем загрузить из разных форматов
            if self.parquet_file.exists():
                logger.info("Loading historical odds from Parquet...")
                df = pd.read_parquet(self.parquet_file)
            elif self.json_file.exists():
                logger.info("Loading historical odds from JSON...")
                df = pd.read_json(self.json_file)
            elif self.csv_file.exists():
                logger.info("Loading historical odds from CSV...")
                df = pd.read_csv(self.csv_file)
            else:
                logger.warning("No historical odds data found")
                return pd.DataFrame()
            
            # Валидация данных
            df = self._validate_data(df)
            
            logger.info(f"✅ Loaded {len(df)} historical games")
            return df
            
        except Exception as e:
            logger.error(f"Error loading historical data: {e}")
            return pd.DataFrame()
    
    def _validate_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Валидировать загруженные данные"""
        if df.empty:
            return df
        
        # Проверяем обязательные колонки
        required_columns = ['date', 'home_team', 'away_team', 'home_odds', 'away_odds']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            logger.error(f"Missing required columns: {missing_columns}")
            return pd.DataFrame()
        
        # Конвертируем даты
        df['date'] = pd.to_datetime(df['date'])
        
        # Удаляем строки с некорректными коэффициентами
        initial_count = len(df)
        df = df.dropna(subset=['home_odds', 'away_odds'])
        df = df[(df['home_odds'] > 1.0) & (df['away_odds'] > 1.0)]
        
        logger.info(f"Data validation: {initial_count} -> {len(df)} valid games")
        return df
    
    def get_team_historical_odds(self, team: str, days_back: int = 30) -> Dict[str, Any]:
        """Получить исторические коэффициенты команды"""
        try:
            # Нормализуем название команды
            normalized_team = self.normalize_team_name(team)
            
            if normalized_team is None:
                return {'team': team, 'error': 'Team not found in historical data'}
            
            df = self.load_historical_data()
            if df.empty:
                return {}
            
            # Фильтруем по команде и дате
            cutoff_date = datetime.now() - timedelta(days=days_back)
            
            home_games = df[
                (df['home_team'] == normalized_team) & 
                (df['date'] >= cutoff_date)
            ].copy()
            
            away_games = df[
                (df['away_team'] == normalized_team) & 
                (df['date'] >= cutoff_date)
            ].copy()
            
            # Анализируем коэффициенты
            stats = {
                'team': team,
                'period_days': days_back,
                'total_games': len(home_games) + len(away_games),
                'home_games': len(home_games),
                'away_games': len(away_games),
                'home_odds_stats': self._calculate_odds_stats(home_games['home_odds']) if not home_games.empty else {},
                'away_odds_stats': self._calculate_odds_stats(away_games['away_odds']) if not away_games.empty else {},
                'recent_games': self._get_recent_games_summary(home_games, away_games)
            }
            
            return stats
            
        except Exception as e:
            logger.error(f"Error getting team historical odds: {e}")
            return {}
    
    def _calculate_odds_stats(self, odds_series: pd.Series) -> Dict[str, float]:
        """Рассчитать статистику коэффициентов"""
        if odds_series.empty:
            return {}
        
        return {
            'mean': float(odds_series.mean()),
            'median': float(odds_series.median()),
            'std': float(odds_series.std()),
            'min': float(odds_series.min()),
            'max': float(odds_series.max()),
            'count': len(odds_series)
        }
    
    def _get_recent_games_summary(self, home_games: pd.DataFrame, away_games: pd.DataFrame) -> List[Dict]:
        """Получить сводку последних игр"""
        recent_games = []
        
        # Объединяем домашние и гостевые игры
        if not home_games.empty:
            for _, game in home_games.head(5).iterrows():
                recent_games.append({
                    'date': game['date'].strftime('%Y-%m-%d'),
                    'opponent': game['away_team'],
                    'venue': 'home',
                    'odds': game['home_odds'],
                    'result': self._get_game_result(game, 'home')
                })
        
        if not away_games.empty:
            for _, game in away_games.head(5).iterrows():
                recent_games.append({
                    'date': game['date'].strftime('%Y-%m-%d'),
                    'opponent': game['home_team'],
                    'venue': 'away',
                    'odds': game['away_odds'],
                    'result': self._get_game_result(game, 'away')
                })
        
        # Сортируем по дате
        recent_games.sort(key=lambda x: x['date'], reverse=True)
        return recent_games[:10]  # Последние 10 игр
    
    def _get_game_result(self, game: pd.Series, team_side: str) -> str:
        """Определить результат игры для команды"""
        try:
            if pd.isna(game['home_score']) or pd.isna(game['away_score']):
                return 'unknown'
            
            home_score = int(game['home_score'])
            away_score = int(game['away_score'])
            
            if team_side == 'home':
                return 'win' if home_score > away_score else 'loss'
            else:
                return 'win' if away_score > home_score else 'loss'
                
        except (ValueError, TypeError):
            return 'unknown'
    
    def get_h2h_historical_odds(self, team1: str, team2: str, days_back: int = 365) -> Dict[str, Any]:
        """Получить исторические коэффициенты head-to-head"""
        try:
            # Нормализуем названия команд
            normalized_team1 = self.normalize_team_name(team1)
            normalized_team2 = self.normalize_team_name(team2)
            
            if normalized_team1 is None or normalized_team2 is None:
                return {'team1': team1, 'team2': team2, 'games_count': 0, 'error': 'Team not found in historical data'}
            
            df = self.load_historical_data()
            if df.empty:
                return {}
            
            # Фильтруем H2H игры
            cutoff_date = datetime.now() - timedelta(days=days_back)
            
            h2h_games = df[
                (
                    ((df['home_team'] == normalized_team1) & (df['away_team'] == normalized_team2)) |
                    ((df['home_team'] == normalized_team2) & (df['away_team'] == normalized_team1))
                ) & 
                (df['date'] >= cutoff_date)
            ].copy()
            
            if h2h_games.empty:
                return {'team1': team1, 'team2': team2, 'games_count': 0}
            
            # Анализируем H2H
            team1_wins = 0
            team2_wins = 0
            
            for _, game in h2h_games.iterrows():
                if pd.notna(game['home_score']) and pd.notna(game['away_score']):
                    if game['home_team'] == normalized_team1:
                        if game['home_score'] > game['away_score']:
                            team1_wins += 1
                        else:
                            team2_wins += 1
                    else:
                        if game['away_score'] > game['home_score']:
                            team1_wins += 1
                        else:
                            team2_wins += 1
            
            # Статистика коэффициентов
            team1_odds = []
            team2_odds = []
            
            for _, game in h2h_games.iterrows():
                if game['home_team'] == normalized_team1:
                    team1_odds.append(game['home_odds'])
                    team2_odds.append(game['away_odds'])
                else:
                    team1_odds.append(game['away_odds'])
                    team2_odds.append(game['home_odds'])
            
            return {
                'team1': team1,
                'team2': team2,
                'games_count': len(h2h_games),
                'team1_wins': team1_wins,
                'team2_wins': team2_wins,
                'team1_win_rate': team1_wins / len(h2h_games) if h2h_games else 0,
                'team2_win_rate': team2_wins / len(h2h_games) if h2h_games else 0,
                'team1_avg_odds': np.mean(team1_odds) if team1_odds else None,
                'team2_avg_odds': np.mean(team2_odds) if team2_odds else None,
                'recent_games': self._format_h2h_games(h2h_games)
            }
            
        except Exception as e:
            logger.error(f"Error getting H2H historical odds: {e}")
            return {}
    
    def _format_h2h_games(self, h2h_games: pd.DataFrame) -> List[Dict]:
        """Форматировать H2H игры"""
        games = []
        
        for _, game in h2h_games.head(10).iterrows():
            games.append({
                'date': game['date'].strftime('%Y-%m-%d'),
                'home_team': game['home_team'],
                'away_team': game['away_team'],
                'home_odds': game['home_odds'],
                'away_odds': game['away_odds'],
                'home_score': game.get('home_score'),
                'away_score': game.get('away_score'),
                'result': self._get_h2h_result(game)
            })
        
        return games
    
    def _get_h2h_result(self, game: pd.Series) -> str:
        """Определить результат H2H игры"""
        try:
            if pd.isna(game['home_score']) or pd.isna(game['away_score']):
                return 'unknown'
            
            home_score = int(game['home_score'])
            away_score = int(game['away_score'])
            
            if home_score > away_score:
                return f"{game['home_team']} wins"
            elif away_score > home_score:
                return f"{game['away_team']} wins"
            else:
                return "tie"
                
        except (ValueError, TypeError):
            return 'unknown'
    
    def get_historical_odds_for_match(self, home_team: str, away_team: str, 
                                    match_date: str = None) -> Dict[str, Any]:
        """Получить исторические коэффициенты для конкретного матча"""
        try:
            # Нормализуем названия команд
            normalized_home = self.normalize_team_name(home_team)
            normalized_away = self.normalize_team_name(away_team)
            
            # Если одна из команд новая (нет в исторических данных)
            if normalized_home is None or normalized_away is None:
                logger.warning(f"Team(s) not found in historical data: {home_team}, {away_team}")
                return {
                    'match_type': 'new_team_no_data',
                    'home_team': home_team,
                    'away_team': away_team,
                    'message': f'One or both teams ({home_team}, {away_team}) are new and have no historical data'
                }
            
            # Загружаем данные
            df = self.load_historical_data()
            if df.empty:
                return {}
            
            # Ищем похожие матчи
            similar_games = df[
                (
                    ((df['home_team'] == normalized_home) & (df['away_team'] == normalized_away)) |
                    ((df['home_team'] == normalized_away) & (df['away_team'] == normalized_home))
                )
            ].copy()
            
            if similar_games.empty:
                # Ищем игры команд по отдельности
                home_team_games = df[df['home_team'] == normalized_home].copy()
                away_team_games = df[df['away_team'] == normalized_away].copy()
                
                return {
                    'match_type': 'no_h2h_data',
                    'home_team': home_team,
                    'away_team': away_team,
                    'home_team_recent_odds': self._get_team_recent_odds(home_team_games, 'home'),
                    'away_team_recent_odds': self._get_team_recent_odds(away_team_games, 'away'),
                    'message': 'No direct H2H data found, using individual team stats'
                }
            
            # Анализируем H2H данные
            h2h_stats = self.get_h2h_historical_odds(normalized_home, normalized_away)
            
            # Получаем последние коэффициенты для каждой команды
            home_recent = self._get_team_recent_odds(
                df[df['home_team'] == normalized_home], 'home'
            )
            away_recent = self._get_team_recent_odds(
                df[df['away_team'] == normalized_away], 'away'
            )
            
            return {
                'match_type': 'h2h_data_available',
                'home_team': home_team,
                'away_team': away_team,
                'h2h_stats': h2h_stats,
                'home_team_recent_odds': home_recent,
                'away_team_recent_odds': away_recent,
                'recommended_odds': self._calculate_recommended_odds(h2h_stats, home_recent, away_recent)
            }
            
        except Exception as e:
            logger.error(f"Error getting historical odds for match: {e}")
            return {}
    
    def _get_team_recent_odds(self, team_games: pd.DataFrame, venue: str) -> Dict[str, Any]:
        """Получить последние коэффициенты команды"""
        if team_games.empty:
            return {}
        
        # Берем последние 10 игр
        recent_games = team_games.tail(10)
        
        if venue == 'home':
            odds_series = recent_games['home_odds']
        else:
            odds_series = recent_games['away_odds']
        
        return {
            'venue': venue,
            'games_count': len(recent_games),
            'avg_odds': float(odds_series.mean()) if not odds_series.empty else None,
            'min_odds': float(odds_series.min()) if not odds_series.empty else None,
            'max_odds': float(odds_series.max()) if not odds_series.empty else None,
            'recent_odds': odds_series.tolist()[-5:] if not odds_series.empty else []
        }
    
    def _calculate_recommended_odds(self, h2h_stats: Dict, home_recent: Dict, away_recent: Dict) -> Dict[str, float]:
        """Рассчитать рекомендуемые коэффициенты на основе исторических данных"""
        try:
            # Базовые коэффициенты
            home_odds = 2.0  # По умолчанию
            away_odds = 2.0
            
            # Если есть H2H данные
            if h2h_stats.get('games_count', 0) > 0:
                team1_win_rate = h2h_stats.get('team1_win_rate', 0.5)
                team2_win_rate = h2h_stats.get('team2_win_rate', 0.5)
                
                # Рассчитываем коэффициенты на основе win rate
                if team1_win_rate > 0:
                    home_odds = 1.0 / team1_win_rate
                if team2_win_rate > 0:
                    away_odds = 1.0 / team2_win_rate
            
            # Корректируем на основе недавних коэффициентов
            if home_recent.get('avg_odds'):
                home_odds = (home_odds + home_recent['avg_odds']) / 2
            
            if away_recent.get('avg_odds'):
                away_odds = (away_odds + away_recent['avg_odds']) / 2
            
            # Ограничиваем разумными значениями
            home_odds = max(1.1, min(5.0, home_odds))
            away_odds = max(1.1, min(5.0, away_odds))
            
            return {
                'home_odds': round(home_odds, 2),
                'away_odds': round(away_odds, 2),
                'confidence': 'medium' if h2h_stats.get('games_count', 0) > 2 else 'low'
            }
            
        except Exception as e:
            logger.error(f"Error calculating recommended odds: {e}")
            return {'home_odds': 2.0, 'away_odds': 2.0, 'confidence': 'low'}
    
    def get_odds_summary(self) -> Dict[str, Any]:
        """Получить сводку по историческим коэффициентам"""
        try:
            df = self.load_historical_data()
            if df.empty:
                return {'status': 'no_data'}
            
            # Общая статистика
            total_games = len(df)
            games_with_odds = len(df.dropna(subset=['home_odds', 'away_odds']))
            
            # Статистика по годам
            year_stats = df.groupby('year').agg({
                'home_odds': ['count', 'mean'],
                'away_odds': ['count', 'mean']
            }).round(2)
            
            # Статистика по командам
            team_stats = pd.concat([df['home_team'], df['away_team']]).value_counts()
            
            return {
                'status': 'success',
                'total_games': total_games,
                'games_with_odds': games_with_odds,
                'date_range': {
                    'start': df['date'].min().strftime('%Y-%m-%d'),
                    'end': df['date'].max().strftime('%Y-%m-%d')
                },
                'years_covered': sorted(df['year'].unique().tolist()),
                'teams_count': len(team_stats),
                'top_teams': team_stats.head(10).to_dict(),
                'avg_odds': {
                    'home': float(df['home_odds'].mean()),
                    'away': float(df['away_odds'].mean())
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting odds summary: {e}")
            return {'status': 'error', 'message': str(e)}

def main():
    """Основная функция для тестирования"""
    print("🏀 HISTORICAL ODDS MANAGER TEST")
    print("=" * 50)
    
    manager = HistoricalOddsManager()
    
    # Тестируем загрузку данных
    print("📊 Loading historical data...")
    df = manager.load_historical_data()
    
    if df.empty:
        print("❌ No historical data found")
        print("Run: python tools/oddsportal_parser.py --years 2022 2023 2024")
        return 1
    
    print(f"✅ Loaded {len(df)} games")
    
    # Тестируем различные функции
    print("\n🔍 Testing functions...")
    
    # Сводка
    summary = manager.get_odds_summary()
    print(f"📈 Summary: {summary}")
    
    # Тест команды
    test_team = "Las Vegas Aces"
    team_stats = manager.get_team_historical_odds(test_team, days_back=90)
    print(f"🏀 {test_team} stats: {len(team_stats.get('recent_games', []))} recent games")
    
    # Тест H2H
    h2h_stats = manager.get_h2h_historical_odds("Las Vegas Aces", "Seattle Storm")
    print(f"⚔️ H2H stats: {h2h_stats.get('games_count', 0)} games")
    
    print("\n✅ All tests completed successfully!")
    return 0

if __name__ == "__main__":
    exit(main())
