#!/usr/bin/env python3
"""
Проверка команд ESPN API
"""

import sys
sys.path.append('src')

from espn_manager import ESPNManager

def test_espn_teams():
    """Проверяем команды ESPN API"""
    print("🔍 ПРОВЕРКА КОМАНД ESPN API")
    print("=" * 50)
    
    try:
        espn = ESPNManager()
        
        # Получаем 3-дневное расписание
        print("📋 Получаем 3-дневное расписание...")
        schedule = espn.get_3_day_schedule()
        
        if not schedule.empty:
            print(f"✅ Найдено {len(schedule)} матчей")
            print("\n📊 Команды в расписании:")
            
            teams = set()
            for _, match in schedule.iterrows():
                home_team = match.get('home_team', 'Unknown')
                away_team = match.get('away_team', 'Unknown')
                teams.add(home_team)
                teams.add(away_team)
                print(f"  {home_team} vs {away_team}")
            
            print(f"\n🏀 Всего уникальных команд: {len(teams)}")
            print("Список команд:")
            for team in sorted(teams):
                print(f"  - {team}")
        else:
            print("❌ Расписание не получено")
            
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_espn_teams()
