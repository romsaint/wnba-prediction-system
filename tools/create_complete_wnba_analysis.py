#!/usr/bin/env python3
"""
Complete WNBA Analysis System
Uses real data from dataforbet and Sportradar API
"""

import pandas as pd
import numpy as np
from pathlib import Path
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import json

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class CompleteWNBAAnalysis:
    """Complete WNBA analysis system using real data"""
    
    def __init__(self):
        self.base_dir = Path(".")
        self.matches_path = self.base_dir / "data/parquet/matches/wnba_real_matches.parquet"
        self.player_stats_path = self.base_dir / "data/player_stats/wnba_player_stats.parquet"
        self.output_dir = self.base_dir / "data/analysis"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Load data
        self.matches_df = self._load_matches()
        self.player_stats_df = self._load_player_stats()
        
    def _load_matches(self) -> pd.DataFrame:
        """Load real matches data"""
        if not self.matches_path.exists():
            logger.error("Real matches dataset not found")
            return pd.DataFrame()
        
        df = pd.read_parquet(self.matches_path)
        logger.info(f"Loaded {len(df)} matches from {self.matches_path}")
        return df
    
    def _load_player_stats(self) -> pd.DataFrame:
        """Load player statistics data"""
        if not self.player_stats_path.exists():
            logger.warning("Player stats dataset not found")
            return pd.DataFrame()
        
        df = pd.read_parquet(self.player_stats_path)
        logger.info(f"Loaded {len(df)} player records from {self.player_stats_path}")
        return df
    
    def create_h2h_analysis(self) -> pd.DataFrame:
        """Create head-to-head analysis for all team pairs"""
        if self.matches_df.empty:
            return pd.DataFrame()
        
        logger.info("Creating H2H analysis...")
        
        # Get all unique teams
        all_teams = set(self.matches_df['home_team_name'].unique()) | set(self.matches_df['away_team_name'].unique())
        
        h2h_data = []
        
        for team1 in all_teams:
            for team2 in all_teams:
                if team1 != team2:
                    # Find all matches between these teams
                    team_matches = self.matches_df[
                        ((self.matches_df['home_team_name'] == team1) & 
                         (self.matches_df['away_team_name'] == team2)) |
                        ((self.matches_df['home_team_name'] == team2) & 
                         (self.matches_df['away_team_name'] == team1))
                    ].copy()
                    
                    if not team_matches.empty:
                        # Calculate H2H statistics
                        team1_wins = 0
                        team2_wins = 0
                        total_points_team1 = 0
                        total_points_team2 = 0
                        games_count = len(team_matches)
                        
                        for _, match in team_matches.iterrows():
                            if match['home_team_name'] == team1:
                                team1_score = match['home_points']
                                team2_score = match['away_points']
                                if match['home_win']:
                                    team1_wins += 1
                                else:
                                    team2_wins += 1
                            else:
                                team1_score = match['away_points']
                                team2_score = match['home_points']
                                if match['away_win']:
                                    team1_wins += 1
                                else:
                                    team2_wins += 1
                            
                            total_points_team1 += team1_score
                            total_points_team2 += team2_score
                        
                        # Calculate averages
                        avg_points_team1 = total_points_team1 / games_count if games_count > 0 else 0
                        avg_points_team2 = total_points_team2 / games_count if games_count > 0 else 0
                        
                        h2h_data.append({
                            'team1': team1,
                            'team2': team2,
                            'games_count': games_count,
                            'team1_wins': team1_wins,
                            'team2_wins': team2_wins,
                            'team1_win_rate': team1_wins / games_count if games_count > 0 else 0,
                            'team2_win_rate': team2_wins / games_count if games_count > 0 else 0,
                            'avg_points_team1': round(avg_points_team1, 1),
                            'avg_points_team2': round(avg_points_team2, 1),
                            'avg_total_points': round(avg_points_team1 + avg_points_team2, 1),
                            'last_meeting': team_matches['date'].max(),
                            'last_meeting_winner': team_matches.iloc[-1]['winner'] if not team_matches.empty else ''
                        })
        
        h2h_df = pd.DataFrame(h2h_data)
        logger.info(f"Created H2H analysis for {len(h2h_df)} team pairs")
        return h2h_df
    
    def create_last10_analysis(self) -> pd.DataFrame:
        """Create last 10 games analysis for each team"""
        if self.matches_df.empty:
            return pd.DataFrame()
        
        logger.info("Creating last 10 games analysis...")
        
        # Get all unique teams
        all_teams = set(self.matches_df['home_team_name'].unique()) | set(self.matches_df['away_team_name'].unique())
        
        last10_data = []
        
        for team in all_teams:
            # Get all matches for this team
            team_matches = self.matches_df[
                (self.matches_df['home_team_name'] == team) |
                (self.matches_df['away_team_name'] == team)
            ].copy()
            
            if not team_matches.empty:
                # Sort by date and take last 10
                team_matches = team_matches.sort_values('date', ascending=False).head(10)
                
                wins = 0
                total_points_for = 0
                total_points_against = 0
                games_count = len(team_matches)
                
                for _, match in team_matches.iterrows():
                    if match['home_team_name'] == team:
                        team_score = match['home_points']
                        opponent_score = match['away_points']
                        if match['home_win']:
                            wins += 1
                    else:
                        team_score = match['away_points']
                        opponent_score = match['home_points']
                        if match['away_win']:
                            wins += 1
                    
                    total_points_for += team_score
                    total_points_against += opponent_score
                
                # Calculate averages
                avg_points_for = total_points_for / games_count if games_count > 0 else 0
                avg_points_against = total_points_against / games_count if games_count > 0 else 0
                
                last10_data.append({
                    'team': team,
                    'games_count': games_count,
                    'wins': wins,
                    'losses': games_count - wins,
                    'win_rate': wins / games_count if games_count > 0 else 0,
                    'avg_points_for': round(avg_points_for, 1),
                    'avg_points_against': round(avg_points_against, 1),
                    'avg_margin': round(avg_points_for - avg_points_against, 1),
                    'last_game_date': team_matches['date'].max(),
                    'last_game_result': 'W' if wins > 0 else 'L'
                })
        
        last10_df = pd.DataFrame(last10_data)
        logger.info(f"Created last 10 analysis for {len(last10_df)} teams")
        return last10_df
    
    def create_player_performance_analysis(self) -> pd.DataFrame:
        """Create player performance analysis"""
        if self.player_stats_df.empty:
            logger.warning("No player stats available")
            return pd.DataFrame()
        
        logger.info("Creating player performance analysis...")
        
        # Group by player and calculate averages
        player_analysis = self.player_stats_df.groupby(['player_name', 'team']).agg({
            'points': 'mean',
            'rebounds': 'mean',
            'assists': 'mean',
            'steals': 'mean',
            'blocks': 'mean',
            'turnovers': 'mean',
            'field_goal_percentage': 'mean',
            'three_point_percentage': 'mean',
            'free_throw_percentage': 'mean',
            'minutes': 'first'  # Keep first minutes format
        }).reset_index()
        
        # Add games played count
        games_played = self.player_stats_df.groupby(['player_name', 'team']).size().reset_index(name='games_played')
        player_analysis = player_analysis.merge(games_played, on=['player_name', 'team'])
        
        # Round numeric columns
        numeric_cols = ['points', 'rebounds', 'assists', 'steals', 'blocks', 'turnovers', 
                       'field_goal_percentage', 'three_point_percentage', 'free_throw_percentage']
        for col in numeric_cols:
            if col in player_analysis.columns:
                player_analysis[col] = player_analysis[col].round(1)
        
        # Add efficiency metrics
        player_analysis['efficiency'] = (
            player_analysis['points'] + 
            player_analysis['rebounds'] * 1.2 + 
            player_analysis['assists'] * 1.5 + 
            player_analysis['steals'] * 2 + 
            player_analysis['blocks'] * 2 - 
            player_analysis['turnovers']
        ).round(1)
        
        logger.info(f"Created player analysis for {len(player_analysis)} players")
        return player_analysis
    
    def create_team_performance_analysis(self) -> pd.DataFrame:
        """Create team performance analysis"""
        if self.matches_df.empty:
            return pd.DataFrame()
        
        logger.info("Creating team performance analysis...")
        
        # Get all unique teams
        all_teams = set(self.matches_df['home_team_name'].unique()) | set(self.matches_df['away_team_name'].unique())
        
        team_analysis = []
        
        for team in all_teams:
            # Get all matches for this team
            team_matches = self.matches_df[
                (self.matches_df['home_team_name'] == team) |
                (self.matches_df['away_team_name'] == team)
            ].copy()
            
            if not team_matches.empty:
                total_games = len(team_matches)
                wins = 0
                total_points_for = 0
                total_points_against = 0
                
                for _, match in team_matches.iterrows():
                    if match['home_team_name'] == team:
                        team_score = match['home_points']
                        opponent_score = match['away_points']
                        if match['home_win']:
                            wins += 1
                    else:
                        team_score = match['away_points']
                        opponent_score = match['home_points']
                        if match['away_win']:
                            wins += 1
                    
                    total_points_for += team_score
                    total_points_against += opponent_score
                
                # Calculate averages
                avg_points_for = total_points_for / total_games if total_games > 0 else 0
                avg_points_against = total_points_against / total_games if total_games > 0 else 0
                
                team_analysis.append({
                    'team': team,
                    'total_games': total_games,
                    'wins': wins,
                    'losses': total_games - wins,
                    'win_rate': wins / total_games if total_games > 0 else 0,
                    'avg_points_for': round(avg_points_for, 1),
                    'avg_points_against': round(avg_points_against, 1),
                    'avg_margin': round(avg_points_for - avg_points_against, 1),
                    'last_game_date': team_matches['date'].max(),
                    'season': team_matches['season'].max()
                })
        
        team_df = pd.DataFrame(team_analysis)
        logger.info(f"Created team analysis for {len(team_df)} teams")
        return team_df
    
    def create_match_predictions(self, upcoming_matches: List[Dict]) -> pd.DataFrame:
        """Create predictions for upcoming matches"""
        if self.matches_df.empty:
            logger.error("No match data available for predictions")
            return pd.DataFrame()
        
        logger.info(f"Creating predictions for {len(upcoming_matches)} upcoming matches...")
        
        predictions = []
        
        for match in upcoming_matches:
            home_team = match['home_team']
            away_team = match['away_team']
            match_date = match['date']
            
            # Get H2H data
            h2h_matches = self.matches_df[
                ((self.matches_df['home_team_name'] == home_team) & 
                 (self.matches_df['away_team_name'] == away_team)) |
                ((self.matches_df['home_team_name'] == away_team) & 
                 (self.matches_df['away_team_name'] == home_team))
            ].copy()
            
            # Get team performance data
            home_matches = self.matches_df[
                (self.matches_df['home_team_name'] == home_team) |
                (self.matches_df['away_team_name'] == home_team)
            ].copy()
            
            away_matches = self.matches_df[
                (self.matches_df['home_team_name'] == away_team) |
                (self.matches_df['away_team_name'] == away_team)
            ].copy()
            
            # Calculate prediction factors
            h2h_count = len(h2h_matches)
            home_win_rate = len(home_matches[home_matches['winner'] == home_team]) / len(home_matches) if len(home_matches) > 0 else 0.5
            away_win_rate = len(away_matches[away_matches['winner'] == away_team]) / len(away_matches) if len(away_matches) > 0 else 0.5
            
            # Simple prediction model
            home_advantage = 0.1  # 10% home court advantage
            home_probability = (home_win_rate + home_advantage) / (home_win_rate + away_win_rate + home_advantage)
            
            # Predict winner
            predicted_winner = home_team if home_probability > 0.5 else away_team
            confidence = abs(home_probability - 0.5) * 2  # Convert to 0-1 scale
            
            predictions.append({
                'match_date': match_date,
                'home_team': home_team,
                'away_team': away_team,
                'predicted_winner': predicted_winner,
                'home_win_probability': round(home_probability, 3),
                'away_win_probability': round(1 - home_probability, 3),
                'confidence': round(confidence, 3),
                'h2h_games_count': h2h_count,
                'home_win_rate': round(home_win_rate, 3),
                'away_win_rate': round(away_win_rate, 3),
                'prediction_factors': f"H2H: {h2h_count}, Home: {home_win_rate:.1%}, Away: {away_win_rate:.1%}"
            })
        
        predictions_df = pd.DataFrame(predictions)
        logger.info(f"Created predictions for {len(predictions_df)} matches")
        return predictions_df
    
    def run_complete_analysis(self):
        """Run complete WNBA analysis"""
        logger.info("Starting complete WNBA analysis...")
        
        # Create all analyses
        h2h_analysis = self.create_h2h_analysis()
        last10_analysis = self.create_last10_analysis()
        player_analysis = self.create_player_performance_analysis()
        team_analysis = self.create_team_performance_analysis()
        
        # Save all analyses
        if not h2h_analysis.empty:
            h2h_path = self.output_dir / "h2h_analysis.parquet"
            h2h_analysis.to_parquet(h2h_path, index=False)
            logger.info(f"Saved H2H analysis to {h2h_path}")
        
        if not last10_analysis.empty:
            last10_path = self.output_dir / "last10_analysis.parquet"
            last10_analysis.to_parquet(last10_path, index=False)
            logger.info(f"Saved last10 analysis to {last10_path}")
        
        if not player_analysis.empty:
            player_path = self.output_dir / "player_analysis.parquet"
            player_analysis.to_parquet(player_path, index=False)
            logger.info(f"Saved player analysis to {player_path}")
        
        if not team_analysis.empty:
            team_path = self.output_dir / "team_analysis.parquet"
            team_analysis.to_parquet(team_path, index=False)
            logger.info(f"Saved team analysis to {team_path}")
        
        # Create summary report
        self._create_analysis_summary({
            'h2h_analysis': h2h_analysis,
            'last10_analysis': last10_analysis,
            'player_analysis': player_analysis,
            'team_analysis': team_analysis
        })
        
        logger.info("Complete WNBA analysis finished!")
        
        return {
            'h2h_analysis': h2h_analysis,
            'last10_analysis': last10_analysis,
            'player_analysis': player_analysis,
            'team_analysis': team_analysis
        }
    
    def _create_analysis_summary(self, analyses: Dict):
        """Create summary report of all analyses"""
        report_path = self.output_dir / "analysis_summary.md"
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("# Complete WNBA Analysis Summary\n\n")
            f.write(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            
            f.write("## Data Overview\n\n")
            f.write(f"- **Total Matches**: {len(self.matches_df)}\n")
            f.write(f"- **Total Player Records**: {len(self.player_stats_df)}\n")
            f.write(f"- **Seasons**: {', '.join(map(str, sorted(self.matches_df['season'].unique())))}\n")
            f.write(f"- **Teams**: {len(set(self.matches_df['home_team_name'].unique()) | set(self.matches_df['away_team_name'].unique()))}\n\n")
            
            f.write("## Analysis Results\n\n")
            
            if not analyses['h2h_analysis'].empty:
                f.write(f"- **H2H Analysis**: {len(analyses['h2h_analysis'])} team pairs\n")
            
            if not analyses['last10_analysis'].empty:
                f.write(f"- **Last 10 Analysis**: {len(analyses['last10_analysis'])} teams\n")
            
            if not analyses['player_analysis'].empty:
                f.write(f"- **Player Analysis**: {len(analyses['player_analysis'])} players\n")
            
            if not analyses['team_analysis'].empty:
                f.write(f"- **Team Analysis**: {len(analyses['team_analysis'])} teams\n")
            
            f.write("\n## Top Performers\n\n")
            
            if not analyses['player_analysis'].empty:
                top_scorers = analyses['player_analysis'].nlargest(5, 'points')
                f.write("### Top Scorers\n")
                for _, player in top_scorers.iterrows():
                    f.write(f"- **{player['player_name']}** ({player['team']}): {player['points']:.1f} PPG\n")
                
                top_efficiency = analyses['player_analysis'].nlargest(5, 'efficiency')
                f.write("\n### Most Efficient Players\n")
                for _, player in top_efficiency.iterrows():
                    f.write(f"- **{player['player_name']}** ({player['team']}): {player['efficiency']:.1f} efficiency\n")
            
            if not analyses['team_analysis'].empty:
                top_teams = analyses['team_analysis'].nlargest(5, 'win_rate')
                f.write("\n### Top Teams by Win Rate\n")
                for _, team in top_teams.iterrows():
                    f.write(f"- **{team['team']}**: {team['win_rate']:.1%} ({team['wins']}-{team['losses']})\n")
        
        logger.info(f"Created analysis summary at {report_path}")

def main():
    """Main execution function"""
    print("[BASKETBALL] Complete WNBA Analysis System")
    print("=" * 50)
    
    analyzer = CompleteWNBAAnalysis()
    
    if analyzer.matches_df.empty:
        print("[ERROR] No match data available. Run create_real_wnba_dataset.py first.")
        return
    
    print(f"[INFO] Loaded {len(analyzer.matches_df)} matches")
    if not analyzer.player_stats_df.empty:
        print(f"[PLAYERS] Loaded {len(analyzer.player_stats_df)} player records")
    
    print("\n[START] Starting complete analysis...")
    results = analyzer.run_complete_analysis()
    
    print("\n[SUCCESS] Analysis completed successfully!")
    print(f"[SAVE] Results saved to: {analyzer.output_dir}")
    
    # Show summary
    if not results['h2h_analysis'].empty:
        print(f"[H2H] H2H Analysis: {len(results['h2h_analysis'])} team pairs")
    if not results['last10_analysis'].empty:
        print(f"[LAST10] Last 10 Analysis: {len(results['last10_analysis'])} teams")
    if not results['player_analysis'].empty:
        print(f"[PERFORMANCE] Player Analysis: {len(results['player_analysis'])} players")
    if not results['team_analysis'].empty:
        print(f"[BASKETBALL] Team Analysis: {len(results['team_analysis'])} teams")

if __name__ == "__main__":
    main()
