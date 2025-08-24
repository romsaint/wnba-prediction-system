#!/usr/bin/env python3
"""
Test script to check feature creation
"""

import sys
from pathlib import Path

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from ai_predictor import ModernWNBAPredictor

def test_feature_creation():
    """Test the feature creation method"""
    
    print("🧪 Testing Feature Creation\n")
    
    # Initialize AI predictor
    ai_predictor = ModernWNBAPredictor()
    
    # Load model
    print("1. Loading model...")
    load_success = ai_predictor.load_model()
    print(f"   Load success: {load_success}")
    
    if load_success:
        print(f"   Selected features: {getattr(ai_predictor, 'selected_features', 'Not loaded')}")
        print(f"   Feature scaler: {ai_predictor.feature_scaler}")
        if ai_predictor.feature_scaler:
            print(f"   Scaler expects: {getattr(ai_predictor.feature_scaler, 'n_features_in_', 'N/A')} features")
    
    # Test feature creation
    print("\n2. Testing feature creation...")
    match_data = {
        'home_team': 'Atlanta Dream',
        'away_team': 'New York Liberty',
        'date': '2025-08-23',
        'venue': 'Gateway Center Arena'
    }
    
    try:
        features = ai_predictor._create_basic_match_features(match_data)
        print(f"   Features created: {len(features) if features else 'None'}")
        print(f"   Features: {features[:10] if features else 'None'}...")  # Show first 10
        
        if features and len(features) != 50:
            print(f"   ⚠️  Expected 50 features, got {len(features)}")
        
    except Exception as e:
        print(f"   ❌ Error creating features: {e}")
    
    # Test prediction
    print("\n3. Testing prediction...")
    try:
        prediction = ai_predictor.generate_prediction(match_data)
        print(f"   Prediction result: {prediction}")
    except Exception as e:
        print(f"   ❌ Error making prediction: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_feature_creation()
