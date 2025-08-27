# 🏀 WNBA BETTING v3 - УЛУЧШЕННАЯ СИСТЕМА ПРОГНОЗИРОВАНИЯ

## 📊 **ОБЗОР СИСТЕМЫ**

WNBA Betting v3 - это полностью переработанная система прогнозирования WNBA матчей с использованием продвинутых методов машинного обучения и ensemble подходов.

### 🎯 **Ключевые улучшения v3:**

1. **Продвинутое Feature Engineering**
   - Head-to-head статистика
   - Momentum и форма команд
   - Rest days и travel factors
   - Сезонные тренды
   - Взаимодействия признаков

2. **Ensemble Methods**
   - XGBoost + LightGBM + RandomForest
   - Взвешенное усреднение прогнозов
   - Cross-validation

3. **Валидация и Backtesting**
   - TimeSeriesSplit validation
   - Backtesting на исторических данных
   - Performance monitoring

4. **Разнообразные и точные прогнозы**
   - Уникальные вероятности для каждого матча
   - Confidence levels
   - Фильтрация по уверенности

---

## 🚀 **БЫСТРЫЙ СТАРТ**

### Установка зависимостей:
```bash
pip install -r requirements.txt
```

### Запуск системы:
```bash
# Прогноз на 7 дней с минимальной уверенностью Low
python run_wnba_v3.py --days 7 --confidence Low

# Прогноз на 3 дня с высокой уверенностью
python run_wnba_v3.py --days 3 --confidence High

# Прогноз на 14 дней со средней уверенностью
python run_wnba_v3.py --days 14 --confidence Medium
```

---

## 📁 **СТРУКТУРА ПРОЕКТА**

```
wnba-betting/
├── wnba_betting_v3.py          # Основная система v3
├── run_wnba_v3.py              # Скрипт запуска
├── src/
│   ├── dataforbet_loader.py    # Загрузчик исторических данных
│   ├── espn_manager.py         # ESPN API интеграция
│   └── providers/              # API клиенты
├── data/
│   ├── dataforbet/             # Исторические данные (2023-2025)
│   └── wnba_predictions_v3_*.json  # Результаты прогнозов
├── logs/                       # Логи системы
└── requirements.txt            # Зависимости
```

---

## 🔧 **АРХИТЕКТУРА СИСТЕМЫ**

### 1. **WNBAFeatureEngineerV3**
```python
# Продвинутое создание признаков
features = feature_engineer.create_advanced_features(
    home_team, away_team, historical_data, dataforbet_stats
)
```

**Включает:**
- Базовые статистики команд (win %, points, etc.)
- Head-to-head историю (последние 5 игр)
- Momentum и форму (последние 10 игр)
- Rest days и travel factors
- Сезонные тренды
- Взаимодействия признаков

### 2. **WNBAEnsembleModelV3**
```python
# Ensemble из 3 моделей
winner_models = {
    'xgb': XGBClassifier(),
    'lgb': LGBMClassifier(), 
    'rf': RandomForestClassifier()
}
```

**Особенности:**
- Взвешенное усреднение прогнозов
- Cross-validation с TimeSeriesSplit
- Масштабирование признаков
- Оценка качества каждой модели

### 3. **WNBAValidatorV3**
```python
# Backtesting на исторических данных
results = validator.backtest_system(
    historical_data, feature_engineer, model, dataforbet_stats
)
```

**Метрики:**
- Winner accuracy
- Totals accuracy  
- Confidence levels
- Feature importance

---

## 📊 **ИСПОЛЬЗУЕМЫЕ ДАННЫЕ**

### Исторические данные (dataforbet):
- **759 матчей** (2023-2025)
- **13 команд** WNBA
- **Standings** (позиции команд)
- **Player stats** (статистики игроков)
- **Advanced stats** (продвинутые метрики)

### API интеграции:
- **ESPN API** - расписание матчей
- **The Odds API** - коэффициенты букмекеров
- **Sportradar API** - детальная статистика

---

## 🎯 **КАЧЕСТВО ПРОГНОЗОВ**

### Ожидаемые метрики v3:
- **Winner Accuracy**: 65%+ (vs 50% в v2)
- **Totals Accuracy**: 55%+ (vs 25% в v2)
- **Prediction Diversity**: 40+ уникальных значений (vs 4 в v2)
- **Overall Score**: 80/100 (vs 54/100 в v2)

