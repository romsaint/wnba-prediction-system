#!/usr/bin/env python3
import requests
import json
from datetime import datetime, timedelta

# Check today and next 2 days
today = datetime.now().date()
tomorrow = today + timedelta(days=1)
day_after_tomorrow = today + timedelta(days=2)

dates_to_check = [today, tomorrow, day_after_tomorrow]

for check_date in dates_to_check:
    date_str = check_date.strftime('%Y-%m-%d')
    print(f"\n{'='*60}")
    print(f"Checking date: {date_str}")
    print(f"{'='*60}")
    
    # Try different URL formats
    urls_to_try = [
        f"https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard?dates={date_str}",
        f"https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard?date={date_str}",
        "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard"
    ]
    
    for i, url in enumerate(urls_to_try):
        print(f"\nTrying URL {i+1}: {url}")
        
        try:
            response = requests.get(url)
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                
                if 'events' in data:
                    print(f"Number of events: {len(data['events'])}")
                    
                    # Filter events for our target date
                    target_events = []
                    for event in data['events']:
                        event_date = event.get('date', '')
                        if event_date and event_date.startswith(date_str):
                            target_events.append(event)
                    
                    print(f"Events for {date_str}: {len(target_events)}")
                    
                    for j, event in enumerate(target_events):
                        print(f"\n  Event {j+1}:")
                        print(f"    Name: {event.get('name', 'N/A')}")
                        print(f"    Date: {event.get('date', 'N/A')}")
                        print(f"    Status: {event.get('status', {}).get('type', {}).get('name', 'N/A')}")
                        
                        if 'competitions' in event and event['competitions']:
                            comp = event['competitions'][0]
                            if 'competitors' in comp:
                                for comp_team in comp['competitors']:
                                    team = comp_team['team']
                                    print(f"    Team: {team.get('displayName', 'N/A')} ({comp_team.get('homeAway', 'N/A')})")
                    
                    if target_events:
                        break  # Found events, no need to try other URLs
                        
                else:
                    print("No 'events' key found")
            else:
                print(f"Error: {response.text[:200]}...")
                
        except Exception as e:
            print(f"Exception: {e}")
    
    if not target_events:
        print(f"\n❌ No events found for {date_str}")
    else:
        print(f"\n✅ Found {len(target_events)} events for {date_str}")
