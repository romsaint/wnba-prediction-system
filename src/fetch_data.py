"""
Модуль для сбора данных WNBA
"""

import argparse
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any
import pandas as pd
import requests
from tqdm import tqdm

from utils import (
    HTTPClient, Cache, normalize_team_name, parse_date, format_date,
    ensure_dir, save_json, load_json, log_execution_time, get_env
)
from sample_data import get_sample_games, get_sample_odds, get_sample_player_stats

logger = logging.getLogger(__name__)

class WNBADataFetcher:
    """Класс для сбора данных WNBA"""
    
    def __init__(self, cache_dir: str = "data/raw", force_refresh: bool = False):
        self.cache_dir = Path(cache_dir)
        self.force_refresh = force_refresh
        self.cache = Cache(str(self.cache_dir))
        
        # HTTP клиенты для разных источников
        self.basketball_ref_client = HTTPClient(rate_limit=1.0)  # 1 сек между запросами
        self.espn_client = HTTPClient(rate_limit=2.0)  # 2 сек между запросами
        self.wnba_stats_client = HTTPClient(rate_limit=1.0)  # 1 сек между запросами
        
        # API ключ для TheOddsAPI
        self.odds_api_key = get_env("THEODDS_API_KEY")
        if not self.odds_api_key:
            logger.warning("THEODDS_API_KEY not found. Odds data will not be available.")
        
        # Список команд WNBA
        self.wnba_teams = [
            "ATLANTA DREAM", "CHICAGO SKY", "CONNECTICUT SUN", "DALLAS WINGS",
            "INDIANA FEVER", "LAS VEGAS ACES", "LOS ANGELES SPARKS", "MINNESOTA LYNX",
            "NEW YORK LIBERTY", "PHOENIX MERCURY", "SEATTLE STORM", "WASHINGTON MYSTICS"
        ]
    
    @log_execution_time
    def fetch_historical_games(self, start_date: str, end_date: str) -> pd.DataFrame:
        """Сбор исторических матчей WNBA"""
        logger.info(f"Fetching historical games from {start_date} to {end_date}")
        
        start_dt = parse_date(start_date)
        end_dt = parse_date(end_date)
        
        all_games = []
        
        # Проходим по годам
        current_year = start_dt.year
        while current_year <= end_dt.year:
            logger.info(f"Fetching data for {current_year} season")
            
            # Получаем данные сезона
            season_games = self._fetch_season_games(current_year)
            if season_games:
                all_games.extend(season_games)
            
            current_year += 1
        
        if not all_games:
            logger.warning("No historical games found")
            return pd.DataFrame()
        
        # Создаем DataFrame
        df = pd.DataFrame(all_games)
        
        # Фильтруем по датам
        df['date'] = pd.to_datetime(df['date'])
        df = df[(df['date'] >= start_dt) & (df['date'] <= end_dt)]
        
        # Сортируем по дате
        df = df.sort_values('date').reset_index(drop=True)
        
        logger.info(f"Fetched {len(df)} historical games")
        return df
    
    def _fetch_season_games(self, year: int) -> List[Dict[str, Any]]:
        """Получение данных сезона"""
        cache_key = f"wnba_season_{year}"
        
        # Проверяем кеш
        if not self.force_refresh:
            cached_data = self.cache.get(cache_key)
            if cached_data:
                logger.info(f"Using cached data for {year} season")
                return cached_data
        
        try:
            # Пытаемся получить данные с Basketball-Reference
            games = self._fetch_from_basketball_reference(year)
            
            if games:
                # Сохраняем в кеш
                self.cache.set(cache_key, games)
                return games
            
            # Fallback: используем ESPN
            games = self._fetch_from_espn(year)
            if games:
                self.cache.set(cache_key, games)
                return games
            
            # Fallback: используем WNBA Stats
            games = self._fetch_from_wnba_stats(year)
            if games:
                self.cache.set(cache_key, games)
                return games
            
            # Final fallback: используем sample данные
            logger.warning(f"All external sources failed for {year}, using sample data")
            games = self._get_sample_games_for_year(year)
            if games:
                self.cache.set(cache_key, games)
                return games
            
        except Exception as e:
            logger.error(f"Failed to fetch data for {year} season: {e}")
            # Fallback to sample data on error
            logger.warning(f"Using sample data for {year} due to error")
            games = self._get_sample_games_for_year(year)
            if games:
                self.cache.set(cache_key, games)
                return games
        
        return []
    
    def _fetch_from_basketball_reference(self, year: int) -> List[Dict[str, Any]]:
        """Получение данных с Basketball-Reference"""
        try:
            url = f"https://www.basketball-reference.com/wnba/years/{year}.html"
            response = self.basketball_ref_client.get(url)
            
            if response.status_code != 200:
                return []
            
            # Парсим HTML
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Ищем таблицу с расписанием
            schedule_table = soup.find('table', {'id': 'schedule'})
            if not schedule_table:
                return []
            
            games = []
            rows = schedule_table.find('tbody').find_all('tr')
            
            for row in rows:
                try:
                    cells = row.find_all(['td', 'th'])
                    if len(cells) < 8:
                        continue
                    
                    # Парсим данные матча
                    date_cell = cells[0]
                    date_text = date_cell.get_text(strip=True)
                    
                    # Пропускаем заголовки
                    if not date_text or date_text in ['Date', '']:
                        continue
                    
                    # Парсим дату
                    try:
                        date = datetime.strptime(date_text, '%a, %b %d, %Y')
                    except ValueError:
                        continue
                    
                    # Получаем команды
                    away_team = normalize_team_name(cells[1].get_text(strip=True))
                    home_team = normalize_team_name(cells[2].get_text(strip=True))
                    
                    # Пропускаем если команды не из WNBA
                    if away_team not in self.wnba_teams or home_team not in self.wnba_teams:
                        continue
                    
                    # Получаем счет
                    away_pts = cells[3].get_text(strip=True)
                    home_pts = cells[4].get_text(strip=True)
                    
                    # Пропускаем если нет счета (матч не сыгран)
                    if not away_pts or not home_pts or away_pts == '' or home_pts == '':
                        continue
                    
                    try:
                        away_pts = int(away_pts)
                        home_pts = int(home_pts)
                    except ValueError:
                        continue
                    
                    # Определяем победителя
                    home_win = 1 if home_pts > away_pts else 0
                    
                    game = {
                        'date': date.strftime('%Y-%m-%d'),
                        'away_team': away_team,
                        'home_team': home_team,
                        'away_pts': away_pts,
                        'home_pts': home_pts,
                        'home_win': home_win,
                        'season': year,
                        'source': 'basketball_reference'
                    }
                    
                    games.append(game)
                    
                except Exception as e:
                    logger.debug(f"Failed to parse row: {e}")
                    continue
            
            logger.info(f"Fetched {len(games)} games from Basketball-Reference for {year}")
            return games
            
        except Exception as e:
            logger.error(f"Failed to fetch from Basketball-Reference: {e}")
            return []
    
    def _fetch_from_espn(self, year: int) -> List[Dict[str, Any]]:
        """Получение данных с ESPN (fallback)"""
        # TODO: Реализовать парсинг расписаний ESPN (официальные endpoints / HTML)
        logger.info("ESPN fallback not implemented yet")
        return []
    
    def _fetch_from_wnba_stats(self, year: int) -> List[Dict[str, Any]]:
        """Получение данных с WNBA Stats (fallback)"""
        # TODO: Реализовать запросы к stats.wnba.com (уважая rate limits и robots.txt)
        logger.info("WNBA Stats fallback not implemented yet")
        return []
    
    @log_execution_time
    def fetch_odds(self, date: Optional[str] = None) -> pd.DataFrame:
        """Получение коэффициентов букмекеров"""
        if not self.odds_api_key:
            logger.warning("Cannot fetch odds: API key not provided")
            return pd.DataFrame()
        
        if date is None:
            date = format_date(datetime.now())
        
        cache_key = f"wnba_odds_{date}"
        
        # Проверяем кеш
        if not self.force_refresh:
            cached_data = self.cache.get(cache_key)
            if cached_data:
                logger.info(f"Using cached odds data for {date}")
                return pd.DataFrame(cached_data)
        
        try:
            url = "https://api.the-odds-api.com/v4/sports/basketball_wnba/odds"
            params = {
                "regions": "us",
                "markets": "h2h",
                "oddsFormat": "decimal",
                "dateFormat": "iso",
                "apiKey": self.odds_api_key,
            }
            
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            if not isinstance(data, list):
                logger.warning("Invalid response format from TheOddsAPI")
                return pd.DataFrame()
            
            # Save raw snapshot
            snapshot_path = self.cache_dir / f"odds_snapshot_{format_date(datetime.now())}.json"
            try:
                with open(snapshot_path, 'w', encoding='utf-8') as f:
                    import json
                    json.dump(data, f, ensure_ascii=False, indent=2)
            except Exception:
                pass

            # Обрабатываем данные
            odds_data = []
            for event in data:
                try:
                    home_team = normalize_team_name(event.get("home_team", ""))
                    away_team = normalize_team_name(event.get("away_team", ""))
                    
                    # Пропускаем если команды не из WNBA
                    if home_team not in self.wnba_teams or away_team not in self.wnba_teams:
                        continue
                    
                    # Собираем коэффициенты от всех букмекеров
                    home_odds = []
                    away_odds = []
                    
                    for bookmaker in event.get("bookmakers", []):
                        for market in bookmaker.get("markets", []):
                            if market.get("key") == "h2h":
                                outcomes = {o.get("name"): float(o.get("price")) for o in market.get("outcomes", [])}
                                
                                # Используем оригинальные названия для поиска
                                original_home = event.get("home_team", "")
                                original_away = event.get("away_team", "")
                                
                                if original_home in outcomes and original_away in outcomes:
                                    home_odds.append(outcomes[original_home])
                                    away_odds.append(outcomes[original_away])
                    
                    if home_odds and away_odds:
                        odds_data.append({
                            "id": event.get("id"),
                            "commence_time": event.get("commence_time"),
                            "home_team": home_team,
                            "away_team": away_team,
                            "home_odds": sum(home_odds) / len(home_odds),
                            "away_odds": sum(away_odds) / len(away_odds),
                            "home_odds_std": pd.Series(home_odds).std(),
                            "away_odds_std": pd.Series(away_odds).std(),
                            "num_bookmakers": len(set([b.get("key") for b in event.get("bookmakers", [])])),
                            "source": "theoddsapi"
                        })
                
                except Exception as e:
                    logger.debug(f"Failed to process odds event: {e}")
                    continue
            
            # Сохраняем в кеш
            self.cache.set(cache_key, odds_data)
            
            logger.info(f"Fetched odds for {len(odds_data)} games on {date}")
            return pd.DataFrame(odds_data)
            
        except Exception as e:
            logger.error(f"Failed to fetch odds: {e}")
            logger.warning("Using sample odds data as fallback")
            sample_odds = get_sample_odds()
            return pd.DataFrame(sample_odds)
    
    def _get_sample_games_for_year(self, year: int) -> List[Dict[str, Any]]:
        """Получение sample данных для конкретного года"""
        all_sample_games = get_sample_games()
        year_games = [g for g in all_sample_games if g['season'] == year]
        logger.info(f"Generated {len(year_games)} sample games for {year}")
        return year_games
    
    def fetch_player_stats(self, year: int) -> pd.DataFrame:
        """Получение статистики игроков"""
        try:
            # Пытаемся получить реальные данные (пока не реализовано)
            logger.info(f"Player stats fetching for {year} not implemented yet")
            
            # Fallback: используем sample данные
            logger.warning(f"Using sample player stats for {year}")
            all_sample_stats = get_sample_player_stats()
            year_stats = [s for s in all_sample_stats if s['season'] == year]
            return pd.DataFrame(year_stats)
            
        except Exception as e:
            logger.error(f"Failed to fetch player stats for {year}: {e}")
            # Final fallback
            all_sample_stats = get_sample_player_stats()
            year_stats = [s for s in all_sample_stats if s['season'] == year]
            return pd.DataFrame(year_stats)
    
    def save_data(self, data: pd.DataFrame, filepath: str) -> None:
        """Сохранение данных в файл"""
        filepath = Path(filepath)
        ensure_dir(filepath.parent)
        
        if filepath.suffix == '.csv':
            data.to_csv(filepath, index=False)
        elif filepath.suffix == '.parquet':
            data.to_parquet(filepath, index=False)
        else:
            data.to_csv(filepath.with_suffix('.csv'), index=False)
        
        logger.info(f"Data saved to {filepath}")

