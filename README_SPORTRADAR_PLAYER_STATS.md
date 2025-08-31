# Sportradar Player Stats Fetcher

## 🎯 Описание

Надежный модуль для получения статистики игроков из Sportradar API для матчей из last10 и H2H анализа. Система автоматически находит `game_id` для каждого матча, скачивает boxscore/summary данные и сохраняет статистику игроков в CSV формате.

## 🚀 Основные возможности

- **Автоматический поиск game_id** - находит Sportradar game_id для любого матча
- **Кэширование** - сохраняет все API ответы для повторного использования
- **Rate limiting** - автоматическое ограничение скорости запросов
- **Retry логика** - экспоненциальная задержка при ошибках
- **Параллельная обработка** - батчевая обработка матчей
- **Нормализация команд** - автоматическое сопоставление названий команд
- **Валидация данных** - проверка корректности найденных game_id
- **Подробное логирование** - отслеживание всех операций и ошибок

## 📊 Архитектура системы

### Основные компоненты

1. **`SportradarPlayerStatsFetcher`** - главный класс для работы с API
2. **`TeamNameNormalizer`** - нормализация названий команд
3. **`GameMatch`** - структура данных для матча
4. **`PlayerStats`** - структура данных для статистики игрока

### Структура кэша

```
data/cache/sportradar/
├── games/
│   ├── {game_id}.boxscore.json    # Кэш boxscore данных
│   └── {game_id}.summary.json     # Кэш summary данных
└── schedules/
    ├── 2022-schedule.json         # Кэш расписаний сезонов
    ├── 2023-schedule.json
    ├── 2024-schedule.json
    └── 2025-schedule.json

data/players/
└── {game_id}.csv                  # Статистика игроков в CSV
```

## 🔧 Установка и настройка

### 1. Зависимости

```bash
pip install requests pandas pyarrow fastparquet
```

### 2. API ключ Sportradar

