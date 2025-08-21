"""
Тесты для модуля utils
"""

import pytest
import tempfile
import os
from pathlib import Path
import numpy as np

from src.utils import (
    normalize_team_name, calculate_elo_rating, calculate_kelly_stake,
    calculate_edge, implied_probability_from_odds, expected_value,
    set_random_seed, parse_date, format_date, ensure_dir,
    save_json, load_json, HTTPClient, Cache
)

class TestUtils:
    """Тесты для утилит"""
    
    def test_normalize_team_name(self):
        """Тест нормализации названий команд"""
        assert normalize_team_name("Los Angeles Sparks") == "LOS ANGELES SPARKS"
        assert normalize_team_name("  NEW YORK LIBERTY  ") == "NEW YORK LIBERTY"
        assert normalize_team_name("") == ""
        assert normalize_team_name(None) == ""
    
    def test_calculate_elo_rating(self):
        """Тест расчета Elo рейтинга"""
        # Тест победы домашней команды
        new_rating = calculate_elo_rating(1500, 1500, 1.0, 20.0, 60.0)
        assert new_rating > 1500  # Рейтинг должен увеличиться
        
        # Тест поражения домашней команды
        new_rating = calculate_elo_rating(1500, 1500, 0.0, 20.0, 60.0)
        assert new_rating < 1500  # Рейтинг должен уменьшиться
        
        # Тест ничьей
        new_rating = calculate_elo_rating(1500, 1500, 0.5, 20.0, 60.0)
        assert abs(new_rating - 1500) < 1  # Рейтинг должен остаться примерно тем же
    
    def test_calculate_kelly_stake(self):
        """Тест расчета размера ставки по Kelly"""
        # Тест с положительным edge
        stake = calculate_kelly_stake(0.6, 2.0, 0.25)
        assert stake > 0
        
        # Тест с отрицательным edge
        stake = calculate_kelly_stake(0.4, 2.0, 0.25)
        assert stake == 0
        
        # Тест с коэффициентом <= 1
        stake = calculate_kelly_stake(0.6, 1.0, 0.25)
        assert stake == 0
    
    def test_calculate_edge(self):
        """Тест расчета edge"""
        edge = calculate_edge(0.6, 0.5)
        assert edge == 0.1
        
        edge = calculate_edge(0.4, 0.5)
        assert edge == -0.1
    
    def test_implied_probability_from_odds(self):
        """Тест расчета подразумеваемой вероятности"""
        prob = implied_probability_from_odds(2.0)
        assert prob == 0.5
        
        prob = implied_probability_from_odds(1.5)
        assert prob == 1/1.5
    
    def test_expected_value(self):
        """Тест расчета ожидаемой ценности"""
        ev = expected_value(0.6, 2.0)
        assert ev == 0.2
        
        ev = expected_value(0.4, 2.0)
        assert ev == -0.2
    
    def test_set_random_seed(self):
        """Тест установки случайного seed"""
        set_random_seed(42)
        # Проверяем что numpy seed установлен
        assert np.random.get_state()[1][0] == 42
    
    def test_parse_date(self):
        """Тест парсинга дат"""
        from datetime import datetime
        
        # Тест различных форматов
        assert parse_date("2024-08-20").date() == datetime(2024, 8, 20).date()
        assert parse_date("2024/08/20").date() == datetime(2024, 8, 20).date()
        assert parse_date("today").date() == datetime.now().date()
        
        # Тест неверного формата
        with pytest.raises(ValueError):
            parse_date("invalid_date")
    
    def test_format_date(self):
        """Тест форматирования дат"""
        from datetime import datetime
        
        date = datetime(2024, 8, 20)
        assert format_date(date) == "2024-08-20"
    
    def test_ensure_dir(self):
        """Тест создания директории"""
        with tempfile.TemporaryDirectory() as temp_dir:
            new_dir = Path(temp_dir) / "test_subdir"
            ensure_dir(new_dir)
            assert new_dir.exists()
            assert new_dir.is_dir()
    
    def test_save_and_load_json(self):
        """Тест сохранения и загрузки JSON"""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_file = Path(temp_dir) / "test.json"
            test_data = {"key": "value", "number": 42}
            
            # Сохраняем
            save_json(test_data, test_file)
            assert test_file.exists()
            
            # Загружаем
            loaded_data = load_json(test_file)
            assert loaded_data == test_data
    
    def test_http_client(self):
        """Тест HTTP клиента"""
        client = HTTPClient(rate_limit=0.1, max_retries=1)
        
        # Тест что клиент создается
        assert client.rate_limit == 0.1
        assert client.max_retries == 1
        assert hasattr(client.session, 'headers')
    
    def test_cache(self):
        """Тест кеширования"""
        with tempfile.TemporaryDirectory() as temp_dir:
            cache = Cache(temp_dir, ttl_hours=1)
            
            # Тест сохранения и получения
            test_data = {"test": "data"}
            cache.set("test_key", test_data)
            
            retrieved_data = cache.get("test_key")
            assert retrieved_data == test_data
            
            # Тест получения несуществующего ключа
            assert cache.get("non_existent") is None

if __name__ == "__main__":
    pytest.main([__file__])
