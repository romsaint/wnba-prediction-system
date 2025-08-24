#!/usr/bin/env python3
"""
Enhanced WNBA AI Prediction System
Integrates Sportradar API for 7-day schedules and total points prediction
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any
import pandas as pd
import logging

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from ai_predictor import ModernWNBAPredictor
from odds_manager import AdvancedOddsManager
from model_trainer import AutomaticModelTrainer
from espn_manager import ESPNManager
from totals_predictor import TotalPointsPredictor

class EnhancedWNBAPredictionSystem:
    """
    Enhanced WNBA prediction system with Sportradar integration and total points prediction
    """
    
    def __init__(self):
        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)
        
        # Initialize components
        self._initialize_components()
        
        # Create output directories
        self._create_directories()
    
    def _initialize_components(self):
        """Initialize all system components"""
        try:
            self.logger.info("Starting component initialization...")
            
            # Initialize AI predictor
            self.logger.info("Initializing AI predictor...")
            self.ai_predictor = ModernWNBAPredictor()
            self.logger.info("AI predictor instance created")
            
            # Load trained models
            self.logger.info("Attempting to load trained models...")
            if self.ai_predictor.load_model():
                self.logger.info("AI Predictor initialized with trained models")
                # Debug logging
                if hasattr(self.ai_predictor, 'feature_scaler') and self.ai_predictor.feature_scaler:
                    self.logger.info(f"Feature scaler loaded: {self.ai_predictor.feature_scaler}")
                    self.logger.info(f"Scaler expects: {getattr(self.ai_predictor.feature_scaler, 'n_features_in_', 'N/A')} features")
                else:
                    self.logger.warning("No feature scaler loaded")
                
                if hasattr(self.ai_predictor, 'selected_features') and self.ai_predictor.selected_features:
                    self.logger.info(f"Selected features loaded: {len(self.ai_predictor.selected_features)} features")
                else:
                    self.logger.warning("No selected features loaded")
            else:
                self.logger.warning("AI Predictor initialized without trained models")
            
            self.logger.info("AI predictor initialization completed")
            
            # Initialize odds manager
            self.odds_manager = AdvancedOddsManager()
            self.logger.info("Odds Manager initialized")
            
            # Initialize model trainer
            self.model_trainer = AutomaticModelTrainer()
            self.logger.info("Model Trainer initialized")
            
            # Initialize ESPN manager
            self.espn_manager = ESPNManager()
            self.logger.info("ESPN Manager initialized")
            
            # Initialize total points predictor
            self.totals_predictor = TotalPointsPredictor()
            # Load trained totals models
            if hasattr(self.totals_predictor, 'load_models'):
                if self.totals_predictor.load_models():
                    self.logger.info("Total Points Predictor initialized with trained models")
                else:
                    self.logger.warning("Total Points Predictor initialized without trained models")
            else:
                self.logger.info("Total Points Predictor initialized")
            
            self.logger.info("All components initialized successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize components: {e}")
            raise
    
    def _create_directories(self):
        """Create necessary output directories"""
        directories = [
            "data/processed",
            "data/cache",
            "reports",
            "models",
            "models/totals"
        ]
        
        for directory in directories:
            Path(directory).mkdir(parents=True, exist_ok=True)
    
    def validate_apis(self) -> Dict[str, bool]:
        """Validate all API connections"""
        validation_results = {}
        
        # Test ESPN API
        try:
            espn_valid = self.espn_manager.validate_api_connection()
            validation_results['espn'] = espn_valid
            self.logger.info(f"ESPN API validation: {'SUCCESS' if espn_valid else 'FAILED'}")
        except Exception as e:
            validation_results['espn'] = False
            self.logger.error(f"ESPN API validation error: {e}")
        
        # Test The Odds API
        try:
            odds_valid = self.odds_manager.test_api_connection()
            validation_results['the_odds_api'] = odds_valid
            self.logger.info(f"The Odds API validation: {'SUCCESS' if odds_valid else 'FAILED'}")
        except Exception as e:
            validation_results['the_odds_api'] = False
            self.logger.error(f"The Odds API validation error: {e}")
        
        return validation_results
    
    def get_7_day_schedule(self) -> pd.DataFrame:
        """Get match schedule for the next 7 days"""
        try:
            self.logger.info("Fetching 7-day schedule from ESPN API...")
            schedule = self.espn_manager.get_7_day_schedule()
            
            if schedule.empty:
                self.logger.warning("No matches found in ESPN schedule")
                return pd.DataFrame()
            
            self.logger.info(f"Found {len(schedule)} matches in ESPN schedule")
            return schedule
            
        except Exception as e:
            self.logger.error(f"Failed to fetch ESPN schedule: {e}")
            # Fallback to The Odds API
            self.logger.info("Falling back to The Odds API for schedule data")
            return self.get_fallback_schedule_from_odds_api()
    
    def get_fallback_schedule_from_odds_api(self) -> pd.DataFrame:
        """Get schedule from The Odds API as fallback when Sportradar fails"""
        try:
            self.logger.info("Fetching schedule from The Odds API as fallback...")
            
            # Get odds data which includes schedule information
            odds_df = self.odds_manager.fetch_odds_comprehensive()
            
            if odds_df.empty:
                self.logger.warning("No matches found in The Odds API")
                return pd.DataFrame()
            
            # Convert odds data to schedule format
            schedule_data = []
            for _, row in odds_df.iterrows():
                try:
                    # Parse commence time
                    commence_time = pd.to_datetime(row['commence_time'])
                    
                    # Create schedule entry
                    schedule_entry = {
                        'date': commence_time.strftime('%Y-%m-%d'),
                        'datetime': commence_time,
                        'game_id': f"odds_{hash(row['commence_time'] + row['home_team'] + row['away_team'])}",
                        'scheduled_time': row['commence_time'],
                        'home_team': row['home_team'],
                        'away_team': row['away_team'],
                        'home_alias': row['home_team'][:3].upper(),
                        'away_alias': row['away_team'][:3].upper(),
                        'venue': 'Unknown',
                        'city': 'Unknown',
                        'state': 'Unknown',
                        'status': 'scheduled'
                    }
                    schedule_data.append(schedule_entry)
                    
                except Exception as e:
                    self.logger.warning(f"Failed to process odds row: {e}")
                    continue
            
            if schedule_data:
                df = pd.DataFrame(schedule_data)
                df = df.sort_values(['datetime', 'scheduled_time'])
                self.logger.info(f"Created fallback schedule with {len(df)} matches from The Odds API")
                return df
            else:
                return pd.DataFrame()
                
        except Exception as e:
            self.logger.error(f"Failed to create fallback schedule: {e}")
            return pd.DataFrame()
    
    def get_match_odds(self, matches: pd.DataFrame) -> Dict[str, Any]:
        """Get odds for all matches"""
        try:
            self.logger.info("Fetching odds for matches...")
            
            all_odds = {}
            for _, match in matches.iterrows():
                home_team = match['home_team']
                away_team = match['away_team']
                match_key = f"{away_team} @ {home_team}"
                
                # Try to get odds for this match
                odds = self.odds_manager.get_match_odds(home_team, away_team)
                if odds:
                    all_odds[match_key] = odds
            
            self.logger.info(f"Retrieved odds for {len(all_odds)} matches")
            return all_odds
            
        except Exception as e:
            self.logger.error(f"Failed to fetch odds: {e}")
            return {}
    
    def generate_predictions_for_schedule(self, schedule: pd.DataFrame) -> List[Dict[str, Any]]:
        """Generate predictions for all matches in the schedule"""
        predictions = []
        
        for _, match in schedule.iterrows():
            try:
                match_data = {
                    'home_team': match['home_team'],
                    'away_team': match['away_team'],
                    'date': match['date'],
                    'venue': match.get('venue', 'Unknown'),
                    'scheduled_time': match.get('scheduled_time')
                }
                
                # Generate AI prediction
                self.logger.info(f"Generating AI prediction for {match['home_team']} vs {match['away_team']}")
                ai_prediction = self.ai_predictor.generate_prediction(match_data)
                self.logger.info(f"AI prediction result: {ai_prediction}")
                
                # Generate total points prediction
                team_stats = self._get_team_statistics(match['home_team'], match['away_team'])
                totals_prediction = self.totals_predictor.predict_match_totals(match_data, team_stats)
                
                # Combine predictions
                combined_prediction = {
                    'match_info': match_data,
                    'ai_prediction': ai_prediction,
                    'totals_prediction': totals_prediction,
                    'timestamp': datetime.now().isoformat()
                }
                
                predictions.append(combined_prediction)
                
            except Exception as e:
                self.logger.error(f"Failed to generate prediction for {match['home_team']} vs {match['away_team']}: {e}")
                continue
        
        return predictions
    
    def _get_team_statistics(self, home_team: str, away_team: str) -> Dict[str, Dict]:
        """Get statistics for both teams"""
        team_stats = {}
        
        try:
            # Try to get team stats from ESPN first
            if hasattr(self.espn_manager, 'get_team_info'):
                home_stats = self.espn_manager.get_team_info(home_team)
                if home_stats:
                    team_stats[home_team] = self._extract_team_stats(home_stats)
                else:
                    team_stats[home_team] = self._get_default_team_stats()
                
                away_stats = self.espn_manager.get_team_info(away_team)
                if away_stats:
                    team_stats[away_team] = self._extract_team_stats(away_stats)
                else:
                    team_stats[away_team] = self._get_default_team_stats()
            else:
                # Fallback to default stats
                team_stats[home_team] = self._get_default_team_stats()
                team_stats[away_team] = self._get_default_team_stats()
                
        except Exception as e:
            self.logger.warning(f"Failed to get team statistics: {e}")
            team_stats[home_team] = self._get_default_team_stats()
            team_stats[away_team] = self._get_default_team_stats()
        
        return team_stats
    
    def _extract_team_stats(self, team_data: Dict) -> Dict:
        """Extract relevant statistics from team data"""
        # This would depend on the actual Sportradar API response structure
        # For now, return default stats
        return self._get_default_team_stats()
    
    def _get_default_team_stats(self) -> Dict:
        """Get default team statistics when real data is unavailable"""
        return {
            'avg_points': 80.0,
            'avg_points_against': 80.0,
            'avg_pace': 95.0,
            'avg_possessions': 80.0,
            'win_rate': 0.5,
            'home_win_rate': 0.55,
            'away_win_rate': 0.45
        }
    
    def save_predictions(self, predictions: List[Dict[str, Any]], filename: str = None):
        """Save predictions to CSV and generate reports"""
        if not predictions:
            self.logger.warning("No predictions to save")
            return
        
        # Create timestamp for filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if filename is None:
            filename = f"enhanced_predictions_{timestamp}"
        
        # Save detailed predictions to CSV
        csv_path = f"data/processed/{filename}.csv"
        self._save_predictions_csv(predictions, csv_path)
        
        # Generate markdown report
        report_path = f"reports/{filename}_report.md"
        self._generate_markdown_report(predictions, report_path)
        
        # Save live recommendations
        self._save_live_recommendations(predictions)
        
        self.logger.info(f"Predictions saved to {csv_path} and {report_path}")
    
    def _save_predictions_csv(self, predictions: List[Dict[str, Any]], filepath: str):
        """Save predictions to CSV format"""
        rows = []
        
        for pred in predictions:
            match_info = pred['match_info']
            ai_pred = pred.get('ai_prediction', {})
            totals_pred = pred.get('totals_prediction', {})
            
            row = {
                'date': match_info.get('date'),
                'time': match_info.get('scheduled_time'),
                'home_team': match_info.get('home_team'),
                'away_team': match_info.get('away_team'),
                'venue': match_info.get('venue'),
                'ai_winner': ai_pred.get('predicted_winner'),
                'ai_probability': ai_pred.get('probability'),
                'ai_confidence': ai_pred.get('confidence'),
                'predicted_total': totals_pred.get('predictions', {}).get('total_points'),
                'home_points': totals_pred.get('predictions', {}).get('home_team_points'),
                'away_points': totals_pred.get('predictions', {}).get('away_team_points'),
                'under_161_5_prob': totals_pred.get('total_probabilities', {}).get('under_161_5'),
                'over_161_5_prob': totals_pred.get('total_probabilities', {}).get('over_161_5'),
                'timestamp': pred.get('timestamp')
            }
            rows.append(row)
        
        df = pd.DataFrame(rows)
        df.to_csv(filepath, index=False)
    
    def _generate_markdown_report(self, predictions: List[Dict[str, Any]], filepath: str):
        """Generate a comprehensive markdown report"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        report = f"""# Enhanced WNBA Predictions Report
