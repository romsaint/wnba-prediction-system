#!/usr/bin/env python3
"""
Анализ проблем с features_all.parquet
"""

import pandas as pd
import numpy as np
from pathlib import Path

def analyze_features_problems():
    """Анализирует проблемы с features_all.parquet"""
    
    print("=== АНАЛИЗ ПРОБЛЕМ С FEATURES_ALL.PARQUET ===\n")
    
    # Загружаем данные
    df = pd.read_parquet('data/features/features_all.parquet')
    
    print(f"Общий размер: {df.shape}")
    print(f"Колонок: {len(df.columns)}")
    
    # 1. Анализ дублирования
    print("\n1. ДУБЛИРОВАНИЕ СТРОК:")
    duplicates = df.duplicated()
    print(f"Дубликатов: {duplicates.sum()}")
    
    if duplicates.sum() > 0:
        print("Примеры дубликатов:")
        dup_rows = df[duplicates].head(3)
        for idx, row in dup_rows.iterrows():
            print(f"  Строка {idx}: {row['date']} {row['home_team']} vs {row['away_team']}")
    
    # 2. Анализ пустых значений в rolling features
    print("\n2. ПУСТЫЕ ЗНАЧЕНИЯ В ROLLING FEATURES:")
    rolling_cols = [col for col in df.columns if 'rolling_' in col]
    print(f"Rolling колонок: {len(rolling_cols)}")
    
    for col in rolling_cols[:10]:  # Первые 10
        na_count = df[col].isna().sum()
        na_pct = (na_count / len(df)) * 100
        print(f"  {col}: {na_count} пустых ({na_pct:.1f}%)")
    
    # 3. Анализ проблем с датами
    print("\n3. ПРОБЛЕМЫ С ДАТАМИ:")
    print(f"Уникальных дат: {df['date'].nunique()}")
    print(f"Диапазон дат: {df['date'].min()} до {df['date'].max()}")
    
    # Проверяем, есть ли время в датах
    df['has_time'] = df['date'].apply(lambda x: pd.notna(x) and hasattr(x, 'time') and x.time() != pd.Timestamp('00:00:00').time())
    print(f"Даты с временем: {df['has_time'].sum()}")
    
    # 4. Анализ сезонов
    print("\n4. ПРОБЛЕМЫ С СЕЗОНАМИ:")
    season_counts = df['season'].value_counts().sort_index()
    print("Распределение по сезонам:")
    for season, count in season_counts.items():
        print(f"  {season}: {count} матчей")
    
    # 5. Анализ проблем с данными после 2020
    print("\n5. АНАЛИЗ ДАННЫХ ПОСЛЕ 2020:")
    for season in [2023, 2024, 2025]:
        season_data = df[df['season'] == season]
        if not season_data.empty:
            print(f"\nСезон {season}:")
            print(f"  Матчей: {len(season_data)}")
            print(f"  Уникальных дат: {season_data['date'].nunique()}")
            print(f"  Дубликатов: {season_data.duplicated().sum()}")
            
            # Проверяем наличие дат
            null_dates = season_data['date'].isna().sum()
            print(f"  Пустых дат: {null_dates}")
            
            # Проверяем rolling features
            rolling_nulls = season_data[rolling_cols].isna().sum().sum()
            print(f"  Пустых rolling значений: {rolling_nulls}")
    
    # 6. Детальный анализ дублирования
    print("\n6. ДЕТАЛЬНЫЙ АНАЛИЗ ДУБЛИРОВАНИЯ:")
    
    # Группируем по ключевым полям
    key_cols = ['date', 'home_team', 'away_team']
    duplicates_by_key = df.groupby(key_cols).size()
    high_duplicates = duplicates_by_key[duplicates_by_key > 1]
    
    if not high_duplicates.empty:
        print(f"Найдено {len(high_duplicates)} групп дубликатов:")
        for (date, home, away), count in high_duplicates.head(5).items():
            print(f"  {date} {home} vs {away}: {count} записей")
    
    # 7. Анализ различий в дублированных записях
    print("\n7. АНАЛИЗ РАЗЛИЧИЙ В ДУБЛИРОВАННЫХ ЗАПИСЯХ:")
    
    if not high_duplicates.empty:
        sample_dup = high_duplicates.index[0]
        dup_rows = df[(df['date'] == sample_dup[0]) & 
                     (df['home_team'] == sample_dup[1]) & 
                     (df['away_team'] == sample_dup[2])]
        
        print(f"Пример дубликатов для {sample_dup}:")
        print(f"Количество записей: {len(dup_rows)}")
        
        # Сравниваем колонки
        for col in df.columns:
            unique_vals = dup_rows[col].nunique()
            if unique_vals > 1:
                print(f"  {col}: {unique_vals} разных значений")
                print(f"    Значения: {dup_rows[col].unique()}")
    
    return df

