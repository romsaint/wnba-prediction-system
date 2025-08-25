#!/usr/bin/env python3
"""
Простой скрипт для получения расписания WNBA на следующие 7 дней
"""

import sys
import os
from datetime import datetime, timedelta

# Добавляем src в путь для импорта
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

try:
    from espn_manager import ESPNManager
except ImportError:
    print("❌ Не удалось импортировать ESPNManager")
    print("Убедитесь, что файл src/espn_manager.py существует")
    sys.exit(1)

def get_wnba_schedule_7_days():
    """Получение расписания WNBA на следующие 7 дней"""
    
    print("🏀 Получение расписания WNBA на следующие 7 дней")
    print("=" * 60)
    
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
        print("\n�� РАСПИСАНИЕ WNBA НА СЛЕДУЮЩИЕ 7 ДНЕЙ:")
        print("=" * 60)
        
        # Группируем матчи по дням
        schedule_df['date'] = pd.to_datetime(schedule_df['date'])
        schedule_df = schedule_df.sort_values(['date', 'time'])
        
        current_date = None
        for _, match in schedule_df.iterrows():
            match_date = match['date'].strftime('%Y-%m-%d')
            
            # Показываем заголовок дня
            if match_date != current_date:
                current_date = match_date
                weekday = match['date'].strftime('%A')
                print(f"\n📅 {match_date} ({weekday})")
                print("-" * 40)
            
            # Форматируем время
            time_str = match['time'] if pd.notna(match['time']) else "TBD"
            
            # Показываем матч
            print(f"🕐 {time_str} | {match['away_team']} @ {match['home_team']}")
            
            # Показываем арену если есть
            if pd.notna(match['venue']) and match['venue']:
                print(f"   🏟️ {match['venue']}")
                if pd.notna(match['city']) and match['city']:
                    print(f"   �� {match['city']}, {match['state']}")
            
            # Показываем статус
            status = match['status']
            if status and status != 'scheduled':
                print(f"   📊 Статус: {status}")
            
            print()
        
        # Показываем статистику
        print("📊 СТАТИСТИКА:")
        print(f"   Всего матчей: {len(schedule_df)}")
        print(f"   Дней с матчами: {schedule_df['date'].nunique()}")
        
        # Показываем команды
        all_teams = set(schedule_df['home_team'].tolist() + schedule_df['away_team'].tolist())
        print(f"   Команд участвует: {len(all_teams)}")
        
        # Показываем арены
        venues = schedule_df['venue'].dropna().unique()
        if len(venues) > 0:
            print(f"   Арен: {len(venues)}")
        
    except Exception as e:
        print(f"❌ Ошибка при получении расписания: {str(e)}")
        print("Проверьте логи для деталей")

if __name__ == "__main__":
    get_wnba_schedule_7_days()