Generated: {timestamp}

## Summary
Total matches analyzed: {len(predictions)}

## Match Predictions

"""
        
        for pred in predictions:
            match_info = pred['match_info']
            ai_pred = pred.get('ai_prediction', {})
            totals_pred = pred.get('totals_prediction', {})
            
            report += f"""### {match_info.get('away_team')} @ {match_info.get('home_team')}
**Date:** {match_info.get('date')}  
**Venue:** {match_info.get('venue')}

#### AI Prediction
- **Predicted Winner:** {ai_pred.get('predicted_winner', 'N/A')}
- **Probability:** {ai_pred.get('probability', 'N/A')}
- **Confidence:** {ai_pred.get('confidence', 'N/A')}

#### Total Points Prediction
- **Predicted Total:** {totals_pred.get('predictions', {}).get('total_points', 'N/A')} points
- **Home Team Points:** {totals_pred.get('predictions', {}).get('home_team_points', 'N/A')} points
- **Away Team Points:** {totals_pred.get('predictions', {}).get('away_team_points', 'N/A')} points

#### Under/Over Probabilities
- **Under 161.5:** {totals_pred.get('total_probabilities', {}).get('under_161_5', 'N/A')}
- **Over 161.5:** {totals_pred.get('total_probabilities', {}).get('over_161_5', 'N/A')}

