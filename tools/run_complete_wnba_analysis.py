#!/usr/bin/env python3
"""
ЕДИНЫЙ СКРИПТ ДЛЯ ПОЛНОГО АНАЛИЗА WNBA
Выполняет все операции:
1. Создает данные через enhanced_wnba_data_processor
2. Генерирует отчеты для upcoming матчей
3. Создает all_stat файлы с полной статистикой и odds
"""

import sys
import logging
from pathlib import Path
import time

# Добавляем src в путь
sys.path.append('src')

def run_complete_analysis():
    """Запускает полный анализ WNBA"""
    print("🚀 ЗАПУСК ПОЛНОГО АНАЛИЗА WNBA")
    print("=" * 60)
    
    # Настройка логирования
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    logger = logging.getLogger(__name__)
    
    try:
        # ШАГ 1: Создание данных через enhanced_wnba_data_processor
        print("\n📊 ШАГ 1: Создание данных через Enhanced WNBA Data Processor")
        print("-" * 50)
        
        from enhanced_wnba_data_processor import EnhancedWNBADataProcessor
        
        processor = EnhancedWNBADataProcessor()
        results = processor.process_data()
        
        print(f"✅ Данные созданы успешно!")
        print(f"   - H2H матчи: {len(results.get('h2h_matches', []))}")
        print(f"   - Последние 10 матчей: {len(results.get('last10_matches', []))}")
        print(f"   - Статистика игроков: {len(results.get('player_stats', []))}")
        
        # ШАГ 2: Генерация отчетов для upcoming матчей
        print("\n📋 ШАГ 2: Генерация отчетов для upcoming матчей")
        print("-" * 50)
        
        from generate_upcoming_reports_fixed import FixedReportGenerator
        
        report_generator = FixedReportGenerator()
        # Получаем upcoming матчи из ESPN
        upcoming_matches = report_generator.get_upcoming_matches()
        report_generator.generate_match_reports(upcoming_matches)
        
        print("✅ Отчеты для upcoming матчей созданы успешно!")
        
        # ШАГ 3: Создание all_stat файлов с полной статистикой и odds
        print("\n🎯 ШАГ 3: Создание all_stat файлов с полной статистикой и odds")
        print("-" * 50)
        
        from create_all_stat_files import AllStatFileGenerator
        
        all_stat_generator = AllStatFileGenerator()
        success = all_stat_generator.generate_all_stat_files()
        
        if success:
            print("✅ All_stat файлы созданы успешно!")
        else:
            print("⚠️ Некоторые all_stat файлы не удалось создать")
        
        # Финальная проверка
        print("\n🔍 ФИНАЛЬНАЯ ПРОВЕРКА")
        print("-" * 50)
        
        reports_dir = Path("reports/upcoming")
        if reports_dir.exists():
            match_folders = [f for f in reports_dir.iterdir() if f.is_dir()]
            print(f"📁 Найдено папок с матчами: {len(match_folders)}")
            
            for folder in match_folders:
                all_stat_file = folder / "all_stat.md"
                if all_stat_file.exists():
                    size = all_stat_file.stat().st_size
                    print(f"   ✅ {folder.name}: all_stat.md ({size} bytes)")
                else:
                    print(f"   ❌ {folder.name}: all_stat.md НЕ НАЙДЕН")
        else:
            print("❌ Папка reports/upcoming не найдена")
        
        print("\n🎉 ПОЛНЫЙ АНАЛИЗ WNBA ЗАВЕРШЕН УСПЕШНО!")
        print("=" * 60)
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Ошибка в полном анализе: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Главная функция"""
    start_time = time.time()
    
    success = run_complete_analysis()
    
    end_time = time.time()
    duration = end_time - start_time
    
    print(f"\n⏱️ Время выполнения: {duration:.2f} секунд")
    
    if success:
        print("\n✅ Все операции выполнены успешно!")
        print("📁 Проверьте папку reports/upcoming для результатов")
    else:
        print("\n❌ Произошли ошибки. Проверьте логи выше.")
    
    return success

if __name__ == "__main__":
    main()
