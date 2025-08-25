# 🏀 WNBA Prediction System V2

**Идеальная система прогнозирования WNBA с использованием машинного обучения и реальных данных**

## 📋 Описание

WNBA Prediction System V2 - это продвинутая система прогнозирования результатов матчей WNBA, которая:

- **Анализирует исторические данные** из файлов 2024.txt и 2025.txt
- **Создает продвинутые признаки** на основе статистики команд
- **Обучает ML модели** (XGBoost, LightGBM) для прогнозирования
- **Интегрируется с ESPN API** для получения расписания
- **Включает коэффициенты букмекеров** (The Odds API)
- **Выводит структурированные прогнозы** в JSON формате
- **Ведет полное логирование** всех операций

## 🚀 Основные возможности

### 🎯 Прогнозирование
- **Победитель матча** с вероятностью
- **Over/Under 161.5** с вероятностями
- **Ожидаемый тотал очков**
- **Уровень уверенности** в прогнозе

### 📊 Анализ данных
- **Парсинг .txt файлов** с историческими матчами
- **Статистика команд** (W/L, средние очки, домашние/выездные)
- **Скользящие признаки** (3, 5, 10 игр)
- **Анализ формы** команд

### 🤖 Машинное обучение
- **XGBoost** для прогнозирования победителя
- **LightGBM** для прогнозирования тоталов
- **Автоматическая оптимизация** гиперпараметров
- **Кросс-валидация** для оценки качества

### 🌐 API интеграция
- **ESPN API** для расписания WNBA
- **The Odds API** для коэффициентов букмекеров
- **Retry логика** и обработка ошибок
- **Кэширование** для оптимизации

## 🏗️ Архитектура системы

```
WNBA Prediction System V2
├── WNBAHistoricalDataParser     # Парсер исторических данных
├── WNBAFeatureEngineer          # Инженерия признаков
├── WNBAMLModels                 # ML модели
├── WNBAAPIManager               # API интеграция
└── WNBAPredictionSystemV2      # Основная система
```

### Компоненты

#### 1. WNBAHistoricalDataParser
- Парсит .txt файлы с данными матчей
- Обрабатывает даты, команды, очки
- Создает единый датасет

#### 2. WNBAFeatureEngineer
- Вычисляет статистику команд
- Создает скользящие признаки
- Генерирует признаки для матчей

#### 3. WNBAMLModels
- Обучает модели победителя и тоталов
- Выполняет прогнозирование
- Fallback логика при ошибках

#### 4. WNBAAPIManager
- Получает расписание из ESPN
- Загружает коэффициенты букмекеров
- Обрабатывает API ошибки

#### 5. WNBAPredictionSystemV2
- Оркестрирует весь пайплайн
- Сохраняет результаты в JSON
- Ведет логирование

## 📦 Установка

### Предварительные требования
- Python 3.8+
- pip

### Установка зависимостей

```bash
# Установка всех зависимостей
pip install -r requirements_wnba_v2.txt

# Или установка по частям
pip install xgboost lightgbm scikit-learn optuna
pip install pandas numpy requests
pip install python-dateutil pytz
```

### Проверка установки

```bash
python demo_wnba_v2.py
```

## 🎯 Использование

### Быстрый старт

```python
from wnba_prediction_system_v2 import WNBAPredictionSystemV2

# Инициализация системы
system = WNBAPredictionSystemV2()

# Запуск полного пайплайна
success = system.run_full_pipeline('20250825', '20250901')
```

### Командная строка

```bash
# Запуск основной системы
python wnba_prediction_system_v2.py

# Запуск демо-тестов
python demo_wnba_v2.py
```

### Программное использование

```python
# Создание системы
system = WNBAPredictionSystemV2()

# Загрузка и подготовка данных
features_data = system.load_and_prepare_data()

# Обучение моделей
models_success = system.train_models(features_data)

# Генерация прогнозов
predictions = system.generate_predictions('20250825', '20250901')

# Сохранение результатов
system.save_predictions(predictions)
```

## 📊 Структура данных

### Входные данные (.txt файлы)
```
Date,Visitor/Neutral,PTS,Home/Neutral,PTS,,Notes
Tue May 14 2024,Indiana Fever,71,Connecticut Sun,92,Box Score,
```

### Выходные данные (JSON)
```json
{
  "timestamp": "2025-08-24T21:19:04.999244",
  "date": "2025-08-25",
  "home_team": "Lynx",
  "away_team": "Fever",
  "predicted_winner": "Lynx",
  "winner_probability": 0.648,
  "over_under_161_5": "Under",
  "over_probability": 0.475,
  "under_probability": 0.525,
  "expected_total": 159.0,
  "bookmaker_odds": {
    "home_moneyline": 1.85,
    "away_moneyline": 1.95,
    "over_161_5": 1.90,
    "under_161_5": 1.90
  },
  "game_id": "12345",
  "confidence_level": "Medium"
}
```

## 🔧 Конфигурация

### Переменные окружения
```bash
# API ключи (опционально)
ODDS_API_KEY=your_odds_api_key
ESPN_API_KEY=your_espn_api_key

# Настройки логирования
LOG_LEVEL=INFO
LOG_FILE=logs/wnba_v2.log
```

### Настройки системы
```python
# В коде можно настроить:
- Размеры окон для скользящих признаков [3, 5, 10]
- Порог уверенности для уровней (High/Medium/Low)
- Параметры ML моделей
- Пути к файлам данных
```

## 📈 Инженерия признаков

