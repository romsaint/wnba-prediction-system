import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
import logging
from pathlib import Path
import json
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import joblib
from scipy.stats import norm

class TotalPointsPredictor:
    """
    Advanced total points prediction system for WNBA games.
    Predicts under/over totals for each team with probabilities.
    """
    
    def __init__(self, model_dir: str = "models/totals"):
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        
        # Models for different prediction types
        self.total_points_model = None
        self.home_team_points_model = None
        self.away_team_points_model = None
        
        # Scaler for features
        self.scaler = StandardScaler()
        
        # Model metadata
        self.model_metadata = {}
        
        # Setup logging
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        
        # Load existing models if available
        self._load_models()
    
    def _load_models(self):
        """Load pre-trained models if they exist"""
        try:
            if (self.model_dir / "total_points_model.pkl").exists():
                self.total_points_model = joblib.load(self.model_dir / "total_points_model.pkl")
                self.logger.info("Loaded total points model")
            
            if (self.model_dir / "home_team_points_model.pkl").exists():
                self.home_team_points_model = joblib.load(self.model_dir / "home_team_points_model.pkl")
                self.logger.info("Loaded home team points model")
            
            if (self.model_dir / "away_team_points_model.pkl").exists():
                self.away_team_points_model = joblib.load(self.model_dir / "away_team_points_model.pkl")
                self.logger.info("Loaded away team points model")
            
            if (self.model_dir / "scaler.pkl").exists():
                self.scaler = joblib.load(self.model_dir / "scaler.pkl")
                self.logger.info("Loaded feature scaler")
            
            if (self.model_dir / "model_metadata.json").exists():
                with open(self.model_dir / "model_metadata.json", 'r') as f:
                    self.model_metadata = json.load(f)
                    
        except Exception as e:
            self.logger.warning(f"Failed to load existing models: {e}")
    
    def _save_models(self):
        """Save trained models and metadata"""
        try:
            if self.total_points_model:
                joblib.dump(self.total_points_model, self.model_dir / "total_points_model.pkl")
            
            if self.home_team_points_model:
                joblib.dump(self.home_team_points_model, self.model_dir / "home_team_points_model.pkl")
            
            if self.away_team_points_model:
                joblib.dump(self.away_team_points_model, self.model_dir / "away_team_points_model.pkl")
            
            joblib.dump(self.scaler, self.model_dir / "scaler.pkl")
            
            # Save metadata
            with open(self.model_dir / "model_metadata.json", 'w') as f:
                json.dump(self.model_metadata, f, indent=2)
                
            self.logger.info("Models saved successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to save models: {e}")
    
    def create_advanced_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Create advanced features for total points prediction
        """
        features_df = df.copy()
        
        # Basic team statistics features
        team_stats_features = [
            'home_team_avg_points', 'home_team_avg_points_against',
            'away_team_avg_points', 'away_team_avg_points_against',
            'home_team_avg_pace', 'away_team_avg_pace',
            'home_team_avg_possessions', 'away_team_avg_possessions'
        ]
        
        # Rolling statistics (last N games)
        for window in [3, 5, 10]:
            features_df[f'home_team_points_last_{window}'] = features_df.groupby('home_team')['home_team_points'].rolling(window).mean().reset_index(0, drop=True)
            features_df[f'away_team_points_last_{window}'] = features_df.groupby('away_team')['away_team_points'].rolling(window).mean().reset_index(0, drop=True)
            features_df[f'home_team_points_against_last_{window}'] = features_df.groupby('home_team')['away_team_points'].rolling(window).mean().reset_index(0, drop=True)
            features_df[f'away_team_points_against_last_{window}'] = features_df.groupby('away_team')['home_team_points'].rolling(window).mean().reset_index(0, drop=True)
        
        # Head-to-head statistics
        features_df['h2h_avg_total'] = features_df.groupby(['home_team', 'away_team'])['total_points'].transform('mean')
        features_df['h2h_avg_home_points'] = features_df.groupby(['home_team', 'away_team'])['home_team_points'].transform('mean')
        features_df['h2h_avg_away_points'] = features_df.groupby(['away_team', 'home_team'])['away_team_points'].transform('mean')
        
        # Venue and rest factors
        features_df['home_team_rest_days'] = features_df.groupby('home_team')['date'].diff().dt.days
        features_df['away_team_rest_days'] = features_df.groupby('away_team')['date'].diff().dt.days
        features_df['home_team_rest_days'] = features_df['home_team_rest_days'].fillna(3)  # Default to 3 days
        features_df['away_team_rest_days'] = features_df['away_team_rest_days'].fillna(3)
        
        # Season progression features
        features_df['days_since_season_start'] = (features_df['date'] - features_df['date'].min()).dt.days
        features_df['season_week'] = features_df['days_since_season_start'] // 7
        
        # Advanced statistical features
        features_df['home_team_efficiency'] = features_df['home_team_avg_points'] / features_df['home_team_avg_possessions']
        features_df['away_team_efficiency'] = features_df['away_team_avg_points'] / features_df['away_team_avg_possessions']
        features_df['home_team_defensive_efficiency'] = features_df['home_team_avg_points_against'] / features_df['home_team_avg_possessions']
        features_df['away_team_defensive_efficiency'] = features_df['away_team_avg_points_against'] / features_df['away_team_avg_possessions']
        
        # Interaction features
        features_df['pace_interaction'] = features_df['home_team_avg_pace'] * features_df['away_team_avg_pace']
        features_df['efficiency_interaction'] = features_df['home_team_efficiency'] * features_df['away_team_efficiency']
        
        # Fill NaN values
        features_df = features_df.fillna(0)
        
        return features_df
    
    def prepare_training_data(self, historical_data: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series, pd.Series, pd.Series]:
        """
        Prepare training data for total points prediction models
        """
        # Create features
        features_df = self.create_advanced_features(historical_data)
        
        # Select feature columns (exclude target and non-feature columns)
        exclude_cols = ['date', 'home_team', 'away_team', 'home_team_points', 'away_team_points', 'total_points', 'game_id']
        feature_cols = [col for col in features_df.columns if col not in exclude_cols]
        
        # Prepare features
        X = features_df[feature_cols].copy()
        
        # Prepare targets
        y_total = features_df['total_points']
        y_home = features_df['home_team_points']
        y_away = features_df['away_team_points']
        
        # Scale features
        X_scaled = self.scaler.fit_transform(X)
        X_scaled = pd.DataFrame(X_scaled, columns=feature_cols, index=X.index)
        
        return X_scaled, y_total, y_home, y_away
    
    def train_models(self, historical_data: pd.DataFrame):
        """
        Train the total points prediction models
        """
        self.logger.info("Training total points prediction models...")
        
        # Prepare training data
        X, y_total, y_home, y_away = self.prepare_training_data(historical_data)
        
        # Split data
        X_train, X_test, y_total_train, y_total_test = train_test_split(X, y_total, test_size=0.2, random_state=42)
        _, _, y_home_train, y_home_test = train_test_split(X, y_home, test_size=0.2, random_state=42)
        _, _, y_away_train, y_away_test = train_test_split(X, y_away, test_size=0.2, random_state=42)
        
        # Train total points model
        self.total_points_model = RandomForestRegressor(
            n_estimators=100,
            max_depth=10,
            random_state=42,
            n_jobs=-1
        )
        self.total_points_model.fit(X_train, y_total_train)
        
        # Train home team points model
        self.home_team_points_model = RandomForestRegressor(
            n_estimators=100,
            max_depth=10,
            random_state=42,
            n_jobs=-1
        )
        self.home_team_points_model.fit(X_train, y_home_train)
        
        # Train away team points model
        self.away_team_points_model = RandomForestRegressor(
            n_estimators=100,
            max_depth=10,
            random_state=42,
            n_jobs=-1
        )
        self.away_team_points_model.fit(X_train, y_away_train)
        
        # Evaluate models
        total_score = self.total_points_model.score(X_test, y_total_test)
        home_score = self.home_team_points_model.score(X_test, y_home_test)
        away_score = self.away_team_points_model.score(X_test, y_away_test)
        
        self.logger.info(f"Model R² scores - Total: {total_score:.3f}, Home: {home_score:.3f}, Away: {away_score:.3f}")
        
        # Save models
        self._save_models()
        
        # Update metadata
        self.model_metadata.update({
            'training_date': datetime.now().isoformat(),
            'total_points_r2': total_score,
            'home_team_r2': home_score,
            'away_team_r2': away_score,
            'training_samples': len(X_train),
            'test_samples': len(X_test)
        })
    
    def predict_match_totals(self, match_data: Dict, team_stats: Dict) -> Dict[str, Any]:
        """
        Predict total points and individual team points for a match
        """
        if not all([self.total_points_model, self.home_team_points_model, self.away_team_points_model]):
            self.logger.error("Models not trained. Please train models first.")
            return {}
        
        # Create features for this match
        features = self._create_match_features(match_data, team_stats)
        
        if features is None:
            return {}
        
        # Scale features
        if self.scaler:
            print(f"DEBUG (TotalsPredictor): scaler expects = {getattr(self.scaler, 'n_features_in_', 'N/A')}")
        print(f"DEBUG (TotalsPredictor): features shape = {X.shape if 'X' in locals() else 'N/A'}")
        features_scaled = self.scaler.transform([features])
        
        # Make predictions
        predicted_total = self.total_points_model.predict(features_scaled)[0]
        predicted_home_points = self.home_team_points_model.predict(features_scaled)[0]
        predicted_away_points = self.away_team_points_model.predict(features_scaled)[0]
        
        # Calculate probabilities for different total ranges
        total_probabilities = self._calculate_total_probabilities(predicted_total)
        
        # Calculate team-specific probabilities
        home_probabilities = self._calculate_team_probabilities(predicted_home_points, 'home')
        away_probabilities = self._calculate_team_probabilities(predicted_away_points, 'away')
        
        return {
            'match_info': {
                'home_team': match_data.get('home_team'),
                'away_team': match_data.get('away_team'),
                'date': match_data.get('date'),
                'venue': match_data.get('venue')
            },
            'predictions': {
                'total_points': round(predicted_total, 1),
                'home_team_points': round(predicted_home_points, 1),
                'away_team_points': round(predicted_away_points, 1)
            },
            'total_probabilities': total_probabilities,
            'home_team_probabilities': home_probabilities,
            'away_team_probabilities': away_probabilities,
            'confidence': self._calculate_prediction_confidence(features)
        }
    
    def _create_match_features(self, match_data: Dict, team_stats: Dict) -> Optional[List[float]]:
        """
        Create feature vector for a specific match
        """
        try:
            home_team = match_data.get('home_team')
            away_team = match_data.get('away_team')
            
            if not home_team or not away_team:
                return None
            
            # Get team statistics
            home_stats = team_stats.get(home_team, {})
            away_stats = team_stats.get(away_team, {})
            
            # Create feature vector (this should match the training features)
            features = [
                home_stats.get('avg_points', 80.0),
                home_stats.get('avg_points_against', 80.0),
                away_stats.get('avg_points', 80.0),
                away_stats.get('avg_points_against', 80.0),
                home_stats.get('avg_pace', 95.0),
                away_stats.get('avg_pace', 95.0),
                home_stats.get('avg_possessions', 80.0),
                away_stats.get('avg_possessions', 80.0),
                # Add more features as needed
            ]
            
            return features
            
        except Exception as e:
            self.logger.error(f"Error creating match features: {e}")
            return None
    
    def _calculate_total_probabilities(self, predicted_total: float) -> Dict[str, float]:
        """
        Calculate probabilities for different total ranges
        """
        # Define total ranges
        ranges = {
            'under_150': 150,
            'under_155': 155,
            'under_160': 160,
            'under_161_5': 161.5,  # Specific line mentioned by user
            'under_165': 165,
            'under_170': 170,
            'over_150': 150,
            'over_155': 155,
            'over_160': 160,
            'over_161_5': 161.5,  # Specific line mentioned by user
            'over_165': 165,
            'over_170': 170
        }
        
        probabilities = {}
        
        for range_name, threshold in ranges.items():
            if range_name.startswith('under'):
                # Probability of going under the threshold
                prob = self._normal_cdf(threshold, predicted_total, predicted_total * 0.1)
                probabilities[range_name] = round(prob, 3)
            else:
                # Probability of going over the threshold
                prob = 1 - self._normal_cdf(threshold, predicted_total, predicted_total * 0.1)
                probabilities[range_name] = round(prob, 3)
        
        return probabilities
    
    def _calculate_team_probabilities(self, predicted_points: float, team_type: str) -> Dict[str, float]:
        """
        Calculate probabilities for team-specific point ranges
        """
        ranges = {
            'under_70': 70,
            'under_75': 75,
            'under_80': 80,
            'under_85': 85,
            'under_90': 90,
            'over_70': 70,
            'over_75': 75,
            'over_80': 80,
            'over_85': 85,
            'over_90': 90
        }
        
        probabilities = {}
        
        for range_name, threshold in ranges.items():
            if range_name.startswith('under'):
                prob = self._normal_cdf(threshold, predicted_points, predicted_points * 0.15)
                probabilities[range_name] = round(prob, 3)
            else:
                prob = 1 - self._normal_cdf(threshold, predicted_points, predicted_points * 0.15)
                probabilities[range_name] = round(prob, 3)
        
        return probabilities
    
    def _normal_cdf(self, x: float, mean: float, std: float) -> float:
        """
        Calculate cumulative distribution function for normal distribution
        """
        return norm.cdf(x, mean, std)
    
    def _calculate_prediction_confidence(self, features: List[float]) -> str:
        """
        Calculate confidence level based on feature quality
        """
        # Simple confidence calculation based on feature completeness
        non_zero_features = sum(1 for f in features if f != 0)
        total_features = len(features)
        
        confidence_ratio = non_zero_features / total_features
        
        if confidence_ratio >= 0.9:
            return "High"
        elif confidence_ratio >= 0.7:
            return "Medium"
        else:
            return "Low"
    
    def get_recommendations(self, predictions: Dict[str, Any], odds_data: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Generate betting recommendations based on predictions and odds
        """
        if not predictions:
            return {}
        
        recommendations = {
            'match': predictions['match_info'],
            'predictions': predictions['predictions'],
            'best_bets': [],
            'analysis': {}
        }
        
        # Analyze total points predictions
        total_pred = predictions['predictions']['total_points']
        total_probs = predictions['total_probabilities']
        
        # Find best under/over opportunities
        best_under = None
        best_over = None
        
        for range_name, prob in total_probs.items():
            if range_name.startswith('under_161_5') and prob > 0.6:
                best_under = {'type': 'Under 161.5', 'probability': prob}
            elif range_name.startswith('over_161_5') and prob > 0.6:
                best_over = {'type': 'Over 161.5', 'probability': prob}
        
        if best_under:
            recommendations['best_bets'].append({
                'bet_type': 'Total Points',
                'selection': best_under['type'],
                'probability': best_under['probability'],
                'confidence': 'High' if best_under['probability'] > 0.7 else 'Medium'
            })
        
        if best_over:
            recommendations['best_bets'].append({
                'bet_type': 'Total Points',
                'selection': best_over['type'],
                'probability': best_over['probability'],
                'confidence': 'High' if best_over['probability'] > 0.7 else 'Medium'
            })
        
        # Analyze team-specific predictions
        home_pred = predictions['predictions']['home_team_points']
        away_pred = predictions['predictions']['away_team_points']
        
        recommendations['analysis'] = {
            'total_analysis': f"Predicted total: {total_pred:.1f} points",
            'home_analysis': f"{predictions['match_info']['home_team']}: {home_pred:.1f} points",
            'away_analysis': f"{predictions['match_info']['away_team']}: {away_pred:.1f} points",
            'pace_analysis': "High-scoring game expected" if total_pred > 165 else "Low-scoring game expected" if total_pred < 155 else "Moderate scoring expected"
        }
        
        return recommendations
