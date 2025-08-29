#!/usr/bin/env python3
"""
Анализ и обработка обновленных данных dataforbet
Включает данные за 2022-2025 годы
"""

import json
import pandas as pd
from pathlib import Path
from typing import Dict, List, Any, Optional
import numpy as np
from datetime import datetime

def load_dataforbet_file(file_path: Path) -> pd.DataFrame:
    """Загружает файл dataforbet и возвращает DataFrame"""
    try:
        # Пробуем разные разделители
        for sep in ['\t', ',', ';']:
            try:
                df = pd.read_csv(file_path, sep=sep, encoding='utf-8')
                if len(df.columns) > 1:
                    return df
            except:
                continue
        
        # Если не получилось, пробуем как фиксированную ширину
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        # Анализируем структуру
        if len(lines) > 0:
            # Пробуем разделить по пробелам
            sample_line = lines[0].strip()
            if len(sample_line.split()) > 5:
                df = pd.read_csv(file_path, sep=r'\s+', engine='python')
                return df
        
        # Последняя попытка - как текст с ручным парсингом
        data = []
        headers = None
        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue
            
            if i == 0:  # Первая строка - заголовки
                headers = line.split()
                continue
            
            values = line.split()
            if len(values) == len(headers):
                data.append(dict(zip(headers, values)))
        
        return pd.DataFrame(data)
    
    except Exception as e:
        print(f"Ошибка загрузки {file_path}: {e}")
        return pd.DataFrame()

def analyze_dataforbet_structure() -> Dict[str, Any]:
    """Анализирует структуру всех файлов dataforbet"""
    dataforbet_dir = Path('dataforbet')
    analysis = {
        'files_found': [],
        'file_analysis': {},
        'data_summary': {},
        'processing_recommendations': []
    }
    
    # Находим все файлы
    files = list(dataforbet_dir.glob('*.txt'))
    analysis['files_found'] = [f.name for f in files]
    
    print(f"Найдено файлов: {len(files)}")
    
    for file_path in files:
        print(f"\nАнализ файла: {file_path.name}")
        
        df = load_dataforbet_file(file_path)
        if df.empty:
            analysis['file_analysis'][file_path.name] = {'status': 'failed', 'error': 'empty_df'}
            continue
        
        file_analysis = {
            'status': 'loaded',
            'shape': df.shape,
            'columns': list(df.columns),
            'dtypes': {col: str(dtype) for col, dtype in df.dtypes.to_dict().items()},
            'null_counts': df.isnull().sum().to_dict(),
            'sample_data': df.head(3).to_dict('records'),
            'column_stats': {}
        }
        
        # Статистика по числовым колонкам
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        for col in numeric_cols:
            file_analysis['column_stats'][col] = {
                'min': float(df[col].min()) if not df[col].empty else None,
                'max': float(df[col].max()) if not df[col].empty else None,
                'mean': float(df[col].mean()) if not df[col].empty else None,
                'std': float(df[col].std()) if not df[col].empty else None
            }
        
        analysis['file_analysis'][file_path.name] = file_analysis
        
        # Определяем тип файла по имени
        if 'standings' in file_path.name:
            print(f"  Тип: Standings (таблицы)")
            print(f"  Размер: {df.shape}")
            print(f"  Колонки: {list(df.columns)}")
            
        elif 'player-per-game' in file_path.name:
            print(f"  Тип: Player Per Game Stats")
            print(f"  Размер: {df.shape}")
            print(f"  Колонки: {list(df.columns)}")
            
        elif 'players-advanced' in file_path.name:
            print(f"  Тип: Player Advanced Stats")
            print(f"  Размер: {df.shape}")
            print(f"  Колонки: {list(df.columns)}")
            
        elif file_path.name.endswith('.txt') and len(file_path.name) == 8:  # YYYY.txt
            print(f"  Тип: Match Results")
            print(f"  Размер: {df.shape}")
            print(f"  Колонки: {list(df.columns)}")
    
    return analysis

