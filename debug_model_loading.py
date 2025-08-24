#!/usr/bin/env python3
"""
Debug script to check model loading process
"""

import sys
from pathlib import Path

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from ai_predictor import ModernWNBAPredictor
from model_trainer import AutomaticModelTrainer
from totals_predictor import TotalPointsPredictor

def debug_model_loading():
    """Debug the model loading process"""
    
    print("🔍 Debugging Model Loading Process\n")
    
    # Test AI Predictor
    print("1. Testing AI Predictor Model Loading...")
    try:
        ai_predictor = ModernWNBAPredictor()
        print(f"   AI Predictor initialized: {ai_predictor is not None}")
        print(f"   Ensemble model: {ai_predictor.ensemble_model}")
        print(f"   Feature scaler: {ai_predictor.feature_scaler}")
        print(f"   Model metadata: {ai_predictor.model_metadata}")
        print(f"   Selected features: {getattr(ai_predictor, 'selected_features', 'Not loaded')}")
        
        # Try to load model
        print("\n   Attempting to load model...")
        load_success = ai_predictor.load_model()
        print(f"   Load success: {load_success}")
        print(f"   Ensemble model after load: {ai_predictor.ensemble_model}")
        print(f"   Feature scaler after load: {ai_predictor.feature_scaler}")
        print(f"   Selected features after load: {getattr(ai_predictor, 'selected_features', 'Not loaded')}")
        
        if ai_predictor.feature_scaler:
            print(f"   Scaler n_features_in_: {getattr(ai_predictor.feature_scaler, 'n_features_in_', 'N/A')}")
            print(f"   Scaler mean_: {getattr(ai_predictor.feature_scaler, 'mean_', 'N/A')}")
            print(f"   Scaler scale_: {getattr(ai_predictor.feature_scaler, 'scale_', 'N/A')}")
        
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    # Test Model Trainer
    print("\n2. Testing Model Trainer...")
    try:
        trainer = AutomaticModelTrainer()
        print(f"   Model Trainer initialized: {trainer is not None}")
        print(f"   Ensemble model: {trainer.ensemble_model}")
        print(f"   Feature scaler: {trainer.feature_scaler}")
        print(f"   Model metadata: {trainer.model_metadata}")
        print(f"   Selected features: {getattr(trainer, 'selected_features', 'Not loaded')}")
        
        # Try to load best model
        print("\n   Attempting to load best model...")
        load_success = trainer.load_best_model()
        print(f"   Load success: {load_success}")
        print(f"   Ensemble model after load: {trainer.ensemble_model}")
        print(f"   Feature scaler after load: {trainer.feature_scaler}")
        print(f"   Selected features after load: {getattr(trainer, 'selected_features', 'Not loaded')}")
        
        if trainer.feature_scaler:
            print(f"   Scaler n_features_in_: {getattr(trainer.feature_scaler, 'n_features_in_', 'N/A')}")
            print(f"   Scaler mean_: {getattr(trainer.feature_scaler, 'mean_', 'N/A')}")
            print(f"   Scaler scale_: {getattr(trainer.feature_scaler, 'scale_', 'N/A')}")
        
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    # Test Totals Predictor
    print("\n3. Testing Totals Predictor...")
    try:
        totals_predictor = TotalPointsPredictor()
        print(f"   Totals Predictor initialized: {totals_predictor is not None}")
        
        # Check if it has load_models method
        if hasattr(totals_predictor, 'load_models'):
            print("   Has load_models method")
            try:
                load_success = totals_predictor.load_models()
                print(f"   Load success: {load_success}")
            except Exception as e:
                print(f"   Load error: {e}")
        else:
            print("   No load_models method")
            
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    # Check model files
    print("\n4. Checking Model Files...")
    models_dir = Path("models")
    if models_dir.exists():
        print(f"   Models directory exists: {models_dir}")
        for item in models_dir.iterdir():
            if item.is_dir():
                print(f"   📁 {item.name}/")
                for subitem in item.iterdir():
                    print(f"      📄 {subitem.name}")
            else:
                print(f"   📄 {item.name}")

if __name__ == "__main__":
    debug_model_loading()
