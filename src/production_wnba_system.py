#!/usr/bin/env python3
"""
Production WNBA Prediction System
Main interface for the complete WNBA prediction and betting analysis system
"""

import os
import sys
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import logging
from pathlib import Path
import argparse
import json

# Import production modules
from production_sportradar_client import ProductionSportradarClient
from production_odds_client import ProductionOddsClient
from production_oddsportal_scraper import ProductionOddsPortalScraper
from production_prediction_models import EnsemblePredictor
from production_betting_analysis import BettingAnalyzer, RiskProfile

logger = logging.getLogger(__name__)

class ProductionWNBASystem:
    """
    Production WNBA prediction system with real data sources
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        
        # Initialize data sources
        self.sportradar_client = None
        self.odds_client = None
        self.oddsportal_scraper = None
        
        # Initialize models
        self.predictor = EnsemblePredictor()
        self.betting_analyzer = BettingAnalyzer(
            bankroll=self.config.get('bankroll', 1000),
            risk_profile=RiskProfile(self.config.get('risk_profile', 'moderate'))
        )
        
        # Data storage
        self.data_dir = Path(self.config.get('data_dir', 'data'))
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # Setup logging
        self._setup_logging()
        
    def _setup_logging(self):
        """Setup logging configuration"""
        log_level = self.config.get('log_level', 'INFO')
        log_file = self.config.get('log_file', 'logs/wnba_system.log')
        
        # Create logs directory
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        
        # Configure logging
        logging.basicConfig(
            level=getattr(logging, log_level.upper()),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler(sys.stdout)
            ]
        )
        
        logger.info("WNBA Production System initialized")
    
    def initialize_data_sources(self):
        """Initialize all data source clients"""
        logger.info("Initializing data sources")
        
        try:
            # Initialize Sportradar client
            self.sportradar_client = ProductionSportradarClient()
            logger.info("✅ Sportradar client initialized")
            
            # Initialize odds client
            self.odds_client = ProductionOddsClient()
            logger.info("✅ Odds client initialized")
            
            # Initialize OddsPortal scraper
            self.oddsportal_scraper = ProductionOddsPortalScraper(headless=True)
            logger.info("✅ OddsPortal scraper initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize data sources: {e}")
            raise
    
    def fetch_historical_data(self, years: List[int]) -> pd.DataFrame:
        """Fetch historical WNBA data for training"""
        logger.info(f"Fetching historical data for years: {years}")
        
        all_matches = []
        
        for year in years:
            try:
                logger.info(f"Fetching data for {year}")
                
                # Get season schedule
                schedule = self.sportradar_client.get_season_schedule(year)
                
                if not schedule.empty:
                    # Get detailed data for each game
                    for _, game in schedule.iterrows():
                        game_id = game.get('game_id')
                        if game_id:
                            # Get game summary for player stats
                            summary = self.sportradar_client.get_game_summary(game_id)
                            
                            if summary:
                                match_data = self._extract_match_data(summary, game)
                                if match_data:
                                    all_matches.append(match_data)
                
                logger.info(f"Fetched {len([m for m in all_matches if m.get('year') == year])} matches for {year}")
                
            except Exception as e:
                logger.error(f"Failed to fetch data for {year}: {e}")
                continue
        
        if all_matches:
            matches_df = pd.DataFrame(all_matches)
            logger.info(f"Total historical matches: {len(matches_df)}")
            return matches_df
        else:
            logger.warning("No historical data fetched")
            return pd.DataFrame()
    
    def _extract_match_data(self, summary: Dict[str, Any], game_info: pd.Series) -> Optional[Dict[str, Any]]:
        """Extract match data from Sportradar summary"""
        try:
            # Extract basic game info
            home_team = summary.get('home', {}).get('name', '')
            away_team = summary.get('away', {}).get('name', '')
            
            if not home_team or not away_team:
                return None
            
            # Extract scores
            home_score = summary.get('home', {}).get('points', 0)
            away_score = summary.get('away', {}).get('points', 0)
            
            # Determine winner
            home_win = 1 if home_score > away_score else 0
            
            # Extract date
            scheduled = game_info.get('scheduled', '')
            if scheduled:
                try:
                    from dateutil import parser
                    game_date = parser.parse(scheduled).strftime('%Y-%m-%d')
                except:
                    game_date = game_info.get('date', '')
            else:
                game_date = game_info.get('date', '')
            
            return {
                'date': game_date,
                'home_team': home_team,
                'away_team': away_team,
                'home_pts': home_score,
                'away_pts': away_score,
                'home_win': home_win,
                'game_id': game_info.get('game_id', ''),
                'year': int(game_date.split('-')[0]) if game_date else None,
                'source': 'sportradar'
            }
            
        except Exception as e:
            logger.warning(f"Failed to extract match data: {e}")
            return None
    
    def fetch_current_odds(self) -> pd.DataFrame:
        """Fetch current WNBA odds"""
        logger.info("Fetching current odds")
        
        try:
            odds_df = self.odds_client.get_wnba_odds()
            logger.info(f"Fetched {len(odds_df)} current odds")
            return odds_df
        except Exception as e:
            logger.error(f"Failed to fetch current odds: {e}")
            return pd.DataFrame()
    
    def fetch_historical_odds(self, years: List[int]) -> pd.DataFrame:
        """Fetch historical odds from OddsPortal"""
        logger.info(f"Fetching historical odds for years: {years}")
        
        try:
            with self.oddsportal_scraper as scraper:
                odds_df = scraper.scrape_multiple_years(years)
                
                if not odds_df.empty:
                    # Save historical odds
                    odds_file = self.data_dir / 'historical_odds' / 'wnba_historical_odds.parquet'
                    odds_file.parent.mkdir(parents=True, exist_ok=True)
                    odds_df.to_parquet(odds_file, index=False)
                    logger.info(f"Saved {len(odds_df)} historical odds to {odds_file}")
                
                return odds_df
                
        except Exception as e:
            logger.error(f"Failed to fetch historical odds: {e}")
            return pd.DataFrame()
    
    def train_models(self, matches_df: pd.DataFrame, team_stats_df: pd.DataFrame = None):
        """Train prediction models"""
        logger.info("Training prediction models")
        
        try:
            self.predictor.fit(matches_df, team_stats_df)
            
            # Save trained models
            model_dir = self.data_dir / 'models'
            self.predictor.save_models(str(model_dir))
            
            logger.info("✅ Models trained and saved successfully")
            
        except Exception as e:
            logger.error(f"Failed to train models: {e}")
            raise
    
    def load_models(self, model_dir: str = None):
        """Load pre-trained models"""
        if model_dir is None:
            model_dir = str(self.data_dir / 'models')
        
        try:
            self.predictor.load_models(model_dir)
            logger.info("✅ Models loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load models: {e}")
            raise
    
    def predict_upcoming_games(self, upcoming_games: pd.DataFrame) -> List[Dict[str, Any]]:
        """Predict upcoming games"""
        logger.info(f"Predicting {len(upcoming_games)} upcoming games")
        
        predictions = []
        
        for _, game in upcoming_games.iterrows():
            try:
                home_team = game['home_team']
                away_team = game['away_team']
                
                # Get prediction
                prediction = self.predictor.predict_probability(home_team, away_team)
                
                # Get odds if available
                market_home_odds = game.get('best_home_odds', 0)
                market_away_odds = game.get('best_away_odds', 0)
                
                # Analyze betting opportunity
                betting_analysis = self.betting_analyzer.analyze_match(
                    home_team=home_team,
                    away_team=away_team,
                    model_home_prob=prediction['home_probability'],
                    model_away_prob=prediction['away_probability'],
                    market_home_odds=market_home_odds,
                    market_away_odds=market_away_odds,
                    match_id=game.get('event_id', '')
                )
                
                # Combine prediction and betting analysis
                combined_result = {
                    'match_id': game.get('event_id', ''),
                    'date': game.get('commence_time', ''),
                    'home_team': home_team,
                    'away_team': away_team,
                    'prediction': prediction,
                    'betting_analysis': betting_analysis,
                    'market_odds': {
                        'home_odds': market_home_odds,
                        'away_odds': market_away_odds
                    }
                }
                
                predictions.append(combined_result)
                
            except Exception as e:
                logger.error(f"Failed to predict game {game.get('event_id', 'unknown')}: {e}")
                continue
        
        logger.info(f"Generated {len(predictions)} predictions")
        return predictions
    
    def generate_report(self, predictions: List[Dict[str, Any]], output_file: str = None) -> str:
        """Generate comprehensive prediction report"""
        logger.info("Generating prediction report")
        
        if output_file is None:
            output_file = self.data_dir / 'reports' / f'wnba_predictions_{datetime.now().strftime("%Y%m%d_%H%M%S")}.md'
        
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Generate report content
        report_content = self._create_report_content(predictions)
        
        # Write report
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(report_content)
        
        logger.info(f"Report saved to {output_path}")
        return str(output_path)
    
    def _create_report_content(self, predictions: List[Dict[str, Any]]) -> str:
        """Create markdown report content"""
        report_lines = [
            "# WNBA Prediction Report",
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "## Summary",
            f"Total Games Analyzed: {len(predictions)}",
            ""
        ]
        
        # Count betting recommendations
        bet_recommendations = [p for p in predictions if p['betting_analysis'].get('recommendation') == 'bet']
        no_bet_recommendations = [p for p in predictions if p['betting_analysis'].get('recommendation') == 'no_bet']
        
        report_lines.extend([
            f"Betting Opportunities: {len(bet_recommendations)}",
            f"No Bet Recommendations: {len(no_bet_recommendations)}",
            ""
        ])
        
        # Betting summary
        if bet_recommendations:
            total_stake = sum(r['betting_analysis'].get('recommended_stake', 0) for r in bet_recommendations)
            avg_edge = np.mean([r['betting_analysis'].get('edge', 0) for r in bet_recommendations])
            
            report_lines.extend([
                f"Total Recommended Stake: ${total_stake:.2f}",
                f"Average Edge: {avg_edge:.1%}",
                ""
            ])
        
        # Individual game predictions
        report_lines.extend([
            "## Game Predictions",
            ""
        ])
        
        for pred in predictions:
            game_info = f"**{pred['away_team']} @ {pred['home_team']}**"
            if pred['date']:
                game_info += f" - {pred['date']}"
            
            report_lines.extend([
                f"### {game_info}",
                ""
            ])
            
            # Prediction details
            prediction = pred['prediction']
            report_lines.extend([
                f"- **Model Prediction**: {prediction['home_probability']:.1%} home, {prediction['away_probability']:.1%} away",
                f"- **Confidence**: {prediction['confidence']}",
                f"- **Model Used**: {prediction['model_used']}",
                ""
            ])
            
            # Betting analysis
            betting = pred['betting_analysis']
            if betting['recommendation'] == 'bet':
                report_lines.extend([
                    f"### Betting Recommendation: **{betting['recommended_bet'].upper()}**",
                    f"- **Odds**: {betting['recommended_odds']:.2f}",
                    f"- **Edge**: {betting['edge']:.1%}",
                    f"- **Expected Value**: {betting['expected_value']:.3f}",
                    f"- **Recommended Stake**: ${betting['recommended_stake']:.2f}",
                    f"- **Risk Level**: {betting['risk_level']}",
                    f"- **Reasoning**: {betting['reasoning']}",
                    ""
                ])
            else:
                report_lines.extend([
                    f"### Betting Recommendation: **NO BET**",
                    f"- **Reason**: {betting['reasoning']}",
                    ""
                ])
        
        return "\n".join(report_lines)
    
    def run_full_pipeline(self, years: List[int] = None, predict_upcoming: bool = True):
        """Run the complete prediction pipeline"""
        logger.info("Starting full WNBA prediction pipeline")
        
        try:
            # Initialize data sources
            self.initialize_data_sources()
            
            # Set default years if not provided
            if years is None:
                current_year = datetime.now().year
                years = [current_year - 1, current_year]
            
            # Fetch historical data
            historical_matches = self.fetch_historical_data(years)
            
            if historical_matches.empty:
                logger.error("No historical data available for training")
                return
            
            # Train models
            self.train_models(historical_matches)
            
            if predict_upcoming:
                # Fetch current odds
                current_odds = self.fetch_current_odds()
                
                if not current_odds.empty:
                    # Predict upcoming games
                    predictions = self.predict_upcoming_games(current_odds)
                    
                    # Generate report
                    report_file = self.generate_report(predictions)
                    logger.info(f"✅ Full pipeline completed. Report: {report_file}")
                else:
                    logger.warning("No current odds available for predictions")
            else:
                logger.info("✅ Training completed. Skipping predictions.")
                
        except Exception as e:
            logger.error(f"Pipeline failed: {e}")
            raise
        finally:
            # Cleanup
            if self.oddsportal_scraper:
                self.oddsportal_scraper.close()

def main():
    """Main CLI interface"""
    parser = argparse.ArgumentParser(description='WNBA Production Prediction System')
    parser.add_argument('--years', nargs='+', type=int, help='Years to fetch historical data')
    parser.add_argument('--predict', action='store_true', help='Generate predictions for upcoming games')
    parser.add_argument('--config', type=str, help='Configuration file path')
    parser.add_argument('--bankroll', type=float, default=1000, help='Bankroll amount')
    parser.add_argument('--risk-profile', choices=['conservative', 'moderate', 'aggressive'], 
                       default='moderate', help='Risk profile')
    parser.add_argument('--log-level', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'], 
                       default='INFO', help='Logging level')
    
    args = parser.parse_args()
    
    # Load configuration
    config = {
        'bankroll': args.bankroll,
        'risk_profile': args.risk_profile,
        'log_level': args.log_level
    }
    
    if args.config and Path(args.config).exists():
        with open(args.config, 'r') as f:
            config.update(json.load(f))
    
    # Initialize system
    system = ProductionWNBASystem(config)
    
    try:
        # Run pipeline
        system.run_full_pipeline(
            years=args.years,
            predict_upcoming=args.predict
        )
        
    except KeyboardInterrupt:
        logger.info("Pipeline interrupted by user")
    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()