---
"""
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(report)
    
    def _save_live_recommendations(self, predictions: List[Dict[str, Any]]):
        """Save live recommendations for immediate use"""
        rows = []
        
        for pred in predictions:
            match_info = pred['match_info']
            ai_pred = pred.get('ai_prediction', {})
            totals_pred = pred.get('totals_prediction', {})
            
            # Create recommendation row
            row = {
                'commence_time': match_info.get('scheduled_time', ''),
                'game': f"{match_info.get('away_team')} @ {match_info.get('home_team')}",
                'ai_winner': ai_pred.get('predicted_winner', ''),
                'ai_prob': ai_pred.get('probability', 0),
                'predicted_total': totals_pred.get('predictions', {}).get('total_points', 0),
                'under_161_5_prob': totals_pred.get('total_probabilities', {}).get('under_161_5', 0),
                'over_161_5_prob': totals_pred.get('total_probabilities', {}).get('over_161_5', 0),
                'confidence': ai_pred.get('confidence', 'Low')
            }
            rows.append(row)
        
        df = pd.DataFrame(rows)
        df.to_csv('data/processed/live_recommendations.csv', index=False)
        
        # Update live report
        self._update_live_report(predictions)
    
    def _update_live_report(self, predictions: List[Dict[str, Any]]):
        """Update the live recommendations report"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        report = f"""# Live WNBA Recommendations (Enhanced AI System)
