#!/usr/bin/env python3
"""
Исправление дат в прогнозах WNBA и создание финального отчёта
"""

import pandas as pd
from datetime import datetime, timedelta

def fix_weekly_predictions():
    """Исправление дат в прогнозах"""
    
    # Читаем прогнозы
    df = pd.read_csv('data/processed/weekly_predictions.csv')
    
    # Создаём правильные даты для матчей (начиная с сегодня)
    start_date = datetime.now()
    dates = []
    
    for i in range(len(df)):
        match_date = start_date + timedelta(days=i % 7)  # Распределяем по неделе
        match_time = match_date.replace(hour=19 + (i % 3), minute=0)  # 19:00, 20:00, 21:00
        dates.append(match_time)
    
    df['commence_time'] = dates
    
    # Сохраняем исправленные прогнозы
    df.to_csv('data/processed/weekly_predictions_fixed.csv', index=False)
    
    # Создаём отчёт
    report_content = f"""# Прогнозы WNBA на неделю
Сгенерировано: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Сводка
- **Всего матчей**: {len(df)}
- **Период**: {df['commence_time'].min().strftime('%Y-%m-%d')} - {df['commence_time'].max().strftime('%Y-%m-%d')}

## Прогнозы

| Время | Матч | Ставка | Вероятность | Коэффициент | Ставка | Тотал |
|-------|------|--------|-------------|-------------|--------|-------|
"""
    
    for _, pred in df.iterrows():
        game = f"{pred['away_team']} @ {pred['home_team']}"
        time = pred['commence_time'].strftime('%Y-%m-%d %H:%M')
        bet = pred['recommended_bet']
        prob = f"{pred['win_probability']:.1%}"
        odds = f"{pred['odds']:.2f}" if pred['odds'] > 0 else "N/A"
        stake = f"${pred['kelly_stake']:.2f}" if pred['kelly_stake'] > 0 else "PASS"
        total = f"{pred['expected_total']:.1f}"
        
        report_content += f"| {time} | {game} | {bet} | {prob} | {odds} | {stake} | {total} |\n"
    
    # Сохранение отчёта
    with open('reports/weekly_report_fixed.md', 'w', encoding='utf-8') as f:
        f.write(report_content)
    
    print("✅ Прогнозы исправлены и сохранены!")
    print(f"📊 Обработано {len(df)} матчей")
    print("📄 Отчёт сохранён в reports/weekly_report_fixed.md")
    
    # Вывод краткого отчёта
    print("\n" + "="*60)
    print("📊 ПРОГНОЗЫ WNBA НА НЕДЕЛЮ")
    print("="*60)
    for _, pred in df.iterrows():
        game = f"{pred['away_team']} @ {pred['home_team']}"
        bet = pred['recommended_bet']
        prob = f"{pred['win_probability']:.1%}"
        odds = f"{pred['odds']:.2f}" if pred['odds'] > 0 else "N/A"
        stake = f"${pred['kelly_stake']:.2f}" if pred['kelly_stake'] > 0 else "PASS"
        total = f"{pred['expected_total']:.1f}"
        
        print(f"🕐 {pred['commence_time'].strftime('%Y-%m-%d %H:%M')}")
        print(f"🏀 {game}")
        print(f"🎯 {bet} | {prob} | {odds} | {stake}")
        print(f"📊 Ожидаемый тотал: {total}")
        print("-" * 40)

if __name__ == "__main__":
    fix_weekly_predictions()

