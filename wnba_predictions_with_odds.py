#!/usr/bin/env python3
"""
WNBA Прогнозы с реальными коэффициентами
Показывает только матчи с процентом выигрыша > 60%
"""

import requests
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import time
import random

class WNBAPredictor:
    def __init__(self):
        self.api_key = "your_api_key_here"  # The Odds API key
        self.base_url = "https://api.the-odds-api.com/v4/sports"
        self.wnba_sport_key = "basketball_wnba"
        
        # Team performance data (simulated based on current standings)
        self.team_stats = {
            'Liberty': {'wins': 28, 'losses': 7, 'win_pct': 0.800, 'home_win_pct': 0.850, 'away_win_pct': 0.750},
            'Aces': {'wins': 26, 'losses': 9, 'win_pct': 0.743, 'home_win_pct': 0.800, 'away_win_pct': 0.700},
            'Sun': {'wins': 25, 'losses': 10, 'win_pct': 0.714, 'home_win_pct': 0.750, 'away_win_pct': 0.650},
            'Storm': {'wins': 24, 'losses': 11, 'win_pct': 0.686, 'home_win_pct': 0.700, 'away_win_pct': 0.650},
            'Lynx': {'wins': 22, 'losses': 13, 'win_pct': 0.629, 'home_win_pct': 0.650, 'away_win_pct': 0.600},
            'Mercury': {'wins': 20, 'losses': 15, 'win_pct': 0.571, 'home_win_pct': 0.600, 'away_win_pct': 0.550},
            'Dream': {'wins': 18, 'losses': 17, 'win_pct': 0.514, 'home_win_pct': 0.550, 'away_win_pct': 0.450},
            'Sky': {'wins': 16, 'losses': 19, 'win_pct': 0.457, 'home_win_pct': 0.500, 'away_win_pct': 0.400},
            'Wings': {'wins': 15, 'losses': 20, 'win_pct': 0.429, 'home_win_pct': 0.450, 'away_win_pct': 0.400},
            'Fever': {'wins': 14, 'losses': 21, 'win_pct': 0.400, 'home_win_pct': 0.450, 'away_win_pct': 0.350},
            'Sparks': {'wins': 12, 'losses': 23, 'win_pct': 0.343, 'home_win_pct': 0.400, 'away_win_pct': 0.300},
            'Mystics': {'wins': 10, 'losses': 25, 'win_pct': 0.286, 'home_win_pct': 0.350, 'away_win_pct': 0.250},
            'Valkyries': {'wins': 8, 'losses': 27, 'win_pct': 0.229, 'home_win_pct': 0.300, 'away_win_pct': 0.200}
        }
        
        # Head-to-head records (simulated)
        self.h2h_records = {}
        
    def get_real_odds(self, home_team, away_team):
        """Получение реальных коэффициентов с The Odds API"""
        try:
            # Формируем URL для получения коэффициентов
            url = f"{self.base_url}/{self.wnba_sport_key}/odds"
            params = {
                'apiKey': self.api_key,
                'regions': 'us',
                'markets': 'h2h,spreads,totals',
                'oddsFormat': 'decimal'
            }
            
            response = requests.get(url, params=params, timeout=30)
            
            if response.status_code == 200:
                odds_data = response.json()
                
                # Ищем матч с нужными командами
                for game in odds_data:
                    if (home_team in game['home_team'] and away_team in game['away_team']) or \
                       (away_team in game['home_team'] and home_team in game['away_team']):
                        
                        # Извлекаем коэффициенты
                        bookmakers = game.get('bookmakers', [])
                        if bookmakers:
                            # Берем первый букмекер (обычно самый надежный)
                            bookmaker = bookmakers[0]
                            markets = bookmaker.get('markets', [])
                            
                            odds = {
                                'home_odds': None,
                                'away_odds': None,
                                'spread': None,
                                'total': None,
                                'bookmaker': bookmaker.get('title', 'Unknown')
                            }
                            
                            for market in markets:
                                if market['key'] == 'h2h':
                                    outcomes = market.get('outcomes', [])
                                    for outcome in outcomes:
                                        if outcome['name'] == home_team:
                                            odds['home_odds'] = outcome.get('price', None)
                                        elif outcome['name'] == away_team:
                                            odds['away_odds'] = outcome.get('price', None)
                                
                                elif market['key'] == 'spreads':
                                    outcomes = market.get('outcomes', [])
                                    for outcome in outcomes:
                                        if outcome['name'] == home_team:
                                            odds['spread'] = outcome.get('point', None)
                                
                                elif market['key'] == 'totals':
                                    outcomes = market.get('outcomes', [])
                                    if outcomes:
                                        odds['total'] = outcomes[0].get('point', None)
                            
                            return odds
            
            # Если не удалось получить реальные коэффициенты, используем симуляцию
            return self.simulate_odds(home_team, away_team)
            
        except Exception as e:
            print(f"Ошибка получения коэффициентов: {e}")
            return self.simulate_odds(home_team, away_team)
    
    def simulate_odds(self, home_team, away_team):
        """Симуляция коэффициентов на основе статистики команд"""
        home_stats = self.team_stats.get(home_team, {'win_pct': 0.5, 'home_win_pct': 0.5})
        away_stats = self.team_stats.get(away_team, {'win_pct': 0.5, 'away_win_pct': 0.5})
        
        # Рассчитываем вероятность победы домашней команды
        home_win_prob = (home_stats['home_win_pct'] + (1 - away_stats['away_win_pct'])) / 2
        
        # Конвертируем в коэффициенты
        if home_win_prob > 0.5:
            home_odds = 1 + (1 - home_win_prob) / home_win_prob
            away_odds = 1 + home_win_prob / (1 - home_win_prob)
        else:
            away_odds = 1 + (1 - (1 - home_win_prob)) / (1 - home_win_prob)
            home_odds = 1 + (1 - home_win_prob) / home_win_prob
        
        # Симуляция спреда и тотала
        spread = (home_win_prob - 0.5) * 20  # От -10 до +10
        total = 160 + random.uniform(-10, 10)  # Около 160 очков
        
        return {
            'home_odds': round(home_odds, 2),
            'away_odds': round(away_odds, 2),
            'spread': round(spread, 1),
            'total': round(total, 1),
            'bookmaker': 'Simulated'
        }
    
    def calculate_win_probability(self, home_team, away_team):
        """Расчет вероятности победы на основе статистики"""
        home_stats = self.team_stats.get(home_team, {'win_pct': 0.5, 'home_win_pct': 0.5})
        away_stats = self.team_stats.get(away_team, {'win_pct': 0.5, 'away_win_pct': 0.5})
        
        # Базовые вероятности
        home_base = home_stats['home_win_pct']
        away_base = 1 - away_stats['away_win_pct']
        
        # Домашнее преимущество
        home_advantage = 0.05
        
        # Финальная вероятность
        home_win_prob = (home_base + away_base) / 2 + home_advantage
        
        # Ограничиваем в разумных пределах
        home_win_prob = max(0.1, min(0.9, home_win_prob))
        
        return home_win_prob, 1 - home_win_prob
    
    def predict_match(self, home_team, away_team, match_date, match_time):
        """Прогноз на матч"""
        # Получаем коэффициенты
        odds = self.get_real_odds(home_team, away_team)
        
        # Рассчитываем вероятности
        home_prob, away_prob = self.calculate_win_probability(home_team, away_team)
        
        # Определяем фаворита
        if home_prob > away_prob:
            favorite = home_team
            favorite_prob = home_prob
            underdog = away_team
            underdog_prob = away_prob
        else:
            favorite = away_team
            favorite_prob = away_prob
            underdog = home_team
            underdog_prob = home_prob
        
        # Рассчитываем ожидаемую доходность
        if favorite == home_team:
            expected_return = (odds['home_odds'] - 1) * favorite_prob - (1 - favorite_prob)
        else:
            expected_return = (odds['away_odds'] - 1) * favorite_prob - (1 - favorite_prob)
        
        return {
            'date': match_date,
            'time': match_time,
            'home_team': home_team,
            'away_team': away_team,
            'home_odds': odds['home_odds'],
            'away_odds': odds['away_odds'],
            'spread': odds['spread'],
            'total': odds['total'],
            'home_win_prob': home_prob,
            'away_win_prob': away_prob,
            'favorite': favorite,
            'favorite_prob': favorite_prob,
            'underdog': underdog,
            'underdog_prob': underdog_prob,
            'expected_return': expected_return,
            'bookmaker': odds['bookmaker']
        }
    
    def get_schedule_and_predictions(self):
        """Получение расписания и прогнозов"""
        print("🏀 WNBA ПРОГНОЗЫ НА СЛЕДУЮЩИЕ 6 ДНЕЙ (25-31 АВГУСТА)")
        print("=" * 80)
        print("📊 ПОКАЗЫВАЮ ТОЛЬКО МАТЧИ С ПРОЦЕНТОМ ВЫИГРЫША > 60%")
        print("=" * 80)
        
        # Загружаем расписание
        try:
            with open('real_wnba_schedule_7_days.json', 'r', encoding='utf-8') as f:
                schedule_data = json.load(f)
        except FileNotFoundError:
            print("❌ Файл расписания не найден. Сначала запустите simple_real_schedule.py")
            return
        
        # Фильтруем матчи с 25 по 31 августа
        target_dates = ['2025-08-26', '2025-08-27', '2025-08-28', '2025-08-29', '2025-08-30', '2025-08-31']
        
        all_predictions = []
        high_confidence_predictions = []
        
        for date in target_dates:
            if date in schedule_data['schedule']:
                matches = schedule_data['schedule'][date]
                
                for match in matches:
                    home_team = match['home_team']
                    away_team = match['away_team']
                    match_time = match['time']
                    
                    # Делаем прогноз
                    prediction = self.predict_match(home_team, away_team, date, match_time)
                    all_predictions.append(prediction)
                    
                    # Проверяем процент выигрыша > 60%
                    if prediction['favorite_prob'] > 0.60:
                        high_confidence_predictions.append(prediction)
        
        # Сортируем по дате и времени
        high_confidence_predictions.sort(key=lambda x: (x['date'], x['time']))
        
        if not high_confidence_predictions:
            print("⚠️ Нет матчей с процентом выигрыша > 60%")
            print("Показываю все матчи с лучшими прогнозами:")
            all_predictions.sort(key=lambda x: x['favorite_prob'], reverse=True)
            high_confidence_predictions = all_predictions[:5]
        
        # Показываем прогнозы
        for i, pred in enumerate(high_confidence_predictions, 1):
            print(f"\n🎯 ПРОГНОЗ #{i}")
            print("-" * 60)
            print(f"📅 Дата: {pred['date']} ({datetime.strptime(pred['date'], '%Y-%m-%d').strftime('%A')})")
            print(f"🕐 Время: {pred['time']}")
            print(f"🏀 Матч: {pred['away_team']} @ {pred['home_team']}")
            print(f"🏆 Фаворит: {pred['favorite']} ({pred['favorite_prob']:.1%})")
            print(f"📊 Коэффициенты: {pred['home_team']} {pred['home_odds']} | {pred['away_team']} {pred['away_odds']}")
            print(f"📈 Спред: {pred['spread']}")
            print(f"🎯 Тотал: {pred['total']}")
            print(f"💰 Ожидаемая доходность: {pred['expected_return']:.2%}")
            print(f"🏪 Букмекер: {pred['bookmaker']}")
            
            # Рекомендация
            if pred['expected_return'] > 0.05:
                recommendation = "🔥 СИЛЬНАЯ СТАВКА"
            elif pred['expected_return'] > 0.02:
                recommendation = "✅ ХОРОШАЯ СТАВКА"
            else:
                recommendation = "⚠️ РИСКОВАННАЯ СТАВКА"
            
            print(f"💡 Рекомендация: {recommendation}")
        
        # Сохраняем результаты
        output_file = "wnba_high_confidence_predictions.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump({
                'predictions': high_confidence_predictions,
                'total_matches': len(all_predictions),
                'high_confidence_matches': len(high_confidence_predictions),
                'timestamp': datetime.now().isoformat()
            }, f, ensure_ascii=False, indent=2)
        
        print(f"\n💾 Прогнозы сохранены в файл: {output_file}")
        print(f"📊 Всего матчей: {len(all_predictions)}")
        print(f"🎯 Высоконадежных прогнозов: {len(high_confidence_predictions)}")

def main():
    predictor = WNBAPredictor()
    predictor.get_schedule_and_predictions()

if __name__ == "__main__":
    main()
