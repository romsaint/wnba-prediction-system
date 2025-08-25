#!/usr/bin/env python3
"""
NBA ML Training Pipeline
Advanced machine learning pipeline with XGBoost, LightGBM, and automated optimization
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
from typing import Dict, List, Optional, Any, Tuple, Union
from pathlib import Path
import json
import pickle
import joblib

# ML libraries
from sklearn.model_selection import TimeSeriesSplit, StratifiedKFold, cross_val_score
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.feature_selection import SelectKBest, f_classif, RFE
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, classification_report
from sklearn.calibration import CalibratedClassifierCV

# Advanced ML libraries
import xgboost as xgb
import lightgbm as lgb
import optuna

logger = logging.getLogger(__name__)

class NBAMLTrainer:
    """
    Advanced NBA ML training pipeline with automated optimization
    """
    
    def __init__(self, 
                 data_fetcher=None,
                 feature_engineer=None,
                 models_dir: str = "models/nba",
                 cache_dir: str = "data/cache/ml"):
        
        self.data_fetcher = data_fetcher
        self.feature_engineer = feature_engineer
        self.models_dir = Path(models_dir)
        self.cache_dir = Path(cache_dir)
        
        # Create directories
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Model components
        self.winner_classifier = None
        self.totals_classifier = None
        self.feature_scaler = None
        self.feature_selector = None
        self.selected_features = None
        self.label_encoders = {}
        
        # Training configuration
        self.n_trials = 100  # Optuna trials
        self.cv_folds = 5
        self.test_size = 0.2
        
        # Model metadata
        self.model_metadata = {
            'training_date': None,
            'feature_count': 0,
            'cv_scores': {},
            'best_params': {},
            'feature_importance': {},
            'model_performance': {}
        }
        
        logger.info("NBA ML Trainer initialized")
    
    def prepare_training_data(self, 
                             start_date: datetime,
                             end_date: datetime,
                             season: int = None) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Prepare comprehensive training data for NBA prediction models
        
        Args:
            start_date: Start date for training data
            end_date: End date for training data
            season: NBA season year
            
        Returns:
            Tuple of (features_df, targets_df)
        """
        try:
            logger.info(f"Preparing training data from {start_date.date()} to {end_date.date()}")
            
            # Get NBA schedule for the date range
            schedule = self.data_fetcher.get_schedule_for_date_range(start_date, end_date)
            
            if schedule.empty:
                logger.warning("No games found in schedule for training data")
                return pd.DataFrame(), pd.DataFrame()
            
            # Filter completed games only
            completed_games = schedule[schedule['status'] == 'finished']
            
            if completed_games.empty:
                logger.warning("No completed games found for training")
                return pd.DataFrame(), pd.DataFrame()
            
            logger.info(f"Found {len(completed_games)} completed games for training")
            
            # Create features and targets
            features_list = []
            targets_list = []
            
            for _, game in completed_games.iterrows():
                try:
                    # Create features for this game
                    features = self.feature_engineer.create_match_features(
                        game['home_team'], 
                        game['visitor_team'], 
                        game['date'],
                        season
                    )
                    
                    if features:
                        # Create targets
                        home_win = 1 if game['home_score'] > game['visitor_score'] else 0
                        total_points = game['total_points']
                        over_161_5 = 1 if total_points > 161.5 else 0
                        
                        features_list.append(features)
                        targets_list.append({
                            'home_win': home_win,
                            'total_points': total_points,
                            'over_161_5': over_161_5,
                            'game_id': game.get('id', f"game_{game['date']}_{game['home_team']}")
                        })
                
                except Exception as e:
                    logger.warning(f"Failed to create features for game {game.get('id', 'unknown')}: {e}")
                    continue
            
            if not features_list:
                logger.error("No features created for training data")
                return pd.DataFrame(), pd.DataFrame()
            
            # Convert to DataFrames
            features_df = pd.DataFrame(features_list)
            targets_df = pd.DataFrame(targets_list)
            
            # Handle missing values
            features_df = features_df.fillna(0)
            
            # Ensure all features are numeric
            for col in features_df.columns:
                if features_df[col].dtype == 'object':
                    features_df[col] = pd.to_numeric(features_df[col], errors='coerce').fillna(0)
            
            logger.info(f"Prepared training data: {features_df.shape[0]} samples, {features_df.shape[1]} features")
            
            return features_df, targets_df
            
        except Exception as e:
            logger.error(f"Failed to prepare training data: {e}")
            return pd.DataFrame(), pd.DataFrame()
    
    def train_winner_classifier(self, 
                               features_df: pd.DataFrame, 
                               targets_df: pd.DataFrame,
                               optimize: bool = True) -> bool:
        """
        Train the match winner classification model
        
        Args:
            features_df: Feature DataFrame
            targets_df: Target DataFrame
            optimize: Whether to use Optuna for hyperparameter optimization
            
        Returns:
            True if training successful, False otherwise
        """
        try:
            logger.info("Training winner classifier...")
            
            X = features_df.values
            y = targets_df['home_win'].values
            
            # Feature selection
            self.feature_selector = SelectKBest(score_func=f_classif, k=min(50, X.shape[1]))
            X_selected = self.feature_selector.fit_transform(X, y)
            self.selected_features = features_df.columns[self.feature_selector.get_support()].tolist()
            
            logger.info(f"Selected {len(self.selected_features)} features for winner classification")
            
            # Feature scaling
            self.feature_scaler = StandardScaler()
            X_scaled = self.feature_scaler.fit_transform(X_selected)
            
            if optimize:
                # Use Optuna for hyperparameter optimization
                best_params = self._optimize_winner_classifier(X_scaled, y)
            else:
                # Use default parameters
                best_params = self._get_default_winner_params()
            
            # Train final model with best parameters
            self.winner_classifier = self._create_winner_classifier(best_params)
            self.winner_classifier.fit(X_scaled, y)
            
            # Cross-validation
            cv_scores = cross_val_score(self.winner_classifier, X_scaled, y, cv=self.cv_folds, scoring='accuracy')
            
            # Update metadata
            self.model_metadata.update({
                'training_date': datetime.now().isoformat(),
                'feature_count': len(self.selected_features),
                'cv_scores': {
                    'winner_classifier': {
                        'mean': cv_scores.mean(),
                        'std': cv_scores.std(),
                        'scores': cv_scores.tolist()
                    }
                },
                'best_params': {
                    'winner_classifier': best_params
                },
                'feature_importance': self._get_feature_importance()
            })
            
            # Save model
            self._save_winner_classifier()
            
            logger.info(f"Winner classifier trained successfully. CV Accuracy: {cv_scores.mean():.4f} (+/- {cv_scores.std() * 2:.4f})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to train winner classifier: {e}")
            return False
    
    def train_totals_classifier(self, 
                               features_df: pd.DataFrame, 
                               targets_df: pd.DataFrame,
                               optimize: bool = True) -> bool:
        """
        Train the over/under 161.5 totals classification model
        
        Args:
            features_df: Feature DataFrame
            targets_df: Target DataFrame
            optimize: Whether to use Optuna for hyperparameter optimization
            
        Returns:
            True if training successful, False otherwise
        """
        try:
            logger.info("Training totals classifier...")
            
            X = features_df.values
            y = targets_df['over_161_5'].values
            
            # Use same feature selection and scaling as winner classifier
            if self.feature_selector is None:
                logger.error("Winner classifier must be trained first for feature selection")
                return False
            
            X_selected = self.feature_selector.transform(X)
            X_scaled = self.feature_scaler.transform(X_selected)
            
            if optimize:
                # Use Optuna for hyperparameter optimization
                best_params = self._optimize_totals_classifier(X_scaled, y)
            else:
                # Use default parameters
                best_params = self._get_default_totals_params()
            
            # Train final model with best parameters
            self.totals_classifier = self._create_totals_classifier(best_params)
            self.totals_classifier.fit(X_scaled, y)
            
            # Cross-validation
            cv_scores = cross_val_score(self.totals_classifier, X_scaled, y, cv=self.cv_folds, scoring='accuracy')
            
            # Update metadata
            if 'cv_scores' not in self.model_metadata:
                self.model_metadata['cv_scores'] = {}
            
            self.model_metadata['cv_scores']['totals_classifier'] = {
                'mean': cv_scores.mean(),
                'std': cv_scores.std(),
                'scores': cv_scores.tolist()
            }
            
            if 'best_params' not in self.model_metadata:
                self.model_metadata['best_params'] = {}
            
            self.model_metadata['best_params']['totals_classifier'] = best_params
            
            # Save model
            self._save_totals_classifier()
            
            logger.info(f"Totals classifier trained successfully. CV Accuracy: {cv_scores.mean():.4f} (+/- {cv_scores.std() * 2:.4f})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to train totals classifier: {e}")
            return False
    
    def _optimize_winner_classifier(self, X: np.ndarray, y: np.ndarray) -> Dict[str, Any]:
        """Optimize winner classifier hyperparameters using Optuna"""
        
        def objective(trial):
            # XGBoost parameters
            xgb_params = {
                'n_estimators': trial.suggest_int('n_estimators', 100, 1000),
                'max_depth': trial.suggest_int('max_depth', 3, 10),
                'learning_rate': trial.suggest_float('learning_rate', 0.01, 0.3),
                'subsample': trial.suggest_float('subsample', 0.6, 1.0),
                'colsample_bytree': trial.suggest_float('colsample_bytree', 0.6, 1.0),
                'reg_alpha': trial.suggest_float('reg_alpha', 0, 10),
                'reg_lambda': trial.suggest_float('reg_lambda', 0, 10),
                'random_state': 42
            }
            
            # LightGBM parameters
            lgb_params = {
                'n_estimators': trial.suggest_int('lgb_n_estimators', 100, 1000),
                'max_depth': trial.suggest_int('lgb_max_depth', 3, 10),
                'learning_rate': trial.suggest_float('lgb_learning_rate', 0.01, 0.3),
                'subsample': trial.suggest_float('lgb_subsample', 0.6, 1.0),
                'colsample_bytree': trial.suggest_float('lgb_colsample_bytree', 0.6, 1.0),
                'reg_alpha': trial.suggest_float('lgb_reg_alpha', 0, 10),
                'reg_lambda': trial.suggest_float('lgb_reg_lambda', 0, 10),
                'random_state': 42
            }
            
            # Create ensemble
            xgb_model = xgb.XGBClassifier(**xgb_params)
            lgb_model = lgb.LGBMClassifier(**lgb_params)
            
            ensemble = VotingClassifier(
                estimators=[('xgb', xgb_model), ('lgb', lgb_model)],
                voting='soft'
            )
            
            # Cross-validation
            scores = cross_val_score(ensemble, X, y, cv=3, scoring='accuracy')
            return scores.mean()
        
        # Run optimization
        study = optuna.create_study(direction='maximize')
        study.optimize(objective, n_trials=self.n_trials)
        
        logger.info(f"Winner classifier optimization completed. Best CV score: {study.best_value:.4f}")
        return study.best_params
    
    def _optimize_totals_classifier(self, X: np.ndarray, y: np.ndarray) -> Dict[str, Any]:
        """Optimize totals classifier hyperparameters using Optuna"""
        
        def objective(trial):
            # XGBoost parameters
            xgb_params = {
                'n_estimators': trial.suggest_int('n_estimators', 100, 1000),
                'max_depth': trial.suggest_int('max_depth', 3, 10),
                'learning_rate': trial.suggest_float('learning_rate', 0.01, 0.3),
                'subsample': trial.suggest_float('subsample', 0.6, 1.0),
                'colsample_bytree': trial.suggest_float('colsample_bytree', 0.6, 1.0),
                'reg_alpha': trial.suggest_float('reg_alpha', 0, 10),
                'reg_lambda': trial.suggest_float('reg_lambda', 0, 10),
                'random_state': 42
            }
            
            # LightGBM parameters
            lgb_params = {
                'n_estimators': trial.suggest_int('lgb_n_estimators', 100, 1000),
                'max_depth': trial.suggest_int('lgb_max_depth', 3, 10),
                'learning_rate': trial.suggest_float('lgb_learning_rate', 0.01, 0.3),
                'subsample': trial.suggest_float('lgb_subsample', 0.6, 1.0),
                'colsample_bytree': trial.suggest_float('lgb_colsample_bytree', 0.6, 1.0),
                'reg_alpha': trial.suggest_float('lgb_reg_alpha', 0, 10),
                'reg_lambda': trial.suggest_float('lgb_reg_lambda', 0, 10),
                'random_state': 42
            }
            
            # Create ensemble
            xgb_model = xgb.XGBClassifier(**xgb_params)
            lgb_model = lgb.LGBMClassifier(**lgb_params)
            
            ensemble = VotingClassifier(
                estimators=[('xgb', xgb_model), ('lgb', lgb_model)],
                voting='soft'
            )
            
            # Cross-validation
            scores = cross_val_score(ensemble, X, y, cv=3, scoring='accuracy')
            return scores.mean()
        
        # Run optimization
        study = optuna.create_study(direction='maximize')
        study.optimize(objective, n_trials=self.n_trials)
        
        logger.info(f"Totals classifier optimization completed. Best CV score: {study.best_value:.4f}")
        return study.best_params
    
    def _create_winner_classifier(self, params: Dict[str, Any]) -> VotingClassifier:
        """Create winner classifier with specified parameters"""
        
        # Extract XGBoost and LightGBM parameters
        xgb_params = {k: v for k, v in params.items() if not k.startswith('lgb_')}
        lgb_params = {k.replace('lgb_', ''): v for k, v in params.items() if k.startswith('lgb_')}
        
        # Create base models
        xgb_model = xgb.XGBClassifier(**xgb_params)
        lgb_model = lgb.LGBMClassifier(**lgb_params)
        
        # Create ensemble
        ensemble = VotingClassifier(
            estimators=[('xgb', xgb_model), ('lgb', lgb_model)],
            voting='soft'
        )
        
        return ensemble
    
    def _create_totals_classifier(self, params: Dict[str, Any]) -> VotingClassifier:
        """Create totals classifier with specified parameters"""
        
        # Extract XGBoost and LightGBM parameters
        xgb_params = {k: v for k, v in params.items() if not k.startswith('lgb_')}
        lgb_params = {k.replace('lgb_', ''): v for k, v in params.items() if k.startswith('lgb_')}
        
        # Create base models
        xgb_model = xgb.XGBClassifier(**xgb_params)
        lgb_model = lgb.LGBMClassifier(**lgb_params)
        
        # Create ensemble
        ensemble = VotingClassifier(
            estimators=[('xgb', xgb_model), ('lgb', lgb_model)],
            voting='soft'
        )
        
        return ensemble
    
    def _get_default_winner_params(self) -> Dict[str, Any]:
        """Get default parameters for winner classifier"""
        return {
            'n_estimators': 500,
            'max_depth': 6,
            'learning_rate': 0.1,
            'subsample': 0.8,
            'colsample_bytree': 0.8,
            'reg_alpha': 1.0,
            'reg_lambda': 1.0,
            'lgb_n_estimators': 500,
            'lgb_max_depth': 6,
            'lgb_learning_rate': 0.1,
            'lgb_subsample': 0.8,
            'lgb_colsample_bytree': 0.8,
            'lgb_reg_alpha': 1.0,
            'lgb_reg_lambda': 1.0
        }
    
    def _get_default_totals_params(self) -> Dict[str, Any]:
        """Get default parameters for totals classifier"""
        return self._get_default_winner_params()
    
    def _get_feature_importance(self) -> Dict[str, float]:
        """Get feature importance from trained models"""
        importance = {}
        
        try:
            if self.winner_classifier:
                # Get feature importance from XGBoost model
                for name, model in self.winner_classifier.named_estimators_.items():
                    if hasattr(model, 'feature_importances_'):
                        for i, feature in enumerate(self.selected_features):
                            importance[f'{name}_{feature}'] = float(model.feature_importances_[i])
            
            # Sort by importance
            importance = dict(sorted(importance.items(), key=lambda x: x[1], reverse=True))
            
        except Exception as e:
            logger.error(f"Failed to get feature importance: {e}")
        
        return importance
    
    def _save_winner_classifier(self):
        """Save winner classifier and related components"""
        try:
            # Save model
            model_path = self.models_dir / "winner_classifier.pkl"
            with open(model_path, 'wb') as f:
                pickle.dump(self.winner_classifier, f)
            
            # Save scaler
            scaler_path = self.models_dir / "feature_scaler.pkl"
            with open(scaler_path, 'wb') as f:
                pickle.dump(self.feature_scaler, f)
            
            # Save feature selector
            selector_path = self.models_dir / "feature_selector.pkl"
            with open(selector_path, 'wb') as f:
                pickle.dump(self.feature_selector, f)
            
            # Save selected features
            features_path = self.models_dir / "selected_features.json"
            with open(features_path, 'w') as f:
                json.dump(self.selected_features, f)
            
            # Save metadata
            metadata_path = self.models_dir / "model_metadata.json"
            with open(metadata_path, 'w') as f:
                json.dump(self.model_metadata, f, indent=2)
            
            logger.info("Winner classifier saved successfully")
            
        except Exception as e:
            logger.error(f"Failed to save winner classifier: {e}")
    
    def _save_totals_classifier(self):
        """Save totals classifier"""
        try:
            model_path = self.models_dir / "totals_classifier.pkl"
            with open(model_path, 'wb') as f:
                pickle.dump(self.totals_classifier, f)
            
            logger.info("Totals classifier saved successfully")
            
        except Exception as e:
            logger.error(f"Failed to save totals classifier: {e}")
    
    def load_models(self) -> bool:
        """Load trained models from disk"""
        try:
            # Load winner classifier
            winner_path = self.models_dir / "winner_classifier.pkl"
            if winner_path.exists():
                with open(winner_path, 'rb') as f:
                    self.winner_classifier = pickle.load(f)
                logger.info("Winner classifier loaded successfully")
            else:
                logger.warning("Winner classifier not found")
                return False
            
            # Load scaler
            scaler_path = self.models_dir / "feature_scaler.pkl"
            if scaler_path.exists():
                with open(scaler_path, 'rb') as f:
                    self.feature_scaler = pickle.load(f)
                logger.info("Feature scaler loaded successfully")
            else:
                logger.warning("Feature scaler not found")
                return False
            
            # Load feature selector
            selector_path = self.models_dir / "feature_selector.pkl"
            if selector_path.exists():
                with open(selector_path, 'rb') as f:
                    self.feature_selector = pickle.load(f)
                logger.info("Feature selector loaded successfully")
            else:
                logger.warning("Feature selector not found")
                return False
            
            # Load selected features
            features_path = self.models_dir / "selected_features.json"
            if features_path.exists():
                with open(features_path, 'r') as f:
                    self.selected_features = json.load(f)
                logger.info("Selected features loaded successfully")
            else:
                logger.warning("Selected features not found")
                return False
            
            # Load totals classifier
            totals_path = self.models_dir / "totals_classifier.pkl"
            if totals_path.exists():
                with open(totals_path, 'rb') as f:
                    self.totals_classifier = pickle.load(f)
                logger.info("Totals classifier loaded successfully")
            else:
                logger.warning("Totals classifier not found")
            
            # Load metadata
            metadata_path = self.models_dir / "model_metadata.json"
            if metadata_path.exists():
                with open(metadata_path, 'r') as f:
                    self.model_metadata = json.load(f)
                logger.info("Model metadata loaded successfully")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to load models: {e}")
            return False
    
    def predict_match(self, features: Dict[str, float]) -> Dict[str, Any]:
        """
        Make predictions for a single match
        
        Args:
            features: Dictionary of feature values
            
        Returns:
            Dictionary with predictions and probabilities
        """
        try:
            if self.winner_classifier is None or self.feature_scaler is None:
                logger.error("Models not loaded. Please train or load models first.")
                return {}
            
            # Convert features to DataFrame
            features_df = pd.DataFrame([features])
            
            # Select and scale features
            X_selected = self.feature_selector.transform(features_df[self.selected_features])
            X_scaled = self.feature_scaler.transform(X_selected)
            
            # Make predictions
            winner_proba = self.winner_classifier.predict_proba(X_scaled)[0]
            home_win_prob = winner_proba[1]  # Probability of home team winning
            
            totals_proba = None
            over_161_5_prob = None
            if self.totals_classifier is not None:
                totals_proba = self.totals_classifier.predict_proba(X_scaled)[0]
                over_161_5_prob = totals_proba[1]  # Probability of over 161.5
            
            # Create prediction result
            prediction = {
                'home_win_probability': float(home_win_prob),
                'away_win_probability': float(winner_proba[0]),
                'predicted_winner': 'home' if home_win_prob > 0.5 else 'away',
                'confidence': abs(home_win_prob - 0.5) * 2,  # 0-1 confidence scale
                'over_161_5_probability': float(over_161_5_prob) if over_161_5_prob is not None else 0.5,
                'under_161_5_probability': float(1 - over_161_5_prob) if over_161_5_prob is not None else 0.5,
                'predicted_total_direction': 'over' if over_161_5_prob and over_161_5_prob > 0.5 else 'under'
            }
            
            return prediction
            
        except Exception as e:
            logger.error(f"Failed to make prediction: {e}")
            return {}
    
    def get_model_performance(self) -> Dict[str, Any]:
        """Get model performance metrics"""
        return self.model_metadata.get('cv_scores', {})
    
    def get_feature_importance(self) -> Dict[str, float]:
        """Get feature importance rankings"""
        return self.model_metadata.get('feature_importance', {})

