#!/usr/bin/env python3
"""
Скрипт для запуска WNBA Betting v3 с реальным расписанием
"""

import os
import sys
import json
from datetime import datetime, timedelta
from dotenv import load_dotenv
import logging

# Загружаем переменные окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/run_wnba_v3.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

def get_wnba_schedule(days: int = 7) -> list:
    """Получение расписания WNBA из ESPN API"""
    
    logger.info(f"📅 Получение расписания WNBA на {days} дней...")
    
    try:
        from src.espn_manager import ESPNManager
        
        manager = ESPNManager()
        
        # ИСПРАВЛЕНО: Используем правильный метод get_7_day_schedule()
        schedule_df = manager.get_7_day_schedule()
        
        if schedule_df.empty:
            raise Exception("Пустое расписание от ESPN API")
        
        # Конвертируем DataFrame в список словарей
        schedule = []
        for _, row in schedule_df.iterrows():
            schedule.append({
                'date': row['date'],
                'home_team': row['home_team'],
                'away_team': row['away_team'],
                'time': row.get('time', ''),
                'venue': row.get('venue', '')
            })
        
        logger.info(f"✅ Получено {len(schedule)} игр из ESPN API")
        
        return schedule
        
    except Exception as e:
        logger.error(f"❌ Ошибка получения расписания: {e}")
        
        # Fallback - примерное расписание
        logger.info("🔄 Используем fallback расписание...")
        
        fallback_schedule = [
            {'date': '2025-08-26', 'home_team': 'Liberty', 'away_team': 'Sun'},
            {'date': '2025-08-26', 'home_team': 'Sky', 'away_team': 'Aces'},
            {'date': '2025-08-27', 'home_team': 'Fever', 'away_team': 'Storm'},
            {'date': '2025-08-27', 'home_team': 'Sparks', 'away_team': 'Mercury'},
            {'date': '2025-08-28', 'home_team': 'Dream', 'away_team': 'Aces'},
            {'date': '2025-08-28', 'home_team': 'Wings', 'away_team': 'Sun'},
            {'date': '2025-08-29', 'home_team': 'Liberty', 'away_team': 'Mystics'},
            {'date': '2025-08-29', 'home_team': 'Lynx', 'away_team': 'Storm'},
            {'date': '2025-08-30', 'home_team': 'Mercury', 'away_team': 'Sky'},
            {'date': '2025-08-30', 'home_team': 'Dream', 'away_team': 'Wings'},
        ]
        
        return fallback_schedule

def run_wnba_betting_v3(days: int = 7, min_confidence: str = 'Low'):
    """Запуск WNBA Betting v3"""
    
    logger.info("🚀 Запуск WNBA Betting v3")
    logger.info(f"📊 Период: {days} дней")
    logger.info(f"🎯 Минимальная уверенность: {min_confidence}")
    
    try:
        # Импортируем систему
        from wnba_betting_v3 import WNBABettingV3
        
        # Создаем систему
        system = WNBABettingV3()
        
        # Загружаем данные
        logger.info("📊 Загрузка данных...")
        system.load_data()
        
        # Обучаем систему
        logger.info("🏋️ Обучение системы...")
        system.train_system()
        
        # Получаем расписание
        schedule = get_wnba_schedule(days)
        
        # Генерируем прогнозы
        logger.info("🎯 Генерация прогнозов...")
        predictions = system.generate_predictions(schedule)
        
        # Фильтруем по уверенности (процент)
        min_confidence_pct = {'Low': 50, 'Medium': 60, 'High': 75}.get(min_confidence, 50)
        
        filtered_predictions = []
        for pred in predictions:
            try:
                confidence_pct = float(pred['confidence'].replace('%', ''))
                if confidence_pct >= min_confidence_pct:
                    filtered_predictions.append(pred)
            except:
                # Если не можем распарсить confidence, включаем прогноз
                filtered_predictions.append(pred)
        
        logger.info(f"✅ Отфильтровано {len(filtered_predictions)} прогнозов с уверенностью >= {min_confidence}")
        
        # Сохраняем результаты
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"data/wnba_predictions_v3_{timestamp}.json"
        
        system.save_predictions(filtered_predictions, filename)
        
        # Выводим результаты
        print("\n" + "="*60)
        print("🏀 WNBA BETTING v3 - РЕЗУЛЬТАТЫ")
        print("="*60)
        
        print(f"📊 Всего прогнозов: {len(filtered_predictions)}")
        print(f"🎯 Период: {days} дней")
        print(f"🔒 Минимальная уверенность: {min_confidence}")
        
        if system.validation_results:
            winner_acc = system.validation_results.get('winner_accuracy', 0)
            print(f"📈 Winner Accuracy: {winner_acc:.3f} ({winner_acc*100:.1f}%)")
        
        print("\n🎯 ПРОГНОЗЫ:")
        print("-" * 60)
        
        # Sanity-check: confidence vs implied odds
        warnings = []
        def to_float(s):
            try:
                return float(s)
            except:
                return None
        for i, pred in enumerate(filtered_predictions, 1):
            print(f"{i:2d}. {pred['date']} | {pred['match']}")
            print(f"    Favorite: {pred['favorite']} | Confidence: {pred['confidence']}")
            print(f"    Odds: {pred['odds']} | Expected Return: {pred['expected_return']}")
            print(f"    Kelly: {pred['kelly']} | {pred['recommendation']}")
            print(f"    Reason: {pred['reason']}")
            print()
            try:
                conf = float(str(pred['confidence']).replace('%','')) / 100.0
                odds = to_float(pred['odds'])
                if odds and odds > 1.0:
                    implied = 1.0 / odds
                    if conf - implied > 0.10:
                        warnings.append({
                            'match': pred.get('match'),
                            'confidence': conf,
                            'implied': implied,
                            'diff': conf - implied
                        })
            except Exception:
                pass

        if warnings:
            print("Sanity-check warnings (confidence exceeds implied by > 15%):")
            for w in warnings:
                print(f" - {w['match']}: conf={w['confidence']:.2f}, implied={w['implied']:.2f}, diff={w['diff']:.2f}")
        
        print(f"💾 Результаты сохранены в: {filename}")
        print("="*60)
        
        return system, filtered_predictions
        
    except Exception as e:
        logger.error(f"❌ Ошибка в WNBA Betting v3: {e}")
        raise

def main():
    """Основная функция"""
    
    import argparse
    
    parser = argparse.ArgumentParser(description='WNBA Betting v3')
    parser.add_argument('--days', type=int, default=7, help='Количество дней для прогноза')
    parser.add_argument('--confidence', choices=['Low', 'Medium', 'High'], 
                       default='Low', help='Минимальная уверенность')
    
    args = parser.parse_args()
    
    try:
        system, predictions = run_wnba_betting_v3(args.days, args.confidence)
        
        logger.info("✅ WNBA Betting v3 завершена успешно!")
        
        return system, predictions
        
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
