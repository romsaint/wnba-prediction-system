#!/usr/bin/env python3
"""
Production WNBA Prediction Models
Implements ensemble prediction models (LightGBM, Statistical, Elo) with robust error handling
"""

import os
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import logging
import joblib
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# Machine Learning imports
import lightgbm as lgb
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.metrics import accuracy_score, log_loss, roc_auc_score
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression

logger = logging.getLogger(__name__)

class EloRatingSystem:
    """Elo rating system for WNBA teams"""
    
    def __init__(self, k_factor: float = 20.0, home_advantage: float = 60.0):
        self.k_factor = k_factor
        self.home_advantage = home_advantage
        self.ratings = {}
        self.games_played = {}
        
    def get_rating(self, team: str) -> float:
        """Get current Elo rating for a team"""
        return self.ratings.get(team, 1500.0)
    
    def get_games_played(self, team: str) -> int:
        """Get number of games played by a team"""
        return self.games_played.get(team, 0)
    
    def update_ratings(self, home_team: str, away_team: str, home_won: bool, 
                      home_score: int = None, away_score: int = None):
        """Update Elo ratings after a game"""
        home_rating = self.get_rating(home_team)
        away_rating = self.get_rating(away_team)
        
        # Calculate expected scores
        home_expected = 1 / (1 + 10 ** ((away_rating - home_rating - self.home_advantage) / 400))
        away_expected = 1 - home_expected
        
        # Actual scores
        home_actual = 1.0 if home_won else 0.0
        away_actual = 1.0 - home_actual
        
        # Update ratings
        home_new_rating = home_rating + self.k_factor * (home_actual - home_expected)
        away_new_rating = away_rating + self.k_factor * (away_actual - away_expected)
        
        self.ratings[home_team] = home_new_rating
        self.ratings[away_team] = away_new_rating
        
        # Update games played
        self.games_played[home_team] = self.games_played.get(home_team, 0) + 1
        self.games_played[away_team] = self.games_played.get(away_team, 0) + 1
    
    def predict_probability(self, home_team: str, away_team: str) -> Tuple[float, float]:
        """Predict win probabilities for a match"""
        home_rating = self.get_rating(home_team)
        away_rating = self.get_rating(away_team)
        
        # Calculate expected scores with home advantage
        home_expected = 1 / (1 + 10 ** ((away_rating - home_rating - self.home_advantage) / 400))
        away_expected = 1 - home_expected
        
        return home_expected, away_expected

class StatisticalModel:
    """Statistical model based on team performance metrics"""
    
    def __init__(self):
        self.team_stats = {}
        self.season_stats = {}
        
    def fit(self, matches_df: pd.DataFrame, team_stats_df: pd.DataFrame = None):
        """Fit the statistical model"""
        logger.info("Fitting statistical model")
        
        # Calculate team statistics from matches
        self._calculate_team_stats(matches_df)
        
        if team_stats_df is not None:
            self._merge_external_stats(team_stats_df)
    
    def _calculate_team_stats(self, matches_df: pd.DataFrame):
        """Calculate team statistics from match data"""
        for team in matches_df['home_team'].unique():
            if pd.isna(team):
                continue
                
            # Home games
            home_games = matches_df[matches_df['home_team'] == team]
            home_wins = home_games['home_win'].sum()
            home_games_count = len(home_games)
            
            # Away games
            away_games = matches_df[matches_df['away_team'] == team]
            away_wins = away_games['home_win'].apply(lambda x: 1 - x if pd.notna(x) else 0).sum()
            away_games_count = len(away_games)
            
            # Overall stats
            total_games = home_games_count + away_games_count
            total_wins = home_wins + away_wins
            
            if total_games > 0:
                self.team_stats[team] = {
                    'win_percentage': total_wins / total_games,
                    'home_win_percentage': home_wins / home_games_count if home_games_count > 0 else 0.5,
                    'away_win_percentage': away_wins / away_games_count if away_games_count > 0 else 0.5,
                    'games_played': total_games,
                    'home_games': home_games_count,
                    'away_games': away_games_count
                }
    
    def _merge_external_stats(self, team_stats_df: pd.DataFrame):
        """Merge external team statistics"""
        for _, row in team_stats_df.iterrows():
            team = row.get('team_name', '')
            if team and team in self.team_stats:
                # Merge additional statistics
                for col in team_stats_df.columns:
                    if col not in ['team_name'] and pd.notna(row[col]):
                        self.team_stats[team][col] = row[col]
    
    def predict_probability(self, home_team: str, away_team: str) -> Tuple[float, float]:
        """Predict win probabilities using statistical approach"""
        home_stats = self.team_stats.get(home_team, {})
        away_stats = self.team_stats.get(away_team, {})
        
        # Base probabilities
        home_win_pct = home_stats.get('home_win_percentage', 0.5)
        away_win_pct = away_stats.get('away_win_percentage', 0.5)
        
        # Adjust for opponent strength
        home_strength = home_stats.get('win_percentage', 0.5)
        away_strength = away_stats.get('win_percentage', 0.5)
        
        # Calculate adjusted probabilities
        home_prob = (home_win_pct + home_strength) / 2
        away_prob = (away_win_pct + away_strength) / 2
        
        # Normalize to sum to 1
        total_prob = home_prob + away_prob
        if total_prob > 0:
            home_prob /= total_prob
            away_prob /= total_prob
        else:
            home_prob = away_prob = 0.5
        
        return home_prob, away_prob

