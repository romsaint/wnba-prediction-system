#!/usr/bin/env python3
"""
Production Sportradar Client for WNBA Data
Provides robust, production-ready access to Sportradar API for WNBA data
"""

import os
import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import logging
import time
import json
from pathlib import Path
import hashlib

logger = logging.getLogger(__name__)

class ProductionSportradarClient:
    """
    Production-ready Sportradar client with robust error handling,
    rate limiting, caching, and comprehensive data validation
    """
    
    def __init__(self, api_key: Optional[str] = None, cache_dir: str = "data/cache/sportradar"):
        self.api_key = api_key or os.getenv('SPORTRADAR_API_KEY')
        if not self.api_key:
            raise ValueError("SPORTRADAR_API_KEY not found in environment variables")
        
        self.base_url = "https://api.sportradar.us/wnba"
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Rate limiting
        self.requests_per_second = 2.0  # Conservative rate limit
        self.last_request_time = 0
        self.request_count = 0
        self.request_window_start = time.time()
        
        # Retry configuration
        self.max_retries = 3
        self.retry_delay = 1.0
        self.backoff_multiplier = 2.0
        
        # Cache configuration
        self.cache_ttl_hours = 24  # Cache for 24 hours
        
    def _rate_limit(self):
        """Enforce rate limiting"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        min_interval = 1.0 / self.requests_per_second
        
        if time_since_last < min_interval:
            sleep_time = min_interval - time_since_last
            time.sleep(sleep_time)
        
        self.last_request_time = time.time()
        self.request_count += 1
        
        # Reset counter every minute
        if current_time - self.request_window_start > 60:
            self.request_count = 0
            self.request_window_start = current_time
    
    def _get_cache_path(self, endpoint: str, params: Dict[str, Any]) -> Path:
        """Generate cache file path for request"""
        # Create a hash of the endpoint and parameters
        cache_key = f"{endpoint}_{hashlib.md5(json.dumps(params, sort_keys=True).encode()).hexdigest()}"
        return self.cache_dir / f"{cache_key}.json"
    
    def _is_cache_valid(self, cache_path: Path) -> bool:
        """Check if cache file is still valid"""
        if not cache_path.exists():
            return False
        
        # Check if cache is older than TTL
        cache_age = time.time() - cache_path.stat().st_mtime
        return cache_age < (self.cache_ttl_hours * 3600)
    
    def _load_from_cache(self, cache_path: Path) -> Optional[Dict[str, Any]]:
        """Load data from cache"""
        try:
            with open(cache_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load cache: {e}")
            return None
    
    def _save_to_cache(self, data: Dict[str, Any], cache_path: Path):
        """Save data to cache"""
        try:
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.warning(f"Failed to save cache: {e}")
    
    def _make_request(self, endpoint: str, params: Dict[str, Any] = None, use_cache: bool = True) -> Optional[Dict[str, Any]]:
        """Make API request with rate limiting, caching, and retry logic"""
        if params is None:
            params = {}
        
        # Add API key to params
        params['api_key'] = self.api_key
        
        # Check cache first
        if use_cache:
            cache_path = self._get_cache_path(endpoint, params)
            if self._is_cache_valid(cache_path):
                logger.debug(f"Loading from cache: {cache_path}")
                return self._load_from_cache(cache_path)
        
        # Make request with retry logic
        for attempt in range(self.max_retries):
            try:
                self._rate_limit()
                
                url = f"{self.base_url}/{endpoint}"
                logger.debug(f"Making request to: {url}")
                
                response = requests.get(url, params=params, timeout=30)
                
                if response.status_code == 200:
                    data = response.json()
                    
                    # Save to cache
                    if use_cache:
                        self._save_to_cache(data, cache_path)
                    
                    return data
                
                elif response.status_code == 429:
                    # Rate limited - wait longer
                    wait_time = self.retry_delay * (self.backoff_multiplier ** attempt)
                    logger.warning(f"Rate limited. Waiting {wait_time}s before retry {attempt + 1}")
                    time.sleep(wait_time)
                    continue
                
                elif response.status_code == 404:
                    logger.warning(f"Resource not found: {url}")
                    return None
                
                else:
                    logger.error(f"API request failed with status {response.status_code}: {response.text}")
                    if attempt < self.max_retries - 1:
                        wait_time = self.retry_delay * (self.backoff_multiplier ** attempt)
                        time.sleep(wait_time)
                        continue
                    return None
            
            except requests.exceptions.RequestException as e:
                logger.error(f"Request failed (attempt {attempt + 1}): {e}")
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (self.backoff_multiplier ** attempt)
                    time.sleep(wait_time)
                    continue
                return None
        
        return None
    
    def get_season_schedule(self, year: int) -> pd.DataFrame:
        """Get complete season schedule for a given year"""
        logger.info(f"Fetching season schedule for {year}")
        
        # Try daily schedule approach for better reliability
        start_date = datetime(year, 5, 1)  # WNBA season typically starts in May
        end_date = datetime(year, 9, 30)   # Season typically ends in September
        
        all_games = []
        current_date = start_date
        
        while current_date <= end_date:
            date_str = current_date.strftime('%Y-%m-%d')
            daily_schedule = self.get_daily_schedule(date_str)
            
            if not daily_schedule.empty:
                all_games.append(daily_schedule)
            
            current_date += timedelta(days=1)
        
        if all_games:
            combined_schedule = pd.concat(all_games, ignore_index=True)
            logger.info(f"Retrieved {len(combined_schedule)} games for {year}")
            return combined_schedule
        else:
            logger.warning(f"No games found for {year}")
            return pd.DataFrame()
    
    def get_daily_schedule(self, date: str) -> pd.DataFrame:
        """Get schedule for a specific date"""
        endpoint = f"games/{date}/schedule.json"
        data = self._make_request(endpoint)
        
        if not data or 'games' not in data:
            return pd.DataFrame()
        
        games = []
        for game in data['games']:
            try:
                game_info = {
                    'game_id': game.get('id'),
                    'date': date,
                    'scheduled': game.get('scheduled'),
                    'home_team': game.get('home', {}).get('name', ''),
                    'away_team': game.get('away', {}).get('name', ''),
                    'home_alias': game.get('home', {}).get('alias', ''),
                    'away_alias': game.get('away', {}).get('alias', ''),
                    'status': game.get('status', ''),
                    'venue': game.get('venue', {}).get('name', ''),
                    'season': game.get('season', {}).get('year', ''),
                    'season_type': game.get('season', {}).get('type', '')
                }
                games.append(game_info)
            except Exception as e:
                logger.warning(f"Failed to parse game: {e}")
                continue
        
        return pd.DataFrame(games)
    
    def get_game_boxscore(self, game_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed boxscore for a specific game"""
        endpoint = f"games/{game_id}/boxscore.json"
        data = self._make_request(endpoint)
        
        if not data:
            return None
        
        return data
    
    def get_game_summary(self, game_id: str) -> Optional[Dict[str, Any]]:
        """Get game summary for a specific game"""
        endpoint = f"games/{game_id}/summary.json"
        data = self._make_request(endpoint)
        
        if not data:
            return None
        
        return data
    
    def get_player_stats(self, game_id: str) -> pd.DataFrame:
        """Get player statistics for a specific game"""
        # Try summary endpoint first (more reliable for player stats)
        summary_data = self.get_game_summary(game_id)
        
        if not summary_data:
            logger.warning(f"No summary data available for game {game_id}")
            return pd.DataFrame()
        
        player_stats = []
        
        try:
            # Extract player stats from both teams
            for team_key in ['home', 'away']:
                if team_key not in summary_data:
                    continue
                
                team_data = summary_data[team_key]
                team_name = team_data.get('name', '')
                
                if 'players' in team_data:
                    for player in team_data['players']:
                        try:
                            stats = self._parse_player_stats(player, team_name, game_id)
                            if stats:
                                player_stats.append(stats)
                        except Exception as e:
                            logger.warning(f"Failed to parse player stats: {e}")
                            continue
            
            return pd.DataFrame(player_stats)
            
        except Exception as e:
            logger.error(f"Failed to extract player stats from game {game_id}: {e}")
            return pd.DataFrame()
    
    def _parse_player_stats(self, player_data: Dict[str, Any], team_name: str, game_id: str) -> Optional[Dict[str, Any]]:
        """Parse individual player statistics"""
        try:
            # Extract basic player info
            player_name = player_data.get('full_name', '')
            if not player_name:
                return None
            
            # Extract statistics
            statistics = player_data.get('statistics', {})
            
            # Parse minutes (handle both "MM:SS" and numeric formats)
            minutes_str = statistics.get('minutes', '0:00')
            if isinstance(minutes_str, str) and ':' in minutes_str:
                try:
                    mins, secs = minutes_str.split(':')
                    total_minutes = int(mins) + int(secs) / 60.0
                except:
                    total_minutes = 0.0
            else:
                total_minutes = float(minutes_str) if minutes_str else 0.0
            
            # Only include players who actually played
            if total_minutes == 0:
                return None
            
            stats = {
                'game_id': game_id,
                'player_name': player_name,
                'team_name': team_name,
                'MIN': minutes_str,
                'FGM': int(statistics.get('field_goals_made', 0)),
                'FGA': int(statistics.get('field_goals_att', 0)),
                'FG%': round(float(statistics.get('field_goals_pct', 0)) * 100, 1) if statistics.get('field_goals_pct') else 0.0,
                '3PM': int(statistics.get('three_points_made', 0)),
                '3PA': int(statistics.get('three_points_att', 0)),
                '3P%': round(float(statistics.get('three_points_pct', 0)) * 100, 1) if statistics.get('three_points_pct') else 0.0,
                'FTM': int(statistics.get('free_throws_made', 0)),
                'FTA': int(statistics.get('free_throws_att', 0)),
                'FT%': round(float(statistics.get('free_throws_pct', 0)) * 100, 1) if statistics.get('free_throws_pct') else 0.0,
                'REB': int(statistics.get('rebounds', 0)),
                'AST': int(statistics.get('assists', 0)),
                'STL': int(statistics.get('steals', 0)),
                'BLK': int(statistics.get('blocks', 0)),
                'TO': int(statistics.get('turnovers', 0)),
                'PTS': int(statistics.get('points', 0)),
                '+/-': int(statistics.get('plus_minus', 0))
            }
            
            return stats
            
        except Exception as e:
            logger.warning(f"Failed to parse player stats: {e}")
            return None
    
    def get_team_roster(self, team_id: str) -> pd.DataFrame:
        """Get team roster"""
        endpoint = f"teams/{team_id}/profile.json"
        data = self._make_request(endpoint)
        
        if not data or 'players' not in data:
            return pd.DataFrame()
        
        roster = []
        for player in data['players']:
            try:
                player_info = {
                    'player_id': player.get('id'),
                    'player_name': player.get('full_name', ''),
                    'position': player.get('position', ''),
                    'height': player.get('height', ''),
                    'weight': player.get('weight', ''),
                    'jersey_number': player.get('jersey_number', ''),
                    'college': player.get('college', ''),
                    'country': player.get('country', ''),
                    'birth_date': player.get('birth_date', ''),
                    'rookie_year': player.get('rookie_year', '')
                }
                roster.append(player_info)
            except Exception as e:
                logger.warning(f"Failed to parse player info: {e}")
                continue
        
        return pd.DataFrame(roster)
    
    def get_team_stats(self, team_id: str, season: int) -> pd.DataFrame:
        """Get team statistics for a season"""
        endpoint = f"seasons/{season}/teams/{team_id}/statistics.json"
        data = self._make_request(endpoint)
        
        if not data:
            return pd.DataFrame()
        
        # Parse team statistics
        team_stats = []
        try:
            stats_data = data.get('statistics', {})
            team_stats.append({
                'team_id': team_id,
                'season': season,
                'games_played': stats_data.get('games_played', 0),
                'wins': stats_data.get('wins', 0),
                'losses': stats_data.get('losses', 0),
                'win_percentage': stats_data.get('win_percentage', 0.0),
                'points_per_game': stats_data.get('points_per_game', 0.0),
                'field_goals_made': stats_data.get('field_goals_made', 0),
                'field_goals_attempted': stats_data.get('field_goals_attempted', 0),
                'field_goal_percentage': stats_data.get('field_goal_percentage', 0.0),
                'three_pointers_made': stats_data.get('three_pointers_made', 0),
                'three_pointers_attempted': stats_data.get('three_pointers_attempted', 0),
                'three_point_percentage': stats_data.get('three_point_percentage', 0.0),
                'free_throws_made': stats_data.get('free_throws_made', 0),
                'free_throws_attempted': stats_data.get('free_throws_attempted', 0),
                'free_throw_percentage': stats_data.get('free_throw_percentage', 0.0),
                'rebounds_per_game': stats_data.get('rebounds_per_game', 0.0),
                'assists_per_game': stats_data.get('assists_per_game', 0.0),
                'steals_per_game': stats_data.get('steals_per_game', 0.0),
                'blocks_per_game': stats_data.get('blocks_per_game', 0.0),
                'turnovers_per_game': stats_data.get('turnovers_per_game', 0.0)
            })
        except Exception as e:
            logger.error(f"Failed to parse team stats: {e}")
        
        return pd.DataFrame(team_stats)
    
    def validate_api_key(self) -> bool:
        """Validate API key by making a simple request"""
        try:
            # Try to get today's schedule
            today = datetime.now().strftime('%Y-%m-%d')
            data = self.get_daily_schedule(today)
            return True
        except Exception as e:
            logger.error(f"API key validation failed: {e}")
            return False

def main():
    """Test the Sportradar client"""
    import logging
    logging.basicConfig(level=logging.INFO)
    
    client = ProductionSportradarClient()
    
    # Test API key
    if not client.validate_api_key():
        print("❌ API key validation failed")
        return
    
    print("✅ API key validated")
    
    # Test getting today's schedule
    today = datetime.now().strftime('%Y-%m-%d')
    schedule = client.get_daily_schedule(today)
    print(f"📅 Today's schedule: {len(schedule)} games")
    
    if not schedule.empty:
        print("Games:")
        for _, game in schedule.iterrows():
            print(f"  {game['away_team']} @ {game['home_team']} ({game['status']})")

if __name__ == "__main__":
    main()


