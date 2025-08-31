#!/usr/bin/env python3
import requests
import json
import time
import pandas as pd
from pathlib import Path
from typing import Dict, Optional, List, Tuple
from datetime import datetime

from sportradar_logger import SportradarLogger

class SportradarPlayerStats:
    """Collects player statistics from Sportradar API"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.logger = SportradarLogger()
    
    def get_game_summary(self, game_id: str) -> Optional[dict]:
        """Get game summary with player statistics"""
        try:
            url = f"https://api.sportradar.com/wnba/trial/v8/en/games/{game_id}/summary.json?api_key={self.api_key}"
            response = requests.get(url, timeout=30)
            
            self.logger.api_request(url, response.status_code)
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 429:
                self.logger.warning(f"Rate limit hit for game {game_id}")
                time.sleep(2)  # Wait longer for rate limit
                return None
            else:
                self.logger.error(f"Failed to get game summary for {game_id}: {response.status_code}")
                return None
                
        except Exception as e:
            self.logger.error(f"Error fetching game summary for {game_id}: {e}")
            return None
    
    def extract_player_stats(self, game_summary: dict, game_date: str, game_id: str) -> List[dict]:
        """Extract player statistics from game summary"""
        player_stats = []
        
        try:
            # Extract home team player stats
            if 'home' in game_summary and 'players' in game_summary['home']:
                team_name = game_summary['home'].get('name', '')
                for player in game_summary['home']['players']:
                    if 'statistics' in player and player.get('played', False):
                        stats = self._parse_player_statistics(player, team_name, game_date, game_id)
                        if stats:
                            player_stats.append(stats)
            
            # Extract away team player stats
            if 'away' in game_summary and 'players' in game_summary['away']:
                team_name = game_summary['away'].get('name', '')
                for player in game_summary['away']['players']:
                    if 'statistics' in player and player.get('played', False):
                        stats = self._parse_player_statistics(player, team_name, game_date, game_id)
                        if stats:
                            player_stats.append(stats)
            
        except Exception as e:
            self.logger.error(f"Error extracting player stats from game {game_id}: {e}")
        
        return player_stats
    
    def _parse_player_statistics(self, player: dict, team_name: str, game_date: str, game_id: str) -> Optional[dict]:
        """Parse individual player statistics"""
        try:
            stats = player.get('statistics', {})
            
            # Parse time to decimal minutes
            minutes = self._parse_time_to_minutes(stats.get('minutes', 0))
            
            # Safe numeric conversion
            def safe_numeric(value, default=0.0):
                if pd.isna(value) or value == '':
                    return default
                try:
                    return float(value)
                except:
                    return default
            
            player_data = {
                'date': game_date,
                'game_id': game_id,
                'player_name': player.get('full_name', ''),
                'team_name': team_name,
                'MIN': minutes,
                'PTS': safe_numeric(stats.get('points', 0)),
                'REB': safe_numeric(stats.get('rebounds', 0)),
                'AST': safe_numeric(stats.get('assists', 0)),
                'STL': safe_numeric(stats.get('steals', 0)),
                'BLK': safe_numeric(stats.get('blocks', 0)),
                'FG%': safe_numeric(stats.get('field_goals_pct', 0)),
                '3P%': safe_numeric(stats.get('three_points_pct', 0)),
                'FT%': safe_numeric(stats.get('free_throws_pct', 0)),
                'TO': safe_numeric(stats.get('turnovers', 0)),
                '+/-': safe_numeric(stats.get('pls_min', 0))
            }
            
            return player_data
            
        except Exception as e:
            self.logger.error(f"Error parsing player statistics: {e}")
            return None
    
    def _parse_time_to_minutes(self, time_str) -> float:
        """Convert time string like '35:03' to decimal minutes"""
        if pd.isna(time_str) or time_str == '':
            return 0.0
        try:
            if ':' in str(time_str):
                parts = str(time_str).split(':')
                if len(parts) == 2:
                    minutes = int(parts[0])
                    seconds = int(parts[1])
                    return float(minutes) + float(seconds) / 60.0
            return float(time_str)
        except:
            return 0.0
    
    def collect_last10_player_stats(self, team_schedules: Dict[int, dict], team_name: str, max_games: int = 10) -> pd.DataFrame:
        """Collect player statistics for last N games of a team"""
        all_player_stats = []
        games_processed = 0
        
        # Sort seasons and get games chronologically
        all_games = []
        for season, schedule in team_schedules.items():
            if 'games' in schedule:
                for game in schedule['games']:
                    game_date = game.get('scheduled', '')
                    if game_date:
                        all_games.append({
                            'season': season,
                            'game': game,
                            'date': game_date
                        })
        
        # Sort by date and take last N games
        all_games.sort(key=lambda x: x['date'], reverse=True)
        recent_games = all_games[:max_games]
        
        self.logger.info(f"Processing {len(recent_games)} recent games for {team_name}")
        
        for i, game_info in enumerate(recent_games):
            game = game_info['game']
            game_id = game.get('id')
            game_date = game_info['date']
            
            if not game_id:
                self.logger.warning(f"No game ID found for game on {game_date}")
                continue
            
            self.logger.info(f"Processing game {i+1}/{len(recent_games)}: {game_id}")
            
            # Get game summary
            game_summary = self.get_game_summary(game_id)
            if game_summary:
                # Extract player stats
                player_stats = self.extract_player_stats(game_summary, game_date, game_id)
                all_player_stats.extend(player_stats)
                games_processed += 1
                
                self.logger.info(f"Game {game_id}: {len(player_stats)} player records")
            else:
                self.logger.game_skipped(game_id, "Failed to get game summary")
            
            # Rate limiting between requests
            if i < len(recent_games) - 1:  # Don't sleep after last request
                time.sleep(1)
        
        # Create DataFrame
        if all_player_stats:
            df = pd.DataFrame(all_player_stats)
            self.logger.player_stats_collected(team_name, games_processed, len(df))
            return df
        else:
            self.logger.warning(f"No player stats collected for {team_name}")
            return pd.DataFrame()
    
    def collect_h2h_player_stats(self, team_schedules: Dict[int, dict], team_name: str, h2h_dates: List[str]) -> pd.DataFrame:
        """Collect player statistics for H2H games"""
        all_player_stats = []
        games_processed = 0
        
        # Convert H2H dates to set for faster lookup
        h2h_dates_set = set(h2h_dates)
        
        # Find games that match H2H dates
        h2h_games = []
        for season, schedule in team_schedules.items():
            if 'games' in schedule:
                for game in schedule['games']:
                    game_date = game.get('scheduled', '')
                    if game_date and game_date in h2h_dates_set:
                        h2h_games.append({
                            'season': season,
                            'game': game,
                            'date': game_date
                        })
        
        self.logger.info(f"Found {len(h2h_games)} H2H games for {team_name}")
        
        for i, game_info in enumerate(h2h_games):
            game = game_info['game']
            game_id = game.get('id')
            game_date = game_info['date']
            
            if not game_id:
                self.logger.warning(f"No game ID found for H2H game on {game_date}")
                continue
            
            self.logger.info(f"Processing H2H game {i+1}/{len(h2h_games)}: {game_id}")
            
            # Get game summary
            game_summary = self.get_game_summary(game_id)
            if game_summary:
                # Extract player stats
                player_stats = self.extract_player_stats(game_summary, game_date, game_id)
                all_player_stats.extend(player_stats)
                games_processed += 1
                
                self.logger.info(f"H2H Game {game_id}: {len(player_stats)} player records")
            else:
                self.logger.game_skipped(game_id, "Failed to get H2H game summary")
            
            # Rate limiting between requests
            if i < len(h2h_games) - 1:  # Don't sleep after last request
                time.sleep(1)
        
        # Create DataFrame
        if all_player_stats:
            df = pd.DataFrame(all_player_stats)
            self.logger.player_stats_collected(f"{team_name} H2H", games_processed, len(df))
            return df
        else:
            self.logger.warning(f"No H2H player stats collected for {team_name}")
            return pd.DataFrame()
