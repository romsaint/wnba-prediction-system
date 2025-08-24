import requests
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import logging
from pathlib import Path
import json
import time

class SportradarManager:
    """
    Manages Sportradar API integration for fetching WNBA match schedules
    and team/player statistics for enhanced predictions.
    """
    
    def __init__(self, api_key: str, base_url: str = "https://api.sportradar.com/wnba/v8/en"):
        self.api_key = api_key
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'Authorization': f'Bearer {api_key}',
            'User-Agent': 'WNBA-Betting-System/1.0'
        })
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 1.0  # 1 second between requests
        
        # Cache for API responses
        self.cache_dir = Path("data/cache/sportradar")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_ttl = 3600  # 1 hour cache
        
        # Setup logging
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
    
    def _rate_limit(self):
        """Ensure we don't exceed API rate limits"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        if time_since_last < self.min_request_interval:
            time.sleep(self.min_request_interval - time_since_last)
        self.last_request_time = time.time()
    
    def _get_cache_path(self, endpoint: str) -> Path:
        """Generate cache file path for an endpoint"""
        # Create a safe filename from the endpoint
        safe_name = endpoint.replace('/', '_').replace('?', '_').replace('&', '_')
        return self.cache_dir / f"{safe_name}.json"
    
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
            self.logger.warning(f"Failed to save cache: {e}")
    
    def _make_request(self, endpoint: str, use_cache: bool = True) -> Optional[Dict]:
        """Make a rate-limited API request with optional caching"""
        cache_path = self._get_cache_path(endpoint)
        
        # Check cache first
        if use_cache and self._is_cache_valid(cache_path):
            cached_data = self._load_cache(cache_path)
            if cached_data:
                self.logger.info(f"Using cached data for {endpoint}")
                return cached_data
        
        # Make API request
        self._rate_limit()
        url = f"{self.base_url}/{endpoint}"
        
        try:
            response = self.session.get(url)
            response.raise_for_status()
            data = response.json()
            
            # Cache the response
            if use_cache:
                self._save_cache(cache_path, data)
            
            self.logger.info(f"Successfully fetched data from {endpoint}")
            return data
            
        except requests.exceptions.RequestException as e:
            self.logger.error(f"API request failed for {endpoint}: {e}")
            return None
    
    def get_daily_schedule(self, year: int, month: int, day: int) -> Optional[Dict]:
        """Get match schedule for a specific day"""
        endpoint = f"games/{year:04d}/{month:02d}/{day:02d}/schedule.json"
        return self._make_request(endpoint)
    
    def get_season_schedule(self, year: int) -> Optional[Dict]:
        """Get complete season schedule"""
        endpoint = f"games/{year}/schedule.json"
        return self._make_request(endpoint)
    
    def get_team_profile(self, team_id: str) -> Optional[Dict]:
        """Get detailed team profile and statistics"""
        endpoint = f"teams/{team_id}/profile.json"
        return self._make_request(endpoint)
    
    def get_player_profile(self, player_id: str) -> Optional[Dict]:
        """Get detailed player profile and statistics"""
        endpoint = f"players/{player_id}/profile.json"
        return self._make_request(endpoint)
    
    def get_season_statistics(self, season_id: str) -> Optional[Dict]:
        """Get season-wide statistics"""
        endpoint = f"seasons/{season_id}/statistics.json"
        return self._make_request(endpoint)
    
    def get_league_teams(self) -> Optional[Dict]:
        """Get list of all WNBA teams"""
        endpoint = "league/teams.json"
        return self._make_request(endpoint)
    
    def get_7_day_schedule(self, start_date: Optional[datetime] = None) -> pd.DataFrame:
        """
        Get match schedule for the next 7 days starting from start_date
        Returns a DataFrame with match information
        """
        if start_date is None:
            start_date = datetime.now()
        
        all_matches = []
        
        for i in range(7):
            current_date = start_date + timedelta(days=i)
            schedule = self.get_daily_schedule(
                current_date.year,
                current_date.month,
                current_date.day
            )
            
            if schedule and 'games' in schedule:
                for game in schedule['games']:
                    if game.get('status') == 'scheduled':
                        match_data = {
                            'date': current_date.strftime('%Y-%m-%d'),
                            'datetime': current_date,
                            'game_id': game.get('id'),
                            'scheduled_time': game.get('scheduled'),
                            'home_team': game.get('home', {}).get('name'),
                            'away_team': game.get('away', {}).get('name'),
                            'home_alias': game.get('home', {}).get('alias'),
                            'away_alias': game.get('away', {}).get('alias'),
                            'venue': game.get('venue', {}).get('name'),
                            'city': game.get('venue', {}).get('city'),
                            'state': game.get('venue', {}).get('state'),
                            'status': game.get('status')
                        }
                        all_matches.append(match_data)
        
        if all_matches:
            df = pd.DataFrame(all_matches)
            df = df.sort_values(['datetime', 'scheduled_time'])
            return df
        else:
            return pd.DataFrame()
    
    def get_team_statistics(self, team_name: str) -> Optional[Dict]:
        """Get current season statistics for a specific team"""
        # First get all teams to find the team ID
        teams_data = self.get_league_teams()
        if not teams_data or 'teams' not in teams_data:
            return None
        
        # Find team by name (case-insensitive)
        team_id = None
        for team in teams_data['teams']:
            if team.get('name', '').lower() == team_name.lower():
                team_id = team.get('id')
                break
        
        if team_id:
            return self.get_team_profile(team_id)
        
        return None
    
    def get_recent_form(self, team_name: str, games: int = 10) -> Optional[Dict]:
        """Get recent form and performance for a team"""
        team_stats = self.get_team_statistics(team_name)
        if not team_stats:
            return None
        
        # Extract recent performance metrics
        # This would depend on the actual API response structure
        # For now, return basic team info
        return {
            'team_name': team_name,
            'stats': team_stats.get('statistics', {}),
            'recent_games': team_stats.get('games', [])[-games:] if 'games' in team_stats else []
        }
    
    def get_matchup_history(self, team1: str, team2: str, seasons: int = 2) -> Optional[List[Dict]]:
        """Get head-to-head history between two teams"""
        # This would require fetching historical game data
        # Implementation depends on available API endpoints
        # For now, return placeholder
        return []
    
    def get_injury_report(self, team_name: str) -> Optional[List[Dict]]:
        """Get current injury report for a team"""
        # This would require specific injury/roster endpoints
        # Implementation depends on available API endpoints
        # For now, return placeholder
        return []
    
    def validate_api_key(self) -> bool:
        """Test if the API key is valid by making a simple request"""
        try:
            # Try to get league teams as a simple test
            teams = self.get_league_teams()
            return teams is not None and 'teams' in teams
        except Exception as e:
            self.logger.error(f"API key validation failed: {e}")
            return False
