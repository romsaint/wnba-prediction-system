#!/usr/bin/env python3
"""
Enhanced Last 10 Games Feature Engineering
Fetches fresh, accurate team-level stats for last 10 games per team
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import sys
import os

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from src.providers.boxscore_client import BoxscoreClient
from src.providers.roster_client import RosterClient

logger = logging.getLogger(__name__)

class Last10Enhanced:
    """Enhanced last 10 games feature engineering with fresh data fetching"""
    
    def __init__(self, cache_dir: str = "data/cache/last10"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        self.boxscore_client = BoxscoreClient()
        self.roster_client = RosterClient()
        
        logger.info("Last10Enhanced initialized")
    
    def _is_fresh_cache(self, cache_file: Path, max_age_hours: int = 24) -> bool:
        """Check if cache file is fresh enough"""
        if not cache_file.exists():
            return False
        
        file_age = datetime.now() - datetime.fromtimestamp(cache_file.stat().st_mtime)
        return file_age < timedelta(hours=max_age_hours)
    
    def _is_upcoming_game(self, game_date: str) -> bool:
        """Check if game is upcoming (today or future)"""
        try:
            game_dt = datetime.fromisoformat(game_date.replace('Z', '+00:00'))
            today = datetime.now().date()
            return game_dt.date() >= today
        except Exception:
            return False
    
    def _calculate_team_stats(self, boxscore_data: Dict, team_name: str) -> Dict:
        """Calculate team-level stats from boxscore data"""
        try:
            teams = boxscore_data.get('teams', {})
            home_team = teams.get('home', {})
            away_team = teams.get('away', {})
            
            # Determine which team we're calculating for
            if home_team.get('name') == team_name:
                team_data = home_team
                opponent_data = away_team
            elif away_team.get('name') == team_name:
                team_data = away_team
                opponent_data = home_team
            else:
                logger.warning(f"Team {team_name} not found in boxscore data")
                return {}
            
            # Get team stats
            team_stats = team_data.get('stats', {})
            opponent_stats = opponent_data.get('stats', {})
            
            # Calculate advanced metrics
            team_pts = team_data.get('score', 0)
            opponent_pts = opponent_data.get('score', 0)
            
            # Basic stats
            fgm = team_stats.get('field_goals_made', 0)
            fga = team_stats.get('field_goals_att', 0)
            fg3m = team_stats.get('three_points_made', 0)
            fg3a = team_stats.get('three_points_att', 0)
            ftm = team_stats.get('free_throws_made', 0)
            fta = team_stats.get('free_throws_att', 0)
            reb = team_stats.get('rebounds', 0)
            ast = team_stats.get('assists', 0)
            tov = team_stats.get('turnovers', 0)
            stl = team_stats.get('steals', 0)
            blk = team_stats.get('blocks', 0)
            
            # Calculate percentages
            fg_pct = fgm / fga if fga > 0 else 0
            fg3_pct = fg3m / fg3a if fg3a > 0 else 0
            ft_pct = ftm / fta if fta > 0 else 0
            
            # Calculate pace (simplified)
            possessions = fga - reb + tov
            pace = possessions * 40 if possessions > 0 else 0  # 40-minute game
            
            # Calculate ORTG and DRTG (simplified)
            ortg = (team_pts / possessions * 100) if possessions > 0 else 0
            drtg = (opponent_pts / possessions * 100) if possessions > 0 else 0
            
            return {
                'PTS': team_pts,
                'REB': reb,
                'AST': ast,
                'STL': stl,
                'BLK': blk,
                'TOV': tov,
                'FGM': fgm,
                'FGA': fga,
                'FG%': fg_pct,
                '3PM': fg3m,
                '3PA': fg3a,
                '3P%': fg3_pct,
                'FTM': ftm,
                'FTA': fta,
                'FT%': ft_pct,
                'ORTG': ortg,
                'DRTG': drtg,
                'Pace': pace,
                'Margin': team_pts - opponent_pts,
                'Win': team_pts > opponent_pts
            }
            
        except Exception as e:
            logger.error(f"Error calculating team stats: {e}")
            return {}
    
    def _fetch_game_data(self, game_id: str, espn_game_id: Optional[str] = None, 
                        force_fresh: bool = False) -> Optional[Dict]:
        """Fetch game data using BoxscoreClient"""
        return self.boxscore_client.fetch_boxscore(game_id, espn_game_id, force_fresh)
    
    def get_last10_data(self, team_name: str, games_df: pd.DataFrame, 
                       force_fresh: bool = False) -> Dict:
        """
        Get last 10 games data for a team with fresh boxscore data
        
        Args:
            team_name: Team name
            games_df: DataFrame with game information
            force_fresh: Force fresh data fetch
        
        Returns:
            Dictionary with last 10 games statistics
        """
        cache_file = self.cache_dir / f"{team_name.replace(' ', '_')}_last10.json"
        
        # Check cache first (unless force_fresh)
        if not force_fresh and cache_file.exists():
            if self._is_fresh_cache(cache_file):
                logger.info(f"[Last10Enhanced] Team {team_name}: using fresh cache")
                with open(cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            else:
                logger.info(f"[Last10Enhanced] Team {team_name}: cache stale, fetching fresh")
        
        # Get team's last 10 games from games_df
        team_games = games_df[
            (games_df['home_team_name'] == team_name) |
            (games_df['away_team_name'] == team_name)
        ].copy()
        
        if team_games.empty:
            logger.warning(f"[Last10Enhanced] No games found for team {team_name}")
            return {}
        
        # Sort by date and take last 10
        team_games = team_games.sort_values('date', ascending=False).head(10)
        
        if team_games.empty:
            logger.warning(f"[Last10Enhanced] No recent games found for team {team_name}")
            return {}
        
        # Fetch fresh boxscore data for each game
        all_game_stats = []
        successful_games = 0
        
        for _, game in team_games.iterrows():
            game_id = game.get('game_id', '')
            espn_game_id = game.get('espn_game_id', '')
            game_date = game.get('date', '')
            
            # Check if this is an upcoming game
            is_upcoming = self._is_upcoming_game(str(game_date))
            
            if is_upcoming:
                logger.info(f"[Last10Enhanced] Game {game_id} is upcoming, skipping boxscore fetch")
                continue
            
            # Fetch boxscore data
            boxscore_data = self._fetch_game_data(game_id, espn_game_id, force_fresh)
            
            if boxscore_data:
                team_stats = self._calculate_team_stats(boxscore_data, team_name)
                if team_stats:
                    team_stats['game_id'] = game_id
                    team_stats['date'] = game_date
                    team_stats['opponent'] = game['away_team_name'] if game['home_team_name'] == team_name else game['home_team_name']
                    team_stats['home_away'] = 'Home' if game['home_team_name'] == team_name else 'Away'
                    all_game_stats.append(team_stats)
                    successful_games += 1
                else:
                    logger.warning(f"[Last10Enhanced] Failed to calculate stats for game {game_id}")
            else:
                logger.warning(f"[Last10Enhanced] Failed to fetch boxscore for game {game_id}")
        
        if not all_game_stats:
            logger.error(f"[Last10Enhanced] No successful game stats for team {team_name}")
            return {}
        
        # Calculate aggregated statistics
        df = pd.DataFrame(all_game_stats)
        
        wins = df['Win'].sum()
        losses = len(df) - wins
        win_rate = wins / len(df) if len(df) > 0 else 0
        
        # Calculate averages
        avg_stats = {
            'games_count': len(df),
            'wins': int(wins),
            'losses': int(losses),
            'win_rate': win_rate,
            'avg_points_for': df['PTS'].mean(),
            'avg_points_against': df['PTS'].mean() - df['Margin'].mean(),
            'avg_margin': df['Margin'].mean(),
            'avg_rebounds': df['REB'].mean(),
            'avg_assists': df['AST'].mean(),
            'avg_steals': df['STL'].mean(),
            'avg_blocks': df['BLK'].mean(),
            'avg_turnovers': df['TOV'].mean(),
            'avg_fg_pct': df['FG%'].mean(),
            'avg_3p_pct': df['3P%'].mean(),
            'avg_ft_pct': df['FT%'].mean(),
            'avg_ortg': df['ORTG'].mean(),
            'avg_drtg': df['DRTG'].mean(),
            'avg_pace': df['Pace'].mean(),
            'last_game_date': df['date'].iloc[0] if not df.empty else '',
            'successful_games': successful_games,
            'total_games_attempted': len(team_games)
        }
        
        # Add detailed game data
        avg_stats['games'] = all_game_stats
        
        # Cache the result
        with open(cache_file, 'w', encoding='utf-8') as f:
            json.dump(avg_stats, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"[Last10Enhanced] Team {team_name}: {successful_games}/{len(team_games)} games successful")
        return avg_stats
    
    def get_multiple_teams_last10(self, team_names: List[str], games_df: pd.DataFrame,
                                 force_fresh: bool = False) -> Dict[str, Dict]:
        """
        Get last 10 data for multiple teams efficiently
        
        Args:
            team_names: List of team names
            games_df: DataFrame with game information
            force_fresh: Force fresh data fetch
        
        Returns:
            Dict mapping team names to last 10 data
        """
        results = {}
        
        for team_name in team_names:
            logger.info(f"[Last10Enhanced] Processing team {team_name}")
            data = self.get_last10_data(team_name, games_df, force_fresh)
            if data:
                results[team_name] = data
            else:
                logger.warning(f"[Last10Enhanced] Failed to get data for team {team_name}")
        
        logger.info(f"[Last10Enhanced] Successfully processed {len(results)}/{len(team_names)} teams")
        return results


def main():
    """Test the Last10Enhanced class"""
    # This would need to be integrated with the main system
    # For now, just test the class initialization
    last10 = Last10Enhanced()
    print("Last10Enhanced initialized successfully")


if __name__ == "__main__":
    main()
