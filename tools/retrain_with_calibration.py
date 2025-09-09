#!/usr/bin/env python3
"""
Скрипт для переобучения моделей WNBA с принудительной калибровкой вероятностей.
Решает проблему с нереалистично высокими вероятностями (98%+).
"""

import sys
import logging
from pathlib import Path
import pandas as pd

# Добавляем src в путь
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from train import WNBAModelTrainer

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def main():
    """Основная функция"""
    logger.info("🚀 Starting WNBA model retraining with calibration...")
    
    # Проверяем наличие данных
    features_path = Path('data/processed/features_all_improved.csv')
    if not features_path.exists():
        logger.error(f"Features file not found: {features_path}")
        logger.info("Please run feature engineering first")
        return 1
    
    # Загружаем данные
    logger.info("📊 Loading features data...")
    try:
        features_df = pd.read_csv(features_path)
        logger.info(f"Loaded {len(features_df)} samples with {len(features_df.columns)} features")
    except Exception as e:
        logger.error(f"Failed to load features: {e}")
        return 1
    
    # Проверяем наличие target переменной
    if 'home_win' not in features_df.columns:
        logger.error("Target variable 'home_win' not found in features")
        return 1
    
    # Создаем trainer
    config = {
        "RANDOM_SEED": 42,
        "N_TRIALS": 50,  # Уменьшаем для быстрого обучения
        "CV_FOLDS": 3
    }
    
    trainer = WNBAModelTrainer(config)
    
    # Подготавливаем данные
    logger.info("🔧 Preparing data...")
    try:
        X, y = trainer.prepare_data(features_df)
        logger.info(f"Prepared data: X={X.shape}, y={y.shape}")
        logger.info(f"Target distribution: {y.value_counts().to_dict()}")
    except Exception as e:
        logger.error(f"Failed to prepare data: {e}")
        return 1
    
    # Обучаем модели (с автоматической калибровкой)
    logger.info("🎯 Training models with calibration...")
    try:
        models = trainer.train_models(X, y)
        logger.info(f"Trained {len(models)} models")
        
        # Проверяем наличие калиброванных моделей
        calibrated_models = [name for name in models.keys() if 'calibrated' in name.lower()]
        if calibrated_models:
            logger.info(f"✅ Calibrated models created: {calibrated_models}")
        else:
            logger.warning("⚠️ No calibrated models found")
            
    except Exception as e:
        logger.error(f"Failed to train models: {e}")
        return 1
    
    # Оцениваем модели
    logger.info("📈 Evaluating models...")
    try:
        results = trainer.evaluate_models(X, y)
        logger.info("Model evaluation results:")
        for model_name, metrics in results.items():
            logger.info(f"  {model_name}: {metrics}")
    except Exception as e:
        logger.error(f"Failed to evaluate models: {e}")
        return 1
    
    # Сохраняем модели
    logger.info("💾 Saving models...")
    try:
        trainer.save_models("models")
        logger.info("Models saved successfully")
    except Exception as e:
        logger.error(f"Failed to save models: {e}")
        return 1
    
    # Проверяем сохраненные файлы
    models_dir = Path("models")
    if models_dir.exists():
        model_files = list(models_dir.glob("*.joblib"))
        logger.info(f"Saved model files: {[f.name for f in model_files]}")
        
        # Проверяем наличие калиброванных моделей
        calibrated_files = [f.name for f in model_files if 'calibrated' in f.name.lower()]
        if calibrated_files:
            logger.info(f"✅ Calibrated models saved: {calibrated_files}")
        else:
            logger.warning("⚠️ No calibrated models found in saved files")
    
    logger.info("🎉 Model retraining completed successfully!")
    logger.info("💡 The system will now use calibrated probabilities for more realistic predictions")
    
    return 0

if __name__ == "__main__":
    exit(main())
