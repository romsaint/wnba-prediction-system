#!/usr/bin/env python3
"""
Smoke test для WNBA Betting Prediction System
"""

import os
import sys
import logging
from pathlib import Path

# Добавляем src в путь
sys.path.insert(0, str(Path(__file__).parent / "src"))

def run_smoke_test():
    """Запуск smoke test"""
    print("🧪 WNBA Betting Prediction System - Smoke Test")
    print("=" * 50)
    
    tests_passed = 0
    total_tests = 0
    
    # Тест 1: Импорт модулей
    print("\n1. Testing module imports...")
    total_tests += 1
    try:
        from utils import normalize_team_name, calculate_elo_rating
        from fetch_data import WNBADataFetcher
        from features import WNBAFeatureEngineer
        print("   ✅ All modules imported successfully")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Import failed: {e}")
    
    # Тест 2: Базовые утилиты
    print("\n2. Testing basic utilities...")
    total_tests += 1
    try:
        from utils import normalize_team_name, calculate_elo_rating
        
        # Тест нормализации названий команд
        assert normalize_team_name("Los Angeles Sparks") == "LOS ANGELES SPARKS"
        
        # Тест расчета Elo
        new_rating = calculate_elo_rating(1500, 1500, 1.0, 20.0, 60.0)
        assert new_rating > 1500
        
        print("   ✅ Basic utilities working correctly")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Utilities test failed: {e}")
    
    # Тест 3: Создание объектов
    print("\n3. Testing object creation...")
    total_tests += 1
    try:
        from fetch_data import WNBADataFetcher
        from features import WNBAFeatureEngineer
        
        # Создаем fetcher
        fetcher = WNBADataFetcher(cache_dir="data/raw")
        
        # Создаем feature engineer
        engineer = WNBAFeatureEngineer()
        
        print("   ✅ Objects created successfully")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Object creation failed: {e}")
    
    # Тест 4: Проверка конфигурации
    print("\n4. Testing configuration...")
    total_tests += 1
    try:
        from utils import load_config
        
        config = load_config()
        required_keys = ['BANK', 'EDGE_THRESHOLD', 'KELLY_FRAC', 'RANDOM_SEED']
        
        for key in required_keys:
            assert key in config, f"Missing config key: {key}"
        
        print("   ✅ Configuration loaded successfully")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Configuration test failed: {e}")
    
    # Тест 5: Проверка структуры проекта
    print("\n5. Testing project structure...")
    total_tests += 1
    try:
        required_dirs = ['data', 'data/raw', 'data/processed', 'models', 'src', 'tests']
        required_files = ['requirements.txt', 'README.md', 'env.example']
        
        for dir_path in required_dirs:
            assert Path(dir_path).exists(), f"Missing directory: {dir_path}"
        
        for file_path in required_files:
            assert Path(file_path).exists(), f"Missing file: {file_path}"
        
        print("   ✅ Project structure is correct")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Project structure test failed: {e}")
    
    # Тест 6: Проверка API ключа
    print("\n6. Testing API key configuration...")
    total_tests += 1
    try:
        from utils import get_env
        
        api_key = get_env("THEODDS_API_KEY")
        if api_key:
            print("   ✅ API key found in environment")
            tests_passed += 1
        else:
            print("   ⚠️  API key not found (this is OK for testing)")
            tests_passed += 1
    except Exception as e:
        print(f"   ❌ API key test failed: {e}")
    
    # Итоги
    print("\n" + "=" * 50)
    print(f"📊 Test Results: {tests_passed}/{total_tests} tests passed")
    
    if tests_passed == total_tests:
        print("🎉 All tests passed! System is ready to use.")
        return True
    else:
        print("⚠️  Some tests failed. Please check the errors above.")
        return False

def test_data_fetching():
    """Тест сбора данных (если есть API ключ)"""
    print("\n🔍 Testing data fetching (if API key available)...")
    
    try:
        from utils import get_env
        from fetch_data import WNBADataFetcher
        
        api_key = get_env("THEODDS_API_KEY")
        if not api_key:
            print("   ⚠️  No API key found, skipping data fetch test")
            return
        
        # Создаем fetcher
        fetcher = WNBADataFetcher(cache_dir="data/raw")
        
        # Тестируем получение коэффициентов
        print("   📥 Testing odds fetching...")
        odds_df = fetcher.fetch_odds()
        
        if not odds_df.empty:
            print(f"   ✅ Successfully fetched odds for {len(odds_df)} games")
            print(f"   📊 Sample odds data:")
            print(odds_df.head(2).to_string())
        else:
            print("   ⚠️  No odds data returned (this might be normal)")
        
    except Exception as e:
        print(f"   ❌ Data fetching test failed: {e}")

if __name__ == "__main__":
    # Настраиваем логирование
    logging.basicConfig(level=logging.INFO)
    
    # Запускаем основной smoke test
    success = run_smoke_test()
    
    # Если основной тест прошел, тестируем сбор данных
    if success:
        test_data_fetching()
    
    print("\n🏁 Smoke test completed!")
    
    if not success:
        sys.exit(1)
