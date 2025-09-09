#!/usr/bin/env python3
"""
ГЛАВНЫЙ СКРИПТ ДЛЯ ЗАПУСКА ПРОДВИНУТОЙ СИСТЕМЫ ПРОГНОЗИРОВАНИЯ WNBA
Включает все возможные зависимости: ансамбль моделей, анализ ставок, управление рисками
"""

import sys
import argparse
from pathlib import Path

# Добавляем пути для импорта
sys.path.append('.')
sys.path.append('tools')

from advanced_predictions_system import AdvancedPredictionsSystem

def main():
    """Основная функция"""
    parser = argparse.ArgumentParser(description='Advanced WNBA Predictions System')
    parser.add_argument('--days', type=int, default=7, 
                       help='Number of days ahead to predict (default: 7)')
    parser.add_argument('--risk-profile', choices=['conservative', 'moderate', 'aggressive'], 
                       default='moderate', help='Risk profile for betting (default: moderate)')
    parser.add_argument('--bankroll', type=float, default=10000.0, 
                       help='Bankroll amount (default: 10000)')
    parser.add_argument('--min-confidence', type=float, default=0.6,
                       help='Minimum confidence threshold (default: 0.6)')
    parser.add_argument('--min-edge', type=float, default=0.05,
                       help='Minimum edge for betting recommendations (default: 0.05)')
    parser.add_argument('--max-kelly', type=float, default=0.25,
                       help='Maximum Kelly fraction (default: 0.25)')
    
    args = parser.parse_args()
    
    print("🏀 ADVANCED WNBA PREDICTIONS SYSTEM")
    print("=" * 60)
    print(f"📅 Predicting next {args.days} days")
    print(f"💰 Bankroll: ${args.bankroll:,.0f}")
    print(f"🎯 Risk Profile: {args.risk_profile}")
    print(f"📊 Min Confidence: {args.min_confidence:.1%}")
    print(f"📈 Min Edge: {args.min_edge:.1%}")
    print(f"🎲 Max Kelly: {args.max_kelly:.1%}")
    print("=" * 60)
    
    # Создаем систему
    system = AdvancedPredictionsSystem()
    
    # Настраиваем параметры
    system.config['risk_profile'] = args.risk_profile
    system.config['bankroll'] = args.bankroll
    system.config['min_confidence'] = args.min_confidence
    system.config['min_edge'] = args.min_edge
    system.config['max_kelly_fraction'] = args.max_kelly
    
    # Запускаем анализ
    result = system.run_advanced_analysis(days_ahead=args.days)
    
    if result['success']:
        print(f"\n✅ SUCCESS!")
        print(f"📊 Generated {result['predictions_count']} advanced predictions")
        print(f"📊 High confidence: {result['high_confidence']}")
        print(f"💰 Betting recommendations: {result['betting_recommendations']}")
        print(f"📈 Odds available: {result['odds_available']}")
        print(f"\n📁 Files created:")
        print(f"   JSON: {result['json_file']}")
        print(f"   Report: {result['report_file']}")
        print(f"   Latest: {result['latest_file']}")
        
        # Показываем топ-5 прогнозов
        print(f"\n🎯 TOP 5 PREDICTIONS:")
        try:
            import json
            with open(result['json_file'], 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            predictions = data['predictions']
            top_predictions = sorted(predictions, key=lambda x: x['confidence'], reverse=True)[:5]
            
            for i, pred in enumerate(top_predictions, 1):
                print(f"   {i}. {pred['home_team']} vs {pred['away_team']} ({pred['date']})")
                print(f"      Winner: {pred['predicted_winner']} ({pred['confidence']:.1%})")
                print(f"      Level: {pred['confidence_level']}")
                if pred.get('betting_analysis', {}).get('recommendation'):
                    bet = pred['betting_analysis']['recommendation']
                    print(f"      💰 Bet: {bet['team']} @ {bet['odds']:.2f} (Edge: {bet['edge']:.1%})")
                print()
                
        except Exception as e:
            print(f"   Error showing top predictions: {e}")
        
        # Показываем статистику по командам
        print(f"🏆 TEAM PREDICTIONS:")
        try:
            team_stats = {}
            for pred in predictions:
                winner = pred['predicted_winner']
                team_stats[winner] = team_stats.get(winner, 0) + 1
            
            for team, wins in sorted(team_stats.items(), key=lambda x: x[1], reverse=True):
                print(f"   {team}: {wins} predicted wins")
                
        except Exception as e:
            print(f"   Error showing team stats: {e}")
        
        print(f"\n🎉 Analysis completed successfully!")
        return 0
    else:
        print(f"\n❌ FAILED!")
        print(f"Error: {result['message']}")
        return 1

if __name__ == "__main__":
    exit(main())

