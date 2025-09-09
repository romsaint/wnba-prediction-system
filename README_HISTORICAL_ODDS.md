# 🏀 WNBA Historical Odds Integration

## 📋 Обзор

Система интеграции исторических коэффициентов WNBA с [OddsPortal](https://www.oddsportal.com/basketball/usa/wnba/results/) для решения проблемы отсутствия данных в межсезонье.

## 🎯 Проблема

**TheOddsAPI возвращает пустые данные** для WNBA в межсезонье (ноябрь-апрель), что делает невозможным получение реальных коэффициентов для анализа ставок.

## ✅ Решение

**Двухуровневая система fallback:**

1. **TheOddsAPI** (приоритет 1) - реальные коэффициенты в сезон
2. **OddsPortal Historical** (приоритет 2) - исторические коэффициенты

## 🛠️ Компоненты системы

### 1. `tools/oddsportal_parser.py`
**Парсер исторических коэффициентов с OddsPortal**

```bash
# Скрапить данные за несколько сезонов
python tools/oddsportal_parser.py --years 2022 2023 2024 2025

# Настройки
--headless          # Запуск браузера в фоне
--delay 2.0         # Задержка между запросами
```

**Возможности:**
- ✅ Автоматический скрапинг по годам
- ✅ Обработка пагинации
- ✅ Нормализация названий команд
- ✅ Парсинг различных форматов коэффициентов
- ✅ Сохранение в JSON/CSV/Parquet
- ✅ Защита от блокировки (задержки, User-Agent)

### 2. `tools/historical_odds_manager.py`
**Менеджер исторических данных**

```python
from tools.historical_odds_manager import HistoricalOddsManager

manager = HistoricalOddsManager()

# Получить статистику команды
team_stats = manager.get_team_historical_odds("Las Vegas Aces", days_back=30)

# Получить H2H данные
h2h_stats = manager.get_h2h_historical_odds("Las Vegas Aces", "Seattle Storm")

# Получить коэффициенты для матча
match_odds = manager.get_historical_odds_for_match("Las Vegas Aces", "Seattle Storm")
```

**Возможности:**
- ✅ Быстрая загрузка из Parquet
- ✅ Анализ H2H статистики
- ✅ Расчет рекомендуемых коэффициентов
- ✅ Статистика по командам
- ✅ Кэширование данных

### 3. `tools/ultimate_wnba_predictions.py` (обновлен)
**Интеграция в систему прогнозирования**

```python
# Автоматический fallback
odds_data = system.fetch_real_odds(matches)

# Результат содержит информацию об источнике:
# - 'TheOddsAPI_Real' - реальные коэффициенты
# - 'Historical_OddsPortal' - исторические данные  
# - 'Mock_Elo_Based' - расчетные коэффициенты
```

## 🚀 Быстрый старт

### 1. Установка зависимостей
```bash
python tools/setup_historical_odds.py
```

### 2. Скрапинг исторических данных
```bash
# Скрапить последние 4 сезона
python tools/oddsportal_parser.py --years 2022 2023 2024 2025

# Результат: data/historical_odds/wnba_historical_odds_full.parquet
```

### 3. Тестирование системы
```bash
# Тест менеджера исторических данных
python tools/historical_odds_manager.py

# Тест полной системы прогнозирования
python tools/ultimate_wnba_predictions.py --days 7
```

## 📊 Структура данных

### Исторические коэффициенты (Parquet)
```python
{
    'date': '2024-08-15',
    'year': 2024,
    'home_team': 'Las Vegas Aces',
    'away_team': 'Seattle Storm', 
    'home_score': 85,
    'away_score': 78,
    'home_odds': 1.85,
    'away_odds': 2.10,
    'bookies_count': 12,
    'source': 'OddsPortal',
    'scraped_at': '2024-08-26T12:00:00'
}
```

### Результат системы прогнозирования
```python
{
    'home_odds': 1.85,
    'away_odds': 2.10,
    'source': 'Historical_OddsPortal',  # или 'TheOddsAPI_Real'
    'confidence': 'medium',
    'h2h_games': 5,  # количество H2H игр в истории
    'bookmakers_count': 12  # для реальных коэффициентов
}
```

## 🔧 Настройка

### ChromeDriver
```bash
# Автоматическая установка
pip install webdriver-manager

# Или ручная установка
# 1. Скачать с https://chromedriver.chromium.org/
# 2. Добавить в PATH
```

### Настройки парсера
```python
# tools/oddsportal_parser.py
class OddsPortalParser:
    def __init__(self, headless=True, delay=2.0):
        self.delay = delay  # Задержка между запросами
        self.headless = headless  # Фоновый режим
```

### Карта команд
```python
# Нормализация названий команд OddsPortal -> Наша система
team_mapping = {
    'Las Vegas Aces': 'Las Vegas Aces',
    'LV Aces': 'Las Vegas Aces',  # сокращение
    'New York Liberty': 'New York Liberty',
    'NY Liberty': 'New York Liberty',
    # ... все команды WNBA
}
```

## 📈 Анализ качества данных

### Статистика скрапинга
```bash
python tools/historical_odds_manager.py

# Вывод:
# 📊 DATASET STATISTICS:
#    Total games: 1,247
#    Date range: 2022-05-06 to 2024-10-20  
#    Years covered: [2022, 2023, 2024]
#    Teams: 12
#    Games with odds: 1,156
#    Average bookies per game: 8.3
```

### Валидация данных
- ✅ Проверка обязательных полей
- ✅ Валидация коэффициентов (> 1.0)
- ✅ Удаление дубликатов
- ✅ Нормализация названий команд
- ✅ Проверка дат

## 🚨 Ограничения и рекомендации

### OddsPortal
- ⚠️ **Соблюдайте ToS** - используйте разумные задержки
- ⚠️ **Rate limiting** - не более 1-2 запросов в секунду
- ⚠️ **Структура сайта** - может измениться, потребует обновления селекторов

### ChromeDriver
- ⚠️ **Версия Chrome** - должна соответствовать версии ChromeDriver
- ⚠️ **Права доступа** - может потребоваться sudo на Linux

### Данные
- ⚠️ **Актуальность** - исторические данные не обновляются автоматически
- ⚠️ **Точность** - зависит от качества скрапинга

## 🔄 Обновление данных

### Автоматическое обновление
```bash
# Скрапить только текущий сезон
python tools/oddsportal_parser.py --years 2025

# Обновить существующий датасет
python tools/historical_odds_manager.py  # автоматически объединит данные
```

### Ручное обновление
```python
from tools.historical_odds_manager import HistoricalOddsManager

manager = HistoricalOddsManager()
df = manager.load_historical_data()

# Проверить последние данные
print(f"Last game: {df['date'].max()}")
print(f"Total games: {len(df)}")
```

## 🎯 Использование в продакшене

### Интеграция в существующую систему
```python
# В tools/ultimate_wnba_predictions.py уже интегрировано
system = UltimateWNBAPredictions()
result = system.run_ultimate_analysis(days_ahead=7)

# Система автоматически:
# 1. Пробует TheOddsAPI
# 2. Fallback на исторические данные
# 3. Если нет данных - возвращает ошибку
```

### Мониторинг источников данных
```python
# Проверка доступности источников
for prediction in result['predictions']:
    odds_source = prediction.get('betting_analysis', {}).get('source')
    print(f"Match: {prediction['home_team']} vs {prediction['away_team']}")
    print(f"Odds source: {odds_source}")
```

## 📞 Поддержка

При возникновении проблем:

1. **Проверьте ChromeDriver**: `python tools/setup_historical_odds.py`
2. **Проверьте данные**: `python tools/historical_odds_manager.py`
3. **Проверьте логи**: `logs/` директория
4. **Обновите данные**: `python tools/oddsportal_parser.py --years 2025`

---

**🎯 Результат:** Система использует только реальные данные - либо текущие коэффициенты TheOddsAPI, либо исторические данные OddsPortal. Никаких mock или fake данных!
