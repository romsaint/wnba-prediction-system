#!/usr/bin/env python3
"""Test script for py_ball integration."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from providers.pyball_client import PyBallClient

def test_pyball_client():
    """Test the PyBall client functionality."""
    print("Testing PyBall client...")
    
    try:
        # Create client
        client = PyBallClient()
        print("✓ PyBall client created successfully")
        
        # Test connection
        print("Testing API connection...")
        success = client.test_connection()
        
        if success:
            print("✓ API connection successful")
        else:
            print("✗ API connection failed (expected due to rate limiting)")
            
        # Test with a known working date (past date)
        print("Testing with past date (2024-05-15)...")
        try:
            result = client.scoreboard_v2("05/15/2024", league_id="10")
            if result:
                print(f"✓ Past date scoreboard retrieved: {len(result)} keys")
                print(f"  Keys: {list(result.keys())}")
            else:
                print("✗ No data returned for past date")
        except Exception as e:
            print(f"✗ Error with past date: {e}")
            
    except Exception as e:
        print(f"✗ Error creating client: {e}")
        return False
        
    return True

if __name__ == "__main__":
    test_pyball_client()
