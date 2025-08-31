#!/usr/bin/env python3
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta

# Add project root to path
CURR_DIR = Path(__file__).parent
PROJ_ROOT = CURR_DIR.parent
sys.path.insert(0, str(PROJ_ROOT))

from tools.generate_upcoming_reports import fetch_sportradar_player_stats

def test_player_stats():
    """Test fetching player stats for a specific team"""
    print("Testing player stats fetching...")
    
    # Test for a recent date
    test_date = datetime.now() - timedelta(days=7)
    test_teams = ['Dream', 'Liberty']  # Test with 2 teams
    
    print(f"Fetching stats for {test_teams} on {test_date.date()}")
    
    stats_df = fetch_sportradar_player_stats(test_date, test_teams)
    
    if stats_df is not None and not stats_df.empty:
        print(f"Success! Got {len(stats_df)} player records")
        print(f"Columns: {stats_df.columns.tolist()}")
        print(f"Teams: {stats_df['team'].unique()}")
        print(f"Sample data:")
        print(stats_df.head())
        
        # Save to CSV for inspection
        output_file = Path('test_player_stats.csv')
        stats_df.to_csv(output_file, index=False)
        print(f"Saved to {output_file}")
    else:
        print("No player stats retrieved")

if __name__ == '__main__':
    test_player_stats()
