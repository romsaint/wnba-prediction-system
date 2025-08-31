#!/usr/bin/env python3
"""
Fix Player Files Script
Исправление файлов игроков с правильным сопоставлением команд
"""

import pandas as pd
import logging
from pathlib import Path

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def fix_player_files():
    """Исправить файлы игроков с правильным сопоставлением команд"""
    logger.info("🔧 Исправление файлов игроков...")
    
    # Загружаем расширенные данные
    enhanced_file = Path("data/all_players_stat_enhanced.csv")
    if not enhanced_file.exists():
        logger.error("❌ Файл all_players_stat_enhanced.csv не найден")
        return False
    
    players_df = pd.read_csv(enhanced_file)
    logger.info(f"📊 Загружено {len(players_df)} игроков")
    
    # Маппинг команд (аббревиатуры -> полные названия)
    team_mapping = {
        'PHO': 'Phoenix Mercury',
        'LAS': 'Los Angeles Sparks', 
        'CHI': 'Chicago Sky',
        'CON': 'Connecticut Sun',
        'DAL': 'Dallas Wings',
        'IND': 'Indiana Fever',
        'LVA': 'Las Vegas Aces',
        'MIN': 'Minnesota Lynx',
        'NYL': 'New York Liberty',
        'SEA': 'Seattle Storm',
        'WAS': 'Washington Mystics',
        'GSV': 'Golden State Valkyries',
        'ATL': 'Atlanta Dream'
    }
    
    # Добавляем полные названия команд
    players_df['Team_Full'] = players_df['Team'].map(team_mapping)
    
    # Проверяем, какие команды у нас есть
    available_teams = players_df['Team_Full'].dropna().unique()
    logger.info(f"📋 Доступные команды: {list(available_teams)}")
    
    # Обрабатываем каждый отчет
    reports_dir = Path("reports/upcoming")
    files_updated = 0
    
    for report_dir in reports_dir.iterdir():
        if not report_dir.is_dir() or report_dir.name == '_logs':
            continue
        
        logger.info(f"Обработка {report_dir.name}")
        
        # Получаем названия команд из имени директории
        dir_parts = report_dir.name.split('_vs_')
        if len(dir_parts) != 2:
            continue
        
        home_team = dir_parts[0].replace('_', ' ')
        away_team = dir_parts[1].split('_')[0:-1]  # Убираем дату
        away_team = ' '.join(away_team)
        
        logger.info(f"  Домашняя команда: {home_team}")
        logger.info(f"  Гостевая команда: {away_team}")
        
        # Находим игроков для каждой команды
        home_players = players_df[players_df['Team_Full'] == home_team]
        away_players = players_df[players_df['Team_Full'] == away_team]
        
        logger.info(f"  Игроков домашней команды: {len(home_players)}")
        logger.info(f"  Игроков гостевой команды: {len(away_players)}")
        
        # Создаем файлы игроков
        player_files = [
            ('players_last10_home.csv', home_players, home_team),
            ('players_last10_home_summary.csv', home_players, home_team),
            ('players_last10_away.csv', away_players, away_team),
            ('players_last10_away_summary.csv', away_players, away_team),
            ('players_h2h_home.csv', home_players, home_team),
            ('players_h2h_home_summary.csv', home_players, home_team),
            ('players_h2h_away.csv', away_players, away_team),
            ('players_h2h_away_summary.csv', away_players, away_team)
        ]
        
        for filename, team_players, team_name in player_files:
            file_path = report_dir / filename
            
            if 'summary' in filename:
                # Создаем сводные данные
                if len(team_players) > 0:
                    summary_data = {
                        'team': team_name,
                        'total_players': len(team_players),
                        'avg_points': team_players['ppg'].mean(),
                        'avg_assists': team_players['apg'].mean(),
                        'avg_rebounds': team_players['rpg'].mean(),
                        'avg_minutes': team_players['mpg'].mean(),
                        'avg_efficiency': team_players['efficiency'].mean(),
                        'top_scorer': team_players.loc[team_players['ppg'].idxmax(), 'Player'] if len(team_players) > 0 else 'N/A',
                        'top_assister': team_players.loc[team_players['apg'].idxmax(), 'Player'] if len(team_players) > 0 else 'N/A',
                        'top_rebounder': team_players.loc[team_players['rpg'].idxmax(), 'Player'] if len(team_players) > 0 else 'N/A',
                        'most_efficient': team_players.loc[team_players['efficiency'].idxmax(), 'Player'] if len(team_players) > 0 else 'N/A'
                    }
                    
                    summary_df = pd.DataFrame([summary_data])
                    summary_df.to_csv(file_path, index=False)
                    files_updated += 1
                    logger.info(f"    ✅ Создан {filename} с {len(team_players)} игроками")
                else:
                    # Создаем пустую сводку
                    empty_summary = pd.DataFrame([{
                        'team': team_name,
                        'total_players': 0,
                        'avg_points': 0,
                        'avg_assists': 0,
                        'avg_rebounds': 0,
                        'avg_minutes': 0,
                        'avg_efficiency': 0,
                        'top_scorer': 'N/A',
                        'top_assister': 'N/A',
                        'top_rebounder': 'N/A',
                        'most_efficient': 'N/A'
                    }])
                    empty_summary.to_csv(file_path, index=False)
                    files_updated += 1
                    logger.info(f"    ⚠️ Создан пустой {filename} (нет игроков)")
            else:
                # Создаем детальные данные игроков
                if len(team_players) > 0:
                    # Форматируем данные для CSV
                    player_data = []
                    for _, player in team_players.iterrows():
                        player_row = {
                            'game_id': 'N/A',
                            'game_date_utc': 'N/A',
                            'team_id': 'N/A',
                            'team_name': team_name,
                            'opponent_id': 'N/A',
                            'opponent_name': 'N/A',
                            'home_away': 'home' if 'home' in filename else 'away',
                            'player_id': 'N/A',
                            'player_name': player['Player'],
                            'starter': 'Yes' if player['GS'] > 0 else 'No',
                            'position': player['Pos'],
                            'MIN': player['MP'],
                            'PTS': player['PTS'],
                            'REB': player['TRB'],
                            'AST': player['AST'],
                            'STL': player['STL'],
                            'BLK': player['BLK'],
                            'TOV': player['TOV'],
                            'FGM': player['FG'],
                            'FGA': player['FGA'],
                            'TPM': player['3P'],
                            'TPA': player['3PA'],
                            'FTM': player['FT'],
                            'FTA': player['FTA'],
                            'FG_PCT': player['FG%'],
                            'TP_PCT': player['3P%'],
                            'FT_PCT': player['FT%'],
                            'PPG': player['ppg'],
                            'APG': player['apg'],
                            'RPG': player['rpg'],
                            'MPG': player['mpg'],
                            'EFFICIENCY': player['efficiency']
                        }
                        player_data.append(player_row)
                    
                    player_df = pd.DataFrame(player_data)
                    player_df.to_csv(file_path, index=False)
                    files_updated += 1
                    logger.info(f"    ✅ Создан {filename} с {len(team_players)} игроками")
                else:
                    # Создаем пустой файл с заголовками
                    empty_df = pd.DataFrame(columns=[
                        'game_id', 'game_date_utc', 'team_id', 'team_name', 'opponent_id', 'opponent_name',
                        'home_away', 'player_id', 'player_name', 'starter', 'position', 'MIN', 'PTS', 'REB',
                        'AST', 'STL', 'BLK', 'TOV', 'FGM', 'FGA', 'TPM', 'TPA', 'FTM', 'FTA', 'FG_PCT', 'TP_PCT', 'FT_PCT',
                        'PPG', 'APG', 'RPG', 'MPG', 'EFFICIENCY'
                    ])
                    empty_df.to_csv(file_path, index=False)
                    files_updated += 1
                    logger.info(f"    ⚠️ Создан пустой {filename} (нет игроков)")
        
        logger.info(f"  ✅ Обновлено {len(player_files)} файлов для {report_dir.name}")
    
    logger.info(f"✅ Всего обновлено файлов: {files_updated}")
    return True

def main():
    """Основная функция"""
    print("🔧 Fix Player Files")
    print("=" * 50)
    
    if fix_player_files():
        print("✅ Файлы игроков исправлены")
        
        # Показываем пример
        print("\n📊 Пример заполненного файла:")
        print("=" * 80)
        
        # Проверяем один из файлов
        test_file = Path("reports/upcoming/Phoenix_Mercury_vs_Indiana_Fever_2025-09-03/players_last10_home.csv")
        if test_file.exists():
            df = pd.read_csv(test_file)
            if len(df) > 0:
                print(f"Файл: {test_file}")
                print(f"Игроков: {len(df)}")
                print("Данные:")
                print(df[['player_name', 'position', 'PPG', 'APG', 'RPG', 'EFFICIENCY']].to_string(index=False))
            else:
                print(f"Файл {test_file} пустой (нет игроков для Phoenix Mercury)")
        else:
            print(f"Файл {test_file} не найден")
    else:
        print("❌ Не удалось исправить файлы игроков")

if __name__ == "__main__":
    main()
