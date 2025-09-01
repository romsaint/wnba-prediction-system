#!/usr/bin/env python3
"""
Test TheOddsAPI connection and WNBA odds fetching
"""

import sys
import os
sys.path.append('src')

from providers.theoddsapi_client import TheOddsApiClient

def test_theoddsapi():
    """Test TheOddsAPI connection"""
    print("Testing TheOddsAPI connection...")
    
    # Check for API key
    api_key = os.getenv("THEODDS_API_KEY") or os.getenv("ODDS_API_KEY")
    if not api_key:
        print("❌ No API key found. Please set THEODDS_API_KEY or ODDS_API_KEY environment variable.")
        return False
    
    print(f"✅ API key found (length: {len(api_key)})")
    
    try:
        # Initialize client
        client = TheOddsApiClient(api_key=api_key)
        print("✅ TheOddsAPI client initialized")
        
        # Test sports endpoint
        print("\n🔍 Testing sports endpoint...")
        sports = client.get_sports()
        print(f"✅ Found {len(sports)} sports")
        
        # Look for WNBA
        wnba_sport = None
        for sport in sports:
            if 'basketball_wnba' in sport.get('key', ''):
                wnba_sport = sport
                break
        
        if wnba_sport:
            print(f"✅ Found WNBA sport: {wnba_sport}")
            
            # Test events endpoint
            print("\n🔍 Testing WNBA events...")
            events = client.get_events('basketball_wnba')
            print(f"✅ Found {len(events)} WNBA events")
            
            if events:
                print("\n📋 Sample events:")
                for i, event in enumerate(events[:3]):
                    print(f"  {i+1}. {event.get('name', 'Unknown')} - {event.get('date', 'Unknown')}")
                
                # Test odds for first event
                if events:
                    first_event = events[0]
                    event_id = first_event.get('id')
                    print(f"\n🔍 Testing odds for event: {first_event.get('name')}")
                    
                    odds = client.get_event_odds('basketball_wnba', event_id)
                    print(f"✅ Retrieved odds data: {type(odds)}")
                    print(f"   Raw data preview: {str(odds)[:200]}...")
            
        else:
            print("❌ WNBA sport not found in available sports")
            print("Available sports:")
            for sport in sports[:10]:  # Show first 10
                print(f"  - {sport.get('key', 'Unknown')}: {sport.get('title', 'Unknown')}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error testing TheOddsAPI: {e}")
        return False

if __name__ == "__main__":
    success = test_theoddsapi()
    if success:
        print("\n✅ TheOddsAPI test completed successfully!")
    else:
        print("\n❌ TheOddsAPI test failed!")
