#!/usr/bin/env python3
"""
Упрощённая система прогнозирования WNBA на неделю
Без TotalsPredictor для обхода ошибки с scaler
"""

import os
import sys
import logging
from datetime import datetime, timedelta
import pandas as pd
from typing import List, Dict, Any, Optional

# Добавляем путь к src
sys.path.append('src')

from ai_predictor import ModernWNBAPredictor
from odds_manager import AdvancedOddsManager
from espn_manager import ESPNManager
from model_trainer import AutomaticModelTrainer

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class WeeklyPredictionSystem:
    def __init__(self):
        self.logger = logger
        self.ai_predictor = ModernWNBAPredictor()
        self.odds_manager = AdvancedOddsManager()
        self.espn_manager = ESPNManager()
        self.model_trainer = AutomaticModelTrainer()
        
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
    
    def generate_match_prediction(self, match_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Генерация прогноза для одного матча"""
        try:
            home_team = match_data.get('home_team', '')
            away_team = match_data.get('away_team', '')
            commence_time = match_data.get('commence_time', '')
            
            if not home_team or not away_team:
                return None
            
            # Получение коэффициентов
            odds_data = self.odds_manager.get_match_odds(home_team, away_team)
            
            # Генерация прогноза
            prediction = self.ai_predictor.generate_prediction({
                'home_team': home_team,
                'away_team': away_team,
                'commence_time': commence_time
            })
            
            if not prediction:
                return None
            
            # Формирование результата
            result = {
                'commence_time': commence_time,
                'home_team': home_team,
                'away_team': away_team,
                'predicted_winner': prediction.get('predicted_winner', ''),
                'win_probability': prediction.get('win_probability', 0.0),
                'confidence': prediction.get('confidence', 0.0),
                'recommended_bet': prediction.get('recommended_bet', ''),
                'kelly_stake': prediction.get('kelly_stake', 0.0),
                'odds': odds_data.get('home_odds', 0.0) if prediction.get('recommended_bet') == 'HOME' else odds_data.get('away_odds', 0.0),
                'edge': prediction.get('edge', 0.0)
            }
            
            return result
            
        except Exception as e:
            self.logger.error(f"Ошибка генерации прогноза для {match_data.get('home_team', '')} vs {match_data.get('away_team', '')}: {e}")
            return None
    
    def run_weekly_predictions(self):
        """Запуск системы прогнозирования на неделю"""
        try:
            self.logger.info("🚀 Запуск системы прогнозирования WNBA на неделю...")
            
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
                odds = f"{pred['odds']:.2f}"
                stake = f"${pred['kelly_stake']:.2f}"
                
                print(f"🕐 {pred['commence_time'].strftime('%Y-%m-%d %H:%M')}")
                print(f"🏀 {game}")
                print(f"🎯 {bet} | {prob} | {odds} | {stake}")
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

| Время | Матч | Ставка | Вероятность | Коэффициент | Ставка |
|-------|------|--------|-------------|-------------|--------|
"""
        
        for _, pred in predictions_df.iterrows():
            game = f"{pred['away_team']} @ {pred['home_team']}"
            time = pred['commence_time'].strftime('%Y-%m-%d %H:%M')
            bet = pred['recommended_bet']
            prob = f"{pred['win_probability']:.1%}"
            odds = f"{pred['odds']:.2f}"
            stake = f"${pred['kelly_stake']:.2f}"
            
            report_content += f"| {time} | {game} | {bet} | {prob} | {odds} | {stake} |\n"
        
        # Сохранение отчёта
        with open('reports/weekly_report.md', 'w', encoding='utf-8') as f:
            f.write(report_content)
        
        self.logger.info("📄 Отчёт сохранён в reports/weekly_report.md")

def main():
    """Главная функция"""
    try:
        system = WeeklyPredictionSystem()
        system.run_weekly_predictions()
        print("\n🎉 Система прогнозирования завершена успешно!")
        
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
