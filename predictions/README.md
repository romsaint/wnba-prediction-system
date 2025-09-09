# WNBA Predictions

Эта папка содержит прогнозы на предстоящие матчи WNBA, сгенерированные с использованием обученных ML моделей.

## Структура

```
predictions/
├── upcoming/                    # Прогнозы на предстоящие матчи
│   ├── wnba_predictions_*.json  # JSON файлы с прогнозами
│   ├── predictions_summary_*.md # Markdown отчеты
│   └── latest_predictions.json  # Симлинк на последний файл
└── README.md                   # Этот файл
```

## Файлы

### JSON файлы прогнозов
Содержат детальную информацию о каждом прогнозе:
- `match_id`: Уникальный идентификатор матча
- `date`: Дата матча
- `home_team` / `away_team`: Команды
- `predicted_winner`: Предсказанный победитель
- `home_probability` / `away_probability`: Вероятности победы
- `confidence`: Уровень уверенности (0-1)
- `confidence_level`: Категория уверенности (High/Medium/Low)
- `method`: Метод прогнозирования
- `model_type`: Тип модели

### Markdown отчеты
Содержат удобочитаемую сводку прогнозов:
- Общая статистика
- Прогнозы по уровню уверенности
- Статистика по командам
- Детальная информация по каждому матчу

## Обновление прогнозов

### Автоматическое обновление
```bash
python tools/update_predictions.py
```

### Ручное обновление
```bash
python tools/generate_simple_predictions.py --days 7
```

## Модель

Используется обученная LightGBM модель версии v3 с калибровкой вероятностей:
- **Тип**: LightGBM (Gradient Boosting)
- **Версия**: v3_calibrated
- **Признаки**: 74 признака
- **Калибровка**: Ограничение вероятностей 0.05-0.95

### Признаки включают:
- Elo рейтинги команд
- Скользящие средние (очки за/против, процент побед)
- Head-to-head статистика
- Временные признаки (день недели, месяц, период сезона)
- Различия в характеристиках команд

## Уровни уверенности

- **High (≥70%)**: Высокая уверенность в прогнозе
- **Medium (60-69%)**: Средняя уверенность
- **Low (<60%)**: Низкая уверенность

## Примеры использования

### Чтение последних прогнозов
```python
import json
from pathlib import Path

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

## Логи

Логи обновления прогнозов сохраняются в `logs/predictions_update.log`.

## Примечания

- Прогнозы обновляются ежедневно
- Модель обучена на исторических данных WNBA
- Вероятности калиброваны для избежания экстремальных значений
- Все времена указаны в UTC
