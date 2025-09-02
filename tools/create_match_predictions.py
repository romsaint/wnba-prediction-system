#!/usr/bin/env python3
"""
WNBA Match Predictions System
Creates predictions for upcoming matches using real data analysis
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

class WNBAMatchPredictor:
    """WNBA match prediction system using real data"""
    
    def __init__(self):
        self.base_dir = Path(".")
        self.analysis_dir = self.base_dir / "data/analysis"
        self.output_dir = self.base_dir / "data/predictions"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Load analysis data
        self.h2h_df = self._load_analysis_data("h2h_analysis.parquet")
        self.last10_df = self._load_analysis_data("last10_analysis.parquet")
        self.team_df = self._load_analysis_data("team_analysis.parquet")
        self.player_df = self._load_analysis_data("player_analysis.parquet")
        
        logger.info("WNBA Match Predictor initialized")
    
    def _load_analysis_data(self, filename: str) -> pd.DataFrame:
        """Load analysis data from parquet file"""
        file_path = self.analysis_dir / filename
        if file_path.exists():
            df = pd.read_parquet(file_path)
            logger.info(f"Loaded {len(df)} records from {filename}")
            return df
        else:
            logger.warning(f"File not found: {filename}")
            return pd.DataFrame()
    
    def create_upcoming_matches(self) -> List[Dict]:
        """Create list of upcoming matches for prediction"""
        # For demonstration, create some upcoming matches
        upcoming_matches = [
            {
                'date': '2025-09-02',
                'home_team': 'Minnesota Lynx',
                'away_team': 'Dallas Wings',
                'venue': 'Target Center',
                'time': '19:00'
            },
            {
                'date': '2025-09-03',
                'home_team': 'Las Vegas Aces',
                'away_team': 'Connecticut Sun',
                'venue': 'Michelob Ultra Arena',
                'time': '20:00'
            },
            {
                'date': '2025-09-04',
                'home_team': 'New York Liberty',
                'away_team': 'Phoenix Mercury',
                'venue': 'Barclays Center',
                'time': '19:30'
            },
            {
                'date': '2025-09-05',
                'home_team': 'Seattle Storm',
                'away_team': 'Atlanta Dream',
                'venue': 'Climate Pledge Arena',
                'time': '22:00'
            },
            {
                'date': '2025-09-06',
                'home_team': 'Chicago Sky',
                'away_team': 'Indiana Fever',
                'venue': 'Wintrust Arena',
                'time': '20:00'
            }
        ]
        
        logger.info(f"Created {len(upcoming_matches)} upcoming matches")
        return upcoming_matches
    
    def calculate_team_strength(self, team_name: str) -> Dict:
        """Calculate team strength based on various factors"""
        if self.team_df.empty:
            return {'overall_score': 0.5, 'factors': 'No team data available'}
        
        team_data = self.team_df[self.team_df['team'] == team_name]
        if team_data.empty:
            return {'overall_score': 0.5, 'factors': 'Team not found in data'}
        
        team = team_data.iloc[0]
        
        # Calculate overall strength score (0-1)
        win_rate = team['win_rate']
        avg_margin = team['avg_margin']
        games_played = team['total_games']
        
        # Normalize margin to 0-1 scale (assuming typical margins are -20 to +20)
        normalized_margin = (avg_margin + 20) / 40
        normalized_margin = max(0, min(1, normalized_margin))  # Clamp to 0-1
        
        # Weight factors
        win_rate_weight = 0.6
        margin_weight = 0.3
        games_weight = 0.1
        
        # Calculate overall score
        overall_score = (
            win_rate * win_rate_weight +
            normalized_margin * margin_weight +
            min(games_played / 50, 1) * games_weight  # Normalize games played
        )
        
        factors = f"Win Rate: {win_rate:.1%}, Margin: {avg_margin:+.1f}, Games: {games_played}"
        
        return {
            'overall_score': overall_score,
            'win_rate': win_rate,
            'avg_margin': avg_margin,
            'games_played': games_played,
            'factors': factors
        }
    
    def get_h2h_data(self, team1: str, team2: str) -> Dict:
        """Get head-to-head data between two teams"""
        if self.h2h_df.empty:
            return {'games_count': 0, 'team1_advantage': 0, 'factors': 'No H2H data available'}
        
        # Find H2H matches
        h2h_data = self.h2h_df[
            ((self.h2h_df['team1'] == team1) & (self.h2h_df['team2'] == team2)) |
            ((self.h2h_df['team1'] == team2) & (self.h2h_df['team2'] == team1))
        ]
        
        if h2h_data.empty:
            return {'games_count': 0, 'team1_advantage': 0, 'factors': 'No H2H matches found'}
        
        h2h = h2h_data.iloc[0]
        
        # Determine which team is team1 in our analysis
        if h2h['team1'] == team1:
            team1_wins = h2h['team1_wins']
            team2_wins = h2h['team2_wins']
            team1_win_rate = h2h['team1_win_rate']
            team2_win_rate = h2h['team2_win_rate']
        else:
            team1_wins = h2h['team2_wins']
            team2_wins = h2h['team1_wins']
            team1_win_rate = h2h['team2_win_rate']
            team2_win_rate = h2h['team1_win_rate']
        
        # Calculate team1 advantage (-1 to 1, where positive means team1 advantage)
        team1_advantage = team1_win_rate - team2_win_rate
        
        factors = f"H2H: {h2h['games_count']} games, {team1} wins: {team1_wins}, {team2} wins: {team2_wins}"
        
        return {
            'games_count': h2h['games_count'],
            'team1_wins': team1_wins,
            'team2_wins': team2_wins,
            'team1_win_rate': team1_win_rate,
            'team2_win_rate': team2_win_rate,
            'team1_advantage': team1_advantage,
            'avg_total_points': h2h['avg_total_points'],
            'last_meeting': h2h['last_meeting'],
            'last_winner': h2h['last_meeting_winner'],
            'factors': factors
        }
    
    def get_recent_form(self, team_name: str) -> Dict:
        """Get recent form data for a team"""
        if self.last10_df.empty:
            return {'form_score': 0.5, 'factors': 'No recent form data available'}
        
        team_data = self.last10_df[self.last10_df['team'] == team_name]
        if team_data.empty:
            return {'form_score': 0.5, 'factors': 'Team not found in recent form data'}
        
        team = team_data.iloc[0]
        
        # Calculate form score based on last 10 games
        win_rate = team['win_rate']
        avg_margin = team['avg_margin']
        
        # Normalize margin to 0-1 scale
        normalized_margin = (avg_margin + 20) / 40
        normalized_margin = max(0, min(1, normalized_margin))
        
        # Weight factors
        form_score = win_rate * 0.7 + normalized_margin * 0.3
        
        factors = f"Last 10: {team['wins']}-{team['losses']}, Win Rate: {win_rate:.1%}, Avg Margin: {avg_margin:+.1f}"
        
        return {
            'form_score': form_score,
            'win_rate': win_rate,
            'avg_margin': avg_margin,
            'wins': team['wins'],
            'losses': team['losses'],
            'factors': factors
        }
    
    def predict_match(self, home_team: str, away_team: str) -> Dict:
        """Predict the outcome of a match"""
        logger.info(f"Predicting: {home_team} vs {away_team}")
        
        # Get team strengths
        home_strength = self.calculate_team_strength(home_team)
        away_strength = self.calculate_team_strength(away_team)
        
        # Get H2H data
        h2h_data = self.get_h2h_data(home_team, away_team)
        
        # Get recent form
        home_form = self.get_recent_form(home_team)
        away_form = self.get_recent_form(away_team)
        
        # Calculate prediction factors
        home_advantage = 0.05  # 5% home court advantage
        
        # Base probabilities
        home_base_prob = home_strength['overall_score']
        away_base_prob = away_strength['overall_score']
        
        # Adjust for recent form
        home_form_adjustment = (home_form['form_score'] - 0.5) * 0.2
        away_form_adjustment = (away_form['form_score'] - 0.5) * 0.2
        
        # Adjust for H2H
        h2h_adjustment = h2h_data['team1_advantage'] * 0.15 if h2h_data['team1_advantage'] != 0 else 0
        
        # Final probabilities
        home_probability = (
            home_base_prob + 
            home_advantage + 
            home_form_adjustment + 
            h2h_adjustment
        )
        
        away_probability = (
            away_base_prob + 
            away_form_adjustment - 
            h2h_adjustment
        )
        
        # Normalize to sum to 1
        total_prob = home_probability + away_probability
        home_probability /= total_prob
        away_probability /= total_prob
        
        # Determine winner and confidence
        if home_probability > away_probability:
            predicted_winner = home_team
            confidence = home_probability - away_probability
        else:
            predicted_winner = away_team
            confidence = away_probability - home_probability
        
        # Calculate predicted total points
        predicted_total = h2h_data.get('avg_total_points', 160)  # Default if no H2H data
        
        # Create prediction
        prediction = {
            'home_team': home_team,
            'away_team': away_team,
            'predicted_winner': predicted_winner,
            'home_win_probability': round(home_probability, 3),
            'away_win_probability': round(away_probability, 3),
            'confidence': round(confidence, 3),
            'predicted_total_points': round(predicted_total, 1),
            'home_team_strength': round(home_strength['overall_score'], 3),
            'away_team_strength': round(away_strength['overall_score'], 3),
            'home_recent_form': round(home_form['form_score'], 3),
            'away_recent_form': round(away_form['form_score'], 3),
            'h2h_games': h2h_data['games_count'],
            'h2h_advantage': round(h2h_data.get('team1_advantage', 0), 3),
            'prediction_factors': {
                'home_strength': home_strength['factors'],
                'away_strength': away_strength['factors'],
                'home_form': home_form['factors'],
                'away_form': away_form['factors'],
                'h2h_data': h2h_data['factors']
            }
        }
        
        return prediction
    
    def create_all_predictions(self) -> pd.DataFrame:
        """Create predictions for all upcoming matches"""
        logger.info("Creating predictions for all upcoming matches...")
        
        upcoming_matches = self.create_upcoming_matches()
        predictions = []
        
        for match in upcoming_matches:
            prediction = self.predict_match(match['home_team'], match['away_team'])
            prediction['match_date'] = match['date']
            prediction['venue'] = match['venue']
            prediction['time'] = match['time']
            predictions.append(prediction)
        
        predictions_df = pd.DataFrame(predictions)
        
        # Save predictions
        output_path = self.output_dir / "wnba_match_predictions.parquet"
        predictions_df.to_parquet(output_path, index=False)
        logger.info(f"Saved {len(predictions_df)} predictions to {output_path}")
        
        # Create summary report
        self._create_predictions_summary(predictions_df)
        
        return predictions_df
    
    def _create_predictions_summary(self, predictions_df: pd.DataFrame):
        """Create summary report of predictions"""
        report_path = self.output_dir / "predictions_summary.md"
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("# WNBA Match Predictions Summary\n\n")
            f.write(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            
            f.write("## Predictions Overview\n\n")
            f.write(f"- **Total Matches**: {len(predictions_df)}\n")
            f.write(f"- **Average Confidence**: {predictions_df['confidence'].mean():.1%}\n")
            f.write(f"- **Predicted Total Points Range**: {predictions_df['predicted_total_points'].min():.0f} - {predictions_df['predicted_total_points'].max():.0f}\n\n")
            
            f.write("## Match Predictions\n\n")
            for _, pred in predictions_df.iterrows():
                f.write(f"### {pred['home_team']} vs {pred['away_team']}\n")
                f.write(f"- **Date**: {pred['match_date']} at {pred['time']}\n")
                f.write(f"- **Venue**: {pred['venue']}\n")
                f.write(f"- **Predicted Winner**: **{pred['predicted_winner']}**\n")
                f.write(f"- **Confidence**: {pred['confidence']:.1%}\n")
                f.write(f"- **Home Win Probability**: {pred['home_win_probability']:.1%}\n")
                f.write(f"- **Away Win Probability**: {pred['away_win_probability']:.1%}\n")
                f.write(f"- **Predicted Total**: {pred['predicted_total_points']:.0f} points\n")
                f.write(f"- **H2H Games**: {pred['h2h_games']}\n\n")
            
            f.write("## Prediction Factors\n\n")
            f.write("### High Confidence Predictions (>70%)\n")
            high_conf = predictions_df[predictions_df['confidence'] > 0.7]
            if not high_conf.empty:
                for _, pred in high_conf.iterrows():
                    f.write(f"- **{pred['home_team']} vs {pred['away_team']}**: {pred['confidence']:.1%} confidence\n")
            else:
                f.write("No high confidence predictions\n")
            
            f.write("\n### Close Matchups (<30% confidence)\n")
            close_matches = predictions_df[predictions_df['confidence'] < 0.3]
            if not close_matches.empty:
                for _, pred in close_matches.iterrows():
                    f.write(f"- **{pred['home_team']} vs {pred['away_team']}**: {pred['confidence']:.1%} confidence\n")
            else:
                f.write("No close matchups predicted\n")
        
        logger.info(f"Created predictions summary at {report_path}")

def main():
    """Main execution function"""
    print("[PREDICTIONS] WNBA Match Predictions System")
    print("=" * 50)
    
    predictor = WNBAMatchPredictor()
    
    print("[START] Creating predictions for upcoming matches...")
    predictions = predictor.create_all_predictions()
    
    if not predictions.empty:
        print(f"\n[SUCCESS] Successfully created {len(predictions)} predictions!")
        print(f"[SAVE] Results saved to: {predictor.output_dir}")
        
        # Show top predictions
        print("\n[TOP] Top Predictions:")
        top_predictions = predictions.nlargest(3, 'confidence')
        for _, pred in top_predictions.iterrows():
            print(f"  {pred['home_team']} vs {pred['away_team']}: {pred['predicted_winner']} wins ({pred['confidence']:.1%} confidence)")
        
        print(f"\n[INFO] Average confidence: {predictions['confidence'].mean():.1%}")
        print(f"[PREDICTIONS] Predicted total points range: {predictions['predicted_total_points'].min():.0f} - {predictions['predicted_total_points'].max():.0f}")
    else:
        print("[ERROR] Failed to create predictions")

if __name__ == "__main__":
    main()
