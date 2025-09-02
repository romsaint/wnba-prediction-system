#!/usr/bin/env python3
"""
Fetch ESPN WNBA Schedule for Next 3 Days
Gets real upcoming matches from ESPN API
"""

import requests
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List
from pathlib import Path

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ESPNScheduleFetcher:
    """Fetches WNBA schedule from ESPN API"""
    
    def __init__(self):
        self.base_url = "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard"
        self.schedule_dir = Path("data/schedules")
        self.schedule_dir.mkdir(parents=True, exist_ok=True)
    
    def fetch_schedule_for_date(self, date: str) -> List[Dict]:
        """Fetch schedule for a specific date"""
        try:
            # Try with date parameter first
            url = f"{self.base_url}?dates={date}"
            logger.info(f"Fetching schedule for {date} from ESPN API...")
            
            try:
                response = requests.get(url, timeout=30)
                response.raise_for_status()
                data = response.json()
            except requests.exceptions.RequestException:
                # If date parameter fails, try without it and filter by date
                logger.info(f"Date parameter failed, trying general scoreboard...")
                response = requests.get(self.base_url, timeout=30)
                response.raise_for_status()
                data = response.json()
            
            if 'events' not in data:
                logger.warning(f"No events found for {date}")
                return []
            
            matches = []
            for event in data['events']:
                # Check if this event is for our target date
                event_date = event.get('date', '')
                if event_date and not event_date.startswith(date):
                    continue
                
                # Skip completed games
                if event.get('status', {}).get('type', {}).get('state') == 'post':
                    continue
                
                # Extract match information
                match = {
                    'date': date,
                    'game_id': event['id'],
                    'name': event['name'],
                    'short_name': event.get('shortName', ''),
                    'status': event.get('status', {}).get('type', {}).get('name', 'Unknown'),
                    'venue': event.get('competitions', [{}])[0].get('venue', {}).get('fullName', 'Unknown'),
                    'competitors': []
                }
                
                # Extract team information
                for comp in event.get('competitions', [{}])[0].get('competitors', []):
                    team_info = {
                        'id': comp['team']['id'],
                        'name': comp['team']['displayName'],
                        'abbreviation': comp['team']['abbreviation'],
                        'home_away': comp['homeAway'],
                        'winner': comp.get('winner', False)
                    }
                    match['competitors'].append(team_info)
                
                matches.append(match)
                logger.info(f"Found match: {match['name']} ({match['status']})")
            
            return matches
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch schedule for {date}: {e}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error fetching schedule for {date}: {e}")
            return []
    
    def get_next_3_days_schedule(self) -> List[Dict]:
        """Get schedule for next 3 days"""
        today = datetime.now().date()
        tomorrow = today + timedelta(days=1)
        day_after_tomorrow = today + timedelta(days=2)
        
        dates = [
            today.strftime('%Y-%m-%d'),
            tomorrow.strftime('%Y-%m-%d'),
            day_after_tomorrow.strftime('%Y-%m-%d')
        ]
        
        logger.info(f"Fetching schedule for dates: {dates}")
        
        all_matches = []
        for date in dates:
            matches = self.fetch_schedule_for_date(date)
            all_matches.extend(matches)
        
        return all_matches
    
    def save_schedule(self, matches: List[Dict]):
        """Save schedule to JSON file"""
        if not matches:
            logger.warning("No matches to save")
            return
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"espn_schedule_{timestamp}.json"
        filepath = self.schedule_dir / filename
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(matches, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Saved {len(matches)} matches to {filepath}")
            
            # Also save as latest
            latest_file = self.schedule_dir / "espn_schedule_latest.json"
            with open(latest_file, 'w', encoding='utf-8') as f:
                json.dump(matches, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Saved latest schedule to {latest_file}")
            
        except Exception as e:
            logger.error(f"Failed to save schedule: {e}")
    
    def convert_to_upcoming_format(self, matches: List[Dict]) -> List[Dict]:
        """Convert ESPN format to our upcoming matches format"""
        upcoming_matches = []
        
        for match in matches:
            # Find home and away teams
            home_team = None
            away_team = None
            
            for comp in match['competitors']:
                if comp['home_away'] == 'home':
                    home_team = comp['name']
                elif comp['home_away'] == 'away':
                    away_team = comp['name']
            
            if home_team and away_team:
                upcoming_matches.append({
                    'date': match['date'],
                    'home_team': home_team,
                    'away_team': away_team,
                    'venue': match['venue'],
                    'time': 'TBD',  # ESPN doesn't always provide time
                    'game_id': match['game_id'],
                    'status': match['status']
                })
        
        return upcoming_matches

def main():
    """Main execution function"""
    print("[ESPN] Fetching WNBA Schedule for Next 3 Days")
    print("=" * 60)
    
    fetcher = ESPNScheduleFetcher()
    
    try:
        # Fetch schedule
        matches = fetcher.get_next_3_days_schedule()
        
        if not matches:
            print("[WARNING] No upcoming matches found!")
            return False
        
        print(f"\n[SUCCESS] Found {len(matches)} upcoming matches!")
        
        # Save raw schedule
        fetcher.save_schedule(matches)
        
        # Convert to our format
        upcoming_matches = fetcher.convert_to_upcoming_format(matches)
        
        print(f"\n[INFO] Upcoming Matches:")
        for match in upcoming_matches:
            print(f"  - {match['date']}: {match['away_team']} @ {match['home_team']} ({match['venue']})")
        
        # Save in our format
        upcoming_file = fetcher.schedule_dir / "upcoming_matches.json"
        with open(upcoming_file, 'w', encoding='utf-8') as f:
            json.dump(upcoming_matches, f, indent=2, ensure_ascii=False)
        
        print(f"\n[SAVE] Upcoming matches saved to: {upcoming_file}")
        
        return True
        
    except Exception as e:
        print(f"[ERROR] Failed to fetch schedule: {e}")
        return False

if __name__ == "__main__":
    success = main()
    if success:
        print("\n[SUCCESS] ESPN schedule fetched successfully!")
    else:
        print("\n[ERROR] Failed to fetch ESPN schedule")
