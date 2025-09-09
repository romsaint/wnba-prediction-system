#!/usr/bin/env python3
"""
Test Sportradar API Connection

Simple script to test if we can connect to Sportradar API and what data is available.
"""

import os
import requests
import time
import json

def test_sportradar_connection():
    """Test basic Sportradar API connection"""
    
    api_key = os.getenv('SPORTRADAR_API_KEY')
    if not api_key:
        print("❌ SPORTRADAR_API_KEY not set")
        return False
    
    print(f"🔑 API Key: {api_key[:10]}...{api_key[-10:]}")
    
    # Test different endpoints
    base_url = "https://api.sportradar.com/wnba/trial/v8/en"
    
    endpoints = [
        "/league/hierarchy.json",
        "/seasons/2024/reg/schedule.json",
        "/seasons/2023/reg/schedule.json",
        "/seasons/2022/reg/schedule.json"
    ]
    
    for endpoint in endpoints:
        url = f"{base_url}{endpoint}?api_key={api_key}"
        print(f"\n🌐 Testing: {endpoint}")
        
        try:
            response = requests.get(url, timeout=10)
            print(f"   Status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                if 'games' in data:
                    print(f"   ✅ Found {len(data['games'])} games")
                elif 'conferences' in data:
                    print(f"   ✅ Found {len(data['conferences'])} conferences")
                else:
                    print(f"   ✅ Response received: {list(data.keys())}")
            elif response.status_code == 429:
                print(f"   ⚠️  Rate limited - waiting 5 seconds...")
                time.sleep(5)
                # Try again
                response = requests.get(url, timeout=10)
                print(f"   Retry Status: {response.status_code}")
                if response.status_code == 200:
                    data = response.json()
                    if 'games' in data:
                        print(f"   ✅ Found {len(data['games'])} games")
            else:
                print(f"   ❌ Error: {response.text[:100]}")
                
        except Exception as e:
            print(f"   ❌ Exception: {e}")
        
        # Wait between requests
        time.sleep(2)
    
    return True

if __name__ == "__main__":
    test_sportradar_connection()