class LightGBMModel:
    """LightGBM model for WNBA predictions"""
    
    def __init__(self, params: Dict[str, Any] = None):
        self.params = params or {
            'objective': 'binary',
            'metric': 'binary_logloss',
            'boosting_type': 'gbdt',
            'num_leaves': 31,
            'learning_rate': 0.05,
            'feature_fraction': 0.9,
            'bagging_fraction': 0.8,
            'bagging_freq': 5,
            'verbose': -1,
            'random_state': 42
        }
        self.model = None
        self.feature_columns = []
        self.scaler = StandardScaler()
        self.label_encoders = {}
        
    def _create_features(self, matches_df: pd.DataFrame) -> pd.DataFrame:
        """Create features for the model"""
        features_df = matches_df.copy()
        
        # Encode team names
        for col in ['home_team', 'away_team']:
            if col not in self.label_encoders:
                self.label_encoders[col] = LabelEncoder()
                features_df[f'{col}_encoded'] = self.label_encoders[col].fit_transform(features_df[col].astype(str))
            else:
                features_df[f'{col}_encoded'] = self.label_encoders[col].transform(features_df[col].astype(str))
        
        # Create additional features
        features_df['home_win_rate'] = features_df.groupby('home_team')['home_win'].transform('mean')
        features_df['away_win_rate'] = features_df.groupby('away_team')['home_win'].transform(lambda x: 1 - x.mean())
        
        # Rolling averages
        for window in [5, 10]:
            features_df[f'home_win_rate_{window}'] = features_df.groupby('home_team')['home_win'].transform(
                lambda x: x.rolling(window=window, min_periods=1).mean()
            )
            features_df[f'away_win_rate_{window}'] = features_df.groupby('away_team')['home_win'].transform(
                lambda x: (1 - x).rolling(window=window, min_periods=1).mean()
            )
        
        # Date features
        features_df['date'] = pd.to_datetime(features_df['date'])
        features_df['day_of_week'] = features_df['date'].dt.dayofweek
        features_df['month'] = features_df['date'].dt.month
        
        return features_df
    
    def fit(self, matches_df: pd.DataFrame):
        """Fit the LightGBM model"""
        logger.info("Fitting LightGBM model")
        
        # Create features
        features_df = self._create_features(matches_df)
        
        # Select feature columns
        feature_cols = [col for col in features_df.columns if col not in ['home_win', 'date', 'home_team', 'away_team']]
        self.feature_columns = feature_cols
        
        # Prepare data
        X = features_df[feature_cols].fillna(0)
        y = features_df['home_win'].fillna(0)
        
        # Scale features
        X_scaled = self.scaler.fit_transform(X)
        
        # Split data
        X_train, X_val, y_train, y_val = train_test_split(
            X_scaled, y, test_size=0.2, random_state=42, stratify=y
        )
        
        # Create LightGBM datasets
        train_data = lgb.Dataset(X_train, label=y_train)
        val_data = lgb.Dataset(X_val, label=y_val, reference=train_data)
        
        # Train model
        self.model = lgb.train(
            self.params,
            train_data,
            valid_sets=[val_data],
            num_boost_round=1000,
            callbacks=[lgb.early_stopping(stopping_rounds=50), lgb.log_evaluation(0)]
        )
        
        # Evaluate model
        y_pred = self.model.predict(X_val)
        accuracy = accuracy_score(y_val, (y_pred > 0.5).astype(int))
        logloss = log_loss(y_val, y_pred)
        
        logger.info(f"LightGBM model accuracy: {accuracy:.3f}, log loss: {logloss:.3f}")
    
    def predict_probability(self, home_team: str, away_team: str, 
                          matches_df: pd.DataFrame = None) -> Tuple[float, float]:
        """Predict win probabilities using LightGBM"""
        if self.model is None:
            logger.warning("LightGBM model not trained")
            return 0.5, 0.5
        
        # Create a dummy row for prediction
        dummy_data = pd.DataFrame({
            'home_team': [home_team],
            'away_team': [away_team],
            'home_win': [0],  # Dummy value
            'date': [datetime.now().strftime('%Y-%m-%d')]
        })
        
        # Create features
        features_df = self._create_features(dummy_data)
        
        # Prepare features
        X = features_df[self.feature_columns].fillna(0)
        X_scaled = self.scaler.transform(X)
        
        # Predict
        home_prob = self.model.predict(X_scaled)[0]
        away_prob = 1 - home_prob
        
        return home_prob, away_prob