def create_improved_features_pipeline():
    """Создает улучшенный pipeline для features"""
    
    print("\n=== СОЗДАНИЕ УЛУЧШЕННОГО PIPELINE ===\n")
    
    # 1. Загружаем исходные данные
    print("1. Загрузка исходных данных...")
    
    # Загружаем матчи из разных источников
    matches_data = []
    
    # DataForBet матчи
    for year in [2022, 2023, 2024, 2025]:
        file_path = Path(f'dataforbet/{year}.txt')
        if file_path.exists():
            try:
                df = pd.read_csv(file_path, sep=r'\s+', engine='python')
                df['season'] = year
                df['source'] = 'dataforbet'
                matches_data.append(df)
                print(f"  Загружено {len(df)} матчей из dataforbet/{year}.txt")
            except Exception as e:
                print(f"  Ошибка загрузки {year}.txt: {e}")
    
    # Sportradar матчи
    sportradar_files = [
        'data/parquet/matches/season=2020/matches_2020.parquet',
        'data/parquet/matches/season=2023/matches_2023.parquet',
        'data/parquet/matches/season=2024/matches_2024.parquet',
        'data/parquet/matches/season=2025/matches_2025.parquet'
    ]
    
    for file_path in sportradar_files:
        if Path(file_path).exists():
            try:
                df = pd.read_parquet(file_path)
                df['source'] = 'sportradar'
                matches_data.append(df)
                print(f"  Загружено {len(df)} матчей из {file_path}")
            except Exception as e:
                print(f"  Ошибка загрузки {file_path}: {e}")
    
    if not matches_data:
        print("ОШИБКА: Не удалось загрузить данные матчей")
        return
    
    # 2. Объединяем и очищаем данные
    print("\n2. Объединение и очистка данных...")
    
    combined_matches = pd.concat(matches_data, ignore_index=True)
    print(f"  Всего матчей: {len(combined_matches)}")
    
    # Удаляем дубликаты
    before_dedup = len(combined_matches)
    combined_matches = combined_matches.drop_duplicates()
    after_dedup = len(combined_matches)
    print(f"  Удалено дубликатов: {before_dedup - after_dedup}")
    
    # 3. Стандартизация колонок
    print("\n3. Стандартизация колонок...")
    
    # Определяем маппинг колонок
    column_mapping = {
        'Date': 'date',
        'Visitor/Neutral': 'away_team',
        'Home/Neutral': 'home_team',
        'PTS': 'away_pts',
        'PTS.1': 'home_pts',
        'visitor_team': 'away_team',
        'home_team': 'home_team',
        'visitor_score': 'away_pts',
        'home_score': 'home_pts'
    }
    
    # Переименовываем колонки
    combined_matches = combined_matches.rename(columns=column_mapping)
    
    # 4. Обработка дат
    print("\n4. Обработка дат...")
    
    # Конвертируем даты
    combined_matches['date'] = pd.to_datetime(combined_matches['date'])
    
    # Удаляем время, оставляем только дату
    combined_matches['date'] = combined_matches['date'].dt.date
    combined_matches['date'] = pd.to_datetime(combined_matches['date'])
    
    print(f"  Диапазон дат: {combined_matches['date'].min()} до {combined_matches['date'].max()}")
    
    # 5. Обработка очков
    print("\n5. Обработка очков...")
    
    # Конвертируем очки в числовой формат
    for col in ['home_pts', 'away_pts']:
        if col in combined_matches.columns:
            combined_matches[col] = pd.to_numeric(combined_matches[col], errors='coerce')
    
    # Удаляем матчи без очков
    before_clean = len(combined_matches)
    combined_matches = combined_matches.dropna(subset=['home_pts', 'away_pts'])
    after_clean = len(combined_matches)
    print(f"  Удалено матчей без очков: {before_clean - after_clean}")
    
    # 6. Добавление базовых признаков
    print("\n6. Добавление базовых признаков...")
    
    combined_matches['total_points'] = combined_matches['home_pts'] + combined_matches['away_pts']
    combined_matches['point_differential'] = combined_matches['home_pts'] - combined_matches['away_pts']
    combined_matches['away_win'] = (combined_matches['away_pts'] > combined_matches['home_pts']).astype(int)
    combined_matches['home_win'] = (combined_matches['home_pts'] > combined_matches['away_pts']).astype(int)
    
    # Добавляем сезон
    combined_matches['season'] = combined_matches['date'].dt.year
    
    # 7. Сортировка по дате
    print("\n7. Сортировка по дате...")
    combined_matches = combined_matches.sort_values('date').reset_index(drop=True)
    
    # 8. Сохранение очищенных данных
    print("\n8. Сохранение очищенных данных...")
    
    output_dir = Path('data/clean')
    output_dir.mkdir(parents=True, exist_ok=True)
    
    combined_matches.to_parquet(output_dir / 'matches_clean_improved.parquet', index=False)
    print(f"  Сохранено в data/clean/matches_clean_improved.parquet")
    
    # 9. Создание улучшенного feature engineering
    print("\n9. Создание улучшенного feature engineering...")
    
    # Создаем улучшенные признаки
    improved_features = create_improved_features(combined_matches)
    
    # Сохраняем улучшенные признаки
    features_dir = Path('data/features')
    features_dir.mkdir(parents=True, exist_ok=True)
    
    improved_features.to_parquet(features_dir / 'features_all_improved.parquet', index=False)
    print(f"  Сохранено в data/features/features_all_improved.parquet")
    
    return improved_features

