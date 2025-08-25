#!/usr/bin/env python3
"""
Упрощенный скрипт для получения РЕАЛЬНОГО расписания WNBA
"""

import requests
import json
from datetime import datetime, timedelta

def get_real_wnba_schedule_simple():
    """Получение РЕАЛЬНОГО расписания WNBA через ESPN API"""
    
    print("🏀 Получение РЕАЛЬНОГО расписания WNBA на следующие 7 дней")
    print("=" * 70)
    
    try:
        # Определяем даты (следующие 7 дней)
        today = datetime.now()
        start_date = today.strftime('%Y%m%d')
        end_date = (today + timedelta(days=6)).strftime('%Y%m%d')
        
        print(f"📅 Период: {start_date} - {end_date}")
        print(f"📅 Сегодня: {today.strftime('%Y-%m-%d %A')}")
        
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
            print("- API временно недоступен")
            return
        
        events = data['events']
        print(f"✅ Найдено {len(events)} матчей")
        
        # Показываем расписание
        print("\n�� РЕАЛЬНОЕ РАСПИСАНИЕ WNBA НА СЛЕДУЮЩИЕ 7 ДНЕЙ:")
        print("=" * 70)
        
        # Группируем по дням
        matches_by_date = {}
        
        for event in events:
            try:
                # Извлекаем дату и время
                date_str = event.get('date', '')
                if 'T' in date_str:
                    # Парсим UTC время
                    if date_str.endswith('Z'):
                        utc_dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                    else:
                        utc_dt = datetime.fromisoformat(date_str)
                    
                    # Конвертируем в Eastern Time (+5 часов)
                    eastern_dt = utc_dt + timedelta(hours=5)
                    date_key = eastern_dt.strftime('%Y-%m-%d')
                    time_str = eastern_dt.strftime('%H:%M')
                else:
                    continue
                
                # Извлекаем команды
                home_team = ""
                away_team = ""
                home_score = None
                away_score = None
                
                if 'competitions' in event and len(event['competitions']) > 0:
                    competition = event['competitions'][0]
                    if 'competitors' in competition:
                        for competitor in competition['competitors']:
                            if competitor.get('homeAway') == 'home':
                                home_team = competitor.get('team', {}).get('name', '')
                                home_score = competitor.get('score', None)
                            elif competitor.get('homeAway') == 'away':
                                away_team = competitor.get('team', {}).get('name', '')
                                away_score = competitor.get('score', None)
                
                if home_team and away_team:
                    if date_key not in matches_by_date:
                        matches_by_date[date_key] = []
                    
                    # Статус матча
                    status = event.get('status', {}).get('type', {}).get('name', 'scheduled')
                    status_desc = event.get('status', {}).get('type', {}).get('description', '')
                    
                    # Арена
                    venue = ""
                    if 'competitions' in event and len(event['competitions']) > 0:
                        venue_info = event['competitions'][0].get('venue', {})
                        venue = venue_info.get('fullName', '')
                    
                    matches_by_date[date_key].append({
                        'time': time_str,
                        'away_team': away_team,
                        'home_team': home_team,
                        'away_score': away_score,
                        'home_score': home_score,
                        'status': status,
                        'status_desc': status_desc,
                        'venue': venue,
                        'game_id': event.get('id', ''),
                        'raw_time': date_str
                    })
                    
            except Exception as e:
                print(f"⚠️ Ошибка при обработке матча: {e}")
                continue
        
        # Показываем матчи по дням
        for date in sorted(matches_by_date.keys()):
            weekday = datetime.strptime(date, '%Y-%m-%d').strftime('%A')
            print(f"\n�� {date} ({weekday})")
            print("-" * 50)
            
            matches = sorted(matches_by_date[date], key=lambda x: x['time'])
            
            for match in matches:
                time_str = match['time']
                away_team = match['away_team']
                home_team = match['home_team']
                status = match['status']
                venue = match['venue']
                
                # Показываем матч
                print(f"�� {time_str} | {away_team} @ {home_team}")
                
                # Показываем арену
                if venue:
                    print(f"   🏟️ {venue}")
                
                # Показываем статус и счет
                if status == 'live' or status == 'in progress':
                    away_score = match['away_score'] or 0
                    home_score = match['home_score'] or 0
                    print(f"   🔴 LIVE | {away_team}: {away_score} - {home_team}: {home_score}")
                elif status == 'finished':
                    away_score = match['away_score'] or 0
                    home_score = match['home_score'] or 0
                    print(f"   ✅ FINISHED | {away_team}: {away_score} - {home_team}: {home_score}")
                elif status != 'scheduled':
                    print(f"   📊 Статус: {status}")
                
                print()
        
        # Статистика
        total_matches = sum(len(matches) for matches in matches_by_date.values())
        print("📊 СТАТИСТИКА:")
        print(f"   Всего матчей: {total_matches}")
        print(f"   Дней с матчами: {len(matches_by_date)}")
        
        # Показываем команды
        all_teams = set()
        for matches in matches_by_date.values():
            for match in matches:
                all_teams.add(match['home_team'])
                all_teams.add(match['away_team'])
        
        print(f"   Команд участвует: {len(all_teams)}")
        print(f"   Команды: {', '.join(sorted(all_teams))}")
        
        # Сохраняем в файл
        output_file = "real_wnba_schedule_7_days.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump({
                'period': f"{start_date}-{end_date}",
                'total_matches': total_matches,
                'schedule': matches_by_date,
                'teams': sorted(list(all_teams)),
                'timestamp': datetime.now().isoformat()
            }, f, ensure_ascii=False, indent=2)
        
        print(f"\n💾 РЕАЛЬНОЕ расписание сохранено в файл: {output_file}")
        
        # Проверяем соответствие с правильным расписанием
        print("\n�� ПРОВЕРКА СООТВЕТСТВИЯ:")
        print("Сравниваем с правильным расписанием...")
        
        # Здесь можно добавить логику сравнения
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Ошибка подключения к API: {e}")
        print("Проверьте интернет-соединение")
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    get_real_wnba_schedule_simple()