class EnsemblePredictor:
    """Ensemble predictor combining multiple models"""
    
    def __init__(self, weights: Dict[str, float] = None):
        self.weights = weights or {
            'lightgbm': 0.5,
            'statistical': 0.3,
            'elo': 0.2
        }
        
        self.lightgbm_model = LightGBMModel()
        self.statistical_model = StatisticalModel()
        self.elo_system = EloRatingSystem()
        
        self.is_fitted = False
        
    def fit(self, matches_df: pd.DataFrame, team_stats_df: pd.DataFrame = None):
        """Fit all models in the ensemble"""
        logger.info("Fitting ensemble predictor")
        
        try:
            # Fit individual models
            self.lightgbm_model.fit(matches_df)
            self.statistical_model.fit(matches_df, team_stats_df)
            
            # Train Elo system
            self._train_elo_system(matches_df)
            
            self.is_fitted = True
            logger.info("Ensemble predictor fitted successfully")
            
        except Exception as e:
            logger.error(f"Failed to fit ensemble predictor: {e}")
            raise
    
    def _train_elo_system(self, matches_df: pd.DataFrame):
        """Train Elo rating system on historical matches"""
        logger.info("Training Elo rating system")
        
        # Sort by date
        matches_sorted = matches_df.sort_values('date')
        
        for _, match in matches_sorted.iterrows():
            home_team = match['home_team']
            away_team = match['away_team']
            home_won = match.get('home_win', 0)
            home_score = match.get('home_pts', 0)
            away_score = match.get('away_pts', 0)
            
            if pd.notna(home_team) and pd.notna(away_team) and pd.notna(home_won):
                self.elo_system.update_ratings(
                    home_team, away_team, bool(home_won), home_score, away_score
                )
    
    def predict_probability(self, home_team: str, away_team: str, 
                          matches_df: pd.DataFrame = None) -> Dict[str, Any]:
        """Predict win probabilities using ensemble approach"""
        if not self.is_fitted:
            logger.warning("Ensemble predictor not fitted")
            return {
                'home_probability': 0.5,
                'away_probability': 0.5,
                'confidence': 'Low',
                'model_used': 'ensemble_unfitted'
            }
        
        try:
            # Get predictions from each model
            lgb_home_prob, lgb_away_prob = self.lightgbm_model.predict_probability(
                home_team, away_team, matches_df
            )
            
            stat_home_prob, stat_away_prob = self.statistical_model.predict_probability(
                home_team, away_team
            )
            
            elo_home_prob, elo_away_prob = self.elo_system.predict_probability(
                home_team, away_team
            )
            
            # Weighted ensemble
            home_prob = (
                self.weights['lightgbm'] * lgb_home_prob +
                self.weights['statistical'] * stat_home_prob +
                self.weights['elo'] * elo_home_prob
            )
            
            away_prob = (
                self.weights['lightgbm'] * lgb_away_prob +
                self.weights['statistical'] * stat_away_prob +
                self.weights['elo'] * elo_away_prob
            )
            
            # Normalize probabilities
            total_prob = home_prob + away_prob
            if total_prob > 0:
                home_prob /= total_prob
                away_prob /= total_prob
            
            # Calculate confidence based on agreement between models
            home_probs = [lgb_home_prob, stat_home_prob, elo_home_prob]
            home_std = np.std(home_probs)
            confidence = 'High' if home_std < 0.1 else 'Medium' if home_std < 0.2 else 'Low'
            
            return {
                'home_probability': home_prob,
                'away_probability': away_prob,
                'confidence': confidence,
                'model_used': 'ensemble',
                'individual_predictions': {
                    'lightgbm': {'home': lgb_home_prob, 'away': lgb_away_prob},
                    'statistical': {'home': stat_home_prob, 'away': stat_away_prob},
                    'elo': {'home': elo_home_prob, 'away': elo_away_prob}
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to make prediction: {e}")
            return {
                'home_probability': 0.5,
                'away_probability': 0.5,
                'confidence': 'Low',
                'model_used': 'ensemble_error'
            }
    
    def save_models(self, model_dir: str):
        """Save trained models"""
        model_path = Path(model_dir)
        model_path.mkdir(parents=True, exist_ok=True)
        
        try:
            # Save LightGBM model
            if self.lightgbm_model.model:
                self.lightgbm_model.model.save_model(str(model_path / 'lightgbm_model.txt'))
            
            # Save other components
            joblib.dump(self.statistical_model, model_path / 'statistical_model.pkl')
            joblib.dump(self.elo_system, model_path / 'elo_system.pkl')
            joblib.dump(self.weights, model_path / 'ensemble_weights.pkl')
            
            logger.info(f"Models saved to {model_path}")
            
        except Exception as e:
            logger.error(f"Failed to save models: {e}")
    
    def load_models(self, model_dir: str):
        """Load trained models"""
        model_path = Path(model_dir)
        
        try:
            # Load LightGBM model
            if (model_path / 'lightgbm_model.txt').exists():
                self.lightgbm_model.model = lgb.Booster(model_file=str(model_path / 'lightgbm_model.txt'))
            
            # Load other components
            self.statistical_model = joblib.load(model_path / 'statistical_model.pkl')
            self.elo_system = joblib.load(model_path / 'elo_system.pkl')
            self.weights = joblib.load(model_path / 'ensemble_weights.pkl')
            
            self.is_fitted = True
            logger.info(f"Models loaded from {model_path}")
            
        except Exception as e:
            logger.error(f"Failed to load models: {e}")

def main():
    """Test the prediction models"""
    import logging
    logging.basicConfig(level=logging.INFO)
    
    # Create sample data for testing
    sample_data = pd.DataFrame({
        'date': ['2024-01-01', '2024-01-02', '2024-01-03'],
        'home_team': ['Team A', 'Team B', 'Team A'],
        'away_team': ['Team B', 'Team C', 'Team C'],
        'home_win': [1, 0, 1],
        'home_pts': [85, 78, 92],
        'away_pts': [82, 85, 88]
    })
    
    # Test ensemble predictor
    predictor = EnsemblePredictor()
    predictor.fit(sample_data)
    
    # Make prediction
    prediction = predictor.predict_probability('Team A', 'Team B')
    print("Prediction:", prediction)

if __name__ == "__main__":
    main()


