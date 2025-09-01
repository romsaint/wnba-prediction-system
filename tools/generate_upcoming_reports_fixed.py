#!/usr/bin/env python3
"""
Generate Upcoming Reports - Fixed Version
Fixed version that properly handles team names and ensures all files are written
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import logging
from pathlib import Path
import json
import time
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

class FixedReportGenerator:
    """
    Fixed report generator that properly handles team names and ensures file writing
    """
    
    def __init__(self):
        # Use absolute paths relative to project root
        project_root = Path(__file__).parent.parent
        self.base_dir = project_root / "data/newdataweehoop"
        self.reports_dir = project_root / "reports/upcoming"
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        
        # Setup logging
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        
        # Load ESPN 3-day schedule
        self.espn_schedule = self._load_espn_schedule()
        
        # Load all data sources
        self.load_data_sources()
        
        # Get actual team names from the data
        self.actual_teams = self._get_actual_teams()
        self.logger.info(f"Found {len(self.actual_teams)} actual teams in data")
    
    def _load_espn_schedule(self) -> pd.DataFrame:
        """Load ESPN 3-day schedule"""
        try:
            import sys
            sys.path.append('src')
            from espn_manager import ESPNManager
            espn = ESPNManager()
            schedule = espn.get_3_day_schedule()
            
            if not schedule.empty:
                # Standardize team names to match our data format
                team_mapping = {
                    'Sparks': 'Los Angeles Sparks',
                    'Mystics': 'Washington Mystics',
                    'Valkyries': 'Golden State Valkyries',
                    'Fever': 'Indiana Fever',
                    'Sun': 'Connecticut Sun',
                    'Dream': 'Atlanta Dream',
                    'Storm': 'Seattle Storm',
                    'Liberty': 'New York Liberty',
                    'Mercury': 'Phoenix Mercury',
                    'Wings': 'Dallas Wings',
                    'Aces': 'Las Vegas Aces',
                    'Sky': 'Chicago Sky',
                    'Lynx': 'Minnesota Lynx'
                }
                
                schedule['home_team_full_name'] = schedule['home_team'].apply(
                    lambda x: team_mapping.get(x, x))
                schedule['away_team_full_name'] = schedule['away_team'].apply(
                    lambda x: team_mapping.get(x, x))
                
                self.logger.info(f"Loaded ESPN 3-day schedule with {len(schedule)} matches")
            else:
                self.logger.warning("No ESPN schedule found")
            
            return schedule
            
        except Exception as e:
            self.logger.error(f"Failed to load ESPN schedule: {e}")
            return pd.DataFrame()
    
    def load_data_sources(self):
        """Load all data sources from newdataweehoop"""
        self.logger.info("Loading data sources from newdataweehoop")
        
        # Load H2H matches
        h2h_path = self.base_dir / "h2h_matches.csv"
        if h2h_path.exists():
            self.h2h_df = pd.read_csv(h2h_path)
            self.logger.info(f"Loaded {len(self.h2h_df)} H2H matches")
        else:
            self.h2h_df = pd.DataFrame()
            self.logger.warning("H2H matches file not found")
        
        # Load last10 matches
        last10_path = self.base_dir / "last10_matches.csv"
        if last10_path.exists():
            self.last10_df = pd.read_csv(last10_path)
            self.logger.info(f"Loaded {len(self.last10_df)} last10 matches")
        else:
            self.last10_df = pd.DataFrame()
            self.logger.warning("Last10 matches file not found")
        
        # Load player stats
        player_path = self.base_dir / "comprehensive_player_stats.csv"
        if player_path.exists():
            self.player_stats_df = pd.read_csv(player_path)
            self.logger.info(f"Loaded {len(self.player_stats_df)} player statistics")
        else:
            self.player_stats_df = pd.DataFrame()
            self.logger.warning("Player statistics file not found")
    
    def _get_actual_teams(self) -> List[str]:
        """Get actual team names from the data"""
        teams = set()
        
        if not self.h2h_df.empty:
            teams.update(self.h2h_df['home_team'].unique())
            teams.update(self.h2h_df['away_team'].unique())
        
        if not self.last10_df.empty:
            teams.update(self.last10_df['team'].unique())
        
        return sorted(list(teams))
    
    def get_upcoming_matches(self, days_ahead: int = 3) -> pd.DataFrame:
        """Get upcoming matches from ESPN 3-day schedule only"""
        self.logger.info(f"Getting upcoming matches from ESPN {days_ahead}-day schedule")
        
        if self.espn_schedule.empty:
            self.logger.warning("No ESPN schedule available")
            return pd.DataFrame()
        
        # Convert ESPN schedule to the format expected by the rest of the system
        upcoming_matches = []
        
        for _, row in self.espn_schedule.iterrows():
            upcoming_matches.append({
                'date': row['date'],
                'home_team': row['home_team_full_name'],
                'away_team': row['away_team_full_name'],
                'time': row['time']
            })
        
        if upcoming_matches:
            df = pd.DataFrame(upcoming_matches)
            self.logger.info(f"Loaded {len(df)} upcoming matches from ESPN schedule")
            return df
        else:
            self.logger.warning("No upcoming matches found in ESPN schedule")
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
        
        # Calculate average margin from scores
        margins = []
        for _, match in h2h_matches.iterrows():
            if match['home_team'] == team1:
                margin = match['home_score'] - match['away_score']
            else:
                margin = match['away_score'] - match['home_score']
            margins.append(margin)
        
        avg_margin = np.mean(margins) if margins else 0.0
        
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
    
    def get_player_stats_for_team(self, team: str, dates: List[str]) -> pd.DataFrame:
        """Get player statistics for a specific team and dates"""
        if self.player_stats_df.empty:
            return pd.DataFrame()
        
        # Filter by team and dates
        team_player_stats = self.player_stats_df[
            (self.player_stats_df['team_name'] == team) & 
            (self.player_stats_df['date'].isin(dates))
        ].copy()
        
        if not team_player_stats.empty:
            # Aggregate stats by player
            aggregated_stats = team_player_stats.groupby('player_name').agg({
                'MIN': 'mean',
                'PTS': 'mean',
                'REB': 'mean',
                'AST': 'mean',
                'STL': 'mean',
                'BLK': 'mean',
                'TO': 'mean',
                'FG%': 'mean',
                '3P%': 'mean',
                'FT%': 'mean',
                '+/-': 'mean'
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
        recent_matches = h2h_stats.matches.sort_values('date', ascending=False).head(10)
        
        for _, match in recent_matches.iterrows():
            report += f"**{match['date']}**: {match['home_team']} {match['home_score']} - {match['away_team']} {match['away_score']}\n"
            report += f"  - Winner: {match['winner']}\n"
            # Calculate margin from scores
            if match['home_team'] == home_team:
                margin = match['home_score'] - match['away_score']
            else:
                margin = match['away_score'] - match['home_score']
            report += f"  - Margin: {margin} points\n"
            report += f"  - Total Points: {match['total_points']}\n\n"
        
        # Add season breakdown
        if len(h2h_stats.matches) > 10:
            report += f"## Season Breakdown\n\n"
            season_counts = h2h_stats.matches.groupby('season').size().sort_index(ascending=False)
            for season, count in season_counts.items():
                report += f"- **{season}**: {count} matches\n"
            report += f"\n*Showing 10 most recent matches. Total: {len(h2h_stats.matches)} matches across {len(season_counts)} seasons.*\n"
        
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
            self.logger.info(f"Created folder: {match_folder}")
            
            # 1. Calculate H2H statistics
            h2h_stats = self.calculate_h2h_stats(home_team, away_team)
            
            # 2. Create H2H report
            h2h_report = self.create_h2h_report(home_team, away_team, h2h_stats)
            h2h_report_path = match_folder / "h2h_report.md"
            
            try:
                with open(h2h_report_path, 'w', encoding='utf-8') as f:
                    f.write(h2h_report)
                self.logger.info(f"Wrote H2H report: {h2h_report_path}")
            except Exception as e:
                self.logger.error(f"Failed to write H2H report: {e}")
            
            # 3. Get last10 matches for both teams
            home_last10 = self.get_last10_matches(home_team)
            away_last10 = self.get_last10_matches(away_team)
            
            # 4. Save last10 CSV files
            if not home_last10.empty:
                home_last10_path = match_folder / "last10_home_team.csv"
                home_last10.to_csv(home_last10_path, index=False)
                self.logger.info(f"Wrote home last10: {home_last10_path}")
            
            if not away_last10.empty:
                away_last10_path = match_folder / "last10_away_team.csv"
                away_last10.to_csv(away_last10_path, index=False)
                self.logger.info(f"Wrote away last10: {away_last10_path}")
            
            # 5. Get player statistics for H2H matches
            if not h2h_stats.matches.empty:
                h2h_dates = h2h_stats.matches['date'].tolist()
                
                # Home team H2H player stats
                home_h2h_players = self.get_player_stats_for_team(home_team, h2h_dates)
                if not home_h2h_players.empty:
                    home_h2h_path = match_folder / "players_h2h_home.csv"
                    home_h2h_players.to_csv(home_h2h_path, index=False)
                    self.logger.info(f"Wrote home H2H players: {home_h2h_path}")
                
                # Away team H2H player stats
                away_h2h_players = self.get_player_stats_for_team(away_team, h2h_dates)
                if not away_h2h_players.empty:
                    away_h2h_path = match_folder / "players_h2h_away.csv"
                    away_h2h_players.to_csv(away_h2h_path, index=False)
                    self.logger.info(f"Wrote away H2H players: {away_h2h_path}")
            
            # 6. Get player statistics for last10 matches
            if not home_last10.empty:
                home_last10_dates = home_last10['date'].tolist()
                home_last10_players = self.get_player_stats_for_team(home_team, home_last10_dates)
                if not home_last10_players.empty:
                    home_last10_players_path = match_folder / "players_last10_home.csv"
                    home_last10_players.to_csv(home_last10_players_path, index=False)
                    self.logger.info(f"Wrote home last10 players: {home_last10_players_path}")
            
            if not away_last10.empty:
                away_last10_dates = away_last10['date'].tolist()
                away_last10_players = self.get_player_stats_for_team(away_team, away_last10_dates)
                if not away_last10_players.empty:
                    away_last10_players_path = match_folder / "players_last10_away.csv"
                    away_last10_players.to_csv(away_last10_players_path, index=False)
                    self.logger.info(f"Wrote away last10 players: {away_last10_players_path}")
            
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
        summary_path = self.reports_dir / "generation_summary_fixed.md"
        
        with open(summary_path, 'w', encoding='utf-8') as f:
            f.write("# Fixed Upcoming Matches Report Generation Summary\n\n")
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
            f.write(f"- **Actual Teams Found**: {len(self.actual_teams)} teams\n")
        
        self.logger.info(f"Summary report created at {summary_path}")

def main():
    """Main function to run the fixed report generation"""
    generator = FixedReportGenerator()
    generator.run_complete_report_generation()

if __name__ == "__main__":
    main()

