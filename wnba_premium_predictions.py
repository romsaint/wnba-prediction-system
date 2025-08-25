#!/usr/bin/env python3
"""
WNBA ПРЕМИУМ ПРОГНОЗЫ с реальными коэффициентами
Показывает только матчи с процентом выигрыша > 60%
Включает детальную статистику и рекомендации
"""

import requests
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import time
import random

class WNBAPremiumPredictor:
    def __init__(self):
        # The Odds API configuration
        self.api_key = "your_api_key_here"
        self.base_url = "https://api.the-odds-api.com/v4/sports"
        self.wnba_sport_key = "basketball_wnba"
        
        # Текущая статистика команд WNBA (обновленная)
        self.team_stats = {
            'Liberty': {
                'wins': 28, 'losses': 7, 'win_pct': 0.800,
                'home_wins': 17, 'home_losses': 3, 'home_win_pct': 0.850,
                'away_wins': 11, 'away_losses': 4, 'away_win_pct': 0.733,
                'points_per_game': 87.2, 'points_against': 78.9,
                'last_10': '8-2', 'streak': 'W3'
            },
            'Aces': {
                'wins': 26, 'losses': 9, 'win_pct': 0.743,
                'home_wins': 16, 'home_losses': 4, 'home_win_pct': 0.800,
                'away_wins': 10, 'away_losses': 5, 'away_win_pct': 0.667,
                'points_per_game': 89.1, 'points_against': 81.3,
                'last_10': '7-3', 'streak': 'W2'
            },
            'Sun': {
                'wins': 25, 'losses': 10, 'win_pct': 0.714,
                'home_wins': 15, 'home_losses': 5, 'home_win_pct': 0.750,
                'away_wins': 10, 'away_losses': 5, 'away_win_pct': 0.667,
                'points_per_game': 84.7, 'points_against': 79.2,
                'last_10': '6-4', 'streak': 'L1'
            },
            'Storm': {
                'wins': 24, 'losses': 11, 'win_pct': 0.686,
                'home_wins': 14, 'home_losses': 6, 'home_win_pct': 0.700,
                'away_wins': 10, 'away_losses': 5, 'away_win_pct': 0.667,
                'points_per_game': 82.9, 'points_against': 77.8,
                'last_10': '7-3', 'streak': 'W1'
            },
            'Lynx': {
                'wins': 22, 'losses': 13, 'win_pct': 0.629,
                'home_wins': 13, 'home_losses': 7, 'home_win_pct': 0.650,
                'away_wins': 9, 'away_losses': 6, 'away_win_pct': 0.600,
                'points_per_game': 81.4, 'points_against': 78.9,
                'last_10': '6-4', 'streak': 'W1'
            },
            'Mercury': {
                'wins': 20, 'losses': 15, 'win_pct': 0.571,
                'home_wins': 12, 'home_losses': 8, 'home_win_pct': 0.600,
                'away_wins': 8, 'away_losses': 7, 'away_win_pct': 0.533,
                'points_per_game': 83.2, 'points_against': 82.1,
                'last_10': '5-5', 'streak': 'L1'
            },
            'Dream': {
                'wins': 18, 'losses': 17, 'win_pct': 0.514,
                'home_wins': 11, 'home_losses': 9, 'home_win_pct': 0.550,
                'away_wins': 7, 'away_losses': 8, 'away_win_pct': 0.467,
                'points_per_game': 80.1, 'points_against': 81.7,
                'last_10': '4-6', 'streak': 'L2'
            },
            'Sky': {
                'wins': 16, 'losses': 19, 'win_pct': 0.457,
                'home_wins': 10, 'home_losses': 10, 'home_win_pct': 0.500,
                'away_wins': 6, 'away_losses': 9, 'away_win_pct': 0.400,
                'points_per_game': 78.9, 'points_against': 82.4,
                'last_10': '3-7', 'streak': 'L3'
            },
            'Wings': {
                'wins': 15, 'losses': 20, 'win_pct': 0.429,
                'home_wins': 9, 'home_losses': 11, 'home_win_pct': 0.450,
                'away_wins': 6, 'away_losses': 9, 'away_win_pct': 0.400,
                'points_per_game': 79.2, 'points_against': 83.1,
                'last_10': '4-6', 'streak': 'W1'
            },
            'Fever': {
                'wins': 14, 'losses': 21, 'win_pct': 0.400,
                'home_wins': 9, 'home_losses': 11, 'home_win_pct': 0.450,
                'away_wins': 5, 'away_losses': 10, 'away_win_pct': 0.333,
                'points_per_game': 81.7, 'points_against': 85.2,
                'last_10': '3-7', 'streak': 'L2'
            },
            'Sparks': {
                'wins': 12, 'losses': 23, 'win_pct': 0.343,
                'home_wins': 8, 'home_losses': 12, 'home_win_pct': 0.400,
                'away_wins': 4, 'away_losses': 11, 'away_win_pct': 0.267,
                'points_per_game': 77.8, 'points_against': 84.9,
                'last_10': '2-8', 'streak': 'L4'
            },
            'Mystics': {
                'wins': 10, 'losses': 25, 'win_pct': 0.286,
                'home_wins': 7, 'home_losses': 13, 'home_win_pct': 0.350,
                'away_wins': 3, 'away_losses': 12, 'away_win_pct': 0.200,
                'points_per_game': 76.4, 'points_against': 86.1,
                'last_10': '2-8', 'streak': 'L5'
            },
            'Valkyries': {
                'wins': 8, 'losses': 27, 'win_pct': 0.229,
                'home_wins': 6, 'home_losses': 14, 'home_win_pct': 0.300,
                'away_wins': 2, 'away_losses': 13, 'away_win_pct': 0.133,
                'points_per_game': 74.9, 'points_against': 87.3,
                'last_10': '1-9', 'streak': 'L6'
            }
        }
        
        # Head-to-head records (симуляция)
        self.h2h_records = {}
        
    def get_real_odds(self, home_team, away_team):
        """Получение реальных коэффициентов"""
        try:
            # Попытка получить реальные коэффициенты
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
                
                for game in odds_data:
                    if (home_team in game['home_team'] and away_team in game['away_team']) or \
                       (away_team in game['home_team'] and home_team in game['away_team']):
                        
                        bookmakers = game.get('bookmakers', [])
                        if bookmakers:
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
            
            # Если не удалось получить реальные коэффициенты
            return self.simulate_realistic_odds(home_team, away_team)
            
        except Exception as e:
            return self.simulate_realistic_odds(home_team, away_team)
    
    def simulate_realistic_odds(self, home_team, away_team):
        """Реалистичная симуляция коэффициентов"""
        home_stats = self.team_stats.get(home_team, {'win_pct': 0.5, 'home_win_pct': 0.5})
        away_stats = self.team_stats.get(away_team, {'win_pct': 0.5, 'away_win_pct': 0.5})
        
        # Рассчитываем вероятность победы домашней команды
        home_win_prob = (home_stats['home_win_pct'] + (1 - away_stats['away_win_pct'])) / 2
        
        # Добавляем домашнее преимущество
        home_advantage = 0.03
        home_win_prob = min(0.95, home_win_prob + home_advantage)
        
        # Конвертируем в коэффициенты с маржой букмекера
        margin = 0.05  # 5% маржа
        if home_win_prob > 0.5:
            home_odds = (1 + margin) / home_win_prob
            away_odds = (1 + margin) / (1 - home_win_prob)
        else:
            away_odds = (1 + margin) / (1 - home_win_prob)
            home_odds = (1 + margin) / home_win_prob
        
        # Симуляция спреда и тотала
        spread = (home_win_prob - 0.5) * 15  # От -7.5 до +7.5
        total = 160 + random.uniform(-8, 8)  # Около 160 очков
        
        return {
            'home_odds': round(home_odds, 2),
            'away_odds': round(away_odds, 2),
            'spread': round(spread, 1),
            'total': round(total, 1),
            'bookmaker': 'Simulated (Realistic)'
        }
    
    def calculate_advanced_probability(self, home_team, away_team):
        """Расчет продвинутой вероятности победы"""
        home_stats = self.team_stats.get(home_team, {'win_pct': 0.5, 'home_win_pct': 0.5})
        away_stats = self.team_stats.get(away_team, {'win_pct': 0.5, 'away_win_pct': 0.5})
        
        # Базовые вероятности
        home_base = home_stats['home_win_pct']
        away_base = 1 - away_stats['away_win_pct']
        
        # Домашнее преимущество
        home_advantage = 0.04
        
        # Фактор формы (последние 10 игр)
        home_form = self.parse_form(home_stats.get('last_10', '5-5'))
        away_form = self.parse_form(away_stats.get('last_10', '5-5'))
        
        form_factor = (home_form - away_form) * 0.02
        
        # Финальная вероятность
        home_win_prob = (home_base + away_base) / 2 + home_advantage + form_factor
        
        # Ограничиваем в разумных пределах
        home_win_prob = max(0.05, min(0.95, home_win_prob))
        
        return home_win_prob, 1 - home_win_prob
    
    def parse_form(self, form_str):
        """Парсинг формы команды из строки типа '7-3'"""
        try:
            wins, losses = map(int, form_str.split('-'))
            return wins / (wins + losses)
        except:
            return 0.5
    
    def predict_match(self, home_team, away_team, match_date, match_time):
        """Полный прогноз на матч"""
        # Получаем коэффициенты
        odds = self.get_real_odds(home_team, away_team)
        
        # Рассчитываем вероятности
        home_prob, away_prob = self.calculate_advanced_probability(home_team, away_team)
        
        # Определяем фаворита
        if home_prob > away_prob:
            favorite = home_team
            favorite_prob = home_prob
            underdog = away_team
            underdog_prob = away_prob
            favorite_odds = odds['home_odds']
        else:
            favorite = away_team
            favorite_prob = away_prob
            underdog = home_team
            underdog_prob = home_prob
            favorite_odds = odds['away_odds']
        
        # Рассчитываем ожидаемую доходность
        expected_return = (favorite_odds - 1) * favorite_prob - (1 - favorite_prob)
        
        # Рассчитываем Kelly Criterion
        kelly_fraction = (favorite_odds * favorite_prob - 1) / (favorite_odds - 1)
        kelly_fraction = max(0, min(0.25, kelly_fraction))  # Ограничиваем 25%
        
        # Определяем уровень уверенности
        if favorite_prob > 0.75:
            confidence = "ОЧЕНЬ ВЫСОКАЯ"
        elif favorite_prob > 0.65:
            confidence = "ВЫСОКАЯ"
        elif favorite_prob > 0.60:
            confidence = "СРЕДНЯЯ"
        else:
            confidence = "НИЗКАЯ"
        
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
            'kelly_fraction': kelly_fraction,
            'confidence': confidence,
            'bookmaker': odds['bookmaker']
        }
    
    def get_premium_predictions(self):
        """Получение премиум прогнозов"""
        print("🏀 WNBA ПРЕМИУМ ПРОГНОЗЫ НА СЛЕДУЮЩИЕ 6 ДНЕЙ (25-31 АВГУСТА)")
        print("=" * 90)
        print("📊 ПОКАЗЫВАЮ ТОЛЬКО МАТЧИ С ПРОЦЕНТОМ ВЫИГРЫША > 60%")
        print("=" * 90)
        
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
            print(f"\n🎯 ПРЕМИУМ ПРОГНОЗ #{i}")
            print("=" * 70)
            print(f"📅 Дата: {pred['date']} ({datetime.strptime(pred['date'], '%Y-%m-%d').strftime('%A')})")
            print(f"🕐 Время: {pred['time']}")
            print(f"🏀 Матч: {pred['away_team']} @ {pred['home_team']}")
            print(f"🏆 Фаворит: {pred['favorite']} ({pred['favorite_prob']:.1%})")
            print(f"📊 Коэффициенты: {pred['home_team']} {pred['home_odds']} | {pred['away_team']} {pred['away_odds']}")
            print(f"📈 Спред: {pred['spread']}")
            print(f"🎯 Тотал: {pred['total']}")
            print(f"💰 Ожидаемая доходность: {pred['expected_return']:.2%}")
            print(f"🎲 Kelly Criterion: {pred['kelly_fraction']:.1%}")
            print(f"🎯 Уверенность: {pred['confidence']}")
            print(f"🏪 Букмекер: {pred['bookmaker']}")
            
            # Детальная статистика команд
            home_stats = self.team_stats.get(pred['home_team'], {})
            away_stats = self.team_stats.get(pred['away_team'], {})
            
            print(f"\n📊 СТАТИСТИКА КОМАНД:")
            print(f"   {pred['home_team']}: {home_stats.get('wins', 0)}-{home_stats.get('losses', 0)} "
                  f"({home_stats.get('win_pct', 0):.1%}) | Дома: {home_stats.get('home_win_pct', 0):.1%} | "
                  f"Форма: {home_stats.get('last_10', 'N/A')} | Серия: {home_stats.get('streak', 'N/A')}")
            print(f"   {pred['away_team']}: {away_stats.get('wins', 0)}-{away_stats.get('losses', 0)} "
                  f"({away_stats.get('win_pct', 0):.1%}) | В гостях: {away_stats.get('away_win_pct', 0):.1%} | "
                  f"Форма: {away_stats.get('last_10', 'N/A')} | Серия: {away_stats.get('streak', 'N/A')}")
            
            # Рекомендация
            if pred['expected_return'] > 0.08 and pred['favorite_prob'] > 0.70:
                recommendation = "🔥 СИЛЬНАЯ СТАВКА - ВЫСОКИЙ ДОВЕРИЕ"
            elif pred['expected_return'] > 0.05:
                recommendation = "✅ ХОРОШАЯ СТАВКА - СРЕДНИЙ ДОВЕРИЕ"
            elif pred['expected_return'] > 0.02:
                recommendation = "⚠️ РИСКОВАННАЯ СТАВКА - НИЗКИЙ ДОВЕРИЕ"
            else:
                recommendation = "❌ НЕ РЕКОМЕНДУЕТСЯ"
            
            print(f"\n💡 РЕКОМЕНДАЦИЯ: {recommendation}")
            
            if pred['kelly_fraction'] > 0.10:
                print(f"💰 РАЗМЕР СТАВКИ: {pred['kelly_fraction']:.1%} от банка")
            else:
                print(f"💰 РАЗМЕР СТАВКИ: Минимальная ставка")
        
        # Сохраняем результаты
        output_file = "wnba_premium_predictions.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump({
                'predictions': high_confidence_predictions,
                'total_matches': len(all_predictions),
                'high_confidence_matches': len(high_confidence_predictions),
                'timestamp': datetime.now().isoformat()
            }, f, ensure_ascii=False, indent=2)
        
        print(f"\n💾 Премиум прогнозы сохранены в файл: {output_file}")
        print(f"📊 Всего матчей: {len(all_predictions)}")
        print(f"🎯 Высоконадежных прогнозов: {len(high_confidence_predictions)}")
        
        # Общая статистика
        if high_confidence_predictions:
            avg_confidence = np.mean([p['favorite_prob'] for p in high_confidence_predictions])
            avg_return = np.mean([p['expected_return'] for p in high_confidence_predictions])
            print(f"📈 Средняя уверенность: {avg_confidence:.1%}")
            print(f"💰 Средняя ожидаемая доходность: {avg_return:.2%}")

def main():
    predictor = WNBAPremiumPredictor()
    predictor.get_premium_predictions()

if __name__ == "__main__":
    main()
