#!/usr/bin/env python3
"""
Demo Enhanced WNBA Prediction System
Simplified version that works without trained models
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any
import pandas as pd
import logging
import random

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from odds_manager import AdvancedOddsManager

class DemoEnhancedSystem:
    """
    Demo version of the enhanced system that works without trained models
    """
    
    def __init__(self):
        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)
        
        # Initialize odds manager
        self.odds_manager = AdvancedOddsManager()
        
        # Create output directories
        self._create_directories()
        
        self.logger.info("Demo Enhanced System initialized")
    
    def _create_directories(self):
        """Create necessary output directories"""
        directories = [
            "data/processed",
            "reports"
        ]
        
        for directory in directories:
            Path(directory).mkdir(parents=True, exist_ok=True)
    
    def get_schedule_from_odds_api(self) -> pd.DataFrame:
        """Get schedule from The Odds API"""
        try:
            self.logger.info("Fetching schedule from The Odds API...")
            
            # Get odds data which includes schedule information
            odds_df = self.odds_manager.fetch_odds_comprehensive()
            
            if odds_df.empty:
                self.logger.warning("No matches found in The Odds API")
                return pd.DataFrame()
            
            # Convert odds data to schedule format
            schedule_data = []
            for _, row in odds_df.iterrows():
                try:
                    # Parse commence time
                    commence_time = pd.to_datetime(row['commence_time'])
                    
                    # Create schedule entry
                    schedule_entry = {
                        'date': commence_time.strftime('%Y-%m-%d'),
                        'datetime': commence_time,
                        'game_id': f"odds_{hash(row['commence_time'] + row['home_team'] + row['away_team'])}",
                        'scheduled_time': row['commence_time'],
                        'home_team': row['home_team'],
                        'away_team': row['away_team'],
                        'venue': 'Unknown',
                        'status': 'scheduled'
                    }
                    schedule_data.append(schedule_entry)
                    
                except Exception as e:
                    self.logger.warning(f"Failed to process odds row: {e}")
                    continue
            
            if schedule_data:
                df = pd.DataFrame(schedule_data)
                df = df.sort_values(['datetime', 'scheduled_time'])
                self.logger.info(f"Created schedule with {len(df)} matches from The Odds API")
                return df
            else:
                return pd.DataFrame()
                
        except Exception as e:
            self.logger.error(f"Failed to create schedule: {e}")
            return pd.DataFrame()
    
    def generate_demo_predictions(self, schedule: pd.DataFrame) -> List[Dict[str, Any]]:
        """Generate demo predictions for all matches"""
        predictions = []
        
        for _, match in schedule.iterrows():
            try:
                match_data = {
                    'home_team': match['home_team'],
                    'away_team': match['away_team'],
                    'date': match['date'],
                    'venue': match.get('venue', 'Unknown'),
                    'scheduled_time': match.get('scheduled_time')
                }
                
                # Generate demo AI prediction
                ai_prediction = self._generate_demo_ai_prediction(match_data)
                
                # Generate demo total points prediction
                totals_prediction = self._generate_demo_totals_prediction(match_data)
                
                # Combine predictions
                combined_prediction = {
                    'match_info': match_data,
                    'ai_prediction': ai_prediction,
                    'totals_prediction': totals_prediction,
                    'timestamp': datetime.now().isoformat()
                }
                
                predictions.append(combined_prediction)
                
            except Exception as e:
                self.logger.error(f"Failed to generate prediction for {match['home_team']} vs {match['away_team']}: {e}")
                continue
        
        return predictions
    
    def _generate_demo_ai_prediction(self, match_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a demo AI prediction"""
        home_team = match_data.get('home_team')
        away_team = match_data.get('away_team')
        
        # Simple random prediction for demonstration
        home_prob = random.uniform(0.4, 0.6)
        away_prob = 1 - home_prob
        
        if home_prob > away_prob:
            predicted_winner = home_team
            probability = home_prob
        else:
            predicted_winner = away_team
            probability = away_prob
        
        return {
            'predicted_winner': predicted_winner,
            'probability': round(probability, 3),
            'confidence': random.choice(['High', 'Medium', 'Low']),
            'home_team_probability': round(home_prob, 3),
            'away_team_probability': round(away_prob, 3),
            'note': 'Demo prediction - model not available'
        }
    
    def _generate_demo_totals_prediction(self, match_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a demo total points prediction"""
        home_team = match_data.get('home_team')
        away_team = match_data.get('away_team')
        
        # Generate realistic total points prediction
        base_total = random.uniform(150, 175)
        
        # Home team points (slightly higher due to home advantage)
        home_points = base_total * 0.52 + random.uniform(-5, 5)
        
        # Away team points
        away_points = base_total * 0.48 + random.uniform(-5, 5)
        
        # Ensure total adds up
        total_points = home_points + away_points
        
        # Calculate probabilities for different ranges
        total_probabilities = self._calculate_demo_total_probabilities(total_points)
        home_probabilities = self._calculate_demo_team_probabilities(home_points)
        away_probabilities = self._calculate_demo_team_probabilities(away_points)
        
        return {
            'match_info': {
                'home_team': home_team,
                'away_team': away_team,
                'date': match_data.get('date'),
                'venue': match_data.get('venue')
            },
            'predictions': {
                'total_points': round(total_points, 1),
                'home_team_points': round(home_points, 1),
                'away_team_points': round(away_points, 1)
            },
            'total_probabilities': total_probabilities,
            'home_team_probabilities': home_probabilities,
            'away_team_probabilities': away_probabilities,
            'confidence': random.choice(['High', 'Medium', 'Low'])
        }
    
    def _calculate_demo_total_probabilities(self, predicted_total: float) -> Dict[str, float]:
        """Calculate demo probabilities for different total ranges"""
        ranges = {
            'under_150': 150,
            'under_155': 155,
            'under_160': 160,
            'under_161_5': 161.5,  # Focus line
            'under_165': 165,
            'under_170': 170,
            'over_150': 150,
            'over_155': 155,
            'over_160': 160,
            'over_161_5': 161.5,  # Focus line
            'over_165': 165,
            'over_170': 170
        }
        
        probabilities = {}
        
        for range_name, threshold in ranges.items():
            if range_name.startswith('under'):
                # Probability of going under the threshold
                if predicted_total < threshold:
                    prob = random.uniform(0.6, 0.9)  # High probability
                else:
                    prob = random.uniform(0.1, 0.4)  # Low probability
                probabilities[range_name] = round(prob, 3)
            else:
                # Probability of going over the threshold
                if predicted_total > threshold:
                    prob = random.uniform(0.6, 0.9)  # High probability
                else:
                    prob = random.uniform(0.1, 0.4)  # Low probability
                probabilities[range_name] = round(prob, 3)
        
        return probabilities
    
    def _calculate_demo_team_probabilities(self, predicted_points: float) -> Dict[str, float]:
        """Calculate demo probabilities for team-specific point ranges"""
        ranges = {
            'under_70': 70,
            'under_75': 75,
            'under_80': 80,
            'under_85': 85,
            'under_90': 90,
            'over_70': 70,
            'over_75': 75,
            'over_80': 80,
            'over_85': 85,
            'over_90': 90
        }
        
        probabilities = {}
        
        for range_name, threshold in ranges.items():
            if range_name.startswith('under'):
                if predicted_points < threshold:
                    prob = random.uniform(0.6, 0.9)
                else:
                    prob = random.uniform(0.1, 0.4)
                probabilities[range_name] = round(prob, 3)
            else:
                if predicted_points > threshold:
                    prob = random.uniform(0.6, 0.9)
                else:
                    prob = random.uniform(0.1, 0.4)
                probabilities[range_name] = round(prob, 3)
        
        return probabilities
    
    def save_predictions(self, predictions: List[Dict[str, Any]], filename: str = None):
        """Save predictions to CSV and generate reports"""
        if not predictions:
            self.logger.warning("No predictions to save")
            return
        
        # Create timestamp for filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if filename is None:
            filename = f"demo_enhanced_predictions_{timestamp}"
        
        # Save detailed predictions to CSV
        csv_path = f"data/processed/{filename}.csv"
        self._save_predictions_csv(predictions, csv_path)
        
        # Generate markdown report
        report_path = f"reports/{filename}_report.md"
        self._generate_markdown_report(predictions, report_path)
        
        # Save live recommendations
        self._save_live_recommendations(predictions)
        
        self.logger.info(f"Predictions saved to {csv_path} and {report_path}")
    
    def _save_predictions_csv(self, predictions: List[Dict[str, Any]], filepath: str):
        """Save predictions to CSV format"""
        rows = []
        
        for pred in predictions:
            match_info = pred['match_info']
            ai_pred = pred.get('ai_prediction', {})
            totals_pred = pred.get('totals_prediction', {})
            
            row = {
                'date': match_info.get('date'),
                'time': match_info.get('scheduled_time'),
                'home_team': match_info.get('home_team'),
                'away_team': match_info.get('away_team'),
                'venue': match_info.get('venue'),
                'ai_winner': ai_pred.get('predicted_winner'),
                'ai_probability': ai_pred.get('probability'),
                'ai_confidence': ai_pred.get('confidence'),
                'predicted_total': totals_pred.get('predictions', {}).get('total_points'),
                'home_points': totals_pred.get('predictions', {}).get('home_team_points'),
                'away_points': totals_pred.get('predictions', {}).get('away_team_points'),
                'under_161_5_prob': totals_pred.get('total_probabilities', {}).get('under_161_5'),
                'over_161_5_prob': totals_pred.get('total_probabilities', {}).get('over_161_5'),
                'timestamp': pred.get('timestamp')
            }
            rows.append(row)
        
        df = pd.DataFrame(rows)
        df.to_csv(filepath, index=False)
    
    def _generate_markdown_report(self, predictions: List[Dict[str, Any]], filepath: str):
        """Generate a comprehensive markdown report"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        report = f"""# Demo Enhanced WNBA Predictions Report
Generated: {timestamp}

## Summary
Total matches analyzed: {len(predictions)}

**Note:** This is a demo version using simulated predictions. For production use, train the ML models.

## Match Predictions

"""
        
        for pred in predictions:
            match_info = pred['match_info']
            ai_pred = pred.get('ai_prediction', {})
            totals_pred = pred.get('totals_prediction', {})
            
            report += f"""### {match_info.get('away_team')} @ {match_info.get('home_team')}
**Date:** {match_info.get('date')}  
**Venue:** {match_info.get('venue')}

#### AI Prediction
- **Predicted Winner:** {ai_pred.get('predicted_winner', 'N/A')}
- **Probability:** {ai_pred.get('probability', 'N/A')}
- **Confidence:** {ai_pred.get('confidence', 'N/A')}

#### Total Points Prediction
- **Predicted Total:** {totals_pred.get('predictions', {}).get('total_points', 'N/A')} points
- **Home Team Points:** {totals_pred.get('predictions', {}).get('home_team_points', 'N/A')} points
- **Away Team Points:** {totals_pred.get('predictions', {}).get('away_team_points', 'N/A')} points

#### Under/Over Probabilities
- **Under 161.5:** {totals_pred.get('total_probabilities', {}).get('under_161_5', 'N/A')}
- **Over 161.5:** {totals_pred.get('total_probabilities', {}).get('over_161_5', 'N/A')}

---
"""
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(report)
    
    def _save_live_recommendations(self, predictions: List[Dict[str, Any]]):
        """Save live recommendations for immediate use"""
        rows = []
        
        for pred in predictions:
            match_info = pred['match_info']
            ai_pred = pred.get('ai_prediction', {})
            totals_pred = pred.get('totals_prediction', {})
            
            # Create recommendation row
            row = {
                'commence_time': match_info.get('scheduled_time', ''),
                'game': f"{match_info.get('away_team')} @ {match_info.get('home_team')}",
                'ai_winner': ai_pred.get('predicted_winner', ''),
                'ai_prob': ai_pred.get('probability', 0),
                'predicted_total': totals_pred.get('predictions', {}).get('total_points', 0),
                'under_161_5_prob': totals_pred.get('total_probabilities', {}).get('under_161_5', 0),
                'over_161_5_prob': totals_pred.get('total_probabilities', {}).get('over_161_5', 0),
                'confidence': ai_pred.get('confidence', 'Low')
            }
            rows.append(row)
        
        df = pd.DataFrame(rows)
        df.to_csv('data/processed/live_recommendations.csv', index=False)
        
        # Update live report
        self._update_live_report(predictions)
    
    def _update_live_report(self, predictions: List[Dict[str, Any]]):
        """Update the live recommendations report"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        report = f"""# Live WNBA Recommendations (Demo Enhanced System)
Generated: {timestamp}

**Note:** This is a demo version using simulated predictions. For production use, train the ML models.

## Match Predictions

| Date | Game | AI Winner | Prob | Total | Under 161.5 | Over 161.5 | Conf |
|------|------|-----------|------|-------|-------------|------------|------|
"""
        
        for pred in predictions:
            match_info = pred['match_info']
            ai_pred = pred.get('ai_prediction', {})
            totals_pred = pred.get('totals_prediction', {})
            
            date = match_info.get('date', 'N/A')
            game = f"{match_info.get('away_team')} @ {match_info.get('home_team')}"
            winner = ai_pred.get('predicted_winner', 'N/A')
            prob = f"{ai_pred.get('probability', 0):.3f}" if ai_pred.get('probability') else 'N/A'
            total = f"{totals_pred.get('predictions', {}).get('total_points', 0):.1f}" if totals_pred.get('predictions', {}).get('total_points') else 'N/A'
            under_prob = f"{totals_pred.get('total_probabilities', {}).get('under_161_5', 0):.3f}" if totals_pred.get('total_probabilities', {}).get('under_161_5') else 'N/A'
            over_prob = f"{totals_pred.get('total_probabilities', {}).get('over_161_5', 0):.3f}" if totals_pred.get('total_probabilities', {}).get('over_161_5') else 'N/A'
            confidence = ai_pred.get('confidence', 'Low')
            
            report += f"| {date} | {game} | {winner} | {prob} | {total} | {under_prob} | {over_prob} | {confidence} |\n"
        
        with open('reports/live_report.md', 'w', encoding='utf-8') as f:
            f.write(report)
    
    def run_demo_predictions(self):
        """Main method to run demo predictions"""
        try:
            self.logger.info("Starting demo enhanced WNBA predictions...")
            
            # Get schedule from The Odds API
            schedule = self.get_schedule_from_odds_api()
            
            if schedule.empty:
                self.logger.error("No matches found from The Odds API")
                return
            
            # Generate predictions
            self.logger.info("Generating demo predictions for all matches...")
            predictions = self.generate_demo_predictions(schedule)
            
            if not predictions:
                self.logger.error("No predictions generated")
                return
            
            # Save results
            self.save_predictions(predictions)
            
            self.logger.info(f"Successfully generated demo predictions for {len(predictions)} matches")
            
        except Exception as e:
            self.logger.error(f"Failed to run demo predictions: {e}")
            raise

def main():
    """Main execution function"""
    try:
        # Initialize system
        system = DemoEnhancedSystem()
        
        # Run demo predictions
        system.run_demo_predictions()
        
        print("Demo Enhanced WNBA prediction system completed successfully!")
        
    except Exception as e:
        print(f"System failed: {e}")
        logging.error(f"System failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
