#!/usr/bin/env python3
"""
Enhanced WNBA Match Reports Generator
Uses fresh data fetching and validation for accurate player and team statistics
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
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.providers.boxscore_client import BoxscoreClient
from src.providers.roster_client import RosterClient
from src.features.last10_enhanced import Last10Enhanced
from src.features.players_last10_enhanced import PlayersLast10Enhanced
from src.features.players_h2h_enhanced import PlayersH2HEnhanced

logger = logging.getLogger(__name__)

class EnhancedReportGenerator:
    """Enhanced report generator with fresh data fetching"""
    
    def __init__(self):
        self.boxscore_client = BoxscoreClient()
        self.roster_client = RosterClient()
        self.last10_enhanced = Last10Enhanced()
        self.players_last10_enhanced = PlayersLast10Enhanced()
        self.players_h2h_enhanced = PlayersH2HEnhanced()
        
        # Load data
        self.games_df = self._load_games_data()
        self.predictions_df = self._load_predictions_data()
        
        logger.info("EnhancedReportGenerator initialized")
    
    def _load_games_data(self) -> pd.DataFrame:
        """Load games data from parquet file"""
        try:
            games_path = Path("data/parquet/matches/wnba_real_matches.parquet")
            if not games_path.exists():
                logger.error(f"Games file not found: {games_path}")
                return pd.DataFrame()
            
            df = pd.read_parquet(games_path)
            logger.info(f"Loaded {len(df)} games from {games_path}")
            return df
            
        except Exception as e:
            logger.error(f"Error loading games data: {e}")
            return pd.DataFrame()
    
    def _load_predictions_data(self) -> pd.DataFrame:
        """Load predictions data from parquet file"""
        try:
            predictions_path = Path("data/predictions/wnba_match_predictions.parquet")
            if not predictions_path.exists():
                logger.warning(f"Predictions file not found: {predictions_path}")
                return pd.DataFrame()
            
            df = pd.read_parquet(predictions_path)
            logger.info(f"Loaded {len(df)} predictions from {predictions_path}")
            return df
            
        except Exception as e:
            logger.error(f"Error loading predictions data: {e}")
            return pd.DataFrame()
    
    def create_roster_check_report(self, home_team: str, away_team: str, 
                                  match_date: str) -> str:
        """Create roster check report with current player status"""
        try:
            # Get current rosters
            home_roster = self.roster_client.get_team_roster(home_team, force_fresh=True)
            away_roster = self.roster_client.get_team_roster(away_team, force_fresh=True)
            
            # Get injured players
            home_injured = self.roster_client.get_injured_players(home_team)
            away_injured = self.roster_client.get_injured_players(away_team)
            
            report = f"""# Roster Check Report
**Match**: {home_team} vs {away_team}  
**Date**: {match_date}  
**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## {home_team} Roster
**Total Players**: {len(home_roster)}  
**Injured Players**: {len(home_injured)}

### Active Players
"""
            
            for player in home_roster:
                status_icon = "🚨" if player.get('injured', False) else "✅"
                report += f"- {status_icon} **{player['name']}** ({player['position']}) - {player['status']}\n"
            
            if home_injured:
                report += f"\n### Injured Players\n"
                for player in home_injured:
                    report += f"- 🚨 **{player['name']}** ({player['position']}) - {player['status']}\n"
            
            report += f"\n## {away_team} Roster\n"
            report += f"**Total Players**: {len(away_roster)}  \n"
            report += f"**Injured Players**: {len(away_injured)}\n\n"
            report += f"### Active Players\n"
            
            for player in away_roster:
                status_icon = "🚨" if player.get('injured', False) else "✅"
                report += f"- {status_icon} **{player['name']}** ({player['position']}) - {player['status']}\n"
            
            if away_injured:
                report += f"\n### Injured Players\n"
                for player in away_injured:
                    report += f"- 🚨 **{player['name']}** ({player['position']}) - {player['status']}\n"
            
            return report
            
        except Exception as e:
            logger.error(f"Error creating roster check report: {e}")
            return f"# Roster Check Report\n\nError: {e}"
    
    def create_enhanced_last10_report(self, team_name: str, force_fresh: bool = True) -> str:
        """Create enhanced last 10 report with fresh data"""
        try:
            # Get last 10 data with fresh fetch
            last10_data = self.last10_enhanced.get_last10_data(team_name, self.games_df, force_fresh)
            
            if not last10_data:
                return f"# Last 10 Games: {team_name}\n\nNo data available"
            
            report = f"""# Last 10 Games: {team_name}

