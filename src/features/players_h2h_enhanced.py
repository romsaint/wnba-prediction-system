#!/usr/bin/env python3
"""
Enhanced Players Head-to-Head Feature Engineering
Fetches fresh, accurate player-level stats for H2H games between specific teams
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

class PlayersH2HEnhanced:
    """Enhanced players head-to-head feature engineering with fresh data fetching"""
    
    def __init__(self, cache_dir: str = "data/cache/players_h2h"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        self.boxscore_client = BoxscoreClient()
        self.roster_client = RosterClient()
        
        logger.info("PlayersH2HEnhanced initialized")
    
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
    
    def get_players_h2h_data(self, team1: str, team2: str, games_df: pd.DataFrame,
                            force_fresh: bool = False) -> Dict:
        """
        Get players head-to-head data between two teams with fresh boxscore data
        
        Args:
            team1: First team name
            team2: Second team name
            games_df: DataFrame with game information
            force_fresh: Force fresh data fetch
        
        Returns:
            Dictionary with players H2H statistics
        """
        cache_key = f"{team1.replace(' ', '_')}_vs_{team2.replace(' ', '_')}"
        cache_file = self.cache_dir / f"{cache_key}_players_h2h.json"
        
        # Check cache first (unless force_fresh)
        if not force_fresh and cache_file.exists():
            if self._is_fresh_cache(cache_file):
                logger.info(f"[PlayersH2HEnhanced] {team1} vs {team2}: using fresh cache")
                with open(cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            else:
                logger.info(f"[PlayersH2HEnhanced] {team1} vs {team2}: cache stale, fetching fresh")
        
        # Get H2H games between the two teams
        h2h_games = games_df[
            ((games_df['home_team_name'] == team1) & (games_df['away_team_name'] == team2)) |
            ((games_df['home_team_name'] == team2) & (games_df['away_team_name'] == team1))
        ].copy()
        
        if h2h_games.empty:
            logger.warning(f"[PlayersH2HEnhanced] No H2H games found between {team1} and {team2}")
            return {}
        
        # Sort by date and take last 10
        h2h_games = h2h_games.sort_values('date', ascending=False).head(10)
        
        if h2h_games.empty:
            logger.warning(f"[PlayersH2HEnhanced] No recent H2H games found between {team1} and {team2}")
            return {}
        
        # Fetch fresh boxscore data for each game
        all_player_stats = []
        successful_games = 0
        
        for _, game in h2h_games.iterrows():
            game_id = game.get('game_id', '')
            espn_game_id = game.get('espn_game_id', '')
            game_date = game.get('date', '')
            
            # Check if this is an upcoming game
            is_upcoming = self._is_upcoming_game(str(game_date))
            
            if is_upcoming:
                logger.info(f"[PlayersH2HEnhanced] Game {game_id} is upcoming, skipping boxscore fetch")
                continue
            
            # Fetch boxscore data
            boxscore_data = self._fetch_game_data(game_id, espn_game_id, force_fresh)
            
            if boxscore_data:
                # Extract players for both teams
                team1_players = [
                    player for player in boxscore_data.get('players', [])
                    if player.get('team') == team1
                ]
                team2_players = [
                    player for player in boxscore_data.get('players', [])
                    if player.get('team') == team2
                ]
                
                if team1_players or team2_players:
                    # Process team1 players
                    for player_data in team1_players:
                        normalized_player = self._normalize_player_data(player_data, team1)
                        if normalized_player:
                            normalized_player['game_id'] = game_id
                            normalized_player['date'] = game_date
                            normalized_player['opponent'] = team2
                            normalized_player['home_away'] = (
                                'Home' if game['home_team_name'] == team1 else 'Away'
                            )
                            all_player_stats.append(normalized_player)
                    
                    # Process team2 players
                    for player_data in team2_players:
                        normalized_player = self._normalize_player_data(player_data, team2)
                        if normalized_player:
                            normalized_player['game_id'] = game_id
                            normalized_player['date'] = game_date
                            normalized_player['opponent'] = team1
                            normalized_player['home_away'] = (
                                'Home' if game['home_team_name'] == team2 else 'Away'
                            )
                            all_player_stats.append(normalized_player)
                    
                    successful_games += 1
                else:
                    logger.warning(f"[PlayersH2HEnhanced] No players found for teams {team1}/{team2} in game {game_id}")
            else:
                logger.warning(f"[PlayersH2HEnhanced] Failed to fetch boxscore for game {game_id}")
        
        if not all_player_stats:
            logger.error(f"[PlayersH2HEnhanced] No successful player stats for H2H between {team1} and {team2}")
            return {}
        
        # Calculate aggregated statistics per player
        df = pd.DataFrame(all_player_stats)
        
        # Group by player and team, calculate averages
        player_aggregates = df.groupby(['name', 'team']).agg({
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
        team1_stats = df[df['team'] == team1]
        team2_stats = df[df['team'] == team2]
        
        team_totals = {
            'total_games': successful_games,
            'team1_players': len(team1_stats['name'].unique()) if not team1_stats.empty else 0,
            'team2_players': len(team2_stats['name'].unique()) if not team2_stats.empty else 0,
            'team1_avg_pts': team1_stats.groupby('game_id')['PTS'].sum().mean() if not team1_stats.empty else 0,
            'team2_avg_pts': team2_stats.groupby('game_id')['PTS'].sum().mean() if not team2_stats.empty else 0,
            'team1_avg_reb': team1_stats.groupby('game_id')['REB'].sum().mean() if not team1_stats.empty else 0,
            'team2_avg_reb': team2_stats.groupby('game_id')['REB'].sum().mean() if not team2_stats.empty else 0,
            'team1_avg_ast': team1_stats.groupby('game_id')['AST'].sum().mean() if not team1_stats.empty else 0,
            'team2_avg_ast': team2_stats.groupby('game_id')['AST'].sum().mean() if not team2_stats.empty else 0,
        }
        
        result = {
            'team1': team1,
            'team2': team2,
            'per_player': per_player_stats,
            'per_game': all_player_stats,
            'team_totals': team_totals,
            'successful_games': successful_games,
            'total_games_attempted': len(h2h_games),
            'last_updated': datetime.now().isoformat()
        }
        
        # Cache the result
        with open(cache_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"[PlayersH2HEnhanced] {team1} vs {team2}: {successful_games}/{len(h2h_games)} games successful, {len(per_player_stats)} players")
        return result
    
    def get_multiple_h2h_players_data(self, team_pairs: List[Tuple[str, str]], games_df: pd.DataFrame,
                                     force_fresh: bool = False) -> Dict[str, Dict]:
        """
        Get players H2H data for multiple team pairs efficiently
        
        Args:
            team_pairs: List of (team1, team2) tuples
            games_df: DataFrame with game information
            force_fresh: Force fresh data fetch
        
        Returns:
            Dict mapping "team1_vs_team2" to players H2H data
        """
        results = {}
        
        for team1, team2 in team_pairs:
            logger.info(f"[PlayersH2HEnhanced] Processing H2H {team1} vs {team2}")
            data = self.get_players_h2h_data(team1, team2, games_df, force_fresh)
            if data:
                key = f"{team1}_vs_{team2}"
                results[key] = data
            else:
                logger.warning(f"[PlayersH2HEnhanced] Failed to get H2H data for {team1} vs {team2}")
        
        logger.info(f"[PlayersH2HEnhanced] Successfully processed {len(results)}/{len(team_pairs)} H2H pairs")
        return results


def main():
    """Test the PlayersH2HEnhanced class"""
    # This would need to be integrated with the main system
    # For now, just test the class initialization
    players_h2h = PlayersH2HEnhanced()
    print("PlayersH2HEnhanced initialized successfully")


if __name__ == "__main__":
    main()
