#!/usr/bin/env python3
"""
Comprehensive Test Suite for NBA Prediction System with Odds
Tests all components including data fetching, feature engineering, ML predictions, and odds integration
"""

import os
import sys
import pytest
import tempfile
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
import pandas as pd
import json

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from nba_prediction_with_odds import NBAPredictionWithOdds, NBAPrediction
from nba_data_fetcher import EnhancedNBADataFetcher
from nba_feature_engineering import NBAFeatureEngineer
from nba_ml_trainer import NBAMLTrainer
from odds_manager import AdvancedOddsManager

class TestNBAPrediction:
    """Test cases for NBAPrediction dataclass"""
    
    def test_nba_prediction_creation(self):
        """Test creating an NBAPrediction object"""
        prediction = NBAPrediction(
            timestamp="2025-08-24T12:00:00Z",
            date="2025-08-25",
            home_team="Lakers",
            away_team="Warriors",
            predicted_winner="Lakers",
            winner_probability=0.65,
            over_under_161_5="Over",
            over_probability=0.60,
            under_probability=0.40,
            bookmaker_odds={"home_moneyline": 1.80, "away_moneyline": 2.10},
            game_id="12345",
            confidence_level="Medium"
        )
        
        assert prediction.home_team == "Lakers"
        assert prediction.away_team == "Warriors"
        assert prediction.predicted_winner == "Lakers"
        assert prediction.winner_probability == 0.65
        assert prediction.over_under_161_5 == "Over"
        assert prediction.confidence_level == "Medium"
    
    def test_nba_prediction_serialization(self):
        """Test that NBAPrediction can be converted to dict"""
        prediction = NBAPrediction(
            timestamp="2025-08-24T12:00:00Z",
            date="2025-08-25",
            home_team="Lakers",
            away_team="Warriors",
            predicted_winner="Lakers",
            winner_probability=0.65,
            over_under_161_5="Over",
            over_probability=0.60,
            under_probability=0.40,
            bookmaker_odds={"home_moneyline": 1.80},
            game_id="12345",
            confidence_level="Medium"
        )
        
        prediction_dict = prediction.__dict__
        assert isinstance(prediction_dict, dict)
        assert prediction_dict["home_team"] == "Lakers"
        assert prediction_dict["winner_probability"] == 0.65

