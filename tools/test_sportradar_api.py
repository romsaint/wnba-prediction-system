#!/usr/bin/env python3
import requests
import os
from datetime import datetime, timedelta

def test_sportradar_api():
    api_key = 'WNucDgN45d7YokJoCZvPEUXgTukUXLwszsylTIam'
    
    # Test 1: Get schedule for a recent date
    test_date = datetime.now() - timedelta(days=7)
    year = test_date.year
    month = f"{test_date.month:02d}"
    day = f"{test_date.day:02d}"
    
    print(f"Testing schedule API for {year}-{month}-{day}")
    schedule_url = f"https://api.sportradar.com/wnba/trial/v8/en/games/{year}/{month}/{day}/schedule.json?api_key={api_key}"
    
    try:
        response = requests.get(schedule_url, timeout=30)
        print(f"Schedule API Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"Response keys: {list(data.keys())}")
            print(f"Games found: {len(data.get('games', []))}")
            
            if data.get('games'):
                game = data['games'][0]
                print(f"First game ID: {game.get('id')}")
                print(f"Teams: {game.get('home', {}).get('name')} vs {game.get('away', {}).get('name')}")
                
                # Test 2: Get boxscore for this game
                game_id = game['id']
                boxscore_url = f"https://api.sportradar.com/wnba/trial/v8/en/games/{game_id}/boxscore.json?api_key={api_key}"
                print(f"\nTesting boxscore API for game {game_id}")
                
                boxscore_response = requests.get(boxscore_url, timeout=30)
                print(f"Boxscore API Status: {boxscore_response.status_code}")
                
                if boxscore_response.status_code == 200:
                    boxscore_data = boxscore_response.json()
                    print(f"Boxscore keys: {list(boxscore_data.keys())}")
                    
                    if 'home' in boxscore_data and 'players' in boxscore_data['home']:
                        print(f"Home team players: {len(boxscore_data['home']['players'])}")
                        if boxscore_data['home']['players']:
                            first_player = boxscore_data['home']['players'][0]
                            print(f"First player keys: {list(first_player.keys())}")
                            if 'statistics' in first_player:
                                print(f"Statistics keys: {list(first_player['statistics'].keys())}")
                    
                    if 'away' in boxscore_data and 'players' in boxscore_data['away']:
                        print(f"Away team players: {len(boxscore_data['away']['players'])}")
                
                # Test 3: Get summary for this game
                summary_url = f"https://api.sportradar.com/wnba/trial/v8/en/games/{game_id}/summary.json?api_key={api_key}"
                print(f"\nTesting summary API for game {game_id}")
                
                summary_response = requests.get(summary_url, timeout=30)
                print(f"Summary API Status: {summary_response.status_code}")
                
                if summary_response.status_code == 200:
                    summary_data = summary_response.json()
                    print(f"Summary keys: {list(summary_data.keys())}")
                    
                    if 'home' in summary_data and 'players' in summary_data['home']:
                        print(f"Home team players in summary: {len(summary_data['home']['players'])}")
                        if summary_data['home']['players']:
                            first_player = summary_data['home']['players'][0]
                            print(f"First player in summary keys: {list(first_player.keys())}")
                            if 'statistics' in first_player:
                                print(f"Summary statistics keys: {list(first_player['statistics'].keys())}")
        
    except Exception as e:
        print(f"Error testing API: {e}")

if __name__ == '__main__':
    test_sportradar_api()
