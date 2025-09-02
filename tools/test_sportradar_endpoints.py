#!/usr/bin/env python3
"""
Test Different Sportradar Endpoints
Find the correct endpoint for player statistics
"""

import requests
import json
import os
from pathlib import Path

def test_sportradar_endpoints():
    """Test various Sportradar endpoints to find player stats"""
    
    api_key = os.getenv('SPORTRADAR_API_KEY')
    if not api_key:
        print("❌ SPORTRADAR_API_KEY not set")
        return
    
    base_url = "https://api.sportradar.com/wnba/trial/v8/en"
    game_id = "a0c81135-419b-46e1-b1e6-5f9fd9d56208"  # Washington Mystics vs New York Liberty
    
    # Test different endpoints
    endpoints = [
        f"/games/{game_id}/boxscore.json",
        f"/games/{game_id}/summary.json", 
        f"/games/{game_id}/statistics.json",
        f"/games/{game_id}/roster.json",
        f"/games/{game_id}/playbyplay.json",
        f"/games/{game_id}/lineups.json"
    ]
    
    print("🔍 Testing Sportradar API Endpoints")
    print("=" * 60)
    
    for endpoint in endpoints:
        url = f"{base_url}{endpoint}?api_key={api_key}"
        print(f"\n📡 Testing: {endpoint}")
        
        try:
            response = requests.get(url, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                print(f"✅ Success! Response size: {len(response.text)} chars")
                print(f"   Top keys: {list(data.keys())[:10]}")
                
                # Check for player data
                if 'players' in str(data):
                    print(f"   🎯 Found 'players' in response!")
                if 'statistics' in str(data):
                    print(f"   📊 Found 'statistics' in response!")
                if 'roster' in str(data):
                    print(f"   👥 Found 'roster' in response!")
                
                # Save successful responses
                filename = f"debug_{endpoint.split('/')[-1].replace('.json', '')}.json"
                with open(filename, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2)
                print(f"   💾 Saved to: {filename}")
                
            elif response.status_code == 404:
                print(f"❌ Not Found (404)")
            elif response.status_code == 403:
                print(f"❌ Access Denied (403)")
            elif response.status_code == 429:
                print(f"⚠️ Rate Limited (429)")
            else:
                print(f"❌ Error: {response.status_code}")
                
        except Exception as e:
            print(f"❌ Exception: {e}")
        
        # Rate limiting
        import time
        time.sleep(1)

if __name__ == "__main__":
    test_sportradar_endpoints()
