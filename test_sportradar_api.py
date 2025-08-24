#!/usr/bin/env python3
"""
Test Sportradar API endpoints to see what's accessible
"""

import requests
import json

def test_sportradar_endpoints():
    """Test various Sportradar API endpoints"""
    
    # API Configuration
    api_key = "WNucDgN45d7YokJoCZvPEUXgTukUXLwszsylTIam"
    base_url = "https://api.sportradar.com/wnba/v8/en"
    
    # Test endpoints
    endpoints = [
        "league/teams.json",
        "games/2025/08/23/schedule.json",
        "games/2025/schedule.json",
        "sports.json"
    ]
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'User-Agent': 'WNBA-Betting-System/1.0'
    }
    
    print("🧪 Testing Sportradar API Endpoints\n")
    
    for endpoint in endpoints:
        url = f"{base_url}/{endpoint}"
        print(f"🔍 Testing: {endpoint}")
        print(f"   URL: {url}")
        
        try:
            response = requests.get(url, headers=headers)
            print(f"   Status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                print(f"   ✅ Success! Response keys: {list(data.keys()) if isinstance(data, dict) else 'Not a dict'}")
                
                # Show sample data for schedule endpoints
                if 'games' in str(data):
                    games = data.get('games', [])
                    print(f"   📊 Found {len(games)} games")
                    if games:
                        print(f"   🏀 Sample game: {games[0].get('home', {}).get('name', 'Unknown')} vs {games[0].get('away', {}).get('name', 'Unknown')}")
                
            elif response.status_code == 403:
                print(f"   ❌ Forbidden - Check API key permissions")
            elif response.status_code == 401:
                print(f"   ❌ Unauthorized - Invalid API key")
            else:
                print(f"   ❌ Error: {response.status_code}")
                print(f"   Response: {response.text[:200]}...")
                
        except Exception as e:
            print(f"   ❌ Exception: {e}")
        
        print()

def test_alternative_endpoints():
    """Test alternative API endpoints that might work"""
    
    api_key = "WNucDgN45d7YokJoCZvPEUXgTukUXLwszsylTIam"
    
    # Try different base URLs
    base_urls = [
        "https://api.sportradar.com/wnba/v8/en",
        "https://api.sportradar.com/wnba/v8",
        "https://api.sportradar.com/wnba/v7/en",
        "https://api.sportradar.com/wnba/v7"
    ]
    
    print("🔍 Testing Alternative Base URLs\n")
    
    for base_url in base_urls:
        print(f"Testing base URL: {base_url}")
        
        # Test a simple endpoint
        test_endpoint = "league/teams.json"
        url = f"{base_url}/{test_endpoint}"
        
        headers = {
            'Authorization': f'Bearer {api_key}',
            'User-Agent': 'WNBA-Betting-System/1.0'
        }
        
        try:
            response = requests.get(url, headers=headers)
            print(f"   Status: {response.status_code}")
            
            if response.status_code == 200:
                print(f"   ✅ This base URL works!")
                data = response.json()
                print(f"   Response keys: {list(data.keys()) if isinstance(data, dict) else 'Not a dict'}")
                break
            else:
                print(f"   ❌ Failed: {response.status_code}")
                
        except Exception as e:
            print(f"   ❌ Exception: {e}")
        
        print()

if __name__ == "__main__":
    print("🚀 Sportradar API Testing Script\n")
    
    # Test main endpoints
    test_sportradar_endpoints()
    
    print("\n" + "="*50 + "\n")
    
    # Test alternative endpoints
    test_alternative_endpoints()
