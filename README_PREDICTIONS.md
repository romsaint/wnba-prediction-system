# 🏀 WNBA Predictions System

Комплексная система прогнозирования матчей WNBA с использованием машинного обучения.

## 🚀 Быстрый старт

### Генерация прогнозов
```bash
# Создать прогнозы на следующие 7 дней
python run_predictions.py --update

# Создать прогнозы на 14 дней
python run_predictions.py --days 14

# Создать прогнозы с кастомным именем файла
python run_predictions.py --output my_predictions.json
```

### Обновление прогнозов
```bash
# Автоматическое обновление (создает latest_predictions.json)
python tools/update_predictions.py
```

## 📊 Результаты

### Последние прогнозы
- **Всего прогнозов**: 14 матчей
- **Высокая уверенность (≥70%)**: 12 прогнозов
- **Средняя уверенность (60-69%)**: 2 прогноза
- **Низкая уверенность (<60%)**: 0 прогнозов

### Топ-5 прогнозов
1. **Aces vs Sky** (2025-09-08) - Aces (95.0%)
2. **Liberty vs Mystics** (2025-09-10) - Liberty (95.0%)
3. **Aces vs Sky** (2025-09-10) - Aces (95.0%)
4. **Sun vs Dream** (2025-09-11) - Dream (95.0%)
5. **Wings vs Mercury** (2025-09-12) - Mercury (95.0%)

## 🏗️ Архитектура системы

### Компоненты
- **ML Model**: LightGBM v3 с калибровкой вероятностей
- **Features**: 74 признака (Elo рейтинги, скользящие средние, H2H, временные)
- **Data Sources**: ESPN API, Sportradar API, исторические данные
- **Output**: JSON + Markdown отчеты

### Структура файлов
```
predictions/
├── upcoming/                           # Прогнозы на предстоящие матчи
│   ├── wnba_predictions_*.json        # Детальные прогнозы в JSON
│   ├── predictions_summary_*.md       # Сводные отчеты в Markdown
│   └── latest_predictions.json        # Последние прогнозы (копия)
├── README.md                          # Документация по папке
└── README_PREDICTIONS.md              # Этот файл

tools/
├── generate_simple_predictions.py     # Основной генератор прогнозов
├── update_predictions.py              # Скрипт обновления
└── generate_upcoming_predictions.py   # Расширенный генератор (с букмекерами)

run_predictions.py                     # Главный скрипт запуска
```

## 🔧 Технические детали

### Модель машинного обучения
- **Алгоритм**: LightGBM (Gradient Boosting)
- **Версия**: v3_calibrated
- **Калибровка**: Ограничение вероятностей 0.05-0.95
- **Признаки**: 74 признака
- **Обучение**: На исторических данных WNBA 2023-2025

### Признаки модели
- **Elo рейтинги**: Текущие рейтинги команд
- **Скользящие средние**: Очки за/против, процент побед (3, 5, 10 игр)
- **Head-to-Head**: История встреч между командами
- **Временные**: День недели, месяц, период сезона
- **Различия**: Сравнение характеристик команд

### Уровни уверенности
- **High (≥70%)**: Высокая уверенность в прогнозе
- **Medium (60-69%)**: Средняя уверенность
- **Low (<60%)**: Низкая уверенность

## 📈 Использование результатов

### Чтение JSON файлов
```python
import json

# Загружаем последние прогнозы
with open('predictions/upcoming/latest_predictions.json', 'r') as f:
    data = json.load(f)

predictions = data['predictions']
print(f"Всего прогнозов: {len(predictions)}")

# Фильтруем высокоуверенные прогнозы
high_confidence = [p for p in predictions if p['confidence'] >= 0.7]
print(f"Высокоуверенные: {len(high_confidence)}")
```

### Анализ по командам
```python
from collections import Counter

# Подсчитываем прогнозы побед по командам
winners = [p['predicted_winner'] for p in predictions]
team_wins = Counter(winners)
print("Прогнозы побед по командам:")
for team, wins in team_wins.most_common():
    print(f"{team}: {wins}")
```

### Фильтрация по дате
```python
from datetime import datetime

# Фильтруем прогнозы на сегодня
today = datetime.now().strftime('%Y-%m-%d')
today_predictions = [p for p in predictions if p['date'] == today]
print(f"Прогнозы на сегодня: {len(today_predictions)}")
```

## 🔄 Автоматизация

### Планировщик задач (Windows)
```batch
# Создайте задачу в Планировщике задач Windows
# Действие: python D:\acode\wnba-betting\tools\update_predictions.py
# Расписание: Ежедневно в 09:00
```

### Cron (Linux/Mac)
```bash
# Добавьте в crontab
0 9 * * * cd /path/to/wnba-betting && python tools/update_predictions.py
```

## 📊 Мониторинг

### Логи
- **Файл**: `logs/predictions_update.log`
- **Уровень**: INFO
- **Содержание**: Время запуска, количество прогнозов, ошибки

### Метрики качества
- **Точность**: Отслеживается через backtesting
- **Калибровка**: Вероятности ограничены 0.05-0.95
- **Стабильность**: Модель переобучается при необходимости

## 🛠️ Разработка

### Добавление новых признаков
1. Модифицируйте `src/features.py`
2. Переобучите модель: `python tools/retrain_with_calibration.py`
3. Обновите прогнозы: `python run_predictions.py --update`

### Отладка
```bash
# Запуск с подробными логами
python -u run_predictions.py --days 3 2>&1 | tee debug.log
```

### Тестирование
```bash
# Тест на малом количестве дней
python run_predictions.py --days 3
```

## 📋 Требования

- Python 3.8+
- pandas, numpy, scikit-learn
- lightgbm
- requests (для API)

## 🎯 Планы развития

- [ ] Интеграция с букмекерскими коэффициентами
- [ ] Прогнозы на тоталы (over/under)
- [ ] Веб-интерфейс для просмотра прогнозов
- [ ] API для внешних приложений
- [ ] Уведомления о новых прогнозах
- [ ] Анализ эффективности прогнозов

## 📞 Поддержка

При возникновении проблем:
1. Проверьте логи в `logs/predictions_update.log`
2. Убедитесь, что все зависимости установлены
3. Проверьте доступность ESPN API
4. Обратитесь к документации в `predictions/README.md`