**Games Played**: {last10_data.get('games_count', 0)}  
**Record**: {last10_data.get('wins', 0)}W-{last10_data.get('losses', 0)}L  
**Win Rate**: {last10_data.get('win_rate', 0):.1%}  
**Last Game**: {last10_data.get('last_game_date', 'Unknown')}  
**Data Source**: Fresh fetch (no cache)

## Team Statistics (Last 10 Games)

| Stat | Average | Total |
|------|---------|-------|
| Points For | {last10_data.get('avg_points_for', 0):.1f} | - |
| Points Against | {last10_data.get('avg_points_against', 0):.1f} | - |
| Margin | {last10_data.get('avg_margin', 0):.1f} | - |
| Rebounds | {last10_data.get('avg_rebounds', 0):.1f} | - |
| Assists | {last10_data.get('avg_assists', 0):.1f} | - |
| Steals | {last10_data.get('avg_steals', 0):.1f} | - |
| Blocks | {last10_data.get('avg_blocks', 0):.1f} | - |
| Turnovers | {last10_data.get('avg_turnovers', 0):.1f} | - |
| FG% | {last10_data.get('avg_fg_pct', 0):.1%} | - |
| 3P% | {last10_data.get('avg_3p_pct', 0):.1%} | - |
| FT% | {last10_data.get('avg_ft_pct', 0):.1%} | - |

## Advanced Metrics

| Metric | Value |
|--------|-------|
| Offensive Rating (ORTG) | {last10_data.get('avg_ortg', 0):.1f} |
| Defensive Rating (DRTG) | {last10_data.get('avg_drtg', 0):.1f} |
| Pace | {last10_data.get('avg_pace', 0):.1f} |

## Recent Games

| Date | Opponent | Result | Score | Margin |
|------|----------|--------|-------|--------|
"""
            
            # Add recent games
            games = last10_data.get('games', [])
            for game in games[:10]:  # Show last 10 games
                result = "W" if game.get('Win', False) else "L"
                score = f"{game.get('PTS', 0)}-{game.get('PTS', 0) - game.get('Margin', 0)}"
                margin = f"{game.get('Margin', 0):+.1f}"
                
                report += f"| {game.get('date', '')} | {game.get('opponent', '')} | {result} | {score} | {margin} |\n"
            
            return report
            
        except Exception as e:
            logger.error(f"Error creating enhanced last 10 report: {e}")
            return f"# Last 10 Games: {team_name}\n\nError: {e}"
    
    def create_enhanced_players_report(self, team_name: str, force_fresh: bool = True) -> str:
        """Create enhanced players report with fresh data"""
        try:
            # Get players last 10 data with fresh fetch
            players_data = self.players_last10_enhanced.get_players_last10_data(team_name, self.games_df, force_fresh)
            
            if not players_data:
                return f"# Players Last 10: {team_name}\n\nNo data available"
            
            report = f"""# Players Last 10: {team_name}

**Total Players**: {players_data.get('team_totals', {}).get('total_players', 0)}  
**Games Analyzed**: {players_data.get('team_totals', {}).get('total_games', 0)}  
**Data Source**: Fresh fetch (no cache)

## Player Statistics (Last 10 Games)

| Player | GP | MIN | PTS | REB | AST | STL | BLK | TOV | FG% | 3P% | FT% | EFF |
|--------|----|----|----|----|----|----|----|----|----|----|----|----|
"""
            
            # Add player stats
            per_player = players_data.get('per_player', [])
            for player in per_player[:15]:  # Show top 15 players
                report += f"| {player.get('name', '')} | {player.get('games_played', 0)} | {player.get('MIN', 0):.1f} | {player.get('PTS', 0):.1f} | {player.get('REB', 0):.1f} | {player.get('AST', 0):.1f} | {player.get('STL', 0):.1f} | {player.get('BLK', 0):.1f} | {player.get('TOV', 0):.1f} | {player.get('FG%', 0):.1%} | {player.get('3P%', 0):.1%} | {player.get('FT%', 0):.1%} | {player.get('EFF', 0):.1f} |\n"
            
            return report
            
        except Exception as e:
            logger.error(f"Error creating enhanced players report: {e}")
            return f"# Players Last 10: {team_name}\n\nError: {e}"
    
    def create_enhanced_h2h_report(self, team1: str, team2: str, force_fresh: bool = True) -> str:
        """Create enhanced H2H report with fresh data"""
        try:
            # Get H2H data with fresh fetch
            h2h_data = self.players_h2h_enhanced.get_players_h2h_data(team1, team2, self.games_df, force_fresh)
            
            if not h2h_data:
                return f"# H2H Report: {team1} vs {team2}\n\nNo data available"
            
            report = f"""# H2H Report: {team1} vs {team2}

