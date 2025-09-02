#!/usr/bin/env python3
"""
Debug Sportradar API Response
Check the actual structure of the API response
"""

import requests
import json
import os

def debug_sportradar_response():
    """Debug a single API response to understand structure"""
    
    api_key = os.getenv('SPORTRADAR_API_KEY')
    if not api_key:
        print("❌ SPORTRADAR_API_KEY not set")
        return
    
    # Use a game ID from our dataset
    game_id = "a0c81135-419b-46e1-b1e6-5f9fd9d56208"  # Washington Mystics vs New York Liberty
    
    url = f"https://api.sportradar.com/wnba/trial/v8/en/games/{game_id}/boxscore.json?api_key={api_key}"
    
    print(f"🔍 Fetching: {url}")
    print("=" * 60)
    
    try:
        response = requests.get(url, timeout=15)
        
        if response.status_code == 200:
            data = response.json()
            
            print("✅ API Response received!")
            print(f"📊 Response size: {len(response.text)} characters")
            print(f"🔑 Top level keys: {list(data.keys())}")
            
            # Check game info
            if 'game' in data:
                game = data['game']
                print(f"\n🎮 Game info keys: {list(game.keys())}")
                if 'scheduled' in game:
                    print(f"📅 Scheduled: {game['scheduled']}")
                if 'home' in game:
                    home = game['home']
                    print(f"🏠 Home team keys: {list(home.keys())}")
                    if 'name' in home:
                        print(f"   Team name: {home['name']}")
                    if 'players' in home:
                        print(f"   Players count: {len(home['players'])}")
                        if home['players']:
                            first_player = home['players'][0]
                            print(f"   First player keys: {list(first_player.keys())}")
                            if 'statistics' in first_player:
                                stats = first_player['statistics']
                                print(f"   Statistics keys: {list(stats.keys())}")
                                print(f"   Sample stats: {dict(list(stats.items())[:5])}")
            
            # Check home team structure
            if 'home' in data:
                home = data['home']
                print(f"\n🏠 Home team structure:")
                print(f"   Keys: {list(home.keys())}")
                if 'players' in home:
                    players = home['players']
                    print(f"   Players count: {len(players)}")
                    if players:
                        print(f"   First player: {players[0].get('full_name', 'Unknown')}")
                        if 'statistics' in players[0]:
                            stats = players[0]['statistics']
                            print(f"   Stats available: {len(stats)} fields")
                        else:
                            print(f"   ❌ No statistics in player data")
            
            # Check away team structure
            if 'away' in data:
                away = data['away']
                print(f"\n✈️ Away team structure:")
                print(f"   Keys: {list(away.keys())}")
                if 'players' in away:
                    players = away['players']
                    print(f"   Players count: {len(players)}")
            
            # Save full response for inspection
            with open('debug_sportradar_response.json', 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
            print(f"\n💾 Full response saved to: debug_sportradar_response.json")
            
        else:
            print(f"❌ API Error: {response.status_code}")
            print(f"Response: {response.text}")
            
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    debug_sportradar_response()
