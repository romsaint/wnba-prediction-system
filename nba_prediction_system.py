#!/usr/bin/env python3
"""
NBA Prediction System - Main Orchestrator
Fixes critical date handling issues and provides comprehensive NBA predictions
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import pandas as pd
import logging
import argparse
import json

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from nba_data_fetcher import EnhancedNBADataFetcher
from nba_feature_engineering import NBAFeatureEngineer
from nba_ml_trainer import NBAMLTrainer

class NBAPredictionSystem:
    """
    Main NBA prediction system with fixed date handling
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
        
        self.logger.info("NBA Prediction System initialized successfully")
    
    def _initialize_components(self):
        """Initialize all system components"""
        try:
            self.logger.info("Initializing system components...")
            
            # Initialize NBA data fetcher
            self.data_fetcher = EnhancedNBADataFetcher()
            self.logger.info("NBA Data Fetcher initialized")
            
            # Initialize feature engineer
            self.feature_engineer = NBAFeatureEngineer(self.data_fetcher)
            self.logger.info("Feature Engineer initialized")
            
            # Initialize ML trainer
            self.ml_trainer = NBAMLTrainer(self.data_fetcher, self.feature_engineer)
            self.logger.info("ML Trainer initialized")
            
            # Try to load existing models
            if self.ml_trainer.load_models():
                self.logger.info("Existing models loaded successfully")
            else:
                self.logger.warning("No existing models found. Models will need to be trained.")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize components: {e}")
            raise
    
    def _create_directories(self):
        """Create necessary output directories"""
        directories = [
            "data/processed",
            "data/cache",
            "reports",
            "models/nba"
        ]
        
        for directory in directories:
            Path(directory).mkdir(parents=True, exist_ok=True)
    
    def get_schedule_for_date_range(self, 
                                   start_date: datetime, 
                                   end_date: datetime,
                                   validate_dates: bool = True) -> pd.DataFrame:
        """
        Get NBA schedule for a specific date range with proper date validation
        
        Args:
            start_date: Start date for schedule
            end_date: End date for schedule
            validate_dates: Whether to validate date ranges
            
        Returns:
            DataFrame with games in the specified date range
        """
        try:
            if validate_dates:
                # Validate date range
                if start_date >= end_date:
                    raise ValueError("Start date must be before end date")
                
                # Limit to reasonable range (not more than 1 year in the future)
                max_future_date = datetime.now() + timedelta(days=365)
                if end_date > max_future_date:
                    raise ValueError(f"End date cannot be more than 1 year in the future. Max allowed: {max_future_date.date()}")
                
                # Ensure start date is not too far in the past
                min_past_date = datetime.now() - timedelta(days=365)
                if start_date < min_past_date:
                    self.logger.warning(f"Start date {start_date.date()} is more than 1 year in the past. Adjusting to {min_past_date.date()}")
                    start_date = min_past_date
            
            self.logger.info(f"Fetching NBA schedule from {start_date.date()} to {end_date.date()}")
            
            # Get schedule from NBA data fetcher
            schedule = self.data_fetcher.get_schedule_for_date_range(start_date, end_date)
            
            if schedule.empty:
                self.logger.warning(f"No games found in schedule for {start_date.date()} to {end_date.date()}")
                return pd.DataFrame()
            
            # Filter to only include games in the exact date range
            mask = (schedule['date'] >= start_date) & (schedule['date'] <= end_date)
            filtered_schedule = schedule[mask].copy()
            
            # Sort by date
            filtered_schedule = filtered_schedule.sort_values('date')
            
            self.logger.info(f"Found {len(filtered_schedule)} games in date range {start_date.date()} to {end_date.date()}")
            
            # Validate that all dates are within the requested range
            if not filtered_schedule.empty:
                min_found_date = filtered_schedule['date'].min()
                max_found_date = filtered_schedule['date'].max()
                
                if min_found_date < start_date or max_found_date > end_date:
                    self.logger.error(f"Date validation failed: found games outside requested range")
                    self.logger.error(f"Requested: {start_date.date()} to {end_date.date()}")
                    self.logger.error(f"Found: {min_found_date.date()} to {max_found_date.date()}")
                    raise ValueError("Schedule contains games outside requested date range")
            
            return filtered_schedule
            
        except Exception as e:
            self.logger.error(f"Failed to get schedule for date range: {e}")
            return pd.DataFrame()
    
    def generate_predictions_for_date_range(self, 
                                          start_date: datetime, 
                                          end_date: datetime) -> List[Dict[str, Any]]:
        """
        Generate predictions for all games in a specific date range
        
        Args:
            start_date: Start date for predictions
            end_date: End date for predictions
            
        Returns:
            List of prediction dictionaries
        """
        try:
            # Get schedule for the date range
            schedule = self.get_schedule_for_date_range(start_date, end_date)
            
            if schedule.empty:
                self.logger.warning("No games found for predictions")
                return []
            
            predictions = []
            
            for _, game in schedule.iterrows():
                try:
                    self.logger.info(f"Generating prediction for {game['visitor_team']} @ {game['home_team']} on {game['date'].date()}")
                    
                    # Create features for the match
                    features = self.feature_engineer.create_match_features(
                        game['home_team'],
                        game['visitor_team'],
                        game['date']
                    )
                    
                    if not features:
                        self.logger.warning(f"Failed to create features for {game['home_team']} vs {game['visitor_team']}")
                        continue
                    
                    # Make prediction
                    prediction = self.ml_trainer.predict_match(features)
                    
                    if not prediction:
                        self.logger.warning(f"Failed to generate prediction for {game['home_team']} vs {game['visitor_team']}")
                        continue
                    
                    # Create comprehensive prediction result
                    prediction_result = {
                        'game_info': {
                            'id': game.get('id', ''),
                            'date': game['date'].strftime('%Y-%m-%d'),
                            'home_team': game['home_team'],
                            'away_team': game['visitor_team'],
                            'venue': game.get('venue', 'Unknown'),
                            'status': game.get('status', 'scheduled')
                        },
                        'prediction': prediction,
                        'features_used': len(features),
                        'prediction_timestamp': datetime.now().isoformat()
                    }
                    
                    predictions.append(prediction_result)
                    
                except Exception as e:
                    self.logger.error(f"Failed to generate prediction for game {game.get('id', 'unknown')}: {e}")
                    continue
            
            self.logger.info(f"Generated {len(predictions)} predictions for date range {start_date.date()} to {end_date.date()}")
            return predictions
            
        except Exception as e:
            self.logger.error(f"Failed to generate predictions for date range: {e}")
            return []
    
    def save_predictions(self, predictions: List[Dict[str, Any]], 
                        start_date: datetime, 
                        end_date: datetime):
        """Save predictions to files with proper date naming"""
        try:
            if not predictions:
                self.logger.warning("No predictions to save")
                return
            
            # Create timestamp for file naming
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            date_range_str = f"{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}"
            
            # Save as CSV
            csv_filename = f"data/processed/nba_predictions_{date_range_str}_{timestamp}.csv"
            self._save_predictions_csv(predictions, csv_filename)
            
            # Save as JSON
            json_filename = f"data/processed/nba_predictions_{date_range_str}_{timestamp}.json"
            self._save_predictions_json(predictions, json_filename)
            
            # Generate report
            report_filename = f"reports/nba_predictions_report_{date_range_str}_{timestamp}.md"
            self._generate_prediction_report(predictions, start_date, end_date, report_filename)
            
            self.logger.info(f"Predictions saved to {csv_filename}, {json_filename}, and {report_filename}")
            
        except Exception as e:
            self.logger.error(f"Failed to save predictions: {e}")
    
    def _save_predictions_csv(self, predictions: List[Dict[str, Any]], filename: str):
        """Save predictions as CSV"""
        try:
            rows = []
            
            for pred in predictions:
                game_info = pred['game_info']
                prediction = pred['prediction']
                
                row = {
                    'date': game_info['date'],
                    'home_team': game_info['home_team'],
                    'away_team': game_info['away_team'],
                    'venue': game_info['venue'],
                    'predicted_winner': prediction['predicted_winner'],
                    'home_win_probability': prediction['home_win_probability'],
                    'away_win_probability': prediction['away_win_probability'],
                    'confidence': prediction['confidence'],
                    'over_161_5_probability': prediction['over_161_5_probability'],
                    'under_161_5_probability': prediction['under_161_5_probability'],
                    'predicted_total_direction': prediction['predicted_total_direction'],
                    'features_used': pred['features_used'],
                    'prediction_timestamp': pred['prediction_timestamp']
                }
                rows.append(row)
            
            df = pd.DataFrame(rows)
            df.to_csv(filename, index=False)
            
        except Exception as e:
            self.logger.error(f"Failed to save CSV: {e}")
    
    def _save_predictions_json(self, predictions: List[Dict[str, Any]], filename: str):
        """Save predictions as JSON"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(predictions, f, indent=2, ensure_ascii=False, default=str)
        except Exception as e:
            self.logger.error(f"Failed to save JSON: {e}")
    
    def _generate_prediction_report(self, predictions: List[Dict[str, Any]], 
                                   start_date: datetime, 
                                   end_date: datetime, 
                                   filename: str):
        """Generate markdown report of predictions"""
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            report = f"""# NBA Predictions Report
Generated: {timestamp}

