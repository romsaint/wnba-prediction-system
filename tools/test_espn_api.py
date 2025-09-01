#!/usr/bin/env python3
"""
Test ESPN API to understand why no matches are returned
"""

import sys
sys.path.append('src')

from espn_manager import ESPNManager
import requests
import json
from datetime import datetime, timedelta

def test_espn_api():
    """Test ESPN API endpoints"""
    
    print("🔍 Testing ESPN API...")
    
    # Test 1: Direct API call
    print("\n1. Testing direct API call...")
    
    # Try different date ranges
    test_dates = [
        "20250831-20250902",  # Current 3-day range
        "20250830-20250902",  # 4-day range
        "20250825-20250902",  # 8-day range
        "20250801-20250930",  # Full month
    ]
    
    for dates in test_dates:
        print(f"\n   Testing dates: {dates}")
        url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard?dates={dates}"
        
        try:
            response = requests.get(url, timeout=30)
            print(f"   Status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                events = data.get('events', [])
                print(f"   Events found: {len(events)}")
                
                if events:
                    print(f"   First event: {events[0].get('name', 'N/A')}")
                    print(f"   First event status: {events[0].get('status', {}).get('type', {}).get('name', 'N/A')}")
                    print(f"   First event date: {events[0].get('date', 'N/A')}")
                else:
                    print("   No events in response")
                    
                    # Check if there are other keys in the response
                    print(f"   Response keys: {list(data.keys())}")
                    
                    # Check for any error messages
                    if 'message' in data:
                        print(f"   Error message: {data['message']}")
                        
            else:
                print(f"   Error response: {response.text[:200]}")
                
        except Exception as e:
            print(f"   Error: {e}")
    
    # Test 2: ESPN Manager
    print("\n2. Testing ESPN Manager...")
    
    try:
        espn = ESPNManager()
        
        # Test with different start dates
        test_start_dates = [
            datetime.now(),
            datetime.now() - timedelta(days=1),
            datetime.now() + timedelta(days=1),
        ]
        
        for start_date in test_start_dates:
            print(f"\n   Testing with start date: {start_date.strftime('%Y-%m-%d')}")
            schedule = espn.get_3_day_schedule(start_date)
            print(f"   Schedule length: {len(schedule)}")
            
            if not schedule.empty:
                print(f"   First match: {schedule.iloc[0]['home_team']} vs {schedule.iloc[0]['away_team']}")
                print(f"   Date: {schedule.iloc[0]['date']}")
                print(f"   Status: {schedule.iloc[0]['status']}")
            else:
                print("   No matches found")
                
    except Exception as e:
        print(f"   ESPN Manager error: {e}")
    
    # Test 3: Check if WNBA season is active
    print("\n3. Checking WNBA season status...")
    
    try:
        # Check teams endpoint
        teams_url = "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/teams"
        response = requests.get(teams_url, timeout=30)
        
        if response.status_code == 200:
            data = response.json()
            teams = data.get('sports', [{}])[0].get('leagues', [{}])[0].get('teams', [])
            print(f"   Teams found: {len(teams)}")
            
            if teams:
                first_team = teams[0].get('team', {})
                print(f"   First team: {first_team.get('displayName', 'N/A')}")
                print(f"   Team ID: {first_team.get('id', 'N/A')}")
                
                # Check record
                record = teams[0].get('record', [{}])[0] if teams[0].get('record') else {}
                print(f"   Record: {record.get('wins', 0)}-{record.get('losses', 0)}")
        else:
            print(f"   Teams API error: {response.status_code}")
            
    except Exception as e:
        print(f"   Teams API error: {e}")

if __name__ == "__main__":
    test_espn_api()
