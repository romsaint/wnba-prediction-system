#!/usr/bin/env python3
"""
Real WNBA Analysis System
Creates analysis based only on real historical data
"""

import pandas as pd
import numpy as np
from pathlib import Path
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import sys
sys.path.append('src')

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class RealWNBAAnalysis:
    """Real WNBA analysis system using only historical data"""
    
    def __init__(self):
        self.base_dir = Path(".")
        self.data_dir = self.base_dir / "data"
        self.analysis_dir = self.data_dir / "analysis"
        self.analysis_dir.mkdir(parents=True, exist_ok=True)
        
        # Load real match data
        self.matches_df = self._load_real_matches()
        logger.info(f"Loaded {len(self.matches_df)} real matches")
        
    def _load_real_matches(self) -> pd.DataFrame:
        """Load real match data from parquet files"""
        parquet_file = self.data_dir / "parquet/matches/wnba_real_matches.parquet"
        if parquet_file.exists():
            df = pd.read_parquet(parquet_file)
            # Filter to only completed matches
            df = df[df['status'] == 'closed'].copy()
            # Convert date to datetime
            df['date'] = pd.to_datetime(df['date'])
            return df
        else:
            logger.error("No real match data found")
            return pd.DataFrame()
    
    def create_h2h_analysis(self) -> pd.DataFrame:
        """Create H2H analysis from real data"""
        if self.matches_df.empty:
            return pd.DataFrame()
        
        h2h_data = []
        
        # Get all unique team pairs
        teams = set(self.matches_df['home_team_name'].unique()) | set(self.matches_df['away_team_name'].unique())
        
        for team1 in teams:
            for team2 in teams:
                if team1 != team2:
                    # Find all matches between these teams
                    matches = self.matches_df[
                        ((self.matches_df['home_team_name'] == team1) & 
                         (self.matches_df['away_team_name'] == team2)) |
                        ((self.matches_df['home_team_name'] == team2) & 
                         (self.matches_df['away_team_name'] == team1))
                    ]
                    
                    if not matches.empty:
                        # Calculate H2H stats
                        total_games = len(matches)
                        team1_wins = 0
                        total_points = 0
                        
                        for _, match in matches.iterrows():
                            if match['home_team_name'] == team1:
                                if match['home_points'] > match['away_points']:
                                    team1_wins += 1
                            else:
                                if match['away_points'] > match['home_points']:
                                    team1_wins += 1
                            total_points += match['total_points']
                        
                        team1_win_rate = team1_wins / total_games
                        avg_total_points = total_points / total_games
                        
                        h2h_data.append({
                            'team1': team1,
                            'team2': team2,
                            'total_games': total_games,
                            'team1_wins': team1_wins,
                            'team1_win_rate': team1_win_rate,
                            'avg_total_points': avg_total_points,
                            'last_meeting': matches['date'].max().strftime('%Y-%m-%d')
                        })
        
        h2h_df = pd.DataFrame(h2h_data)
        if not h2h_df.empty:
            h2h_df.to_parquet(self.analysis_dir / "h2h_analysis.parquet", index=False)
            logger.info(f"Created H2H analysis with {len(h2h_df)} team pairs")
        
        return h2h_df
    
    def create_last10_analysis(self) -> pd.DataFrame:
        """Create last 10 games analysis for each team"""
        if self.matches_df.empty:
            return pd.DataFrame()
        
        last10_data = []
        teams = set(self.matches_df['home_team_name'].unique()) | set(self.matches_df['away_team_name'].unique())
        
        for team in teams:
            # Get all matches for this team
            team_matches = self.matches_df[
                (self.matches_df['home_team_name'] == team) |
                (self.matches_df['away_team_name'] == team)
            ].sort_values('date', ascending=False).head(10)
            
            if not team_matches.empty:
                wins = 0
                total_points_for = 0
                total_points_against = 0
                
                for _, match in team_matches.iterrows():
                    if match['home_team_name'] == team:
                        team_points = match['home_points']
                        opponent_points = match['away_points']
                        if team_points > opponent_points:
                            wins += 1
                    else:
                        team_points = match['away_points']
                        opponent_points = match['home_points']
                        if team_points > opponent_points:
                            wins += 1
                    
                    total_points_for += team_points
                    total_points_against += opponent_points
                
                win_rate = wins / len(team_matches)
                avg_points_for = total_points_for / len(team_matches)
                avg_points_against = total_points_against / len(team_matches)
                
                last10_data.append({
                    'team': team,
                    'games_played': len(team_matches),
                    'wins': wins,
                    'losses': len(team_matches) - wins,
                    'win_rate': win_rate,
                    'avg_points_for': avg_points_for,
                    'avg_points_against': avg_points_against,
                    'avg_margin': avg_points_for - avg_points_against,
                    'last_game_date': team_matches['date'].max().strftime('%Y-%m-%d')
                })
        
        last10_df = pd.DataFrame(last10_data)
        if not last10_df.empty:
            last10_df.to_parquet(self.analysis_dir / "last10_analysis.parquet", index=False)
            logger.info(f"Created last 10 analysis for {len(last10_df)} teams")
        
        return last10_df
    
    def create_team_analysis(self) -> pd.DataFrame:
        """Create overall team analysis"""
        if self.matches_df.empty:
            return pd.DataFrame()
        
        team_data = []
        teams = set(self.matches_df['home_team_name'].unique()) | set(self.matches_df['away_team_name'].unique())
        
        for team in teams:
            # Get all matches for this team
            team_matches = self.matches_df[
                (self.matches_df['home_team_name'] == team) |
                (self.matches_df['away_team_name'] == team)
            ]
            
            if not team_matches.empty:
                total_games = len(team_matches)
                wins = 0
                total_points_for = 0
                total_points_against = 0
                
                for _, match in team_matches.iterrows():
                    if match['home_team_name'] == team:
                        team_points = match['home_points']
                        opponent_points = match['away_points']
                        if team_points > opponent_points:
                            wins += 1
                    else:
                        team_points = match['away_points']
                        opponent_points = match['home_points']
                        if team_points > opponent_points:
                            wins += 1
                    
                    total_points_for += team_points
                    total_points_against += opponent_points
                
                win_rate = wins / total_games
                avg_points_for = total_points_for / total_games
                avg_points_against = total_points_against / total_games
                
                team_data.append({
                    'team': team,
                    'total_games': total_games,
                    'wins': wins,
                    'losses': total_games - wins,
                    'win_rate': win_rate,
                    'avg_points_for': avg_points_for,
                    'avg_points_against': avg_points_against,
                    'avg_margin': avg_points_for - avg_points_against,
                    'offensive_rating': avg_points_for,
                    'defensive_rating': avg_points_against,
                    'net_rating': avg_points_for - avg_points_against
                })
        
        team_df = pd.DataFrame(team_data)
        if not team_df.empty:
            team_df.to_parquet(self.analysis_dir / "team_analysis.parquet", index=False)
            logger.info(f"Created team analysis for {len(team_df)} teams")
        
        return team_df
    
    def run_analysis(self):
        """Run complete analysis"""
        logger.info("Starting real WNBA analysis...")
        
        h2h_df = self.create_h2h_analysis()
        last10_df = self.create_last10_analysis()
        team_df = self.create_team_analysis()
        
        logger.info("Analysis completed!")
        logger.info(f"H2H pairs: {len(h2h_df)}")
        logger.info(f"Teams with last 10: {len(last10_df)}")
        logger.info(f"Team analysis: {len(team_df)}")
        
        return {
            'h2h': h2h_df,
            'last10': last10_df,
            'teams': team_df
        }

if __name__ == "__main__":
    analyzer = RealWNBAAnalysis()
    results = analyzer.run_analysis()

