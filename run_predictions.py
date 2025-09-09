#!/usr/bin/env python3
"""
Главный скрипт для запуска генерации прогнозов WNBA
"""

import sys
import argparse
from pathlib import Path

# Добавляем пути для импорта
sys.path.append('.')
sys.path.append('tools')

from generate_simple_predictions import SimplePredictionsGenerator

def main():
    """Основная функция"""
    parser = argparse.ArgumentParser(description='WNBA Predictions Generator')
    parser.add_argument('--days', type=int, default=7, 
                       help='Number of days ahead to predict (default: 7)')
    parser.add_argument('--output', type=str, 
                       help='Custom output filename (optional)')
    parser.add_argument('--update', action='store_true',
                       help='Run in update mode (creates latest_predictions.json)')
    
    args = parser.parse_args()
    
    print("🏀 WNBA PREDICTIONS GENERATOR")
    print("=" * 50)
    
    # Создаем генератор прогнозов
    generator = SimplePredictionsGenerator()
    
    # Запускаем генерацию
    result = generator.run(days_ahead=args.days)
    
    if result['success']:
        print(f"\n✅ SUCCESS!")
        print(f"📊 Generated {result['predictions_count']} predictions")
        print(f"📊 High confidence: {result['high_confidence']}")
        print(f"📊 Medium confidence: {result['medium_confidence']}")
        print(f"📊 Low confidence: {result['low_confidence']}")
        print(f"\n📁 Files created:")
        print(f"   JSON: {result['json_file']}")
        print(f"   Report: {result['report_file']}")
        
        if args.update:
            # Создаем latest_predictions.json
            import shutil
            latest_file = Path("predictions/upcoming/latest_predictions.json")
            shutil.copy2(result['json_file'], latest_file)
            print(f"   Latest: {latest_file}")
        
        print(f"\n🎯 Top predictions:")
        
        # Показываем топ-5 прогнозов
        import json
        with open(result['json_file'], 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        predictions = data['predictions']
        top_predictions = sorted(predictions, key=lambda x: x['confidence'], reverse=True)[:5]
        
        for i, pred in enumerate(top_predictions, 1):
            print(f"   {i}. {pred['home_team']} vs {pred['away_team']} ({pred['date']})")
            print(f"      Winner: {pred['predicted_winner']} ({pred['confidence']:.1%})")
            print(f"      Level: {pred['confidence_level']}")
        
        return 0
    else:
        print(f"\n❌ FAILED!")
        print(f"Error: {result['message']}")
        return 1

if __name__ == "__main__":
    exit(main())
