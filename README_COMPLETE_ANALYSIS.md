# 🏀 WNBA Complete Analysis System

## 🚀 Единый Скрипт для Полного Анализа

Система автоматически создает **полные отчеты** для всех предстоящих матчей WNBA с **всей статистикой** и **реальными коэффициентами**.

### 📋 Что Создается Автоматически

1. **📊 Полные данные** (H2H, last10, статистика игроков)
2. **📁 Отчеты для каждого матча** в папке `reports/upcoming/`
3. **🎯 All_stat файлы** с полной статистикой и odds от TheOddsAPI

### 🎯 Запуск Полного Анализа

```bash
# Запуск единого скрипта
python tools/run_complete_wnba_analysis.py
```

### 📁 Структура Результатов

```
reports/upcoming/
├── Connecticut_Sun_vs_Atlanta_Dream_2025-09-01/
│   ├── h2h_report.md          # Полный H2H анализ
│   ├── last10_home_team.csv   # Последние 10 матчей домашней команды
│   ├── last10_away_team.csv   # Последние 10 матчей гостевой команды
│   ├── players_h2h_home.csv   # Статистика игроков H2H (домашняя)
│   ├── players_h2h_away.csv   # Статистика игроков H2H (гостевая)
│   ├── players_last10_home.csv # Статистика игроков last10 (домашняя)
│   ├── players_last10_away.csv # Статистика игроков last10 (гостевая)
│   └── all_stat.md            # ПОЛНЫЙ ОТЧЕТ со всей статистикой и odds
├── [другие матчи...]
└── generation_summary_fixed.md # Сводка по всем созданным отчетам
```

### 🎯 Что Включено в All_stat.md

#### 📊 **Полная статистика из всех файлов**
- **h2h_report.md**: Полный анализ head-to-head (все матчи)
- **last10_*_team.csv**: Все 10 последних матчей команд
- **players_*_*.csv**: Полная статистика игроков

#### 🎯 **Реальные коэффициенты от TheOddsAPI**
- **DraftKings**: H2H, spreads, totals
- **FanDuel**: H2H, spreads, totals  
- **BetMGM**: H2H, spreads, totals
- **Bovada**: H2H, spreads, totals
- **BetRivers**: H2H, spreads, totals
- **BetOnline.ag**: H2H, spreads, totals
- **LowVig.ag**: H2H, spreads, totals
- **BetUS**: spreads, totals

### 🔧 Технические Детали

- **Источник данных**: ESPN API (3-дневное расписание)
- **Исторические данные**: Parquet файлы 2022-2025 (2016+ матчей)
- **H2H анализ**: Все доступные матчи между командами
- **Статистика игроков**: 15,290+ записей
- **Odds API**: TheOddsAPI v4 с правильным API ключом

### ✅ Результат

Каждый `all_stat.md` файл содержит:
- **Полную статистику** из всех файлов (без обрезки)
- **Красиво отформатированные коэффициенты** от всех букмекеров
- **Размер файлов**: 7-10KB (вместо 6KB с обрезанными данными)

### 🚀 Быстрый Запуск

```bash
# 1. Активируйте виртуальное окружение
venv\Scripts\activate

# 2. Запустите единый скрипт
python tools/run_complete_wnba_analysis.py

# 3. Проверьте результаты в reports/upcoming/
```

### 📊 Пример Odds в All_stat.md

```
## 🎯 BETTING ODDS

### TheOddsAPI Coefficients

**DraftKings**
  - h2h:
    * Atlanta Dream: 1.17
    * Connecticut Sun: 5.25
  - spreads:
    * Atlanta Dream: 1.93 (-10.5)
    * Connecticut Sun: 1.89 (10.5)
  - totals:
    * Over: 1.93 (159.5)
    * Under: 1.89 (159.5)

**FanDuel**
  - h2h:
    * Atlanta Dream: 1.19
    * Connecticut Sun: 4.7
  - spreads:
    * Atlanta Dream: 1.91 (-10.0)
    * Connecticut Sun: 1.91 (10.0)
  - totals:
    * Over: 1.88 (158.5)
    * Under: 1.94 (158.5)
```

---

**🎉 Теперь у вас есть профессиональная система анализа WNBA с полными отчетами и реальными коэффициентами!**
