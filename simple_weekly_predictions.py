#!/usr/bin/env python3
"""
Простая система прогнозирования WNBA на неделю
Без ML-моделей, используя базовую логику и коэффициенты
"""

import os
import sys
import logging
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from typing import List, Dict, Any, Optional

# Добавляем путь к src
sys.path.append('src')

from espn_manager import ESPNManager
from odds_manager import AdvancedOddsManager

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SimpleWeeklyPredictionSystem:
    def __init__(self):
        self.logger = logger
        self.espn_manager = ESPNManager()
        self.odds_manager = AdvancedOddsManager()
        
        # Базовые статистики команд (примерные данные)
        self.team_stats = {
            'New York Liberty': {'win_rate': 0.75, 'avg_points': 85.2, 'defense': 78.1},
            'Connecticut Sun': {'win_rate': 0.70, 'avg_points': 82.5, 'defense': 76.8},
            'Las Vegas Aces': {'win_rate': 0.65, 'avg_points': 88.1, 'defense': 80.2},
            'Minnesota Lynx': {'win_rate': 0.60, 'avg_points': 79.8, 'defense': 75.4},
            'Phoenix Mercury': {'win_rate': 0.55, 'avg_points': 81.3, 'defense': 79.6},
            'Chicago Sky': {'win_rate': 0.50, 'avg_points': 77.9, 'defense': 78.2},
            'Washington Mystics': {'win_rate': 0.45, 'avg_points': 76.2, 'defense': 79.8},
            'Atlanta Dream': {'win_rate': 0.40, 'avg_points': 74.8, 'defense': 81.5},
            'Dallas Wings': {'win_rate': 0.35, 'avg_points': 73.1, 'defense': 82.3},
            'Indiana Fever': {'win_rate': 0.30, 'avg_points': 71.5, 'defense': 84.1},
            'Seattle Storm': {'win_rate': 0.25, 'avg_points': 70.2, 'defense': 85.7},
            'Los Angeles Sparks': {'win_rate': 0.20, 'avg_points': 68.9, 'defense': 86.4}
        }
        
    def validate_apis(self) -> Dict[str, bool]:
        """Проверка доступности API"""
        results = {}
        
        # Проверка ESPN API
        try:
            schedule = self.espn_manager.get_7_day_schedule()
            results['espn'] = not schedule.empty
            self.logger.info(f"ESPN API: {'✅' if results['espn'] else '❌'}")
        except Exception as e:
            results['espn'] = False
            self.logger.error(f"ESPN API error: {e}")
        
        # Проверка The Odds API
        try:
            test_odds = self.odds_manager.get_match_odds("test", "test")
            results['the_odds_api'] = test_odds is not None
            self.logger.info(f"The Odds API: {'✅' if results['the_odds_api'] else '❌'}")
        except Exception as e:
            results['the_odds_api'] = False
            self.logger.error(f"The Odds API error: {e}")
        
        return results
    
    def get_7_day_schedule(self) -> pd.DataFrame:
        """Получение расписания на 7 дней"""
        try:
            schedule = self.espn_manager.get_7_day_schedule()
            if not schedule.empty:
                self.logger.info(f"✅ Получено {len(schedule)} матчей из ESPN API")
                return schedule
        except Exception as e:
            self.logger.error(f"Ошибка получения расписания из ESPN: {e}")
        
        return pd.DataFrame()
    
    def get_fallback_schedule_from_odds_api(self) -> pd.DataFrame:
        """Резервное получение расписания из The Odds API"""
        try:
            schedule = self.odds_manager.get_wnba_schedule()
            if not schedule.empty:
                self.logger.info(f"✅ Получено {len(schedule)} матчей из The Odds API")
                return schedule
        except Exception as e:
            self.logger.error(f"Ошибка получения расписания из The Odds API: {e}")
        
        return pd.DataFrame()
    
    def calculate_simple_prediction(self, home_team: str, away_team: str) -> Dict[str, Any]:
        """Простой расчёт прогноза на основе статистики команд"""
        try:
            # Получение статистики команд
            home_stats = self.team_stats.get(home_team, {'win_rate': 0.5, 'avg_points': 75.0, 'defense': 80.0})
            away_stats = self.team_stats.get(away_team, {'win_rate': 0.5, 'avg_points': 75.0, 'defense': 80.0})
            
            # Расчёт вероятности победы домашней команды
            home_advantage = 0.05  # 5% преимущество домашней команды
            base_home_prob = home_stats['win_rate'] / (home_stats['win_rate'] + away_stats['win_rate'])
            home_win_prob = min(0.95, max(0.05, base_home_prob + home_advantage))
            
            # Определение рекомендуемой ставки
            if home_win_prob > 0.6:
                recommended_bet = 'HOME'
                bet_probability = home_win_prob
            elif home_win_prob < 0.4:
                recommended_bet = 'AWAY'
                bet_probability = 1 - home_win_prob
            else:
                recommended_bet = 'PASS'  # Не рекомендуется делать ставку
                bet_probability = max(home_win_prob, 1 - home_win_prob)
            
            # Расчёт ожидаемого тотала
            expected_total = (home_stats['avg_points'] + away_stats['avg_points']) / 2
            
            # Расчёт Kelly Criterion (упрощённый)
            if recommended_bet != 'PASS':
                # Предполагаем средние коэффициенты
                if recommended_bet == 'HOME':
                    odds = 1.8 if home_win_prob > 0.7 else 2.0
                else:
                    odds = 2.2 if bet_probability > 0.6 else 2.5
                
                edge = (bet_probability * odds) - 1
                kelly_stake = max(0, edge / (odds - 1)) * 0.1  # Консервативный подход
            else:
                odds = 0.0
                edge = 0.0
                kelly_stake = 0.0
            
            return {
                'home_team': home_team,
                'away_team': away_team,
                'home_win_probability': home_win_prob,
                'away_win_probability': 1 - home_win_prob,
                'recommended_bet': recommended_bet,
                'bet_probability': bet_probability,
                'expected_total': expected_total,
                'odds': odds,
                'edge': edge,
                'kelly_stake': kelly_stake,
                'confidence': min(0.9, abs(home_win_prob - 0.5) * 2)  # Уверенность на основе разницы
            }
            
        except Exception as e:
            self.logger.error(f"Ошибка расчёта прогноза для {home_team} vs {away_team}: {e}")
            return None
    
    def generate_match_prediction(self, match_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Генерация прогноза для одного матча"""
        try:
            home_team = match_data.get('home_team', '')
            away_team = match_data.get('away_team', '')
            commence_time = match_data.get('commence_time', '')
            
            if not home_team or not away_team:
                return None
            
            # Получение коэффициентов (если доступны)
            odds_data = self.odds_manager.get_match_odds(home_team, away_team)
            
            # Расчёт прогноза
            prediction = self.calculate_simple_prediction(home_team, away_team)
            
            if not prediction:
                return None
            
            # Использование реальных коэффициентов, если доступны
            if odds_data and odds_data.get('home_odds') and odds_data.get('away_odds'):
                if prediction['recommended_bet'] == 'HOME':
                    prediction['odds'] = odds_data['home_odds']
                elif prediction['recommended_bet'] == 'AWAY':
                    prediction['odds'] = odds_data['away_odds']
                
                # Пересчёт Kelly Criterion с реальными коэффициентами
                if prediction['recommended_bet'] != 'PASS':
                    edge = (prediction['bet_probability'] * prediction['odds']) - 1
                    prediction['edge'] = edge
                    prediction['kelly_stake'] = max(0, edge / (prediction['odds'] - 1)) * 0.1
            
            # Формирование результата
            result = {
                'commence_time': commence_time,
                'home_team': home_team,
                'away_team': away_team,
                'predicted_winner': 'HOME' if prediction['home_win_probability'] > 0.5 else 'AWAY',
                'win_probability': prediction['bet_probability'],
                'confidence': prediction['confidence'],
                'recommended_bet': prediction['recommended_bet'],
                'kelly_stake': prediction['kelly_stake'],
                'odds': prediction['odds'],
                'edge': prediction['edge'],
                'expected_total': prediction['expected_total']
            }
            
            return result
            
        except Exception as e:
            self.logger.error(f"Ошибка генерации прогноза для {match_data.get('home_team', '')} vs {match_data.get('away_team', '')}: {e}")
            return None
    
    def run_weekly_predictions(self):
        """Запуск системы прогнозирования на неделю"""
        try:
            self.logger.info("🚀 Запуск простой системы прогнозирования WNBA на неделю...")
            
            # Проверка API
            validation_results = self.validate_apis()
            
            # Получение расписания
            schedule = pd.DataFrame()
            if validation_results.get('espn', False):
                self.logger.info("📅 Используем ESPN API для расписания...")
                schedule = self.get_7_day_schedule()
            
            if schedule.empty and validation_results.get('the_odds_api', False):
                self.logger.info("📅 ESPN API недоступен, используем The Odds API...")
                schedule = self.get_fallback_schedule_from_odds_api()
            
            if schedule.empty:
                self.logger.error("❌ Не удалось получить расписание матчей")
                return
            
            self.logger.info(f"📊 Обрабатываем {len(schedule)} матчей...")
            
            # Генерация прогнозов
            predictions = []
            for _, match in schedule.iterrows():
                match_data = {
                    'home_team': match.get('home_team', ''),
                    'away_team': match.get('away_team', ''),
                    'commence_time': match.get('commence_time', '')
                }
                
                prediction = self.generate_match_prediction(match_data)
                if prediction:
                    predictions.append(prediction)
            
            if not predictions:
                self.logger.error("❌ Не удалось сгенерировать прогнозы")
                return
            
            # Сохранение результатов
            predictions_df = pd.DataFrame(predictions)
            
            # Сортировка по времени
            predictions_df['commence_time'] = pd.to_datetime(predictions_df['commence_time'])
            predictions_df = predictions_df.sort_values('commence_time')
            
            # Сохранение в CSV
            output_file = 'data/processed/weekly_predictions.csv'
            predictions_df.to_csv(output_file, index=False)
            
            # Создание отчёта
            self.create_weekly_report(predictions_df)
            
            self.logger.info(f"✅ Прогнозы сохранены в {output_file}")
            self.logger.info(f"📊 Сгенерировано {len(predictions_df)} прогнозов")
            
            # Вывод краткого отчёта
            print("\n" + "="*60)
            print("📊 ПРОГНОЗЫ WNBA НА НЕДЕЛЮ")
            print("="*60)
            for _, pred in predictions_df.iterrows():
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
            
        except Exception as e:
            self.logger.error(f"❌ Ошибка запуска системы: {e}")
            raise
    
    def create_weekly_report(self, predictions_df: pd.DataFrame):
        """Создание отчёта в markdown"""
        report_content = f"""# Прогнозы WNBA на неделю
Сгенерировано: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Сводка
- **Всего матчей**: {len(predictions_df)}
- **Период**: {predictions_df['commence_time'].min().strftime('%Y-%m-%d')} - {predictions_df['commence_time'].max().strftime('%Y-%m-%d')}

## Прогнозы

| Время | Матч | Ставка | Вероятность | Коэффициент | Ставка | Тотал |
|-------|------|--------|-------------|-------------|--------|-------|
"""
        
        for _, pred in predictions_df.iterrows():
            game = f"{pred['away_team']} @ {pred['home_team']}"
            time = pred['commence_time'].strftime('%Y-%m-%d %H:%M')
            bet = pred['recommended_bet']
            prob = f"{pred['win_probability']:.1%}"
            odds = f"{pred['odds']:.2f}" if pred['odds'] > 0 else "N/A"
            stake = f"${pred['kelly_stake']:.2f}" if pred['kelly_stake'] > 0 else "PASS"
            total = f"{pred['expected_total']:.1f}"
            
            report_content += f"| {time} | {game} | {bet} | {prob} | {odds} | {stake} | {total} |\n"
        
        # Сохранение отчёта
        with open('reports/weekly_report.md', 'w', encoding='utf-8') as f:
            f.write(report_content)
        
        self.logger.info("📄 Отчёт сохранён в reports/weekly_report.md")

def main():
    """Главная функция"""
    try:
        system = SimpleWeeklyPredictionSystem()
        system.run_weekly_predictions()
        print("\n🎉 Система прогнозирования завершена успешно!")
        
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

