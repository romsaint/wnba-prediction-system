#!/usr/bin/env python3
"""
NBA Prediction System with Odds Integration
Combines ML predictions with real-time bookmaker odds for comprehensive betting analysis
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import pandas as pd
import numpy as np
import logging
import argparse
import json
import time
from dataclasses import dataclass, asdict

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from nba_data_fetcher import EnhancedNBADataFetcher
from nba_feature_engineering import NBAFeatureEngineer
from nba_ml_trainer import NBAMLTrainer
from odds_manager import AdvancedOddsManager

@dataclass
class NBAPrediction:
    """Data class for NBA predictions with odds"""
    timestamp: str
    date: str
    home_team: str
    away_team: str
    predicted_winner: str
    winner_probability: float
    over_under_161_5: str
    over_probability: float
    under_probability: float
    bookmaker_odds: Dict[str, Any]
    game_id: str
    confidence_level: str

class NBAPredictionWithOdds:
    """
    Enhanced NBA prediction system that combines ML predictions with real-time odds
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        
        # Setup logging
        self._setup_logging()
        
        # Initialize components
        self._initialize_components()
        
        # Create output directories
        self._create_directories()
        
        # Prediction storage
        self.predictions_file = Path("data/nba_predictions_with_odds.json")
        self._initialize_predictions_file()
        
        self.logger.info("NBA Prediction System with Odds initialized successfully")
    
    def _setup_logging(self):
        """Setup comprehensive logging system"""
        # Create logs directory
        logs_dir = Path("logs")
        logs_dir.mkdir(exist_ok=True)
        
        # Create log file with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = logs_dir / f"nba_predictions_{timestamp}.log"
        
        # Configure logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler(sys.stdout)
            ]
        )
        
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"Logging initialized. Log file: {log_file}")
    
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
            
            # Initialize odds manager
            self.odds_manager = AdvancedOddsManager(self.config)
            self.logger.info("Odds Manager initialized")
            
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
            "models/nba",
            "logs"
        ]
        
        for directory in directories:
            Path(directory).mkdir(parents=True, exist_ok=True)
    
    def _initialize_predictions_file(self):
        """Initialize the predictions JSON file if it doesn't exist"""
        if not self.predictions_file.exists():
            initial_data = {
                "metadata": {
                    "created_at": datetime.now().isoformat(),
                    "version": "1.0.0",
                    "description": "NBA Predictions with Bookmaker Odds"
                },
                "predictions": []
            }
            
            with open(self.predictions_file, 'w', encoding='utf-8') as f:
                json.dump(initial_data, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"Initialized predictions file: {self.predictions_file}")
    
    def get_nba_schedule(self, start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """
        Get NBA schedule for a specific date range
        
        Args:
            start_date: Start date for schedule
            end_date: End date for schedule
            
        Returns:
            DataFrame with NBA games in the specified date range
        """
        try:
            self.logger.info(f"Fetching NBA schedule from {start_date.date()} to {end_date.date()}")
            
            # Get schedule from NBA data fetcher
            schedule = self.data_fetcher.get_schedule_for_date_range(start_date, end_date)
            
            if schedule.empty:
                self.logger.warning("No NBA games found in schedule")
                return pd.DataFrame()
            
            # Filter for NBA games only
            nba_schedule = schedule[schedule['league'] == 'NBA'].copy()
            
            if nba_schedule.empty:
                self.logger.warning("No NBA games found after filtering")
                return pd.DataFrame()
            
            self.logger.info(f"Found {len(nba_schedule)} NBA games in schedule")
            return nba_schedule
            
        except Exception as e:
            self.logger.error(f"Failed to get NBA schedule: {e}")
            return pd.DataFrame()
    
    def create_match_features(self, home_team: str, away_team: str, game_date: datetime) -> Dict[str, float]:
        """
        Create features for a specific NBA match
        
        Args:
            home_team: Home team name
            away_team: Away team name
            game_date: Date of the game
            
        Returns:
            Dictionary of feature names and values
        """
        try:
            self.logger.info(f"Creating features for {home_team} vs {away_team}")
            
            features = self.feature_engineer.create_match_features(
                home_team=home_team,
                away_team=away_team,
                game_date=game_date
            )
            
            self.logger.info(f"Created {len(features)} features for {home_team} vs {away_team}")
            return features
            
        except Exception as e:
            self.logger.error(f"Failed to create features for {home_team} vs {away_team}: {e}")
            return {}
    
    def predict_match_outcome(self, features: Dict[str, float]) -> Tuple[str, float]:
        """
        Predict match winner using trained ML models
        
        Args:
            features: Dictionary of match features
            
        Returns:
            Tuple of (predicted_winner, probability)
        """
        try:
            if not features:
                self.logger.warning("No features provided for prediction")
                return "Unknown", 0.5
            
            # Convert features to DataFrame
            features_df = pd.DataFrame([features])
            
            # Make prediction using ML trainer
            prediction_result = self.ml_trainer.predict_winner(features_df)
            
            if prediction_result is not None and not prediction_result.empty:
                winner = prediction_result.iloc[0].get('predicted_winner', 'Unknown')
                probability = prediction_result.iloc[0].get('winner_probability', 0.5)
                
                self.logger.info(f"Prediction: {winner} wins with {probability:.1%} probability")
                return winner, probability
            else:
                self.logger.warning("No prediction result from ML model")
                return "Unknown", 0.5
                
        except Exception as e:
            self.logger.error(f"Failed to predict match outcome: {e}")
            return "Unknown", 0.5
    
    def predict_totals(self, features: Dict[str, float]) -> Tuple[str, float, float]:
        """
        Predict over/under for 161.5 points
        
        Args:
            features: Dictionary of match features
            
        Returns:
            Tuple of (prediction, over_probability, under_probability)
        """
        try:
            if not features:
                self.logger.warning("No features provided for totals prediction")
                return "Under", 0.5, 0.5
            
            # Convert features to DataFrame
            features_df = pd.DataFrame([features])
            
            # Make totals prediction using ML trainer
            totals_result = self.ml_trainer.predict_totals(features_df)
            
            if totals_result is not None and not totals_result.empty:
                prediction = totals_result.iloc[0].get('over_under_prediction', 'Under')
                over_prob = totals_result.iloc[0].get('over_probability', 0.5)
                under_prob = totals_result.iloc[0].get('under_probability', 0.5)
                
                self.logger.info(f"Totals prediction: {prediction} (Over: {over_prob:.1%}, Under: {under_prob:.1%})")
                return prediction, over_prob, under_prob
            else:
                self.logger.warning("No totals prediction result from ML model")
                return "Under", 0.5, 0.5
                
        except Exception as e:
            self.logger.error(f"Failed to predict totals: {e}")
            return "Under", 0.5, 0.5
    
    def get_bookmaker_odds(self, home_team: str, away_team: str, game_date: datetime) -> Dict[str, Any]:
        """
        Get bookmaker odds for a specific match
        
        Args:
            home_team: Home team name
            away_team: Away team name
            game_date: Date of the game
            
        Returns:
            Dictionary with odds data or NA values if unavailable
        """
        try:
            self.logger.info(f"Fetching odds for {home_team} vs {away_team}")
            
            # Try to get odds from the odds manager
            odds_data = self.odds_manager.get_match_odds(home_team, away_team)
            
            if odds_data and isinstance(odds_data, dict):
                # Extract relevant odds
                bookmaker_odds = {
                    "home_moneyline": odds_data.get('home_odds', "NA"),
                    "away_moneyline": odds_data.get('away_odds', "NA"),
                    "over_161_5": odds_data.get('over_odds', "NA"),
                    "under_161_5": odds_data.get('under_odds', "NA"),
                    "odds_source": "The Odds API",
                    "last_updated": datetime.now().isoformat()
                }
                
                self.logger.info(f"Successfully fetched odds for {home_team} vs {away_team}")
                return bookmaker_odds
            else:
                self.logger.warning(f"No odds data available for {home_team} vs {away_team}")
                return {
                    "home_moneyline": "NA",
                    "away_moneyline": "NA",
                    "over_161_5": "NA",
                    "under_161_5": "NA",
                    "odds_source": "NA",
                    "last_updated": datetime.now().isoformat()
                }
                
        except Exception as e:
            self.logger.error(f"Failed to fetch odds for {home_team} vs {away_team}: {e}")
            return {
                "home_moneyline": "NA",
                "away_moneyline": "NA",
                "over_161_5": "NA",
                "under_161_5": "NA",
                "odds_source": "NA",
                "last_updated": datetime.now().isoformat()
            }
    
    def determine_confidence_level(self, probability: float) -> str:
        """
        Determine confidence level based on probability
        
        Args:
            probability: Prediction probability (0.0 to 1.0)
            
        Returns:
            Confidence level string
        """
        # Align thresholds with tests:
        # 0.80+ → Very High, 0.70+ → High, 0.60+ → Medium, 0.50+ → Low, else Very Low
        if probability >= 0.80:
            return "Very High"
        elif probability >= 0.70:
            return "High"
        elif probability >= 0.60:
            return "Medium"
        elif probability >= 0.50:
            return "Low"
        else:
            return "Very Low"
    
    def create_prediction_object(self, 
                                game_data: Dict[str, Any],
                                winner: str,
                                winner_prob: float,
                                totals_pred: str,
                                over_prob: float,
                                under_prob: float,
                                odds: Dict[str, Any]) -> NBAPrediction:
        """
        Create a prediction object with all required fields
        
        Args:
            game_data: Game information from schedule
            winner: Predicted winner
            winner_prob: Winner probability
            totals_pred: Over/Under prediction
            over_prob: Over probability
            under_prob: Under probability
            odds: Bookmaker odds
            
        Returns:
            NBAPrediction object
        """
        try:
            # Determine confidence level
            confidence = self.determine_confidence_level(winner_prob)
            
            # Create prediction object
            prediction = NBAPrediction(
                timestamp=datetime.now().isoformat(),
                date=game_data.get('date', ''),
                home_team=game_data.get('home_team', {}).get('name', ''),
                away_team=game_data.get('visitor_team', {}).get('name', ''),
                predicted_winner=winner,
                winner_probability=winner_prob,
                over_under_161_5=totals_pred,
                over_probability=over_prob,
                under_probability=under_prob,
                bookmaker_odds=odds,
                game_id=game_data.get('id', ''),
                confidence_level=confidence
            )
            
            self.logger.info(f"Created prediction object for {prediction.home_team} vs {prediction.away_team}")
            return prediction
            
        except Exception as e:
            self.logger.error(f"Failed to create prediction object: {e}")
            raise
    
    def save_prediction(self, prediction: NBAPrediction):
        """
        Save prediction to JSON file (append mode)
        
        Args:
            prediction: NBAPrediction object to save
        """
        try:
            # Load existing predictions
            if self.predictions_file.exists():
                with open(self.predictions_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            else:
                data = {"metadata": {}, "predictions": []}
            
            # Add new prediction
            data["predictions"].append(asdict(prediction))
            
            # Update metadata
            data["metadata"]["last_updated"] = datetime.now().isoformat()
            data["metadata"]["total_predictions"] = len(data["predictions"])
            
            # Save back to file
            with open(self.predictions_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"Saved prediction for {prediction.home_team} vs {prediction.away_team}")
            
        except Exception as e:
            self.logger.error(f"Failed to save prediction: {e}")
            raise
    
    def generate_predictions_for_date_range(self, start_date: datetime, end_date: datetime) -> List[NBAPrediction]:
        """
        Generate comprehensive predictions for NBA games in a date range
        
        Args:
            start_date: Start date for predictions
            end_date: End date for predictions
            
        Returns:
            List of NBAPrediction objects
        """
        try:
            self.logger.info(f"Generating predictions for NBA games from {start_date.date()} to {end_date.date()}")
            
            # Get NBA schedule
            schedule = self.get_nba_schedule(start_date, end_date)
            
            if schedule.empty:
                self.logger.warning("No NBA games found for prediction generation")
                return []
            
            predictions = []
            
            # Process each game
            for _, game in schedule.iterrows():
                try:
                    self.logger.info(f"Processing game: {game.get('home_team', {}).get('name', 'Unknown')} vs {game.get('visitor_team', {}).get('name', 'Unknown')}")
                    
                    # Create features
                    features = self.create_match_features(
                        home_team=game.get('home_team', {}).get('name', ''),
                        away_team=game.get('visitor_team', {}).get('name', ''),
                        game_date=pd.to_datetime(game.get('date', ''))
                    )
                    
                    if not features:
                        self.logger.warning(f"Skipping game due to missing features")
                        continue
                    
                    # Predict winner
                    winner, winner_prob = self.predict_match_outcome(features)
                    
                    # Predict totals
                    totals_pred, over_prob, under_prob = self.predict_totals(features)
                    
                    # Get bookmaker odds
                    odds = self.get_bookmaker_odds(
                        home_team=game.get('home_team', {}).get('name', ''),
                        away_team=game.get('visitor_team', {}).get('name', ''),
                        game_date=pd.to_datetime(game.get('date', ''))
                    )
                    
                    # Create prediction object
                    prediction = self.create_prediction_object(
                        game_data=game,
                        winner=winner,
                        winner_prob=winner_prob,
                        totals_pred=totals_pred,
                        over_prob=over_prob,
                        under_prob=under_prob,
                        odds=odds
                    )
                    
                    # Save prediction
                    self.save_prediction(prediction)
                    
                    # Add to results
                    predictions.append(prediction)
                    
                    self.logger.info(f"Successfully processed game: {prediction.home_team} vs {prediction.away_team}")
                    
                    # Rate limiting between API calls
                    time.sleep(1)
                    
                except Exception as e:
                    self.logger.error(f"Failed to process game: {e}")
                    continue
            
            self.logger.info(f"Generated {len(predictions)} predictions successfully")
            return predictions
            
        except Exception as e:
            self.logger.error(f"Failed to generate predictions: {e}")
            return []
    
    def get_predictions_summary(self) -> Dict[str, Any]:
        """
        Get summary of all stored predictions
        
        Returns:
            Dictionary with prediction summary statistics
        """
        try:
            if not self.predictions_file.exists():
                return {"error": "No predictions file found"}
            
            with open(self.predictions_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            predictions = data.get("predictions", [])
            
            if not predictions:
                return {"error": "No predictions found"}
            
            # Calculate statistics
            total_games = len(predictions)
            home_wins = len([p for p in predictions if p.get('predicted_winner') == p.get('home_team')])
            away_wins = len([p for p in predictions if p.get('predicted_winner') == p.get('away_team')])
            
            over_predictions = len([p for p in predictions if p.get('over_under_161_5') == 'Over'])
            under_predictions = len([p for p in predictions if p.get('over_under_161_5') == 'Under'])
            
            avg_winner_prob = np.mean([p.get('winner_probability', 0) for p in predictions])
            
            summary = {
                "total_predictions": total_games,
                "home_wins": home_wins,
                "away_wins": away_wins,
                "home_win_percentage": (home_wins / total_games * 100) if total_games > 0 else 0,
                "over_predictions": over_predictions,
                "under_predictions": under_predictions,
                "over_percentage": (over_predictions / total_games * 100) if total_games > 0 else 0,
                "average_winner_probability": round(avg_winner_prob, 3),
                "last_updated": data.get("metadata", {}).get("last_updated", "Unknown")
            }
            
            return summary
            
        except Exception as e:
            self.logger.error(f"Failed to get predictions summary: {e}")
            return {"error": str(e)}

def main():
    """Main function for command-line usage"""
    parser = argparse.ArgumentParser(description="NBA Prediction System with Odds")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--summary", action="store_true", help="Show predictions summary")
    
    args = parser.parse_args()
    
    try:
        # Parse dates
        start_date = datetime.strptime(args.start_date, "%Y-%m-%d")
        end_date = datetime.strptime(args.end_date, "%Y-%m-%d")
        
        # Initialize system
        system = NBAPredictionWithOdds()
        
        if args.summary:
            # Show summary
            summary = system.get_predictions_summary()
            print(json.dumps(summary, indent=2))
        else:
            # Generate predictions
            predictions = system.generate_predictions_for_date_range(start_date, end_date)
            print(f"Generated {len(predictions)} predictions successfully")
            print(f"Results saved to: {system.predictions_file}")
        
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
