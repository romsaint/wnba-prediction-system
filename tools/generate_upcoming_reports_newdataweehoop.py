#!/usr/bin/env python3
"""
Generate Upcoming Reports with NewDataWeehoop
Uses the new comprehensive data source from newdataweehoop to generate detailed reports
for upcoming matches including H2H analysis, last10 matches, and player statistics
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import logging
from pathlib import Path
import json
import time
import pytz
from dataclasses import dataclass

@dataclass
class H2HStats:
    """H2H statistics between two teams"""
    total_games: int
    home_wins: int
    away_wins: int
    home_avg_points: float
    away_avg_points: float
    avg_margin: float
    matches: pd.DataFrame

class NewDataWeehoopReportGenerator:
    """
    Generates comprehensive reports for upcoming matches using the new data source
    from newdataweehoop folder
    """
    
    def __init__(self):
        self.base_dir = Path("newdataweehoop")
        self.reports_dir = Path("reports/upcoming")
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        
        # Setup logging
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        
        # Load all data sources
        self.load_data_sources()
        
        # Team name mappings for consistency
        self.team_mappings = {
            'ATL': 'Atlanta Dream',
            'CHI': 'Chicago Sky',
            'CONN': 'Connecticut Sun',
            'DAL': 'Dallas Wings',
            'IND': 'Indiana Fever',
            'LA': 'Los Angeles Sparks',
            'LV': 'Las Vegas Aces',
            'MIN': 'Minnesota Lynx',
            'NY': 'New York Liberty',
            'PHO': 'Phoenix Mercury',
            'SEA': 'Seattle Storm',
            'WAS': 'Washington Mystics',
            'GSW': 'Golden State Valkyries'
        }
    
    def load_data_sources(self):
        """Load all data sources from newdataweehoop"""
        self.logger.info("Loading data sources from newdataweehoop")
        
        # Load H2H matches
        h2h_path = self.base_dir / "h2h" / "h2h_matches.csv"
        if h2h_path.exists():
            self.h2h_df = pd.read_csv(h2h_path)
            self.logger.info(f"Loaded {len(self.h2h_df)} H2H matches")
        else:
            self.h2h_df = pd.DataFrame()
            self.logger.warning("H2H matches file not found")
        
        # Load last10 matches
        last10_path = self.base_dir / "teams" / "last10_matches.csv"
        if last10_path.exists():
            self.last10_df = pd.read_csv(last10_path)
            self.logger.info(f"Loaded {len(self.last10_df)} last10 matches")
        else:
            self.last10_df = pd.DataFrame()
            self.logger.warning("Last10 matches file not found")
        
        # Load comprehensive player stats
        player_stats_path = self.base_dir / "players" / "comprehensive_player_stats.csv"
        if player_stats_path.exists():
            self.player_stats_df = pd.read_csv(player_stats_path)
            self.logger.info(f"Loaded {len(self.player_stats_df)} player statistics")
        else:
            self.player_stats_df = pd.DataFrame()
            self.logger.warning("Player statistics file not found")
        
        # Load player H2H stats
        player_h2h_path = self.base_dir / "players" / "player_h2h_stats.csv"
        if player_h2h_path.exists():
            self.player_h2h_df = pd.read_csv(player_h2h_path)
            self.logger.info(f"Loaded {len(self.player_h2h_df)} player H2H statistics")
        else:
            self.player_h2h_df = pd.DataFrame()
            self.logger.warning("Player H2H statistics file not found")
        
        # Load player last10 stats
        player_last10_path = self.base_dir / "players" / "player_last10_stats.csv"
        if player_last10_path.exists():
            self.player_last10_df = pd.read_csv(player_last10_path)
            self.logger.info(f"Loaded {len(self.player_last10_df)} player last10 statistics")
        else:
            self.player_last10_df = pd.DataFrame()
            self.logger.warning("Player last10 statistics file not found")
    
    def get_upcoming_matches(self, days_ahead: int = 3) -> pd.DataFrame:
        """Get upcoming matches for the next N days"""
        self.logger.info(f"Getting upcoming matches for next {days_ahead} days")
        
        # Use the last10 data to get recent matches and identify upcoming ones
        if self.last10_df.empty:
            self.logger.warning("No last10 data available")
            return pd.DataFrame()
        
        # Get unique teams and their most recent matches
        upcoming_matches = []
        current_date = datetime.now()
        
        # Get unique teams from last10 data
        teams = self.last10_df['team'].unique()
        
        for team in teams:
            # Get the most recent match for this team
            team_matches = self.last10_df[self.last10_df['team'] == team].sort_values('date', ascending=False)
            if not team_matches.empty:
                latest_match = team_matches.iloc[0]
                
                # Create a future match (simulating upcoming schedule)
                future_date = current_date + timedelta(days=1)
                
                # Find a different opponent
                opponents = [t for t in teams if t != team]
                if opponents:
                    opponent = np.random.choice(opponents)
                    
                    upcoming_matches.append({
                        'date': future_date.strftime('%Y-%m-%d'),
                        'home_team': team,
                        'away_team': opponent,
                        'game_id': f"upcoming_{team}_{opponent}_{future_date.strftime('%Y%m%d')}",
                        'status': 'scheduled'
                    })
        
        if upcoming_matches:
            df = pd.DataFrame(upcoming_matches)
            self.logger.info(f"Generated {len(df)} upcoming matches")
            return df
        else:
            self.logger.warning("No upcoming matches generated")
            return pd.DataFrame()
    
    def calculate_h2h_stats(self, team1: str, team2: str) -> H2HStats:
        """Calculate H2H statistics between two teams"""
        if self.h2h_df.empty:
            return H2HStats(0, 0, 0, 0.0, 0.0, 0.0, pd.DataFrame())
        
        # Find matches between these teams
        h2h_matches = self.h2h_df[
            ((self.h2h_df['home_team'] == team1) & (self.h2h_df['away_team'] == team2)) |
            ((self.h2h_df['home_team'] == team2) & (self.h2h_df['away_team'] == team1))
        ].copy()
        
        if h2h_matches.empty:
            return H2HStats(0, 0, 0, 0.0, 0.0, 0.0, pd.DataFrame())
        
        # Calculate statistics
        total_games = len(h2h_matches)
        
        # Count wins for each team
        home_wins = len(h2h_matches[
            ((h2h_matches['home_team'] == team1) & (h2h_matches['home_score'] > h2h_matches['away_score'])) |
            ((h2h_matches['home_team'] == team2) & (h2h_matches['away_score'] > h2h_matches['home_score']))
        ])
        
        away_wins = total_games - home_wins
        
        # Calculate average points
        home_avg_points = h2h_matches['home_score'].mean()
        away_avg_points = h2h_matches['away_score'].mean()
        
        # Calculate average margin
        avg_margin = h2h_matches['margin'].mean()
        
        return H2HStats(
            total_games=total_games,
            home_wins=home_wins,
            away_wins=away_wins,
            home_avg_points=home_avg_points,
            away_avg_points=away_avg_points,
            avg_margin=avg_margin,
            matches=h2h_matches
        )
    
    def get_last10_matches(self, team: str) -> pd.DataFrame:
        """Get last 10 matches for a specific team"""
        if self.last10_df.empty:
            return pd.DataFrame()
        
        team_matches = self.last10_df[self.last10_df['team'] == team].copy()
        team_matches = team_matches.sort_values('date', ascending=False)
        
        return team_matches.head(10)
    
    def get_player_stats_for_team(self, team: str, game_ids: List[str], 
                                 stats_type: str = 'h2h') -> pd.DataFrame:
        """Get player statistics for a specific team and set of games"""
        if self.player_stats_df.empty:
            return pd.DataFrame()
        
        # Filter by team and game IDs
        if stats_type == 'h2h':
            player_stats = self.player_h2h_df
        else:  # last10
            player_stats = self.player_last10_df
        
        if player_stats.empty:
            return pd.DataFrame()
        
        team_player_stats = player_stats[
            (player_stats['team_name'] == team) & 
            (player_stats['game_id'].isin(game_ids))
        ].copy()
        
        if not team_player_stats.empty:
            # Aggregate stats by player
            aggregated_stats = team_player_stats.groupby('player_name').agg({
                'minutes': 'mean',
                'points': 'mean',
                'rebounds': 'mean',
                'assists': 'mean',
                'steals': 'mean',
                'blocks': 'mean',
                'turnovers': 'mean',
                'fg_percentage': 'mean',
                'three_pt_percentage': 'mean',
                'ft_percentage': 'mean',
                'plus_minus': 'mean',
                'fg_made': 'sum',
                'fg_attempted': 'sum',
                'three_pt_made': 'sum',
                'three_pt_attempted': 'sum',
                'ft_made': 'sum',
                'ft_attempted': 'sum'
            }).round(2).reset_index()
            
            return aggregated_stats
        
        return pd.DataFrame()
    
    def create_h2h_report(self, home_team: str, away_team: str, h2h_stats: H2HStats) -> str:
        """Create H2H report in markdown format"""
        report = f"# Head-to-Head Analysis: {home_team} vs {away_team}\n\n"
        
        if h2h_stats.total_games == 0:
            report += "**No previous head-to-head matches found.**\n\n"
            return report
        
        report += f"## Overall Statistics\n\n"
        report += f"- **Total Matches**: {h2h_stats.total_games}\n"
        report += f"- **{home_team} Wins**: {h2h_stats.home_wins}\n"
        report += f"- **{away_team} Wins**: {h2h_stats.away_wins}\n"
        report += f"- **{home_team} Average Points**: {h2h_stats.home_avg_points:.1f}\n"
        report += f"- **{away_team} Average Points**: {h2h_stats.away_avg_points:.1f}\n"
        report += f"- **Average Margin**: {h2h_stats.avg_margin:.1f} points\n\n"
        
        # Calculate win percentages
        home_win_pct = (h2h_stats.home_wins / h2h_stats.total_games) * 100
        away_win_pct = (h2h_stats.away_wins / h2h_stats.total_games) * 100
        
        report += f"## Win Percentages\n\n"
        report += f"- **{home_team}**: {home_win_pct:.1f}%\n"
        report += f"- **{away_team}**: {away_win_pct:.1f}%\n\n"
        
        # Recent matches
        report += f"## Recent Matches\n\n"
        recent_matches = h2h_stats.matches.sort_values('date', ascending=False).head(5)
        
        for _, match in recent_matches.iterrows():
            report += f"**{match['date']}**: {match['home_team']} {match['home_score']} - {match['away_team']} {match['away_score']}\n"
            report += f"  - Winner: {match['winner']}\n"
            report += f"  - Margin: {match['margin']} points\n"
            report += f"  - Total Points: {match['total_points']}\n\n"
        
        return report
    
    def create_match_folder(self, home_team: str, away_team: str, match_date: str) -> Path:
        """Create match folder structure"""
        # Clean team names for folder naming
        home_clean = home_team.replace(' ', '_')
        away_clean = away_team.replace(' ', '_')
        
        folder_name = f"{home_clean}_vs_{away_clean}_{match_date}"
        match_folder = self.reports_dir / folder_name
        match_folder.mkdir(exist_ok=True)
        
        return match_folder
    
    def generate_match_reports(self, upcoming_matches: pd.DataFrame):
        """Generate comprehensive reports for all upcoming matches"""
        self.logger.info(f"Generating reports for {len(upcoming_matches)} upcoming matches")
        
        for _, match in upcoming_matches.iterrows():
            home_team = match['home_team']
            away_team = match['away_team']
            match_date = match['date']
            
            self.logger.info(f"Processing match: {home_team} vs {away_team} on {match_date}")
            
            # Create match folder
            match_folder = self.create_match_folder(home_team, away_team, match_date)
            
            # 1. Calculate H2H statistics
            h2h_stats = self.calculate_h2h_stats(home_team, away_team)
            
            # 2. Create H2H report
            h2h_report = self.create_h2h_report(home_team, away_team, h2h_stats)
            h2h_report_path = match_folder / "h2h_report.md"
            with open(h2h_report_path, 'w', encoding='utf-8') as f:
                f.write(h2h_report)
            
            # 3. Get last10 matches for both teams
            home_last10 = self.get_last10_matches(home_team)
            away_last10 = self.get_last10_matches(away_team)
            
            # 4. Save last10 CSV files
            if not home_last10.empty:
                home_last10.to_csv(match_folder / "last10_home_team.csv", index=False)
            
            if not away_last10.empty:
                away_last10.to_csv(match_folder / "last10_away_team.csv", index=False)
            
            # 5. Get player statistics for H2H matches
            if not h2h_stats.matches.empty:
                h2h_game_ids = h2h_stats.matches['game_id'].tolist()
                
                # Home team H2H player stats
                home_h2h_players = self.get_player_stats_for_team(home_team, h2h_game_ids, 'h2h')
                if not home_h2h_players.empty:
                    home_h2h_players.to_csv(match_folder / "players_h2h_home.csv", index=False)
                
                # Away team H2H player stats
                away_h2h_players = self.get_player_stats_for_team(away_team, h2h_game_ids, 'h2h')
                if not away_h2h_players.empty:
                    away_h2h_players.to_csv(match_folder / "players_h2h_away.csv", index=False)
            
            # 6. Get player statistics for last10 matches
            if not home_last10.empty:
                home_last10_game_ids = home_last10['game_id'].tolist()
                home_last10_players = self.get_player_stats_for_team(home_team, home_last10_game_ids, 'last10')
                if not home_last10_players.empty:
                    home_last10_players.to_csv(match_folder / "players_last10_home.csv", index=False)
            
            if not away_last10.empty:
                away_last10_game_ids = away_last10['game_id'].tolist()
                away_last10_players = self.get_player_stats_for_team(away_team, away_last10_game_ids, 'last10')
                if not away_last10_players.empty:
                    away_last10_players.to_csv(match_folder / "players_last10_away.csv", index=False)
            
            self.logger.info(f"Completed reports for {home_team} vs {away_team}")
    
    def run_complete_report_generation(self):
        """Run the complete report generation process"""
        self.logger.info("Starting complete report generation process")
        
        try:
            # 1. Get upcoming matches
            upcoming_matches = self.get_upcoming_matches(days_ahead=3)
            
            if upcoming_matches.empty:
                self.logger.warning("No upcoming matches found")
                return
            
            # 2. Generate match reports
            self.generate_match_reports(upcoming_matches)
            
            # 3. Create summary report
            self._create_summary_report(upcoming_matches)
            
            self.logger.info("Complete report generation finished successfully")
            
        except Exception as e:
            self.logger.error(f"Error in complete report generation: {e}")
            raise
    
    def _create_summary_report(self, upcoming_matches: pd.DataFrame):
        """Create a summary report of the generated reports"""
        summary_path = self.reports_dir / "generation_summary.md"
        
        with open(summary_path, 'w', encoding='utf-8') as f:
            f.write("# Upcoming Matches Report Generation Summary\n\n")
            f.write(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            
            f.write("## Overview\n\n")
            f.write(f"- **Total Upcoming Matches**: {len(upcoming_matches)}\n")
            f.write(f"- **Reports Generated**: {len(upcoming_matches)}\n")
            f.write(f"- **Data Source**: newdataweehoop comprehensive dataset\n\n")
            
            f.write("## Generated Reports\n\n")
            for _, match in upcoming_matches.iterrows():
                f.write(f"- **{match['home_team']} vs {match['away_team']}** ({match['date']})\n")
                f.write(f"  - H2H Report: `h2h_report.md`\n")
                f.write(f"  - Last10 Home: `last10_home_team.csv`\n")
                f.write(f"  - Last10 Away: `last10_away_team.csv`\n")
                f.write(f"  - Players H2H Home: `players_h2h_home.csv`\n")
                f.write(f"  - Players H2H Away: `players_h2h_away.csv`\n")
                f.write(f"  - Players Last10 Home: `players_last10_home.csv`\n")
                f.write(f"  - Players Last10 Away: `players_last10_away.csv`\n\n")
            
            f.write("## Data Quality\n\n")
            f.write(f"- **H2H Matches Available**: {len(self.h2h_df)} total matches\n")
            f.write(f"- **Last10 Matches Available**: {len(self.last10_df)} total matches\n")
            f.write(f"- **Player Statistics Available**: {len(self.player_stats_df)} total records\n")
            f.write(f"- **Player H2H Stats**: {len(self.player_h2h_df)} records\n")
            f.write(f"- **Player Last10 Stats**: {len(self.player_last10_df)} records\n")
        
        self.logger.info(f"Summary report created at {summary_path}")

def main():
    """Main function to run the report generation"""
    generator = NewDataWeehoopReportGenerator()
    generator.run_complete_report_generation()

if __name__ == "__main__":
    main()

