#!/usr/bin/env python3
"""
Generate upcoming player stats for WNBA matches using Sportradar API
Collects player boxscore data strictly by game_id, not by "last X days"
"""

import argparse
import json
import logging
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Set
import pandas as pd
import requests

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SportradarPlayerStatsCollector:
    """Collects player stats from Sportradar API by game_id"""
    
    def __init__(self, api_key: str, rate_delay_ms: int = 250, cache_dir: str = "data/cache/sportradar"):
        self.api_key = api_key
        self.rate_delay_ms = rate_delay_ms
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Create subdirectories
        (self.cache_dir / "schedules").mkdir(exist_ok=True)
        (self.cache_dir / "games").mkdir(exist_ok=True)
        
        # Setup logging
        self.log_file = Path("reports/upcoming/_logs/sportradar_requests.log")
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Stats tracking
        self.stats = {
            'cache_hits': 0,
            'cache_misses': 0,
            'api_calls': 0,
            'total_games': 0,
            'total_game_ids': 0
        }
    
    def _log_request(self, url: str, status: str, response_time: float):
        """Log API request details"""
        safe_url = url.replace(self.api_key, "***")
        log_entry = f"{datetime.now().isoformat()},{safe_url},{status},{response_time:.3f}\n"
        
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(log_entry)
    
    def _rate_limit(self):
        """Apply rate limiting"""
        time.sleep(self.rate_delay_ms / 1000.0)
    
    def _make_request(self, url: str) -> Optional[Dict]:
        """Make rate-limited API request with caching"""
        start_time = time.time()
        
        # Check cache first
        cache_key = url.replace(self.api_key, "***").replace("/", "_").replace("?", "_")
        cache_file = self.cache_dir / f"{cache_key}.json"
        
        if cache_file.exists():
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                self.stats['cache_hits'] += 1
                self._log_request(url, "CACHE_HIT", time.time() - start_time)
                return data
            except Exception:
                pass
        
        # Make API request
        self._rate_limit()
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Cache response
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
            
            self.stats['cache_misses'] += 1
            self.stats['api_calls'] += 1
            self._log_request(url, "SUCCESS", time.time() - start_time)
            
            return data
            
        except Exception as e:
            self._log_request(url, f"ERROR:{str(e)}", time.time() - start_time)
            logger.error(f"API request failed: {e}")
            return None
    
    def get_team_hierarchy(self) -> Dict[str, str]:
        """Get team hierarchy from Sportradar"""
        url = f"https://api.sportradar.com/wnba/trial/v8/en/league/hierarchy.json?api_key={self.api_key}"
        data = self._make_request(url)
        
        if not data:
            return {}
        
        teams = {}
        try:
            for conference in data.get('conferences', []):
                for division in conference.get('divisions', []):
                    for team in division.get('teams', []):
                        team_id = team.get('id')
                        team_name = team.get('name')
                        if team_id and team_name:
                            teams[team_name] = team_id
        except Exception as e:
            logger.error(f"Error parsing hierarchy: {e}")
        
        return teams
    
    def get_season_schedule(self, season: str, team_id: str) -> Optional[Dict]:
        """Get season schedule for a specific team"""
        url = f"https://api.sportradar.com/wnba/trial/v8/en/seasons/{season}/reg/schedule.json?api_key={self.api_key}"
        data = self._make_request(url)
        
        if not data:
            return None
        
        # Filter games for specific team
        team_games = []
        for game in data.get('games', []):
            home_team = game.get('home', {}).get('id')
            away_team = game.get('away', {}).get('id')
            
            if home_team == team_id or away_team == team_id:
                team_games.append(game)
        
        return {'games': team_games}
    
    def find_game_id(self, target_date: str, home_team_id: str, away_team_id: str, 
                     season: str, team_schedules: Dict[str, Dict]) -> Optional[str]:
        """Find game_id for a specific match"""
        target_dt = pd.to_datetime(target_date)
        
        # Check both teams' schedules
        for team_id in [home_team_id, away_team_id]:
            if team_id not in team_schedules:
                continue
            
            schedule = team_schedules[team_id]
            for game in schedule.get('games', []):
                game_date = pd.to_datetime(game.get('scheduled'))
                game_home = game.get('home', {}).get('id')
                game_away = game.get('away', {}).get('id')
                
                # Check if this is the right match
                if (game_home == home_team_id and game_away == away_team_id) or \
                   (game_home == away_team_id and game_away == home_team_id):
                    
                    # Check date tolerance (±1 day)
                    date_diff = abs((game_date - target_dt).days)
                    if date_diff <= 1:
                        return game.get('id')
        
        return None
    
    def get_game_boxscore(self, game_id: str) -> Optional[Dict]:
        """Get game boxscore from Sportradar"""
        # Try boxscore first, fallback to summary
        urls = [
            f"https://api.sportradar.com/wnba/trial/v8/en/games/{game_id}/boxscore.json?api_key={self.api_key}",
            f"https://api.sportradar.com/wnba/trial/v8/en/games/{game_id}/summary.json?api_key={self.api_key}"
        ]
        
        for url in urls:
            data = self._make_request(url)
            if data:
                return data
        
        return None
    
    def parse_player_stats(self, boxscore_data: Dict, game_id: str, target_team_id: str) -> List[Dict]:
        """Parse player stats from boxscore data"""
        players = []
        
        # Determine if target team is home or away
        home_team_id = boxscore_data.get('home', {}).get('id')
        away_team_id = boxscore_data.get('away', {}).get('id')
        
        if target_team_id == home_team_id:
            team_data = boxscore_data.get('home', {})
            home_away = 'home'
            opponent_id = away_team_id
            opponent_name = boxscore_data.get('away', {}).get('name', '')
        elif target_team_id == away_team_id:
            team_data = boxscore_data.get('away', {})
            home_away = 'away'
            opponent_id = home_team_id
            opponent_name = boxscore_data.get('home', {}).get('name', '')
        else:
            return []
        
        team_name = team_data.get('name', '')
        game_date = boxscore_data.get('scheduled', '')
        
        # Parse player statistics
        for player in team_data.get('players', []):
            if not player.get('played', False):
                continue
            
            stats = player.get('statistics', {})
            
            player_data = {
                'game_id': game_id,
                'game_date_utc': game_date,
                'team_id': target_team_id,
                'team_name': team_name,
                'opponent_id': opponent_id,
                'opponent_name': opponent_name,
                'home_away': home_away,
                'player_id': player.get('id', ''),
                'player_name': player.get('full_name', ''),
                'starter': player.get('starter', False),
                'position': player.get('position', ''),
                'MIN': stats.get('minutes', 0),
                'PTS': stats.get('points', 0),
                'REB': stats.get('rebounds', 0),
                'AST': stats.get('assists', 0),
                'STL': stats.get('steals', 0),
                'BLK': stats.get('blocks', 0),
                'TOV': stats.get('turnovers', 0),
                'FGM': stats.get('field_goals_made', 0),
                'FGA': stats.get('field_goals_attempted', 0),
                'TPM': stats.get('three_points_made', 0),
                'TPA': stats.get('three_points_attempted', 0),
                'FTM': stats.get('free_throws_made', 0),
                'FTA': stats.get('free_throws_attempted', 0),
                'FG_PCT': stats.get('field_goals_percentage', 0),
                'TP_PCT': stats.get('three_points_percentage', 0),
                'FT_PCT': stats.get('free_throws_percentage', 0),
                'PLUS_MINUS': stats.get('plus_minus', 0)
            }
            
            players.append(player_data)
        
        return players
    
    def collect_team_stats(self, team_name: str, target_dates: List[Tuple[str, str, str]], 
                          season: str = "2025") -> Tuple[List[Dict], List[str]]:
        """Collect player stats for a team over specific dates"""
        # Get team hierarchy
        hierarchy = self.get_team_hierarchy()
        team_id = hierarchy.get(team_name)
        
        if not team_id:
            logger.warning(f"Team {team_name} not found in hierarchy")
            return [], []
        
        # Get season schedule for this team
        schedule = self.get_season_schedule(season, team_id)
        if not schedule:
            logger.warning(f"No schedule found for {team_name} in season {season}")
            return [], []
        
        team_schedules = {team_id: schedule}
        
        # Find game_ids for target dates
        game_ids = []
        for target_date, home_team, away_team in target_dates:
            home_id = hierarchy.get(home_team)
            away_id = hierarchy.get(away_team)
            
            if not home_id or not away_id:
                continue
            
            game_id = self.find_game_id(target_date, home_id, away_id, season, team_schedules)
            if game_id:
                game_ids.append(game_id)
        
        # Collect boxscore data
        all_players = []
        for game_id in game_ids:
            boxscore = self.get_game_boxscore(game_id)
            if boxscore:
                players = self.parse_player_stats(boxscore, game_id, team_id)
                all_players.extend(players)
        
        self.stats['total_games'] += len(target_dates)
        self.stats['total_game_ids'] += len(game_ids)
        
        return all_players, game_ids
    
    def generate_summary_stats(self, players_data: List[Dict]) -> List[Dict]:
        """Generate summary statistics from raw player data"""
        if not players_data:
            return []
        
        df = pd.DataFrame(players_data)
        
        # Group by player and aggregate
        summary = df.groupby(['player_id', 'player_name']).agg({
            'game_id': 'count',  # GP
            'MIN': ['mean', 'sum'],
            'PTS': ['mean', 'sum'],
            'REB': ['mean', 'sum'],
            'AST': ['mean', 'sum'],
            'STL': ['mean', 'sum'],
            'BLK': ['mean', 'sum'],
            'TOV': ['mean', 'sum'],
            'FG_PCT': 'mean',
            'TP_PCT': 'mean',
            'FT_PCT': 'mean',
            'PLUS_MINUS': 'mean'
        }).reset_index()
        
        # Flatten column names
        summary.columns = [
            'player_id', 'player_name', 'GP', 
            'MIN_avg', 'MIN_sum', 'PTS_avg', 'PTS_sum', 'REB_avg', 'REB_sum',
            'AST_avg', 'AST_sum', 'STL_avg', 'STL_sum', 'BLK_avg', 'BLK_sum',
            'TOV_avg', 'TOV_sum', 'FG_PCT', 'TP_PCT', 'FT_PCT', 'PLUS_MINUS_avg'
        ]
        
        # Sort by PTS_avg descending
        summary = summary.sort_values('PTS_avg', ascending=False)
        
        return summary.to_dict('records')
    
    def save_player_stats(self, players_data: List[Dict], summary_data: List[Dict], 
                         output_file: str, summary_file: str):
        """Save player stats to CSV files"""
        if players_data:
            df = pd.DataFrame(players_data)
            df.to_csv(output_file, index=False)
        
        if summary_data:
            df_summary = pd.DataFrame(summary_data)
            df_summary.to_csv(summary_file, index=False)
    
    def print_stats(self):
        """Print collection statistics"""
        logger.info(f"Collection completed:")
        logger.info(f"  Cache hits: {self.stats['cache_hits']}")
        logger.info(f"  Cache misses: {self.stats['cache_misses']}")
        logger.info(f"  API calls: {self.stats['api_calls']}")
        logger.info(f"  Total games: {self.stats['total_games']}")
        logger.info(f"  Total game IDs: {self.stats['total_game_ids']}")


def main():
    parser = argparse.ArgumentParser(description='Generate upcoming player stats using Sportradar API')
    parser.add_argument('--days', type=int, default=3, help='Number of upcoming days to process')
    parser.add_argument('--out-dir', type=str, default='reports/upcoming', help='Output directory')
    parser.add_argument('--api-key', type=str, required=True, help='Sportradar API key')
    parser.add_argument('--rate-delay-ms', type=int, default=250, help='Rate limiting delay in milliseconds')
    parser.add_argument('--force', action='store_true', help='Force regeneration of existing files')
    parser.add_argument('--refresh-cache', action='store_true', help='Ignore cache and re-download everything')
    
    args = parser.parse_args()
    
    # Initialize collector
    collector = SportradarPlayerStatsCollector(args.api_key, args.rate_delay_ms)
    
    # TODO: Implement main logic to process upcoming matches
    # This will integrate with the existing upcoming reports system
    
    collector.print_stats()


if __name__ == '__main__':
    main()