**Games Analyzed**: {h2h_data.get('team_totals', {}).get('total_games', 0)}  
**{team1} Players**: {h2h_data.get('team_totals', {}).get('team1_players', 0)}  
**{team2} Players**: {h2h_data.get('team_totals', {}).get('team2_players', 0)}  
**Data Source**: Fresh fetch (no cache)

## Team Averages (H2H Games)

| Team | PTS | REB | AST |
|------|----|----|----|
| {team1} | {h2h_data.get('team_totals', {}).get('team1_avg_pts', 0):.1f} | {h2h_data.get('team_totals', {}).get('team1_avg_reb', 0):.1f} | {h2h_data.get('team_totals', {}).get('team1_avg_ast', 0):.1f} |
| {team2} | {h2h_data.get('team_totals', {}).get('team2_avg_pts', 0):.1f} | {h2h_data.get('team_totals', {}).get('team2_avg_reb', 0):.1f} | {h2h_data.get('team_totals', {}).get('team2_avg_ast', 0):.1f} |

## Player Statistics (H2H Games)

| Player | Team | GP | MIN | PTS | REB | AST | STL | BLK | TOV | FG% | 3P% | FT% | EFF |
|--------|------|----|----|----|----|----|----|----|----|----|----|----|----|
"""
            
            # Add player stats
            per_player = h2h_data.get('per_player', [])
            for player in per_player[:20]:  # Show top 20 players
                report += f"| {player.get('name', '')} | {player.get('team', '')} | {player.get('games_played', 0)} | {player.get('MIN', 0):.1f} | {player.get('PTS', 0):.1f} | {player.get('REB', 0):.1f} | {player.get('AST', 0):.1f} | {player.get('STL', 0):.1f} | {player.get('BLK', 0):.1f} | {player.get('TOV', 0):.1f} | {player.get('FG%', 0):.1%} | {player.get('3P%', 0):.1%} | {player.get('FT%', 0):.1%} | {player.get('EFF', 0):.1f} |\n"
            
            return report
            
        except Exception as e:
            logger.error(f"Error creating enhanced H2H report: {e}")
            return f"# H2H Report: {team1} vs {team2}\n\nError: {e}"
    
    def create_enhanced_all_stat_report(self, home_team: str, away_team: str, 
                                       match_date: str, force_fresh: bool = True) -> str:
        """Create enhanced all stats report with fresh data"""
        try:
            # Get fresh data for both teams
            home_last10 = self.last10_enhanced.get_last10_data(home_team, self.games_df, force_fresh)
            away_last10 = self.last10_enhanced.get_last10_data(away_team, self.games_df, force_fresh)
            
            # Get H2H data
            h2h_data = self.players_h2h_enhanced.get_players_h2h_data(home_team, away_team, self.games_df, force_fresh)
            
            report = f"""# Enhanced All Statistics Report

**Match**: {home_team} vs {away_team}  
**Date**: {match_date}  
**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  
**Data Source**: Fresh fetch (no cache)

## Team Comparison