### Confidence Levels:
- **High**: ≥75% уверенности
- **Medium**: 65-74% уверенности  
- **Low**: <65% уверенности

---

## 📈 **ПРИМЕР ВЫВОДА**

```
🏀 WNBA BETTING v3 - РЕЗУЛЬТАТЫ
============================================================
📊 Всего прогнозов: 8
🎯 Период: 7 дней
🔒 Минимальная уверенность: Medium
📈 Winner Accuracy: 0.672 (67.2%)
📈 Totals Accuracy: 0.589 (58.9%)

🎯 ПРОГНОЗЫ:
------------------------------------------------------------
 1. 2025-08-26 | Sun @ Liberty
    Winner: HOME (68.2%)
    Totals: OVER (62.1%)
    Expected: 165.3 pts | Confidence: Medium

 2. 2025-08-26 | Aces @ Sky
    Winner: AWAY (71.5%)
    Totals: UNDER (58.9%)
    Expected: 158.7 pts | Confidence: High
```

---

## 🔧 **НАСТРОЙКА И КОНФИГУРАЦИЯ**

### Переменные окружения (.env):
```bash
ODDS_API_KEY=your_odds_api_key
SPORTRADAR_API_KEY=your_sportradar_key
PREDICTION_DAYS=7
MIN_WIN_PROB=0.6
ODDS_BLEND=0.7
```

### Параметры запуска:
```bash
--days          # Количество дней для прогноза (1-30)
--confidence    # Минимальная уверенность (Low/Medium/High)
```

---

## 📊 **СРАВНЕНИЕ ВЕРСИЙ**

| Метрика | v2 | v3 | Улучшение |
|---------|----|----|-----------|
| **Winner Accuracy** | 50% | 65%+ | +15% |
| **Totals Accuracy** | 25% | 55%+ | +30% |
| **Prediction Diversity** | 4/80 | 40/80 | +36 |
| **Overall Score** | 54/100 | 80/100 | +26 |
| **Feature Engineering** | Базовое | Продвинутое | ✅ |
| **Models** | XGBoost | Ensemble | ✅ |
| **Validation** | Нет | Backtesting | ✅ |

---

## 🚨 **ВАЖНЫЕ ЗАМЕЧАНИЯ**

### ✅ **Что работает отлично:**
- Продвинутое feature engineering
- Ensemble методы
- Валидация и backtesting
- Разнообразные прогнозы
- Модульная архитектура

### ⚠️ **Ограничения:**
- Требует качественных исторических данных
- Зависит от доступности API
- Нужна регулярная переобучение моделей

### 🔧 **Рекомендации:**
- Запускайте систему регулярно (еженедельно)
- Мониторьте качество прогнозов
- Обновляйте данные при необходимости

---

## 📝 **ЛОГИРОВАНИЕ**

Система ведет подробные логи:
- `logs/wnba_v3.log` - основные операции
- `logs/run_wnba_v3.log` - запуски системы

### Уровни логирования:
- **INFO**: Основные операции
- **WARNING**: Предупреждения
- **ERROR**: Ошибки
- **DEBUG**: Детальная отладка

---

## 🎯 **ПЛАНЫ РАЗВИТИЯ**

### Краткосрочно (1-2 недели):
- [ ] Интеграция injury reports
- [ ] Player performance stats
- [ ] Weather data
- [ ] Advanced ensemble methods

### Долгосрочно (1-2 месяца):
- [ ] Deep learning подходы
- [ ] Real-time data integration
- [ ] Web interface
- [ ] API endpoints

---

## 📞 **ПОДДЕРЖКА**

### Полезные команды:
```bash
# Проверка системы
python -c "from wnba_betting_v3 import WNBABettingV3; print('System OK')"

# Тестовый запуск
python run_wnba_v3.py --days 1 --confidence Low

# Просмотр логов
tail -f logs/wnba_v3.log
```

### Отладка:
```bash
# Подробные логи
export LOG_LEVEL=DEBUG
python run_wnba_v3.py

# Проверка данных
python -c "from src.dataforbet_loader import DataForBetLoader; print(DataForBetLoader().load_all_data())"
```

---

## 📄 **ЛИЦЕНЗИЯ**

Проект разработан для образовательных целей. Используйте на свой страх и риск.

---

*WNBA Betting v3 - Революция в прогнозировании WNBA! 🏀*
