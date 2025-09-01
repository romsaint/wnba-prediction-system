#!/usr/bin/env python3
"""
Debug script to see TheOddsAPI team names and fix matching logic
"""

import sys
import os
sys.path.append('src')

from providers.theoddsapi_client import TheOddsApiClient

def debug_odds_matching():
    """Debug TheOddsAPI team name matching"""
    print("Debugging TheOddsAPI team name matching...")
    
    # Check for API key
    api_key = os.getenv("THEODDS_API_KEY") or os.getenv("ODDS_API_KEY")
    if not api_key:
        print("❌ No API key found.")
        return
    
    try:
        # Initialize client
        client = TheOddsApiClient(api_key=api_key)
        
        # Get WNBA events
        events = client.get_events('basketball_wnba')
        print(f"✅ Found {len(events)} WNBA events")
        
        print("\n📋 All WNBA Events:")
        for i, event in enumerate(events):
            print(f"  {i+1}. ID: {event.get('id', 'Unknown')}")
            print(f"     Name: {event.get('name', 'Unknown')}")
            print(f"     Home: {event.get('home_team', 'Unknown')}")
            print(f"     Away: {event.get('away_team', 'Unknown')}")
            print(f"     Date: {event.get('commence_time', 'Unknown')}")
            print()
        
        # Test matching logic
        print("\n🔍 Testing team name matching...")
        test_teams = [
            ("Connecticut Sun", "Atlanta Dream"),
            ("Los Angeles Sparks", "Washington Mystics"),
            ("Golden State Valkyries", "Indiana Fever")
        ]
        
        for home_team, away_team in test_teams:
            print(f"\nTesting: {home_team} vs {away_team}")
            
            # Find matching event
            target_match = None
            for event in events:
                event_name = event.get('name', '').lower()
                home_lower = home_team.lower()
                away_lower = away_team.lower()
                
                # Check if both team names are in the event name
                if home_lower in event_name and away_lower in event_name:
                    target_match = event
                    break
            
            if target_match:
                print(f"  ✅ Found match: {target_match.get('name')}")
                event_id = target_match.get('id')
                if event_id:
                    try:
                        odds = client.get_event_odds('basketball_wnba', event_id)
                        print(f"  ✅ Retrieved odds data")
                        print(f"     Raw data keys: {list(odds.keys())}")
                        if 'data' in odds:
                            print(f"     Data type: {type(odds['data'])}")
                            if isinstance(odds['data'], list):
                                print(f"     Number of bookmakers: {len(odds['data'])}")
                    except Exception as e:
                        print(f"  ❌ Error getting odds: {e}")
            else:
                print(f"  ❌ No match found")
                
                # Try to find partial matches
                for event in events:
                    event_name = event.get('name', '').lower()
                    home_lower = home_team.lower()
                    away_lower = away_team.lower()
                    
                    home_match = any(word in event_name for word in home_lower.split())
                    away_match = any(word in event_name for word in away_lower.split())
                    
                    if home_match or away_match:
                        print(f"     Partial match: {event.get('name')}")
                        print(f"       Home match: {home_match}, Away match: {away_match}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    success = debug_odds_matching()
    if success:
        print("\n✅ Debug completed successfully!")
    else:
        print("\n❌ Debug failed!")