class TestNBAPredictionWithOdds:
    """Test cases for NBAPredictionWithOdds class"""
    
    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory for testing"""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def mock_components(self):
        """Mock all external components"""
        with patch('nba_prediction_with_odds.EnhancedNBADataFetcher') as mock_fetcher, \
             patch('nba_prediction_with_odds.NBAFeatureEngineer') as mock_feature, \
             patch('nba_prediction_with_odds.NBAMLTrainer') as mock_trainer, \
             patch('nba_prediction_with_odds.AdvancedOddsManager') as mock_odds:
            
            # Setup mocks
            mock_fetcher.return_value = Mock()
            mock_feature.return_value = Mock()
            mock_trainer.return_value = Mock()
            mock_odds.return_value = Mock()
            
            yield {
                'fetcher': mock_fetcher.return_value,
                'feature': mock_feature.return_value,
                'trainer': mock_trainer.return_value,
                'odds': mock_odds.return_value
            }
    
    @pytest.fixture
    def prediction_system(self, temp_dir, mock_components):
        """Create NBAPredictionWithOdds instance for testing"""
        # Change to temp directory
        original_cwd = os.getcwd()
        os.chdir(temp_dir)
        
        try:
            system = NBAPredictionWithOdds()
            yield system
        finally:
            os.chdir(original_cwd)
    
    def test_initialization(self, prediction_system, mock_components):
        """Test system initialization"""
        assert prediction_system.data_fetcher is not None
        assert prediction_system.feature_engineer is not None
        assert prediction_system.ml_trainer is not None
        assert prediction_system.odds_manager is not None
        assert prediction_system.predictions_file is not None
    
    def test_directory_creation(self, prediction_system, temp_dir):
        """Test that required directories are created"""
        required_dirs = [
            "data/processed",
            "data/cache", 
            "reports",
            "models/nba",
            "logs"
        ]
        
        for dir_path in required_dirs:
            assert Path(dir_path).exists()
    
    def test_predictions_file_initialization(self, prediction_system, temp_dir):
        """Test that predictions file is properly initialized"""
        assert prediction_system.predictions_file.exists()
        
        with open(prediction_system.predictions_file, 'r') as f:
            data = json.load(f)
        
        assert "metadata" in data
        assert "predictions" in data
        assert data["predictions"] == []
        assert "created_at" in data["metadata"]
        assert data["metadata"]["version"] == "1.0.0"
    
    def test_confidence_level_determination(self, prediction_system):
        """Test confidence level determination logic"""
        assert prediction_system.determine_confidence_level(0.80) == "Very High"
        assert prediction_system.determine_confidence_level(0.70) == "High"
        assert prediction_system.determine_confidence_level(0.60) == "Medium"
        assert prediction_system.determine_confidence_level(0.50) == "Low"
        assert prediction_system.determine_confidence_level(0.30) == "Very Low"
    
    def test_get_nba_schedule(self, prediction_system, mock_components):
        """Test NBA schedule retrieval"""
        # Mock schedule data
        mock_schedule = pd.DataFrame({
            'id': [1, 2],
            'date': ['2025-08-25', '2025-08-26'],
            'home_team': [{'name': 'Lakers'}, {'name': 'Warriors'}],
            'visitor_team': [{'name': 'Warriors'}, {'name': 'Lakers'}],
            'league': ['NBA', 'NBA']
        })
        
        mock_components['fetcher'].get_schedule_for_date_range.return_value = mock_schedule
        
        start_date = datetime(2025, 8, 25)
        end_date = datetime(2025, 8, 26)
        
        schedule = prediction_system.get_nba_schedule(start_date, end_date)
        
        assert not schedule.empty
        assert len(schedule) == 2
        assert schedule.iloc[0]['home_team']['name'] == 'Lakers'
    
    def test_create_match_features(self, prediction_system, mock_components):
        """Test feature creation for matches"""
        # Mock feature data
        mock_features = {
            'home_team_strength': 0.7,
            'away_team_strength': 0.6,
            'home_advantage': 1.0
        }
        
        mock_components['feature'].create_match_features.return_value = mock_features
        
        features = prediction_system.create_match_features(
            home_team="Lakers",
            away_team="Warriors", 
            game_date=datetime(2025, 8, 25)
        )
        
        assert features == mock_features
        mock_components['feature'].create_match_features.assert_called_once()
    
    def test_predict_match_outcome(self, prediction_system, mock_components):
        """Test match outcome prediction"""
        # Mock prediction result
        mock_prediction = pd.DataFrame({
            'predicted_winner': ['Lakers'],
            'winner_probability': [0.65]
        })
        
        mock_components['trainer'].predict_winner.return_value = mock_prediction
        
        features = {'home_team_strength': 0.7, 'away_team_strength': 0.6}
        winner, probability = prediction_system.predict_match_outcome(features)
        
        assert winner == 'Lakers'
        assert probability == 0.65
    
    def test_predict_totals(self, prediction_system, mock_components):
        """Test totals prediction"""
        # Mock totals result
        mock_totals = pd.DataFrame({
            'over_under_prediction': ['Over'],
            'over_probability': [0.60],
            'under_probability': [0.40]
        })
        
        mock_components['trainer'].predict_totals.return_value = mock_totals
        
        features = {'home_team_strength': 0.7, 'away_team_strength': 0.6}
        prediction, over_prob, under_prob = prediction_system.predict_totals(features)
        
        assert prediction == 'Over'
        assert over_prob == 0.60
        assert under_prob == 0.40
    
    def test_get_bookmaker_odds(self, prediction_system, mock_components):
        """Test bookmaker odds retrieval"""
        # Mock odds data
        mock_odds = {
            'home_odds': 1.80,
            'away_odds': 2.10,
            'over_odds': 1.95,
            'under_odds': 1.85
        }
        
        mock_components['odds'].get_match_odds.return_value = mock_odds
        
        odds = prediction_system.get_bookmaker_odds(
            home_team="Lakers",
            away_team="Warriors",
            game_date=datetime(2025, 8, 25)
        )
        
        assert odds['home_moneyline'] == 1.80
        assert odds['away_moneyline'] == 2.10
        assert odds['over_161_5'] == 1.95
        assert odds['under_161_5'] == 1.85
        assert odds['odds_source'] == "The Odds API"
    
    def test_get_bookmaker_odds_fallback(self, prediction_system, mock_components):
        """Test odds fallback when API is unavailable"""
        # Mock no odds data
        mock_components['odds'].get_match_odds.return_value = None
        
        odds = prediction_system.get_bookmaker_odds(
            home_team="Lakers",
            away_team="Warriors",
            game_date=datetime(2025, 8, 25)
        )
        
        assert odds['home_moneyline'] == "NA"
        assert odds['away_moneyline'] == "NA"
        assert odds['over_161_5'] == "NA"
        assert odds['under_161_5'] == "NA"
        assert odds['odds_source'] == "NA"
    
    def test_create_prediction_object(self, prediction_system):
        """Test prediction object creation"""
        game_data = {
            'id': '12345',
            'date': '2025-08-25',
            'home_team': {'name': 'Lakers'},
            'visitor_team': {'name': 'Warriors'}
        }
        
        odds = {
            'home_moneyline': 1.80,
            'away_moneyline': 2.10
        }
        
        prediction = prediction_system.create_prediction_object(
            game_data=game_data,
            winner="Lakers",
            winner_prob=0.65,
            totals_pred="Over",
            over_prob=0.60,
            under_prob=0.40,
            odds=odds
        )
        
        assert prediction.home_team == "Lakers"
        assert prediction.away_team == "Warriors"
        assert prediction.predicted_winner == "Lakers"
        assert prediction.winner_probability == 0.65
        assert prediction.over_under_161_5 == "Over"
        assert prediction.confidence_level == "Medium"
        assert prediction.game_id == "12345"
    
    def test_save_prediction(self, prediction_system, temp_dir):
        """Test prediction saving to JSON file"""
        # Create a test prediction
        prediction = NBAPrediction(
            timestamp="2025-08-24T12:00:00Z",
            date="2025-08-25",
            home_team="Lakers",
            away_team="Warriors",
            predicted_winner="Lakers",
            winner_probability=0.65,
            over_under_161_5="Over",
            over_probability=0.60,
            under_probability=0.40,
            bookmaker_odds={"home_moneyline": 1.80},
            game_id="12345",
            confidence_level="Medium"
        )
        
        # Save prediction
        prediction_system.save_prediction(prediction)
        
        # Verify file was created and contains prediction
        assert prediction_system.predictions_file.exists()
        
        with open(prediction_system.predictions_file, 'r') as f:
            data = json.load(f)
        
        assert len(data["predictions"]) == 1
        assert data["predictions"][0]["home_team"] == "Lakers"
        assert data["predictions"][0]["away_team"] == "Warriors"
        assert "last_updated" in data["metadata"]
        assert data["metadata"]["total_predictions"] == 1
    
    def test_save_prediction_append_mode(self, prediction_system, temp_dir):
        """Test that predictions are appended, not overwritten"""
        # Create first prediction
        prediction1 = NBAPrediction(
            timestamp="2025-08-24T12:00:00Z",
            date="2025-08-25",
            home_team="Lakers",
            away_team="Warriors",
            predicted_winner="Lakers",
            winner_probability=0.65,
            over_under_161_5="Over",
            over_probability=0.60,
            under_probability=0.40,
            bookmaker_odds={"home_moneyline": 1.80},
            game_id="12345",
            confidence_level="Medium"
        )
        
        # Create second prediction
        prediction2 = NBAPrediction(
            timestamp="2025-08-24T13:00:00Z",
            date="2025-08-26",
            home_team="Celtics",
            away_team="Heat",
            predicted_winner="Celtics",
            winner_probability=0.70,
            over_under_161_5="Under",
            over_probability=0.40,
            under_probability=0.60,
            bookmaker_odds={"home_moneyline": 1.90},
            game_id="12346",
            confidence_level="High"
        )
        
        # Save both predictions
        prediction_system.save_prediction(prediction1)
        prediction_system.save_prediction(prediction2)
        
        # Verify both predictions are in file
        with open(prediction_system.predictions_file, 'r') as f:
            data = json.load(f)
        
        assert len(data["predictions"]) == 2
        assert data["metadata"]["total_predictions"] == 2
        assert data["predictions"][0]["home_team"] == "Lakers"
        assert data["predictions"][1]["home_team"] == "Celtics"
    
    def test_get_predictions_summary(self, prediction_system, temp_dir):
        """Test predictions summary generation"""
        # Create and save some test predictions
        predictions = [
            NBAPrediction(
                timestamp="2025-08-24T12:00:00Z",
                date="2025-08-25",
                home_team="Lakers",
                away_team="Warriors",
                predicted_winner="Lakers",
                winner_probability=0.65,
                over_under_161_5="Over",
                over_probability=0.60,
                under_probability=0.40,
                bookmaker_odds={"home_moneyline": 1.80},
                game_id="12345",
                confidence_level="Medium"
            ),
            NBAPrediction(
                timestamp="2025-08-24T13:00:00Z",
                date="2025-08-26",
                home_team="Celtics",
                away_team="Heat",
                predicted_winner="Heat",
                winner_probability=0.70,
                over_under_161_5="Under",
                over_probability=0.40,
                under_probability=0.60,
                bookmaker_odds={"home_moneyline": 1.90},
                game_id="12346",
                confidence_level="High"
            )
        ]
        
        for prediction in predictions:
            prediction_system.save_prediction(prediction)
        
        # Get summary
        summary = prediction_system.get_predictions_summary()
        
        assert summary["total_predictions"] == 2
        assert summary["home_wins"] == 1
        assert summary["away_wins"] == 1
        assert summary["home_win_percentage"] == 50.0
        assert summary["over_predictions"] == 1
        assert summary["under_predictions"] == 1
        assert summary["over_percentage"] == 50.0
        assert summary["average_winner_probability"] == 0.675
    
    def test_get_predictions_summary_empty_file(self, prediction_system, temp_dir):
        """Test summary generation when no predictions exist"""
        summary = prediction_system.get_predictions_summary()
        
        assert "error" in summary
        assert summary["error"] == "No predictions found"
    
    def test_generate_predictions_for_date_range(self, prediction_system, mock_components):
        """Test complete prediction generation pipeline"""
        # Mock schedule data
        mock_schedule = pd.DataFrame({
            'id': ['12345'],
            'date': ['2025-08-25'],
            'home_team': [{'name': 'Lakers'}],
            'visitor_team': [{'name': 'Warriors'}],
            'league': ['NBA']
        })
        
        # Mock features
        mock_features = {
            'home_team_strength': 0.7,
            'away_team_strength': 0.6
        }
        
        # Mock predictions
        mock_winner_pred = pd.DataFrame({
            'predicted_winner': ['Lakers'],
            'winner_probability': [0.65]
        })
        
        mock_totals_pred = pd.DataFrame({
            'over_under_prediction': ['Over'],
            'over_probability': [0.60],
            'under_probability': [0.40]
        })
        
        # Mock odds
        mock_odds = {
            'home_odds': 1.80,
            'away_odds': 2.10
        }
        
        # Setup mocks
        mock_components['fetcher'].get_schedule_for_date_range.return_value = mock_schedule
        mock_components['feature'].create_match_features.return_value = mock_features
        mock_components['trainer'].predict_winner.return_value = mock_winner_pred
        mock_components['trainer'].predict_totals.return_value = mock_totals_pred
        mock_components['odds'].get_match_odds.return_value = mock_odds
        
        # Generate predictions
        start_date = datetime(2025, 8, 25)
        end_date = datetime(2025, 8, 25)
        
        predictions = prediction_system.generate_predictions_for_date_range(start_date, end_date)
        
        assert len(predictions) == 1
        assert predictions[0].home_team == "Lakers"
        assert predictions[0].away_team == "Warriors"
        assert predictions[0].predicted_winner == "Lakers"
        assert predictions[0].winner_probability == 0.65
        assert predictions[0].over_under_161_5 == "Over"
    
    def test_generate_predictions_no_schedule(self, prediction_system, mock_components):
        """Test prediction generation when no schedule is available"""
        # Mock empty schedule
        mock_components['fetcher'].get_schedule_for_date_range.return_value = pd.DataFrame()
        
        start_date = datetime(2025, 8, 25)
        end_date = datetime(2025, 8, 25)
        
        predictions = prediction_system.generate_predictions_for_date_range(start_date, end_date)
        
        assert len(predictions) == 0

class TestIntegration:
    """Integration tests for the complete system"""
    
    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory for integration testing"""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    def test_end_to_end_prediction_generation(self, temp_dir):
        """Test complete end-to-end prediction generation"""
        # Change to temp directory
        original_cwd = os.getcwd()
        os.chdir(temp_dir)
        
        try:
            # Mock all external dependencies
            with patch('nba_prediction_with_odds.EnhancedNBADataFetcher') as mock_fetcher, \
                 patch('nba_prediction_with_odds.NBAFeatureEngineer') as mock_feature, \
                 patch('nba_prediction_with_odds.NBAMLTrainer') as mock_trainer, \
                 patch('nba_prediction_with_odds.AdvancedOddsManager') as mock_odds:
                
                # Setup comprehensive mocks
                mock_fetcher.return_value.get_schedule_for_date_range.return_value = pd.DataFrame({
                    'id': ['12345', '12346'],
                    'date': ['2025-08-25', '2025-08-26'],
                    'home_team': [{'name': 'Lakers'}, {'name': 'Celtics'}],
                    'visitor_team': [{'name': 'Warriors'}, {'name': 'Heat'}],
                    'league': ['NBA', 'NBA']
                })
                
                mock_feature.return_value.create_match_features.return_value = {
                    'home_team_strength': 0.7,
                    'away_team_strength': 0.6
                }
                
                mock_trainer.return_value.load_models.return_value = True
                mock_trainer.return_value.predict_winner.return_value = pd.DataFrame({
                    'predicted_winner': ['Lakers', 'Celtics'],
                    'winner_probability': [0.65, 0.70]
                })
                mock_trainer.return_value.predict_totals.return_value = pd.DataFrame({
                    'over_under_prediction': ['Over', 'Under'],
                    'over_probability': [0.60, 0.40],
                    'under_probability': [0.40, 0.60]
                })
                
                mock_odds.return_value.get_match_odds.return_value = {
                    'home_odds': 1.80,
                    'away_odds': 2.10
                }
                
                # Initialize system
                system = NBAPredictionWithOdds()
                
                # Generate predictions
                start_date = datetime(2025, 8, 25)
                end_date = datetime(2025, 8, 26)
                
                predictions = system.generate_predictions_for_date_range(start_date, end_date)
                
                # Verify results
                assert len(predictions) == 2
                assert predictions[0].home_team == "Lakers"
                assert predictions[1].home_team == "Celtics"
                
                # Verify file was created
                assert system.predictions_file.exists()
                
                # Verify file contents
                with open(system.predictions_file, 'r') as f:
                    data = json.load(f)
                
                assert len(data["predictions"]) == 2
                assert data["metadata"]["total_predictions"] == 2
                
        finally:
            os.chdir(original_cwd)

if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])
