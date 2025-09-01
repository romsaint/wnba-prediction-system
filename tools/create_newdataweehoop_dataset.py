#!/usr/bin/env python3
"""
Create NewDataWeehoop Dataset
Runs the comprehensive WNBA data fetcher to create a new, better data source
"""

import sys
import logging
from pathlib import Path

# Add src to path
sys.path.append(str(Path(__file__).parent.parent / "src"))

from comprehensive_wnba_data_fetcher import ComprehensiveWNBADataFetcher

def main():
    """Main function to create the newdataweehoop dataset"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    logger = logging.getLogger(__name__)
    logger.info("Starting NewDataWeehoop dataset creation")
    
    try:
        # Create the comprehensive data fetcher
        fetcher = ComprehensiveWNBADataFetcher()
        
        # Run the complete data creation process
        fetcher.run_complete_data_creation()
        
        logger.info("NewDataWeehoop dataset creation completed successfully!")
        
        # Print summary of what was created
        base_dir = Path("newdataweehoop")
        if base_dir.exists():
            logger.info(f"Created data in: {base_dir.absolute()}")
            
            # List created files
            for file_path in base_dir.rglob("*.csv"):
                logger.info(f"  - {file_path.relative_to(base_dir)}")
            
            # Check for summary report
            summary_path = base_dir / "data_summary.md"
            if summary_path.exists():
                logger.info(f"  - data_summary.md")
        
    except Exception as e:
        logger.error(f"Error creating NewDataWeehoop dataset: {e}")
        raise

if __name__ == "__main__":
    main()

