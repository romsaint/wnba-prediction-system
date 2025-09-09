#!/usr/bin/env python3
"""
Simplified Ultimate WNBA Explain System
Упрощенная версия без внешних зависимостей
"""

import os
import sys
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any
import logging
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/simplified_explain.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

class SimplifiedExplainWNBASystem:
    """Упрощенная WNBA Explain System"""
    
    def __init__(self):
        self.base_dir = Path(".")
        self.output_dir = self.base_dir / "predictions" / "explain"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Создаем поддиректории
        self.features_dir = self.output_dir / "features"
        self.models_dir = self.output_dir / "models"
        self.reports_dir = self.output_dir / "reports"
        
        for dir_path in [self.features_dir, self.models_dir, self.reports_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)
        
        # Данные
        self.historical_data = None
        self.team_stats = {}
        
        logger.info("Simplified Explain WNBA System initialized")
    
    def load_data(self):
        """Загрузка данных"""
        logger.info("📊 Загрузка данных...")
        
        # Создаем синтетические данные
        self.historical_data = self._create_synthetic_data()
        self.team_stats = self._create_synthetic_team_stats()
        
        logger.info(f"✅ Создано {len(self.historical_data)} матчей и {len(self.team_stats)} команд")
    
    def _create_synthetic_data(self) -> pd.DataFrame:
        """Создание синтетических данных"""
        teams = ['Liberty', 'Sun', 'Aces', 'Storm', 'Mercury', 'Dream', 
                'Wings', 'Mystics', 'Lynx', 'Sky', 'Fever', 'Sparks']
        
        matches = []
        np.random.seed(42)
        
        for i in range(200):
            home_team = np.random.choice(teams)
            away_team = np.random.choice([t for t in teams if t != home_team])
            
            # Синтетические очки
            home_score = int(np.random.normal(80, 8))
            away_score = int(np.random.normal(80, 8))
            
            matches.append({
                'date': f"2025-{np.random.randint(1, 13):02d}-{np.random.randint(1, 29):02d}",
                'home_team': home_team,
                'away_team': away_team,
                'home_score': home_score,
                'away_score': away_score,
                'total_points': home_score + away_score,
                'winner': home_team if home_score > away_score else away_team,
                'away_win': away_score > home_score
            })
        
        return pd.DataFrame(matches)
    
    def _create_synthetic_team_stats(self) -> Dict:
        """Создание синтетических статистик команд"""
        teams = ['Liberty', 'Sun', 'Aces', 'Storm', 'Mercury', 'Dream', 
                'Wings', 'Mystics', 'Lynx', 'Sky', 'Fever', 'Sparks']
        
        stats = {}
        for team in teams:
            stats[team] = {
                'win_pct': np.random.uniform(0.3, 0.8),
                'avg_points_for': np.random.uniform(75, 85),
                'avg_points_against': np.random.uniform(75, 85),
                'avg_total_points': np.random.uniform(150, 170)
            }
        
        return stats
    
    def reconstruct_features(self, home_team: str, away_team: str) -> Dict[str, Any]:
        """Реконструкция фич"""
        logger.info(f"🔧 Реконструкция фич для {away_team} @ {home_team}")
        
        # Базовые признаки
        home_stats = self.team_stats.get(home_team, {})
        away_stats = self.team_stats.get(away_team, {})
        
        features = {
            # Командные признаки
            'home_win_pct': home_stats.get('win_pct', 0.5),
            'away_win_pct': away_stats.get('win_pct', 0.5),
            'home_avg_points_for': home_stats.get('avg_points_for', 80.0),
            'away_avg_points_for': away_stats.get('avg_points_for', 80.0),
            'home_avg_points_against': home_stats.get('avg_points_against', 80.0),
            'away_avg_points_against': away_stats.get('avg_points_against', 80.0),
            
            # Взаимодействия
            'win_pct_diff': home_stats.get('win_pct', 0.5) - away_stats.get('win_pct', 0.5),
            'points_diff': home_stats.get('avg_points_for', 80.0) - away_stats.get('avg_points_for', 80.0),
            'total_points_expected': home_stats.get('avg_points_for', 80.0) + away_stats.get('avg_points_for', 80.0),
            
            # Дополнительные признаки
            'home_rest_days': np.random.randint(1, 7),
            'away_rest_days': np.random.randint(1, 7),
            'travel_distance': np.random.uniform(200, 2500),
            'is_weekend': datetime.now().weekday() >= 5,
            'season_progress': min(1.0, datetime.now().month / 12),
            
            # H2H (синтетические)
            'h2h_home_win_pct': np.random.uniform(0.2, 0.8),
            'h2h_total_games': np.random.randint(1, 10),
            
            # Momentum
            'home_recent_win_pct': np.random.uniform(0.2, 0.8),
            'away_recent_win_pct': np.random.uniform(0.2, 0.8),
            'home_win_streak': np.random.randint(0, 5),
            'away_win_streak': np.random.randint(0, 5),
        }
        
        # Сохраняем фичи
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        feature_file = self.features_dir / f"features_{home_team}_{away_team}_{timestamp}.json"
        
        feature_data = {
            'match': f"{away_team} @ {home_team}",
            'timestamp': timestamp,
            'features': features,
            'feature_count': len(features),
            'feature_categories': self._categorize_features(features)
        }
        
        with open(feature_file, 'w', encoding='utf-8') as f:
            json.dump(feature_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ Фичи сохранены в {feature_file}")
        return features
    
    def _categorize_features(self, features: Dict) -> Dict:
        """Категоризация признаков"""
        categories = {
            'team_performance': [],
            'head_to_head': [],
            'momentum': [],
            'rest_travel': [],
            'seasonal': [],
            'interaction': [],
            'statistical': []
        }
        
        for key, value in features.items():
            if any(x in key for x in ['win_pct', 'points']):
                categories['team_performance'].append(key)
            elif 'h2h' in key:
                categories['head_to_head'].append(key)
            elif any(x in key for x in ['streak', 'recent']):
                categories['momentum'].append(key)
            elif any(x in key for x in ['rest', 'travel']):
                categories['rest_travel'].append(key)
            elif 'season' in key:
                categories['seasonal'].append(key)
            elif any(x in key for x in ['diff', 'total']):
                categories['interaction'].append(key)
            else:
                categories['statistical'].append(key)
        
        return categories
    
    def predict_with_per_model_probabilities(self, features: Dict) -> Dict[str, Any]:
        """Прогноз с per-model вероятностями (упрощенный)"""
        logger.info("🎯 Прогноз с per-model вероятностями...")
        
        # Упрощенная логика прогноза
        home_strength = features['home_win_pct'] + 0.05  # домашнее преимущество
        away_strength = features['away_win_pct']
        
        # Добавляем случайность для разных моделей
        np.random.seed(42)
        
        per_model_probs = {}
        predictions = []
        
        # XGBoost (имитация)
        xgb_prob = home_strength / (home_strength + away_strength) + np.random.normal(0, 0.05)
        xgb_prob = max(0.1, min(0.9, xgb_prob))
        per_model_probs['xgb'] = {
            'home_prob': xgb_prob,
            'away_prob': 1 - xgb_prob,
            'confidence': abs(xgb_prob - 0.5) * 2,
            'model_name': 'XGBoost'
        }
        predictions.append(xgb_prob)
        
        # LightGBM (имитация)
        lgb_prob = home_strength / (home_strength + away_strength) + np.random.normal(0, 0.03)
        lgb_prob = max(0.1, min(0.9, lgb_prob))
        per_model_probs['lgb'] = {
            'home_prob': lgb_prob,
            'away_prob': 1 - lgb_prob,
            'confidence': abs(lgb_prob - 0.5) * 2,
            'model_name': 'LightGBM'
        }
        predictions.append(lgb_prob)
        
        # Random Forest (имитация)
        rf_prob = home_strength / (home_strength + away_strength) + np.random.normal(0, 0.04)
        rf_prob = max(0.1, min(0.9, rf_prob))
        per_model_probs['rf'] = {
            'home_prob': rf_prob,
            'away_prob': 1 - rf_prob,
            'confidence': abs(rf_prob - 0.5) * 2,
            'model_name': 'Random Forest'
        }
        predictions.append(rf_prob)
        
        # Ensemble прогноз
        ensemble_prob = float(np.mean(predictions))
        winner = 'home' if ensemble_prob > 0.5 else 'away'
        
        # Сохраняем результаты
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        model_file = self.models_dir / f"per_model_probs_{timestamp}.json"
        
        model_data = {
            'timestamp': timestamp,
            'ensemble_probability': ensemble_prob,
            'winner': winner,
            'home_probability': ensemble_prob,
            'away_probability': 1 - ensemble_prob,
            'per_model_probabilities': per_model_probs,
            'feature_values': features
        }
        
        with open(model_file, 'w', encoding='utf-8') as f:
            json.dump(model_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ Per-model вероятности сохранены в {model_file}")
        
        return {
            'ensemble_probability': ensemble_prob,
            'winner': winner,
            'home_probability': ensemble_prob,
            'away_probability': 1 - ensemble_prob,
            'per_model_probabilities': per_model_probs
        }
    
    def perform_sensitivity_analysis(self, features: Dict, base_prediction: float) -> Dict[str, Any]:
        """Sensitivity анализ"""
        logger.info("📊 Выполнение sensitivity анализа...")
        
        sensitivity_results = {}
        
        # Анализируем чувствительность к ключевым признакам
        key_features = ['home_win_pct', 'away_win_pct', 'win_pct_diff', 'points_diff']
        
        for feature_name in key_features:
            if feature_name not in features:
                continue
                
            original_value = features[feature_name]
            sensitivity_data = []
            
            # Тестируем изменения
            for change_pct in [-25, -10, -5, 0, 5, 10, 25]:
                if isinstance(original_value, (int, float)) and original_value != 0:
                    new_value = original_value * (1 + change_pct / 100)
                else:
                    new_value = original_value + change_pct
                
                # Упрощенный расчет нового прогноза
                modified_features = features.copy()
                modified_features[feature_name] = new_value
                
                # Пересчитываем силу команд
                home_strength = modified_features['home_win_pct'] + 0.05
                away_strength = modified_features['away_win_pct']
                new_prediction = home_strength / (home_strength + away_strength)
                prediction_change = new_prediction - base_prediction
                
                sensitivity_data.append({
                    'change_pct': change_pct,
                    'new_value': new_value,
                    'new_prediction': new_prediction,
                    'prediction_change': prediction_change
                })
            
            # Находим flip-point
            flip_points = []
            for i, data in enumerate(sensitivity_data):
                if i > 0:
                    prev_data = sensitivity_data[i-1]
                    if (prev_data['new_prediction'] < 0.5 and data['new_prediction'] >= 0.5) or \
                       (prev_data['new_prediction'] >= 0.5 and data['new_prediction'] < 0.5):
                        flip_points.append({
                            'change_pct': data['change_pct'],
                            'value': data['new_value'],
                            'prediction': data['new_prediction']
                        })
            
            sensitivity_results[feature_name] = {
                'original_value': original_value,
                'sensitivity_data': sensitivity_data,
                'flip_points': flip_points,
                'max_change': max([abs(d['prediction_change']) for d in sensitivity_data]) if sensitivity_data else 0,
                'sensitivity_score': np.mean([abs(d['prediction_change']) for d in sensitivity_data]) if sensitivity_data else 0
            }
        
        # Сохраняем результаты
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        sensitivity_file = self.output_dir / f"sensitivity_analysis_{timestamp}.json"
        
        sensitivity_data = {
            'timestamp': timestamp,
            'base_prediction': base_prediction,
            'sensitivity_results': sensitivity_results,
            'most_sensitive_features': sorted(sensitivity_results.items(), 
                                            key=lambda x: x[1]['sensitivity_score'], reverse=True)[:5]
        }
        
        with open(sensitivity_file, 'w', encoding='utf-8') as f:
            json.dump(sensitivity_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ Sensitivity анализ сохранен в {sensitivity_file}")
        
        return sensitivity_results
    
    def apply_kelly_criterion(self, probability: float, odds: float, bankroll: float = 10000) -> Dict[str, Any]:
        """Kelly критерий"""
        logger.info("💰 Применение Kelly критерия...")
        
        if probability <= 0 or odds <= 1:
            return {
                'kelly_fraction': 0.0,
                'kelly_stake': 0.0,
                'kelly_percentage': 0.0,
                'recommendation': 'NO BET',
                'reason': 'Некорректные параметры'
            }
        
        # Формула Kelly
        kelly_fraction = (probability * odds - 1) / (odds - 1)
        kelly_fraction = max(0.0, min(0.25, kelly_fraction))  # Максимум 25%
        
        kelly_stake = kelly_fraction * bankroll
        kelly_percentage = kelly_fraction * 100
        
        # Рекомендация
        if kelly_fraction <= 0:
            recommendation = 'NO BET'
            reason = 'Отрицательное математическое ожидание'
        elif kelly_fraction < 0.02:
            recommendation = 'SMALL BET'
            reason = 'Низкое значение Kelly (< 2%)'
        elif kelly_fraction < 0.05:
            recommendation = 'MEDIUM BET'
            reason = 'Умеренное значение Kelly (2-5%)'
        elif kelly_fraction < 0.10:
            recommendation = 'LARGE BET'
            reason = 'Высокое значение Kelly (5-10%)'
        else:
            recommendation = 'MAXIMUM BET'
            reason = 'Очень высокое значение Kelly (> 10%)'
        
        expected_return = (probability * (odds - 1) - (1 - probability)) * 100
        
        kelly_data = {
            'probability': probability,
            'odds': odds,
            'bankroll': bankroll,
            'kelly_fraction': kelly_fraction,
            'kelly_stake': kelly_stake,
            'kelly_percentage': kelly_percentage,
            'expected_return': expected_return,
            'recommendation': recommendation,
            'reason': reason,
            'edge': probability - (1 / odds),
            'implied_probability': 1 / odds
        }
        
        # Сохраняем результаты
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        kelly_file = self.output_dir / f"kelly_analysis_{timestamp}.json"
        
        with open(kelly_file, 'w', encoding='utf-8') as f:
            json.dump(kelly_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ Kelly анализ сохранен в {kelly_file}")
        
        return kelly_data
    
    def integrate_live_odds(self, home_team: str, away_team: str) -> Dict[str, Any]:
        """Интеграция коэффициентов"""
        logger.info(f"📊 Интеграция коэффициентов для {away_team} @ {home_team}")
        
        # Создаем синтетические коэффициенты
        synthetic_odds = self._create_synthetic_odds(home_team, away_team)
        
        odds_data = {
            'synthetic_odds': synthetic_odds,
            'best_odds': synthetic_odds,
            'odds_source': 'synthetic'
        }
        
        return odds_data
    
    def _create_synthetic_odds(self, home_team: str, away_team: str) -> Dict:
        """Создание синтетических коэффициентов"""
        
        team_strengths = {
            'Liberty': 0.75, 'Sun': 0.70, 'Aces': 0.80, 'Storm': 0.65, 'Mercury': 0.60,
            'Dream': 0.55, 'Wings': 0.50, 'Mystics': 0.45, 'Lynx': 0.60, 'Sky': 0.55,
            'Fever': 0.40, 'Sparks': 0.35, 'Valkyries': 0.45
        }
        
        home_strength = team_strengths.get(home_team, 0.5)
        away_strength = team_strengths.get(away_team, 0.5)
        
        # Добавляем домашнее преимущество
        home_strength += 0.05
        
        # Рассчитываем вероятности
        total_strength = home_strength + away_strength
        home_prob = home_strength / total_strength
        away_prob = away_strength / total_strength
        
        # Добавляем маржу букмекера (5%)
        margin = 0.05
        home_prob_adjusted = home_prob * (1 - margin)
        away_prob_adjusted = away_prob * (1 - margin)
        
        # Рассчитываем коэффициенты
        home_odds = 1 / home_prob_adjusted
        away_odds = 1 / away_prob_adjusted
        
        return {
            'home_odds': round(home_odds, 2),
            'away_odds': round(away_odds, 2),
            'home_probability': home_prob,
            'away_probability': away_prob,
            'source': 'synthetic',
            'margin': margin
        }
    
    def generate_comprehensive_report(self, home_team: str, away_team: str) -> Dict[str, Any]:
        """Генерация комплексного отчета"""
        logger.info(f"📋 Генерация комплексного отчета для {away_team} @ {home_team}")
        
        # 1. Реконструкция фич
        features = self.reconstruct_features(home_team, away_team)
        
        # 2. Per-model вероятности
        per_model_results = self.predict_with_per_model_probabilities(features)
        ensemble_prob = per_model_results['ensemble_probability']
        
        # 3. Sensitivity анализ
        sensitivity_results = self.perform_sensitivity_analysis(features, ensemble_prob)
        
        # 4. Интеграция коэффициентов
        odds_data = self.integrate_live_odds(home_team, away_team)
        
        # 5. Kelly критерий
        if odds_data['best_odds']:
            best_odds = odds_data['best_odds']
            favorite_prob = ensemble_prob if ensemble_prob > 0.5 else 1 - ensemble_prob
            favorite_odds = best_odds['home_odds'] if ensemble_prob > 0.5 else best_odds['away_odds']
            
            kelly_results = self.apply_kelly_criterion(favorite_prob, favorite_odds)
        else:
            kelly_results = {'recommendation': 'NO BET', 'reason': 'Нет коэффициентов'}
        
        # Создаем комплексный отчет
        comprehensive_report = {
            'match_info': {
                'home_team': home_team,
                'away_team': away_team,
                'match': f"{away_team} @ {home_team}",
                'timestamp': datetime.now().isoformat()
            },
            'features': {
                'count': len(features),
                'categories': self._categorize_features(features),
                'top_features': sorted(features.items(), key=lambda x: abs(x[1]) if isinstance(x[1], (int, float)) else 0, reverse=True)[:10]
            },
            'predictions': per_model_results,
            'sensitivity_analysis': sensitivity_results,
            'odds_integration': odds_data,
            'kelly_criterion': kelly_results,
            'summary': self._create_summary(home_team, away_team, per_model_results, kelly_results)
        }
        
        # Сохраняем отчет
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = self.reports_dir / f"comprehensive_report_{home_team}_{away_team}_{timestamp}.json"
        
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(comprehensive_report, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ Комплексный отчет сохранен в {report_file}")
        
        return comprehensive_report
    
    def _create_summary(self, home_team: str, away_team: str, predictions: Dict, kelly: Dict) -> Dict:
        """Создание краткого резюме"""
        
        favorite = predictions.get('winner', 'home')
        confidence = predictions.get('ensemble_probability', 0.5)
        confidence_pct = round(confidence * 100, 1)
        
        recommendation = kelly.get('recommendation', 'NO BET')
        kelly_pct = kelly.get('kelly_percentage', 0)
        
        return {
            'favorite': favorite,
            'confidence': f"{confidence_pct}%",
            'recommendation': recommendation,
            'kelly_percentage': f"{kelly_pct:.1f}%",
            'key_insights': [
                f"{favorite} является фаворитом с уверенностью {confidence_pct}%",
                f"Рекомендация: {recommendation}",
                f"Размер ставки по Kelly: {kelly_pct:.1f}%"
            ]
        }


def main():
    """Главная функция"""
    
    logger.info("🚀 Запуск Simplified Ultimate WNBA Explain System")
    
    # Создаем систему
    system = SimplifiedExplainWNBASystem()
    
    try:
        # Загружаем данные
        system.load_data()
        
        # Примеры матчей для анализа
        test_matches = [
            {'home_team': 'Liberty', 'away_team': 'Sun'},
            {'home_team': 'Aces', 'away_team': 'Storm'},
            {'home_team': 'Mercury', 'away_team': 'Dream'},
            {'home_team': 'Sky', 'away_team': 'Fever'},
            {'home_team': 'Lynx', 'away_team': 'Mystics'}
        ]
        
        logger.info(f"📊 Анализ {len(test_matches)} матчей...")
        
        all_reports = []
        
        for i, match in enumerate(test_matches, 1):
            home_team = match['home_team']
            away_team = match['away_team']
            
            logger.info(f"🎯 Анализ матча {i}/{len(test_matches)}: {away_team} @ {home_team}")
            
            try:
                # Генерируем комплексный отчет
                report = system.generate_comprehensive_report(home_team, away_team)
                all_reports.append(report)
                
                # Выводим краткое резюме
                summary = report['summary']
                logger.info(f"✅ {away_team} @ {home_team}: {summary['favorite']} ({summary['confidence']}) - {summary['recommendation']}")
                
            except Exception as e:
                logger.error(f"❌ Ошибка анализа матча {away_team} @ {home_team}: {e}")
                continue
        
        # Создаем итоговый отчет
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        final_report_file = system.reports_dir / f"ultimate_explain_report_{timestamp}.json"
        
        final_report = {
            'system_info': {
                'name': 'Simplified Ultimate WNBA Explain System',
                'version': '1.0.0',
                'timestamp': timestamp,
                'total_matches_analyzed': len(all_reports),
                'features_analyzed': all_reports[0]['features']['count'] if all_reports else 0,
                'models_used': ['XGBoost', 'LightGBM', 'Random Forest'],
                'shap_available': False
            },
            'matches_analysis': all_reports,
            'summary_statistics': {
                'total_reports': len(all_reports),
                'successful_analyses': len([r for r in all_reports if 'summary' in r]),
                'average_confidence': np.mean([float(r['summary']['confidence'].replace('%', '')) for r in all_reports if 'summary' in r]) if all_reports else 0,
                'recommendations_distribution': {}
            }
        }
        
        # Статистика рекомендаций
        if all_reports:
            recommendations = [r['summary']['recommendation'] for r in all_reports if 'summary' in r]
            for rec in set(recommendations):
                final_report['summary_statistics']['recommendations_distribution'][rec] = recommendations.count(rec)
        
        # Сохраняем итоговый отчет
        with open(final_report_file, 'w', encoding='utf-8') as f:
            json.dump(final_report, f, indent=2, ensure_ascii=False)
        
        # Создаем Markdown отчет
        markdown_file = system.reports_dir / f"ultimate_explain_report_{timestamp}.md"
        markdown_content = create_markdown_report(final_report)
        
        with open(markdown_file, 'w', encoding='utf-8') as f:
            f.write(markdown_content)
        
        logger.info("="*80)
        logger.info("🎉 SIMPLIFIED ULTIMATE WNBA EXPLAIN SYSTEM - ЗАВЕРШЕН")
        logger.info("="*80)
        logger.info(f"📊 Проанализировано матчей: {len(all_reports)}")
        logger.info(f"📁 Отчеты сохранены в: {system.reports_dir}")
        logger.info(f"📋 Итоговый отчет: {final_report_file}")
        logger.info(f"📄 Markdown отчет: {markdown_file}")
        logger.info("="*80)
        
        # Выводим краткую сводку
        if all_reports:
            logger.info("📈 КРАТКАЯ СВОДКА:")
            for report in all_reports:
                summary = report['summary']
                logger.info(f"  • {report['match_info']['match']}: {summary['favorite']} ({summary['confidence']}) - {summary['recommendation']}")
        
        return system, final_report
        
    except Exception as e:
        logger.error(f"❌ Критическая ошибка в Simplified Explain System: {e}")
        raise


def create_markdown_report(report_data: Dict) -> str:
    """Создание Markdown отчета"""
    
    md_content = f"""# Simplified Ultimate WNBA Explain System Report

**Дата создания:** {report_data['system_info']['timestamp']}  
**Версия системы:** {report_data['system_info']['version']}  
**Проанализировано матчей:** {report_data['system_info']['total_matches_analyzed']}  
**Модели:** {', '.join(report_data['system_info']['models_used'])}  

## Сводная статистика

- **Всего отчетов:** {report_data['summary_statistics']['total_reports']}
- **Успешных анализов:** {report_data['summary_statistics']['successful_analyses']}
- **Средняя уверенность:** {report_data['summary_statistics']['average_confidence']:.1f}%

### Распределение рекомендаций

"""
    
    for rec, count in report_data['summary_statistics']['recommendations_distribution'].items():
        md_content += f"- **{rec}:** {count}\n"
    
    md_content += "\n## Детальный анализ матчей\n\n"
    
    for i, match_report in enumerate(report_data['matches_analysis'], 1):
        match_info = match_report['match_info']
        summary = match_report['summary']
        
        md_content += f"""### {i}. {match_info['match']}

**Фаворит:** {summary['favorite']}  
**Уверенность:** {summary['confidence']}  
**Рекомендация:** {summary['recommendation']}  
**Kelly процент:** {summary['kelly_percentage']}

#### Ключевые инсайты

"""
        
        for insight in summary['key_insights']:
            md_content += f"- {insight}\n"
        
        md_content += f"""
#### Статистика признаков

- **Всего признаков:** {match_report['features']['count']}
- **Топ признаки:** {', '.join([f[0] for f in match_report['features']['top_features'][:5]])}

#### Per-model вероятности

"""
        
        if 'predictions' in match_report and 'per_model_probabilities' in match_report['predictions']:
            for model_key, model_data in match_report['predictions']['per_model_probabilities'].items():
                md_content += f"- **{model_data['model_name']}:** {model_data['home_prob']:.3f} (уверенность: {model_data['confidence']:.3f})\n"
        
        md_content += "\n---\n\n"
    
    md_content += f"""
## Техническая информация

### Система
- **Название:** {report_data['system_info']['name']}
- **Версия:** {report_data['system_info']['version']}
- **Время создания:** {report_data['system_info']['timestamp']}

### Анализ
- **Модели:** {', '.join(report_data['system_info']['models_used'])}
- **Признаки:** {report_data['system_info']['features_analyzed']}

---
*Отчет создан автоматически системой Simplified Ultimate WNBA Explain System*
"""
    
    return md_content


if __name__ == "__main__":
    main()
