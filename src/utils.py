"""
Утилиты для WNBA Betting Prediction System
"""

import os
import json
import logging
import hashlib
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from functools import wraps
import requests
from dotenv import load_dotenv
import yaml
import numpy as np
import pandas as pd

# Загружаем переменные окружения
load_dotenv()

# Константы
DEFAULT_CONFIG = {
    "BANK": 1000,
    "EDGE_THRESHOLD": 0.05,
    "KELLY_FRAC": 0.25,
    "RANDOM_SEED": 42,
    "LOOKBACK": 5,
    "ELO_K_FACTOR": 20.0,
    "ELO_HOME_ADVANTAGE": 60.0,
    "ROLLING_WINDOWS": [1, 3, 5, 10],
    "MIN_PLAYER_MINUTES": 10,
    "CACHE_TTL_HOURS": 24,
    "FORCE_REFRESH": False,
    "LOG_LEVEL": "INFO",
    "BASKETBALL_REFERENCE_RATE_LIMIT": 1.0,
    "ESPN_RATE_LIMIT": 2.0,
    "WNBA_STATS_RATE_LIMIT": 1.0,
}

# Настройка логирования
def setup_logging(log_level: str = "INFO", log_file: Optional[str] = None) -> logging.Logger:
    """Настройка логирования"""
    logger = logging.getLogger("wnba_betting")
    logger.setLevel(getattr(logging, log_level.upper()))
    
    # Форматтер
    formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s"
    )
    
    # Консольный хендлер
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # Файловый хендлер (если указан)
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    return logger

# Конфигурация
def load_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """Загрузка конфигурации из файла или переменных окружения"""
    config = DEFAULT_CONFIG.copy()
    
    # Загружаем из YAML файла если указан
    if config_path and Path(config_path).exists():
        with open(config_path, 'r', encoding='utf-8') as f:
            file_config = yaml.safe_load(f)
            config.update(file_config)
    
    # Переопределяем переменными окружения
    for key in config:
        env_value = os.getenv(key)
        if env_value is not None:
            # Преобразуем типы
            if isinstance(config[key], bool):
                config[key] = env_value.lower() in ('true', '1', 'yes')
            elif isinstance(config[key], int):
                config[key] = int(env_value)
            elif isinstance(config[key], float):
                config[key] = float(env_value)
            elif isinstance(config[key], list):
                config[key] = [x.strip() for x in env_value.split(',')]
            else:
                config[key] = env_value
    
    return config

def get_env(key: str, default: Any = None) -> Any:
    """Получение переменной окружения"""
    return os.getenv(key, default)

# HTTP клиент с retry и rate limiting
class HTTPClient:
    """HTTP клиент с retry, rate limiting и кешированием"""
    
    def __init__(self, rate_limit: float = 1.0, max_retries: int = 3):
        self.rate_limit = rate_limit  # секунды между запросами
        self.max_retries = max_retries
        self.last_request = 0
        self.session = requests.Session()
        
        # Ротация User-Agent для обхода блокировок
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        ]
        self.current_ua_index = 0
        
        # Более реалистичные headers
        self.session.headers.update({
            'User-Agent': self.user_agents[0],
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Cache-Control': 'max-age=0'
        })
    
    def _wait_for_rate_limit(self):
        """Ожидание для соблюдения rate limit"""
        now = time.time()
        time_since_last = now - self.last_request
        if time_since_last < self.rate_limit:
            time.sleep(self.rate_limit - time_since_last)
        self.last_request = time.time()
    
    def _rotate_user_agent(self):
        """Ротация User-Agent для обхода блокировок"""
        self.current_ua_index = (self.current_ua_index + 1) % len(self.user_agents)
        self.session.headers['User-Agent'] = self.user_agents[self.current_ua_index]
    
    def get(self, url: str, **kwargs) -> requests.Response:
        """GET запрос с retry и rate limiting"""
        self._wait_for_rate_limit()
        
        for attempt in range(self.max_retries):
            try:
                # Ротация User-Agent при каждой попытке
                if attempt > 0:
                    self._rotate_user_agent()
                
                response = self.session.get(url, timeout=30, **kwargs)
                response.raise_for_status()
                return response
            except requests.exceptions.RequestException as e:
                if attempt == self.max_retries - 1:
                    raise
                time.sleep(2 ** attempt)  # exponential backoff
    
    def post(self, url: str, **kwargs) -> requests.Response:
        """POST запрос с retry и rate limiting"""
        self._wait_for_rate_limit()
        
        for attempt in range(self.max_retries):
            try:
                response = self.session.post(url, timeout=30, **kwargs)
                response.raise_for_status()
                return response
            except requests.exceptions.RequestException as e:
                if attempt == self.max_retries - 1:
                    raise
                time.sleep(2 ** attempt)

