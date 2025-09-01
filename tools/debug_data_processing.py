#!/usr/bin/env python3
"""
Debug Data Processing
Simple script to test data loading and file creation
"""

import pandas as pd
from pathlib import Path
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def main():
    """Debug the data processing"""
    logger.info("Starting debug data processing")
    
    # Check if newdataweehoop data exists
    base_dir = Path("newdataweehoop")
    if not base_dir.exists():
        logger.error("newdataweehoop directory not found")
        return
    
    logger.info(f"Found newdataweehoop directory: {base_dir.absolute()}")
    
    # List all files in newdataweehoop
    logger.info("Files in newdataweehoop:")
    for file_path in base_dir.rglob("*.csv"):
        logger.info(f"  - {file_path.relative_to(base_dir)}")
    
    # Test loading H2H data
    h2h_path = base_dir / "h2h" / "h2h_matches.csv"
    if h2h_path.exists():
        h2h_df = pd.read_csv(h2h_path)
        logger.info(f"Loaded H2H data: {len(h2h_df)} rows")
        logger.info(f"Columns: {list(h2h_df.columns)}")
        logger.info(f"Sample data:")
        logger.info(h2h_df.head(2).to_string())
    else:
        logger.error("H2H file not found")
    
    # Test loading last10 data
    last10_path = base_dir / "teams" / "last10_matches.csv"
    if last10_path.exists():
        last10_df = pd.read_csv(last10_path)
        logger.info(f"Loaded last10 data: {len(last10_df)} rows")
        logger.info(f"Columns: {list(last10_df.columns)}")
        logger.info(f"Sample data:")
        logger.info(last10_df.head(2).to_string())
    else:
        logger.error("Last10 file not found")
    
    # Test loading player stats
    player_path = base_dir / "players" / "comprehensive_player_stats.csv"
    if player_path.exists():
        player_df = pd.read_csv(player_path)
        logger.info(f"Loaded player stats: {len(player_df)} rows")
        logger.info(f"Columns: {list(player_df.columns)}")
        logger.info(f"Sample data:")
        logger.info(player_df.head(2).to_string())
    else:
        logger.error("Player stats file not found")
    
    # Test creating a simple report
    logger.info("Testing file creation...")
    test_dir = Path("reports/test_debug")
    test_dir.mkdir(parents=True, exist_ok=True)
    
    test_file = test_dir / "test_report.md"
    test_content = "# Test Report\n\nThis is a test report.\n"
    
    with open(test_file, 'w', encoding='utf-8') as f:
        f.write(test_content)
    
    logger.info(f"Test file created: {test_file.exists()}")
    logger.info(f"Test file size: {test_file.stat().st_size} bytes")
    
    # Clean up test file
    test_file.unlink()
    test_dir.rmdir()
    
    logger.info("Debug completed")

if __name__ == "__main__":
    main()

