#!/usr/bin/env python3
"""
Упрощенный скрипт для получения расписания WNBA
"""

import requests
import pandas as pd
from datetime import datetime, timedelta
import json

def get_wnba_schedule_simple():
    """Получение расписания WNBA через ESPN API"""
    
    print("🏀 Получение расписания WNBA на следующие 7 дней")
    print("=" * 60)
    
    try:
        # Определяем даты (следующие 7 дней)
        today = datetime.now()
        start_date = today.strftime('%Y%m%d')
        end_date = (today + timedelta(days=6)).strftime('%Y%m%d')
        
        print(f"📅 Период: {start_date} - {end_date}")
        
        # ESPN API endpoint
        url = "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard"
        params = {
            'dates': f"{start_date}-{end_date}",
            'limit': 100
        }
        
        print("�� Подключение к ESPN API...")
        
        # Делаем запрос
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        
        if 'events' not in data or not data['events']:
            print("⚠️ Матчи не найдены")
            print("Возможные причины:")
            print("- Сезон WNBA завершен")
            print("- Нет матчей в указанном диапазоне")
            return
        
        events = data['events']
        print(f"✅ Найдено {len(events)} матчей")
        
        # Показываем расписание
        print("\n�� РАСПИСАНИЕ WNBA НА СЛЕДУЮЩИЕ 7 ДНЕЙ:")
        print("=" * 60)
        
        # Группируем по дням
        matches_by_date = {}
        
        for event in events:
            try:
                # Извлекаем дату
                date_str = event.get('date', '')
                if 'T' in date_str:
                    date_obj = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                    date_key = date_obj.strftime('%Y-%m-%d')
                    time_str = date_obj.strftime('%H:%M')
                else:
                    continue
                
                # Извлекаем команды
                home_team = ""
                away_team = ""
                
                if 'competitions' in event and len(event['competitions']) > 0:
                    competition = event['competitions'][0]
                    if 'competitors' in competition:
                        for competitor in competition['competitors']:
                            if competitor.get('homeAway') == 'home':
                                home_team = competitor.get('team', {}).get('name', '')
                            elif competitor.get('homeAway') == 'away':
                                away_team = competitor.get('team', {}).get('name', '')
                
                if home_team and away_team:
                    if date_key not in matches_by_date:
                        matches_by_date[date_key] = []
                    
                    matches_by_date[date_key].append({
                        'time': time_str,
                        'away_team': away_team,
                        'home_team': home_team,
                        'status': event.get('status', {}).get('type', {}).get('name', 'scheduled')
                    })
                    
            except Exception as e:
                continue
        
        # Показываем матчи по дням
        for date in sorted(matches_by_date.keys()):
            weekday = datetime.strptime(date, '%Y-%m-%d').strftime('%A')
            print(f"\n�� {date} ({weekday})")
            print("-" * 40)
            
            matches = sorted(matches_by_date[date], key=lambda x: x['time'])
            
            for match in matches:
                print(f"🕐 {match['time']} | {match['away_team']} @ {match['home_team']}")
                
                if match['status'] != 'scheduled':
                    print(f"   📊 Статус: {match['status']}")
                print()
        
        # Статистика
        total_matches = sum(len(matches) for matches in matches_by_date.values())
        print("📊 СТАТИСТИКА:")
        print(f"   Всего матчей: {total_matches}")
        print(f"   Дней с матчами: {len(matches_by_date)}")
        
        # Сохраняем в файл
        output_file = "wnba_schedule_7_days.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump({
                'period': f"{start_date}-{end_date}",
                'total_matches': total_matches,
                'schedule': matches_by_date
            }, f, ensure_ascii=False, indent=2)
        
        print(f"\n💾 Расписание сохранено в файл: {output_file}")
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Ошибка подключения к API: {e}")
        print("Проверьте интернет-соединение")
    except Exception as e:
        print(f"❌ Ошибка: {e}")

if __name__ == "__main__":
    get_wnba_schedule_simple()
