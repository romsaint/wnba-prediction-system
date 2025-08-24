#!/usr/bin/env python3
"""
Simple totals trainer that works with existing data
"""

import pandas as pd
import numpy as np
import logging
from pathlib import Path
import sys
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import joblib
from scipy.stats import norm

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

class SimpleTotalsTrainer:
    """Simple totals trainer that works with existing features"""
    
    def __init__(self, model_dir: str = "models/totals"):
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        
        # Models
        self.total_points_model = None
        self.home_team_points_model = None
        self.away_team_points_model = None
        
        # Scaler
        self.scaler = StandardScaler()
        
        # Metadata
        self.model_metadata = {}
    
    def prepare_training_data(self, df: pd.DataFrame):
        """Prepare training data using existing features"""
        try:
            # Select numeric features (exclude target columns)
            exclude_cols = [
                'date', 'home_team', 'away_team', 'home_team_points', 
                'away_team_points', 'home_win', 'away_win', 'total_points'
            ]
            
            feature_cols = [col for col in df.columns if col not in exclude_cols]
            
            # Ensure all features are numeric
            for col in feature_cols:
                if df[col].dtype == 'object':
                    df[col] = pd.Categorical(df[col]).codes
            
            # Create feature matrix
            X = df[feature_cols].fillna(0)
            
            # Create target variables
            y_total = df['total_points']
            y_home = df['home_team_points']
            y_away = df['away_team_points']
            
            # Scale features
            X_scaled = self.scaler.fit_transform(X)
            X_scaled = pd.DataFrame(X_scaled, columns=feature_cols, index=X.index)
            
            return X_scaled, y_total, y_home, y_away
            
        except Exception as e:
            logger.error(f"Failed to prepare training data: {e}")
            return None, None, None, None
    
    def train_models(self, df: pd.DataFrame):
        """Train the totals models"""
        logger.info("Training simple totals models...")
        
        try:
            # Prepare data
            X, y_total, y_home, y_away = self.prepare_training_data(df)
            
            if X is None:
                logger.error("Failed to prepare training data")
                return False
            
            # Split data
            X_train, X_test, y_total_train, y_total_test = train_test_split(
                X, y_total, test_size=0.2, random_state=42
            )
            _, _, y_home_train, y_home_test = train_test_split(
                X, y_home, test_size=0.2, random_state=42
            )
            _, _, y_away_train, y_away_test = train_test_split(
                X, y_away, test_size=0.2, random_state=42
            )
            
            # Train total points model
            self.total_points_model = RandomForestRegressor(
                n_estimators=100, max_depth=10, random_state=42, n_jobs=-1
            )
            self.total_points_model.fit(X_train, y_total_train)
            
            # Train home team points model
            self.home_team_points_model = RandomForestRegressor(
                n_estimators=100, max_depth=10, random_state=42, n_jobs=-1
            )
            self.home_team_points_model.fit(X_train, y_home_train)
            
            # Train away team points model
            self.away_team_points_model = RandomForestRegressor(
                n_estimators=100, max_depth=10, random_state=42, n_jobs=-1
            )
            self.away_team_points_model.fit(X_train, y_away_train)
            
            # Evaluate models
            total_score = self.total_points_model.score(X_test, y_total_test)
            home_score = self.home_team_points_model.score(X_test, y_home_test)
            away_score = self.away_team_points_model.score(X_test, y_away_test)
            
            logger.info(f"Model R² scores - Total: {total_score:.3f}, Home: {home_score:.3f}, Away: {away_score:.3f}")
            
            # Save models
            self._save_models()
            
            # Update metadata
            self.model_metadata.update({
                'training_date': pd.Timestamp.now().isoformat(),
                'total_points_r2': total_score,
                'home_team_r2': home_score,
                'away_team_r2': away_score,
                'training_samples': len(X_train),
                'test_samples': len(X_test),
                'n_features': len(X.columns)
            })
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to train models: {e}")
            return False
    
    def _save_models(self):
        """Save trained models"""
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
                import json
                json.dump(self.model_metadata, f, indent=2)
                
            logger.info("Models saved successfully")
            
        except Exception as e:
            logger.error(f"Failed to save models: {e}")

def main():
    """Main function"""
    print("🏀 Simple Totals Model Training")
    print("=" * 40)
    
    # Load data
    features_path = Path("data/processed/wnba_features.csv")
    if not features_path.exists():
        print(f"❌ Training data not found: {features_path}")
        return False
    
    try:
        features_df = pd.read_csv(features_path)
        print(f"✅ Loaded {len(features_df)} training samples")
    except Exception as e:
        print(f"❌ Failed to load data: {e}")
        return False
    
    # Prepare data
    print("🔧 Preparing data...")
    try:
        # Clean data
        features_df = features_df.dropna(subset=['home_win', 'home_pts', 'away_pts'])
        features_df['home_win'] = features_df['home_win'].astype(int)
        
        # Rename columns
        column_mapping = {
            'home_pts': 'home_team_points',
            'away_pts': 'away_team_points',
            'total_points': 'total_points'
        }
        features_df = features_df.rename(columns=column_mapping)
        
        # Convert date to datetime
        features_df['date'] = pd.to_datetime(features_df['date'])
        
        print(f"✅ Prepared {len(features_df)} samples")
        
    except Exception as e:
        print(f"❌ Failed to prepare data: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Train models
    print("\n🏀 Training totals models...")
    try:
        trainer = SimpleTotalsTrainer()
        success = trainer.train_models(features_df)
        
        if success:
            print("✅ Totals models trained successfully!")
            print(f"📊 Total points R²: {trainer.model_metadata.get('total_points_r2', 0):.3f}")
            print(f"🏠 Home team R²: {trainer.model_metadata.get('home_team_r2', 0):.3f}")
            print(f"✈️  Away team R²: {trainer.model_metadata.get('away_team_r2', 0):.3f}")
            print(f"🔢 Features used: {trainer.model_metadata.get('n_features', 0)}")
        else:
            print("❌ Failed to train totals models")
            return False
            
    except Exception as e:
        print(f"❌ Error training totals models: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print("\n🎉 Totals training completed successfully!")
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