def process_dataforbet_integration() -> Dict[str, Any]:
    """Обрабатывает интеграцию данных dataforbet в основную систему"""
    integration_report = {
        'integration_steps': [],
        'data_mapping': {},
        'quality_checks': [],
        'recommendations': []
    }
    
    # Шаг 1: Анализ структуры
    analysis = analyze_dataforbet_structure()
    integration_report['integration_steps'].append({
        'step': 'structure_analysis',
        'status': 'completed',
        'files_analyzed': len(analysis['files_found'])
    })
    
    # Шаг 2: Определение маппинга данных
    data_mapping = {
        'match_results': [],
        'player_stats': [],
        'team_standings': [],
        'advanced_stats': []
    }
    
    for filename in analysis['files_found']:
        if filename.endswith('.txt') and len(filename) == 8:  # YYYY.txt
            data_mapping['match_results'].append(filename)
        elif 'standings' in filename:
            data_mapping['team_standings'].append(filename)
        elif 'player-per-game' in filename:
            data_mapping['player_stats'].append(filename)
        elif 'players-advanced' in filename:
            data_mapping['advanced_stats'].append(filename)
    
    integration_report['data_mapping'] = data_mapping
    
    # Шаг 3: Проверка качества данных
    quality_checks = []
    
    # Проверяем наличие всех сезонов
    seasons_found = set()
    for filename in analysis['files_found']:
        if filename.startswith('202'):
            season = filename[:4]
            seasons_found.add(season)
    
    quality_checks.append({
        'check': 'season_coverage',
        'status': 'pass' if len(seasons_found) >= 4 else 'warn',
        'seasons_found': sorted(list(seasons_found)),
        'expected': ['2022', '2023', '2024', '2025']
    })
    
    # Проверяем консистентность данных
    for filename, file_analysis in analysis['file_analysis'].items():
        if file_analysis['status'] == 'loaded':
            # Проверяем на пустые строки
            null_rate = sum(file_analysis['null_counts'].values()) / (file_analysis['shape'][0] * file_analysis['shape'][1])
            quality_checks.append({
                'check': f'null_rate_{filename}',
                'status': 'pass' if null_rate < 0.1 else 'warn',
                'null_rate': null_rate,
                'threshold': 0.1
            })
    
    integration_report['quality_checks'] = quality_checks
    
    # Шаг 4: Рекомендации по интеграции
    recommendations = []
    
    # Рекомендация по обработке матчей
    if data_mapping['match_results']:
        recommendations.append({
            'type': 'match_processing',
            'description': 'Интегрировать данные матчей в основной pipeline',
            'files': data_mapping['match_results'],
            'priority': 'high'
        })
    
    # Рекомендация по статистике игроков
    if data_mapping['player_stats']:
        recommendations.append({
            'type': 'player_stats',
            'description': 'Использовать статистику игроков для feature engineering',
            'files': data_mapping['player_stats'],
            'priority': 'medium'
        })
    
    # Рекомендация по продвинутой статистике
    if data_mapping['advanced_stats']:
        recommendations.append({
            'type': 'advanced_stats',
            'description': 'Интегрировать продвинутые метрики (PER, WS, BPM)',
            'files': data_mapping['advanced_stats'],
            'priority': 'medium'
        })
    
    integration_report['recommendations'] = recommendations
    
    return integration_report

def create_integration_script() -> str:
    """Создает скрипт для интеграции данных dataforbet"""
    script_content = '''#!/usr/bin/env python3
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
                df = pd.read_csv(file_path, sep=r'\\s+', engine='python')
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
                df = pd.read_csv(file_path, sep=r'\\s+', engine='python')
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
                df = pd.read_csv(file_path, sep=r'\\s+', engine='python')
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
                df = pd.read_csv(file_path, sep=r'\\s+', engine='python')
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
    print("\\nРезультат интеграции:")
    print(json.dumps(result, indent=2, ensure_ascii=False))
'''
    
    return script_content

def main():
    """Основная функция анализа"""
    print("=== АНАЛИЗ ОБНОВЛЕННЫХ ДАННЫХ DATAFORBET ===\n")
    
    # Анализ структуры
    analysis = analyze_dataforbet_structure()
    
    # Обработка интеграции
    integration_report = process_dataforbet_integration()
    
    # Создаем отчет
    report = {
        'timestamp': datetime.now().isoformat(),
        'analysis': analysis,
        'integration_report': integration_report,
        'summary': {
            'total_files': len(analysis['files_found']),
            'seasons_covered': len(set(f[:4] for f in analysis['files_found'] if f.startswith('202'))),
            'data_types': {
                'match_results': len([f for f in analysis['files_found'] if f.endswith('.txt') and len(f) == 8]),
                'standings': len([f for f in analysis['files_found'] if 'standings' in f]),
                'player_stats': len([f for f in analysis['files_found'] if 'player-per-game' in f]),
                'advanced_stats': len([f for f in analysis['files_found'] if 'players-advanced' in f])
            }
        }
    }
    
    # Сохраняем отчет
    reports_dir = Path('reports')
    reports_dir.mkdir(exist_ok=True)
    
    with open(reports_dir / 'dataforbet_analysis_report.json', 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    
    # Создаем скрипт интеграции
    integration_script = create_integration_script()
    with open('tools/integrate_dataforbet.py', 'w', encoding='utf-8') as f:
        f.write(integration_script)
    
    print("\n=== ОТЧЕТ СОХРАНЕН ===")
    print(f"Анализ: reports/dataforbet_analysis_report.json")
    print(f"Скрипт интеграции: tools/integrate_dataforbet.py")
    
    # Выводим краткую сводку
    print(f"\n=== КРАТКАЯ СВОДКА ===")
    print(f"Всего файлов: {report['summary']['total_files']}")
    print(f"Сезонов: {report['summary']['seasons_covered']}")
    print(f"Типы данных:")
    for data_type, count in report['summary']['data_types'].items():
        print(f"  {data_type}: {count} файлов")
    
    print(f"\nРекомендации:")
    for rec in integration_report['recommendations']:
        print(f"  {rec['priority'].upper()}: {rec['description']}")

if __name__ == '__main__':
    main()
