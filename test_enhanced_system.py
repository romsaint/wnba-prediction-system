#!/usr/bin/env python3
"""
Test script for the enhanced WNBA prediction system
"""

import sys
from pathlib import Path

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

def test_imports():
    """Test if all components can be imported"""
    try:
        print("Testing imports...")
        
        from sportradar_manager import SportradarManager
        print("✅ SportradarManager imported successfully")
        
        from totals_predictor import TotalPointsPredictor
        print("✅ TotalPointsPredictor imported successfully")
        
        from ai_predictor import ModernWNBAPredictor
        print("✅ ModernWNBAPredictor imported successfully")
        
        from odds_manager import AdvancedOddsManager
        print("✅ AdvancedOddsManager imported successfully")
        
        from model_trainer import AutomaticModelTrainer
        print("✅ AutomaticModelTrainer imported successfully")
        
        return True
        
    except Exception as e:
        print(f"❌ Import failed: {e}")
        return False

def test_sportradar_manager():
    """Test Sportradar manager initialization"""
    try:
        from sportradar_manager import SportradarManager
        
        # Test with the provided API key
        api_key = "WNucDgN45d7YokJoCZvPEUXgTukUXLwszsylTIam"
        manager = SportradarManager(api_key)
        
        print("✅ SportradarManager initialized successfully")
        print(f"   Base URL: {manager.base_url}")
        print(f"   API Key: {manager.api_key[:10]}...")
        
        return True
        
    except Exception as e:
        print(f"❌ SportradarManager test failed: {e}")
        return False

def test_totals_predictor():
    """Test TotalPointsPredictor initialization"""
    try:
        from totals_predictor import TotalPointsPredictor
        
        predictor = TotalPointsPredictor()
        
        print("✅ TotalPointsPredictor initialized successfully")
        print(f"   Model directory: {predictor.model_dir}")
        
        return True
        
    except Exception as e:
        print(f"❌ TotalPointsPredictor test failed: {e}")
        return False

def test_ai_predictor():
    """Test ModernWNBAPredictor initialization"""
    try:
        from ai_predictor import ModernWNBAPredictor
        
        predictor = ModernWNBAPredictor()
        
        print("✅ ModernWNBAPredictor initialized successfully")
        print(f"   Models directory: {predictor.models_dir}")
        
        return True
        
    except Exception as e:
        print(f"❌ ModernWNBAPredictor test failed: {e}")
        return False

def test_odds_manager():
    """Test AdvancedOddsManager initialization"""
    try:
        from odds_manager import AdvancedOddsManager
        
        manager = AdvancedOddsManager()
        
        print("✅ AdvancedOddsManager initialized successfully")
        print(f"   Primary API: {manager.primary_api['name']}")
        print(f"   Base URL: {manager.primary_api['base_url']}")
        
        return True
        
    except Exception as e:
        print(f"❌ AdvancedOddsManager test failed: {e}")
        return False

def test_model_trainer():
    """Test AutomaticModelTrainer initialization"""
    try:
        from model_trainer import AutomaticModelTrainer
        
        trainer = AutomaticModelTrainer()
        
        print("✅ AutomaticModelTrainer initialized successfully")
        print(f"   Models directory: {trainer.models_dir}")
        
        return True
        
    except Exception as e:
        print(f"❌ AutomaticModelTrainer test failed: {e}")
        return False

def main():
    """Run all tests"""
    print("🧪 Testing Enhanced WNBA Prediction System Components\n")
    
    tests = [
        ("Import Test", test_imports),
        ("Sportradar Manager", test_sportradar_manager),
        ("Total Points Predictor", test_totals_predictor),
        ("AI Predictor", test_ai_predictor),
        ("Odds Manager", test_odds_manager),
        ("Model Trainer", test_model_trainer)
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        print(f"\n🔍 Running {test_name}...")
        if test_func():
            passed += 1
        else:
            print(f"   {test_name} failed")
    
    print(f"\n📊 Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! System is ready to use.")
        return True
    else:
        print("⚠️  Some tests failed. Please check the errors above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
