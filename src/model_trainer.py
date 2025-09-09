#!/usr/bin/env python3
"""
Automatic Model Training and Monitoring System for WNBA Predictions
Features: Auto-retraining, Performance monitoring, Feature selection
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
from pathlib import Path
import joblib
import json
from typing import Dict, List, Optional, Any, Tuple
import warnings
warnings.filterwarnings('ignore')

# ML Libraries
try:
    import xgboost as xgb
    import lightgbm as lgb
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import VotingClassifier, RandomForestClassifier, StackingClassifier
    from sklearn.model_selection import cross_val_score, TimeSeriesSplit, GridSearchCV
    from sklearn.metrics import accuracy_score, log_loss, roc_auc_score, classification_report
    from sklearn.preprocessing import StandardScaler, RobustScaler
    from sklearn.feature_selection import SelectKBest, f_classif, RFE
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.pipeline import Pipeline
except ImportError as e:
    logging.warning(f"ML libraries not available: {e}")

logger = logging.getLogger(__name__)

class AutomaticModelTrainer:
    """Automatic model training and monitoring system"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        
        # Model Configuration
        self.models_dir = Path(self.config.get("MODELS_DIR", "models/"))
        self.models_dir.mkdir(parents=True, exist_ok=True)
        
        # Training Configuration
        self.training_config = {
            "min_samples": self.config.get("MIN_TRAINING_SAMPLES", 100),
            "retrain_threshold": self.config.get("RETRAIN_THRESHOLD", 0.05),  # 5% accuracy drop
            "retrain_frequency_days": self.config.get("RETRAIN_FREQUENCY_DAYS", 7),
            "max_features": self.config.get("MAX_FEATURES", 50),
            "cv_folds": self.config.get("CV_FOLDS", 5),
            "random_state": self.config.get("RANDOM_STATE", 42)
        }
        
        # Model Registry
        self.model_registry = {}
        self.performance_history = []
        self.feature_importance_history = []
        
        # Current Models
        self.ensemble_model = None
        self.feature_scaler = None
        self.feature_selector = None
        self.model_metadata = {}
        
        # Load existing models
        self._load_model_registry()
    
    def _load_model_registry(self):
        """Load existing model registry"""
        registry_file = self.models_dir / "model_registry.json"
        
        if registry_file.exists():
            try:
                with open(registry_file, 'r', encoding='utf-8') as f:
                    self.model_registry = json.load(f)
                logger.info("Model registry loaded successfully")
            except Exception as e:
                logger.error(f"Failed to load model registry: {e}")
                self.model_registry = {}
        else:
            self.model_registry = {
                "models": {},
                "performance_history": [],
                "feature_importance_history": [],
                "last_updated": datetime.now().isoformat()
            }
    
    def _save_model_registry(self):
        """Save model registry"""
        try:
            registry_file = self.models_dir / "model_registry.json"
            
            # Update registry
            self.model_registry.update({
                "last_updated": datetime.now().isoformat(),
                "performance_history": self.performance_history[-100:],  # Keep last 100 records
                "feature_importance_history": self.feature_importance_history[-20:]  # Keep last 20 records
            })
            
            with open(registry_file, 'w', encoding='utf-8') as f:
                json.dump(self.model_registry, f, indent=2, ensure_ascii=False)
            
            logger.info("Model registry saved successfully")
            
        except Exception as e:
            logger.error(f"Failed to save model registry: {e}")
    
    def should_retrain(self, current_performance: float) -> bool:
        """Determine if model should be retrained"""
        if not self.performance_history:
            return True
        
        # Check frequency-based retraining
        last_training = self.model_registry.get("last_training_date")
        if last_training:
            last_training_date = datetime.fromisoformat(last_training)
            days_since_training = (datetime.now() - last_training_date).days
            
            if days_since_training >= self.training_config["retrain_frequency_days"]:
                logger.info(f"Retraining due to frequency: {days_since_training} days since last training")
                return True
        
        # Check performance-based retraining
        if len(self.performance_history) >= 5:
            recent_performance = np.mean([p['accuracy'] for p in self.performance_history[-5:]])
            baseline_performance = np.mean([p['accuracy'] for p in self.performance_history[:5]])
            
            performance_drop = baseline_performance - recent_performance
            
            if performance_drop > self.training_config["retrain_threshold"]:
                logger.info(f"Retraining due to performance drop: {performance_drop:.3f}")
                return True
        
        return False
    
    def create_advanced_features(self, games_df: pd.DataFrame) -> pd.DataFrame:
        """Create comprehensive features for training"""
        logger.info("Creating advanced features for training...")
        
        features_df = games_df.copy()
        
        # 1. Basic Game Features
        features_df = self._create_basic_features(features_df)
        
        # 2. Team Performance Features
        features_df = self._create_team_performance_features(features_df)
        
        # 3. Head-to-Head Features
        features_df = self._create_h2h_features(features_df)
        
        # 4. Momentum and Form Features
        features_df = self._create_momentum_features(features_df)
        
        # 5. Advanced Statistical Features
        features_df = self._create_advanced_stats_features(features_df)
        
        # 6. Feature Engineering
        features_df = self._engineer_features(features_df)
        
        logger.info(f"Created {features_df.shape[1]} features")
        return features_df
    
    def _create_basic_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create basic game features"""
        # Date-based features
        df['date'] = pd.to_datetime(df['date'])
        df['day_of_week'] = df['date'].dt.dayofweek
        df['month'] = df['date'].dt.month
        df['is_weekend'] = df['day_of_week'].isin([5, 6]).astype(int)
        
        # Game importance
        df['is_playoff'] = df.get('is_playoff', 0)
        df['is_final'] = df.get('is_final', 0)
        
        return df
    
    def _create_team_performance_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create team performance features"""
        # Rolling statistics for different windows
        windows = [1, 3, 5, 10, 20]
        
        for window in windows:
            # Home team features
            df[f'home_win_rate_{window}'] = df.groupby('home_team')['home_win'].rolling(
                window, min_periods=1).mean().reset_index(0, drop=True)
            df[f'home_avg_points_{window}'] = df.groupby('home_team')['home_points'].rolling(
                window, min_periods=1).mean().reset_index(0, drop=True)
            df[f'home_avg_points_against_{window}'] = df.groupby('home_team')['away_points'].rolling(
                window, min_periods=1).mean().reset_index(0, drop=True)
            
            # Away team features
            df[f'away_win_rate_{window}'] = df.groupby('away_team')['away_win'].rolling(
                window, min_periods=1).mean().reset_index(0, drop=True)
            df[f'away_avg_points_{window}'] = df.groupby('away_team')['away_points'].rolling(
                window, min_periods=1).mean().reset_index(0, drop=True)
            df[f'away_avg_points_against_{window}'] = df.groupby('away_team')['home_points'].rolling(
                window, min_periods=1).mean().reset_index(0, drop=True)
        
        return df
    
    def _create_h2h_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create head-to-head features"""
        df['h2h_home_wins'] = 0
        df['h2h_total_games'] = 0
        df['h2h_home_win_rate'] = 0.5
        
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
    
    def _create_momentum_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create momentum and form features"""
        # Recent form (last 5 games)
        for team_type in ['home', 'away']:
            team_col = f'{team_type}_team'
            win_col = f'{team_type}_win'
            
            # Form trend (linear regression slope)
            df[f'{team_type}_form_trend'] = df.groupby(team_col)[win_col].rolling(
                5, min_periods=1).apply(
                lambda x: np.polyfit(range(len(x)), x, 1)[0] if len(x) > 1 else 0
            ).reset_index(0, drop=True)
            
            # Streak features
            df[f'{team_type}_current_streak'] = df.groupby(team_col)[win_col].rolling(
                10, min_periods=1).apply(
                lambda x: self._calculate_streak(x)
            ).reset_index(0, drop=True)
        
        return df
    
    def _calculate_streak(self, series: pd.Series) -> int:
        """Calculate current streak"""
        if len(series) == 0:
            return 0
        
        current_value = series.iloc[-1]
        streak = 0
        
        for i in range(len(series) - 1, -1, -1):
            if series.iloc[i] == current_value:
                streak += 1
            else:
                break
        
        return streak if current_value == 1 else -streak
    
    def _create_advanced_stats_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create advanced statistical features"""
        # Pace and efficiency
        df['game_pace'] = df['home_points'] + df['away_points']
        df['point_differential'] = df['home_points'] - df['away_points']
        
        # Defensive efficiency (estimated)
        df['home_defensive_efficiency'] = df['away_points'] / 100  # Normalized
        df['away_defensive_efficiency'] = df['home_points'] / 100
        
        # Clutch performance (close games)
        df['is_close_game'] = (abs(df['home_points'] - df['away_points']) <= 5).astype(int)
        df['clutch_home_performance'] = df.groupby('home_team')['is_close_game'].rolling(
            10, min_periods=1).mean().reset_index(0, drop=True)
        
        # Rest days
        for team_type in ['home', 'away']:
            team_col = f'{team_type}_team'
            df[f'{team_type}_rest_days'] = df.groupby(team_col)['date'].diff().dt.days.fillna(7)
        
        return df
    
    def _engineer_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Engineer additional features"""
        # Interaction features
        df['elo_diff'] = df['home_elo'] - df['away_elo']
        df['win_rate_diff'] = df['home_win_rate_10'] - df['away_win_rate_10']
        df['points_diff'] = df['home_avg_points_10'] - df['away_avg_points_10']
        
        # Polynomial features for important variables
        df['elo_diff_squared'] = df['elo_diff'] ** 2
        df['win_rate_diff_squared'] = df['win_rate_diff'] ** 2
        
        # Ratio features
        df['home_away_points_ratio'] = df['home_avg_points_10'] / (df['away_avg_points_10'] + 1e-6)
        df['home_away_defense_ratio'] = df['home_avg_points_against_10'] / (df['away_avg_points_against_10'] + 1e-6)
        
        return df
    
    def select_features(self, X: pd.DataFrame, y: pd.Series) -> Tuple[pd.DataFrame, List[str]]:
        """Select best features for training"""
        logger.info("Selecting best features...")
        
        # Remove infinite and NaN values
        X = X.replace([np.inf, -np.inf], np.nan)
        X = X.fillna(0)
        
        # 1. Statistical feature selection
        selector_kbest = SelectKBest(score_func=f_classif, k=min(self.training_config["max_features"], X.shape[1]))
        X_kbest = selector_kbest.fit_transform(X, y)
        selected_features_kbest = X.columns[selector_kbest.get_support()].tolist()
        
        # 2. Recursive feature elimination with Random Forest
        rf_selector = RandomForestClassifier(n_estimators=100, random_state=self.training_config["random_state"])
        rfe = RFE(estimator=rf_selector, n_features_to_select=min(self.training_config["max_features"], X.shape[1]))
        X_rfe = rfe.fit_transform(X, y)
        selected_features_rfe = X.columns[rfe.get_support()].tolist()
        
        # 3. Combine selections
        all_selected = list(set(selected_features_kbest + selected_features_rfe))
        
        # 4. Final feature selection based on importance
        if len(all_selected) > self.training_config["max_features"]:
            # Use Random Forest to rank features
            rf = RandomForestClassifier(n_estimators=100, random_state=self.training_config["random_state"])
            rf.fit(X[all_selected], y)
            
            feature_importance = pd.DataFrame({
                'feature': all_selected,
                'importance': rf.feature_importances_
            }).sort_values('importance', ascending=False)
            
            final_features = feature_importance.head(self.training_config["max_features"])['feature'].tolist()
        else:
            final_features = all_selected
        
        logger.info(f"Selected {len(final_features)} features from {X.shape[1]} available")
        
        return X[final_features], final_features
    
    def create_ensemble_model(self) -> VotingClassifier:
        """Create optimized ensemble model"""
        logger.info("Creating optimized ensemble model...")
        
        # XGBoost with hyperparameter tuning
        xgb_model = xgb.XGBClassifier(
            n_estimators=1000,
            max_depth=6,
            learning_rate=0.01,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=self.training_config["random_state"],
            eval_metric='logloss'
        )
        
        # LightGBM with hyperparameter tuning
        lgb_model = lgb.LGBMClassifier(
            n_estimators=1000,
            max_depth=6,
            learning_rate=0.01,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=self.training_config["random_state"],
            verbose=-1
        )
        
        # Logistic Regression with regularization
        lr_model = LogisticRegression(
            C=1.0,
            max_iter=1000,
            random_state=self.training_config["random_state"],
            solver='liblinear'
        )
        
        # Random Forest
        rf_model = RandomForestClassifier(
            n_estimators=200,
            max_depth=10,
            random_state=self.training_config["random_state"]
        )
        
        # Create ensemble
        ensemble = VotingClassifier(
            estimators=[
                ('lightgbm', lgb_model),
                ('xgboost', xgb_model),
                ('logistic_regression', lr_model)
            ],
            voting='soft'
        )
        ensemble.fit(X, y)

        # Stacking ensemble with meta logistic regression
        logger.info("Creating stacking ensemble...")
        stacking = StackingClassifier(
            estimators=[
                ('lightgbm', lgb_model),
                ('xgboost', xgb_model),
                ('logistic_regression', lr_model)
            ],
            final_estimator=LogisticRegression(max_iter=2000, solver='lbfgs', random_state=self.training_config["random_state"]),
            stack_method='predict_proba',
            passthrough=False,
            n_jobs=-1
        )
        stacking.fit(X, y)

        # Сохраняем модели
        self.models = {
            'lightgbm': lgb_model,
            'xgboost': xgb_model,
            'logistic_regression': lr_model,
            'ensemble': ensemble,
            'stacking': stacking
        }
        
        return ensemble
    
    def train_model(self, features_df: pd.DataFrame, target_col: str = 'home_win') -> bool:
        """Train the ensemble model with comprehensive evaluation"""
        logger.info("Starting model training...")
        
        try:
            # Prepare features and target
            feature_columns = [col for col in features_df.columns if col not in [
                'date', 'home_team', 'away_team', 'home_points', 'away_points', 'home_win', 'away_win'
            ]]
            
            X = features_df[feature_columns]
            y = features_df[target_col]
            
            # Check minimum samples
            if len(X) < self.training_config["min_samples"]:
                logger.warning(f"Insufficient samples: {len(X)} < {self.training_config['min_samples']}")
                return False
            
            # Feature selection
            X_selected, selected_features = self.select_features(X, y)
            
            # Create and fit feature scaler
            self.feature_scaler = StandardScaler()
            X_scaled = self.feature_scaler.fit_transform(X_selected)
            
            # Create and train ensemble model
            self.ensemble_model = self.create_ensemble_model()
            
            # Time series cross-validation
            tscv = TimeSeriesSplit(n_splits=self.training_config["cv_folds"])
            
            # Train model with scaled features
            self.ensemble_model.fit(X_scaled, y)
            
            # Evaluate model
            cv_scores = cross_val_score(self.ensemble_model, X_selected, y, cv=tscv, scoring='accuracy')
            
            # Get feature importance
            feature_importance = self._get_feature_importance(X_selected, y, selected_features)
            
            # Store model metadata
            self.model_metadata = {
                'training_date': datetime.now().isoformat(),
                'cv_accuracy_mean': cv_scores.mean(),
                'cv_accuracy_std': cv_scores.std(),
                'n_features': len(selected_features),
                'n_samples': len(X),
                'selected_features': selected_features,
                'feature_importance': feature_importance,
                'model_version': self._get_next_model_version()
            }
            
            # Store the selected features for prediction
            self.selected_features = selected_features
            
            # Save model
            self._save_model()
            
            # Update registry
            self._update_model_registry()
            
            logger.info(f"Model trained successfully. CV Accuracy: {cv_scores.mean():.3f} ± {cv_scores.std():.3f}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to train model: {e}")
            return False
    
    def _get_feature_importance(self, X: pd.DataFrame, y: pd.Series, feature_names: List[str]) -> Dict[str, float]:
        """Get feature importance from ensemble model"""
        try:
            # Get feature importance from XGBoost
            xgb_importance = self.ensemble_model.named_estimators_['xgb'].feature_importances_
            
            importance_dict = dict(zip(feature_names, xgb_importance))
            # Convert numpy types to Python types for JSON serialization
            return {k: float(v) for k, v in sorted(importance_dict.items(), key=lambda x: x[1], reverse=True)[:20]}
            
        except Exception as e:
            logger.warning(f"Could not get feature importance: {e}")
            return {}
    
    def _get_next_model_version(self) -> str:
        """Get next model version number"""
        existing_versions = [model['version'] for model in self.model_registry.get('models', {}).values()]
        
        if not existing_versions:
            return "v1.0.0"
        
        # Extract version numbers and increment
        version_numbers = []
        for version in existing_versions:
            try:
                version_parts = version.replace('v', '').split('.')
                version_numbers.append([int(part) for part in version_parts])
            except:
                continue
        
        if not version_numbers:
            return "v1.0.0"
        
        # Find highest version and increment
        max_version = max(version_numbers)
        new_version = [max_version[0], max_version[1], max_version[2] + 1]
        
        return f"v{'.'.join(map(str, new_version))}"
    
    def _save_model(self):
        """Save trained model and components"""
        try:
            model_version = self.model_metadata['model_version']
            model_dir = self.models_dir / model_version
            model_dir.mkdir(exist_ok=True)
            
            # Сохраняем каждую модель
            for name, model in self.models.items():
                model_path = model_dir / f"{name}.joblib"
                joblib.dump(model, model_path)
                logger.info(f"Saved {name} to {model_path}")
            
            # Save feature scaler
            if self.feature_scaler:
                joblib.dump(self.feature_scaler, model_dir / 'feature_scaler.pkl')
            
            # Save feature selector
            if self.feature_selector:
                joblib.dump(self.feature_selector, model_dir / 'feature_selector.pkl')
            
            # Save metadata
            with open(model_dir / 'metadata.json', 'w', encoding='utf-8') as f:
                json.dump(self.model_metadata, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Model saved successfully: {model_version}")
            
        except Exception as e:
            logger.error(f"Failed to save model: {e}")
    
    def _update_model_registry(self):
        """Update model registry with new model"""
        model_version = self.model_metadata['model_version']
        
        self.model_registry['models'][model_version] = {
            'version': model_version,
            'training_date': self.model_metadata['training_date'],
            'cv_accuracy': self.model_metadata['cv_accuracy_mean'],
            'cv_accuracy_std': self.model_metadata['cv_accuracy_std'],
            'n_features': self.model_metadata['n_features'],
            'n_samples': self.model_metadata['n_samples'],
            'status': 'active'
        }
        
        self.model_registry['last_training_date'] = datetime.now().isoformat()
        
        # Save registry
        self._save_model_registry()
    
    def load_best_model(self) -> bool:
        """Load the best performing model"""
        try:
            if not self.model_registry.get('models'):
                logger.warning("No models in registry")
                return False
            
            # Find best model by CV accuracy, then by training date (newer is better)
            best_model = max(
                self.model_registry['models'].values(),
                key=lambda x: (x.get('cv_accuracy', 0), x.get('training_date', ''))
            )
            
            model_version = best_model['version']
            model_dir = self.models_dir / model_version
            
            # Load model components
            self.ensemble_model = joblib.load(model_dir / 'ensemble_model.pkl')
            
            if (model_dir / 'feature_scaler.pkl').exists():
                self.feature_scaler = joblib.load(model_dir / 'feature_scaler.pkl')
            
            if (model_dir / 'feature_selector.pkl').exists():
                self.feature_selector = joblib.load(model_dir / 'feature_selector.pkl')
            
            # Load metadata
            with open(model_dir / 'metadata.json', 'r', encoding='utf-8') as f:
                self.model_metadata = json.load(f)
            
            logger.info(f"Best model loaded: {model_version} (CV Accuracy: {best_model['cv_accuracy']:.3f})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load best model: {e}")
            return False
    
    def update_performance(self, actual_results: pd.DataFrame) -> None:
        """Update model performance metrics"""
        logger.info("Updating model performance...")
        
        try:
            # Calculate performance metrics
            accuracy = accuracy_score(actual_results['actual'], actual_results['predicted'])
            log_loss_score = log_loss(actual_results['actual'], actual_results['probabilities'])
            
            # Store performance record
            performance_record = {
                'date': datetime.now().isoformat(),
                'model_version': self.model_metadata.get('version', 'unknown'),
                'accuracy': accuracy,
                'log_loss': log_loss_score,
                'n_predictions': len(actual_results)
            }
            
            self.performance_history.append(performance_record)
            
            # Check if retraining is needed
            if self.should_retrain(accuracy):
                logger.info("Performance threshold reached, initiating retraining...")
                # Trigger retraining logic here
            
            logger.info(f"Performance updated - Accuracy: {accuracy:.3f}, Log Loss: {log_loss_score:.3f}")
            
        except Exception as e:
            logger.error(f"Failed to update performance: {e}")
    
    def get_performance_summary(self) -> Dict[str, Any]:
        """Get comprehensive performance summary"""
        if not self.performance_history:
            return {"error": "No performance data available"}
        
        recent_performance = self.performance_history[-10:]  # Last 10 records
        
        return {
            "overall": {
                "total_predictions": sum(p['n_predictions'] for p in self.performance_history),
                "average_accuracy": np.mean([p['accuracy'] for p in self.performance_history]),
                "average_log_loss": np.mean([p['log_loss'] for p in self.performance_history])
            },
            "recent": {
                "recent_accuracy": np.mean([p['accuracy'] for p in recent_performance]),
                "recent_log_loss": np.mean([p['log_loss'] for p in recent_performance]),
                "trend": self._calculate_performance_trend()
            },
            "model_info": {
                "current_version": self.model_metadata.get('version', 'unknown'),
                "last_training": self.model_metadata.get('training_date', 'unknown'),
                "cv_accuracy": self.model_metadata.get('cv_accuracy_mean', 0)
            }
        }
    
    def _calculate_performance_trend(self) -> str:
        """Calculate performance trend"""
        if len(self.performance_history) < 10:
            return "insufficient_data"
        
        recent_accuracy = np.mean([p['accuracy'] for p in self.performance_history[-5:]])
        previous_accuracy = np.mean([p['accuracy'] for p in self.performance_history[-10:-5]])
        
        if recent_accuracy > previous_accuracy + 0.01:
            return "improving"
        elif recent_accuracy < previous_accuracy - 0.01:
            return "declining"
        else:
            return "stable"

    def calibrate_probabilities(self, X: pd.DataFrame, y: pd.Series) -> None:
        """Калибровка вероятностей"""
        logger.info("Calibrating probabilities")
        
        calibrated = False
        if 'stacking' in self.models:
            try:
                calibrated_stacking = CalibratedClassifierCV(
                    self.models['stacking'],
                    cv=3,
                    method='isotonic'
                )
                calibrated_stacking.fit(X, y)
                self.models['calibrated_stacking'] = calibrated_stacking
                logger.info("Calibrated stacking model created")
                calibrated = True
            except Exception as e:
                logger.warning(f"Failed to calibrate stacking model: {e}")
        if not calibrated and 'ensemble' in self.models:
            try:
                calibrated_ensemble = CalibratedClassifierCV(
                    self.models['ensemble'],
                    cv=3,
                    method='isotonic'
                )
                calibrated_ensemble.fit(X, y)
                self.models['calibrated_ensemble'] = calibrated_ensemble
                logger.info("Calibrated ensemble model created")
                calibrated = True
            except Exception as e:
                logger.warning(f"Failed to calibrate ensemble model: {e}")
        if calibrated:
            logger.info("Probabilities calibrated successfully")

def main():
    """Main function for testing"""
    # Configuration
    config = {
        "MIN_TRAINING_SAMPLES": 100,
        "RETRAIN_THRESHOLD": 0.05,
        "RETRAIN_FREQUENCY_DAYS": 7,
        "MAX_FEATURES": 50,
        "CV_FOLDS": 5,
        "RANDOM_STATE": 42
    }
    
    # Initialize trainer
    trainer = AutomaticModelTrainer(config)
    
    print("🚀 Automatic Model Training System Initialized!")
    print(f"📁 Models directory: {trainer.models_dir}")
    print(f"⚙️  Training config: {trainer.training_config}")
    
    # Try to load existing model
    if trainer.load_best_model():
        print("✅ Best model loaded successfully")
        print(f"📊 Model version: {trainer.model_metadata.get('version', 'unknown')}")
        print(f"🎯 CV Accuracy: {trainer.model_metadata.get('cv_accuracy_mean', 0):.3f}")
    else:
        print("⚠️  No existing model found. Training required.")
    
    # Show performance summary
    print("\n📈 Performance Summary:")
    performance_summary = trainer.get_performance_summary()
    for key, value in performance_summary.items():
        print(f"  {key}: {value}")

if __name__ == "__main__":
    main()
