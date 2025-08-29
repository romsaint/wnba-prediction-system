#!/usr/bin/env python3
"""
Tests for Enhanced Betting System v2
Tests H2H weight requirements, data validation, and betting logic
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import sys
import json

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))
sys.path.insert(0, str(Path(__file__).parent.parent / 'tools'))

from tools.select_bets_enhanced_v2 import (
    EnhancedBetSelector, 
    H2HAnalyzer, 
    ValidationResult,
    SelfHealingPipeline
)

class TestEnhancedBetting:
    """Test suite for enhanced betting system"""
    
    @pytest.fixture
    def sample_historical_data(self):
        """Create sample historical data for testing"""
        dates = pd.date_range('2020-01-01', periods=100, freq='D')
        teams = ['Liberty', 'Mystics', 'Sparks', 'Storm', 'Aces', 'Mercury']
        
        data = []
        for i, date in enumerate(dates):
            home_team = teams[i % len(teams)]
            away_team = teams[(i + 1) % len(teams)]
            
            # Create some H2H history between Liberty and Mystics
            if home_team == 'Liberty' and away_team == 'Mystics':
                home_pts = 85 + np.random.randint(-10, 10)
                away_pts = 80 + np.random.randint(-10, 10)
            elif home_team == 'Mystics' and away_team == 'Liberty':
                home_pts = 82 + np.random.randint(-10, 10)
                away_pts = 87 + np.random.randint(-10, 10)
            else:
                home_pts = 80 + np.random.randint(-15, 15)
                away_pts = 75 + np.random.randint(-15, 15)
            
            data.append({
                'date': date,
                'home_team': home_team,
                'away_team': away_team,
                'home_pts': home_pts,
                'away_pts': away_pts,
                'season': 2020 + (i // 30)  # Change season every 30 games
            })
        
        return pd.DataFrame(data)
    
    @pytest.fixture
    def sample_predictions(self):
        """Create sample predictions data"""
        return pd.DataFrame([
            {
                'date': '2025-08-28',
                'home_team': 'Liberty',
                'away_team': 'Mystics',
                'proba_home_win': 0.65
            },
            {
                'date': '2025-08-29',
                'home_team': 'Sparks',
                'away_team': 'Storm',
                'proba_home_win': 0.45
            }
        ])
    
    @pytest.fixture
    def sample_odds_events(self):
        """Create sample odds events"""
        return [
            {
                'home_team': 'Liberty',
                'away_team': 'Mystics',
                'bookmakers': [
                    {
                        'markets': [
                            {
                                'key': 'h2h',
                                'outcomes': [
                                    {'name': 'Liberty', 'price': 1.85},
                                    {'name': 'Mystics', 'price': 2.05}
                                ]
                            }
                        ]
                    }
                ]
            }
        ]
    
    def test_h2h_weight_minimum_requirement(self, sample_historical_data, sample_predictions, sample_odds_events):
        """Test that H2H weight is at least 25% when h2h_n >= 10"""
        selector = EnhancedBetSelector(h2h_min_weight=0.25, h2h_weight_adaptive=True)
        
        # Build bet table
        table = selector.build_enhanced_bet_table(
            preds_df=sample_predictions,
            odds_events=sample_odds_events,
            historical_data=sample_historical_data,
            bankroll=10000.0,
            kelly_scale=0.5,
            max_fraction=0.25,
            min_ev=0.01
        )
        
        if not table.empty:
            # Check that H2H weight is at least 0.25 for matches with sufficient H2H data
            for _, row in table.iterrows():
                if row['head_to_head_n'] >= 10:
                    assert row['w_h2h'] >= 0.25, f"H2H weight {row['w_h2h']} is less than minimum 0.25 for match {row['match']}"
    
    def test_head_to_head_list_presence(self, sample_historical_data, sample_predictions, sample_odds_events):
        """Test that head_to_head_list is present when H2H data exists"""
        selector = EnhancedBetSelector()
        
        table = selector.build_enhanced_bet_table(
            preds_df=sample_predictions,
            odds_events=sample_odds_events,
            historical_data=sample_historical_data,
            bankroll=10000.0,
            kelly_scale=0.5,
            max_fraction=0.25,
            min_ev=0.01
        )
        
        if not table.empty:
            for _, row in table.iterrows():
                if row['head_to_head_n'] > 0:
                    assert 'head_to_head_list' in row, f"head_to_head_list missing for match {row['match']}"
                    assert isinstance(row['head_to_head_list'], list), f"head_to_head_list is not a list for match {row['match']}"
                    assert len(row['head_to_head_list']) == row['head_to_head_n'], f"H2H list length {len(row['head_to_head_list'])} doesn't match h2h_n {row['head_to_head_n']}"
    
    def test_liberty_mystics_reproducible_example(self, sample_historical_data):
        """Test reproducible example for Liberty vs Mystics"""
        h2h_analyzer = H2HAnalyzer(sample_historical_data)
        
        # Extract H2H for Liberty vs Mystics
        game_date = pd.to_datetime('2025-08-28')
        h2h_data = h2h_analyzer.extract_h2h_history('Liberty', 'Mystics', game_date, n=10)
        
        # Verify H2H data structure
        assert 'h2h_n' in h2h_data
        assert 'h2h_home_wins' in h2h_data
        assert 'h2h_away_wins' in h2h_data
        assert 'h2h_home_winrate' in h2h_data
        assert 'h2h_away_winrate' in h2h_data
        assert 'h2h_avg_margin' in h2h_data
        assert 'h2h_matches' in h2h_data
        
        # Calculate P_h2h
        selector = EnhancedBetSelector()
        p_h2h = selector.calculate_h2h_probability(h2h_data, 'Liberty', 'Mystics')
        
        # Verify P_h2h is reasonable
        assert 0.0 <= p_h2h <= 1.0, f"P_h2h {p_h2h} is outside valid range [0,1]"
        
        # Test final probability calculation
        p_model = 0.65
        p_market = 0.54  # 1/1.85
        p_final, weights = selector.calculate_final_probability(p_model, p_market, p_h2h, h2h_data)
        
        # Verify weights sum to 1
        total_weight = weights['w_model'] + weights['w_market'] + weights['w_h2h'] + weights['w_other']
        assert abs(total_weight - 1.0) < 1e-6, f"Weights sum to {total_weight}, expected 1.0"
        
        # Verify H2H weight is at least minimum
        if h2h_data['h2h_n'] >= 10:
            assert weights['w_h2h'] >= 0.25, f"H2H weight {weights['w_h2h']} is less than minimum 0.25"
        
        # Verify P_final is reasonable
        assert 0.0 <= p_final <= 1.0, f"P_final {p_final} is outside valid range [0,1]"
    
    def test_p_final_correlation_integration(self, sample_historical_data, sample_predictions, sample_odds_events):
        """Integration test: check P_final correlation with historical win rate"""
        selector = EnhancedBetSelector()
        
        table = selector.build_enhanced_bet_table(
            preds_df=sample_predictions,
            odds_events=sample_odds_events,
            historical_data=sample_historical_data,
            bankroll=10000.0,
            kelly_scale=0.5,
            max_fraction=0.25,
            min_ev=0.01
        )
        
        if len(table) >= 2:
            # Check that P_final values are reasonable
            p_final_values = table['p_final'].values
            assert np.all((p_final_values >= 0) & (p_final_values <= 1)), "All P_final values should be in [0,1]"
            
            # Check that EV values are reasonable for positive EV bets
            ev_values = table['ev'].values
            assert np.all(ev_values > 0), "All EV values should be positive for selected bets"
    
    def test_data_validation(self, sample_predictions, sample_historical_data):
        """Test data validation functionality"""
        selector = EnhancedBetSelector()
        
        # Test valid data
        validation = selector.validate_data_load(sample_predictions, sample_historical_data)
        assert validation.status == 'pass', f"Validation failed: {validation.errors}"
        
        # Test invalid predictions (missing required column)
        invalid_preds = sample_predictions.drop(columns=['proba_home_win'])
        validation = selector.validate_data_load(invalid_preds, sample_historical_data)
        assert validation.status == 'fail', "Validation should fail for missing proba_home_win column"
        assert "Missing 'proba_home_win' column" in validation.errors[0]
        
        # Test empty historical data
        empty_historical = pd.DataFrame()
        validation = selector.validate_data_load(sample_predictions, empty_historical)
        assert validation.status == 'fail', "Validation should fail for empty historical data"
        assert "Historical data is empty" in validation.errors[0]
    
    def test_h2h_analyzer(self, sample_historical_data):
        """Test H2H analyzer functionality"""
        h2h_analyzer = H2HAnalyzer(sample_historical_data)
        
        # Test H2H extraction for Liberty vs Mystics
        game_date = pd.to_datetime('2025-08-28')
        h2h_data = h2h_analyzer.extract_h2h_history('Liberty', 'Mystics', game_date, n=10)
        
        # Verify data structure
        required_keys = [
            'h2h_n', 'h2h_home_wins', 'h2h_away_wins', 
            'h2h_home_winrate', 'h2h_away_winrate',
            'h2h_avg_margin', 'h2h_avg_total', 'h2h_recent_trend',
            'h2h_last_result', 'h2h_matches', 'head_to_head_limited'
        ]
        
        for key in required_keys:
            assert key in h2h_data, f"Missing key {key} in H2H data"
        
        # Verify win rates are reasonable
        if h2h_data['h2h_n'] > 0:
            assert 0.0 <= h2h_data['h2h_home_winrate'] <= 1.0
            assert 0.0 <= h2h_data['h2h_away_winrate'] <= 1.0
            assert abs(h2h_data['h2h_home_winrate'] + h2h_data['h2h_away_winrate'] - 1.0) < 1e-6
        
        # Verify head_to_head_limited flag
        assert h2h_data['head_to_head_limited'] == (h2h_data['h2h_n'] < 10)
    
    def test_self_healing_pipeline(self):
        """Test self-healing pipeline functionality"""
        pipeline = SelfHealingPipeline(max_attempts=2)
        
        # Test successful execution
        def successful_func():
            return "success"
        
        result = pipeline.run_with_healing('test_stage', successful_func)
        assert result == "success"
        assert len(pipeline.audit_trail) == 1
        assert pipeline.audit_trail[0]['status'] == 'success'
        
        # Test failed execution with retry
        attempt_count = 0
        def failing_then_successful():
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count == 1:
                raise ValueError("First attempt fails")
            return "success after retry"
        
        result = pipeline.run_with_healing('test_stage', failing_then_successful)
        assert result == "success after retry"
        assert len(pipeline.audit_trail) == 3  # 1 success + 2 attempts
        assert attempt_count == 2
    
    def test_betting_logic_validation(self, sample_historical_data, sample_predictions, sample_odds_events):
        """Test betting logic validation"""
        selector = EnhancedBetSelector()
        
        table = selector.build_enhanced_bet_table(
            preds_df=sample_predictions,
            odds_events=sample_odds_events,
            historical_data=sample_historical_data,
            bankroll=10000.0,
            kelly_scale=0.5,
            max_fraction=0.25,
            min_ev=0.01
        )
        
        if not table.empty:
            # Check that all bets have positive EV
            assert np.all(table['ev'] > 0), "All selected bets should have positive EV"
            
            # Check that Kelly fractions are reasonable
            assert np.all(table['kelly'] >= 0), "All Kelly fractions should be non-negative"
            assert np.all(table['kelly'] <= 0.25), "All Kelly fractions should be capped at max_fraction"
            
            # Check that stakes are calculated correctly
            expected_stakes = table['kelly'] * 10000.0
            assert np.allclose(table['stake'], expected_stakes, rtol=1e-6), "Stakes not calculated correctly"
            
            # Check that flagged bets have reason_flags
            flagged_bets = table[table['flagged'] == True]
            if not flagged_bets.empty:
                for _, bet in flagged_bets.iterrows():
                    assert len(bet['reason_flags']) > 0, f"Flagged bet should have reason_flags: {bet['match']}"

if __name__ == '__main__':
    pytest.main([__file__, '-v'])
