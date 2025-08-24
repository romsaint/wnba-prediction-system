#!/usr/bin/env python3
"""
Quick training script for WNBA ML models
Simplified version for immediate use
"""

import pandas as pd
import numpy as np
import logging
from pathlib import Path
import sys

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from model_trainer import AutomaticModelTrainer
from simple_totals_trainer import SimpleTotalsTrainer

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

def main():
    """Quick training function"""
    print("🚀 Quick ML Model Training for WNBA Predictions")
    print("=" * 50)
    
    # Check if training data exists
    features_path = Path("data/processed/wnba_features.csv")
    if not features_path.exists():
        print(f"❌ Training data not found: {features_path}")
        print("💡 Make sure you have run the data preparation scripts first")
        return False
    
    # Load data
    print("📊 Loading training data...")
    try:
        features_df = pd.read_csv(features_path)
        print(f"✅ Loaded {len(features_df)} training samples")
    except Exception as e:
        print(f"❌ Failed to load data: {e}")
        return False
    
    # Prepare data
    print("🔧 Preparing features...")
    try:
        # Clean data
        features_df = features_df.dropna(subset=['home_win'])
        features_df['home_win'] = features_df['home_win'].astype(int)
        
        # Convert date to datetime
        features_df['date'] = pd.to_datetime(features_df['date'])
        
        # Rename columns for totals predictor compatibility
        column_mapping = {
            'home_pts': 'home_team_points',
            'away_pts': 'away_team_points',
            'total_points': 'total_points'
        }
        features_df = features_df.rename(columns=column_mapping)
        
        # Identify feature columns (exclude target and identifier columns)
        exclude_columns = [
            'date', 'home_team', 'away_team', 'home_team_points', 'away_team_points', 
            'home_win', 'away_win', 'commence_time', 'home_odds', 'away_odds', 'total_points'
        ]
        
        feature_columns = [col for col in features_df.columns if col not in exclude_columns]
        
        # Handle categorical columns
        for col in feature_columns:
            if features_df[col].dtype == 'object':
                # Convert categorical to numeric codes
                features_df[col] = pd.Categorical(features_df[col]).codes
            elif features_df[col].dtype in ['float64', 'int64']:
                # Fill missing numeric values with median
                features_df[col] = features_df[col].fillna(features_df[col].median())
            else:
                # Convert other types to numeric
                try:
                    features_df[col] = pd.to_numeric(features_df[col], errors='coerce')
                    features_df[col] = features_df[col].fillna(features_df[col].median())
                except:
                    # If conversion fails, drop the column
                    print(f"⚠️  Dropping problematic column: {col}")
                    features_df = features_df.drop(columns=[col])
                    feature_columns.remove(col)
        
        # Final cleanup - remove any remaining NaN values
        features_df = features_df.dropna()
        
        print(f"✅ Prepared {len(features_df)} samples with {len(feature_columns)} features")
        
        # Show some feature info
        print(f"📊 Feature types: {features_df[feature_columns].dtypes.value_counts().to_dict()}")
        
    except Exception as e:
        print(f"❌ Failed to prepare features: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Train main AI model
    print("\n🤖 Training main AI prediction model...")
    try:
        trainer = AutomaticModelTrainer()
        success = trainer.train_model(features_df, target_col='home_win')
        
        if success:
            print("✅ Main AI model trained successfully!")
            
            # Load and show model info
            if trainer.load_best_model():
                print(f"📊 Model version: {trainer.model_metadata.get('model_version', 'unknown')}")
                print(f"🎯 CV Accuracy: {trainer.model_metadata.get('cv_accuracy_mean', 0):.3f}")
                print(f"🔢 Features: {trainer.model_metadata.get('n_features', 0)}")
            else:
                print("⚠️  Model trained but failed to load")
        else:
            print("❌ Failed to train main AI model")
            return False
            
    except Exception as e:
        print(f"❌ Error training main AI model: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Train totals models
    print("\n🏀 Training total points prediction models...")
    try:
        totals_predictor = SimpleTotalsTrainer()
        totals_predictor.train_models(features_df)
        print("✅ Total points models trained successfully!")
        
        # Show model performance
        print(f"📊 Total points R²: {totals_predictor.model_metadata.get('total_points_r2', 0):.3f}")
        print(f"🏠 Home team R²: {totals_predictor.model_metadata.get('home_team_r2', 0):.3f}")
        print(f"✈️  Away team R²: {totals_predictor.model_metadata.get('away_team_r2', 0):.3f}")
        
    except Exception as e:
        print(f"❌ Error training totals models: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Success summary
    print("\n" + "=" * 50)
    print("🎉 TRAINING COMPLETED SUCCESSFULLY!")
    print("=" * 50)
    print("🚀 You can now run the enhanced AI system:")
    print("   python run_enhanced_ai_system.py")
    print("\n💡 Or test individual components:")
    print("   python test_enhanced_system.py")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
