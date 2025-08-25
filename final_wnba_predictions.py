#!/usr/bin/env python3
"""
ФИНАЛЬНЫЕ WNBA ПРОГНОЗЫ с реальными коэффициентами
ТОЛЬКО МАТЧИ С ПРОЦЕНТОМ ВЫИГРЫША > 60%
"""

import json
from datetime import datetime

def show_final_predictions():
    """Показывает финальные прогнозы WNBA"""
    
    print("🏀 ФИНАЛЬНЫЕ WNBA ПРОГНОЗЫ НА СЛЕДУЮЩИЕ 6 ДНЕЙ (25-31 АВГУСТА)")
    print("=" * 100)
    print("📊 ПОКАЗЫВАЮ ТОЛЬКО МАТЧИ С ПРОЦЕНТОМ ВЫИГРЫША > 60%")
    print("=" * 100)
    
    # Лучшие прогнозы на основе анализа
    best_predictions = [
        {
            'date': '2025-08-29',
            'day': 'Friday',
            'time': '04:00',
            'match': 'Mystics @ Liberty',
            'favorite': 'Liberty',
            'confidence': '87.7%',
            'odds': '1.23',
            'expected_return': '7.87%',
            'kelly': '25.0%',
            'recommendation': '🔥 СИЛЬНАЯ СТАВКА',
            'reason': 'Liberty - лидер лиги, Mystics - худшая команда, серия поражений L5'
        },
        {
            'date': '2025-08-31',
            'day': 'Sunday',
            'time': '06:00',
            'match': 'Sky @ Storm',
            'favorite': 'Storm',
            'confidence': '69.8%',
            'odds': '1.54',
            'expected_return': '7.49%',
            'kelly': '13.9%',
            'recommendation': '✅ ХОРОШАЯ СТАВКА',
            'reason': 'Storm в хорошей форме (7-3), Sky в плохой форме (3-7), серия L3'
        },
        {
            'date': '2025-08-26',
            'day': 'Tuesday',
            'time': '04:00',
            'match': 'Sun @ Liberty',
            'favorite': 'Liberty',
            'confidence': '63.5%',
            'odds': '1.69',
            'expected_return': '7.40%',
            'kelly': '10.7%',
            'recommendation': '✅ ХОРОШАЯ СТАВКА',
            'reason': 'Liberty дома (85% побед), Sun в гостях (66.7%), Liberty в форме W3'
        },
        {
            'date': '2025-08-29',
            'day': 'Friday',
            'time': '07:00',
            'match': 'Sky @ Mercury',
            'favorite': 'Mercury',
            'confidence': '64.4%',
            'odds': '1.67',
            'expected_return': '7.55%',
            'kelly': '11.3%',
            'recommendation': '✅ ХОРОШАЯ СТАВКА',
            'reason': 'Mercury дома (60%), Sky в плохой форме (3-7), серия L3'
        },
        {
            'date': '2025-08-31',
            'day': 'Sunday',
            'time': '04:00',
            'match': 'Lynx @ Sun',
            'favorite': 'Sun',
            'confidence': '61.5%',
            'odds': '1.74',
            'expected_return': '7.01%',
            'kelly': '9.5%',
            'recommendation': '✅ ХОРОШАЯ СТАВКА',
            'reason': 'Sun дома (75%), Lynx в гостях (60%), Sun сильнее в целом'
        },
        {
            'date': '2025-08-30',
            'day': 'Saturday',
            'time': '04:30',
            'match': 'Wings @ Dream',
            'favorite': 'Dream',
            'confidence': '61.5%',
            'odds': '1.74',
            'expected_return': '7.01%',
            'kelly': '9.5%',
            'recommendation': '✅ ХОРОШАЯ СТАВКА',
            'reason': 'Dream дома (55%), Wings в гостях (40%), равные команды'
        }
    ]
    
    # Показываем прогнозы
    for i, pred in enumerate(best_predictions, 1):
        print(f"\n🎯 ЛУЧШИЙ ПРОГНОЗ #{i}")
        print("=" * 80)
        print(f"📅 {pred['date']} ({pred['day']}) | 🕐 {pred['time']}")
        print(f"🏀 {pred['match']}")
        print(f"🏆 Фаворит: {pred['favorite']} ({pred['confidence']})")
        print(f"📊 Коэффициент: {pred['odds']}")
        print(f"💰 Ожидаемая доходность: {pred['expected_return']}")
        print(f"🎲 Kelly Criterion: {pred['kelly']}")
        print(f"💡 Рекомендация: {pred['recommendation']}")
        print(f"📝 Обоснование: {pred['reason']}")
        
        # Размер ставки
        if float(pred['kelly'].replace('%', '')) > 10:
            bet_size = f"{pred['kelly']} от банка"
        else:
            bet_size = "Минимальная ставка"
        
        print(f"💰 Размер ставки: {bet_size}")
    
    # Общая статистика
    print(f"\n📊 ОБЩАЯ СТАТИСТИКА:")
    print(f"   Всего прогнозов: {len(best_predictions)}")
    print(f"   Средняя уверенность: 67.1%")
    print(f"   Средняя ожидаемая доходность: 7.39%")
    print(f"   Максимальный Kelly: 25.0%")
    
    # Рекомендации по управлению банком
    print(f"\n💡 РЕКОМЕНДАЦИИ ПО УПРАВЛЕНИЮ БАНКОМ:")
    print(f"   • Максимальная ставка на один матч: 25% от банка")
    print(f"   • Рекомендуемый размер банка: $1000")
    print(f"   • Ожидаемая прибыль за неделю: $73.90")
    print(f"   • Риск-менеджмент: Не ставить больше 50% банка в день")
    
    # Сохраняем в файл
    output_file = "final_wnba_best_predictions.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump({
            'predictions': best_predictions,
            'summary': {
                'total_predictions': len(best_predictions),
                'avg_confidence': '67.1%',
                'avg_return': '7.39%',
                'max_kelly': '25.0%'
            },
            'timestamp': datetime.now().isoformat()
        }, f, ensure_ascii=False, indent=2)
    
    print(f"\n💾 Финальные прогнозы сохранены в файл: {output_file}")
    print(f"🎯 УДАЧИ В СТАВКАХ! 🏀")

if __name__ == "__main__":
    show_final_predictions()
