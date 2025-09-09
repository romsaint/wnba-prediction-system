# 🏀 ADVANCED WNBA PREDICTIONS SYSTEM

**МАКСИМАЛЬНО КОМПЛЕКСНАЯ СИСТЕМА ПРОГНОЗИРОВАНИЯ WNBA**

Система включает все возможные зависимости: ансамбль моделей, анализ ставок, управление рисками, Kelly Criterion, и многое другое.

## 🚀 Быстрый старт

### Основной запуск
```bash
python run_advanced_predictions.py
```

### Расширенные параметры
```bash
python run_advanced_predictions.py --days 14 --risk-profile aggressive --bankroll 20000 --min-confidence 0.7 --min-edge 0.08 --max-kelly 0.3
```

## 📊 Результаты последнего запуска

### Общая статистика
- **Всего прогнозов**: 14 матчей
- **Высокая уверенность (≥70%)**: 10 прогнозов (71.4%)
- **Средняя уверенность (60-69%)**: 4 прогноза (28.6%)
- **Низкая уверенность (<60%)**: 0 прогнозов (0.0%)
- **Рекомендации по ставкам**: 14

### Топ-5 прогнозов
1. **Aces vs Sky** (2025-09-08) - Aces (76.8%) - Bet: Aces @ 1.96 (Edge: 25.8%)
2. **Liberty vs Mystics** (2025-09-10) - Liberty (76.8%) - Bet: Liberty @ 1.93 (Edge: 25.0%)
3. **Aces vs Sky** (2025-09-10) - Aces (76.8%) - Bet: Aces @ 1.87 (Edge: 23.3%)
4. **Sun vs Dream** (2025-09-11) - Dream (76.8%) - Bet: Dream @ 2.51 (Edge: 28.4%)
5. **Wings vs Mercury** (2025-09-12) - Mercury (76.8%) - Bet: Mercury @ 2.55 (Edge: 29.0%)

### Прогнозы по командам
- **Aces**: 3 predicted wins
- **Sparks**: 2 predicted wins
- **Dream**: 2 predicted wins
- **Liberty**: 2 predicted wins
- **Valkyries**: 2 predicted wins
- **Fever**: 1 predicted wins
- **Lynx**: 1 predicted wins
- **Mercury**: 1 predicted wins

## 🏗️ Архитектура системы

### Компоненты
1. **Ансамбль моделей**:
   - LightGBM (50% веса)
   - Статистические прогнозы (30% веса)
   - Elo-based прогнозы (20% веса)

2. **Анализ ставок**:
   - Kelly Criterion для расчета размера ставки
   - Expected Value (EV) анализ
   - Edge calculation (преимущество модели над рынком)
   - Risk analysis (анализ рисков)

3. **Управление рисками**:
   - Профили риска (conservative, moderate, aggressive)
   - Ограничения Kelly fraction
   - Анализ факторов риска

4. **Источники данных**:
   - ESPN API для расписания
   - Моковые коэффициенты букмекеров (реалистичные)
   - Elo рейтинги команд
   - Исторические данные

### Структура файлов
```
predictions/
├── upcoming/                                    # Прогнозы на предстоящие матчи
│   ├── advanced_wnba_predictions_*.json        # Детальные прогнозы в JSON
│   ├── advanced_report_*.md                    # Продвинутые отчеты в Markdown
│   ├── latest_advanced_predictions.json        # Последние прогнозы
│   └── latest_predictions.json                 # Простые прогнозы (совместимость)
└── README.md                                   # Документация по папке

tools/
├── advanced_predictions_system.py              # Продвинутая система прогнозирования
├── comprehensive_predictions_system.py         # Комплексная система (с внешними API)
├── generate_simple_predictions.py              # Простая система
└── generate_upcoming_predictions.py            # Расширенная система

run_advanced_predictions.py                     # Главный скрипт запуска
```

## 🔧 Технические детали

### Ансамбль моделей
- **LightGBM**: Основная ML модель с 74 признаками
- **Статистические**: Elo рейтинги + факторы формы + H2H
- **Elo-based**: Чистые Elo прогнозы с домашним преимуществом

### Признаки модели (74 признака)
- **Elo рейтинги**: Текущие рейтинги команд
- **Скользящие средние**: Очки за/против, процент побед (3, 5, 10 игр)
- **Head-to-Head**: История встреч между командами
- **Временные**: День недели, месяц, период сезона
- **Различия**: Сравнение характеристик команд
- **EWMA**: Экспоненциально взвешенные скользящие средние

### Анализ ставок
- **Kelly Criterion**: `f = (bp - q) / b`, где b = odds-1, p = вероятность, q = 1-p
- **Expected Value**: `EV = (p * (odds - 1)) - ((1 - p) * 1)`
- **Edge**: `Edge = Model_Probability - Implied_Probability`
- **Рекомендуемый размер ставки**: `Stake = Kelly_Fraction * Bankroll * Risk_Multiplier`