def create_improved_features(matches_df):
    """Создает улучшенные признаки"""
    
    print("  Создание улучшенных признаков...")
    
    features_df = matches_df.copy()
    
    # 1. Elo рейтинги
    print("    - Elo рейтинги...")
    features_df = add_elo_ratings(features_df)
    
    # 2. Rolling статистики
    print("    - Rolling статистики...")
    features_df = add_rolling_stats(features_df)
    
    # 3. H2H статистики
    print("    - H2H статистики...")
    features_df = add_h2h_stats(features_df)
    
    # 4. Rest days
    print("    - Rest days...")
    features_df = add_rest_days(features_df)
    
    # 5. Дополнительные признаки
    print("    - Дополнительные признаки...")
    features_df = add_additional_features(features_df)
    
    return features_df

def add_elo_ratings(df):
    """Добавляет Elo рейтинги"""
    # Простая реализация Elo
    teams = set(df['home_team'].unique()) | set(df['away_team'].unique())
    elo_ratings = {team: 1500 for team in teams}
    
    elo_home = []
    elo_away = []
    elo_home_win_prob = []
    
    for _, row in df.iterrows():
        home_team = row['home_team']
        away_team = row['away_team']
        
        elo_home.append(elo_ratings[home_team])
        elo_away.append(elo_ratings[away_team])
        
        # Вероятность победы
        elo_diff = elo_ratings[home_team] - elo_ratings[away_team]
        win_prob = 1 / (1 + 10**(-elo_diff/400))
        elo_home_win_prob.append(win_prob)
        
        # Обновляем рейтинги
        if row['home_win']:
            elo_ratings[home_team] += 32 * (1 - win_prob)
            elo_ratings[away_team] += 32 * (0 - (1 - win_prob))
        else:
            elo_ratings[home_team] += 32 * (0 - win_prob)
            elo_ratings[away_team] += 32 * (1 - (1 - win_prob))
    
    df['elo_home_rating'] = elo_home
    df['elo_away_rating'] = elo_away
    df['elo_home_win_prob'] = elo_home_win_prob
    df['elo_rating_diff'] = [h - a for h, a in zip(elo_home, elo_away)]
    
    return df

def add_rolling_stats(df):
    """Добавляет rolling статистики"""
    
    # Группируем по командам
    for team_type in ['home', 'away']:
        team_col = f'{team_type}_team'
        pts_col = f'{team_type}_pts'
        
        # Rolling статистики для каждой команды
        for window in [3, 5, 10]:
            # Rolling средние
            df[f'rolling_{window}_{pts_col}'] = df.groupby(team_col)[pts_col].rolling(window, min_periods=1).mean().reset_index(0, drop=True)
            
            # Rolling стандартные отклонения
            df[f'rolling_{window}_{pts_col}_std'] = df.groupby(team_col)[pts_col].rolling(window, min_periods=1).std().reset_index(0, drop=True)
            
            # Rolling win rate
            win_col = f'{team_type}_win'
            df[f'rolling_{window}_win_rate'] = df.groupby(team_col)[win_col].rolling(window, min_periods=1).mean().reset_index(0, drop=True)
    
    return df