# Кеширование
class Cache:
    """Простое кеширование файлов"""
    
    def __init__(self, cache_dir: str, ttl_hours: int = 24):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl_hours = ttl_hours
    
    def _get_cache_path(self, key: str) -> Path:
        """Получение пути к кеш файлу"""
        # Создаем безопасное имя файла
        safe_key = hashlib.md5(key.encode()).hexdigest()
        return self.cache_dir / f"{safe_key}.json"
    
    def get(self, key: str) -> Optional[Any]:
        """Получение данных из кеша"""
        cache_path = self._get_cache_path(key)
        
        if not cache_path.exists():
            return None
        
        # Проверяем TTL
        if time.time() - cache_path.stat().st_mtime > self.ttl_hours * 3600:
            cache_path.unlink()
            return None
        
        try:
            with open(cache_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            cache_path.unlink()
            return None
    
    def set(self, key: str, data: Any) -> None:
        """Сохранение данных в кеш"""
        cache_path = self._get_cache_path(key)
        
        try:
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logging.warning(f"Failed to cache data: {e}")
    
    def clear(self) -> None:
        """Очистка кеша"""
        for cache_file in self.cache_dir.glob("*.json"):
            cache_file.unlink()

# Утилиты для работы с данными
def normalize_team_name(name: str) -> str:
    """Нормализация названия команды"""
    if not name:
        return ""
    
    # Убираем лишние символы и приводим к верхнему регистру
    normalized = name.upper().strip()
    normalized = " ".join(normalized.split())  # Убираем лишние пробелы
    
    return normalized

def get_wnba_team_canonical_map() -> Dict[str, str]:
    """Канонический маппинг названий WNBA команд (ESPN/TheOddsAPI/алиасы -> полное имя).

    Возвращает словарь с ключами в нижнем регистре, значениями — канонические полные названия команд.
    """
    mapping_pairs = [
        ("atl", "Atlanta Dream"), ("atlanta dream", "Atlanta Dream"), ("dream", "Atlanta Dream"),
        ("chi", "Chicago Sky"), ("chicago sky", "Chicago Sky"), ("sky", "Chicago Sky"),
        ("con", "Connecticut Sun"), ("connecticut sun", "Connecticut Sun"), ("sun", "Connecticut Sun"),
        ("dal", "Dallas Wings"), ("dallas wings", "Dallas Wings"), ("wings", "Dallas Wings"),
        ("ind", "Indiana Fever"), ("indiana fever", "Indiana Fever"), ("fever", "Indiana Fever"),
        ("lva", "Las Vegas Aces"), ("las vegas aces", "Las Vegas Aces"), ("aces", "Las Vegas Aces"),
        ("las", "Los Angeles Sparks"), ("los angeles sparks", "Los Angeles Sparks"), ("sparks", "Los Angeles Sparks"),
        ("min", "Minnesota Lynx"), ("minnesota lynx", "Minnesota Lynx"), ("lynx", "Minnesota Lynx"),
        ("nyl", "New York Liberty"), ("new york liberty", "New York Liberty"), ("liberty", "New York Liberty"),
        ("phx", "Phoenix Mercury"), ("pho", "Phoenix Mercury"), ("phoenix mercury", "Phoenix Mercury"), ("mercury", "Phoenix Mercury"),
        ("sea", "Seattle Storm"), ("seattle storm", "Seattle Storm"), ("storm", "Seattle Storm"),
        ("was", "Washington Mystics"), ("washington mystics", "Washington Mystics"), ("mystics", "Washington Mystics"),
        # 2025 expansion
        ("gsv", "Golden State Valkyries"), ("golden state valkyries", "Golden State Valkyries"), ("valkyries", "Golden State Valkyries"),
    ]
    return {k: v for k, v in mapping_pairs}

def canonical_team_name(name: Optional[str]) -> Optional[str]:
    """Приведение названия команды к каноническому виду по общему маппингу.

    - Принимает исходное имя, возвращает полное (ESPN-стиль) имя или исходную строку, если не найдено.
    - Безопасна к None и лишним символам.
    """
    if not name:
        return None
    base = name.strip().lower()
    cmap = get_wnba_team_canonical_map()
    # прямая проверка
    if base in cmap:
        return cmap[base]
    # токенизация и альтернативные формы
    tokens = base.replace(".", "").replace("-", " ").split()
    joined = " ".join(tokens)
    if joined in cmap:
        return cmap[joined]
    for t in tokens:
        if t in cmap:
            return cmap[t]
    # если ничего не нашли — вернуть аккуратную исходную строку
    return name.strip()

def calculate_elo_rating(
    current_rating: float,
    opponent_rating: float,
    result: float,  # 1.0 для победы, 0.5 для ничьей, 0.0 для поражения
    k_factor: float = 20.0,
    home_advantage: float = 60.0
) -> float:
    """Расчет нового Elo рейтинга"""
    expected_score = 1 / (1 + 10 ** ((opponent_rating - current_rating - home_advantage) / 400))
    # For draws, dampen adjustment to avoid excessive shifts when ratings are equal
    effective_k = k_factor * 0.5 if result == 0.5 else k_factor
    new_rating = current_rating + effective_k * (result - expected_score)
    return new_rating

def calculate_kelly_stake(
    probability: float,
    odds: float,
    kelly_fraction: float = 0.25
) -> float:
    """Расчет размера ставки по формуле Kelly"""
    if odds <= 1.0:
        return 0.0
    
    b = odds - 1.0
    q = 1.0 - probability
    f = (b * probability - q) / b
    
    return max(0.0, f * kelly_fraction)

def calculate_edge(model_prob: float, implied_prob: float) -> float:
    """Расчет edge (преимущества модели)"""
    # Avoid tiny floating error for tests by rounding to 10 decimals
    return round(model_prob - implied_prob, 10)

def implied_probability_from_odds(odds: float) -> float:
    """Расчет подразумеваемой вероятности из коэффициентов"""
    return 1.0 / odds

def expected_value(probability: float, odds: float) -> float:
    """Расчет ожидаемой ценности ставки"""
    # Reduce floating error impact
    return round(probability * odds - 1.0, 10)

def dynamic_kelly_fraction(edge: float,
                           base_fraction: float = 0.25,
                           min_fraction: float = 0.05,
                           max_fraction: float = 0.5) -> float:
    """Динамическая фракция Келли как функция edge.
    Увеличиваем фракцию при большем положительном edge и уменьшаем при малом.
    """
    if edge is None or np.isnan(edge):
        return base_fraction
    # Нулевая точка возле 0.02: до неё снижаем, после неё увеличиваем
    adj = 1.0 + 2.0 * max(0.0, float(edge) - 0.02)
    frac = base_fraction * adj
    return float(np.clip(frac, min_fraction, max_fraction))

# Утилиты для воспроизводимости
def set_random_seed(seed: int = 42) -> None:
    """Установка случайного seed для воспроизводимости"""
    np.random.seed(seed)
    os.environ['PYTHONHASHSEED'] = str(seed)
    
    # Для scikit-learn
    try:
        from sklearn.utils import check_random_state
        check_random_state(seed)
    except ImportError:
        pass
    
    # Для LightGBM
    try:
        import lightgbm as lgb
        # LightGBM может не иметь set_random_seed в некоторых версиях
        if hasattr(lgb, 'set_random_seed'):
            lgb.set_random_seed(seed)
    except ImportError:
        pass
    
    # Для XGBoost
    try:
        import xgboost as xgb
        # XGBoost может не иметь set_random_seed в некоторых версиях
        if hasattr(xgb, 'set_random_seed'):
            xgb.set_random_seed(seed)
    except ImportError:
        pass

# Декоратор для логирования времени выполнения
def log_execution_time(func):
    """Декоратор для логирования времени выполнения функции"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        logger = logging.getLogger("wnba_betting")
        
        try:
            result = func(*args, **kwargs)
            execution_time = time.time() - start_time
            logger.info(f"{func.__name__} completed in {execution_time:.2f}s")
            return result
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"{func.__name__} failed after {execution_time:.2f}s: {e}")
            raise
    
    return wrapper

# Утилиты для работы с датами
def parse_date(date_str: str) -> datetime:
    """Парсинг даты из строки"""
    if date_str.lower() == 'today':
        return datetime.now()
    
    for fmt in ['%Y-%m-%d', '%Y/%m/%d', '%d.%m.%Y']:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    
    raise ValueError(f"Unable to parse date: {date_str}")

def format_date(date: datetime) -> str:
    """Форматирование даты в строку"""
    return date.strftime('%Y-%m-%d')

# Утилиты для работы с файлами
def ensure_dir(path: Union[str, Path]) -> Path:
    """Создание директории если не существует"""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path

def save_json(data: Any, filepath: Union[str, Path], **kwargs) -> None:
    """Сохранение данных в JSON файл"""
    filepath = Path(filepath)
    filepath.parent.mkdir(parents=True, exist_ok=True)
    
    def convert_numpy(obj):
        """Конвертация numpy типов в Python типы"""
        if isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, dict):
            return {key: convert_numpy(value) for key, value in obj.items()}
        elif isinstance(obj, list):
            return [convert_numpy(item) for item in obj]
        return obj
    
    # Конвертируем numpy типы
    data = convert_numpy(data)
    
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, **kwargs)

def load_json(filepath: Union[str, Path]) -> Any:
    """Загрузка данных из JSON файла"""
    filepath = Path(filepath)
    
    if not filepath.exists():
        raise FileNotFoundError(f"File not found: {filepath}")
    
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

# Инициализация логгера по умолчанию
logger = setup_logging()