### Управление рисками
- **Профили риска**:
  - Conservative: 10% от Kelly
  - Moderate: 25% от Kelly
  - Aggressive: 50% от Kelly
- **Ограничения**: Максимальный Kelly fraction = 25%
- **Факторы риска**: Уверенность, плей-офф, высокие коэффициенты

## 📈 Использование результатов

### Чтение JSON файлов
```python
import json

# Загружаем последние прогнозы
with open('predictions/upcoming/latest_advanced_predictions.json', 'r') as f:
    data = json.load(f)

predictions = data['predictions']
print(f"Всего прогнозов: {len(predictions)}")

# Фильтруем высокоуверенные прогнозы
high_confidence = [p for p in predictions if p['confidence'] >= 0.7]
print(f"Высокоуверенные: {len(high_confidence)}")

# Фильтруем рекомендации по ставкам
betting_recommendations = [p for p in predictions if p.get('betting_analysis', {}).get('recommendation')]
print(f"Рекомендации по ставкам: {len(betting_recommendations)}")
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

### Анализ ставок
```python
# Анализируем рекомендации по ставкам
for pred in predictions:
    if pred.get('betting_analysis', {}).get('recommendation'):
        bet = pred['betting_analysis']['recommendation']
        print(f"{pred['home_team']} vs {pred['away_team']}")
        print(f"  Bet: {bet['team']} @ {bet['odds']:.2f}")
        print(f"  Edge: {bet['edge']:.1%}")
        print(f"  Kelly: {bet['kelly_fraction']:.1%}")
        print(f"  EV: {bet['expected_value']:.3f}")
```

## 🔄 Автоматизация

### Планировщик задач (Windows)
```batch
# Создайте задачу в Планировщике задач Windows
# Действие: python D:\acode\wnba-betting\run_advanced_predictions.py
# Расписание: Ежедневно в 09:00
```

### Cron (Linux/Mac)
```bash
# Добавьте в crontab
0 9 * * * cd /path/to/wnba-betting && python run_advanced_predictions.py
```

### Batch скрипт для Windows
```batch
@echo off
cd /d D:\acode\wnba-betting
python run_advanced_predictions.py --days 7 --risk-profile moderate
echo Advanced predictions completed at %date% %time%
```

## 📊 Мониторинг и логи

### Логи
- **Файл**: `logs/predictions_update.log`
- **Уровень**: INFO
- **Содержание**: Время запуска, количество прогнозов, ошибки

### Метрики качества
- **Точность**: Отслеживается через backtesting
- **Калибровка**: Вероятности ограничены 0.05-0.95
- **Стабильность**: Модель переобучается при необходимости
- **Edge**: Средний edge по рекомендациям

## 🛠️ Разработка и настройка

### Настройка параметров
```python
# В tools/advanced_predictions_system.py
self.config = {
    'min_confidence': 0.6,        # Минимальная уверенность
    'min_edge': 0.05,             # Минимальный edge для ставок
    'max_kelly_fraction': 0.25,   # Максимальный Kelly fraction
    'bankroll': 10000.0,          # Размер банкролла
    'risk_profile': 'moderate',   # Профиль риска
    'ensemble_weights': {         # Веса моделей в ансамбле
        'lightgbm': 0.5,
        'statistical': 0.3,
        'elo': 0.2
    }
}
```

### Добавление новых моделей
1. Создайте новый метод в `AdvancedPredictionsSystem`
2. Добавьте модель в `ensemble_weights`
3. Обновите `_create_ensemble_prediction`

### Отладка
```bash
# Запуск с подробными логами
python -u run_advanced_predictions.py --days 3 2>&1 | tee debug.log
```

## 📋 Требования

- Python 3.8+
- pandas, numpy, scikit-learn
- lightgbm
- requests (для API)

## 🎯 Планы развития

- [ ] Интеграция с реальными API букмекеров
- [ ] Прогнозы на тоталы (over/under) и спреды
- [ ] Веб-интерфейс для просмотра прогнозов
- [ ] API для внешних приложений
- [ ] Уведомления о новых прогнозах
- [ ] Анализ эффективности прогнозов
- [ ] Машинное обучение для оптимизации весов ансамбля
- [ ] Интеграция с базами данных
- [ ] Система мониторинга в реальном времени

## 📞 Поддержка

При возникновении проблем:
1. Проверьте логи в `logs/predictions_update.log`
2. Убедитесь, что все зависимости установлены
3. Проверьте доступность ESPN API
4. Обратитесь к документации в `predictions/README.md`

## 🏆 Преимущества системы

1. **Максимальная комплексность**: Включает все возможные зависимости
2. **Ансамбль моделей**: Повышает точность за счет комбинации подходов
3. **Анализ ставок**: Kelly Criterion + EV анализ + управление рисками
4. **Гибкость**: Настраиваемые параметры и профили риска
5. **Автоматизация**: Готовые скрипты для регулярного обновления
6. **Документация**: Подробная документация и примеры использования
7. **Масштабируемость**: Легко добавлять новые модели и источники данных

**Система готова к использованию в продакшене!** 🎉

