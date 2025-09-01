#!/usr/bin/env python3
"""
Run Enhanced WNBA Data Processor
Runs the enhanced data processor to create comprehensive datasets from scoreboard files
"""

import sys
import logging
from pathlib import Path

# Add src to path
sys.path.append(str(Path(__file__).parent.parent / "src"))

from enhanced_wnba_data_processor import EnhancedWNBADataProcessor

def main():
    """Main function to run the enhanced data processor"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    logger = logging.getLogger(__name__)
    logger.info("Starting Enhanced WNBA Data Processor")
    
    try:
        # Create the enhanced data processor
        processor = EnhancedWNBADataProcessor()
        
        # Run the complete processing pipeline
        processor.run_complete_processing()
        
        logger.info("Enhanced WNBA Data Processing completed successfully!")
        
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
                
                # Show summary content
                with open(summary_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    logger.info(f"\nSummary Report:\n{content}")
        
    except Exception as e:
        logger.error(f"Error in Enhanced WNBA Data Processing: {e}")
        raise

if __name__ == "__main__":
    main()

