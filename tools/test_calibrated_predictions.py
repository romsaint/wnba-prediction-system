#!/usr/bin/env python3
"""
Тестовый скрипт для проверки калиброванных предсказаний.
Проверяет, что вероятности стали более реалистичными.
"""

import sys
import logging
from pathlib import Path
import pandas as pd
import numpy as np

# Добавляем src в путь
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from predict import WNBAPredictor

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def main():
    """Основная функция"""
    logger.info("🧪 Testing calibrated predictions...")
    
    # Проверяем наличие данных
    features_path = Path('data/processed/features_all_improved.csv')
    if not features_path.exists():
        logger.error(f"Features file not found: {features_path}")
        return 1
    
    # Загружаем данные
    logger.info("📊 Loading features data...")
    try:
        features_df = pd.read_csv(features_path)
        logger.info(f"Loaded {len(features_df)} samples with {len(features_df.columns)} features")
    except Exception as e:
        logger.error(f"Failed to load features: {e}")
        return 1
    
    # Берем только последние 10 матчей для тестирования
    test_df = features_df.tail(10).copy()
    logger.info(f"Testing on last {len(test_df)} matches")
    
    # Создаем predictor
    try:
        predictor = WNBAPredictor("models")
        logger.info("✅ Predictor initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize predictor: {e}")
        return 1
    
    # Делаем предсказания
    logger.info("🎯 Making predictions...")
    try:
        predictions = predictor.predict_games(test_df)
        logger.info(f"✅ Made predictions for {len(predictions)} games")
    except Exception as e:
        logger.error(f"Failed to make predictions: {e}")
        return 1
    
    # Анализируем результаты
    logger.info("📈 Analyzing prediction results...")
    
    if 'proba_home_win' in predictions.columns:
        probs = predictions['proba_home_win']
        
        logger.info(f"Probability statistics:")
        logger.info(f"  Min: {probs.min():.3f}")
        logger.info(f"  Max: {probs.max():.3f}")
        logger.info(f"  Mean: {probs.mean():.3f}")
        logger.info(f"  Std: {probs.std():.3f}")
        
        # Проверяем на экстремальные значения
        extreme_high = (probs > 0.95).sum()
        extreme_low = (probs < 0.05).sum()
        
        logger.info(f"  Extreme high (>0.95): {extreme_high}")
        logger.info(f"  Extreme low (<0.05): {extreme_low}")
        
        if extreme_high > 0 or extreme_low > 0:
            logger.warning("⚠️ Still have extreme probabilities - calibration may need improvement")
        else:
            logger.info("✅ Probabilities look realistic (no extreme values)")
        
        # Показываем детали по матчам
        logger.info("\n📋 Match predictions:")
        for i, (_, row) in enumerate(predictions.iterrows()):
            home_team = row.get('home_team', f'Team_{i}')
            away_team = row.get('away_team', f'Team_{i}')
            prob = row.get('proba_home_win', 0)
            model_used = row.get('model_used', 'unknown')
            
            logger.info(f"  {home_team} vs {away_team}: {prob:.3f} (using {model_used})")
    
    # Проверяем, какая модель используется
    if 'model_used' in predictions.columns:
        model_counts = predictions['model_used'].value_counts()
        logger.info(f"\n🔧 Models used:")
        for model, count in model_counts.items():
            logger.info(f"  {model}: {count}")
    
    logger.info("🎉 Testing completed!")
    return 0

if __name__ == "__main__":
    exit(main())
