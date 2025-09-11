#!/usr/bin/env python3
"""
Update 2025-schedule.json from dataforbet/2025.txt
"""

import pandas as pd
import json
from pathlib import Path
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def update_2025_schedule():
    """Update 2025-schedule.json from dataforbet/2025.txt"""
    
    # Load existing JSON schedule
    json_path = Path("dataforbet/schedules/2025-schedule.json")
    if not json_path.exists():
        logger.error("2025-schedule.json not found")
        return False
    
    with open(json_path, 'r', encoding='utf-8') as f:
        schedule_data = json.load(f)
    
    # Load updated data from 2025.txt
    txt_path = Path("dataforbet/2025.txt")
    if not txt_path.exists():
        logger.error("2025.txt not found")
        return False
    
    df = pd.read_csv(txt_path)
    df['Date'] = pd.to_datetime(df['Date'], format='%a %b %d %Y')
    
    # Filter completed games (with scores)
    completed = df[(df['PTS'].notna()) & (df['PTS.1'].notna())].copy()
    logger.info(f"Found {len(completed)} completed games in 2025.txt")
    
    # Also include future games (without scores) for upcoming matches
    future = df[(df['PTS'].isna()) | (df['PTS.1'].isna())].copy()
    logger.info(f"Found {len(future)} future games in 2025.txt")
    
    # Combine completed and future games
    all_games = pd.concat([completed, future], ignore_index=True)
    logger.info(f"Total games to process: {len(all_games)}")
    
    # Convert to JSON format matching existing structure
    games = []
    for _, row in all_games.iterrows():
        # Determine if game is completed or future
        is_completed = pd.notna(row['PTS']) and pd.notna(row['PTS.1'])
        
        game = {
            "id": f"wnba-2025-{len(games)+1}",
            "status": "closed" if is_completed else "scheduled",
            "coverage": "full" if is_completed else "basic",
            "scheduled": f"{row['Date'].strftime('%Y-%m-%d')}T23:00:00Z",
            "home_points": int(row['PTS.1']) if is_completed else None,
            "away_points": int(row['PTS']) if is_completed else None,
            "track_on_court": True,
            "sr_id": f"sr:match:2025{len(games)+1:06d}",
            "reference": f"2025{len(games)+1:06d}",
            "cc_cup": False,
            "time_zones": {
                "venue": "US/Eastern",
                "home": "US/Eastern", 
                "away": "US/Eastern"
            },
            "venue": {
                "id": f"venue-{len(games)+1}",
                "name": "TBD",
                "capacity": 10000,
                "address": "TBD",
                "city": "TBD",
                "state": "TBD",
                "zip": "00000",
                "country": "USA",
                "sr_id": f"sr:venue:{len(games)+1}",
                "location": {
                    "lat": "0.0",
                    "lng": "0.0"
                }
            },
            "broadcasts": [],
            "home": {
                "name": row['Home/Neutral'],
                "alias": row['Home/Neutral'][:3].upper(),
                "id": f"home-{len(games)+1}",
                "sr_id": f"sr:team:home{len(games)+1}"
            },
            "away": {
                "name": row['Visitor/Neutral'],
                "alias": row['Visitor/Neutral'][:3].upper(),
                "id": f"away-{len(games)+1}",
                "sr_id": f"sr:team:away{len(games)+1}"
            }
        }
        games.append(game)
    
    # Update schedule data
    schedule_data['games'] = games
    schedule_data['last_updated'] = datetime.now().isoformat()
    
    # Save updated JSON
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(schedule_data, f, indent=2, ensure_ascii=False)
    
    logger.info(f"Updated 2025-schedule.json with {len(games)} games")
    return True

if __name__ == "__main__":
    success = update_2025_schedule()
    if success:
        print("✅ Successfully updated 2025-schedule.json")
    else:
        print("❌ Failed to update 2025-schedule.json")
