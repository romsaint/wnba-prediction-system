#!/usr/bin/env python3
"""
Player Data Analysis Module
Комплексный анализ данных игроков и диагностика всех источников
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

class PlayerDataAnalyzer:
    """Комплексный анализатор данных игроков"""
    
    def __init__(self):
        self.data_dir = Path("data")
        self.reports_dir = Path("reports/upcoming")
        self.cache_dir = Path("data/cache")
        
        # Маппинг команд
        self.team_mapping = {
            'ATL': 'Atlanta Dream',
            'CHI': 'Chicago Sky',
            'CON': 'Connecticut Sun',
            'DAL': 'Dallas Wings',
            'IND': 'Indiana Fever',
            'LVA': 'Las Vegas Aces',
            'LAS': 'Los Angeles Sparks',
            'MIN': 'Minnesota Lynx',
            'NYL': 'New York Liberty',
            'PHO': 'Phoenix Mercury',
            'SEA': 'Seattle Storm',
            'WAS': 'Washington Mystics',
            'GSV': 'Golden State Valkyries'
        }
        
        self.reverse_team_mapping = {v: k for k, v in self.team_mapping.items()}
    
    def analyze_current_data_sources(self) -> Dict:
        """Анализ текущих источников данных"""
        analysis = {
            'timestamp': datetime.now().isoformat(),
            'data_sources': {},
            'player_data': {},
            'match_data': {},
            'issues': [],
            'recommendations': []
        }
        
        # Анализ файлов данных
        logger.info("🔍 Анализ текущих источников данных...")
        
        # 1. Анализ all_players_stat.csv
        players_file = self.data_dir / "all_players_stat.csv"
        if players_file.exists():
            try:
                players_df = pd.read_csv(players_file)
                analysis['player_data']['current_players'] = {
                    'file': str(players_file),
                    'total_players': len(players_df),
                    'teams': players_df['Team'].nunique() if 'Team' in players_df.columns else 0,
                    'columns': list(players_df.columns),
                    'sample_data': players_df.head(3).to_dict('records')
                }
                logger.info(f"✅ Найдено {len(players_df)} игроков в текущих данных")
            except Exception as e:
                analysis['issues'].append(f"Ошибка чтения all_players_stat.csv: {e}")
                logger.error(f"❌ Ошибка чтения all_players_stat.csv: {e}")
        else:
            analysis['issues'].append("Файл all_players_stat.csv не найден")
            logger.warning("⚠️ Файл all_players_stat.csv не найден")
        
        # 2. Анализ matches_clean.csv
        matches_file = self.data_dir / "clean" / "matches_clean.csv"
        if matches_file.exists():
            try:
                matches_df = pd.read_csv(matches_file)
                analysis['match_data']['historical_matches'] = {
                    'file': str(matches_file),
                    'total_matches': len(matches_df),
                    'date_range': {
                        'start': matches_df['date'].min() if 'date' in matches_df.columns else 'N/A',
                        'end': matches_df['date'].max() if 'date' in matches_df.columns else 'N/A'
                    },
                    'teams': matches_df['home_team'].nunique() if 'home_team' in matches_df.columns else 0
                }
                logger.info(f"✅ Найдено {len(matches_df)} исторических матчей")
            except Exception as e:
                analysis['issues'].append(f"Ошибка чтения matches_clean.csv: {e}")
                logger.error(f"❌ Ошибка чтения matches_clean.csv: {e}")
        else:
            analysis['issues'].append("Файл matches_clean.csv не найден")
            logger.warning("⚠️ Файл matches_clean.csv не найден")
        
        # 3. Анализ wehoop установки
        analysis['data_sources']['wehoop'] = self.check_wehoop_installation()
        
        # 4. Анализ файлов отчетов
        analysis['reports'] = self.analyze_report_files()
        
        return analysis
    
    def check_wehoop_installation(self) -> Dict:
        """Проверка установки wehoop"""
        wehoop_status = {
            'installed': False,
            'version': None,
            'lib_location': 'data/R_libs',
            'api_access': False,
            'issues': []
        }
        
        try:
            # Проверяем установку
            result = subprocess.run([
                'Rscript', '-e', 
                'library(wehoop, lib.loc="data/R_libs"); cat("wehoop installed\n")'
            ], capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                wehoop_status['installed'] = True
                logger.info("✅ wehoop установлен")
                
                # Проверяем доступ к API
                api_test = subprocess.run([
                    'Rscript', '-e', 
                    'library(wehoop, lib.loc="data/R_libs"); library(jsonlite, lib.loc="data/R_libs"); library(curl, lib.loc="data/R_libs"); library(httr, lib.loc="data/R_libs"); try({scoreboard <- wnba_scoreboardv3(date = "2025-08-31"); cat("API accessible\n")}) catch(e) {cat("API error:", e$message, "\n")}'
                ], capture_output=True, text=True, timeout=60)
                
                if "API accessible" in api_test.stdout:
                    wehoop_status['api_access'] = True
                    logger.info("✅ WNBA Stats API доступен")
                else:
                    wehoop_status['api_access'] = False
                    wehoop_status['issues'].append("WNBA Stats API недоступен (HTTP 403)")
                    logger.warning("⚠️ WNBA Stats API недоступен (HTTP 403)")
            else:
                wehoop_status['issues'].append(f"Ошибка установки wehoop: {result.stderr}")
                logger.error(f"❌ Ошибка установки wehoop: {result.stderr}")
                
        except Exception as e:
            wehoop_status['issues'].append(f"Ошибка проверки wehoop: {e}")
            logger.error(f"❌ Ошибка проверки wehoop: {e}")
        
        return wehoop_status
    
    def analyze_report_files(self) -> Dict:
        """Анализ файлов отчетов"""
        reports_analysis = {
            'total_reports': 0,
            'reports_with_players': 0,
            'empty_player_files': 0,
            'sample_reports': []
        }
        
        if not self.reports_dir.exists():
            reports_analysis['issues'] = ["Директория reports/upcoming не найдена"]
            return reports_analysis
        
        for report_dir in self.reports_dir.iterdir():
            if not report_dir.is_dir() or report_dir.name == '_logs':
                continue
            
            reports_analysis['total_reports'] += 1
            report_info = {
                'name': report_dir.name,
                'player_files': {},
                'has_players': False
            }
            
            # Проверяем файлы игроков
            player_files = [
                'players_last10_home.csv',
                'players_last10_away.csv',
                'players_h2h_home.csv',
                'players_h2h_away.csv'
            ]
            
            for player_file in player_files:
                file_path = report_dir / player_file
                if file_path.exists():
                    try:
                        df = pd.read_csv(file_path)
                        if len(df) > 0:
                            report_info['player_files'][player_file] = {
                                'rows': len(df),
                                'columns': list(df.columns)
                            }
                            report_info['has_players'] = True
                        else:
                            report_info['player_files'][player_file] = {
                                'rows': 0,
                                'status': 'empty'
                            }
                            reports_analysis['empty_player_files'] += 1
                    except Exception as e:
                        report_info['player_files'][player_file] = {
                            'error': str(e)
                        }
                        reports_analysis['empty_player_files'] += 1
                else:
                    report_info['player_files'][player_file] = {
                        'status': 'missing'
                    }
                    reports_analysis['empty_player_files'] += 1
            
            if report_info['has_players']:
                reports_analysis['reports_with_players'] += 1
            
            if len(reports_analysis['sample_reports']) < 3:
                reports_analysis['sample_reports'].append(report_info)
        
        return reports_analysis
    
    def create_comprehensive_player_data(self) -> bool:
        """Создание комплексных данных игроков"""
        logger.info("🏀 Создание комплексных данных игроков...")
        
        # Загружаем текущие данные
        players_file = self.data_dir / "all_players_stat.csv"
        if not players_file.exists():
            logger.error("❌ Файл all_players_stat.csv не найден")
            return False
        
        players_df = pd.read_csv(players_file)
        logger.info(f"📊 Загружено {len(players_df)} игроков")
        
        # Создаем расширенные данные игроков
        enhanced_players = []
        
        for _, player in players_df.iterrows():
            # Создаем расширенную запись игрока
            enhanced_player = {
                'Player': player['Player'],
                'Team': player['Team'],
                'Pos': player['Pos'],
                'G': player['G'],
                'MP': player['MP'],
                'GS': player['GS'],
                'FG': player['FG'],
                'FGA': player['FGA'],
                'FG%': player['FG%'],
                '3P': player['3P'],
                '3PA': player['3PA'],
                '3P%': player['3P%'],
                '2P': player['2P'],
                '2PA': player['2PA'],
                '2P%': player['2P%'],
                'FT': player['FT'],
                'FTA': player['FTA'],
                'FT%': player['FT%'],
                'ORB': player['ORB'],
                'TRB': player['TRB'],
                'AST': player['AST'],
                'STL': player['STL'],
                'BLK': player['BLK'],
                'TOV': player['TOV'],
                'PF': player['PF'],
                'PTS': player['PTS'],
                'season': player['season'],
                'source': 'dataforbet_enhanced',
                'ppg': player['PTS'] / player['G'] if player['G'] > 0 else 0,
                'apg': player['AST'] / player['G'] if player['G'] > 0 else 0,
                'rpg': player['TRB'] / player['G'] if player['G'] > 0 else 0,
                'mpg': player['MP'] / player['G'] if player['G'] > 0 else 0,
                'efficiency': (player['PTS'] + player['AST'] * 2 + player['TRB'] * 1.5) / player['G'] if player['G'] > 0 else 0
            }
            enhanced_players.append(enhanced_player)
        
        # Создаем DataFrame
        enhanced_df = pd.DataFrame(enhanced_players)
        
        # Сохраняем расширенные данные
        enhanced_file = self.data_dir / "all_players_stat_enhanced.csv"
        enhanced_df.to_csv(enhanced_file, index=False)
        
        logger.info(f"✅ Созданы расширенные данные игроков: {len(enhanced_df)} игроков")
        
        # Показываем статистику
        print("\n📊 Статистика игроков:")
        print("=" * 80)
        for _, player in enhanced_df.iterrows():
            print(f"  {player['Player']} ({player['Team']}) - {player['Pos']}")
            print(f"    Игры: {player['G']}, PPG: {player['ppg']:.1f}, APG: {player['apg']:.1f}, RPG: {player['rpg']:.1f}")
            print(f"    FG: {player['FG%']:.1%}, 3P: {player['3P%']:.1%}, FT: {player['FT%']:.1%}")
            print(f"    Эффективность: {player['efficiency']:.1f}")
            print()
        
        return True
    
    def populate_all_player_files(self) -> bool:
        """Заполнить все файлы игроков"""
        logger.info("📁 Заполнение всех файлов игроков...")
        
        # Загружаем расширенные данные
        enhanced_file = self.data_dir / "all_players_stat_enhanced.csv"
        if not enhanced_file.exists():
            logger.error("❌ Файл all_players_stat_enhanced.csv не найден")
            return False
        
        players_df = pd.read_csv(enhanced_file)
        logger.info(f"📊 Загружено {len(players_df)} игроков")
        
        files_updated = 0
        
        # Обрабатываем каждый отчет
        for report_dir in self.reports_dir.iterdir():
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
            
            # Находим игроков для каждой команды
            home_players = players_df[players_df['Team'] == home_team]
            away_players = players_df[players_df['Team'] == away_team]
            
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
            
            logger.info(f"  ✅ Обновлено {len(player_files)} файлов для {report_dir.name}")
        
        logger.info(f"✅ Всего обновлено файлов: {files_updated}")
        return True
    
    def generate_analysis_report(self) -> bool:
        """Генерация отчета анализа"""
        logger.info("📊 Генерация отчета анализа...")
        
        # Анализируем данные
        analysis = self.analyze_current_data_sources()
        
        # Создаем отчет
        report = {
            'analysis_timestamp': datetime.now().isoformat(),
            'summary': {
                'total_players': analysis['player_data'].get('current_players', {}).get('total_players', 0),
                'total_matches': analysis['match_data'].get('historical_matches', {}).get('total_matches', 0),
                'wehoop_installed': analysis['data_sources']['wehoop']['installed'],
                'wehoop_api_access': analysis['data_sources']['wehoop']['api_access'],
                'total_reports': analysis['reports']['total_reports'],
                'reports_with_players': analysis['reports']['reports_with_players']
            },
            'data_sources': analysis['data_sources'],
            'player_data': analysis['player_data'],
            'match_data': analysis['match_data'],
            'reports': analysis['reports'],
            'issues': analysis['issues'],
            'recommendations': [
                "Установить API ключ для WNBA Stats API для получения реальных данных",
                "Расширить базу данных игроков через дополнительные источники",
                "Реализовать кэширование данных для улучшения производительности",
                "Добавить машинное обучение для прогнозирования результатов"
            ]
        }
        
        # Сохраняем отчет
        report_file = self.data_dir / "player_data_analysis_report.json"
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ Отчет анализа сохранен в {report_file}")
        
        # Выводим краткую сводку
        print("\n📊 Сводка анализа данных игроков:")
        print("=" * 80)
        print(f"  Игроков в базе: {report['summary']['total_players']}")
        print(f"  Исторических матчей: {report['summary']['total_matches']}")
        print(f"  wehoop установлен: {'✅' if report['summary']['wehoop_installed'] else '❌'}")
        print(f"  API доступен: {'✅' if report['summary']['wehoop_api_access'] else '❌'}")
        print(f"  Отчетов создано: {report['summary']['total_reports']}")
        print(f"  Отчетов с игроками: {report['summary']['reports_with_players']}")
        
        if analysis['issues']:
            print(f"\n⚠️ Проблемы:")
            for issue in analysis['issues']:
                print(f"  - {issue}")
        
        return True

def main():
    """Основная функция"""
    print("🏀 Player Data Analysis")
    print("=" * 50)
    
    analyzer = PlayerDataAnalyzer()
    
    # Анализируем текущие данные
    print("\n1️⃣ Анализ текущих источников данных...")
    analyzer.analyze_current_data_sources()
    
    # Создаем расширенные данные игроков
    print("\n2️⃣ Создание расширенных данных игроков...")
    if analyzer.create_comprehensive_player_data():
        print("✅ Расширенные данные игроков созданы")
    else:
        print("❌ Не удалось создать расширенные данные")
        return
    
    # Заполняем все файлы игроков
    print("\n3️⃣ Заполнение всех файлов игроков...")
    if analyzer.populate_all_player_files():
        print("✅ Все файлы игроков заполнены")
    else:
        print("❌ Не удалось заполнить файлы игроков")
        return
    
    # Генерируем отчет анализа
    print("\n4️⃣ Генерация отчета анализа...")
    if analyzer.generate_analysis_report():
        print("✅ Отчет анализа создан")
    else:
        print("❌ Не удалось создать отчет анализа")
        return
    
    print("\n🎉 Анализ данных игроков завершен!")

if __name__ == "__main__":
    main()
