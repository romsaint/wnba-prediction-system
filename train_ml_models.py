#!/usr/bin/env python3
"""
Script for training ML models for WNBA betting prediction system
Trains both the main AI prediction model and total points prediction models
"""

import pandas as pd
import numpy as np
import logging
from pathlib import Path
import sys
import os

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from model_trainer import AutomaticModelTrainer
from totals_predictor import TotalPointsPredictor
from ai_predictor import ModernWNBAPredictor

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def load_training_data():
    """Load training data from processed CSV files"""
    try:
        # Load main features data
        features_path = Path("data/processed/wnba_features.csv")
        if not features_path.exists():
            logger.error(f"Training data not found: {features_path}")
            return None, None
        
        features_df = pd.read_csv(features_path)
        logger.info(f"Loaded {len(features_df)} training samples")
        
        # Load team statistics if available
        team_stats_path = Path("data/processed/team_stats.csv")
        team_stats = None
        if team_stats_path.exists():
            team_stats = pd.read_csv(team_stats_path)
            logger.info(f"Loaded team statistics for {len(team_stats)} teams")
        
        return features_df, team_stats
        
    except Exception as e:
        logger.error(f"Failed to load training data: {e}")
        return None, None

def prepare_features_for_training(features_df):
    """Prepare features for training by cleaning and engineering"""
    try:
        # Remove rows with missing target values
        features_df = features_df.dropna(subset=['home_win'])
        
        # Convert target to integer
        features_df['home_win'] = features_df['home_win'].astype(int)
        
        # Remove rows with missing feature values
        feature_columns = [col for col in features_df.columns if col not in [
            'date', 'home_team', 'away_team', 'home_points', 'away_points', 'home_win', 'away_win'
        ]]
        
        # Fill missing values in features
        for col in feature_columns:
            if features_df[col].dtype in ['float64', 'int64']:
                features_df[col] = features_df[col].fillna(features_df[col].median())
            else:
                features_df[col] = features_df[col].fillna(0)
        
        # Convert categorical columns to numeric
        for col in feature_columns:
            if features_df[col].dtype == 'object':
                features_df[col] = pd.Categorical(features_df[col]).codes
        
        logger.info(f"Prepared {len(features_df)} samples with {len(feature_columns)} features")
        return features_df
        
    except Exception as e:
        logger.error(f"Failed to prepare features: {e}")
        return None

def train_main_ai_model(features_df):
    """Train the main AI prediction model"""
    logger.info("🚀 Training main AI prediction model...")
    
    try:
        # Initialize trainer
        trainer = AutomaticModelTrainer()
        
        # Train the model
        success = trainer.train_model(features_df, target_col='home_win')
        
        if success:
            logger.info("✅ Main AI model trained successfully!")
            
            # Load the best model
            if trainer.load_best_model():
                logger.info("✅ Best model loaded successfully")
                logger.info(f"📊 Model version: {trainer.model_metadata.get('model_version', 'unknown')}")
                logger.info(f"🎯 CV Accuracy: {trainer.model_metadata.get('cv_accuracy_mean', 0):.3f}")
                logger.info(f"🔢 Features used: {trainer.model_metadata.get('n_features', 0)}")
                logger.info(f"📈 Training samples: {trainer.model_metadata.get('n_samples', 0)}")
            else:
                logger.error("❌ Failed to load best model")
                return False
        else:
            logger.error("❌ Failed to train main AI model")
            return False
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Error training main AI model: {e}")
        return False

