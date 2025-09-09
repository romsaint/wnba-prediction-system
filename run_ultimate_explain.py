#!/usr/bin/env python3
"""
Скрипт запуска Ultimate WNBA Explain System
"""

import os
import sys
import subprocess
from pathlib import Path
import logging

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def main():
    """Запуск Ultimate WNBA Explain System"""
    
    logger.info("🚀 Запуск Ultimate WNBA Explain System")
    
    # Проверяем наличие необходимых файлов
    script_path = Path("tools/ultimate_explain_wnba_system.py")
    if not script_path.exists():
        logger.error(f"❌ Файл {script_path} не найден!")
        return 1
    
    # Создаем директории для логов
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    
    try:
        # Запускаем систему
        logger.info("📊 Запуск анализа...")
        
        # Используем subprocess для запуска с перехватом вывода
        result = subprocess.run([
            sys.executable, str(script_path)
        ], capture_output=True, text=True, encoding='utf-8')
        
        # Выводим результат
        if result.stdout:
            print("STDOUT:")
            print(result.stdout)
        
        if result.stderr:
            print("STDERR:")
            print(result.stderr)
        
        if result.returncode == 0:
            logger.info("✅ Ultimate WNBA Explain System завершена успешно!")
            
            # Проверяем созданные файлы
            reports_dir = Path("predictions/explain/reports")
            if reports_dir.exists():
                report_files = list(reports_dir.glob("*.json"))
                markdown_files = list(reports_dir.glob("*.md"))
                
                logger.info(f"📁 Создано JSON отчетов: {len(report_files)}")
                logger.info(f"📄 Создано Markdown отчетов: {len(markdown_files)}")
                
                if report_files:
                    latest_report = max(report_files, key=lambda x: x.stat().st_mtime)
                    logger.info(f"📋 Последний отчет: {latest_report}")
                
                if markdown_files:
                    latest_markdown = max(markdown_files, key=lambda x: x.stat().st_mtime)
                    logger.info(f"📄 Последний Markdown: {latest_markdown}")
            
            return 0
        else:
            logger.error(f"❌ Система завершилась с ошибкой (код: {result.returncode})")
            return result.returncode
            
    except Exception as e:
        logger.error(f"❌ Ошибка запуска системы: {e}")
        return 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
