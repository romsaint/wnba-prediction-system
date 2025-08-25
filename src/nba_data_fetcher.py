#!/usr/bin/env python3
"""
Enhanced NBA Data Fetcher
Integrates balldontlie API with advanced data processing and caching
"""

import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
from pathlib import Path
import json
import time
import hashlib
from typing import Dict, List, Optional, Any, Tuple
import os

logger = logging.getLogger(__name__)

class EnhancedNBADataFetcher:
    """
    Enhanced NBA data fetcher with balldontlie API integration,
    advanced caching, and comprehensive data processing
    """
    
    def __init__(self, 
                 api_key: Optional[str] = None,
                 base_url: str = "https://api.balldontlie.io/v1",
                 cache_dir: str = "data/cache/balldontlie",
                 cache_ttl: int = 3600):
        
        self.api_key = api_key or os.getenv("BALLDONTLIE_API_KEY", "1a6398fa-c06e-4475-895e-7df2b75ac680")
        self.base_url = base_url
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_ttl = cache_ttl
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 0.5  # 2 requests per second
        
        # Session setup
        self.session = requests.Session()
        self.session.headers.update({
            'Authorization': f'Bearer {self.api_key}',
            'User-Agent': 'NBA-Betting-System/2.0'
        })
        
        logger.info(f"NBA Data Fetcher initialized with cache: {self.cache_dir}")
    
    def _rate_limit(self):
        """Ensure API rate limits are respected"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        if time_since_last < self.min_request_interval:
            time.sleep(self.min_request_interval - time_since_last)
        self.last_request_time = time.time()
    
    def _get_cache_path(self, endpoint: str, params: Dict[str, Any]) -> Path:
        """Generate unique cache file path"""
        param_str = json.dumps(params, sort_keys=True)
        hash_key = hashlib.md5(f"{endpoint}_{param_str}".encode()).hexdigest()
        return self.cache_dir / f"{hash_key}.json"
    
    def _is_cache_valid(self, cache_path: Path) -> bool:
        """Check if cached data is still valid"""
        if not cache_path.exists():
            return False
        cache_age = time.time() - cache_path.stat().st_mtime
        return cache_age < self.cache_ttl
    
    def _load_cache(self, cache_path: Path) -> Optional[Dict]:
        """Load data from cache"""
        try:
            with open(cache_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return None
    
    def _save_cache(self, cache_path: Path, data: Dict):
        """Save data to cache"""
        try:
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.warning(f"Failed to save cache to {cache_path}: {e}")
    
    def _make_request(self, endpoint: str, params: Optional[Dict] = None, use_cache: bool = True) -> Optional[Dict]:
        """Make rate-limited API request with optional caching"""
        if params is None:
            params = {}
        
        cache_path = self._get_cache_path(endpoint, params)
        
        if use_cache and self._is_cache_valid(cache_path):
            cached_data = self._load_cache(cache_path)
            if cached_data:
                logger.info(f"Using cached data for {endpoint}")
                return cached_data
        
        self._rate_limit()
        url = f"{self.base_url}/{endpoint}"
        
        try:
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            if use_cache:
                self._save_cache(cache_path, data)
            
            logger.info(f"Successfully fetched data from {endpoint}")
            return data
        except requests.exceptions.RequestException as e:
            logger.error(f"API request failed for {endpoint}: {e}")
            return None
    
    def get_teams(self, use_cache: bool = True) -> pd.DataFrame:
        """Fetch all NBA teams with enhanced processing"""
        data = self._make_request("teams", use_cache=use_cache)
        if data and 'data' in data:
            df = pd.DataFrame(data['data'])
            
            # Clean and standardize team names
            df['full_name'] = df['name'].str.strip()
            df['abbreviation'] = df['abbreviation'].str.upper().str.strip()
            df['conference'] = df['conference'].str.title()
            df['division'] = df['division'].str.title()
            
            # Add team ID mapping for easy lookup
            df['team_id'] = df['id']
            
            logger.info(f"Fetched {len(df)} NBA teams")
            return df
        return pd.DataFrame()
    
    def get_players(self, 
                    team_ids: Optional[List[int]] = None, 
                    season: Optional[int] = None,
                    use_cache: bool = True) -> pd.DataFrame:
        """Fetch players with optional filtering"""
        params = {}
        if team_ids:
            params['team_ids[]'] = team_ids
        if season:
            params['season[]'] = season
        
        all_players = []
        page = 1
        
        while True:
            current_params = params.copy()
            current_params['page'] = page
            current_params['per_page'] = 100
            
            data = self._make_request("players", params=current_params, use_cache=use_cache)
            if data and 'data' in data:
                all_players.extend(data['data'])
                
                # Check if there are more pages
                if data['meta']['next_page'] is None:
                    break
                page += 1
            else:
                break
        
        if all_players:
            df = pd.DataFrame(all_players)
            
            # Clean player data
            df['full_name'] = df['first_name'] + ' ' + df['last_name']
            df['position'] = df['position'].str.title()
            df['height'] = df['height'].astype(str).str.replace('inches', '').str.strip()
            df['weight'] = pd.to_numeric(df['weight'], errors='coerce')
            
            logger.info(f"Fetched {len(df)} players")
            return df
        
        return pd.DataFrame()
    
    def get_stats(self, 
                  season: int, 
                  team_ids: Optional[List[int]] = None, 
                  player_ids: Optional[List[int]] = None,
                  use_cache: bool = True) -> pd.DataFrame:
        """Fetch player stats with comprehensive filtering"""
        params = {'season[]': season}
        if team_ids:
            params['team_ids[]'] = team_ids
        if player_ids:
            params['player_ids[]'] = player_ids
        
        all_stats = []
        page = 1
        
        while True:
            current_params = params.copy()
            current_params['page'] = page
            current_params['per_page'] = 100
            
            data = self._make_request("stats", params=current_params, use_cache=use_cache)
            if data and 'data' in data:
                all_stats.extend(data['data'])
                
                # Check if there's a next page - handle different API response structures
                next_page = None
                if 'meta' in data and 'next_page' in data['meta']:
                    next_page = data['meta']['next_page']
                elif 'meta' in data and 'current_page' in data['meta']:
                    # If no next_page field, check if we've reached the end
                    current_page = data['meta'].get('current_page', page)
                    total_pages = data['meta'].get('total_pages', 1)
                    if current_page >= total_pages:
                        next_page = None
                    else:
                        next_page = current_page + 1
                
                if next_page is None:
                    break
                page = next_page
            else:
                break
        
        if all_stats:
            df = pd.DataFrame(all_stats)
            
            # Clean and standardize stats
            numeric_columns = ['pts', 'reb', 'ast', 'stl', 'blk', 'turnover', 'pf', 'fg3a', 'fg3m', 'fga', 'fgm', 'fta', 'ftm']
            for col in numeric_columns:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
            
            # Calculate additional metrics
            if 'fga' in df.columns and 'fgm' in df.columns:
                df['fg_pct'] = np.where(df['fga'] > 0, df['fgm'] / df['fga'], 0)
            if 'fta' in df.columns and 'ftm' in df.columns:
                df['ft_pct'] = np.where(df['fta'] > 0, df['ftm'] / df['fta'], 0)
            if 'fg3a' in df.columns and 'fg3m' in df.columns:
                df['fg3_pct'] = np.where(df['fg3a'] > 0, df['fg3m'] / df['fg3a'], 0)
            
            logger.info(f"Fetched {len(df)} stat records for season {season}")
            return df
        
        return pd.DataFrame()
    
    def get_games(self, 
                  season: int, 
                  team_ids: Optional[List[int]] = None, 
                  dates: Optional[List[str]] = None,
                  use_cache: bool = True) -> pd.DataFrame:
        """Fetch games with comprehensive filtering"""
        # Convert season to proper format (e.g., 2024 for 2024-25 season)
        params = {'season': season}
        if team_ids:
            params['team_ids[]'] = team_ids
        if dates:
            params['dates[]'] = dates
        
        all_games = []
        page = 1
        
        while True:
            current_params = params.copy()
            current_params['page'] = page
            current_params['per_page'] = 100
            
            data = self._make_request("games", params=current_params, use_cache=use_cache)
            if data and 'data' in data:
                all_games.extend(data['data'])
                
                # Check if there's a next page - handle different API response structures
                next_page = None
                if 'meta' in data and 'next_page' in data['meta']:
                    next_page = data['meta']['next_page']
                elif 'meta' in data and 'current_page' in data['meta']:
                    # If no next_page field, check if we've reached the end
                    current_page = data['meta'].get('current_page', page)
                    total_pages = data['meta'].get('total_pages', 1)
                    if current_page >= total_pages:
                        next_page = None
                    else:
                        next_page = current_page + 1
                
                if next_page is None:
                    break
                page = next_page
            else:
                break
        
        if all_games:
            df = pd.DataFrame(all_games)
            
            # Clean and standardize game data
            df['date'] = pd.to_datetime(df['date'])
            df['home_score'] = pd.to_numeric(df['home_team_score'], errors='coerce').fillna(0)
            df['visitor_score'] = pd.to_numeric(df['visitor_team_score'], errors='coerce').fillna(0)
            df['total_points'] = df['home_score'] + df['visitor_score']
            
            # Add game outcome
            df['home_win'] = df['home_score'] > df['visitor_score']
            df['winner'] = np.where(df['home_win'], df['home_team'], df['visitor_team'])
            df['loser'] = np.where(df['home_win'], df['visitor_team'], df['home_team'])
            
            # Add margin of victory
            df['margin'] = abs(df['home_score'] - df['visitor_score'])
            
            # Filter by season to ensure we get the right data
            if 'season' in df.columns:
                df = df[df['season'] == season]
            
            logger.info(f"Fetched {len(df)} games for season {season}")
            return df
        
        return pd.DataFrame()
    
    def get_schedule_for_date_range(self, 
                                   start_date: datetime, 
                                   end_date: datetime,
                                   use_cache: bool = True) -> pd.DataFrame:
        """Get NBA schedule for a specific date range"""
        current_year = datetime.now().year
        current_month = datetime.now().month
        
        # NBA season typically runs from October to June
        # Determine which seasons to check based on the date range
        seasons = []
        
        # If we're in the offseason (July-September), look at previous season and upcoming season
        if current_month in [7, 8, 9]:
            seasons = [current_year - 1, current_year]
        else:
            # During the season, look at current season
            seasons = [current_year]
        
        all_games = []
        
        for season in seasons:
            try:
                games_df = self.get_games(season=season, use_cache=use_cache)
                if not games_df.empty:
                    # Filter by date range
                    mask = (games_df['date'] >= start_date) & (games_df['date'] <= end_date)
                    filtered_games = games_df[mask]
                    if not filtered_games.empty:
                        all_games.append(filtered_games)
            except Exception as e:
                logger.warning(f"Failed to fetch games for season {season}: {e}")
                continue
        
        if all_games:
            combined_df = pd.concat(all_games, ignore_index=True)
            combined_df = combined_df.sort_values('date')
            
            logger.info(f"Found {len(combined_df)} games in date range {start_date.date()} to {end_date.date()}")
            return combined_df
        
        logger.warning(f"No games found for date range {start_date.date()} to {end_date.date()}")
        return pd.DataFrame()
    
    def get_team_performance_summary(self, 
                                    team_id: int, 
                                    season: int,
                                    last_n_games: int = 10,
                                    use_cache: bool = True) -> Dict[str, Any]:
        """Get comprehensive team performance summary"""
        try:
            # Get team stats
            team_stats = self.get_stats(season=season, team_ids=[team_id], use_cache=use_cache)
            
            # Get recent games
            games = self.get_games(season=season, team_ids=[team_id], use_cache=use_cache)
            
            if games.empty:
                return {}
            
            # Sort by date and get last N games
            games = games.sort_values('date', ascending=False).head(last_n_games)
            
            # Calculate performance metrics
            home_games = games[games['home_team'] == team_id]
            away_games = games[games['visitor_team'] == team_id]
            
            # Overall performance
            total_games = len(games)
            wins = len(games[games['winner'] == team_id])
            win_rate = wins / total_games if total_games > 0 else 0
            
            # Scoring
            avg_points_for = games['total_points'].mean() if not games.empty else 0
            avg_points_against = games['total_points'].mean() if not games.empty else 0
            
            # Home/Away performance
            home_wins = len(home_games[home_games['winner'] == team_id]) if not home_games.empty else 0
            home_games_count = len(home_games)
            home_win_rate = home_wins / home_games_count if home_games_count > 0 else 0
            
            away_wins = len(away_games[away_games['winner'] == team_id]) if not away_games.empty else 0
            away_games_count = len(away_games)
            away_win_rate = away_wins / away_games_count if away_games_count > 0 else 0
            
            return {
                'team_id': team_id,
                'season': season,
                'total_games': total_games,
                'wins': wins,
                'win_rate': win_rate,
                'avg_points_for': avg_points_for,
                'avg_points_against': avg_points_against,
                'home_games': home_games_count,
                'home_wins': home_wins,
                'home_win_rate': home_win_rate,
                'away_games': away_games_count,
                'away_wins': away_wins,
                'away_win_rate': away_win_rate,
                'last_n_games': last_n_games
            }
            
        except Exception as e:
            logger.error(f"Failed to get team performance summary for team {team_id}: {e}")
            return {}
    
    def get_head_to_head_stats(self, 
                               team1_id: int, 
                               team2_id: int, 
                               season: int,
                               use_cache: bool = True) -> Dict[str, Any]:
        """Get head-to-head statistics between two teams"""
        try:
            games = self.get_games(season=season, use_cache=use_cache)
            
            if games.empty:
                return {}
            
            # Filter games between the two teams
            h2h_games = games[
                ((games['home_team'] == team1_id) & (games['visitor_team'] == team2_id)) |
                ((games['home_team'] == team2_id) & (games['visitor_team'] == team1_id))
            ]
            
            if h2h_games.empty:
                return {}
            
            # Calculate H2H statistics
            team1_wins = len(h2h_games[h2h_games['winner'] == team1_id])
            team2_wins = len(h2h_games[h2h_games['winner'] == team2_id])
            total_games = len(h2h_games)
            
            # Average scores
            team1_avg_score = h2h_games.apply(
                lambda x: x['home_score'] if x['home_team'] == team1_id else x['visitor_score'], axis=1
            ).mean()
            
            team2_avg_score = h2h_games.apply(
                lambda x: x['home_score'] if x['home_team'] == team2_id else x['visitor_score'], axis=1
            ).mean()
            
            # Total points
            avg_total_points = h2h_games['total_points'].mean()
            
            return {
                'team1_id': team1_id,
                'team2_id': team2_id,
                'season': season,
                'total_games': total_games,
                'team1_wins': team1_wins,
                'team2_wins': team2_wins,
                'team1_win_rate': team1_wins / total_games if total_games > 0 else 0,
                'team2_win_rate': team2_wins / total_games if total_games > 0 else 0,
                'team1_avg_score': team1_avg_score,
                'team2_avg_score': team2_avg_score,
                'avg_total_points': avg_total_points
            }
            
        except Exception as e:
            logger.error(f"Failed to get H2H stats for teams {team1_id} vs {team2_id}: {e}")
            return {}

if __name__ == "__main__":
    # Example usage and testing
    fetcher = EnhancedNBADataFetcher()
    
    # Test API connection
    print("Testing NBA Data Fetcher...")
    
    # Get teams
    teams = fetcher.get_teams()
    print(f"Fetched {len(teams)} teams")
    if not teams.empty:
        print("Sample teams:")
        print(teams[['full_name', 'abbreviation', 'conference']].head())
    
    # Get schedule for next 7 days
    start_date = datetime.now()
    end_date = start_date + timedelta(days=7)
    schedule = fetcher.get_schedule_for_date_range(start_date, end_date)
    print(f"\nFound {len(schedule)} games in next 7 days")
    
    if not schedule.empty:
        print("Sample games:")
        print(schedule[['date', 'home_team', 'visitor_team', 'total_points']].head())
