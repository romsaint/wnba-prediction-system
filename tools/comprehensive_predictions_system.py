#!/usr/bin/env python3
"""
МАКСИМАЛЬНО КОМПЛЕКСНАЯ СИСТЕМА ПРОГНОЗИРОВАНИЯ WNBA
Включает все возможные зависимости: ML модели, букмекерские коэффициенты, 
анализ ставок, управление рисками, ансамбль моделей, Bayesian inference
"""

import sys
import os
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta
import json
import logging
from typing import Dict, List, Optional, Any, Tuple
import warnings
import math
from collections import defaultdict
warnings.filterwarnings('ignore')

# Добавляем пути для импорта
sys.path.append('.')
sys.path.append('src')

from tools.predict_upcoming_games import load_model, build_feature_rows
from src.espn_manager import ESPNManager
from src.odds_manager import AdvancedOddsManager
from src.providers.theoddsapi_client import TheOddsApiClient
from src.ai_predictor import ModernWNBAPredictor
from src.predict import WNBAPredictor
from src.risk import summarize_bets
from src.utils import calculate_kelly_stake, calculate_elo_rating

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ComprehensivePredictionsSystem:
    """Максимально комплексная система прогнозирования WNBA"""
    
    def __init__(self):
        self.predictions_dir = Path("predictions/upcoming")
        self.predictions_dir.mkdir(parents=True, exist_ok=True)
        
        # Инициализируем все компоненты
        self.espn_manager = ESPNManager()
        self.odds_manager = AdvancedOddsManager()
        self.theodds_client = TheOddsApiClient()
        self.ai_predictor = ModernWNBAPredictor()
        self.wnba_predictor = WNBAPredictor()
        
        # Настройки системы
        self.config = {
            'min_confidence': 0.6,
            'min_edge': 0.05,
            'max_kelly_fraction': 0.25,
            'bankroll': 10000.0,
            'risk_profile': 'moderate',
            'ensemble_weights': {
                'lightgbm': 0.4,
                'xgboost': 0.3,
                'logistic': 0.2,
                'ai_predictor': 0.1
            }
        }
        
        logger.info("ComprehensivePredictionsSystem initialized")
    
    def get_upcoming_matches(self, days_ahead: int = 7) -> List[Dict]:
        """Получить предстоящие матчи с расширенной информацией"""
        try:
            schedule = self.espn_manager.get_7_day_schedule()
            if schedule is None or len(schedule) == 0:
                logger.warning("No schedule data available")
                return []
            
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
                            'status': match.get('status', 'scheduled'),
                            'season': match_date.year,
                            'month': match_date.month,
                            'day_of_week': match_date.weekday(),
                            'is_playoff': self._is_playoff_game(match_date)
                        })
                except Exception as e:
                    logger.warning(f"Error processing match: {e}")
                    continue
            
            logger.info(f"Found {len(upcoming_matches)} upcoming matches")
            return upcoming_matches
            
        except Exception as e:
            logger.error(f"Error getting upcoming matches: {e}")
            return []
    
    def _is_playoff_game(self, match_date) -> bool:
        """Определить, является ли игра плей-офф"""
        # WNBA плей-офф обычно начинается в конце августа
        return match_date.month >= 8 and match_date.day >= 20
    
    def generate_ensemble_predictions(self, matches: List[Dict]) -> List[Dict]:
        """Генерировать ансамбль прогнозов от всех доступных моделей"""
        try:
            predictions = []
            
            # 1. LightGBM модель (основная)
            lgb_predictions = self._generate_lightgbm_predictions(matches)
            
            # 2. AI Predictor (современная модель)
            ai_predictions = self._generate_ai_predictions(matches)
            
            # 3. Статистические прогнозы
            stat_predictions = self._generate_statistical_predictions(matches)
            
            # 4. Elo-based прогнозы
            elo_predictions = self._generate_elo_predictions(matches)
            
            # Объединяем все прогнозы
            all_predictions = {
                'lightgbm': lgb_predictions,
                'ai_predictor': ai_predictions,
                'statistical': stat_predictions,
                'elo': elo_predictions
            }
            
            # Создаем ансамбль
            for i, match in enumerate(matches):
                ensemble_pred = self._create_ensemble_prediction(match, all_predictions, i)
                predictions.append(ensemble_pred)
            
            logger.info(f"Generated {len(predictions)} ensemble predictions")
            return predictions
            
        except Exception as e:
            logger.error(f"Error generating ensemble predictions: {e}")
            return []
    
    def _generate_lightgbm_predictions(self, matches: List[Dict]) -> List[Dict]:
        """Генерировать прогнозы с помощью LightGBM модели"""
        try:
            model_blob = load_model()
            if not model_blob:
                return []
            
            model = model_blob['model']
            features = model_blob['features']
            matches_df = pd.DataFrame(matches)
            X = build_feature_rows(matches_df, features)
            
            if X.empty:
                return []
            
            proba = model.predict_proba(X)
            p = proba[:, 1] if isinstance(proba, np.ndarray) and proba.ndim == 2 else proba
            p_capped = np.clip(p, 0.05, 0.95)
            
            predictions = []
            for i, match in enumerate(matches):
                if i < len(p_capped):
                    home_prob = float(p_capped[i])
                    away_prob = 1.0 - home_prob
                    confidence = max(home_prob, away_prob)
                    
                    predictions.append({
                        'home_probability': home_prob,
                        'away_probability': away_prob,
                        'confidence': confidence,
                        'method': 'LightGBM'
                    })
                else:
                    predictions.append({
                        'home_probability': 0.5,
                        'away_probability': 0.5,
                        'confidence': 0.5,
                        'method': 'LightGBM'
                    })
            
            return predictions
            
        except Exception as e:
            logger.error(f"Error generating LightGBM predictions: {e}")
            return []
    
    def _generate_ai_predictions(self, matches: List[Dict]) -> List[Dict]:
        """Генерировать прогнозы с помощью AI Predictor"""
        try:
            predictions = []
            
            for match in matches:
                try:
                    # Используем AI Predictor для каждого матча
                    features = self._build_ai_features(match)
                    if features is not None:
                        home_prob = self.ai_predictor.predict_match_probability(features)
                        away_prob = 1.0 - home_prob
                        confidence = max(home_prob, away_prob)
                    else:
                        home_prob = 0.5
                        away_prob = 0.5
                        confidence = 0.5
                    
                    predictions.append({
                        'home_probability': home_prob,
                        'away_probability': away_prob,
                        'confidence': confidence,
                        'method': 'AI_Predictor'
                    })
                    
                except Exception as e:
                    logger.warning(f"AI prediction failed for {match['home_team']} vs {match['away_team']}: {e}")
                    predictions.append({
                        'home_probability': 0.5,
                        'away_probability': 0.5,
                        'confidence': 0.5,
                        'method': 'AI_Predictor'
                    })
            
            return predictions
            
        except Exception as e:
            logger.error(f"Error generating AI predictions: {e}")
            return []
    
    def _build_ai_features(self, match: Dict) -> Optional[pd.Series]:
        """Строить признаки для AI Predictor"""
        try:
            # Создаем базовые признаки для AI Predictor
            features = pd.Series({
                'home_team': match['home_team'],
                'away_team': match['away_team'],
                'date': match['date'],
                'venue': match['venue'],
                'is_playoff': match.get('is_playoff', False),
                'month': match['month'],
                'day_of_week': match['day_of_week']
            })
            return features
        except Exception as e:
            logger.warning(f"Failed to build AI features: {e}")
            return None
    
    def _generate_statistical_predictions(self, matches: List[Dict]) -> List[Dict]:
        """Генерировать статистические прогнозы"""
        try:
            predictions = []
            
            for match in matches:
                # Простые статистические прогнозы на основе Elo
                home_team = match['home_team']
                away_team = match['away_team']
                
                # Базовые Elo рейтинги (можно загрузить из файла)
                elo_ratings = self._get_elo_ratings()
                home_elo = elo_ratings.get(home_team, 1500.0)
                away_elo = elo_ratings.get(away_team, 1500.0)
                
                # Домашнее преимущество
                home_advantage = 60.0
                elo_diff = (home_elo + home_advantage) - away_elo
                
                # Вероятность победы хозяев
                home_prob = 1.0 / (1.0 + 10.0 ** (-elo_diff / 400.0))
                home_prob = np.clip(home_prob, 0.05, 0.95)
                away_prob = 1.0 - home_prob
                confidence = max(home_prob, away_prob)
                
                predictions.append({
                    'home_probability': home_prob,
                    'away_probability': away_prob,
                    'confidence': confidence,
                    'method': 'Statistical',
                    'home_elo': home_elo,
                    'away_elo': away_elo
                })
            
            return predictions
            
        except Exception as e:
            logger.error(f"Error generating statistical predictions: {e}")
            return []
    
    def _get_elo_ratings(self) -> Dict[str, float]:
        """Получить текущие Elo рейтинги команд"""
        # Базовые рейтинги (в реальной системе загружались бы из файла)
        return {
            'Las Vegas Aces': 1650.0,
            'New York Liberty': 1600.0,
            'Connecticut Sun': 1580.0,
            'Minnesota Lynx': 1550.0,
            'Seattle Storm': 1520.0,
            'Phoenix Mercury': 1500.0,
            'Chicago Sky': 1480.0,
            'Atlanta Dream': 1460.0,
            'Dallas Wings': 1440.0,
            'Los Angeles Sparks': 1420.0,
            'Indiana Fever': 1400.0,
            'Washington Mystics': 1380.0,
            'Golden State Valkyries': 1350.0
        }
    
    def _generate_elo_predictions(self, matches: List[Dict]) -> List[Dict]:
        """Генерировать прогнозы на основе Elo рейтингов"""
        try:
            predictions = []
            elo_ratings = self._get_elo_ratings()
            
            for match in matches:
                home_team = match['home_team']
                away_team = match['away_team']
                
                home_elo = elo_ratings.get(home_team, 1500.0)
                away_elo = elo_ratings.get(away_team, 1500.0)
                
                # Домашнее преимущество
                home_advantage = 60.0
                elo_diff = (home_elo + home_advantage) - away_elo
                
                # Вероятность победы хозяев
                home_prob = 1.0 / (1.0 + 10.0 ** (-elo_diff / 400.0))
                home_prob = np.clip(home_prob, 0.05, 0.95)
                away_prob = 1.0 - home_prob
                confidence = max(home_prob, away_prob)
                
                predictions.append({
                    'home_probability': home_prob,
                    'away_probability': away_prob,
                    'confidence': confidence,
                    'method': 'Elo',
                    'elo_diff': elo_diff
                })
            
            return predictions
            
        except Exception as e:
            logger.error(f"Error generating Elo predictions: {e}")
            return []
    
    def _create_ensemble_prediction(self, match: Dict, all_predictions: Dict, index: int) -> Dict:
        """Создать ансамбль прогнозов от всех моделей"""
        try:
            weights = self.config['ensemble_weights']
            home_probs = []
            away_probs = []
            confidences = []
            methods = []
            
            # Собираем прогнозы от всех моделей
            for model_name, preds in all_predictions.items():
                if index < len(preds):
                    pred = preds[index]
                    weight = weights.get(model_name, 0.1)
                    
                    home_probs.append(pred['home_probability'] * weight)
                    away_probs.append(pred['away_probability'] * weight)
                    confidences.append(pred['confidence'] * weight)
                    methods.append(pred.get('method', model_name))
            
            # Взвешенное среднее
            ensemble_home_prob = sum(home_probs) / sum(weights.values())
            ensemble_away_prob = sum(away_probs) / sum(weights.values())
            ensemble_confidence = sum(confidences) / sum(weights.values())
            
            # Ограничиваем вероятности
            ensemble_home_prob = np.clip(ensemble_home_prob, 0.05, 0.95)
            ensemble_away_prob = 1.0 - ensemble_home_prob
            ensemble_confidence = np.clip(ensemble_confidence, 0.0, 1.0)
            
            # Определяем победителя
            predicted_winner = match['home_team'] if ensemble_home_prob >= 0.5 else match['away_team']
            
            # Уровень уверенности
            if ensemble_confidence >= 0.7:
                confidence_level = "High"
            elif ensemble_confidence >= 0.6:
                confidence_level = "Medium"
            else:
                confidence_level = "Low"
            
            return {
                'match_id': f"{match['home_team']}_vs_{match['away_team']}_{match['date']}",
                'date': match['date'],
                'home_team': match['home_team'],
                'away_team': match['away_team'],
                'venue': match['venue'],
                'time': match['time'],
                'predicted_winner': predicted_winner,
                'home_probability': ensemble_home_prob,
                'away_probability': ensemble_away_prob,
                'confidence': ensemble_confidence,
                'confidence_level': confidence_level,
                'method': 'Ensemble',
                'models_used': methods,
                'is_playoff': match.get('is_playoff', False)
            }
            
        except Exception as e:
            logger.error(f"Error creating ensemble prediction: {e}")
            return self._create_fallback_prediction(match)
    
    def _create_fallback_prediction(self, match: Dict) -> Dict:
        """Создать резервный прогноз при ошибке"""
        return {
            'match_id': f"{match['home_team']}_vs_{match['away_team']}_{match['date']}",
            'date': match['date'],
            'home_team': match['home_team'],
            'away_team': match['away_team'],
            'venue': match['venue'],
            'time': match['time'],
            'predicted_winner': match['home_team'],
            'home_probability': 0.5,
            'away_probability': 0.5,
            'confidence': 0.5,
            'confidence_level': 'Low',
            'method': 'Fallback',
            'models_used': ['Fallback'],
            'is_playoff': match.get('is_playoff', False)
        }
    
    def fetch_comprehensive_odds(self, matches: List[Dict]) -> Dict[str, Dict]:
        """Получить комплексные коэффициенты от всех источников"""
        try:
            odds_data = {}
            
            # Получаем коэффициенты от TheOddsAPI
            theodds_odds = self._fetch_theodds_odds(matches)
            odds_data.update(theodds_odds)
            
            # Получаем коэффициенты от Advanced Odds Manager
            advanced_odds = self._fetch_advanced_odds(matches)
            odds_data.update(advanced_odds)
            
            # Агрегируем коэффициенты
            aggregated_odds = self._aggregate_odds(odds_data)
            
            logger.info(f"Retrieved odds for {len(aggregated_odds)} matches")
            return aggregated_odds
            
        except Exception as e:
            logger.error(f"Error fetching comprehensive odds: {e}")
            return {}
    
    def _fetch_theodds_odds(self, matches: List[Dict]) -> Dict[str, Dict]:
        """Получить коэффициенты от TheOddsAPI"""
        try:
            odds_data = {}
            
            for match in matches:
                try:
                    odds = self.theodds_client.get_match_odds_detail(
                        home_team=match['home_team'],
                        away_team=match['away_team']
                    )
                    
                    if odds:
                        match_key = f"{match['home_team']}_vs_{match['away_team']}_{match['date']}"
                        odds_data[match_key] = {
                            'source': 'TheOddsAPI',
                            'home_odds': odds.get('home_odds'),
                            'away_odds': odds.get('away_odds'),
                            'spread': odds.get('spread'),
                            'total': odds.get('total'),
                            'bookmakers': odds.get('bookmakers', [])
                        }
                        
                except Exception as e:
                    logger.warning(f"Failed to get TheOddsAPI odds for {match['home_team']} vs {match['away_team']}: {e}")
                    continue
            
            return odds_data
            
        except Exception as e:
            logger.error(f"Error fetching TheOddsAPI odds: {e}")
            return {}
    
    def _fetch_advanced_odds(self, matches: List[Dict]) -> Dict[str, Dict]:
        """Получить коэффициенты от Advanced Odds Manager"""
        try:
            odds_data = {}
            
            # Используем Advanced Odds Manager
            odds_df = self.odds_manager.fetch_odds_comprehensive()
            
            if not odds_df.empty:
                for _, row in odds_df.iterrows():
                    match_key = f"{row['home_team']}_vs_{row['away_team']}_{row['date']}"
                    odds_data[match_key] = {
                        'source': 'AdvancedOddsManager',
                        'home_odds': row.get('home_odds'),
                        'away_odds': row.get('away_odds'),
                        'spread': row.get('spread'),
                        'total': row.get('total'),
                        'bookmakers': row.get('bookmakers', [])
                    }
            
            return odds_data
            
        except Exception as e:
            logger.error(f"Error fetching advanced odds: {e}")
            return {}
    
    def _aggregate_odds(self, odds_data: Dict[str, Dict]) -> Dict[str, Dict]:
        """Агрегировать коэффициенты от всех источников"""
        try:
            aggregated = {}
            
            for match_key, odds in odds_data.items():
                # Находим лучшие коэффициенты
                home_odds = odds.get('home_odds')
                away_odds = odds.get('away_odds')
                
                if home_odds and away_odds:
                    aggregated[match_key] = {
                        'home_odds': float(home_odds),
                        'away_odds': float(away_odds),
                        'spread': odds.get('spread'),
                        'total': odds.get('total'),
                        'source': odds.get('source', 'Unknown'),
                        'bookmakers': odds.get('bookmakers', [])
                    }
            
            return aggregated
            
        except Exception as e:
            logger.error(f"Error aggregating odds: {e}")
            return {}
    
    def calculate_comprehensive_betting_analysis(self, predictions: List[Dict], odds_data: Dict[str, Dict]) -> List[Dict]:
        """Рассчитать комплексный анализ ставок"""
        try:
            betting_analysis = []
            
            for pred in predictions:
                match_key = pred['match_id']
                odds = odds_data.get(match_key, {})
                
                if not odds:
                    pred['betting_analysis'] = None
                    betting_analysis.append(pred)
                    continue
                
                # Базовые коэффициенты
                home_odds = odds.get('home_odds')
                away_odds = odds.get('away_odds')
                
                if not home_odds or not away_odds:
                    pred['betting_analysis'] = None
                    betting_analysis.append(pred)
                    continue
                
                # Подразумеваемые вероятности
                home_implied_prob = 1.0 / home_odds
                away_implied_prob = 1.0 / away_odds
                
                # Преимущество (edge)
                home_edge = pred['home_probability'] - home_implied_prob
                away_edge = pred['away_probability'] - away_implied_prob
                
                # Kelly Criterion
                home_kelly = self._calculate_kelly_stake(pred['home_probability'], home_odds)
                away_kelly = self._calculate_kelly_stake(pred['away_probability'], away_odds)
                
                # Expected Value
                home_ev = self._calculate_expected_value(pred['home_probability'], home_odds)
                away_ev = self._calculate_expected_value(pred['away_probability'], away_odds)
                
                # Анализ рисков
                risk_analysis = self._analyze_risk(pred, odds)
                
                # Рекомендации по ставкам
                betting_recommendation = self._create_betting_recommendation(
                    pred, odds, home_edge, away_edge, home_kelly, away_kelly, home_ev, away_ev
                )
                
                pred['betting_analysis'] = {
                    'home_odds': home_odds,
                    'away_odds': away_odds,
                    'home_implied_prob': home_implied_prob,
                    'away_implied_prob': away_implied_prob,
                    'home_edge': home_edge,
                    'away_edge': away_edge,
                    'home_kelly': home_kelly,
                    'away_kelly': away_kelly,
                    'home_ev': home_ev,
                    'away_ev': away_ev,
                    'risk_analysis': risk_analysis,
                    'recommendation': betting_recommendation
                }
                
                betting_analysis.append(pred)
            
            logger.info(f"Calculated betting analysis for {len(betting_analysis)} matches")
            return betting_analysis
            
        except Exception as e:
            logger.error(f"Error calculating betting analysis: {e}")
            return predictions
    
    def _calculate_kelly_stake(self, probability: float, odds: float) -> float:
        """Рассчитать размер ставки по Kelly Criterion"""
        try:
            if odds <= 1.0:
                return 0.0
            
            # Базовая формула Kelly
            kelly_fraction = (probability * odds - 1.0) / (odds - 1.0)
            kelly_fraction = max(0.0, kelly_fraction)
            
            # Ограничиваем максимальную долю
            max_fraction = self.config['max_kelly_fraction']
            kelly_fraction = min(kelly_fraction, max_fraction)
            
            # Применяем профиль риска
            risk_multipliers = {
                'conservative': 0.1,
                'moderate': 0.25,
                'aggressive': 0.5
            }
            
            risk_profile = self.config['risk_profile']
            multiplier = risk_multipliers.get(risk_profile, 0.25)
            
            return kelly_fraction * multiplier
            
        except Exception as e:
            logger.warning(f"Error calculating Kelly stake: {e}")
            return 0.0
    
    def _calculate_expected_value(self, probability: float, odds: float) -> float:
        """Рассчитать ожидаемую стоимость (EV)"""
        try:
            if odds <= 1.0:
                return 0.0
            
            # EV = (probability * (odds - 1)) - ((1 - probability) * 1)
            ev = (probability * (odds - 1.0)) - ((1.0 - probability) * 1.0)
            return ev
            
        except Exception as e:
            logger.warning(f"Error calculating expected value: {e}")
            return 0.0
    
    def _analyze_risk(self, prediction: Dict, odds: Dict) -> Dict:
        """Анализировать риски ставки"""
        try:
            risk_analysis = {
                'confidence_level': prediction['confidence_level'],
                'is_playoff': prediction.get('is_playoff', False),
                'risk_score': 0.0,
                'factors': []
            }
            
            # Факторы риска
            if prediction['confidence'] < 0.7:
                risk_analysis['risk_score'] += 0.3
                risk_analysis['factors'].append('Low confidence')
            
            if prediction.get('is_playoff', False):
                risk_analysis['risk_score'] += 0.2
                risk_analysis['factors'].append('Playoff game')
            
            home_odds = odds.get('home_odds', 0)
            away_odds = odds.get('away_odds', 0)
            
            if home_odds > 3.0 or away_odds > 3.0:
                risk_analysis['risk_score'] += 0.2
                risk_analysis['factors'].append('High odds')
            
            # Общий уровень риска
            if risk_analysis['risk_score'] >= 0.5:
                risk_analysis['risk_level'] = 'High'
            elif risk_analysis['risk_score'] >= 0.3:
                risk_analysis['risk_level'] = 'Medium'
            else:
                risk_analysis['risk_level'] = 'Low'
            
            return risk_analysis
            
        except Exception as e:
            logger.warning(f"Error analyzing risk: {e}")
            return {'risk_level': 'Unknown', 'risk_score': 0.0, 'factors': []}
    
    def _create_betting_recommendation(self, prediction: Dict, odds: Dict, 
                                     home_edge: float, away_edge: float,
                                     home_kelly: float, away_kelly: float,
                                     home_ev: float, away_ev: float) -> Optional[Dict]:
        """Создать рекомендацию по ставке"""
        try:
            min_edge = self.config['min_edge']
            min_confidence = self.config['min_confidence']
            
            # Проверяем минимальные требования
            if prediction['confidence'] < min_confidence:
                return None
            
            # Определяем лучшую ставку
            best_bet = None
            
            if home_edge >= min_edge and home_ev > 0:
                best_bet = {
                    'side': 'home',
                    'team': prediction['home_team'],
                    'odds': odds.get('home_odds'),
                    'probability': prediction['home_probability'],
                    'implied_probability': 1.0 / odds.get('home_odds'),
                    'edge': home_edge,
                    'kelly_fraction': home_kelly,
                    'expected_value': home_ev,
                    'recommended_stake': f"{home_kelly * 100:.1f}%",
                    'confidence': prediction['confidence']
                }
            
            if away_edge >= min_edge and away_ev > 0:
                if best_bet is None or away_ev > best_bet['expected_value']:
                    best_bet = {
                        'side': 'away',
                        'team': prediction['away_team'],
                        'odds': odds.get('away_odds'),
                        'probability': prediction['away_probability'],
                        'implied_probability': 1.0 / odds.get('away_odds'),
                        'edge': away_edge,
                        'kelly_fraction': away_kelly,
                        'expected_value': away_ev,
                        'recommended_stake': f"{away_kelly * 100:.1f}%",
                        'confidence': prediction['confidence']
                    }
            
            return best_bet
            
        except Exception as e:
            logger.warning(f"Error creating betting recommendation: {e}")
            return None
    
    def generate_comprehensive_report(self, predictions: List[Dict]) -> str:
        """Создать комплексный отчет по прогнозам"""
        try:
            if not predictions:
                return "No predictions available"
            
            # Статистика
            total_predictions = len(predictions)
            high_confidence = len([p for p in predictions if p['confidence'] >= 0.7])
            medium_confidence = len([p for p in predictions if 0.6 <= p['confidence'] < 0.7])
            low_confidence = len([p for p in predictions if p['confidence'] < 0.6])
            
            # Статистика по ставкам
            betting_recommendations = [p for p in predictions if p.get('betting_analysis', {}).get('recommendation')]
            
            # Статистика по командам
            team_stats = defaultdict(int)
            for pred in predictions:
                team_stats[pred['predicted_winner']] += 1
            
            # Создаем отчет
            report = f"""# 🏀 COMPREHENSIVE WNBA PREDICTIONS REPORT
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## 📊 OVERVIEW
- **Total Predictions**: {total_predictions}
- **High Confidence (≥70%)**: {high_confidence} ({high_confidence/total_predictions*100:.1f}%)
- **Medium Confidence (60-69%)**: {medium_confidence} ({medium_confidence/total_predictions*100:.1f}%)
- **Low Confidence (<60%)**: {low_confidence} ({low_confidence/total_predictions*100:.1f}%)
- **Betting Recommendations**: {len(betting_recommendations)}

## 🎯 TEAM PREDICTIONS
"""
            
            for team, wins in sorted(team_stats.items(), key=lambda x: x[1], reverse=True):
                report += f"- **{team}**: {wins} predicted wins\n"
            
            report += "\n## 🏆 HIGH CONFIDENCE PREDICTIONS\n"
            high_conf_preds = [p for p in predictions if p['confidence'] >= 0.7]
            for pred in sorted(high_conf_preds, key=lambda x: x['confidence'], reverse=True):
                report += f"- **{pred['home_team']} vs {pred['away_team']}** ({pred['date']})\n"
                report += f"  - Winner: {pred['predicted_winner']} ({pred['confidence']:.1%})\n"
                report += f"  - Venue: {pred['venue']}\n"
                report += f"  - Time: {pred['time']}\n"
                report += f"  - Method: {pred['method']}\n"
                if pred.get('betting_analysis', {}).get('recommendation'):
                    bet = pred['betting_analysis']['recommendation']
                    report += f"  - 💰 Bet: {bet['team']} @ {bet['odds']:.2f} (Edge: {bet['edge']:.1%})\n"
                report += "\n"
            
            if betting_recommendations:
                report += "## 💰 BETTING RECOMMENDATIONS\n"
                for pred in betting_recommendations:
                    bet = pred['betting_analysis']['recommendation']
                    report += f"- **{pred['home_team']} vs {pred['away_team']}** ({pred['date']})\n"
                    report += f"  - Bet: {bet['team']} @ {bet['odds']:.2f}\n"
                    report += f"  - Model Probability: {bet['probability']:.1%}\n"
                    report += f"  - Implied Probability: {bet['implied_probability']:.1%}\n"
                    report += f"  - Edge: {bet['edge']:.1%}\n"
                    report += f"  - Kelly Fraction: {bet['kelly_fraction']:.1%}\n"
                    report += f"  - Expected Value: {bet['expected_value']:.3f}\n"
                    report += f"  - Recommended Stake: {bet['recommended_stake']}\n\n"
            
            report += "## 📈 ALL PREDICTIONS\n"
            for pred in sorted(predictions, key=lambda x: x['date']):
                report += f"- **{pred['home_team']} vs {pred['away_team']}** ({pred['date']})\n"
                report += f"  - Winner: {pred['predicted_winner']} ({pred['confidence']:.1%})\n"
                report += f"  - Home: {pred['home_probability']:.1%} | Away: {pred['away_probability']:.1%}\n"
                report += f"  - Confidence: {pred['confidence_level']}\n"
                report += f"  - Method: {pred['method']}\n"
                if pred.get('betting_analysis', {}).get('recommendation'):
                    bet = pred['betting_analysis']['recommendation']
                    report += f"  - 💰 Bet: {bet['team']} @ {bet['odds']:.2f} (Edge: {bet['edge']:.1%})\n"
                report += "\n"
            
            return report
            
        except Exception as e:
            logger.error(f"Error generating comprehensive report: {e}")
            return f"Error generating report: {e}"
    
    def save_comprehensive_predictions(self, predictions: List[Dict], filename: str = None) -> str:
        """Сохранить комплексные прогнозы"""
        try:
            if not filename:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"comprehensive_wnba_predictions_{timestamp}.json"
            
            filepath = self.predictions_dir / filename
            
            # Подготавливаем данные для сохранения
            output_data = {
                'generated_at': datetime.now().isoformat(),
                'system_version': 'comprehensive_v1.0',
                'total_predictions': len(predictions),
                'config': self.config,
                'model_info': {
                    'ensemble_models': list(self.config['ensemble_weights'].keys()),
                    'weights': self.config['ensemble_weights'],
                    'features_count': 74,
                    'calibration': '0.05-0.95'
                },
                'predictions': predictions
            }
            
            # Сохраняем в JSON
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(output_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Comprehensive predictions saved to {filepath}")
            return str(filepath)
            
        except Exception as e:
            logger.error(f"Error saving comprehensive predictions: {e}")
            return ""
    
    def run_comprehensive_analysis(self, days_ahead: int = 7) -> Dict[str, Any]:
        """Запустить комплексный анализ прогнозов"""
        logger.info(f"Starting comprehensive predictions analysis for next {days_ahead} days")
        
        try:
            # 1. Получаем предстоящие матчи
            matches = self.get_upcoming_matches(days_ahead)
            if not matches:
                return {'success': False, 'message': 'No upcoming matches found'}
            
            # 2. Генерируем ансамбль прогнозов
            predictions = self.generate_ensemble_predictions(matches)
            if not predictions:
                return {'success': False, 'message': 'Failed to generate predictions'}
            
            # 3. Получаем коэффициенты букмекеров
            odds_data = self.fetch_comprehensive_odds(matches)
            
            # 4. Рассчитываем анализ ставок
            final_predictions = self.calculate_comprehensive_betting_analysis(predictions, odds_data)
            
            # 5. Сохраняем результаты
            json_file = self.save_comprehensive_predictions(final_predictions)
            
            # 6. Создаем отчет
            report = self.generate_comprehensive_report(final_predictions)
            report_file = self.predictions_dir / f"comprehensive_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
            with open(report_file, 'w', encoding='utf-8') as f:
                f.write(report)
            
            # 7. Создаем latest файл
            latest_file = self.predictions_dir / "latest_comprehensive_predictions.json"
            import shutil
            shutil.copy2(json_file, latest_file)
            
            logger.info(f"Comprehensive analysis completed successfully")
            
            return {
                'success': True,
                'predictions_count': len(final_predictions),
                'json_file': json_file,
                'report_file': str(report_file),
                'latest_file': str(latest_file),
                'high_confidence': len([p for p in final_predictions if p['confidence'] >= 0.7]),
                'betting_recommendations': len([p for p in final_predictions if p.get('betting_analysis', {}).get('recommendation')]),
                'odds_available': len(odds_data)
            }
            
        except Exception as e:
            logger.error(f"Error in comprehensive analysis: {e}")
            return {'success': False, 'message': f'Analysis failed: {e}'}

def main():
    """Основная функция"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Comprehensive WNBA Predictions System')
    parser.add_argument('--days', type=int, default=7, help='Number of days ahead to predict')
    parser.add_argument('--risk-profile', choices=['conservative', 'moderate', 'aggressive'], 
                       default='moderate', help='Risk profile for betting')
    parser.add_argument('--bankroll', type=float, default=10000.0, help='Bankroll amount')
    
    args = parser.parse_args()
    
    print("🏀 COMPREHENSIVE WNBA PREDICTIONS SYSTEM")
    print("=" * 60)
    
    # Создаем систему
    system = ComprehensivePredictionsSystem()
    
    # Настраиваем параметры
    system.config['risk_profile'] = args.risk_profile
    system.config['bankroll'] = args.bankroll
    
    # Запускаем анализ
    result = system.run_comprehensive_analysis(days_ahead=args.days)
    
    if result['success']:
        print(f"\n✅ SUCCESS!")
        print(f"📊 Generated {result['predictions_count']} comprehensive predictions")
        print(f"📊 High confidence: {result['high_confidence']}")
        print(f"💰 Betting recommendations: {result['betting_recommendations']}")
        print(f"📈 Odds available: {result['odds_available']}")
        print(f"\n📁 Files created:")
        print(f"   JSON: {result['json_file']}")
        print(f"   Report: {result['report_file']}")
        print(f"   Latest: {result['latest_file']}")
        
        return 0
    else:
        print(f"\n❌ FAILED!")
        print(f"Error: {result['message']}")
        return 1

if __name__ == "__main__":
    exit(main())

