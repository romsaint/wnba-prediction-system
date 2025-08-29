#!/usr/bin/env python3
"""
Скрипт интеграции данных dataforbet в основную систему
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, List, Any
import json

def load_dataforbet_matches() -> pd.DataFrame:
    """Загружает все данные матчей из dataforbet"""
    matches_data = []
    
    for year in [2022, 2023, 2024, 2025]:
        file_path = Path(f'dataforbet/{year}.txt')
        if file_path.exists():
            try:
                df = pd.read_csv(file_path, sep=r'\s+', engine='python')
                df['season'] = year
                matches_data.append(df)
                print(f"Загружено {len(df)} матчей за {year}")
            except Exception as e:
                print(f"Ошибка загрузки {year}.txt: {e}")
    
    if matches_data:
        combined = pd.concat(matches_data, ignore_index=True)
        return combined
    else:
        return pd.DataFrame()

def load_dataforbet_standings() -> pd.DataFrame:
    """Загружает данные турнирных таблиц"""
    standings_data = []
    
    for year in [2022, 2023, 2024, 2025]:
        file_path = Path(f'dataforbet/{year}-standings.txt')
        if file_path.exists():
            try:
                df = pd.read_csv(file_path, sep=r'\s+', engine='python')
                df['season'] = year
                standings_data.append(df)
                print(f"Загружена таблица за {year}")
            except Exception as e:
                print(f"Ошибка загрузки {year}-standings.txt: {e}")
    
    if standings_data:
        combined = pd.concat(standings_data, ignore_index=True)
        return combined
    else:
        return pd.DataFrame()

def load_dataforbet_player_stats() -> pd.DataFrame:
    """Загружает статистику игроков"""
    player_data = []
    
    for year in [2022, 2023, 2024, 2025]:
        file_path = Path(f'dataforbet/{year}-player-per-game.txt')
        if file_path.exists():
            try:
                df = pd.read_csv(file_path, sep=r'\s+', engine='python')
                df['season'] = year
                player_data.append(df)
                print(f"Загружена статистика игроков за {year}")
            except Exception as e:
                print(f"Ошибка загрузки {year}-player-per-game.txt: {e}")
    
    if player_data:
        combined = pd.concat(player_data, ignore_index=True)
        return combined
    else:
        return pd.DataFrame()

def load_dataforbet_advanced_stats() -> pd.DataFrame:
    """Загружает продвинутую статистику игроков"""
    advanced_data = []
    
    for year in [2022, 2023, 2024, 2025]:
        file_path = Path(f'dataforbet/{year}-players-advanced.txt')
        if file_path.exists():
            try:
                df = pd.read_csv(file_path, sep=r'\s+', engine='python')
                df['season'] = year
                advanced_data.append(df)
                print(f"Загружена продвинутая статистика за {year}")
            except Exception as e:
                print(f"Ошибка загрузки {year}-players-advanced.txt: {e}")
    
    if advanced_data:
        combined = pd.concat(advanced_data, ignore_index=True)
        return combined
    else:
        return pd.DataFrame()

def integrate_with_main_system():
    """Интегрирует данные dataforbet в основную систему"""
    
    # Загружаем данные
    matches_df = load_dataforbet_matches()
    standings_df = load_dataforbet_standings()
    players_df = load_dataforbet_player_stats()
    advanced_df = load_dataforbet_advanced_stats()
    
    # Сохраняем в основной формат
    output_dir = Path('data/clean')
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Сохраняем матчи
    if not matches_df.empty:
        matches_df.to_parquet(output_dir / 'dataforbet_matches.parquet', index=False)
        print(f"Сохранено {len(matches_df)} матчей в data/clean/dataforbet_matches.parquet")
    
    # Сохраняем таблицы
    if not standings_df.empty:
        standings_df.to_parquet(output_dir / 'dataforbet_standings.parquet', index=False)
        print(f"Сохранены таблицы в data/clean/dataforbet_standings.parquet")
    
    # Сохраняем статистику игроков
    if not players_df.empty:
        players_df.to_parquet(output_dir / 'dataforbet_players.parquet', index=False)
        print(f"Сохранена статистика игроков в data/clean/dataforbet_players.parquet")
    
    # Сохраняем продвинутую статистику
    if not advanced_df.empty:
        advanced_df.to_parquet(output_dir / 'dataforbet_advanced.parquet', index=False)
        print(f"Сохранена продвинутая статистика в data/clean/dataforbet_advanced.parquet")
    
    return {
        'matches_loaded': len(matches_df) if not matches_df.empty else 0,
        'standings_loaded': len(standings_df) if not standings_df.empty else 0,
        'players_loaded': len(players_df) if not players_df.empty else 0,
        'advanced_loaded': len(advanced_df) if not advanced_df.empty else 0
    }

if __name__ == '__main__':
    result = integrate_with_main_system()
    print("\nРезультат интеграции:")
    print(json.dumps(result, indent=2, ensure_ascii=False))
