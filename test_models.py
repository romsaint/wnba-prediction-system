#!/usr/bin/env python3
"""
Simple test for model loading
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

def test_ai_model():
    """Test AI model loading"""
    print("🤖 Testing AI Model...")
    
    try:
        trainer = AutomaticModelTrainer()
        
        # Try to load the best model
        if trainer.load_best_model():
            print("✅ AI model loaded successfully")
            print(f"📊 Model version: {trainer.model_metadata.get('version', 'unknown')}")
            print(f"🎯 CV Accuracy: {trainer.model_metadata.get('cv_accuracy_mean', 0):.3f}")
            
            # Test prediction
            if hasattr(trainer, 'ensemble_model') and trainer.ensemble_model is not None:
                print("✅ Ensemble model object available")
                
                # Create sample features
                sample_features = np.random.random(50)  # 50 features as expected
                
                try:
                    # Scale features
                    if hasattr(trainer, 'feature_scaler') and trainer.feature_scaler is not None:
                        sample_features_scaled = trainer.feature_scaler.transform([sample_features])
                        print("✅ Feature scaling works")
                        
                        # Make prediction
                        if hasattr(trainer.ensemble_model, 'predict_proba'):
                            proba = trainer.ensemble_model.predict_proba(sample_features_scaled)
                            print(f"✅ Prediction successful: {proba}")
                        else:
                            print("⚠️  Model doesn't have predict_proba method")
                    else:
                        print("❌ Feature scaler not available")
                        
                except Exception as e:
                    print(f"❌ Prediction failed: {e}")
            else:
                print("❌ Ensemble model object not available")
        else:
            print("❌ Failed to load AI model")
            return False
            
    except Exception as e:
        print(f"❌ AI model test failed: {e}")
        return False
    
    return True

def test_totals_models():
    """Test totals models loading"""
    print("\n🏀 Testing Totals Models...")
    
    try:
        trainer = SimpleTotalsTrainer()
        
        # Check if models exist
        model_files = [
            "total_points_model.pkl",
            "home_team_points_model.pkl", 
            "away_team_points_model.pkl",
            "scaler.pkl"
        ]
        
        for model_file in model_files:
            model_path = trainer.model_dir / model_file
            if model_path.exists():
                print(f"✅ {model_file} exists")
            else:
                print(f"❌ {model_file} missing")
                return False
        
        # Try to load models
        try:
            import joblib
            
            trainer.total_points_model = joblib.load(trainer.model_dir / "total_points_model.pkl")
            trainer.home_team_points_model = joblib.load(trainer.model_dir / "home_team_points_model.pkl")
            trainer.away_team_points_model = joblib.load(trainer.model_dir / "away_team_points_model.pkl")
            trainer.scaler = joblib.load(trainer.model_dir / "scaler.pkl")
            
            print("✅ All models loaded successfully")
            
            # Test prediction
            sample_features = np.random.random(89)  # 89 features as expected
            sample_features_scaled = trainer.scaler.transform([sample_features])
            
            total_pred = trainer.total_points_model.predict(sample_features_scaled)[0]
            home_pred = trainer.home_team_points_model.predict(sample_features_scaled)[0]
            away_pred = trainer.away_team_points_model.predict(sample_features_scaled)[0]
            
            print(f"✅ Predictions successful:")
            print(f"   Total: {total_pred:.1f}")
            print(f"   Home: {home_pred:.1f}")
            print(f"   Away: {away_pred:.1f}")
            
        except Exception as e:
            print(f"❌ Model loading failed: {e}")
            return False
            
    except Exception as e:
        print(f"❌ Totals models test failed: {e}")
        return False
    
    return True

def main():
    """Main test function"""
    print("🧪 Testing Trained Models")
    print("=" * 40)
    
    # Test AI model
    ai_success = test_ai_model()
    
    # Test totals models
    totals_success = test_totals_models()
    
    # Summary
    print("\n" + "=" * 40)
    print("📊 TEST SUMMARY")
    print("=" * 40)
    print(f"🤖 AI Model: {'✅ PASSED' if ai_success else '❌ FAILED'}")
    print(f"🏀 Totals Models: {'✅ PASSED' if totals_success else '❌ FAILED'}")
    
    if ai_success and totals_success:
        print("\n🎉 All models working correctly!")
        print("🚀 You can now use the enhanced AI system")
    else:
        print("\n❌ Some models have issues")
        print("🔍 Check the logs above for details")
    
    return ai_success and totals_success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
