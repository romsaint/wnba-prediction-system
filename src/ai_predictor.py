#!/usr/bin/env python3
"""
Modern AI-Driven WNBA Betting Prediction System
Features: Ensemble Models, Bayesian Inference, Dynamic Kelly Criterion
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
from pathlib import Path
import joblib
import requests
from typing import Dict, List, Optional, Tuple, Any
import warnings
warnings.filterwarnings('ignore')

# ML Libraries
try:
    import xgboost as xgb
    import lightgbm as lgb
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import VotingClassifier
    from sklearn.model_selection import cross_val_score, TimeSeriesSplit
    from sklearn.metrics import accuracy_score, log_loss, roc_auc_score
    from sklearn.preprocessing import StandardScaler
    from sklearn.calibration import CalibratedClassifierCV
except ImportError as e:
    logging.warning(f"ML libraries not available: {e}")

# Bayesian Libraries
try:
    import pymc as pm
    import arviz as az
except ImportError as e:
    logging.warning(f"Bayesian libraries not available: {e}")

logger = logging.getLogger(__name__)

class ModernWNBAPredictor:
    """Modern AI-driven WNBA prediction system with ensemble models and Bayesian inference"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        
        # API Configuration
        self.odds_api_key = self.config.get("ODDS_API_KEY", "26aba56f074d2364a9bc74a58d403e03")
        self.fallback_odds_api = self.config.get("FALLBACK_ODDS_API", None)
        
        # Model Configuration
        self.models_dir = Path(self.config.get("MODELS_DIR", "models/"))
        self.models_dir.mkdir(parents=True, exist_ok=True)
        
        # Ensemble Models
        self.ensemble_model = None
        self.feature_scaler = StandardScaler()
        self.model_metadata = {}
        
        # Bayesian Parameters
        self.bayesian_enabled = self.config.get("BAYESIAN_ENABLED", True)
        self.prior_strength = self.config.get("PRIOR_STRENGTH", 0.1)
        
        # Kelly Criterion
        self.kelly_config = {
            "fraction": self.config.get("KELLY_FRACTION", 0.25),
            "max_stake": self.config.get("MAX_KELLY_STAKE", 0.1),
            "min_edge": self.config.get("MIN_EDGE", 0.05)
        }
        
        # Feature Engineering
        self.feature_config = {
            "elo_k_factor": self.config.get("ELO_K_FACTOR", 20.0),
            "elo_home_advantage": self.config.get("ELO_HOME_ADVANTAGE", 60.0),
            "rolling_windows": self.config.get("ROLLING_WINDOWS", [1, 3, 5, 10, 20]),
            "include_news_features": self.config.get("INCLUDE_NEWS_FEATURES", False)
        }
        
        # Model Performance Tracking
        self.performance_history = []
        self.last_retrain_date = None
        
        # Initialize models
        self._initialize_models()
    
    def _initialize_models(self):
        """Initialize ensemble models"""
        try:
            # XGBoost
            xgb_model = xgb.XGBClassifier(
                n_estimators=1000,
                max_depth=6,
                learning_rate=0.01,
                subsample=0.8,
                colsample_bytree=0.8,
                random_state=42,
                eval_metric='logloss',
                early_stopping_rounds=50
            )
            
            # LightGBM
            lgb_model = lgb.LGBMClassifier(
                n_estimators=1000,
                max_depth=6,
                learning_rate=0.01,
                subsample=0.8,
                colsample_bytree=0.8,
                random_state=42,
                verbose=-1
            )
            
            # Logistic Regression
            lr_model = LogisticRegression(
                C=1.0,
                max_iter=1000,
                random_state=42,
                solver='liblinear'
            )
            
            # Ensemble
            self.ensemble_model = VotingClassifier(
                estimators=[
                    ('xgb', xgb_model),
                    ('lgb', lgb_model),
                    ('lr', lr_model)
                ],
                voting='soft',
                weights=[0.4, 0.4, 0.2]
            )
            
            logger.info("Ensemble models initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize models: {e}")
            self.ensemble_model = None
    
    def create_advanced_features(self, games_df: pd.DataFrame, odds_df: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        """Create advanced features for prediction"""
        logger.info("Creating advanced features...")
        
        features_df = games_df.copy()
        
        # 1. Enhanced Elo Ratings
        features_df = self._calculate_enhanced_elo(features_df)
        
        # 2. Rolling Statistics
        features_df = self._calculate_rolling_stats(features_df)
        
        # 3. Head-to-Head Features
        features_df = self._calculate_h2h_features(features_df)
        
        # 4. Momentum Features
        features_df = self._calculate_momentum_features(features_df)
        
        # 5. Venue and Travel Features
        features_df = self._calculate_venue_features(features_df)
        
        # 6. Odds-based Features
        if odds_df is not None:
            features_df = self._merge_odds_features(features_df, odds_df)
        
        # 7. News and Sentiment Features (if enabled)
        if self.feature_config["include_news_features"]:
            features_df = self._add_news_features(features_df)
        
        # 8. Advanced Statistical Features
        features_df = self._calculate_advanced_stats(features_df)
        
        # Clean and prepare features
        features_df = self._prepare_features(features_df)
        
        logger.info(f"Created {features_df.shape[1]} features")
        return features_df
    
    def _calculate_enhanced_elo(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate enhanced Elo ratings with momentum and form"""
        logger.info("Calculating enhanced Elo ratings...")
        
        # Initialize Elo ratings
        elo_ratings = {team: 1500.0 for team in self._get_all_teams(df)}
        
        # Calculate Elo with momentum
        for idx, row in df.iterrows():
            home_team = row['home_team']
            away_team = row['away_team']
            
            if home_team not in elo_ratings:
                elo_ratings[home_team] = 1500.0
            if away_team not in elo_ratings:
                elo_ratings[away_team] = 1500.0
            
            # Current ratings
            home_elo = elo_ratings[home_team]
            away_elo = elo_ratings[away_team]
            
            # Expected probabilities
            home_expected = 1 / (1 + 10**((away_elo - home_elo - self.feature_config["elo_home_advantage"]) / 400))
            away_expected = 1 - home_expected
            
            # Actual outcome
            home_actual = row.get('home_win', 0.5)
            
            # Update ratings
            k_factor = self._calculate_dynamic_k_factor(row)
            home_elo += k_factor * (home_actual - home_expected)
            away_elo += k_factor * ((1 - home_actual) - away_expected)
            
            # Store ratings
            df.at[idx, 'home_elo'] = home_elo
            df.at[idx, 'away_elo'] = away_elo
            df.at[idx, 'elo_diff'] = home_elo - away_elo
            
            # Update ratings dictionary
            elo_ratings[home_team] = home_elo
            elo_ratings[away_team] = away_elo
        
        return df
    
    def _calculate_dynamic_k_factor(self, row: pd.Series) -> float:
        """Calculate dynamic K-factor based on game importance and recency"""
        base_k = self.feature_config["elo_k_factor"]
        
        # Adjust for game importance (playoffs, finals, etc.)
        if row.get('is_playoff', False):
            base_k *= 1.5
        if row.get('is_final', False):
            base_k *= 2.0
        
        # Adjust for recency (recent games get higher K-factor)
        days_ago = (datetime.now() - pd.to_datetime(row['date'])).days
        if days_ago <= 30:
            base_k *= 1.2
        elif days_ago <= 90:
            base_k *= 1.1
        
        return base_k
    
    def _calculate_rolling_stats(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate rolling statistics for teams"""
        logger.info("Calculating rolling statistics...")
        
        for window in self.feature_config["rolling_windows"]:
            # Home team rolling stats
            df[f'home_win_rate_{window}'] = df.groupby('home_team')['home_win'].rolling(window, min_periods=1).mean().reset_index(0, drop=True)
            df[f'home_avg_points_{window}'] = df.groupby('home_team')['home_points'].rolling(window, min_periods=1).mean().reset_index(0, drop=True)
            df[f'home_avg_points_against_{window}'] = df.groupby('home_team')['away_points'].rolling(window, min_periods=1).mean().reset_index(0, drop=True)
            
            # Away team rolling stats
            df[f'away_win_rate_{window}'] = df.groupby('away_team')['away_win'].rolling(window, min_periods=1).mean().reset_index(0, drop=True)
            df[f'away_avg_points_{window}'] = df.groupby('away_team')['away_points'].rolling(window, min_periods=1).mean().reset_index(0, drop=True)
            df[f'away_avg_points_against_{window}'] = df.groupby('away_team')['home_points'].rolling(window, min_periods=1).mean().reset_index(0, drop=True)
        
        return df
    
    def _calculate_h2h_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate head-to-head features"""
        logger.info("Calculating head-to-head features...")
        
        # H2H win rates
        df['h2h_home_wins'] = 0
        df['h2h_total_games'] = 0
        
        for idx, row in df.iterrows():
            home_team = row['home_team']
            away_team = row['away_team']
            
            # Look at previous H2H games
            h2h_games = df[
                ((df['home_team'] == home_team) & (df['away_team'] == away_team)) |
                ((df['home_team'] == away_team) & (df['away_team'] == home_team))
            ].iloc[:idx]
            
            if not h2h_games.empty:
                home_wins = 0
                total_games = len(h2h_games)
                
                for _, h2h_row in h2h_games.iterrows():
                    if h2h_row['home_team'] == home_team:
                        home_wins += h2h_row['home_win']
                    else:
                        home_wins += (1 - h2h_row['home_win'])
                
                df.at[idx, 'h2h_home_wins'] = home_wins
                df.at[idx, 'h2h_total_games'] = total_games
                df.at[idx, 'h2h_home_win_rate'] = home_wins / total_games if total_games > 0 else 0.5
        
        return df
    
    def _calculate_momentum_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate momentum and form features"""
        logger.info("Calculating momentum features...")
        
        # Recent form (last 5 games)
        for team_type in ['home', 'away']:
            team_col = f'{team_type}_team'
            win_col = f'{team_type}_win'
            
            df[f'{team_type}_recent_form'] = df.groupby(team_col)[win_col].rolling(5, min_periods=1).mean().reset_index(0, drop=True)
            df[f'{team_type}_form_trend'] = df.groupby(team_col)[win_col].rolling(5, min_periods=1).apply(
                lambda x: np.polyfit(range(len(x)), x, 1)[0] if len(x) > 1 else 0
            ).reset_index(0, drop=True)
        
        return df
    
    def _calculate_venue_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate venue and travel-related features"""
        logger.info("Calculating venue features...")
        
        # Home court advantage
        df['home_court_advantage'] = df.groupby('home_team')['home_win'].rolling(20, min_periods=1).mean().reset_index(0, drop=True)
        
        # Travel distance (simplified)
        df['is_long_travel'] = 0  # Placeholder for actual distance calculation
        
        # Rest days
        df['home_rest_days'] = 0
        df['away_rest_days'] = 0
        
        for team_type in ['home', 'away']:
            team_col = f'{team_type}_team'
            date_col = 'date'
            
            df[f'{team_type}_rest_days'] = df.groupby(team_col)[date_col].diff().dt.days.fillna(7)
        
        return df
    
    def _merge_odds_features(self, df: pd.DataFrame, odds_df: pd.DataFrame) -> pd.DataFrame:
        """Merge odds-based features"""
        logger.info("Merging odds features...")
        
        # Merge odds data
        merged_df = pd.merge_asof(
            df.sort_values('date'),
            odds_df.sort_values('commence_time'),
            left_on='date',
            right_on='commence_time',
            direction='nearest',
            tolerance=pd.Timedelta('1D')
        )
        
        # Calculate implied probabilities
        if 'home_odds' in merged_df.columns and 'away_odds' in merged_df.columns:
            merged_df['implied_home_prob'] = 1 / merged_df['home_odds']
            merged_df['implied_away_prob'] = 1 / merged_df['away_odds']
            merged_df['odds_implied_edge'] = merged_df['implied_home_prob'] - merged_df['implied_away_prob']
        
        return merged_df
    
    def _add_news_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add news and sentiment features (placeholder)"""
        logger.info("Adding news features...")
        
        # Placeholder for news API integration
        df['news_sentiment'] = 0.0
        df['injury_impact'] = 0.0
        df['team_changes'] = 0.0
        
        return df
    
    def _calculate_advanced_stats(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate advanced statistical features"""
        logger.info("Calculating advanced statistics...")
        
        # Pace and efficiency metrics
        df['game_pace'] = df['home_points'] + df['away_points']
        df['home_efficiency'] = df['home_points'] / df.get('home_possessions', 100)
        df['away_efficiency'] = df['away_points'] / df.get('away_possessions', 100)
        
        # Defensive metrics
        df['home_defensive_efficiency'] = df['away_points'] / df.get('home_possessions', 100)
        df['away_defensive_efficiency'] = df['home_points'] / df.get('away_possessions', 100)
        
        # Clutch performance (close games)
        df['is_close_game'] = (abs(df['home_points'] - df['away_points']) <= 5).astype(int)
        df['clutch_home_performance'] = df.groupby('home_team')['is_close_game'].rolling(10, min_periods=1).mean().reset_index(0, drop=True)
        
        return df
    
    def _prepare_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Prepare features for model training"""
        logger.info("Preparing features for model...")
        
        # Select feature columns
        feature_columns = [col for col in df.columns if col not in [
            'date', 'home_team', 'away_team', 'home_points', 'away_points', 'home_win', 'away_win',
            'commence_time', 'home_odds', 'away_odds', 'implied_home_prob', 'implied_away_prob'
        ]]
        
        # Handle missing values
        df[feature_columns] = df[feature_columns].fillna(0)
        
        # Remove infinite values
        df[feature_columns] = df[feature_columns].replace([np.inf, -np.inf], 0)
        
        # Convert to numeric and handle any remaining non-numeric values
        for col in feature_columns:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        
        # Scale features
        df[feature_columns] = self.feature_scaler.fit_transform(df[feature_columns])
        
        return df
    
    def _get_all_teams(self, df: pd.DataFrame) -> List[str]:
        """Get list of all teams"""
        home_teams = df['home_team'].unique()
        away_teams = df['away_team'].unique()
        return list(set(home_teams) | set(away_teams))
    
    def train_ensemble_model(self, features_df: pd.DataFrame, target_col: str = 'home_win') -> bool:
        """Train the ensemble model"""
        logger.info("Training ensemble model...")
        
        try:
            # Prepare features and target
            feature_columns = [col for col in features_df.columns if col not in [
                'date', 'home_team', 'away_team', 'home_points', 'away_points', 'home_win', 'away_win',
                'commence_time', 'home_odds', 'away_odds'
            ]]
            
            X = features_df[feature_columns].fillna(0)
            y = features_df[target_col]
            
            # Time series cross-validation
            tscv = TimeSeriesSplit(n_splits=5)
            
            # Train model
            self.ensemble_model.fit(X, y)
            
            # Evaluate model
            cv_scores = cross_val_score(self.ensemble_model, X, y, cv=tscv, scoring='accuracy')
            
            # Store performance metrics
            self.model_metadata = {
                'training_date': datetime.now(),
                'cv_accuracy_mean': cv_scores.mean(),
                'cv_accuracy_std': cv_scores.std(),
                'feature_importance': self._get_feature_importance(X, y),
                'n_features': len(feature_columns),
                'n_samples': len(X)
            }
            
            # Save model
            self._save_model()
            
            logger.info(f"Model trained successfully. CV Accuracy: {cv_scores.mean():.3f} ± {cv_scores.std():.3f}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to train model: {e}")
            return False
    
    def _get_feature_importance(self, X: pd.DataFrame, y: pd.Series) -> Dict[str, float]:
        """Get feature importance from ensemble model"""
        try:
            # Get feature importance from XGBoost
            xgb_importance = self.ensemble_model.named_estimators_['xgb'].feature_importances_
            feature_names = X.columns
            
            importance_dict = dict(zip(feature_names, xgb_importance))
            return dict(sorted(importance_dict.items(), key=lambda x: x[1], reverse=True)[:20])
            
        except Exception as e:
            logger.warning(f"Could not get feature importance: {e}")
            return {}
    
    def _save_model(self):
        """Save trained model and metadata"""
        try:
            # Save ensemble model
            joblib.dump(self.ensemble_model, self.models_dir / 'ensemble_model.pkl')
            
            # Save feature scaler
            joblib.dump(self.feature_scaler, self.models_dir / 'feature_scaler.pkl')
            
            # Save metadata
            joblib.dump(self.model_metadata, self.models_dir / 'model_metadata.pkl')
            
            logger.info("Model saved successfully")
            
        except Exception as e:
            logger.error(f"Failed to save model: {e}")
    
    def load_model(self) -> bool:
        """Load trained model using model trainer"""
        try:
            from model_trainer import AutomaticModelTrainer
            
            # Initialize model trainer and load best model
            trainer = AutomaticModelTrainer()
            if trainer.load_best_model():
                self.ensemble_model = trainer.ensemble_model
                self.feature_scaler = trainer.feature_scaler
                self.model_metadata = trainer.model_metadata
                
                # Load selected features from metadata
                if 'selected_features' in trainer.model_metadata:
                    self.selected_features = trainer.model_metadata['selected_features']
                    logger.info(f"Loaded {len(self.selected_features)} selected features")
                else:
                    logger.warning("No selected features found in model metadata")
                
                logger.info("Model loaded successfully from trainer")
                return True
            else:
                logger.warning("Failed to load model from trainer")
                return False
                
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            return False
    
    def predict_with_bayesian_inference(self, features: pd.Series, base_probability: float) -> float:
        """Refine prediction using Bayesian inference"""
        if not self.bayesian_enabled:
            return base_probability
        
        try:
            # Simple Bayesian update using prior knowledge
            prior_prob = 0.5  # Neutral prior
            prior_strength = self.prior_strength
            
            # Combine prior with model prediction
            posterior_prob = (prior_strength * prior_prob + (1 - prior_strength) * base_probability)
            
            return posterior_prob
            
        except Exception as e:
            logger.warning(f"Bayesian inference failed: {e}")
            return base_probability
    
    def calculate_dynamic_kelly_stake(self, probability: float, odds: float, user_risk_profile: str = 'moderate') -> float:
        """Calculate dynamic Kelly stake based on user risk profile"""
        if odds <= 1.0:
            return 0.0
        
        # Calculate basic Kelly
        implied_prob = 1.0 / odds
        edge = probability - implied_prob
        
        if edge <= 0:
            return 0.0
        
        kelly_stake = edge / (odds - 1.0)
        
        # Adjust based on risk profile
        risk_multipliers = {
            'conservative': 0.1,
            'moderate': 0.25,
            'aggressive': 0.5
        }
        
        adjusted_stake = kelly_stake * risk_multipliers.get(user_risk_profile, 0.25)
        
        # Apply limits
        max_stake = self.kelly_config["max_stake"]
        return min(adjusted_stake, max_stake)
    
    def fetch_odds_with_fallback(self) -> pd.DataFrame:
        """Fetch odds from TheOddsAPI with fallback"""
        logger.info("Fetching odds from TheOddsAPI...")
        
        try:
            # Primary API call
            odds_df = self._fetch_odds_primary()
            if not odds_df.empty:
                return odds_df
            
            # Fallback API call
            if self.fallback_odds_api:
                logger.info("Using fallback odds API...")
                return self._fetch_odds_fallback()
            
            return pd.DataFrame()
            
        except Exception as e:
            logger.error(f"Failed to fetch odds: {e}")
            return pd.DataFrame()
    
    def _fetch_odds_primary(self) -> pd.DataFrame:
        """Fetch odds from TheOddsAPI"""
        url = "https://api.the-odds-api.com/v4/sports/basketball_wnba/odds"
        params = {
            "apiKey": self.odds_api_key,
            "regions": "us",
            "markets": "h2h,spreads,totals",
            "oddsFormat": "decimal",
            "dateFormat": "iso"
        }
        
        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            return self._process_odds_data(data)
            
        except Exception as e:
            logger.error(f"Primary odds API failed: {e}")
            return pd.DataFrame()
    
    def _fetch_odds_fallback(self) -> pd.DataFrame:
        """Fetch odds from fallback API"""
        # Placeholder for fallback API implementation
        logger.info("Fallback API not implemented yet")
        return pd.DataFrame()
    
    def _process_odds_data(self, data: List[Dict]) -> pd.DataFrame:
        """Process raw odds data"""
        odds_data = []
        
        for event in data:
            try:
                home_team = event.get("home_team", "")
                away_team = event.get("away_team", "")
                commence_time = event.get("commence_time", "")
                
                # Extract odds from all bookmakers
                home_odds = []
                away_odds = []
                spreads = []
                totals = []
                
                for bookmaker in event.get("bookmakers", []):
                    for market in bookmaker.get("markets", []):
                        if market.get("key") == "h2h":
                            outcomes = {o.get("name"): float(o.get("price")) for o in market.get("outcomes", [])}
                            if home_team in outcomes and away_team in outcomes:
                                home_odds.append(outcomes[home_team])
                                away_odds.append(outcomes[away_team])
                        
                        elif market.get("key") == "spreads":
                            for outcome in market.get("outcomes", []):
                                if outcome.get("name") == home_team:
                                    spreads.append(float(outcome.get("point", 0)))
                        
                        elif market.get("key") == "totals":
                            for outcome in market.get("outcomes", []):
                                if outcome.get("name") == "Over":
                                    totals.append(float(outcome.get("point", 0)))
                
                if home_odds and away_odds:
                    odds_data.append({
                        "commence_time": commence_time,
                        "home_team": home_team,
                        "away_team": away_team,
                        "home_odds": np.mean(home_odds),
                        "away_odds": np.mean(away_odds),
                        "home_odds_std": np.std(home_odds) if len(home_odds) > 1 else 0,
                        "away_odds_std": np.std(away_odds) if len(away_odds) > 1 else 0,
                        "spread": np.mean(spreads) if spreads else None,
                        "total": np.mean(totals) if totals else None,
                        "num_bookmakers": len(set([b.get("key") for b in event.get("bookmakers", [])]))
                    })
            
            except Exception as e:
                logger.debug(f"Failed to process odds event: {e}")
                continue
        
        return pd.DataFrame(odds_data)
    
    def generate_predictions(self, features_df: pd.DataFrame, odds_df: pd.DataFrame) -> pd.DataFrame:
        """Generate comprehensive predictions"""
        logger.info("Generating predictions...")
        
        if self.ensemble_model is None:
            logger.error("Model not trained or loaded")
            return pd.DataFrame()
        
        try:
            # Prepare features
            feature_columns = [col for col in features_df.columns if col not in [
                'date', 'home_team', 'away_team', 'home_points', 'away_points', 'home_win', 'away_win'
            ]]
            
            X = features_df[feature_columns].fillna(0)
            
            # Get base predictions
            base_probabilities = self.ensemble_model.predict_proba(X)[:, 1]
            
            # Apply Bayesian inference
            refined_probabilities = [
                self.predict_with_bayesian_inference(features, prob)
                for features, prob in zip(X.iterrows(), base_probabilities)
            ]
            
            # Create predictions DataFrame
            predictions = []
            
            for idx, (_, row) in enumerate(features_df.iterrows()):
                home_prob = refined_probabilities[idx]
                away_prob = 1 - home_prob
                
                # Find corresponding odds
                odds_row = odds_df[
                    (odds_df['home_team'] == row['home_team']) &
                    (odds_df['away_team'] == row['away_team'])
                ]
                
                if not odds_row.empty:
                    odds = odds_row.iloc[0]
                    
                    # Calculate Kelly stakes for different risk profiles
                    home_kelly_conservative = self.calculate_dynamic_kelly_stake(home_prob, odds['home_odds'], 'conservative')
                    home_kelly_moderate = self.calculate_dynamic_kelly_stake(home_prob, odds['home_odds'], 'moderate')
                    home_kelly_aggressive = self.calculate_dynamic_kelly_stake(home_prob, odds['home_odds'], 'aggressive')
                    
                    away_kelly_conservative = self.calculate_dynamic_kelly_stake(away_prob, odds['away_odds'], 'conservative')
                    away_kelly_moderate = self.calculate_dynamic_kelly_stake(away_prob, odds['away_odds'], 'moderate')
                    away_kelly_aggressive = self.calculate_dynamic_kelly_stake(away_prob, odds['away_odds'], 'aggressive')
                    
                    predictions.append({
                        'date': row['date'],
                        'home_team': row['home_team'],
                        'away_team': row['away_team'],
                        'home_probability': home_prob,
                        'away_probability': away_prob,
                        'home_odds': odds['home_odds'],
                        'away_odds': odds['away_odds'],
                        'home_edge': home_prob - (1 / odds['home_odds']),
                        'away_edge': away_prob - (1 / odds['away_odds']),
                        'home_kelly_conservative': home_kelly_conservative,
                        'home_kelly_moderate': home_kelly_moderate,
                        'home_kelly_aggressive': home_kelly_aggressive,
                        'away_kelly_conservative': away_kelly_conservative,
                        'away_kelly_moderate': away_kelly_moderate,
                        'away_kelly_aggressive': away_kelly_aggressive,
                        'spread': odds.get('spread'),
                        'total': odds.get('total'),
                        'num_bookmakers': odds['num_bookmakers']
                    })
            
            predictions_df = pd.DataFrame(predictions)
            
            # Sort by best edge
            predictions_df['best_edge'] = predictions_df[['home_edge', 'away_edge']].max(axis=1)
            predictions_df = predictions_df.sort_values('best_edge', ascending=False)
            
            logger.info(f"Generated {len(predictions_df)} predictions")
            return predictions_df
            
        except Exception as e:
            logger.error(f"Failed to generate predictions: {e}")
            return pd.DataFrame()
    
    def update_model_performance(self, actual_results: pd.DataFrame) -> None:
        """Update model performance metrics"""
        logger.info("Updating model performance...")
        
        try:
            # Calculate accuracy metrics
            accuracy = accuracy_score(actual_results['actual'], actual_results['predicted'])
            log_loss_score = log_loss(actual_results['actual'], actual_results['probabilities'])
            
            # Store performance
            performance_record = {
                'date': datetime.now(),
                'accuracy': accuracy,
                'log_loss': log_loss_score,
                'n_predictions': len(actual_results)
            }
            
            self.performance_history.append(performance_record)
            
            # Check if retraining is needed
            if self._should_retrain():
                logger.info("Performance threshold reached, initiating retraining...")
                # Trigger retraining logic here
            
            logger.info(f"Performance updated - Accuracy: {accuracy:.3f}, Log Loss: {log_loss_score:.3f}")
            
        except Exception as e:
            logger.error(f"Failed to update performance: {e}")
    
    def _should_retrain(self) -> bool:
        """Determine if model should be retrained"""
        if len(self.performance_history) < 10:
            return False
        
        # Check if accuracy has dropped significantly
        recent_accuracy = np.mean([p['accuracy'] for p in self.performance_history[-5:]])
        baseline_accuracy = np.mean([p['accuracy'] for p in self.performance_history[:5]])
        
        accuracy_drop = baseline_accuracy - recent_accuracy
        
        return accuracy_drop > 0.05  # 5% drop threshold
    
    def auto_retrain(self, new_data: pd.DataFrame) -> bool:
        """Automatically retrain model with new data"""
        logger.info("Starting automatic retraining...")
        
        try:
            # Create features from new data
            features_df = self.create_advanced_features(new_data)
            
            # Retrain model
            success = self.train_ensemble_model(features_df)
            
            if success:
                self.last_retrain_date = datetime.now()
                logger.info("Auto-retraining completed successfully")
            
            return success
            
        except Exception as e:
            logger.error(f"Auto-retraining failed: {e}")
            return False
    
    def generate_prediction(self, match_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate prediction for a specific match"""
        try:
            home_team = match_data.get('home_team')
            away_team = match_data.get('away_team')
            
            if not home_team or not away_team:
                return {
                    'error': 'Missing team information',
                    'predicted_winner': None,
                    'probability': None,
                    'confidence': 'Low'
                }
            
            # Create basic features for this match
            features = self._create_basic_match_features(match_data)
            
            if not features:
                return {
                    'error': 'Failed to create features',
                    'predicted_winner': None,
                    'probability': None,
                    'confidence': 'Low'
                }
            
            # Make prediction using the model
            if self.ensemble_model and hasattr(self.ensemble_model, 'predict_proba'):
                try:
                    # DEBUG: print features and scaler info
                    print(f"DEBUG: features length = {len(features)}, features = {features}")
                    print(f"DEBUG: scaler expects = {self.feature_scaler.n_features_in_}")
                    # Scale features
                    features_scaled = self.feature_scaler.transform([features])
                    
                    # Get prediction probabilities
                    probabilities = self.ensemble_model.predict_proba(features_scaled)[0]
                    
                    # Determine winner
                    if probabilities[1] > probabilities[0]:  # Away team wins
                        predicted_winner = away_team
                        probability = probabilities[1]
                    else:  # Home team wins
                        predicted_winner = home_team
                        probability = probabilities[0]
                    
                    confidence = self._calculate_prediction_confidence(features)
                    
                    return {
                        'predicted_winner': predicted_winner,
                        'probability': float(probability),
                        'confidence': confidence,
                        'home_team_probability': float(probabilities[0]),
                        'away_team_probability': float(probabilities[1])
                    }
                    
                except Exception as e:
                    logger.error(f"Model prediction failed: {e}")
                    return self._generate_fallback_prediction(home_team, away_team)
            else:
                # Fallback to basic prediction if model not available
                return self._generate_fallback_prediction(home_team, away_team)
                
        except Exception as e:
            logger.error(f"Prediction generation failed: {e}")
            return {
                'error': str(e),
                'predicted_winner': None,
                'probability': None,
                'confidence': 'Low'
            }
    
    def _create_basic_match_features(self, match_data: Dict[str, Any]) -> Optional[List[float]]:
        """Create basic features for a match when detailed stats are unavailable"""
        try:
            home_team = match_data.get('home_team')
            away_team = match_data.get('away_team')
            
            # Get the selected features from the model metadata
            selected_features = getattr(self, 'selected_features', None)
            if not selected_features:
                # Fallback: create 50 features if we don't have selected features
                return [0.5] * 50
            
            # Create features that match the selected feature names
            features = []
            
            for feature_name in selected_features:
                # Set default values based on feature type
                if 'win_rate' in feature_name:
                    if 'away' in feature_name:
                        features.append(0.4)  # Away team typically has lower win rate
                    else:
                        features.append(0.6)  # Home team typically has higher win rate
                elif 'pts_scored' in feature_name:
                    if 'away' in feature_name:
                        features.append(0.45)  # Away team typically scores less
                    else:
                        features.append(0.55)  # Home team typically scores more
                elif 'pts_allowed' in feature_name:
                    if 'away' in feature_name:
                        features.append(0.55)  # Away team typically allows more points
                    else:
                        features.append(0.45)  # Home team typically allows fewer points
                elif 'diff' in feature_name:
                    features.append(0.1)  # Small positive differential
                elif 'total_pts' in feature_name:
                    features.append(0.5)  # Neutral total points
                elif 'elo' in feature_name:
                    if 'home' in feature_name:
                        features.append(0.6)  # Home team advantage
                    else:
                        features.append(0.4)  # Away team disadvantage
                elif 'month' in feature_name:
                    features.append(0.5)  # Mid-season
                else:
                    features.append(0.5)  # Default neutral value
            
            return features
            
        except Exception as e:
            logger.error(f"Failed to create basic match features: {e}")
            return None
    
    def _calculate_prediction_confidence(self, features: List[float]) -> str:
        """Calculate confidence level for prediction based on feature quality"""
        try:
            # Simple confidence calculation based on feature values
            # Higher confidence for more extreme values (further from 0.5)
            avg_deviation = sum(abs(f - 0.5) for f in features) / len(features)
            
            if avg_deviation > 0.2:
                return "High"
            elif avg_deviation > 0.1:
                return "Medium"
            else:
                return "Low"
                
        except Exception as e:
            logger.warning(f"Failed to calculate confidence: {e}")
            return "Low"
    
    def _generate_fallback_prediction(self, home_team: str, away_team: str) -> Dict[str, Any]:
        """Generate a fallback prediction when the model is unavailable"""
        # Simple random prediction for demonstration
        import random
        
        # Simulate a prediction
        home_prob = random.uniform(0.4, 0.6)
        away_prob = 1 - home_prob
        
        if home_prob > away_prob:
            predicted_winner = home_team
            probability = home_prob
        else:
            predicted_winner = away_team
            probability = away_prob
        
        return {
            'predicted_winner': predicted_winner,
            'probability': round(probability, 3),
            'confidence': 'Low',
            'home_team_probability': round(home_prob, 3),
            'away_team_probability': round(away_prob, 3),
            'note': 'Fallback prediction - model not available'
        }

def main():
    """Main function for testing"""
    # Configuration
    config = {
        "ODDS_API_KEY": "26aba56f074d2364a9bc74a58d403e03",
        "BAYESIAN_ENABLED": True,
        "KELLY_FRACTION": 0.25,
        "MAX_KELLY_STAKE": 0.1,
        "MIN_EDGE": 0.05,
        "ELO_K_FACTOR": 20.0,
        "ELO_HOME_ADVANTAGE": 60.0,
        "ROLLING_WINDOWS": [1, 3, 5, 10, 20],
        "INCLUDE_NEWS_FEATURES": False
    }
    
    # Initialize predictor
    predictor = ModernWNBAPredictor(config)
    
    print("🚀 Modern AI-Driven WNBA Prediction System Initialized!")
    print(f"📁 Models directory: {predictor.models_dir}")
    print(f"🧠 Bayesian inference: {'Enabled' if predictor.bayesian_enabled else 'Disabled'}")
    print(f"💰 Kelly configuration: {predictor.kelly_config}")
    
    # Try to load existing model
    if predictor.load_model():
        print("✅ Model loaded successfully")
        if predictor.model_metadata:
            print(f"📊 Last training: {predictor.model_metadata.get('training_date', 'Unknown')}")
            print(f"🎯 CV Accuracy: {predictor.model_metadata.get('cv_accuracy_mean', 0):.3f}")
    else:
        print("⚠️  No existing model found. Training required.")

if __name__ == "__main__":
    main()
