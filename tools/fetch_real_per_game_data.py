#!/usr/bin/env python3
"""
Fetch Real Per-Game Data from Sportradar

This script replaces all fake data generation with real per-game statistics
from Sportradar API and updates the data pipeline.
"""

import os
import sys
import logging
from pathlib import Path
import pandas as pd

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.sportradar_per_game_fetcher import SportradarPerGameFetcher

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def main():
    """Main function to fetch and process real per-game data"""
    
    # Check API key
    api_key = os.getenv('SPORTRADAR_API_KEY')
    if not api_key:
        logger.error("SPORTRADAR_API_KEY environment variable not set")
        logger.info("Please set your Sportradar API key:")
        logger.info("export SPORTRADAR_API_KEY=your_api_key_here")
        return 1
    
    logger.info("🚀 Starting real per-game data fetch from Sportradar API")
    logger.info(f"API Key: {api_key[:10]}...{api_key[-10:]}")
    
    try:
        # Initialize fetcher
        fetcher = SportradarPerGameFetcher(api_key=api_key)
        
        # Fetch data for 2024 season using real Sportradar API
        logger.info("📊 Fetching REAL per-game data for 2024 season from Sportradar API...")
        player_stats = fetcher.fetch_season_data(season=2024, max_games=10)  # Start with 10 games for testing
        
        if not player_stats:
            logger.error("❌ No player statistics retrieved")
            return 1
        
        # Save to the main player stats file
        output_path = "data/player_stats/wnba_player_stats.parquet"
        fetcher.save_to_parquet(player_stats, output_path)
        
        # Also save a backup with timestamp
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = f"data/player_stats/wnba_player_stats_{timestamp}.parquet"
        fetcher.save_to_parquet(player_stats, backup_path)
        
        logger.info("✅ Real per-game data successfully fetched and saved")
        logger.info(f"📁 Main file: {output_path}")
        logger.info(f"📁 Backup file: {backup_path}")
        
        # Validate the data
        logger.info("🔍 Validating data quality...")
        df = pd.read_parquet(output_path)
        
        logger.info(f"📈 Data Summary:")
        logger.info(f"  Total records: {len(df)}")
        logger.info(f"  Unique games: {df['game_id'].nunique()}")
        logger.info(f"  Unique players: {df['player_name'].nunique()}")
        logger.info(f"  Unique teams: {df['team_name'].nunique()}")
        logger.info(f"  Date range: {df['game_date'].min()} to {df['game_date'].max()}")
        
        # Check for data quality issues
        zero_minutes = df[df['minutes'] == '00:00']
        if len(zero_minutes) > 0:
            logger.info(f"  Players with 00:00 minutes: {len(zero_minutes)}")
            # Check if they have non-zero stats (which would be incorrect)
            zero_min_with_stats = zero_minutes[
                (zero_minutes['points'] > 0) | 
                (zero_minutes['rebounds'] > 0) | 
                (zero_minutes['assists'] > 0)
            ]
            if len(zero_min_with_stats) > 0:
                logger.warning(f"  ⚠️  {len(zero_min_with_stats)} players with 00:00 minutes but non-zero stats")
            else:
                logger.info(f"  ✅ All players with 00:00 minutes have zero stats (correct)")
        
        # Show sample data
        logger.info("📋 Sample data:")
        sample_cols = ['player_name', 'team_name', 'game_date', 'minutes', 'points', 'rebounds', 'assists']
        logger.info(f"\n{df[sample_cols].head().to_string()}")
        
        return 0
        
    except Exception as e:
        logger.error(f"❌ Failed to fetch real per-game data: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    exit(main())