Generated: {timestamp}

## Match Predictions

| Date | Game | AI Winner | Prob | Total | Under 161.5 | Over 161.5 | Conf |
|------|------|-----------|------|-------|-------------|------------|------|
"""
        
        for pred in predictions:
            match_info = pred['match_info']
            ai_pred = pred.get('ai_prediction', {})
            totals_pred = pred.get('totals_prediction', {})
            
            date = match_info.get('date', 'N/A')
            game = f"{match_info.get('away_team')} @ {match_info.get('home_team')}"
            winner = ai_pred.get('predicted_winner', 'N/A')
            prob = f"{ai_pred.get('probability', 0):.3f}" if ai_pred.get('probability') else 'N/A'
            total = f"{totals_pred.get('predictions', {}).get('total_points', 0):.1f}" if totals_pred.get('predictions', {}).get('total_points') else 'N/A'
            under_prob = f"{totals_pred.get('total_probabilities', {}).get('under_161_5', 0):.3f}" if totals_pred.get('total_probabilities', {}).get('under_161_5') else 'N/A'
            over_prob = f"{totals_pred.get('total_probabilities', {}).get('over_161_5', 0):.3f}" if totals_pred.get('total_probabilities', {}).get('over_161_5') else 'N/A'
            confidence = ai_pred.get('confidence', 'Low')
            
            report += f"| {date} | {game} | {winner} | {prob} | {total} | {under_prob} | {over_prob} | {confidence} |\n"
        
        with open('reports/live_report.md', 'w', encoding='utf-8') as f:
            f.write(report)
    
    def run_7_day_predictions(self):
        """Main method to run 7-day predictions"""
        try:
            self.logger.info("Starting 7-day WNBA predictions...")
            
            # Validate APIs
            validation_results = self.validate_apis()
            
            # Try to get schedule from Sportradar first
            schedule = pd.DataFrame()
            if validation_results.get('sportradar', False):
                self.logger.info("Using Sportradar API for schedule...")
                schedule = self.get_7_day_schedule()
            
            # If Sportradar fails, fall back to The Odds API
            if schedule.empty and validation_results.get('the_odds_api', False):
                self.logger.info("Sportradar API failed, falling back to The Odds API...")
                schedule = self.get_fallback_schedule_from_odds_api()
            
            if schedule.empty:
                self.logger.error("No matches found from any API source")
                return
            
            # Generate predictions
            self.logger.info("Generating predictions for all matches...")
            predictions = self.generate_predictions_for_schedule(schedule)
            
            if not predictions:
                self.logger.error("No predictions generated")
                return
            
            # Save results
            self.save_predictions(predictions)
            
            self.logger.info(f"Successfully generated predictions for {len(predictions)} matches")
            
        except Exception as e:
            self.logger.error(f"Failed to run 7-day predictions: {e}")
            raise

def main():
    """Main execution function"""
    try:
        # Initialize system
        system = EnhancedWNBAPredictionSystem()
        
        # Run 7-day predictions
        system.run_7_day_predictions()
        
        print("Enhanced WNBA prediction system completed successfully!")
        
    except Exception as e:
        print(f"System failed: {e}")
        logging.error(f"System failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
