#!/usr/bin/env python3
"""
Упрощенная генерация прогнозов на предстоящие матчи WNBA
Использует только ML модели без зависимости от внешних API
"""

import sys
import os
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta
import json
import logging
from typing import Dict, List, Optional, Any
import warnings
warnings.filterwarnings('ignore')

# Добавляем пути для импорта
sys.path.append('.')
sys.path.append('src')

from tools.predict_upcoming_games import load_model, build_feature_rows
from src.espn_manager import ESPNManager

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class SimplePredictionsGenerator:
    """Упрощенный генератор прогнозов"""
    
    def __init__(self):
        self.predictions_dir = Path("predictions/upcoming")
        self.predictions_dir.mkdir(parents=True, exist_ok=True)
        
        # Инициализируем компоненты
        self.espn_manager = ESPNManager()
        
        logger.info("SimplePredictionsGenerator initialized")
    
    def get_upcoming_matches(self, days_ahead: int = 7) -> List[Dict]:
        """Получить предстоящие матчи"""
        try:
            # Получаем расписание на следующие дни
            schedule = self.espn_manager.get_7_day_schedule()
            if schedule is None or len(schedule) == 0:
                logger.warning("No schedule data available")
                return []
            
            # Фильтруем на следующие N дней
            upcoming_matches = []
            for _, match in schedule.iterrows():
                try:
                    match_date = pd.to_datetime(match['date']).date()
                    today = datetime.now().date()
                    days_diff = (match_date - today).days
                    
                    if 0 <= days_diff <= days_ahead:
                        upcoming_matches.append({
                            'date': match_date.strftime('%Y-%m-%d'),
                            'home_team': match['home_team'],
                            'away_team': match['away_team'],
                            'venue': match.get('venue', 'Unknown'),
                            'time': match.get('time', ''),
                            'game_id': match.get('id', ''),
                            'status': match.get('status', 'scheduled')
                        })
                except Exception as e:
                    logger.warning(f"Error processing match: {e}")
                    continue
            
            logger.info(f"Found {len(upcoming_matches)} upcoming matches")
            return upcoming_matches
            
        except Exception as e:
            logger.error(f"Error getting upcoming matches: {e}")
            return []
    
    def generate_predictions(self, matches: List[Dict]) -> List[Dict]:
        """Генерировать прогнозы используя обученные модели"""
        try:
            # Загружаем модель
            model_blob = load_model()
            if not model_blob:
                logger.error("Failed to load ML model")
                return []
            
            model = model_blob['model']
            features = model_blob['features']
            
            # Создаем DataFrame для матчей
            matches_df = pd.DataFrame(matches)
            
            # Строим признаки
            X = build_feature_rows(matches_df, features)
            if X.empty:
                logger.error("Failed to build features")
                return []
            
            # Получаем вероятности
            proba = model.predict_proba(X)
            p = proba[:, 1] if isinstance(proba, np.ndarray) and proba.ndim == 2 else proba
            
            # Ограничиваем вероятности
            p_capped = np.clip(p, 0.05, 0.95)
            
            predictions = []
            for i, (_, match) in enumerate(matches_df.iterrows()):
                if i < len(p_capped):
                    home_prob = float(p_capped[i])
                    away_prob = 1.0 - home_prob
                    
                    predicted_winner = match['home_team'] if home_prob >= 0.5 else match['away_team']
                    confidence = max(home_prob, away_prob)
                    
                    # Определяем уровень уверенности
                    if confidence >= 0.7:
                        confidence_level = "High"
                    elif confidence >= 0.6:
                        confidence_level = "Medium"
                    else:
                        confidence_level = "Low"
                    
                    predictions.append({
                        'match_id': f"{match['home_team']}_vs_{match['away_team']}_{match['date']}",
                        'date': match['date'],
                        'home_team': match['home_team'],
                        'away_team': match['away_team'],
                        'venue': match.get('venue', 'Unknown'),
                        'time': match.get('time', ''),
                        'predicted_winner': predicted_winner,
                        'home_probability': home_prob,
                        'away_probability': away_prob,
                        'confidence': confidence,
                        'confidence_level': confidence_level,
                        'method': 'ML_Model_v3',
                        'model_type': 'LightGBM_Calibrated'
                    })
            
            logger.info(f"Generated {len(predictions)} predictions")
            return predictions
            
        except Exception as e:
            logger.error(f"Error generating predictions: {e}")
            return []
    
    def save_predictions(self, predictions: List[Dict], filename: str = None) -> str:
        """Сохранить прогнозы в файл"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"wnba_predictions_{timestamp}.json"
        
        filepath = self.predictions_dir / filename
        
        # Подготавливаем данные для сохранения
        output_data = {
            'generated_at': datetime.now().isoformat(),
            'total_predictions': len(predictions),
            'model_info': {
                'type': 'LightGBM',
                'version': 'v3_calibrated',
                'features_count': 74
            },
            'predictions': predictions
        }
        
        # Сохраняем в JSON
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Predictions saved to {filepath}")
        return str(filepath)
    
    def generate_summary_report(self, predictions: List[Dict]) -> str:
        """Создать сводный отчет по прогнозам"""
        if not predictions:
            return "No predictions available"
        
        # Статистика по уверенности
        high_confidence = [p for p in predictions if p.get('confidence', 0) >= 0.7]
        medium_confidence = [p for p in predictions if 0.6 <= p.get('confidence', 0) < 0.7]
        low_confidence = [p for p in predictions if p.get('confidence', 0) < 0.6]
        
        # Статистика по командам
        team_stats = {}
        for pred in predictions:
            winner = pred['predicted_winner']
            team_stats[winner] = team_stats.get(winner, 0) + 1
        
        report = f"""# WNBA PREDICTIONS SUMMARY
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## OVERVIEW
- Total Predictions: {len(predictions)}
- High Confidence (≥70%): {len(high_confidence)}
- Medium Confidence (60-69%): {len(medium_confidence)}
- Low Confidence (<60%): {len(low_confidence)}