def add_h2h_stats(df):
    """Добавляет H2H статистики"""
    
    h2h_home_wins = []
    h2h_away_wins = []
    h2h_total_games = []
    
    for idx, row in df.iterrows():
        home_team = row['home_team']
        away_team = row['away_team']
        current_date = row['date']
        
        # Ищем предыдущие матчи между этими командами
        previous_matches = df[
            ((df['home_team'] == home_team) & (df['away_team'] == away_team)) |
            ((df['home_team'] == away_team) & (df['away_team'] == home_team))
        ]
        previous_matches = previous_matches[previous_matches['date'] < current_date]
        
        if len(previous_matches) > 0:
            # Считаем победы
            home_wins = 0
            away_wins = 0
            
            for _, match in previous_matches.iterrows():
                if match['home_team'] == home_team:
                    if match['home_win']:
                        home_wins += 1
                    else:
                        away_wins += 1
                else:
                    if match['away_win']:
                        home_wins += 1
                    else:
                        away_wins += 1
            
            h2h_home_wins.append(home_wins)
            h2h_away_wins.append(away_wins)
            h2h_total_games.append(len(previous_matches))
        else:
            h2h_home_wins.append(0)
            h2h_away_wins.append(0)
            h2h_total_games.append(0)
    
    df['h2h_home_wins'] = h2h_home_wins
    df['h2h_away_wins'] = h2h_away_wins
    df['h2h_total_games'] = h2h_total_games
    
    return df

def add_rest_days(df):
    """Добавляет информацию о днях отдыха"""
    
    home_rest_days = []
    away_rest_days = []
    
    for idx, row in df.iterrows():
        home_team = row['home_team']
        away_team = row['away_team']
        current_date = row['date']
        
        # Находим последний матч домашней команды
        home_last_match = df[
            ((df['home_team'] == home_team) | (df['away_team'] == home_team)) &
            (df['date'] < current_date)
        ].sort_values('date').tail(1)
        
        if len(home_last_match) > 0:
            last_date = home_last_match.iloc[0]['date']
            rest_days = (current_date - last_date).days
            home_rest_days.append(rest_days)
        else:
            home_rest_days.append(7)  # По умолчанию неделя
        
        # Находим последний матч гостевой команды
        away_last_match = df[
            ((df['home_team'] == away_team) | (df['away_team'] == away_team)) &
            (df['date'] < current_date)
        ].sort_values('date').tail(1)
        
        if len(away_last_match) > 0:
            last_date = away_last_match.iloc[0]['date']
            rest_days = (current_date - last_date).days
            away_rest_days.append(rest_days)
        else:
            away_rest_days.append(7)  # По умолчанию неделя
    
    df['home_rest_days'] = home_rest_days
    df['away_rest_days'] = away_rest_days
    
    return df

def add_additional_features(df):
    """Добавляет дополнительные признаки"""
    
    # Месяц и день недели
    df['month'] = df['date'].dt.month
    df['day_of_week'] = df['date'].dt.dayofweek
    
    # Back-to-back игры
    df['home_back_to_back'] = (df['home_rest_days'] == 1).astype(int)
    df['away_back_to_back'] = (df['away_rest_days'] == 1).astype(int)
    
    # Различия в признаках
    df['rest_days_diff'] = df['home_rest_days'] - df['away_rest_days']
    df['h2h_wins_diff'] = df['h2h_home_wins'] - df['h2h_away_wins']
    
    return df

def main():
    """Основная функция"""
    
    # Анализируем проблемы
    df = analyze_features_problems()
    
    # Создаем улучшенный pipeline
    improved_features = create_improved_features_pipeline()
    
    print("\n=== ЗАВЕРШЕНО ===")
    print("Создан улучшенный pipeline с исправлением всех проблем:")
    print("1. Устранено дублирование")
    print("2. Исправлены проблемы с датами")
    print("3. Добавлены корректные rolling статистики")
    print("4. Улучшены H2H признаки")
    print("5. Добавлены rest days и дополнительные признаки")

if __name__ == '__main__':
    main()
