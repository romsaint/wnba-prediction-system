#!/usr/bin/env python3
"""
Boxscore Validation Script
Checks last N days of games for missing, mismatched, or stale player stats
"""

import argparse
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import sys
import os
import json
from typing import Dict, List

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.providers.boxscore_client import BoxscoreClient
from src.providers.roster_client import RosterClient

logger = logging.getLogger(__name__)

class BoxscoreValidator:
    """Validates boxscore data quality and freshness"""
    
    def __init__(self):
        self.boxscore_client = BoxscoreClient()
        self.roster_client = RosterClient()
        
        # Validation results
        self.results = {
            'total_games': 0,
            'successful_fetches': 0,
            'failed_fetches': 0,
            'stale_cache': 0,
            'missing_players': 0,
            'invalid_names': 0,
            'data_quality_issues': 0,
            'issues': []
        }
    
    def validate_games(self, days: int = 30, force_fresh: bool = False) -> Dict:
        """
        Validate games from the last N days
        
        Args:
            days: Number of days to check
            force_fresh: Force fresh data fetch
        
        Returns:
            Validation results dictionary
        """
        logger.info(f"Validating games from last {days} days")
        
        # Load games data
        games_df = self._load_games_data()
        if games_df.empty:
            logger.error("No games data found")
            return self.results
        
        # Filter to last N days
        cutoff_date = datetime.now() - timedelta(days=days)
        recent_games = games_df[games_df['date'] >= cutoff_date]
        
        logger.info(f"Found {len(recent_games)} games in last {days} days")
        self.results['total_games'] = len(recent_games)
        
        # Validate each game
        for _, game in recent_games.iterrows():
            self._validate_single_game(game, force_fresh)
        
        # Generate summary
        self._generate_summary()
        
        return self.results
    
    def _load_games_data(self) -> pd.DataFrame:
        """Load games data from parquet file"""
        try:
            games_path = Path("data/parquet/matches/wnba_real_matches.parquet")
            if not games_path.exists():
                logger.error(f"Games file not found: {games_path}")
                return pd.DataFrame()
            
            df = pd.read_parquet(games_path)
            # Ensure datetime type for date column
            if 'date' in df.columns:
                try:
                    df['date'] = pd.to_datetime(df['date'], utc=False, errors='coerce')
                except Exception:
                    pass
            logger.info(f"Loaded {len(df)} games from {games_path}")
            return df
            
        except Exception as e:
            logger.error(f"Error loading games data: {e}")
            return pd.DataFrame()
    
    def _validate_single_game(self, game: pd.Series, force_fresh: bool = False):
        """Validate a single game"""
        game_id = game.get('game_id', '')
        espn_game_id = game.get('espn_game_id', '')
        game_date = game.get('date', '')
        home_team = game.get('home_team_name', '')
        away_team = game.get('away_team_name', '')
        
        logger.info(f"Validating game {game_id}: {home_team} vs {away_team}")
        
        # Check if game is upcoming
        try:
            game_dt = datetime.fromisoformat(str(game_date).replace('Z', '+00:00'))
            is_upcoming = game_dt.date() >= datetime.now().date()
        except Exception:
            is_upcoming = False
        
        if is_upcoming:
            logger.info(f"Game {game_id} is upcoming, skipping validation")
            return
        
        # Try to fetch boxscore data
        boxscore_data = self.boxscore_client.fetch_boxscore(game_id, espn_game_id, force_fresh)
        
        if not boxscore_data:
            self.results['failed_fetches'] += 1
            self.results['issues'].append({
                'game_id': game_id,
                'issue': 'Failed to fetch boxscore data',
                'severity': 'high'
            })
            return
        
        self.results['successful_fetches'] += 1
        
        # Validate data quality
        self._validate_data_quality(game_id, boxscore_data, home_team, away_team)
    
    def _validate_data_quality(self, game_id: str, boxscore_data: Dict, 
                              home_team: str, away_team: str):
        """Validate data quality for a game"""
        try:
            # Check team data
            teams = boxscore_data.get('teams', {})
            if not teams.get('home') or not teams.get('away'):
                self.results['data_quality_issues'] += 1
                self.results['issues'].append({
                    'game_id': game_id,
                    'issue': 'Missing team data',
                    'severity': 'high'
                })
                return
            
            # Check player data
            players = boxscore_data.get('players', [])
            if not players:
                self.results['data_quality_issues'] += 1
                self.results['issues'].append({
                    'game_id': game_id,
                    'issue': 'No player data found',
                    'severity': 'high'
                })
                return
            
            # Validate player names against current rosters
            home_players = [p for p in players if p.get('team') == home_team]
            away_players = [p for p in players if p.get('team') == away_team]
            
            # Check home team players
            self._validate_team_players(game_id, home_team, home_players)
            
            # Check away team players
            self._validate_team_players(game_id, away_team, away_players)
            
            # Check for missing key players
            self._check_missing_key_players(game_id, home_team, away_team, home_players, away_players)
            
        except Exception as e:
            logger.error(f"Error validating data quality for game {game_id}: {e}")
            self.results['data_quality_issues'] += 1
            self.results['issues'].append({
                'game_id': game_id,
                'issue': f'Data quality validation error: {e}',
                'severity': 'medium'
            })
    
    def _validate_team_players(self, game_id: str, team_name: str, players: List[Dict]):
        """Validate players for a team"""
        try:
            # Get current roster
            current_roster = self.roster_client.get_team_roster(team_name)
            roster_names = {player['name'].lower() for player in current_roster}
            
            for player in players:
                player_name = player.get('name', '')
                if not player_name:
                    self.results['invalid_names'] += 1
                    self.results['issues'].append({
                        'game_id': game_id,
                        'team': team_name,
                        'issue': f'Empty player name',
                        'severity': 'medium'
                    })
                    continue
                
                # Check if player exists in current roster
                if player_name.lower() not in roster_names:
                    # Try to find similar name
                    similar_player = self.roster_client._find_similar_player(player_name, current_roster)
                    if not similar_player:
                        self.results['invalid_names'] += 1
                        self.results['issues'].append({
                            'game_id': game_id,
                            'team': team_name,
                            'issue': f'Player "{player_name}" not found in current roster',
                            'severity': 'medium'
                        })
                    else:
                        self.results['issues'].append({
                            'game_id': game_id,
                            'team': team_name,
                            'issue': f'Player "{player_name}" should be "{similar_player["name"]}"',
                            'severity': 'low'
                        })
                
                # Check for missing key stats
                required_stats = ['PTS', 'REB', 'AST', 'MIN']
                for stat in required_stats:
                    if stat not in player or player[stat] is None:
                        self.results['data_quality_issues'] += 1
                        self.results['issues'].append({
                            'game_id': game_id,
                            'team': team_name,
                            'player': player_name,
                            'issue': f'Missing {stat} stat',
                            'severity': 'medium'
                        })
        
        except Exception as e:
            logger.error(f"Error validating team players for {team_name}: {e}")
            self.results['data_quality_issues'] += 1
            self.results['issues'].append({
                'game_id': game_id,
                'team': team_name,
                'issue': f'Player validation error: {e}',
                'severity': 'medium'
            })
    
    def _check_missing_key_players(self, game_id: str, home_team: str, away_team: str,
                                  home_players: List[Dict], away_players: List[Dict]):
        """Check for missing key players in the game"""
        try:
            # Get current rosters
            home_roster = self.roster_client.get_team_roster(home_team)
            away_roster = self.roster_client.get_team_roster(away_team)
            
            # Check for missing starters (simplified check)
            home_roster_names = {player['name'].lower() for player in home_roster}
            away_roster_names = {player['name'].lower() for player in away_roster}
            
            home_player_names = {player.get('name', '').lower() for player in home_players}
            away_player_names = {player.get('name', '').lower() for player in away_players}
            
            # Check for missing players (players in roster but not in game)
            missing_home = home_roster_names - home_player_names
            missing_away = away_roster_names - away_player_names
            
            if missing_home:
                self.results['missing_players'] += len(missing_home)
                self.results['issues'].append({
                    'game_id': game_id,
                    'team': home_team,
                    'issue': f'Missing players: {list(missing_home)}',
                    'severity': 'low'
                })
            
            if missing_away:
                self.results['missing_players'] += len(missing_away)
                self.results['issues'].append({
                    'game_id': game_id,
                    'team': away_team,
                    'issue': f'Missing players: {list(missing_away)}',
                    'severity': 'low'
                })
        
        except Exception as e:
            logger.error(f"Error checking missing key players: {e}")
    
    def _generate_summary(self):
        """Generate validation summary"""
        total_issues = len(self.results['issues'])
        
        # Group issues by severity
        high_severity = [i for i in self.results['issues'] if i.get('severity') == 'high']
        medium_severity = [i for i in self.results['issues'] if i.get('severity') == 'medium']
        low_severity = [i for i in self.results['issues'] if i.get('severity') == 'low']
        
        self.results['summary'] = {
            'total_issues': total_issues,
            'high_severity': len(high_severity),
            'medium_severity': len(medium_severity),
            'low_severity': len(low_severity),
            'success_rate': self.results['successful_fetches'] / self.results['total_games'] if self.results['total_games'] > 0 else 0
        }
    
    def print_report(self):
        """Print validation report"""
        print("\n" + "="*60)
        print("BOXSCORE VALIDATION REPORT")
        print("="*60)
        
        print(f"Total games checked: {self.results['total_games']}")
        print(f"Successful fetches: {self.results['successful_fetches']}")
        print(f"Failed fetches: {self.results['failed_fetches']}")
        print(f"Data quality issues: {self.results['data_quality_issues']}")
        print(f"Invalid player names: {self.results['invalid_names']}")
        print(f"Missing players: {self.results['missing_players']}")
        
        if 'summary' in self.results:
            summary = self.results['summary']
            print(f"\nSuccess rate: {summary['success_rate']:.2%}")
            print(f"Total issues: {summary['total_issues']}")
            print(f"  - High severity: {summary['high_severity']}")
            print(f"  - Medium severity: {summary['medium_severity']}")
            print(f"  - Low severity: {summary['low_severity']}")
        
        # Print top issues
        if self.results['issues']:
            print(f"\nTop issues:")
            for issue in self.results['issues'][:10]:  # Show first 10 issues
                print(f"  - {issue.get('issue', 'Unknown issue')} (Game: {issue.get('game_id', 'Unknown')})")
        
        print("="*60)


def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Validate WNBA boxscore data')
    parser.add_argument('--days', type=int, default=30, help='Number of days to check (default: 30)')
    parser.add_argument('--force-fresh', action='store_true', help='Force fresh data fetch')
    parser.add_argument('--verbose', action='store_true', help='Enable verbose logging')
    
    args = parser.parse_args()
    
    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Run validation
    validator = BoxscoreValidator()
    results = validator.validate_games(args.days, args.force_fresh)
    
    # Print report
    validator.print_report()
    
    # Save results to file
    results_file = Path(f"logs/boxscore_validation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    results_file.parent.mkdir(exist_ok=True)
    
    with open(results_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False, default=str)
    
    print(f"\nDetailed results saved to: {results_file}")


if __name__ == "__main__":
    main()
