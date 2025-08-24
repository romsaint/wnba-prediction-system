#!/usr/bin/env python3
"""
Test ESPN API connection and data parsing
"""

from src.espn_manager import ESPNManager
from datetime import datetime

def test_espn_api():
    """Test ESPN API functionality"""
    
    print("🧪 Testing ESPN API Integration\n")
    
    # Initialize ESPN Manager
    espn_manager = ESPNManager()
    
    # Test API connection
    print("1. Testing API connection...")
    if espn_manager.validate_api_connection():
        print("✅ ESPN API connection successful")
    else:
        print("❌ ESPN API connection failed")
        return
    
    # Test 7-day schedule fetch
    print("\n2. Fetching 7-day schedule...")
    try:
        schedule_df = espn_manager.get_7_day_schedule()
        
        if not schedule_df.empty:
            print(f"✅ Successfully fetched {len(schedule_df)} matches")
            print("\n📅 Schedule Preview:")
            print(schedule_df[['date', 'time', 'away_team', 'home_team', 'venue', 'status']].head(10))
            
            # Show timezone adjustment info
            print(f"\n🕐 Timezone adjustment applied (+5 hours)")
            print(f"First match time: {schedule_df.iloc[0]['time'] if len(schedule_df) > 0 else 'N/A'}")
            
        else:
            print("⚠️ No matches found in schedule")
            
    except Exception as e:
        print(f"❌ Error fetching schedule: {e}")
    
    # Test today's schedule
    print("\n3. Fetching today's schedule...")
    try:
        today_df = espn_manager.get_today_schedule()
        
        if not today_df.empty:
            print(f"✅ Today's schedule: {len(today_df)} matches")
            print("\n📅 Today's Matches:")
            print(today_df[['time', 'away_team', 'home_team', 'venue']].head())
        else:
            print("⚠️ No matches scheduled for today")
            
    except Exception as e:
        print(f"❌ Error fetching today's schedule: {e}")
    
    # Test specific date (August 23, 2025)
    print("\n4. Testing specific date (August 23, 2025)...")
    try:
        target_date = datetime(2025, 8, 23)
        specific_df = espn_manager.get_schedule_for_date(target_date)
        
        if not specific_df.empty:
            print(f"✅ August 23, 2025 schedule: {len(specific_df)} matches")
            print("\n📅 August 23 Matches:")
            print(specific_df[['time', 'away_team', 'home_team', 'venue']].head())
        else:
            print("⚠️ No matches scheduled for August 23, 2025")
            
    except Exception as e:
        print(f"❌ Error fetching specific date schedule: {e}")

if __name__ == "__main__":
    test_espn_api()
