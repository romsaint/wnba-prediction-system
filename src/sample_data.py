"""
Sample данные WNBA для тестирования
"""

import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Any

def get_sample_games() -> List[Dict[str, Any]]:
    """Возвращает sample данные матчей WNBA с 2020 по 2024"""
    
    # Базовые команды
    teams = [
        "ATLANTA DREAM", "CHICAGO SKY", "CONNECTICUT SUN", "DALLAS WINGS",
        "INDIANA FEVER", "LAS VEGAS ACES", "LOS ANGELES SPARKS", "MINNESOTA LYNX",
        "NEW YORK LIBERTY", "PHOENIX MERCURY", "SEATTLE STORM", "WASHINGTON MYSTICS"
    ]
    
    games = []
    start_date = datetime(2020, 5, 15)  # Примерная дата начала сезона 2020
    
    # Генерируем матчи для каждого сезона
    for season in range(2020, 2025):
        season_start = start_date.replace(year=season)
        
        # Генерируем ~150 матчей за сезон (примерно)
        for game_num in range(150):
            # Случайная дата в сезоне
            game_date = season_start + timedelta(days=game_num * 2)
            
            # Случайные команды
            import random
            home_team = random.choice(teams)
            away_team = random.choice([t for t in teams if t != home_team])
            
            # Случайный счет (реалистичные значения)
            home_pts = random.randint(70, 110)
            away_pts = random.randint(70, 110)
            
            # Определяем победителя
            home_win = 1 if home_pts > away_pts else 0
            
            game = {
                'date': game_date.strftime('%Y-%m-%d'),
                'away_team': away_team,
                'home_team': home_team,
                'away_pts': away_pts,
                'home_pts': home_pts,
                'home_win': home_win,
                'season': season,
                'source': 'sample_data'
            }
            
            games.append(game)
    
    return games

def get_sample_odds() -> List[Dict[str, Any]]:
    """Возвращает sample коэффициенты для текущих матчей"""
    
    teams = [
        "ATLANTA DREAM", "CHICAGO SKY", "CONNECTICUT SUN", "DALLAS WINGS",
        "INDIANA FEVER", "LAS VEGAS ACES", "LOS ANGELES SPARKS", "MINNESOTA LYNX",
        "NEW YORK LIBERTY", "PHOENIX MERCURY", "SEATTLE STORM", "WASHINGTON MYSTICS"
    ]
    
    odds_data = []
    
    # Генерируем коэффициенты для 5 матчей
    for i in range(5):
        import random
        
        home_team = random.choice(teams)
        away_team = random.choice([t for t in teams if t != home_team])
        
        # Реалистичные коэффициенты
        home_odds = round(random.uniform(1.2, 3.0), 3)
        away_odds = round(random.uniform(1.2, 3.0), 3)
        
        odds_data.append({
            "id": f"sample_odds_{i}",
            "commence_time": (datetime.now() + timedelta(days=i)).isoformat() + "Z",
            "home_team": home_team,
            "away_team": away_team,
            "home_odds": home_odds,
            "away_odds": away_odds,
            "home_odds_std": round(random.uniform(0.01, 0.2), 3),
            "away_odds_std": round(random.uniform(0.01, 0.2), 3),
            "num_bookmakers": random.randint(3, 10),
            "source": "sample_data"
        })
    
    return odds_data

def get_sample_player_stats() -> List[Dict[str, Any]]:
    """Возвращает sample статистику игроков"""
    
    players = [
        "Breanna Stewart", "A'ja Wilson", "Candace Parker", "Diana Taurasi",
        "Sylvia Fowles", "Tamika Catchings", "Lauren Jackson", "Sheryl Swoopes"
    ]
    
    stats = []
    
    for player in players:
        import random
        
        stats.append({
            'player': player,
            'season': random.randint(2020, 2024),
            'team': random.choice([
                "ATLANTA DREAM", "CHICAGO SKY", "CONNECTICUT SUN", "DALLAS WINGS",
                "INDIANA FEVER", "LAS VEGAS ACES", "LOS ANGELES SPARKS", "MINNESOTA LYNX",
                "NEW YORK LIBERTY", "PHOENIX MERCURY", "SEATTLE STORM", "WASHINGTON MYSTICS"
            ]),
            'games': random.randint(20, 40),
            'minutes_per_game': round(random.uniform(25.0, 35.0), 1),
            'points_per_game': round(random.uniform(12.0, 22.0), 1),
            'rebounds_per_game': round(random.uniform(5.0, 12.0), 1),
            'assists_per_game': round(random.uniform(2.0, 8.0), 1),
            'steals_per_game': round(random.uniform(0.5, 2.5), 1),
            'blocks_per_game': round(random.uniform(0.5, 2.5), 1),
            'source': 'sample_data'
        })
    
    return stats
