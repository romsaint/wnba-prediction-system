#!/usr/bin/env python3
"""
Детальная отладка TheOddsAPI - показываем все данные
"""

import sys
import os
import json
sys.path.append('src')

from providers.theoddsapi_client import TheOddsApiClient

def debug_odds_detailed():
    """Детальная отладка TheOddsAPI"""
    print("🔍 ДЕТАЛЬНАЯ ОТЛАДКА THEODDSAPI")
    print("=" * 50)
    
    # Проверяем API ключ
    api_key = os.getenv("THEODDS_API_KEY") or os.getenv("ODDS_API_KEY")
    print(f"API Key: {api_key[:10]}...{api_key[-10:] if len(api_key) > 20 else 'short'}")
    
    try:
        # Инициализируем клиент
        client = TheOddsApiClient(api_key=api_key)
        print("✅ TheOddsAPI клиент инициализирован")
        
        # Получаем WNBA события
        print("\n📋 Получаем WNBA события...")
        events = client.get_events('basketball_wnba')
        print(f"✅ Найдено {len(events)} WNBA событий")
        
        # Показываем первое событие полностью
        if events:
            first_event = events[0]
            print(f"\n🔍 ПЕРВОЕ СОБЫТИЕ (полностью):")
            print(json.dumps(first_event, indent=2, ensure_ascii=False))
            
            # Получаем odds для первого события
            event_id = first_event.get('id')
            if event_id:
                print(f"\n🎯 Получаем odds для события ID: {event_id}")
                odds = client.get_event_odds('basketball_wnba', event_id)
                print(f"✅ Получены odds, тип: {type(odds)}")
                print(f"🔍 ODDS данные (полностью):")
                print(json.dumps(odds, indent=2, ensure_ascii=False))
                
                # Проверяем структуру
                print(f"\n📊 СТРУКТУРА ODDS:")
                if isinstance(odds, dict):
                    for key, value in odds.items():
                        print(f"  {key}: {type(value)} - {str(value)[:100]}...")
                        
                        if key == 'bookmakers' and isinstance(value, list):
                            print(f"    📚 Bookmakers count: {len(value)}")
                            for i, bookmaker in enumerate(value[:2]):  # Показываем первые 2
                                print(f"      Bookmaker {i+1}: {bookmaker.get('title', 'Unknown')}")
                                markets = bookmaker.get('markets', [])
                                print(f"        Markets: {len(markets)}")
                                for market in markets:
                                    print(f"          - {market.get('key', 'Unknown')}: {len(market.get('outcomes', []))} outcomes")
            else:
                print("❌ Нет ID у события")
        else:
            print("❌ Нет WNBA событий")
            
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_odds_detailed()