if __name__ == "__main__":
    # Test the ML trainer
    print("Testing NBA ML Trainer...")
    
    # Initialize components
    from nba_data_fetcher import EnhancedNBADataFetcher
    from nba_feature_engineering import NBAFeatureEngineer
    
    fetcher = EnhancedNBADataFetcher()
    engineer = NBAFeatureEngineer(fetcher)
    trainer = NBAMLTrainer(fetcher, engineer)
    
    # Test data preparation
    start_date = datetime.now() - timedelta(days=365)  # Last year
    end_date = datetime.now() - timedelta(days=1)      # Yesterday
    
    print("Preparing training data...")
    features_df, targets_df = trainer.prepare_training_data(start_date, end_date)
    
    if not features_df.empty and not targets_df.empty:
        print(f"Training data prepared: {features_df.shape[0]} samples, {features_df.shape[1]} features")
        
        # Train models
        print("Training winner classifier...")
        winner_success = trainer.train_winner_classifier(features_df, targets_df, optimize=False)
        
        if winner_success:
            print("Training totals classifier...")
            totals_success = trainer.train_totals_classifier(features_df, targets_df, optimize=False)
            
            if totals_success:
                print("All models trained successfully!")
                
                # Test prediction
                sample_features = engineer.create_match_features("Lakers", "Celtics", datetime.now())
                if sample_features:
                    prediction = trainer.predict_match(sample_features)
                    print("Sample prediction:")
                    print(json.dumps(prediction, indent=2))
            else:
                print("Failed to train totals classifier")
        else:
            print("Failed to train winner classifier")
    else:
        print("No training data available")