### Базовые признаки команд
- **Общая статистика**: игры, победы, поражения, win rate
- **Очки**: средние забитые, средние пропущенные
- **Домашние/выездные**: отдельная статистика для каждого типа игр

### Скользящие признаки
- **3 игры**: краткосрочная форма
- **5 игр**: среднесрочная форма  
- **10 игр**: долгосрочная форма

### Признаки матча
- **Различия команд**: очки, защита, win rate
- **Ожидаемый тотал**: сумма средних очков команд
- **Вероятность Over/Under**: логистическая функция от ожидаемого тотала
- **Уверенность**: основана на количестве игр команд

## 🤖 ML модели

### Модель победителя (XGBoost)
- **Задача**: бинарная классификация (домашняя/выездная победа)
- **Признаки**: все числовые признаки, исключая целевые
- **Метрики**: Accuracy, AUC-ROC
- **Fallback**: простая логика на основе win rate

### Модель тоталов (LightGBM)
- **Задача**: бинарная классификация (Over/Under 161.5)
- **Признаки**: все числовые признаки, исключая целевые
- **Метрики**: Accuracy, AUC-ROC
- **Fallback**: логистическая функция от ожидаемого тотала

## 🌐 API интеграция

### ESPN API
- **Эндпоинт**: `https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard`
- **Данные**: расписание, команды, статус игр
- **Ограничения**: нет (публичный API)

### The Odds API
- **Эндпоинт**: требует API ключ
- **Данные**: коэффициенты букмекеров
- **Fallback**: демо-коэффициенты при недоступности

## 📁 Структура файлов

```
wnba-betting/
├── wnba_prediction_system_v2.py    # Основная система
├── demo_wnba_v2.py                 # Демо-скрипт
├── requirements_wnba_v2.txt        # Зависимости
├── README_WNBA_V2.md               # Документация
├── 2024.txt                        # Данные 2024 года
├── 2025.txt                        # Данные 2025 года
├── data/
│   └── wnba_predictions_v2.json   # Результаты прогнозов
└── logs/
    └── wnba_v2_*.log              # Логи системы
```

## 🧪 Тестирование

### Запуск тестов
```bash
python demo_wnba_v2.py
```

### Тестируемые компоненты
1. **Парсинг данных** - загрузка .txt файлов
2. **Инженерия признаков** - создание признаков
3. **ML модели** - обучение и прогнозирование
4. **API менеджер** - работа с внешними API
5. **Полная система** - end-to-end тестирование

## 📊 Мониторинг и логирование

### Логи
- **Файл**: `logs/wnba_v2_YYYYMMDD_HHMMSS.log`
- **Уровень**: INFO
- **Формат**: timestamp, модуль, уровень, сообщение

### Метрики
- Количество обработанных матчей
- Качество ML моделей (accuracy, AUC)
- Успешность API вызовов
- Время выполнения операций

## 🚨 Обработка ошибок

### Типы ошибок
- **Парсинг данных**: неверный формат файлов
- **ML модели**: недостаточно данных для обучения
- **API**: недоступность внешних сервисов
- **Файловая система**: проблемы с записью

### Стратегии восстановления
- **Fallback логика**: простые алгоритмы при ошибках ML
- **Retry механизм**: повторные попытки API вызовов
- **Логирование**: детальная информация об ошибках
- **Graceful degradation**: частичная функциональность

## 🔮 Расширения

### Возможные улучшения
- **Elo рейтинги** для команд
- **Временные ряды** для анализа трендов
- **Ансамблевые методы** для повышения точности
- **Real-time обновления** коэффициентов
- **Web интерфейс** для просмотра прогнозов

### Интеграции
- **Telegram бот** для уведомлений
- **Discord webhook** для результатов
- **Email рассылка** прогнозов
- **API endpoints** для внешних систем

## 📚 Примеры использования

### Создание прогнозов на неделю
```python
from datetime import datetime, timedelta

system = WNBAPredictionSystemV2()

# Прогнозы на следующую неделю
today = datetime.now()
start_date = today.strftime('%Y%m%d')
end_date = (today + timedelta(days=7)).strftime('%Y%m%d')

success = system.run_full_pipeline(start_date, end_date)
```

### Анализ конкретной команды
```python
# Получение статистики команды
feature_engineer = WNBAFeatureEngineer()
data = parser.load_all_historical_data()
team_stats = feature_engineer.calculate_team_statistics(data)

# Статистика Lynx
lynx_stats = team_stats.get('Minnesota Lynx', {})
print(f"Lynx: {lynx_stats['wins']}-{lynx_stats['losses']}")
```

### Кастомные признаки
```python
# Создание признаков для матча
features = feature_engineer.create_match_features(
    'Minnesota Lynx', 
    'Connecticut Sun', 
    historical_data
)

# Анализ признаков
for feature, value in features.items():
    print(f"{feature}: {value}")
```

## 🤝 Поддержка

### Логи
Проверьте файлы в директории `logs/` для диагностики проблем.

### Демо-скрипт
Запустите `python demo_wnba_v2.py` для тестирования всех компонентов.

### Зависимости
Убедитесь, что все библиотеки установлены: `pip install -r requirements_wnba_v2.txt`

## 📄 Лицензия

Проект разработан для образовательных и исследовательских целей.

## 🔗 Ссылки

- [WNBA Official Site](https://www.wnba.com/)
- [ESPN WNBA](https://www.espn.com/wnba/)
- [XGBoost Documentation](https://xgboost.readthedocs.io/)
- [LightGBM Documentation](https://lightgbm.readthedocs.io/)

---

**WNBA Prediction System V2** - Создавайте точные прогнозы с помощью машинного обучения! 🏀✨
