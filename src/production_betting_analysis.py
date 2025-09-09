#!/usr/bin/env python3
"""
Production WNBA Betting Analysis
Implements Kelly Criterion, Expected Value, Edge calculations, and risk management
"""

import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
import logging
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

class RiskProfile(Enum):
    CONSERVATIVE = "conservative"
    MODERATE = "moderate"
    AGGRESSIVE = "aggressive"

@dataclass
class BettingRecommendation:
    """Betting recommendation data structure"""
    match_id: str
    home_team: str
    away_team: str
    recommended_bet: str  # "home" or "away"
    recommended_odds: float
    model_probability: float
    market_probability: float
    edge: float
    expected_value: float
    kelly_fraction: float
    recommended_stake: float
    confidence: str
    risk_level: str
    reasoning: str
    timestamp: str

class BettingAnalyzer:
    """
    Production betting analysis with Kelly Criterion, Expected Value, and Edge calculations
    """
    
    def __init__(self, bankroll: float = 1000.0, risk_profile: RiskProfile = RiskProfile.MODERATE):
        self.bankroll = bankroll
        self.risk_profile = risk_profile
        
        # Risk profile settings
        self.risk_settings = {
            RiskProfile.CONSERVATIVE: {
                'max_kelly_fraction': 0.05,  # 5% max Kelly
                'max_stake_percent': 0.02,   # 2% max stake
                'min_edge': 0.10,            # 10% minimum edge
                'min_confidence': 'Medium'
            },
            RiskProfile.MODERATE: {
                'max_kelly_fraction': 0.10,  # 10% max Kelly
                'max_stake_percent': 0.05,   # 5% max stake
                'min_edge': 0.05,            # 5% minimum edge
                'min_confidence': 'Low'
            },
            RiskProfile.AGGRESSIVE: {
                'max_kelly_fraction': 0.20,  # 20% max Kelly
                'max_stake_percent': 0.10,   # 10% max stake
                'min_edge': 0.02,            # 2% minimum edge
                'min_confidence': 'Low'
            }
        }
        
        # Betting history for tracking
        self.betting_history = []
        
    def calculate_edge(self, model_probability: float, market_odds: float) -> float:
        """Calculate betting edge (model advantage over market)"""
        if market_odds <= 0:
            return 0.0
        
        market_probability = self.odds_to_probability(market_odds)
        edge = model_probability - market_probability
        return edge
    
    def calculate_expected_value(self, model_probability: float, market_odds: float) -> float:
        """Calculate expected value of a bet"""
        if market_odds <= 0:
            return 0.0
        
        # EV = (probability * payout) - (1 - probability) * stake
        # For $1 stake: EV = (probability * (odds - 1)) - (1 - probability)
        payout = market_odds - 1
        expected_value = (model_probability * payout) - ((1 - model_probability) * 1)
        return expected_value
    
    def calculate_kelly_fraction(self, model_probability: float, market_odds: float) -> float:
        """Calculate Kelly Criterion fraction"""
        if market_odds <= 0 or model_probability <= 0 or model_probability >= 1:
            return 0.0
        
        # Kelly = (bp - q) / b
        # where b = odds - 1, p = probability, q = 1 - p
        b = market_odds - 1
        p = model_probability
        q = 1 - p
        
        kelly = (b * p - q) / b
        return max(0.0, kelly)  # Don't bet negative Kelly
    
    def calculate_recommended_stake(self, kelly_fraction: float, bankroll: float = None) -> float:
        """Calculate recommended stake based on Kelly fraction and risk profile"""
        if bankroll is None:
            bankroll = self.bankroll
        
        # Apply risk profile limits
        max_kelly = self.risk_settings[self.risk_profile]['max_kelly_fraction']
        max_stake_percent = self.risk_settings[self.risk_profile]['max_stake_percent']
        
        # Limit Kelly fraction
        kelly_fraction = min(kelly_fraction, max_kelly)
        
        # Calculate stake
        kelly_stake = kelly_fraction * bankroll
        max_stake = max_stake_percent * bankroll
        
        # Return the smaller of Kelly stake and max stake
        return min(kelly_stake, max_stake)
    
    def odds_to_probability(self, odds: float) -> float:
        """Convert decimal odds to probability"""
        if odds <= 0:
            return 0.0
        return 1.0 / odds
    
    def probability_to_odds(self, probability: float) -> float:
        """Convert probability to decimal odds"""
        if probability <= 0 or probability >= 1:
            return 0.0
        return 1.0 / probability
    
    def analyze_match(self, home_team: str, away_team: str, 
                     model_home_prob: float, model_away_prob: float,
                     market_home_odds: float, market_away_odds: float,
                     match_id: str = None) -> Dict[str, Any]:
        """Analyze a match and provide betting recommendations"""
        
        if match_id is None:
            match_id = f"{away_team}_vs_{home_team}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Calculate edges and expected values for both sides
        home_edge = self.calculate_edge(model_home_prob, market_home_odds)
        away_edge = self.calculate_edge(model_away_prob, market_away_odds)
        
        home_ev = self.calculate_expected_value(model_home_prob, market_home_odds)
        away_ev = self.calculate_expected_value(model_away_prob, market_away_odds)
        
        # Calculate Kelly fractions
        home_kelly = self.calculate_kelly_fraction(model_home_prob, market_home_odds)
        away_kelly = self.calculate_kelly_fraction(model_away_prob, market_away_odds)
        
        # Determine which side has better value
        if home_edge > away_edge and home_ev > 0:
            recommended_side = "home"
            recommended_odds = market_home_odds
            recommended_prob = model_home_prob
            market_prob = self.odds_to_probability(market_home_odds)
            edge = home_edge
            ev = home_ev
            kelly_fraction = home_kelly
        elif away_edge > home_edge and away_ev > 0:
            recommended_side = "away"
            recommended_odds = market_away_odds
            recommended_prob = model_away_prob
            market_prob = self.odds_to_probability(market_away_odds)
            edge = away_edge
            ev = away_ev
            kelly_fraction = away_kelly
        else:
            # No positive value bets
            return {
                'recommendation': 'no_bet',
                'reasoning': 'No positive expected value found',
                'analysis': {
                    'home_edge': home_edge,
                    'away_edge': away_edge,
                    'home_ev': home_ev,
                    'away_ev': away_ev
                }
            }
        
        # Calculate recommended stake
        recommended_stake = self.calculate_recommended_stake(kelly_fraction)
        
        # Determine confidence level
        confidence = self._determine_confidence(model_home_prob, model_away_prob, edge)
        
        # Determine risk level
        risk_level = self._determine_risk_level(kelly_fraction, edge, confidence)
        
        # Check if bet meets minimum criteria
        min_edge = self.risk_settings[self.risk_profile]['min_edge']
        min_confidence = self.risk_settings[self.risk_profile]['min_confidence']
        
        if edge < min_edge or confidence == 'Low' and min_confidence != 'Low':
            return {
                'recommendation': 'no_bet',
                'reasoning': f'Insufficient edge ({edge:.1%}) or confidence ({confidence})',
                'analysis': {
                    'edge': edge,
                    'confidence': confidence,
                    'min_requirements': {
                        'min_edge': min_edge,
                        'min_confidence': min_confidence
                    }
                }
            }
        
        # Generate reasoning
        reasoning = self._generate_reasoning(
            recommended_side, recommended_prob, market_prob, edge, ev, kelly_fraction
        )
        
        return {
            'recommendation': 'bet',
            'match_id': match_id,
            'home_team': home_team,
            'away_team': away_team,
            'recommended_bet': recommended_side,
            'recommended_odds': recommended_odds,
            'model_probability': recommended_prob,
            'market_probability': market_prob,
            'edge': edge,
            'expected_value': ev,
            'kelly_fraction': kelly_fraction,
            'recommended_stake': recommended_stake,
            'confidence': confidence,
            'risk_level': risk_level,
            'reasoning': reasoning,
            'timestamp': datetime.now().isoformat(),
            'analysis': {
                'home_edge': home_edge,
                'away_edge': away_edge,
                'home_ev': home_ev,
                'away_ev': away_ev,
                'home_kelly': home_kelly,
                'away_kelly': away_kelly
            }
        }
    
    def _determine_confidence(self, home_prob: float, away_prob: float, edge: float) -> str:
        """Determine confidence level based on model probabilities and edge"""
        # High confidence: strong model prediction and high edge
        if edge > 0.15 and (home_prob > 0.7 or away_prob > 0.7):
            return 'High'
        
        # Medium confidence: moderate edge or moderate model prediction
        elif edge > 0.08 or (home_prob > 0.6 or away_prob > 0.6):
            return 'Medium'
        
        # Low confidence: low edge and weak model prediction
        else:
            return 'Low'
    
    def _determine_risk_level(self, kelly_fraction: float, edge: float, confidence: str) -> str:
        """Determine risk level of the bet"""
        if kelly_fraction > 0.15 or edge > 0.20:
            return 'High'
        elif kelly_fraction > 0.08 or edge > 0.10:
            return 'Medium'
        else:
            return 'Low'
    
    def _generate_reasoning(self, side: str, model_prob: float, market_prob: float, 
                          edge: float, ev: float, kelly_fraction: float) -> str:
        """Generate human-readable reasoning for the bet"""
        team_side = "home" if side == "home" else "away"
        
        reasoning_parts = [
            f"Model predicts {team_side} team has {model_prob:.1%} win probability",
            f"Market implies {market_prob:.1%} probability",
            f"Edge: {edge:.1%} (model advantage over market)",
            f"Expected value: {ev:.3f} per $1 bet",
            f"Kelly fraction: {kelly_fraction:.1%} of bankroll"
        ]
        
        if edge > 0.15:
            reasoning_parts.append("Strong edge indicates good value")
        elif edge > 0.08:
            reasoning_parts.append("Moderate edge suggests reasonable value")
        else:
            reasoning_parts.append("Small edge, bet with caution")
        
        return ". ".join(reasoning_parts) + "."
    
    def analyze_multiple_matches(self, matches_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Analyze multiple matches and return recommendations"""
        recommendations = []
        
        for match_data in matches_data:
            try:
                analysis = self.analyze_match(
                    home_team=match_data['home_team'],
                    away_team=match_data['away_team'],
                    model_home_prob=match_data['model_home_prob'],
                    model_away_prob=match_data['model_away_prob'],
                    market_home_odds=match_data['market_home_odds'],
                    market_away_odds=match_data['market_away_odds'],
                    match_id=match_data.get('match_id')
                )
                recommendations.append(analysis)
                
            except Exception as e:
                logger.error(f"Failed to analyze match: {e}")
                recommendations.append({
                    'recommendation': 'error',
                    'error': str(e),
                    'match_data': match_data
                })
        
        return recommendations
    
    def get_betting_summary(self, recommendations: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate summary of betting recommendations"""
        total_matches = len(recommendations)
        bet_recommendations = [r for r in recommendations if r.get('recommendation') == 'bet']
        no_bet_recommendations = [r for r in recommendations if r.get('recommendation') == 'no_bet']
        
        if not bet_recommendations:
            return {
                'total_matches': total_matches,
                'bet_recommendations': 0,
                'no_bet_recommendations': total_matches,
                'total_recommended_stake': 0,
                'average_edge': 0,
                'average_ev': 0,
                'summary': 'No betting opportunities found'
            }
        
        # Calculate summary statistics
        total_stake = sum(r.get('recommended_stake', 0) for r in bet_recommendations)
        average_edge = np.mean([r.get('edge', 0) for r in bet_recommendations])
        average_ev = np.mean([r.get('expected_value', 0) for r in bet_recommendations])
        
        # Risk distribution
        risk_levels = [r.get('risk_level', 'Unknown') for r in bet_recommendations]
        risk_distribution = {level: risk_levels.count(level) for level in set(risk_levels)}
        
        return {
            'total_matches': total_matches,
            'bet_recommendations': len(bet_recommendations),
            'no_bet_recommendations': len(no_bet_recommendations),
            'total_recommended_stake': total_stake,
            'average_edge': average_edge,
            'average_ev': average_ev,
            'risk_distribution': risk_distribution,
            'summary': f"Found {len(bet_recommendations)} betting opportunities out of {total_matches} matches"
        }
    
    def update_bankroll(self, new_bankroll: float):
        """Update bankroll amount"""
        self.bankroll = new_bankroll
        logger.info(f"Bankroll updated to ${new_bankroll:,.2f}")
    
    def set_risk_profile(self, risk_profile: RiskProfile):
        """Update risk profile"""
        self.risk_profile = risk_profile
        logger.info(f"Risk profile updated to {risk_profile.value}")

def main():
    """Test the betting analyzer"""
    import logging
    logging.basicConfig(level=logging.INFO)
    
    # Test betting analyzer
    analyzer = BettingAnalyzer(bankroll=1000, risk_profile=RiskProfile.MODERATE)
    
    # Test single match analysis
    analysis = analyzer.analyze_match(
        home_team="Las Vegas Aces",
        away_team="Seattle Storm",
        model_home_prob=0.65,
        model_away_prob=0.35,
        market_home_odds=1.80,
        market_away_odds=2.10
    )
    
    print("Betting Analysis:")
    print(f"Recommendation: {analysis['recommendation']}")
    if analysis['recommendation'] == 'bet':
        print(f"Bet on: {analysis['recommended_bet']}")
        print(f"Odds: {analysis['recommended_odds']}")
        print(f"Edge: {analysis['edge']:.1%}")
        print(f"Expected Value: {analysis['expected_value']:.3f}")
        print(f"Recommended Stake: ${analysis['recommended_stake']:.2f}")
        print(f"Reasoning: {analysis['reasoning']}")

if __name__ == "__main__":
    main()


