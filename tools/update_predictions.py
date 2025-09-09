#!/usr/bin/env python3
"""
Скрипт для обновления прогнозов на предстоящие матчи
Можно запускать по расписанию для автоматического обновления
"""

import sys
import os
from pathlib import Path
from datetime import datetime
import logging

# Добавляем пути для импорта
sys.path.append('.')
sys.path.append('tools')

from generate_simple_predictions import SimplePredictionsGenerator

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/predictions_update.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def main():
    """Основная функция обновления прогнозов"""
    logger.info("Starting predictions update")
    
    try:
        # Создаем генератор прогнозов
        generator = SimplePredictionsGenerator()
        
        # Генерируем прогнозы на следующие 7 дней
        result = generator.run(days_ahead=7)
        
        if result['success']:
            logger.info(f"✅ Successfully updated predictions")
            logger.info(f"📊 Total predictions: {result['predictions_count']}")
            logger.info(f"📊 High confidence: {result['high_confidence']}")
            logger.info(f"📊 Medium confidence: {result['medium_confidence']}")
            logger.info(f"📊 Low confidence: {result['low_confidence']}")
            logger.info(f"📁 JSON file: {result['json_file']}")
            logger.info(f"📄 Report: {result['report_file']}")
            
            # Создаем копию последнего файла прогнозов
            latest_file = Path("predictions/upcoming/latest_predictions.json")
            import shutil
            shutil.copy2(result['json_file'], latest_file)
            
            logger.info("✅ Predictions update completed successfully")
            return 0
        else:
            logger.error(f"❌ Failed to update predictions: {result['message']}")
            return 1
            
    except Exception as e:
        logger.error(f"❌ Error during predictions update: {e}")
        return 1

if __name__ == "__main__":
    exit(main())