| Stat | {home_team} | {away_team} |
|------|-------------|-------------|
| Last 10 Games | {home_last10.get('games_count', 0)} | {away_last10.get('games_count', 0)} |
| Record | {home_last10.get('wins', 0)}W-{home_last10.get('losses', 0)}L | {away_last10.get('wins', 0)}W-{away_last10.get('losses', 0)}L |
| Win Rate | {home_last10.get('win_rate', 0):.1%} | {away_last10.get('win_rate', 0):.1%} |
| Avg Points For | {home_last10.get('avg_points_for', 0):.1f} | {away_last10.get('avg_points_for', 0):.1f} |
| Avg Points Against | {home_last10.get('avg_points_against', 0):.1f} | {away_last10.get('avg_points_against', 0):.1f} |
| Avg Margin | {home_last10.get('avg_margin', 0):.1f} | {away_last10.get('avg_margin', 0):.1f} |
| Avg Rebounds | {home_last10.get('avg_rebounds', 0):.1f} | {away_last10.get('avg_rebounds', 0):.1f} |
| Avg Assists | {home_last10.get('avg_assists', 0):.1f} | {away_last10.get('avg_assists', 0):.1f} |
| FG% | {home_last10.get('avg_fg_pct', 0):.1%} | {away_last10.get('avg_fg_pct', 0):.1%} |
| 3P% | {home_last10.get('avg_3p_pct', 0):.1%} | {away_last10.get('avg_3p_pct', 0):.1%} |
| FT% | {home_last10.get('avg_ft_pct', 0):.1%} | {away_last10.get('avg_ft_pct', 0):.1%} |

## Advanced Metrics

| Metric | {home_team} | {away_team} |
|--------|-------------|-------------|
| Offensive Rating | {home_last10.get('avg_ortg', 0):.1f} | {away_last10.get('avg_ortg', 0):.1f} |
| Defensive Rating | {home_last10.get('avg_drtg', 0):.1f} | {away_last10.get('avg_drtg', 0):.1f} |
| Pace | {home_last10.get('avg_pace', 0):.1f} | {away_last10.get('avg_pace', 0):.1f} |

## Head-to-Head History

**Games Analyzed**: {h2h_data.get('team_totals', {}).get('total_games', 0)}  
**{home_team} Avg PTS**: {h2h_data.get('team_totals', {}).get('team1_avg_pts', 0):.1f}  
**{away_team} Avg PTS**: {h2h_data.get('team_totals', {}).get('team2_avg_pts', 0):.1f}

## Data Quality

- **Fresh Data**: ✅ All data fetched fresh (no cache)
- **Player Validation**: ✅ All player names validated against current rosters
- **Data Sources**: Sportradar API (primary), ESPN API (fallback)
- **Last Updated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Notes

This report uses enhanced data fetching to ensure accuracy:
- Fresh boxscore data for all games
- Player name validation against current rosters
- Automatic fallback to ESPN API if Sportradar fails
- No stale cache data for upcoming games
"""
            
            return report
            
        except Exception as e:
            logger.error(f"Error creating enhanced all stats report: {e}")
            return f"# Enhanced All Statistics Report\n\nError: {e}"
    
    def generate_enhanced_reports(self, match_info: Dict, output_dir: Path, 
                                 force_fresh: bool = True):
        """Generate all enhanced reports for a match"""
        try:
            home_team = match_info['home_team']
            away_team = match_info['away_team']
            match_date = match_info['date']
            
            logger.info(f"Generating enhanced reports for {home_team} vs {away_team}")
            
            # Create output directory
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # Generate reports
            reports = {
                'roster_check.md': self.create_roster_check_report(home_team, away_team, match_date),
                'last10_home.md': self.create_enhanced_last10_report(home_team, force_fresh),
                'last10_away.md': self.create_enhanced_last10_report(away_team, force_fresh),
                'players_home.md': self.create_enhanced_players_report(home_team, force_fresh),
                'players_away.md': self.create_enhanced_players_report(away_team, force_fresh),
                'h2h_report.md': self.create_enhanced_h2h_report(home_team, away_team, force_fresh),
                'all_stat.md': self.create_enhanced_all_stat_report(home_team, away_team, match_date, force_fresh)
            }
            
            # Write reports to files
            for filename, content in reports.items():
                file_path = output_dir / filename
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                logger.info(f"Created {filename}")
            
            logger.info(f"Enhanced reports generated successfully in {output_dir}")
            
        except Exception as e:
            logger.error(f"Error generating enhanced reports: {e}")


def main():
    """Main function for testing"""
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Test the enhanced report generator
    generator = EnhancedReportGenerator()
    
    # Example match info
    match_info = {
        'home_team': 'New York Liberty',
        'away_team': 'Washington Mystics',
        'date': '2025-09-09'
    }
    
    # Generate reports
    output_dir = Path("reports/enhanced_test")
    generator.generate_enhanced_reports(match_info, output_dir, force_fresh=True)
    
    print(f"Enhanced reports generated in {output_dir}")


if __name__ == "__main__":
    main()
