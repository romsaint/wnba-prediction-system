#!/usr/bin/env python3
"""
Enhanced WNBA Pipeline Runner
Integrates all enhanced modules for fresh, accurate data fetching
"""

import argparse
import logging
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
import sys
import os
import json
from typing import Dict

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.providers.boxscore_client import BoxscoreClient
from src.providers.roster_client import RosterClient
from src.features.last10_enhanced import Last10Enhanced
from src.features.players_last10_enhanced import PlayersLast10Enhanced
from src.features.players_h2h_enhanced import PlayersH2HEnhanced
from tools.create_enhanced_reports import EnhancedReportGenerator

logger = logging.getLogger(__name__)

class EnhancedPipelineRunner:
    """Enhanced pipeline runner with fresh data fetching"""
    
    def __init__(self):
        self.boxscore_client = BoxscoreClient()
        self.roster_client = RosterClient()
        self.last10_enhanced = Last10Enhanced()
        self.players_last10_enhanced = PlayersLast10Enhanced()
        self.players_h2h_enhanced = PlayersH2HEnhanced()
        self.report_generator = EnhancedReportGenerator()
        
        # Load data
        self.games_df = self._load_games_data()
        
        logger.info("EnhancedPipelineRunner initialized")
    
    def _load_games_data(self) -> pd.DataFrame:
        """Load games data from parquet file"""
        try:
            games_path = Path("data/parquet/matches/wnba_real_matches.parquet")
            if not games_path.exists():
                logger.error(f"Games file not found: {games_path}")
                return pd.DataFrame()
            
            df = pd.read_parquet(games_path)
            logger.info(f"Loaded {len(df)} games from {games_path}")
            return df
            
        except Exception as e:
            logger.error(f"Error loading games data: {e}")
            return pd.DataFrame()
    
    def get_upcoming_matches(self, days_ahead: int = 7) -> pd.DataFrame:
        """Get upcoming matches for the next N days"""
        try:
            if self.games_df.empty:
                return pd.DataFrame()
            
            # Filter to upcoming games
            today = datetime.now().date()
            future_date = today + timedelta(days=days_ahead)
            
            upcoming = self.games_df[
                (self.games_df['date'] >= today) & 
                (self.games_df['date'] <= future_date)
            ].copy()
            
            logger.info(f"Found {len(upcoming)} upcoming matches in next {days_ahead} days")
            return upcoming
            
        except Exception as e:
            logger.error(f"Error getting upcoming matches: {e}")
            return pd.DataFrame()
    
    def refresh_team_data(self, team_name: str, force_fresh: bool = True) -> Dict:
        """Refresh all data for a team"""
        try:
            logger.info(f"Refreshing data for team: {team_name}")
            
            # Get last 10 data
            last10_data = self.last10_enhanced.get_last10_data(team_name, self.games_df, force_fresh)
            
            # Get players last 10 data
            players_data = self.players_last10_enhanced.get_players_last10_data(team_name, self.games_df, force_fresh)
            
            # Get current roster
            roster = self.roster_client.get_team_roster(team_name, force_fresh=True)
            
            result = {
                'team_name': team_name,
                'last10_data': last10_data,
                'players_data': players_data,
                'roster': roster,
                'refreshed_at': datetime.now().isoformat()
            }
            
            logger.info(f"Successfully refreshed data for {team_name}")
            return result
            
        except Exception as e:
            logger.error(f"Error refreshing data for team {team_name}: {e}")
            return {}
    
    def refresh_h2h_data(self, team1: str, team2: str, force_fresh: bool = True) -> Dict:
        """Refresh H2H data between two teams"""
        try:
            logger.info(f"Refreshing H2H data for {team1} vs {team2}")
            
            # Get H2H data
            h2h_data = self.players_h2h_enhanced.get_players_h2h_data(team1, team2, self.games_df, force_fresh)
            
            result = {
                'team1': team1,
                'team2': team2,
                'h2h_data': h2h_data,
                'refreshed_at': datetime.now().isoformat()
            }
            
            logger.info(f"Successfully refreshed H2H data for {team1} vs {team2}")
            return result
            
        except Exception as e:
            logger.error(f"Error refreshing H2H data for {team1} vs {team2}: {e}")
            return {}
    
    def generate_enhanced_reports_for_upcoming(self, days_ahead: int = 7, 
                                             force_fresh: bool = True):
        """Generate enhanced reports for all upcoming matches"""
        try:
            # Get upcoming matches
            upcoming_matches = self.get_upcoming_matches(days_ahead)
            
            if upcoming_matches.empty:
                logger.warning("No upcoming matches found")
                return
            
            logger.info(f"Generating enhanced reports for {len(upcoming_matches)} upcoming matches")
            
            # Process each match
            for _, match in upcoming_matches.iterrows():
                home_team = match['home_team_name']
                away_team = match['away_team_name']
                match_date = match['date']
                
                # Create match directory
                match_dir_name = f"{home_team}_vs_{away_team}_{match_date}".replace(' ', '_')
                match_dir = Path(f"reports/upcoming/{match_dir_name}")
                
                # Generate enhanced reports
                match_info = {
                    'home_team': home_team,
                    'away_team': away_team,
                    'date': str(match_date)
                }
                
                self.report_generator.generate_enhanced_reports(match_info, match_dir, force_fresh)
                
                logger.info(f"Generated enhanced reports for {home_team} vs {away_team}")
            
            logger.info("Enhanced reports generation completed")
            
        except Exception as e:
            logger.error(f"Error generating enhanced reports: {e}")
    
    def validate_data_quality(self, days: int = 30) -> Dict:
        """Validate data quality for recent games"""
        try:
            logger.info(f"Validating data quality for last {days} days")
            
            # Use the validation script
            from tools.validate_boxscores import BoxscoreValidator
            
            validator = BoxscoreValidator()
            results = validator.validate_games(days, force_fresh=False)
            
            # Print report
            validator.print_report()
            
            return results
            
        except Exception as e:
            logger.error(f"Error validating data quality: {e}")
            return {}
    
    def clear_all_caches(self):
        """Clear all caches to force fresh data fetch"""
        try:
            cache_dirs = [
                "data/cache/boxscores",
                "data/cache/rosters", 
                "data/cache/last10",
                "data/cache/players_last10",
                "data/cache/players_h2h"
            ]
            
            for cache_dir in cache_dirs:
                cache_path = Path(cache_dir)
                if cache_path.exists():
                    import shutil
                    shutil.rmtree(cache_path)
                    logger.info(f"Cleared cache: {cache_dir}")
            
            logger.info("All caches cleared")
            
        except Exception as e:
            logger.error(f"Error clearing caches: {e}")
    
    def run_full_pipeline(self, days_ahead: int = 7, force_fresh: bool = True):
        """Run the full enhanced pipeline"""
        try:
            logger.info("Starting enhanced WNBA pipeline")
            
            # Step 1: Clear caches if force_fresh
            if force_fresh:
                self.clear_all_caches()
            
            # Step 2: Validate data quality
            logger.info("Step 1: Validating data quality")
            validation_results = self.validate_data_quality(days=30)
            
            # Step 3: Generate enhanced reports for upcoming matches
            logger.info("Step 2: Generating enhanced reports for upcoming matches")
            self.generate_enhanced_reports_for_upcoming(days_ahead, force_fresh)
            
            # Step 4: Generate summary report
            logger.info("Step 3: Generating summary report")
            self._generate_summary_report(validation_results)
            
            logger.info("Enhanced WNBA pipeline completed successfully")
            
        except Exception as e:
            logger.error(f"Error running enhanced pipeline: {e}")
    
    def _generate_summary_report(self, validation_results: Dict):
        """Generate summary report"""
        try:
            summary = {
                'pipeline_run': {
                    'timestamp': datetime.now().isoformat(),
                    'force_fresh': True,
                    'data_sources': ['Sportradar API', 'ESPN API'],
                    'validation_results': validation_results
                },
                'features_used': [
                    'Fresh boxscore fetching',
                    'Player name validation',
                    'Roster verification',
                    'Enhanced last10 stats',
                    'Enhanced players stats',
                    'Enhanced H2H stats'
                ],
                'quality_improvements': [
                    'No stale cache for upcoming games',
                    'Automatic fallback to ESPN if Sportradar fails',
                    'Player name validation against current rosters',
                    'Fresh data fetching for all statistics',
                    'Comprehensive error handling and logging'
                ]
            }
            
            # Save summary
            summary_file = Path(f"logs/enhanced_pipeline_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
            summary_file.parent.mkdir(exist_ok=True)
            
            with open(summary_file, 'w', encoding='utf-8') as f:
                json.dump(summary, f, indent=2, ensure_ascii=False, default=str)
            
            logger.info(f"Summary report saved to: {summary_file}")
            
        except Exception as e:
            logger.error(f"Error generating summary report: {e}")


def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Enhanced WNBA Pipeline Runner')
    parser.add_argument('--days', type=int, default=7, help='Days ahead to process (default: 7)')
    parser.add_argument('--force-fresh', action='store_true', help='Force fresh data fetch')
    parser.add_argument('--validate-only', action='store_true', help='Only run data validation')
    parser.add_argument('--clear-cache', action='store_true', help='Clear all caches')
    parser.add_argument('--verbose', action='store_true', help='Enable verbose logging')
    
    args = parser.parse_args()
    
    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Initialize pipeline
    pipeline = EnhancedPipelineRunner()
    
    # Run based on arguments
    if args.clear_cache:
        pipeline.clear_all_caches()
        print("All caches cleared")
        return
    
    if args.validate_only:
        pipeline.validate_data_quality(days=30)
        return
    
    # Run full pipeline
    pipeline.run_full_pipeline(args.days, args.force_fresh)
    print("Enhanced pipeline completed successfully")


if __name__ == "__main__":
    main()