def train_totals_models(features_df, team_stats=None):
    """Train the total points prediction models"""
    logger.info("🏀 Training total points prediction models...")
    
    try:
        # Initialize totals predictor
        totals_predictor = TotalPointsPredictor()
        
        # Prepare data for totals prediction
        # We need to create additional features for totals prediction
        totals_data = features_df.copy()
        
        # Add team statistics if available
        if team_stats is not None:
            # Merge team stats with features
            totals_data = totals_data.merge(
                team_stats, 
                left_on='home_team', 
                right_on='team', 
                how='left',
                suffixes=('', '_home')
            )
            totals_data = totals_data.merge(
                team_stats, 
                left_on='away_team', 
                right_on='team', 
                how='left',
                suffixes=('', '_away')
            )
        
        # Train the models
        totals_predictor.train_models(totals_data)
        
        logger.info("✅ Total points models trained successfully!")
        logger.info(f"📊 Total points R²: {totals_predictor.model_metadata.get('total_points_r2', 0):.3f}")
        logger.info(f"🏠 Home team R²: {totals_predictor.model_metadata.get('home_team_r2', 0):.3f}")
        logger.info(f"✈️  Away team R²: {totals_predictor.model_metadata.get('away_team_r2', 0):.3f}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Error training totals models: {e}")
        return False

def test_predictions(features_df):
    """Test the trained models with sample predictions"""
    logger.info("🧪 Testing trained models...")
    
    try:
        # Test main AI model
        ai_predictor = ModernWNBAPredictor()
        if ai_predictor.load_model():
            logger.info("✅ Main AI model loaded for testing")
            
            # Test with a sample match
            sample_match = features_df.iloc[-1]
            match_data = {
                'home_team': sample_match['home_team'],
                'away_team': sample_match['away_team'],
                'commence_time': sample_match.get('date', '2025-08-23')
            }
            
            prediction = ai_predictor.generate_prediction(match_data)
            if 'error' not in prediction:
                logger.info(f"🎯 Sample prediction: {prediction['predicted_winner']} (prob: {prediction['probability']:.3f})")
            else:
                logger.warning(f"⚠️  Sample prediction error: {prediction['error']}")
        else:
            logger.warning("⚠️  Main AI model not available for testing")
        
        # Test totals model
        totals_predictor = TotalPointsPredictor()
        if totals_predictor.total_points_model:
            logger.info("✅ Totals model loaded for testing")
            
            # Test with sample data
            sample_features = features_df.iloc[-1:][['home_team', 'away_team']]
            if 'home_team_avg_points' in features_df.columns:
                sample_features = features_df.iloc[-1:][['home_team', 'away_team', 'home_team_avg_points', 'away_team_avg_points']]
            
            logger.info(f"📊 Sample features available: {list(sample_features.columns)}")
        else:
            logger.warning("⚠️  Totals model not available for testing")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Error testing models: {e}")
        return False

def main():
    """Main training function"""
    logger.info("🎯 Starting ML model training for WNBA prediction system...")
    
    # Load training data
    features_df, team_stats = load_training_data()
    if features_df is None:
        logger.error("❌ Cannot proceed without training data")
        return False
    
    # Prepare features
    features_df = prepare_features_for_training(features_df)
    if features_df is None:
        logger.error("❌ Cannot proceed without prepared features")
        return False
    
    logger.info(f"📊 Training data prepared: {len(features_df)} samples")
    
    # Train main AI model
    ai_success = train_main_ai_model(features_df)
    
    # Train totals models
    totals_success = train_totals_models(features_df, team_stats)
    
    # Test models
    test_success = test_predictions(features_df)
    
    # Summary
    logger.info("\n" + "="*50)
    logger.info("🎯 TRAINING SUMMARY")
    logger.info("="*50)
    logger.info(f"🤖 Main AI Model: {'✅ SUCCESS' if ai_success else '❌ FAILED'}")
    logger.info(f"🏀 Totals Models: {'✅ SUCCESS' if totals_success else '❌ FAILED'}")
    logger.info(f"🧪 Model Testing: {'✅ SUCCESS' if test_success else '❌ FAILED'}")
    
    if ai_success and totals_success:
        logger.info("\n🎉 All models trained successfully!")
        logger.info("🚀 You can now run the enhanced AI system with:")
        logger.info("   python run_enhanced_ai_system.py")
        return True
    else:
        logger.error("\n❌ Some models failed to train")
        logger.error("🔍 Check the logs above for details")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