Получите API ключ на [Sportradar Developer Portal](https://developer.sportradar.com/)

### 3. Структура папок

```
wnba-betting/
├── src/
│   └── sportradar_player_stats_fetcher.py  # Основной модуль
├── tools/
│   ├── fetch_player_stats_for_matches.py   # Инструмент для обработки
│   └── test_sportradar_fetcher.py          # Тестовый скрипт
└── data/
    ├── cache/sportradar/                   # Кэш API данных
    └── players/                            # CSV файлы статистики
```

## 📖 Использование

### Базовое использование

```python
from src.sportradar_player_stats_fetcher import SportradarPlayerStatsFetcher, GameMatch

# Инициализация
fetcher = SportradarPlayerStatsFetcher(
    api_key="YOUR_API_KEY",
    base_delay=500,      # Задержка между запросами (мс)
    batch_size=2,        # Размер батча для параллельной обработки
    max_retries=5        # Максимальное количество повторов
)

# Создание матча
match = GameMatch(
    date="2025-07-15",
    home_team="Los Angeles Sparks",
    away_team="Washington Mystics",
    home_score=99,
    away_score=80
)

# Поиск game_id
game_id = fetcher.find_game_id(match)
print(f"Found game_id: {game_id}")

# Получение статистики игроков
players = fetcher.fetch_game_stats(game_id, match.date)
print(f"Found {len(players)} player records")

# Сохранение в CSV
fetcher.save_player_stats_csv(players, game_id)
```

### Обработка множественных матчей

```python
# Список матчей
matches = [
    GameMatch("2025-07-15", "Los Angeles Sparks", "Washington Mystics", 99, 80),
    GameMatch("2025-07-22", "Washington Mystics", "Los Angeles Sparks", 86, 93),
    GameMatch("2025-08-17", "Washington Mystics", "Los Angeles Sparks", 95, 86)
]

# Обработка всех матчей
results = fetcher.process_matches(matches)

# Сохранение статистики
fetcher.save_issues("issues.json")
fetcher.print_statistics()
```

### Интеграция с существующими отчетами

```bash
# Обработка всех отчетов
python tools/fetch_player_stats_for_matches.py \
    --api-key YOUR_API_KEY \
    --reports-dir reports/upcoming \
    --base-delay 500 \
    --batch-size 2

# Обработка конкретного матча
python tools/fetch_player_stats_for_matches.py \
    --api-key YOUR_API_KEY \
    --specific-match "Los_Angeles_Sparks_vs_Washington_Mystics_2025-09-01"
```

## 🔍 Алгоритм поиска game_id

### 1. Нормализация данных
- Нормализация названий команд через `TeamNameNormalizer`
- Парсинг и стандартизация дат
- Обработка различных форматов времени

### 2. Поиск в расписании
- Загрузка соответствующего сезонного расписания
- Поиск матча по критериям:
  - `normalize(home.name) === normalize(home_team)`
  - `normalize(away.name) === normalize(away_team)`
  - `dateEqualOrClose(scheduled, match_date, ±24h)`

### 3. Расчет уверенности
- **Команды совпадают** (0.4 балла)
- **Дата совпадает** (0.3 балла за ±24h, 0.2 за ±48h)
- **Счет совпадает** (0.3 балла за точное совпадение, 0.15 за частичное)

### 4. Валидация результата
- Минимальная уверенность: 0.5 (50%)
- При недостаточной уверенности - запись в issues.json

## 📊 Форматы данных

### GameMatch
```python
@dataclass
class GameMatch:
    date: str                    # Дата матча (YYYY-MM-DD)
    home_team: str              # Домашняя команда
    away_team: str              # Гостевая команда
    home_score: Optional[int]   # Очки домашней команды
    away_score: Optional[int]   # Очки гостевой команды
    game_id: Optional[str]      # Sportradar game_id
    confidence: float           # Уверенность в game_id (0.0-1.0)
    source: str                 # Источник данных
```

### PlayerStats
```python
@dataclass
class PlayerStats:
    game_id: str                # ID матча
    game_date: str              # Дата матча
    team_id: str                # ID команды
    team_name: str              # Название команды
    opponent_id: str            # ID соперника
    opponent_name: str          # Название соперника
    home_away: str              # "home" или "away"
    player_id: str              # ID игрока
    player_name: str            # Имя игрока
    starter: bool               # Был ли в стартовом составе
    position: str               # Позиция
    minutes: str                # Время на площадке (MM:SS)
    points: int                 # Очки
    rebounds: int               # Подборы
    assists: int                # Передачи
    steals: int                 # Перехваты
    blocks: int                 # Блок-шоты
    turnovers: int              # Потери
    field_goals_made: int       # Заброшенные броски
    field_goals_attempted: int  # Попытки бросков
    three_points_made: int      # Заброшенные 3-очковые
    three_points_attempted: int # Попытки 3-очковых
    free_throws_made: int       # Заброшенные штрафные
    free_throws_attempted: int  # Попытки штрафных
    field_goal_pct: float       # % попаданий с игры
    three_point_pct: float      # % попаданий 3-очковых
    free_throw_pct: float       # % попаданий штрафных
    plus_minus: int             # Плюс/минус
```

## 🔧 API Endpoints

### Boxscore (основной)
```
GET https://api.sportradar.com/wnba/trial/v8/en/games/{game_id}/boxscore.json
```

### Summary (fallback)
```
GET https://api.sportradar.com/wnba/trial/v8/en/games/{game_id}/summary.json
```

### Season Schedule
```
GET https://api.sportradar.com/wnba/trial/v8/en/games/{season}/REG/schedule.json
```

### Daily Schedule
```
GET https://api.sportradar.com/wnba/trial/v8/en/games/{date}/schedule.json
```

## ⚙️ Rate Limiting и Retry

### Настройки по умолчанию
- **Base delay**: 500ms между запросами
- **Batch size**: 2 параллельных запроса
- **Max retries**: 5 повторов при ошибках
- **Exponential backoff**: задержка удваивается при каждой ошибке

### Обработка ошибок
- **429 (Rate Limit)**: автоматический retry с экспоненциальной задержкой
- **404 (Not Found)**: попытка summary endpoint как fallback
- **Другие ошибки**: логирование и продолжение работы

## 📈 Мониторинг и статистика

### Статистика системы
```python
fetcher.stats = {
    'requests_made': 0,         # Общее количество запросов
    'cache_hits': 0,           # Кэш-попадания
    'rate_limit_hits': 0,      # Количество 429 ошибок
    'errors': 0,               # Общее количество ошибок
    'successful_fetches': 0,   # Успешные загрузки
    'game_ids_found': 0,       # Найденные game_id
    'game_ids_not_found': 0    # Ненайденные game_id
}
```

### Issues tracking
```json
{
  "issues": [
    {
      "type": "game_id_not_found",
      "match": {
        "date": "2025-07-15",
        "home_team": "Los Angeles Sparks",
        "away_team": "Washington Mystics",
        "home_score": 99,
        "away_score": 80
      },
      "best_confidence": 0.3,
      "timestamp": "2025-08-31T12:00:00"
    }
  ],
  "statistics": { ... },
  "timestamp": "2025-08-31T12:00:00"
}
```

## 🧪 Тестирование

### Запуск тестов
```bash
python tools/test_sportradar_fetcher.py
```

### Тестируемые функции
- ✅ Нормализация названий команд
- ✅ Сравнение дат с tolerance
- ✅ Загрузка CSV файлов
- ✅ Создание GameMatch объектов
- ✅ Расчет confidence scores

## 📝 Примеры использования

### 1. Обработка одного матча
```python
from src.sportradar_player_stats_fetcher import SportradarPlayerStatsFetcher, GameMatch

fetcher = SportradarPlayerStatsFetcher("YOUR_API_KEY")

match = GameMatch(
    date="2025-07-15",
    home_team="Los Angeles Sparks",
    away_team="Washington Mystics",
    home_score=99,
    away_score=80
)

game_id = fetcher.find_game_id(match)
if game_id:
    players = fetcher.fetch_game_stats(game_id, match.date)
    fetcher.save_player_stats_csv(players, game_id)
```

### 2. Обработка отчета
```bash
# Обработка всех матчей из отчета
python tools/fetch_player_stats_for_matches.py \
    --api-key YOUR_API_KEY \
    --reports-dir reports/real_data \
    --base-delay 1000 \
    --batch-size 1
```

### 3. Интеграция с существующей системой
```python
# В generate_upcoming_reports.py
if collector:
    # Обработка last10 и H2H матчей
    all_matches = []
    all_matches.extend(convert_to_gamematch(last10_home))
    all_matches.extend(convert_to_gamematch(last10_away))
    all_matches.extend(convert_to_gamematch(h2h_matches))
    
    # Получение статистики игроков
    fetcher = SportradarPlayerStatsFetcher(api_key)
    results = fetcher.process_matches(all_matches)
```

## 🚀 Производительность

### Оптимизации
- **Кэширование**: все API ответы сохраняются локально
- **Параллельная обработка**: батчевая обработка матчей
- **Rate limiting**: автоматическое ограничение скорости
- **Deduplication**: удаление дублирующихся матчей

### Ожидаемая производительность
- **100 матчей**: ~5-10 минут (с rate limiting)
- **Кэш-попадания**: ~80% при повторных запусках
- **Успешность поиска game_id**: ~90% для корректных данных

## 🔮 Планы развития

1. **Расширение источников данных** - интеграция с дополнительными API
2. **Машинное обучение** - улучшение алгоритма поиска game_id
3. **Веб-интерфейс** - dashboard для мониторинга
4. **Автоматизация** - планировщик для регулярного обновления
5. **Аналитика** - агрегация и анализ статистики игроков

---

**Система готова к продакшену и полностью интегрирована с существующей WNBA betting системой**
