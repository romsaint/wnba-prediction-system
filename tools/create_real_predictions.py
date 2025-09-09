#!/usr/bin/env python3
"""
Real WNBA Prediction System
Creates predictions based on real data and real odds
"""

import pandas as pd
import numpy as np
from pathlib import Path
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import sys
sys.path.append('src')

from espn_manager import ESPNManager
from providers.theoddsapi_client import TheOddsApiClient

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class RealWNBAPredictor:
    """Real WNBA prediction system using real data and odds"""
    
    def __init__(self):
        self.base_dir = Path(".")
        self.data_dir = self.base_dir / "data"
        self.analysis_dir = self.data_dir / "analysis"
        self.predictions_dir = self.data_dir / "predictions"
        self.predictions_dir.mkdir(parents=True, exist_ok=True)
        
        # Load analysis data
        self.h2h_df = self._load_analysis_data("h2h_analysis.parquet")
        self.last10_df = self._load_analysis_data("last10_analysis.parquet")
        self.team_df = self._load_analysis_data("team_analysis.parquet")
        
        # Initialize APIs
        self.espn_manager = ESPNManager()
        self.odds_client = TheOddsApiClient()
        
        logger.info("Real WNBA Predictor initialized")
    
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
    
    def _standardize_team_names(self, team_name: str) -> str:
        """Standardize team names"""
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
            'Lynx': 'Minnesota Lynx',
            'Aces': 'Las Vegas Aces',
            'Sky': 'Chicago Sky'
        }
        return team_mapping.get(team_name, team_name)
    
    def get_upcoming_matches(self) -> List[Dict]:
        """Get upcoming matches from ESPN API"""
        try:
            schedule = self.espn_manager.get_3_day_schedule()
            if schedule.empty:
                logger.warning("No upcoming matches found")
                return []
            
            matches = []
            for _, row in schedule.iterrows():
                home_team = self._standardize_team_names(row['home_team'])
                away_team = self._standardize_team_names(row['away_team'])
                
                matches.append({
                    'date': row['date'],
                    'home_team': home_team,
                    'away_team': away_team,
                    'time': row.get('time', 'TBD')
                })
            
            logger.info(f"Found {len(matches)} upcoming matches")
            return matches
            
        except Exception as e:
            logger.error(f"Failed to get upcoming matches: {e}")
            return []
    
    def get_real_odds(self, home_team: str, away_team: str) -> Dict:
        """Get real odds from TheOddsAPI"""
        try:
            odds_data = self.odds_client.get_odds("basketball_wnba")
            
            # Find the specific match
            for event in odds_data:
                home_team_api = event.get('home_team', '')
                away_team_api = event.get('away_team', '')
                
                # Try to match team names
                if (self._match_team_names(home_team, home_team_api) and 
                    self._match_team_names(away_team, away_team_api)):
                    
                    # Extract odds from bookmakers
                    bookmakers = event.get('bookmakers', [])
                    if bookmakers:
                        # Use the first bookmaker
                        bookmaker = bookmakers[0]
                        markets = bookmaker.get('markets', [])
                        
                        odds = {
                            'bookmaker': bookmaker.get('title', 'Unknown'),
                            'last_updated': event.get('last_update', 'N/A')
                        }
                        
                        for market in markets:
                            market_key = market.get('key', '')
                            
                            if market_key == 'h2h':  # Moneyline
                                outcomes = market.get('outcomes', [])
                                moneyline = {}
                                for outcome in outcomes:
                                    if outcome.get('name') == home_team_api:
                                        moneyline['home'] = outcome.get('price', 'N/A')
                                    elif outcome.get('name') == away_team_api:
                                        moneyline['away'] = outcome.get('price', 'N/A')
                                odds['moneyline'] = moneyline
                            
                            elif market_key == 'spreads':  # Point spread
                                outcomes = market.get('outcomes', [])
                                spread = {}
                                for outcome in outcomes:
                                    if outcome.get('name') == home_team_api:
                                        spread['home_line'] = outcome.get('point', 'N/A')
                                        spread['home_odds'] = outcome.get('price', 'N/A')
                                    elif outcome.get('name') == away_team_api:
                                        spread['away_line'] = outcome.get('point', 'N/A')
                                        spread['away_odds'] = outcome.get('price', 'N/A')
                                odds['spread'] = spread
                            
                            elif market_key == 'totals':  # Total points
                                outcomes = market.get('outcomes', [])
                                totals = {}
                                for outcome in outcomes:
                                    if outcome.get('name') == 'Over':
                                        totals['line'] = outcome.get('point', 'N/A')
                                        totals['over_odds'] = outcome.get('price', 'N/A')
                                    elif outcome.get('name') == 'Under':
                                        totals['under_odds'] = outcome.get('price', 'N/A')
                                odds['totals'] = totals
                        
                        return odds
            
            return {}
            
        except Exception as e:
            logger.warning(f"Failed to fetch odds for {home_team} vs {away_team}: {e}")
            return {}
    
    def _match_team_names(self, team1: str, team2: str) -> bool:
        """Match team names with fuzzy logic"""
        t1 = team1.lower().replace(' ', '')
        t2 = team2.lower().replace(' ', '')
        
        # Direct match
        if t1 == t2:
            return True
        
        # Common variations
        variations = {
            'phoenixmercury': ['phoenix', 'mercury'],
            'indianafever': ['indiana', 'fever'],
            'connecticutsun': ['connecticut', 'sun'],
            'chicagosky': ['chicago', 'sky'],
            'washingtonmystics': ['washington', 'mystics'],
            'atlantadream': ['atlanta', 'dream'],
            'losangelessparks': ['los angeles', 'sparks'],
            'goldenstatevalkyries': ['golden state', 'valkyries'],
            'newyorkliberty': ['new york', 'liberty'],
            'minnesotalynx': ['minnesota', 'lynx'],
            'dallaswings': ['dallas', 'wings'],
            'lasvegasaces': ['las vegas', 'aces'],
            'seattlestorm': ['seattle', 'storm']
        }
        
        for full_name, parts in variations.items():
            if t1 == full_name or t2 == full_name:
                for part in parts:
                    if part in t1 or part in t2:
                        return True
        
        return False
    
    def get_team_stats(self, team_name: str) -> Dict:
        """Get team statistics from analysis data"""
        # Get last 10 stats
        last10_stats = self.last10_df[self.last10_df['team'] == team_name]
        if not last10_stats.empty:
            last10 = last10_stats.iloc[0].to_dict()
        else:
            last10 = {}
        
        # Get overall team stats
        team_stats = self.team_df[self.team_df['team'] == team_name]
        if not team_stats.empty:
            team = team_stats.iloc[0].to_dict()
        else:
            team = {}
        
        return {
            'last10': last10,
            'overall': team
        }
    
    def get_h2h_stats(self, team1: str, team2: str) -> Dict:
        """Get H2H statistics"""
        h2h_stats = self.h2h_df[
            ((self.h2h_df['team1'] == team1) & (self.h2h_df['team2'] == team2)) |
            ((self.h2h_df['team1'] == team2) & (self.h2h_df['team2'] == team1))
        ]
        
        if not h2h_stats.empty:
            stats = h2h_stats.iloc[0]
            # If team1 is not the first team in the record, flip the stats
            if stats['team1'] != team1:
                return {
                    'total_games': stats['total_games'],
                    'team1_wins': stats['total_games'] - stats['team1_wins'],
                    'team1_win_rate': 1 - stats['team1_win_rate'],
                    'avg_total_points': stats['avg_total_points'],
                    'last_meeting': stats['last_meeting']
                }
            else:
                return {
                    'total_games': stats['total_games'],
                    'team1_wins': stats['team1_wins'],
                    'team1_win_rate': stats['team1_win_rate'],
                    'avg_total_points': stats['avg_total_points'],
                    'last_meeting': stats['last_meeting']
                }
        
        return {}
    
    def calculate_prediction(self, home_team: str, away_team: str, odds_data: Dict) -> Dict:
        """Calculate prediction based on real data"""
        # Get team statistics
        home_stats = self.get_team_stats(home_team)
        away_stats = self.get_team_stats(away_team)
        h2h_stats = self.get_h2h_stats(home_team, away_team)
        
        # Calculate prediction factors
        home_score = 0
        away_score = 0
        
        # Factor 1: Recent form (30% weight)
        if home_stats.get('last10'):
            home_score += home_stats['last10']['win_rate'] * 30
        if away_stats.get('last10'):
            away_score += away_stats['last10']['win_rate'] * 30
        
        # Factor 2: H2H history (25% weight)
        if h2h_stats:
            home_score += h2h_stats['team1_win_rate'] * 25
            away_score += (1 - h2h_stats['team1_win_rate']) * 25
        
        # Factor 3: Home court advantage (15% weight)
        home_score += 15
        
        # Factor 4: Offensive efficiency (15% weight)
        if home_stats.get('last10') and away_stats.get('last10'):
            home_off_eff = home_stats['last10']['avg_points_for']
            away_off_eff = away_stats['last10']['avg_points_for']
            if home_off_eff > away_off_eff:
                home_score += 15
            else:
                away_score += 15
        
        # Factor 5: Defensive efficiency (15% weight)
        if home_stats.get('last10') and away_stats.get('last10'):
            home_def_eff = home_stats['last10']['avg_points_against']
            away_def_eff = away_stats['last10']['avg_points_against']
            if home_def_eff < away_def_eff:
                home_score += 15
            else:
                away_score += 15
        
        # Normalize to probabilities
        total_score = home_score + away_score
        home_prob = home_score / total_score
        away_prob = away_score / total_score
        
        # Determine winner and confidence
        if home_prob > away_prob:
            predicted_winner = home_team
            confidence = home_prob - away_prob
        else:
            predicted_winner = away_team
            confidence = away_prob - home_prob
        
        # Calculate predicted total points
        predicted_total = 160  # Default
        if h2h_stats:
            predicted_total = h2h_stats['avg_total_points']
        elif home_stats.get('last10') and away_stats.get('last10'):
            home_avg = home_stats['last10']['avg_points_for'] + home_stats['last10']['avg_points_against']
            away_avg = away_stats['last10']['avg_points_for'] + away_stats['last10']['avg_points_against']
            predicted_total = (home_avg + away_avg) / 2
        
        # Calculate value bets if odds are available
        value_bets = []
        if odds_data.get('moneyline'):
            home_ml = odds_data['moneyline'].get('home', 0)
            away_ml = odds_data['moneyline'].get('away', 0)
            if home_ml and away_ml:
                home_implied_prob = 1 / (1 + abs(home_ml) / 100) if home_ml < 0 else 100 / (100 + home_ml)
                away_implied_prob = 1 / (1 + abs(away_ml) / 100) if away_ml < 0 else 100 / (100 + away_ml)
                
                if home_prob > home_implied_prob + 0.05:
                    value_bets.append(f"{home_team} ML (Model: {home_prob:.1%}, Odds: {home_implied_prob:.1%})")
                elif away_prob > away_implied_prob + 0.05:
                    value_bets.append(f"{away_team} ML (Model: {away_prob:.1%}, Odds: {away_implied_prob:.1%})")
        
        return {
            'home_team': home_team,
            'away_team': away_team,
            'predicted_winner': predicted_winner,
            'home_win_probability': home_prob,
            'away_win_probability': away_prob,
            'confidence': confidence,
            'predicted_total_points': predicted_total,
            'odds_data': odds_data,
            'value_bets': value_bets,
            'home_stats': home_stats,
            'away_stats': away_stats,
            'h2h_stats': h2h_stats
        }
    
    def create_predictions(self) -> List[Dict]:
        """Create predictions for all upcoming matches"""
        upcoming_matches = self.get_upcoming_matches()
        predictions = []
        
        for match in upcoming_matches:
            home_team = match['home_team']
            away_team = match['away_team']
            
            logger.info(f"Creating prediction for {home_team} vs {away_team}")
            
            # Get real odds
            odds_data = self.get_real_odds(home_team, away_team)
            
            # Calculate prediction
            prediction = self.calculate_prediction(home_team, away_team, odds_data)
            prediction['date'] = match['date']
            prediction['time'] = match['time']
            
            predictions.append(prediction)
        
        # Save predictions
        if predictions:
            predictions_df = pd.DataFrame(predictions)
            predictions_df.to_parquet(self.predictions_dir / "real_predictions.parquet", index=False)
            logger.info(f"Saved {len(predictions)} predictions")
        
        return predictions
    
    def create_prediction_report(self, predictions: List[Dict]):
        """Create a detailed prediction report"""
        report_path = self.predictions_dir / "real_predictions_report.md"
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("# Real WNBA Predictions Report\n\n")
            f.write(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            
            f.write("## Predictions Summary\n\n")
            f.write(f"- **Total Matches**: {len(predictions)}\n")
            f.write(f"- **Average Confidence**: {np.mean([p['confidence'] for p in predictions]):.1%}\n")
            f.write(f"- **Predicted Total Range**: {min([p['predicted_total_points'] for p in predictions]):.0f} - {max([p['predicted_total_points'] for p in predictions]):.0f}\n\n")
            
            f.write("## Match Predictions\n\n")
            
            for i, pred in enumerate(predictions, 1):
                f.write(f"### {i}. {pred['home_team']} vs {pred['away_team']}\n")
                f.write(f"**Date**: {pred['date']} at {pred['time']}\n")
                f.write(f"**Predicted Winner**: **{pred['predicted_winner']}**\n")
                f.write(f"**Confidence**: {pred['confidence']:.1%}\n")
                f.write(f"**Home Win Probability**: {pred['home_win_probability']:.1%}\n")
                f.write(f"**Away Win Probability**: {pred['away_win_probability']:.1%}\n")
                f.write(f"**Predicted Total**: {pred['predicted_total_points']:.0f} points\n")
                
                if pred['odds_data']:
                    f.write(f"**Bookmaker**: {pred['odds_data'].get('bookmaker', 'N/A')}\n")
                    if pred['odds_data'].get('moneyline'):
                        f.write(f"**Moneyline**: {pred['home_team']} {pred['odds_data']['moneyline'].get('home', 'N/A')}, {pred['away_team']} {pred['odds_data']['moneyline'].get('away', 'N/A')}\n")
                
                if pred['value_bets']:
                    f.write(f"**Value Bets**: {', '.join(pred['value_bets'])}\n")
                
                f.write("\n")
        
        logger.info(f"Created prediction report at {report_path}")

def main():
    """Main execution function"""
    print("[PREDICTIONS] Real WNBA Prediction System")
    print("=" * 50)
    
    predictor = RealWNBAPredictor()
    
    print("[START] Creating predictions for upcoming matches...")
    predictions = predictor.create_predictions()
    
    if predictions:
        print(f"\n[SUCCESS] Successfully created {len(predictions)} predictions!")
        print(f"[SAVE] Results saved to: {predictor.predictions_dir}")
        
        # Create detailed report
        predictor.create_prediction_report(predictions)
        
        # Show top predictions
        print("\n[TOP] Top Predictions:")
        sorted_predictions = sorted(predictions, key=lambda x: x['confidence'], reverse=True)
        for i, pred in enumerate(sorted_predictions[:3], 1):
            print(f"  {i}. {pred['home_team']} vs {pred['away_team']}: {pred['predicted_winner']} wins ({pred['confidence']:.1%} confidence)")
        
        print(f"\n[INFO] Average confidence: {np.mean([p['confidence'] for p in predictions]):.1%}")
        print(f"[PREDICTIONS] Predicted total points range: {min([p['predicted_total_points'] for p in predictions]):.0f} - {max([p['predicted_total_points'] for p in predictions]):.0f}")
    else:
        print("[ERROR] Failed to create predictions")

if __name__ == "__main__":
    main()
