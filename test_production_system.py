#!/usr/bin/env python3
"""
Test script for the production WNBA system
"""

import os
import sys
import logging
from pathlib import Path

# Add src to path
sys.path.append('src')

def test_imports():
    """Test that all production modules can be imported"""
    print("Testing imports...")
    
    try:
        from production_sportradar_client import ProductionSportradarClient
        print("✅ ProductionSportradarClient imported")
    except Exception as e:
        print(f"❌ Failed to import ProductionSportradarClient: {e}")
        return False
    
    try:
        from production_odds_client import ProductionOddsClient
        print("✅ ProductionOddsClient imported")
    except Exception as e:
        print(f"❌ Failed to import ProductionOddsClient: {e}")
        return False
    
    try:
        from production_oddsportal_scraper import ProductionOddsPortalScraper
        print("✅ ProductionOddsPortalScraper imported")
    except Exception as e:
        print(f"❌ Failed to import ProductionOddsPortalScraper: {e}")
        return False
    
    try:
        from production_prediction_models import EnsemblePredictor, EloRatingSystem, StatisticalModel, LightGBMModel
        print("✅ Prediction models imported")
    except Exception as e:
        print(f"❌ Failed to import prediction models: {e}")
        return False
    
    try:
        from production_betting_analysis import BettingAnalyzer, RiskProfile
        print("✅ Betting analysis imported")
    except Exception as e:
        print(f"❌ Failed to import betting analysis: {e}")
        return False
    
    try:
        from production_wnba_system import ProductionWNBASystem
        print("✅ ProductionWNBASystem imported")
    except Exception as e:
        print(f"❌ Failed to import ProductionWNBASystem: {e}")
        return False
    
    return True

def test_elo_system():
    """Test Elo rating system"""
    print("\nTesting Elo rating system...")
    
    try:
        from production_prediction_models import EloRatingSystem
        
        elo = EloRatingSystem()
        
        # Test rating updates
        elo.update_ratings("Team A", "Team B", True, 85, 82)
        elo.update_ratings("Team B", "Team C", False, 78, 85)
        
        # Test predictions
        home_prob, away_prob = elo.predict_probability("Team A", "Team B")
        
        print(f"✅ Elo system working - Team A vs Team B: {home_prob:.1%} vs {away_prob:.1%}")
        return True
        
    except Exception as e:
        print(f"❌ Elo system test failed: {e}")
        return False

def test_betting_analyzer():
    """Test betting analyzer"""
    print("\nTesting betting analyzer...")
    
    try:
        from production_betting_analysis import BettingAnalyzer, RiskProfile
        
        analyzer = BettingAnalyzer(bankroll=1000, risk_profile=RiskProfile.MODERATE)
        
        # Test edge calculation
        edge = analyzer.calculate_edge(0.6, 1.8)
        ev = analyzer.calculate_expected_value(0.6, 1.8)
        kelly = analyzer.calculate_kelly_fraction(0.6, 1.8)
        
        print(f"✅ Betting analyzer working - Edge: {edge:.1%}, EV: {ev:.3f}, Kelly: {kelly:.1%}")
        return True
        
    except Exception as e:
        print(f"❌ Betting analyzer test failed: {e}")
        return False

def test_prediction_models():
    """Test prediction models with sample data"""
    print("\nTesting prediction models...")
    
    try:
        import pandas as pd
        from production_prediction_models import EnsemblePredictor
        
        # Create sample data
        sample_data = pd.DataFrame({
            'date': ['2024-01-01', '2024-01-02', '2024-01-03', '2024-01-04'],
            'home_team': ['Team A', 'Team B', 'Team A', 'Team C'],
            'away_team': ['Team B', 'Team C', 'Team C', 'Team B'],
            'home_win': [1, 0, 1, 0],
            'home_pts': [85, 78, 92, 88],
            'away_pts': [82, 85, 88, 91]
        })
        
        # Test ensemble predictor
        predictor = EnsemblePredictor()
        predictor.fit(sample_data)
        
        # Test prediction
        prediction = predictor.predict_probability('Team A', 'Team B')
        
        print(f"✅ Prediction models working - Prediction: {prediction['home_probability']:.1%} vs {prediction['away_probability']:.1%}")
        return True
        
    except Exception as e:
        print(f"❌ Prediction models test failed: {e}")
        return False

def test_api_clients():
    """Test API clients (without making actual requests)"""
    print("\nTesting API clients...")
    
    try:
        from production_sportradar_client import ProductionSportradarClient
        from production_odds_client import ProductionOddsClient
        
        # Test Sportradar client initialization
        try:
            sportradar_client = ProductionSportradarClient()
            print("✅ Sportradar client initialized (API key required for full functionality)")
        except ValueError as e:
            if "SPORTRADAR_API_KEY not found" in str(e):
                print("⚠️ Sportradar client needs API key")
            else:
                raise
        
        # Test Odds client initialization
        try:
            odds_client = ProductionOddsClient()
            print("✅ Odds client initialized (API key required for full functionality)")
        except ValueError as e:
            if "THEODDS_API_KEY not found" in str(e):
                print("⚠️ Odds client needs API key")
            else:
                raise
        
        return True
        
    except Exception as e:
        print(f"❌ API clients test failed: {e}")
        return False

def main():
    """Run all tests"""
    print("🧪 Testing WNBA Production System")
    print("=" * 50)
    
    # Setup logging
    logging.basicConfig(level=logging.WARNING)  # Reduce noise during testing
    
    tests = [
        test_imports,
        test_elo_system,
        test_betting_analyzer,
        test_prediction_models,
        test_api_clients
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
    
    print("\n" + "=" * 50)
    print(f"Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! System is ready for production.")
        return True
    else:
        print("❌ Some tests failed. Please check the errors above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)