## Date Range
**Start Date:** {start_date.strftime('%Y-%m-%d')}  
**End Date:** {end_date.strftime('%Y-%m-%d')}  
**Total Games:** {len(predictions)}

## Summary
- **Total Predictions:** {len(predictions)}
- **Date Range:** {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}
- **Generated:** {timestamp}

## Predictions

| Date | Game | Winner | Home Win Prob | Away Win Prob | Confidence | Over 161.5 | Under 161.5 | Total Direction |
|------|------|--------|---------------|---------------|------------|-------------|--------------|-----------------|
"""
            
            for pred in predictions:
                game_info = pred['game_info']
                prediction = pred['prediction']
                
                date = game_info['date']
                game = f"{game_info['away_team']} @ {game_info['home_team']}"
                winner = prediction['predicted_winner'].title()
                home_prob = f"{prediction['home_win_probability']:.3f}"
                away_prob = f"{prediction['away_win_probability']:.3f}"
                confidence = f"{prediction['confidence']:.3f}"
                over_prob = f"{prediction['over_161_5_probability']:.3f}"
                under_prob = f"{prediction['under_161_5_probability']:.3f}"
                total_dir = prediction['predicted_total_direction'].title()
                
                report += f"| {date} | {game} | {winner} | {home_prob} | {away_prob} | {confidence} | {over_prob} | {under_prob} | {total_dir} |\n"
            
            report += f"""