def main():
    """Основная функция CLI"""
    parser = argparse.ArgumentParser(description="Fetch WNBA data")
    parser.add_argument("--from", dest="start_date", default="2020-01-01", 
                       help="Start date (YYYY-MM-DD)")
    parser.add_argument("--to", dest="end_date", default="today", 
                       help="End date (YYYY-MM-DD) or 'today'")
    parser.add_argument("--cache-dir", default="data/raw", 
                       help="Cache directory")
    parser.add_argument("--force-refresh", action="store_true", 
                       help="Force refresh cached data")
    parser.add_argument("--output", default="data/processed/wnba_games.csv", 
                       help="Output file path")
    parser.add_argument("--fetch-odds", action="store_true", 
                       help="Also fetch odds data")
    parser.add_argument("--use-sample", action="store_true", 
                       help="Force use of sample data instead of external sources")
    
    args = parser.parse_args()
    
    # Настраиваем логирование
    logging.basicConfig(level=logging.INFO)
    
    # Создаем fetcher
    fetcher = WNBADataFetcher(
        cache_dir=args.cache_dir,
        force_refresh=args.force_refresh
    )
    
    try:
        # Получаем исторические матчи
        if args.use_sample:
            logger.info("Using sample data mode...")
            # Генерируем sample данные для всех лет
            all_sample_games = get_sample_games()
            games_df = pd.DataFrame(all_sample_games)
            
            # Фильтруем по датам
            start_dt = parse_date(args.start_date)
            end_dt = parse_date(args.end_date)
            games_df['date'] = pd.to_datetime(games_df['date'])
            games_df = games_df[(games_df['date'] >= start_dt) & (games_df['date'] <= end_dt)]
            games_df = games_df.sort_values('date').reset_index(drop=True)
            
            logger.info(f"Generated {len(games_df)} sample games")
        else:
            logger.info("Fetching historical games...")
            games_df = fetcher.fetch_historical_games(args.start_date, args.end_date)
        
        if games_df.empty:
            logger.error("No games data retrieved")
            return 1
        
        # Получаем коэффициенты если нужно
        if args.fetch_odds:
            if args.use_sample:
                logger.info("Using sample odds data...")
                odds_df = pd.DataFrame(get_sample_odds())
                logger.info(f"Generated {len(odds_df)} sample odds")
            else:
                logger.info("Fetching odds data...")
                odds_df = fetcher.fetch_odds()
            
            if not odds_df.empty:
                # Объединяем данные
                # TODO: реализовать правильное объединение по дате и командам
                logger.info("Odds data fetched, but merging not implemented yet")
        
        # Сохраняем данные
        logger.info("Saving data...")
        fetcher.save_data(games_df, args.output)
        
        logger.info(f"Successfully fetched {len(games_df)} games")
        return 0
        
    except Exception as e:
        logger.error(f"Failed to fetch data: {e}")
        return 1

if __name__ == "__main__":
    exit(main())
