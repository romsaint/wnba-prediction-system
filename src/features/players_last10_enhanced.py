#!/usr/bin/env python3
"""
Enhanced Players Last 10 Games Feature Engineering
Fetches fresh, accurate player-level stats for last 10 games per team
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import sys
import os
import json

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from src.providers.boxscore_client import BoxscoreClient
from src.providers.roster_client import RosterClient

logger = logging.getLogger(__name__)

class PlayersLast10Enhanced:
    """Enhanced players last 10 games feature engineering with fresh data fetching"""
    
    def __init__(self, cache_dir: str = "data/cache/players_last10"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        self.boxscore_client = BoxscoreClient()
        self.roster_client = RosterClient()
        
        logger.info("PlayersLast10Enhanced initialized")
    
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
    
    def _normalize_player_data(self, player_data: Dict, team_name: str) -> Dict:
        """Normalize player data and validate against current roster"""
        try:
            # Validate player name against current roster
            validated_players = self.roster_client.validate_player_names([player_data], team_name)
            
            if not validated_players:
                logger.warning(f"Player {player_data.get('name', '')} not found in current roster for {team_name}")
                return None
            
            validated_player = validated_players[0]
            
            # Calculate additional metrics
            fgm = validated_player.get('FGM', 0)
            fga = validated_player.get('FGA', 0)
            fg3m = validated_player.get('3PM', 0)
            fg3a = validated_player.get('3PA', 0)
            ftm = validated_player.get('FTM', 0)
            fta = validated_player.get('FTA', 0)
            
            # Calculate efficiency rating
            pts = validated_player.get('PTS', 0)
            reb = validated_player.get('REB', 0)
            ast = validated_player.get('AST', 0)
            stl = validated_player.get('STL', 0)
            blk = validated_player.get('BLK', 0)
            tov = validated_player.get('TOV', 0)
            
            efficiency = pts + reb + ast + stl + blk - tov
            
            # Calculate true shooting percentage
            ts_attempts = fga + 0.44 * fta
            ts_pct = pts / (2 * ts_attempts) if ts_attempts > 0 else 0
            
            # Calculate usage rate (simplified)
            usage_rate = (fga + 0.44 * fta + tov) / 40 if validated_player.get('MIN', 0) > 0 else 0
            
            normalized = {
                'player_id': validated_player.get('player_id', ''),
                'name': validated_player.get('name', ''),
                'team': team_name,
                'MIN': validated_player.get('MIN', 0),
                'PTS': pts,
                'REB': reb,
                'AST': ast,
                'STL': stl,
                'BLK': blk,
                'TOV': tov,
                'FGM': fgm,
                'FGA': fga,
                'FG%': validated_player.get('FG%', 0),
                '3PM': fg3m,
                '3PA': fg3a,
                '3P%': validated_player.get('3P%', 0),
                'FTM': ftm,
                'FTA': fta,
                'FT%': validated_player.get('FT%', 0),
                'EFF': efficiency,
                'TS%': ts_pct,
                'USG%': usage_rate,
                'validated': True
            }
            
            return normalized
            
        except Exception as e:
            logger.error(f"Error normalizing player data: {e}")
            return None
    
    def _fetch_game_data(self, game_id: str, espn_game_id: Optional[str] = None, 
                        force_fresh: bool = False) -> Optional[Dict]:
        """Fetch game data using BoxscoreClient"""
        return self.boxscore_client.fetch_boxscore(game_id, espn_game_id, force_fresh)
    
    def get_players_last10_data(self, team_name: str, games_df: pd.DataFrame,
                               force_fresh: bool = False) -> Dict:
        """
        Get players last 10 games data for a team with fresh boxscore data
        
        Args:
            team_name: Team name
            games_df: DataFrame with game information
            force_fresh: Force fresh data fetch
        
        Returns:
            Dictionary with players last 10 games statistics
        """
        cache_file = self.cache_dir / f"{team_name.replace(' ', '_')}_players_last10.json"
        
        # Check cache first (unless force_fresh)
        if not force_fresh and cache_file.exists():
            if self._is_fresh_cache(cache_file):
                logger.info(f"[PlayersLast10Enhanced] Team {team_name}: using fresh cache")
                with open(cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            else:
                logger.info(f"[PlayersLast10Enhanced] Team {team_name}: cache stale, fetching fresh")
        
        # Get team's last 10 games from games_df
        team_games = games_df[
            (games_df['home_team_name'] == team_name) |
            (games_df['away_team_name'] == team_name)
        ].copy()
        
        if team_games.empty:
            logger.warning(f"[PlayersLast10Enhanced] No games found for team {team_name}")
            return {}
        
        # Sort by date and take last 10
        team_games = team_games.sort_values('date', ascending=False).head(10)
        
        if team_games.empty:
            logger.warning(f"[PlayersLast10Enhanced] No recent games found for team {team_name}")
            return {}
        
        # Fetch fresh boxscore data for each game
        all_player_stats = []
        successful_games = 0
        
        for _, game in team_games.iterrows():
            game_id = game.get('game_id', '')
            espn_game_id = game.get('espn_game_id', '')
            game_date = game.get('date', '')
            
            # Check if this is an upcoming game
            is_upcoming = self._is_upcoming_game(str(game_date))
            
            if is_upcoming:
                logger.info(f"[PlayersLast10Enhanced] Game {game_id} is upcoming, skipping boxscore fetch")
                continue
            
            # Fetch boxscore data
            boxscore_data = self._fetch_game_data(game_id, espn_game_id, force_fresh)
            
            if boxscore_data:
                # Extract players for this team
                team_players = [
                    player for player in boxscore_data.get('players', [])
                    if player.get('team') == team_name
                ]
                
                if team_players:
                    # Normalize and validate player data
                    for player_data in team_players:
                        normalized_player = self._normalize_player_data(player_data, team_name)
                        if normalized_player:
                            normalized_player['game_id'] = game_id
                            normalized_player['date'] = game_date
                            normalized_player['opponent'] = (
                                game['away_team_name'] if game['home_team_name'] == team_name 
                                else game['home_team_name']
                            )
                            normalized_player['home_away'] = (
                                'Home' if game['home_team_name'] == team_name else 'Away'
                            )
                            all_player_stats.append(normalized_player)
                    
                    successful_games += 1
                else:
                    logger.warning(f"[PlayersLast10Enhanced] No players found for team {team_name} in game {game_id}")
            else:
                logger.warning(f"[PlayersLast10Enhanced] Failed to fetch boxscore for game {game_id}")
        
        if not all_player_stats:
            logger.error(f"[PlayersLast10Enhanced] No successful player stats for team {team_name}")
            return {}
        
        # Calculate aggregated statistics per player
        df = pd.DataFrame(all_player_stats)
        
        # Group by player and calculate averages
        player_aggregates = df.groupby('name').agg({
            'MIN': 'mean',
            'PTS': 'mean',
            'REB': 'mean',
            'AST': 'mean',
            'STL': 'mean',
            'BLK': 'mean',
            'TOV': 'mean',
            'FGM': 'mean',
            'FGA': 'mean',
            'FG%': 'mean',
            '3PM': 'mean',
            '3PA': 'mean',
            '3P%': 'mean',
            'FTM': 'mean',
            'FTA': 'mean',
            'FT%': 'mean',
            'EFF': 'mean',
            'TS%': 'mean',
            'USG%': 'mean',
            'game_id': 'count'  # Count of games played
        }).reset_index()
        
        # Rename count column
        player_aggregates = player_aggregates.rename(columns={'game_id': 'games_played'})
        
        # Sort by efficiency
        player_aggregates = player_aggregates.sort_values('EFF', ascending=False)
        
        # Convert to list of dictionaries
        per_player_stats = player_aggregates.to_dict('records')
        
        # Calculate team totals
        team_totals = {
            'total_games': successful_games,
            'total_players': len(per_player_stats),
            'avg_team_pts': df.groupby('game_id')['PTS'].sum().mean() if not df.empty else 0,
            'avg_team_reb': df.groupby('game_id')['REB'].sum().mean() if not df.empty else 0,
            'avg_team_ast': df.groupby('game_id')['AST'].sum().mean() if not df.empty else 0,
        }
        
        result = {
            'team_name': team_name,
            'per_player': per_player_stats,
            'per_game': all_player_stats,
            'team_totals': team_totals,
            'successful_games': successful_games,
            'total_games_attempted': len(team_games),
            'last_updated': datetime.now().isoformat()
        }
        
        # Cache the result
        with open(cache_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"[PlayersLast10Enhanced] Team {team_name}: {successful_games}/{len(team_games)} games successful, {len(per_player_stats)} players")
        return result
    
    def get_multiple_teams_players_last10(self, team_names: List[str], games_df: pd.DataFrame,
                                        force_fresh: bool = False) -> Dict[str, Dict]:
        """
        Get players last 10 data for multiple teams efficiently
        
        Args:
            team_names: List of team names
            games_df: DataFrame with game information
            force_fresh: Force fresh data fetch
        
        Returns:
            Dict mapping team names to players last 10 data
        """
        results = {}
        
        for team_name in team_names:
            logger.info(f"[PlayersLast10Enhanced] Processing team {team_name}")
            data = self.get_players_last10_data(team_name, games_df, force_fresh)
            if data:
                results[team_name] = data
            else:
                logger.warning(f"[PlayersLast10Enhanced] Failed to get data for team {team_name}")
        
        logger.info(f"[PlayersLast10Enhanced] Successfully processed {len(results)}/{len(team_names)} teams")
        return results


def main():
    """Test the PlayersLast10Enhanced class"""
    # This would need to be integrated with the main system
    # For now, just test the class initialization
    players_last10 = PlayersLast10Enhanced()
    print("PlayersLast10Enhanced initialized successfully")


if __name__ == "__main__":
    main()
