#!/usr/bin/env python3
"""
Получение РЕАЛЬНОГО расписания WNBA на следующие 7 дней
"""

import sys
import os
from datetime import datetime, timedelta

# Добавляем src в путь для импорта
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

try:
    from espn_manager import ESPNManager
    import pandas as pd
except ImportError as e:
    print(f"❌ Ошибка импорта: {e}")
    print("Убедитесь, что файл src/espn_manager.py существует и установлены зависимости")
    sys.exit(1)

def get_real_wnba_schedule():
    """Получение РЕАЛЬНОГО расписания WNBA на следующие 7 дней"""
    
    print("🏀 Получение РЕАЛЬНОГО расписания WNBA на следующие 7 дней")
    print("=" * 70)
    
    try:
        # Инициализируем ESPN Manager
        espn_manager = ESPNManager()
        
        # Проверяем подключение к API
        print("🔌 Проверка подключения к ESPN API...")
        if not espn_manager.validate_api_connection():
            print("❌ Не удалось подключиться к ESPN API")
            print("Проверьте интернет-соединение")
            return
        
        print("✅ Подключение к ESPN API успешно")
        
        # Получаем расписание на 7 дней
        print("\n📅 Загрузка расписания...")
        schedule_df = espn_manager.get_7_day_schedule()
        
        if schedule_df.empty:
            print("⚠️ Расписание не найдено или API недоступен")
            print("Возможные причины:")
            print("- Сезон WNBA завершен")
            print("- API временно недоступен")
            print("- Нет матчей в указанном диапазоне дат")
            return
        
        print(f"✅ Найдено {len(schedule_df)} матчей")
        
        # Показываем расписание по дням
        print("\n�� РЕАЛЬНОЕ РАСПИСАНИЕ WNBA НА СЛЕДУЮЩИЕ 7 ДНЕЙ:")
        print("=" * 70)
        
        # Группируем матчи по дням
        schedule_df['date'] = pd.to_datetime(schedule_df['date'])
        schedule_df = schedule_df.sort_values(['datetime', 'time'])
        
        current_date = None
        for _, match in schedule_df.iterrows():
            match_date = match['date'].strftime('%Y-%m-%d')
            
            # Показываем заголовок дня
            if match_date != current_date:
                current_date = match_date
                weekday = match['date'].strftime('%A')
                print(f"\n📅 {match_date} ({weekday})")
                print("-" * 50)
            
            # Форматируем время
            time_str = match['time'] if pd.notna(match['time']) else "TBD"
            
            # Показываем матч
            print(f"🕐 {time_str} | {match['away_team']} @ {match['home_team']}")
            
            # Показываем арену если есть
            if pd.notna(match['venue']) and match['venue']:
                print(f"   🏟️ {match['venue']}")
                if pd.notna(match['city']) and match['city']:
                    print(f"   �� {match['city']}, {match['state']}")
            
            # Показываем статус и счет
            status = match['status']
            if status == 'live' or status == 'in progress':
                away_score = match['away_score'] or 0
                home_score = match['home_score'] or 0
                print(f"   🔴 LIVE | {match['away_team']}: {away_score} - {match['home_team']}: {home_score}")
            elif status == 'finished':
                away_score = match['away_score'] or 0
                home_score = match['home_score'] or 0
                print(f"   ✅ FINISHED | {match['away_team']}: {away_score} - {match['home_team']}: {home_score}")
            elif status != 'scheduled':
                print(f"   📊 Статус: {status}")
            
            print()
        
        # Показываем статистику
        print("📊 СТАТИСТИКА:")
        print(f"   Всего матчей: {len(schedule_df)}")
        print(f"   Дней с матчами: {schedule_df['date'].nunique()}")
        
        # Показываем команды
        all_teams = set(schedule_df['home_team'].tolist() + schedule_df['away_team'].tolist())
        print(f"   Команд участвует: {len(all_teams)}")
        print(f"   Команды: {', '.join(sorted(all_teams))}")
        
        # Показываем арены
        venues = schedule_df['venue'].dropna().unique()
        if len(venues) > 0:
            print(f"   Арен: {len(venues)}")
        
        # Сохраняем в файл
        output_file = "real_wnba_schedule_7_days.json"
        schedule_dict = {
            'period': f"{datetime.now().strftime('%Y%m%d')}-{(datetime.now() + timedelta(days=6)).strftime('%Y%m%d')}",
            'total_matches': len(schedule_df),
            'schedule': {},
            'teams': sorted(list(all_teams)),
            'timestamp': datetime.now().isoformat()
        }
        
        # Группируем по дням для JSON
        for _, match in schedule_df.iterrows():
            date_key = match['date'].strftime('%Y-%m-%d')
            if date_key not in schedule_dict['schedule']:
                schedule_dict['schedule'][date_key] = []
            
            schedule_dict['schedule'][date_key].append({
                'time': match['time'],
                'away_team': match['away_team'],
                'home_team': match['home_team'],
                'venue': match['venue'],
                'status': match['status'],
                'away_score': match['away_score'],
                'home_score': match['home_score']
            })
        
        with open(output_file, 'w', encoding='utf-8') as f:
            import json
            json.dump(schedule_dict, f, ensure_ascii=False, indent=2)
        
        print(f"\n💾 РЕАЛЬНОЕ расписание сохранено в файл: {output_file}")
        
    except Exception as e:
        print(f"❌ Ошибка при получении расписания: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    get_real_wnba_schedule()

