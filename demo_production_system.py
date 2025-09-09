#!/usr/bin/env python3
"""
Demo script for the production WNBA system
Shows how to use the system without requiring API keys
"""

import sys
import pandas as pd
from datetime import datetime, timedelta
import logging

# Add src to path
sys.path.append('src')

# Suppress warnings for demo
logging.basicConfig(level=logging.ERROR)

def demo_elo_system():
    """Demo the Elo rating system"""
    print("🏀 Elo Rating System Demo")
    print("-" * 30)
    
    from production_prediction_models import EloRatingSystem
    
    # Create Elo system
    elo = EloRatingSystem(k_factor=20, home_advantage=60)
    
    # Simulate some games
    games = [
        ("Las Vegas Aces", "Seattle Storm", True, 85, 82),
        ("Seattle Storm", "Connecticut Sun", False, 78, 85),
        ("Connecticut Sun", "Las Vegas Aces", True, 92, 88),
        ("Las Vegas Aces", "Seattle Storm", False, 88, 91),
    ]
    
    print("Simulating games...")
    for home, away, home_won, home_pts, away_pts in games:
        elo.update_ratings(home, away, home_won, home_pts, away_pts)
        print(f"  {away} @ {home}: {home_pts}-{away_pts} ({'Home' if home_won else 'Away'} wins)")
    
    print("\nCurrent Elo Ratings:")
    for team in ["Las Vegas Aces", "Seattle Storm", "Connecticut Sun"]:
        rating = elo.get_rating(team)
        games_played = elo.get_games_played(team)
        print(f"  {team}: {rating:.0f} ({games_played} games)")
    
    # Make a prediction
    print("\nPrediction for next game:")
    home_prob, away_prob = elo.predict_probability("Las Vegas Aces", "Seattle Storm")
    print(f"  Las Vegas Aces vs Seattle Storm: {home_prob:.1%} vs {away_prob:.1%}")
    
    return elo

def demo_betting_analyzer():
    """Demo the betting analyzer"""
    print("\n💰 Betting Analysis Demo")
    print("-" * 30)
    
    from production_betting_analysis import BettingAnalyzer, RiskProfile
    
    # Create analyzer
    analyzer = BettingAnalyzer(bankroll=1000, risk_profile=RiskProfile.MODERATE)
    
    # Analyze a hypothetical game
    print("Analyzing: Las Vegas Aces vs Seattle Storm")
    print("Model says: 60% home, 40% away")
    print("Market odds: 1.80 home, 2.10 away")
    
    analysis = analyzer.analyze_match(
        home_team="Las Vegas Aces",
        away_team="Seattle Storm",
        model_home_prob=0.60,
        model_away_prob=0.40,
        market_home_odds=1.80,
        market_away_odds=2.10
    )
    
    if analysis['recommendation'] == 'bet':
        print(f"\n✅ RECOMMENDATION: Bet on {analysis['recommended_bet'].upper()}")
        print(f"   Odds: {analysis['recommended_odds']:.2f}")
        print(f"   Edge: {analysis['edge']:.1%}")
        print(f"   Expected Value: {analysis['expected_value']:.3f}")
        print(f"   Recommended Stake: ${analysis['recommended_stake']:.2f}")
        print(f"   Risk Level: {analysis['risk_level']}")
        print(f"   Reasoning: {analysis['reasoning']}")
    else:
        print(f"\n❌ NO BET RECOMMENDED")
        print(f"   Reason: {analysis['reasoning']}")
    
    return analyzer

def demo_prediction_models():
    """Demo the prediction models"""
    print("\n🤖 Prediction Models Demo")
    print("-" * 30)
    
    from production_prediction_models import EnsemblePredictor
    
    # Create sample training data
    print("Creating sample training data...")
    sample_data = pd.DataFrame({
        'date': pd.date_range('2024-01-01', periods=20, freq='D'),
        'home_team': ['Aces', 'Storm', 'Sun', 'Aces', 'Storm'] * 4,
        'away_team': ['Storm', 'Sun', 'Aces', 'Storm', 'Sun'] * 4,
        'home_win': [1, 0, 1, 0, 1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1],
        'home_pts': [85, 78, 92, 88, 91, 82, 89, 87, 84, 90, 83, 88, 86, 81, 89, 85, 87, 88, 82, 90],
        'away_pts': [82, 85, 88, 91, 84, 89, 85, 83, 87, 86, 88, 84, 89, 87, 85, 88, 86, 84, 89, 87]
    })
    
    print(f"Training data: {len(sample_data)} games")
    
    # Train ensemble predictor
    print("Training ensemble predictor...")
    predictor = EnsemblePredictor()
    predictor.fit(sample_data)
    
    # Make predictions
    print("\nMaking predictions...")
    games_to_predict = [
        ("Las Vegas Aces", "Seattle Storm"),
        ("Connecticut Sun", "Las Vegas Aces"),
        ("Seattle Storm", "Connecticut Sun")
    ]
    
    for home, away in games_to_predict:
        prediction = predictor.predict_probability(home, away)
        print(f"  {away} @ {home}:")
        print(f"    Home: {prediction['home_probability']:.1%}")
        print(f"    Away: {prediction['away_probability']:.1%}")
        print(f"    Confidence: {prediction['confidence']}")
        print(f"    Model: {prediction['model_used']}")
    
    return predictor

def demo_full_system():
    """Demo the full system integration"""
    print("\n🚀 Full System Integration Demo")
    print("-" * 40)
    
    # This would normally require API keys
    print("Note: Full system demo requires API keys for:")
    print("  - Sportradar API (for real game data)")
    print("  - TheOddsAPI (for real betting odds)")
    print("\nTo run the full system:")
    print("1. Set your API keys in environment variables")
    print("2. Run: python src/production_wnba_system.py --predict")
    print("\nExample with sample data:")
    
    # Create sample upcoming games
    sample_upcoming = pd.DataFrame({
        'event_id': ['game1', 'game2', 'game3'],
        'commence_time': [
            (datetime.now() + timedelta(days=1)).isoformat(),
            (datetime.now() + timedelta(days=2)).isoformat(),
            (datetime.now() + timedelta(days=3)).isoformat()
        ],
        'home_team': ['Las Vegas Aces', 'Connecticut Sun', 'Seattle Storm'],
        'away_team': ['Seattle Storm', 'Las Vegas Aces', 'Connecticut Sun'],
        'best_home_odds': [1.80, 2.10, 1.65],
        'best_away_odds': [2.05, 1.75, 2.25]
    })
    
    print(f"Sample upcoming games: {len(sample_upcoming)}")
    for _, game in sample_upcoming.iterrows():
        print(f"  {game['away_team']} @ {game['home_team']} (Odds: {game['best_home_odds']:.2f}/{game['best_away_odds']:.2f})")

def main():
    """Run the demo"""
    print("🏀 WNBA Production System Demo")
    print("=" * 50)
    print("This demo shows the core functionality without requiring API keys")
    print()
    
    try:
        # Demo individual components
        elo = demo_elo_system()
        analyzer = demo_betting_analyzer()
        predictor = demo_prediction_models()
        demo_full_system()
        
        print("\n" + "=" * 50)
        print("✅ Demo completed successfully!")
        print("\nNext steps:")
        print("1. Set up your API keys (SPORTRADAR_API_KEY, THEODDS_API_KEY)")
        print("2. Install required dependencies: pip install -r requirements_production.txt")
        print("3. Run the full system: python src/production_wnba_system.py --predict")
        
    except Exception as e:
        print(f"\n❌ Demo failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)