## Model Information
- **Features Used:** {predictions[0]['features_used'] if predictions else 0}
- **Prediction Timestamp:** {timestamp}
- **Date Validation:** ✅ All predictions within requested date range

---
*Report generated by NBA Prediction System v2.0*
"""
            
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(report)
                
        except Exception as e:
            self.logger.error(f"Failed to generate report: {e}")
    
    def train_models(self, 
                     start_date: datetime, 
                     end_date: datetime, 
                     optimize: bool = True) -> bool:
        """
        Train or retrain the ML models
        
        Args:
            start_date: Start date for training data
            end_date: End date for training data
            optimize: Whether to use Optuna for hyperparameter optimization
            
        Returns:
            True if training successful, False otherwise
        """
        try:
            self.logger.info(f"Training models with data from {start_date.date()} to {end_date.date()}")
            
            # Prepare training data
            features_df, targets_df = self.ml_trainer.prepare_training_data(start_date, end_date)
            
            if features_df.empty or targets_df.empty:
                self.logger.error("No training data available")
                return False
            
            self.logger.info(f"Training data prepared: {features_df.shape[0]} samples, {features_df.shape[1]} features")
            
            # Train winner classifier
            winner_success = self.ml_trainer.train_winner_classifier(features_df, targets_df, optimize=optimize)
            
            if not winner_success:
                self.logger.error("Failed to train winner classifier")
                return False
            
            # Train totals classifier
            totals_success = self.ml_trainer.train_totals_classifier(features_df, targets_df, optimize=optimize)
            
            if not totals_success:
                self.logger.error("Failed to train totals classifier")
                return False
            
            self.logger.info("All models trained successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to train models: {e}")
            return False
    
    def run_predictions_for_date_range(self, 
                                     start_date: datetime, 
                                     end_date: datetime,
                                     save_results: bool = True) -> List[Dict[str, Any]]:
        """
        Main method to run predictions for a specific date range
        
        Args:
            start_date: Start date for predictions
            end_date: End date for predictions
            save_results: Whether to save results to files
            
        Returns:
            List of prediction results
        """
        try:
            self.logger.info(f"Running NBA predictions for {start_date.date()} to {end_date.date()}")
            
            # Generate predictions
            predictions = self.generate_predictions_for_date_range(start_date, end_date)
            
            if not predictions:
                self.logger.warning("No predictions generated")
                return []
            
            # Save results if requested
            if save_results:
                self.save_predictions(predictions, start_date, end_date)
            
            self.logger.info(f"Successfully generated {len(predictions)} predictions")
            return predictions
            
        except Exception as e:
            self.logger.error(f"Failed to run predictions: {e}")
            return []

def parse_date(date_str: str) -> datetime:
    """Parse date string in various formats"""
    try:
        # Try YYYY-MM-DD format first
        return datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        try:
            # Try MM/DD/YYYY format
            return datetime.strptime(date_str, "%m/%d/%Y")
        except ValueError:
            try:
                # Try DD/MM/YYYY format
                return datetime.strptime(date_str, "%d/%m/%Y")
            except ValueError:
                raise ValueError(f"Unable to parse date: {date_str}. Use YYYY-MM-DD format.")

def main():
    """Main execution function"""
    parser = argparse.ArgumentParser(description="NBA Prediction System")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--train", action="store_true", help="Train models before predictions")
    parser.add_argument("--optimize", action="store_true", help="Use Optuna for hyperparameter optimization")
    parser.add_argument("--no-save", action="store_true", help="Don't save results to files")
    
    args = parser.parse_args()
    
    try:
        # Parse dates
        start_date = parse_date(args.start_date)
        end_date = parse_date(args.end_date)
        
        # Validate date range
        if start_date >= end_date:
            print("Error: Start date must be before end date")
            sys.exit(1)
        
        # Initialize system
        print("Initializing NBA Prediction System...")
        system = NBAPredictionSystem()
        
        # Train models if requested
        if args.train:
            print(f"Training models with data from {start_date.date()} to {end_date.date()}...")
            train_success = system.train_models(start_date, end_date, optimize=args.optimize)
            
            if not train_success:
                print("Error: Model training failed")
                sys.exit(1)
            
            print("Models trained successfully")
        
        # Run predictions
        print(f"Generating predictions for {start_date.date()} to {end_date.date()}...")
        predictions = system.run_predictions_for_date_range(
            start_date, 
            end_date, 
            save_results=not args.no_save
        )
        
        if predictions:
            print(f"Successfully generated {len(predictions)} predictions")
            
            # Display summary
            print("\nPrediction Summary:")
            for pred in predictions[:5]:  # Show first 5
                game_info = pred['game_info']
                prediction = pred['prediction']
                print(f"  {game_info['date']}: {game_info['away_team']} @ {game_info['home_team']}")
                print(f"    Winner: {prediction['predicted_winner']} (Confidence: {prediction['confidence']:.3f})")
                print(f"    Total: {prediction['predicted_total_direction']} 161.5")
            
            if len(predictions) > 5:
                print(f"  ... and {len(predictions) - 5} more predictions")
        else:
            print("No predictions generated")
        
        print("\nNBA Prediction System completed successfully!")
        
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"System failed: {e}")
        logging.error(f"System failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
