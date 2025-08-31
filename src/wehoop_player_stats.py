#!/usr/bin/env python3
"""
Wehoop Player Statistics Module
Получение реальных данных игроков WNBA через wehoop R package
"""

import pandas as pd
import json
import logging
import subprocess
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class WehoopPlayerStats:
    """Класс для работы с данными игроков через wehoop"""
    
    def __init__(self, lib_loc: str = "data/R_libs"):
        self.lib_loc = lib_loc
        self.cache_dir = Path("data/cache/wehoop")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Маппинг команд
        self.team_mapping = {
            'Atlanta Dream': 'ATL',
            'Chicago Sky': 'CHI', 
            'Connecticut Sun': 'CON',
            'Dallas Wings': 'DAL',
            'Indiana Fever': 'IND',
            'Las Vegas Aces': 'LVA',
            'Los Angeles Sparks': 'LAS',
            'Minnesota Lynx': 'MIN',
            'New York Liberty': 'NYL',
            'Phoenix Mercury': 'PHO',
            'Seattle Storm': 'SEA',
            'Washington Mystics': 'WAS',
            'Golden State Valkyries': 'GSV'
        }
        
        self.reverse_team_mapping = {v: k for k, v in self.team_mapping.items()}
    
    def get_player_gamelogs(self, season: str = "2025") -> Optional[Dict]:
        """Получить данные игроков за сезон"""
        cache_file = self.cache_dir / f"gamelogs_{season}.json"
        
        # Проверяем кэш
        if cache_file.exists():
            with open(cache_file, 'r', encoding='utf-8') as f:
                logger.info(f"📋 Используем кэшированные данные игроков за сезон {season}")
                return json.load(f)
        
        # R скрипт для получения данных игроков
        r_script = f"""
        library(wehoop, lib.loc='{self.lib_loc}')
        library(jsonlite)
        
        try {{
            # Получаем данные игроков за сезон
            gamelogs <- wnba_playergamelogs(season = "{season}")
            
            # Конвертируем в JSON
            gamelogs_json <- toJSON(gamelogs, auto_unbox = TRUE, pretty = TRUE)
            cat(gamelogs_json)
        }} catch (e) {{
            cat('{{"error": "', e$message, '"}}')
        }}
        """
        
        try:
            result = subprocess.run([
                'Rscript', '-e', r_script
            ], capture_output=True, text=True, timeout=120)
            
            if result.returncode == 0 and result.stdout.strip():
                data = json.loads(result.stdout)
                
                # Сохраняем в кэш
                with open(cache_file, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                
                logger.info(f"✅ Получены данные игроков за сезон {season}")
                return data
            else:
                logger.error(f"❌ Ошибка получения данных игроков: {result.stderr}")
                return None
                
        except Exception as e:
            logger.error(f"❌ Ошибка при получении данных игроков: {e}")
            return None
    
    def get_scoreboard(self, date: str) -> Optional[Dict]:
        """Получить расписание игр на дату"""
        cache_file = self.cache_dir / f"scoreboard_{date}.json"
        
        if cache_file.exists():
            with open(cache_file, 'r', encoding='utf-8') as f:
                logger.info(f"📋 Используем кэшированное расписание на {date}")
                return json.load(f)
        
        r_script = f"""
        library(wehoop, lib.loc='{self.lib_loc}')
        library(jsonlite)
        
        try {{
            scoreboard <- wnba_scoreboardv3(date = "{date}")
            scoreboard_json <- toJSON(scoreboard, auto_unbox = TRUE, pretty = TRUE)
            cat(scoreboard_json)
        }} catch (e) {{
            cat('{{"error": "', e$message, '"}}')
        }}
        """
        
        try:
            result = subprocess.run([
                'Rscript', '-e', r_script
            ], capture_output=True, text=True, timeout=60)
            
            if result.returncode == 0 and result.stdout.strip():
                data = json.loads(result.stdout)
                
                with open(cache_file, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                
                logger.info(f"✅ Получено расписание на {date}")
                return data
            else:
                logger.error(f"❌ Ошибка получения расписания: {result.stderr}")
                return None
                
        except Exception as e:
            logger.error(f"❌ Ошибка при получении расписания: {e}")
            return None
    
    def get_boxscore(self, game_id: str) -> Optional[Dict]:
        """Получить статистику игры"""
        cache_file = self.cache_dir / f"boxscore_{game_id}.json"
        
        if cache_file.exists():
            with open(cache_file, 'r', encoding='utf-8') as f:
                logger.info(f"📋 Используем кэшированную статистику игры {game_id}")
                return json.load(f)
        
        r_script = f"""
        library(wehoop, lib.loc='{self.lib_loc}')
        library(jsonlite)
        
        try {{
            boxscore <- wnba_boxscoretraditionalv3(game_id = "{game_id}")
            boxscore_json <- toJSON(boxscore, auto_unbox = TRUE, pretty = TRUE)
            cat(boxscore_json)
        }} catch (e) {{
            cat('{{"error": "', e$message, '"}}')
        }}
        """
        
        try:
            result = subprocess.run([
                'Rscript', '-e', r_script
            ], capture_output=True, text=True, timeout=60)
            
            if result.returncode == 0 and result.stdout.strip():
                data = json.loads(result.stdout)
                
                with open(cache_file, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                
                logger.info(f"✅ Получена статистика игры {game_id}")
                return data
            else:
                logger.error(f"❌ Ошибка получения статистики игры: {result.stderr}")
                return None
                
        except Exception as e:
            logger.error(f"❌ Ошибка при получении статистики игры: {e}")
            return None
    
    def create_comprehensive_player_stats(self, output_file: str = "data/all_players_stat_wehoop.csv") -> bool:
        """Создать полную статистику игроков"""
        logger.info("🏀 Создание полной статистики игроков через wehoop...")
        
        # Получаем данные игроков
        gamelogs = self.get_player_gamelogs("2025")
        if not gamelogs or 'error' in gamelogs:
            logger.error("❌ Не удалось получить данные игроков")
            return False
        
        # Конвертируем в DataFrame
        players_data = []
        
        # Обрабатываем данные игроков
        if 'resultSets' in gamelogs:
            for result_set in gamelogs['resultSets']:
                if result_set.get('name') == 'PlayerGameLogs':
                    headers = result_set.get('headers', [])
                    row_set = result_set.get('rowSet', [])
                    
                    for row in row_set:
                        player_data = dict(zip(headers, row))
                        
                        # Создаем запись игрока
                        player_row = {
                            'Player': player_data.get('PLAYER_NAME', ''),
                            'Team': self.reverse_team_mapping.get(player_data.get('TEAM_ABBREVIATION', ''), player_data.get('TEAM_ABBREVIATION', '')),
                            'Pos': player_data.get('START_POSITION', ''),
                            'G': 1,  # Одна игра
                            'MP': player_data.get('MIN', 0),
                            'GS': 1 if player_data.get('START_POSITION') else 0,
                            'FG': player_data.get('FGM', 0),
                            'FGA': player_data.get('FGA', 0),
                            'FG%': player_data.get('FG_PCT', 0),
                            '3P': player_data.get('FG3M', 0),
                            '3PA': player_data.get('FG3A', 0),
                            '3P%': player_data.get('FG3_PCT', 0),
                            '2P': player_data.get('FGM', 0) - player_data.get('FG3M', 0),
                            '2PA': player_data.get('FGA', 0) - player_data.get('FG3A', 0),
                            '2P%': 0,  # Вычислим позже
                            'FT': player_data.get('FTM', 0),
                            'FTA': player_data.get('FTA', 0),
                            'FT%': player_data.get('FT_PCT', 0),
                            'ORB': player_data.get('OREB', 0),
                            'TRB': player_data.get('REB', 0),
                            'AST': player_data.get('AST', 0),
                            'STL': player_data.get('STL', 0),
                            'BLK': player_data.get('BLK', 0),
                            'TOV': player_data.get('TOV', 0),
                            'PF': player_data.get('PF', 0),
                            'PTS': player_data.get('PTS', 0),
                            'season': '2025',
                            'source': 'wehoop',
                            'game_id': player_data.get('GAME_ID', ''),
                            'game_date': player_data.get('GAME_DATE', '')
                        }
                        
                        # Вычисляем 2P%
                        if player_row['2PA'] > 0:
                            player_row['2P%'] = player_row['2P'] / player_row['2PA']
                        
                        players_data.append(player_row)
        
        if not players_data:
            logger.error("❌ Нет данных игроков для обработки")
            return False
        
        # Создаем DataFrame и агрегируем по игрокам
        df = pd.DataFrame(players_data)
        
        # Агрегируем статистику по игрокам
        agg_stats = df.groupby(['Player', 'Team', 'Pos']).agg({
            'G': 'count',
            'MP': 'sum',
            'GS': 'sum',
            'FG': 'sum',
            'FGA': 'sum',
            '3P': 'sum',
            '3PA': 'sum',
            '2P': 'sum',
            '2PA': 'sum',
            'FT': 'sum',
            'FTA': 'sum',
            'ORB': 'sum',
            'TRB': 'sum',
            'AST': 'sum',
            'STL': 'sum',
            'BLK': 'sum',
            'TOV': 'sum',
            'PF': 'sum',
            'PTS': 'sum'
        }).reset_index()
        
        # Вычисляем проценты
        agg_stats['FG%'] = agg_stats['FG'] / agg_stats['FGA'].replace(0, 1)
        agg_stats['3P%'] = agg_stats['3P'] / agg_stats['3PA'].replace(0, 1)
        agg_stats['2P%'] = agg_stats['2P'] / agg_stats['2PA'].replace(0, 1)
        agg_stats['FT%'] = agg_stats['FT'] / agg_stats['FTA'].replace(0, 1)
        
        # Добавляем дополнительные поля
        agg_stats['season'] = '2025'
        agg_stats['source'] = 'wehoop'
        
        # Сохраняем
        agg_stats.to_csv(output_file, index=False)
        
        logger.info(f"✅ Создана полная статистика игроков: {len(agg_stats)} игроков сохранено в {output_file}")
        
        # Показываем примеры
        print("\n📊 Примеры данных игроков:")
        print("=" * 80)
        sample_players = agg_stats.head(5)
        for _, player in sample_players.iterrows():
            print(f"  {player['Player']} ({player['Team']}) - {player['Pos']}")
            print(f"    Игры: {player['G']}, Минуты: {player['MP']:.0f}, Очки: {player['PTS']:.1f}")
            print(f"    FG: {player['FG']:.0f}/{player['FGA']:.0f} ({player['FG%']:.1%})")
            print(f"    3P: {player['3P']:.0f}/{player['3PA']:.0f} ({player['3P%']:.1%})")
            print(f"    Подборы: {player['TRB']:.1f}, Передачи: {player['AST']:.1f}")
            print()
        
        return True
    
    def populate_match_player_files(self, match_date: str, home_team: str, away_team: str, 
                                  output_dir: str) -> bool:
        """Заполнить файлы игроков для конкретного матча"""
        logger.info(f"🏀 Заполнение файлов игроков для {home_team} vs {away_team} на {match_date}")
        
        # Получаем расписание
        scoreboard = self.get_scoreboard(match_date)
        if not scoreboard or 'error' in scoreboard:
            logger.error(f"❌ Не удалось получить расписание на {match_date}")
            return False
        
        # Ищем конкретную игру
        game_id = None
        for game in scoreboard.get('games', []):
            home_abbr = self.team_mapping.get(home_team, home_team)
            away_abbr = self.team_mapping.get(away_team, away_team)
            
            if (game.get('home_team_abbreviation') == home_abbr and 
                game.get('away_team_abbreviation') == away_abbr):
                game_id = game.get('game_id')
                break
        
        if not game_id:
            logger.error(f"❌ Игра не найдена для {home_team} vs {away_team} на {match_date}")
            return False
        
        # Получаем статистику игроков для обеих команд
        home_abbr = self.team_mapping.get(home_team, home_team)
        away_abbr = self.team_mapping.get(away_team, away_team)
        
        boxscore = self.get_boxscore(game_id)
        if not boxscore or 'error' in boxscore:
            logger.error(f"❌ Не удалось получить статистику игры {game_id}")
            return False
        
        # Извлекаем данные игроков
        home_players = []
        away_players = []
        
        if 'resultSets' in boxscore:
            for result_set in boxscore['resultSets']:
                if result_set.get('name') == 'PlayerStats':
                    headers = result_set.get('headers', [])
                    row_set = result_set.get('rowSet', [])
                    
                    for row in row_set:
                        player_data = dict(zip(headers, row))
                        team_abbr = player_data.get('TEAM_ABBREVIATION', '')
                        
                        if team_abbr == home_abbr:
                            home_players.append(player_data)
                        elif team_abbr == away_abbr:
                            away_players.append(player_data)
        
        # Создаем выходную директорию
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Сохраняем файлы игроков
        files_created = []
        
        # Домашняя команда
        if home_players:
            home_df = pd.DataFrame(home_players)
            home_df.to_csv(output_path / "players_last10_home.csv", index=False)
            files_created.append("players_last10_home.csv")
        
        # Гостевая команда
        if away_players:
            away_df = pd.DataFrame(away_players)
            away_df.to_csv(output_path / "players_last10_away.csv", index=False)
            files_created.append("players_last10_away.csv")
        
        logger.info(f"✅ Создано {len(files_created)} файлов игроков: {', '.join(files_created)}")
        return True

def main():
    """Основная функция для демонстрации"""
    print("🏀 Wehoop Player Statistics Demo")
    print("=" * 50)
    
    wehoop = WehoopPlayerStats()
    
    # Создаем полную статистику игроков
    if wehoop.create_comprehensive_player_stats():
        print("✅ Полная статистика игроков создана")
    else:
        print("❌ Не удалось создать статистику игроков")
    
    # Показываем пример заполнения файлов для матча
    today = datetime.now().strftime("%Y-%m-%d")
    if wehoop.populate_match_player_files(today, "Phoenix Mercury", "Indiana Fever", 
                                        "reports/upcoming/test_match"):
        print("✅ Файлы игроков для тестового матча созданы")
    else:
        print("❌ Не удалось создать файлы игроков для тестового матча")
    
    print("\n🎉 Демонстрация завершена!")

if __name__ == "__main__":
    main()