## TEAM PREDICTIONS
"""
        for team, count in sorted(team_stats.items(), key=lambda x: x[1], reverse=True):
            report += f"- {team}: {count} predicted wins\n"
        
        report += "\n## HIGH CONFIDENCE PREDICTIONS\n"
        for pred in sorted(high_confidence, key=lambda x: x.get('confidence', 0), reverse=True):
            report += f"- **{pred['home_team']} vs {pred['away_team']}** ({pred['date']})\n"
            report += f"  - Winner: {pred['predicted_winner']} ({pred['confidence']:.1%})\n"
            report += f"  - Venue: {pred['venue']}\n"
            report += f"  - Time: {pred['time']}\n\n"
        
        if medium_confidence:
            report += "## MEDIUM CONFIDENCE PREDICTIONS\n"
            for pred in sorted(medium_confidence, key=lambda x: x.get('confidence', 0), reverse=True):
                report += f"- **{pred['home_team']} vs {pred['away_team']}** ({pred['date']})\n"
                report += f"  - Winner: {pred['predicted_winner']} ({pred['confidence']:.1%})\n\n"
        
        report += "## ALL PREDICTIONS\n"
        for pred in sorted(predictions, key=lambda x: x.get('date', '')):
            report += f"- **{pred['home_team']} vs {pred['away_team']}** ({pred['date']})\n"
            report += f"  - Winner: {pred['predicted_winner']} ({pred['confidence']:.1%})\n"
            report += f"  - Home: {pred['home_probability']:.1%} | Away: {pred['away_probability']:.1%}\n"
            report += f"  - Confidence: {pred['confidence_level']}\n\n"
        
        return report
    
    def run(self, days_ahead: int = 7) -> Dict[str, Any]:
        """Запустить генерацию прогнозов"""
        logger.info(f"Starting prediction generation for next {days_ahead} days")
        
        # Получаем предстоящие матчи
        matches = self.get_upcoming_matches(days_ahead)
        if not matches:
            logger.warning("No upcoming matches found")
            return {'success': False, 'message': 'No upcoming matches found'}
        
        # Генерируем прогнозы
        predictions = self.generate_predictions(matches)
        if not predictions:
            logger.error("Failed to generate predictions")
            return {'success': False, 'message': 'Failed to generate predictions'}
        
        # Сохраняем прогнозы
        json_file = self.save_predictions(predictions)
        
        # Создаем сводный отчет
        summary_report = self.generate_summary_report(predictions)
        report_file = self.predictions_dir / f"predictions_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(summary_report)
        
        logger.info(f"Prediction generation completed successfully")
        logger.info(f"Generated {len(predictions)} predictions")
        logger.info(f"Saved to: {json_file}")
        logger.info(f"Report: {report_file}")
        
        return {
            'success': True,
            'predictions_count': len(predictions),
            'json_file': json_file,
            'report_file': str(report_file),
            'high_confidence': len([p for p in predictions if p.get('confidence', 0) >= 0.7]),
            'medium_confidence': len([p for p in predictions if 0.6 <= p.get('confidence', 0) < 0.7]),
            'low_confidence': len([p for p in predictions if p.get('confidence', 0) < 0.6])
        }

def main():
    """Основная функция"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Generate WNBA predictions for upcoming matches')
    parser.add_argument('--days', type=int, default=7, help='Number of days ahead to predict (default: 7)')
    parser.add_argument('--output', type=str, help='Output filename (optional)')
    
    args = parser.parse_args()
    
    # Создаем генератор прогнозов
    generator = SimplePredictionsGenerator()
    
    # Запускаем генерацию
    result = generator.run(days_ahead=args.days)
    
    if result['success']:
        print(f"✅ Successfully generated {result['predictions_count']} predictions")
        print(f"📊 High confidence: {result['high_confidence']}")
        print(f"📊 Medium confidence: {result['medium_confidence']}")
        print(f"📊 Low confidence: {result['low_confidence']}")
        print(f"📁 JSON file: {result['json_file']}")
        print(f"📄 Report: {result['report_file']}")
    else:
        print(f"❌ Failed to generate predictions: {result['message']}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())
