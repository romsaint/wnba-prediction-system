#!/usr/bin/env python3
"""
Test script for WNBA Unified Dataset Builder

This script demonstrates the dataset builder functionality
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from tools.build_unified_wnba_dataset import WNBAUnifiedDatasetBuilder

def test_dataset_builder():
    """Test the dataset builder with sample data"""
    print("Testing WNBA Unified Dataset Builder...")
    
    try:
        # Create builder in test mode
        builder = WNBAUnifiedDatasetBuilder(test_mode=True)
        
        # Build dataset
        builder.build_dataset()
        
        print("\n✅ Dataset builder test completed successfully!")
        print("Check the 'data' directory for output files:")
        print("  - dataset_final.csv")
        print("  - features.csv") 
        print("  - labels.csv")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False
    
    return True

if __name__ == "__main__":
    test_dataset_builder()
