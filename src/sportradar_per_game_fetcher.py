#!/usr/bin/env python3
"""
Sportradar Per-Game Stats Fetcher

Comprehensive module for fetching real per-game player statistics from Sportradar API.
This replaces all fake data generation with actual game data.
"""

import json
import time
import logging
import requests
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
import pandas as pd
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class PerGamePlayerStats:
    """Represents real per-game player statistics from Sportradar"""
    game_id: str
    game_date: str
    team_id: str
    team_name: str
    opponent_id: str
    opponent_name: str
    home_away: str
    player_id: str
    player_name: str
    starter: bool
    position: str
    minutes: str  # Format: "MM:SS"
    points: int
    field_goals_made: int
    field_goals_attempted: int
    field_goal_percentage: float
    three_pointers_made: int
    three_pointers_attempted: int
    three_point_percentage: float
    free_throws_made: int
    free_throws_attempted: int
    free_throw_percentage: float
    rebounds: int
    assists: int
    steals: int
    blocks: int
    turnovers: int
    personal_fouls: int
    plus_minus: int

class SportradarPerGameFetcher:
    """Fetches real per-game player statistics from Sportradar API"""
    
    def __init__(self, api_key: str = None, base_delay: int = 2000, max_retries: int = 3):
        self.api_key = api_key or os.getenv('SPORTRADAR_API_KEY')
        if not self.api_key:
            raise ValueError("SPORTRADAR_API_KEY not provided and not found in environment")
        
        self.base_url = "https://api.sportradar.com/wnba/trial/v8/en"
        self.base_delay = base_delay / 1000.0  # Convert to seconds (increased to 2 seconds)
        self.max_retries = max_retries
        
        # Cache directory
        self.cache_dir = Path("data/cache/sportradar_per_game")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Stats tracking
        self.stats = {
            'requests_made': 0,
            'cache_hits': 0,
            'api_errors': 0,
            'games_processed': 0,
            'players_processed': 0
        }
        
        logger.info(f"SportradarPerGameFetcher initialized with API key: {self.api_key[:10]}...")
    
    def _make_request(self, url: str, use_cache: bool = True) -> Optional[Dict]:
        """Make HTTP request with caching and rate limiting"""
        # Check cache first
        if use_cache:
            cache_key = hashlib.md5(url.encode()).hexdigest()
            cache_file = self.cache_dir / f"{cache_key}.json"
            
            if cache_file.exists():
                try:
                    with open(cache_file, 'r', encoding='utf-8') as f:
                        cached_data = json.load(f)
                    self.stats['cache_hits'] += 1
                    logger.debug(f"Cache hit for {url}")
                    return cached_data
                except Exception as e:
                    logger.warning(f"Failed to read cache file {cache_file}: {e}")
        
        # Rate limiting
        time.sleep(self.base_delay)
        
        # Make request with retries
        for attempt in range(self.max_retries):
            try:
                response = requests.get(url, timeout=30)
                self.stats['requests_made'] += 1
                
                if response.status_code == 200:
                    data = response.json()
                    
                    # Save to cache
                    if use_cache:
                        try:
                            with open(cache_file, 'w', encoding='utf-8') as f:
                                json.dump(data, f, indent=2)
                        except Exception as e:
                            logger.warning(f"Failed to save cache file {cache_file}: {e}")
                    
                    return data
                
                elif response.status_code == 429:  # Rate limited
                    wait_time = 2 ** attempt
                    logger.warning(f"Rate limited, waiting {wait_time}s (attempt {attempt + 1})")
                    time.sleep(wait_time)
                    continue
                
                else:
                    logger.error(f"HTTP {response.status_code} for {url}")
                    self.stats['api_errors'] += 1
                    return None
                    
            except Exception as e:
                logger.error(f"Request failed (attempt {attempt + 1}): {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)
                else:
                    self.stats['api_errors'] += 1
                    return None
        
        return None
    
    def get_season_schedule(self, season: int = 2024) -> List[Dict]:
        """Get all games for a season using daily schedule approach"""
        from datetime import datetime, timedelta
        
        # WNBA season typically runs from May to September
        start_date = datetime(season, 5, 1)
        end_date = datetime(season, 9, 30)
        
        all_games = []
        current_date = start_date
        
        while current_date <= end_date:
            date_str = current_date.strftime('%Y-%m-%d')
            url = f"{self.base_url}/games/{season}/{current_date.month:02d}/{current_date.day:02d}/schedule.json?api_key={self.api_key}"
            
            data = self._make_request(url)
            if data and 'games' in data:
                for game in data['games']:
                    all_games.append({
                        'game_id': game['id'],
                        'date': game['scheduled'][:10],  # YYYY-MM-DD
                        'home_team_id': game['home']['id'],
                        'home_team_name': game['home']['name'],
                        'away_team_id': game['away']['id'],
                        'away_team_name': game['away']['name'],
                        'status': game.get('status', 'scheduled')
                    })
            
            current_date += timedelta(days=1)
        
        logger.info(f"Retrieved {len(all_games)} games for season {season}")
        return all_games
    
    def get_game_boxscore(self, game_id: str) -> Optional[Dict]:
        """Get boxscore data for a specific game - try summary first as it has player data"""
        # Try summary first as it contains player statistics
        summary_url = f"{self.base_url}/games/{game_id}/summary.json?api_key={self.api_key}"
        summary_data = self._make_request(summary_url)
        
        if summary_data and 'home' in summary_data and 'away' in summary_data:
            # Check if players data exists
            home_players = summary_data.get('home', {}).get('players', [])
            away_players = summary_data.get('away', {}).get('players', [])
            
            if home_players or away_players:
                logger.debug(f"Using summary data for game {game_id} - found {len(home_players)} home, {len(away_players)} away players")
                return summary_data
        
        # Fallback to boxscore
        boxscore_url = f"{self.base_url}/games/{game_id}/boxscore.json?api_key={self.api_key}"
        boxscore_data = self._make_request(boxscore_url)
        
        if boxscore_data:
            logger.debug(f"Using boxscore data for game {game_id}")
            return boxscore_data
        
        logger.warning(f"No player data found for game {game_id}")
        return None
    
    def parse_player_stats(self, boxscore_data: Dict, game_info: Dict) -> List[PerGamePlayerStats]:
        """Parse player statistics from boxscore data"""
        if not boxscore_data or 'home' not in boxscore_data or 'away' not in boxscore_data:
            return []
        
        players = []
        game_id = game_info['game_id']
        game_date = game_info['date']
        
        # Process home team
        home_team = boxscore_data['home']
        away_team = boxscore_data['away']
        
        for team_data, team_info, opponent_info in [
            (home_team, game_info['home_team_name'], game_info['away_team_name']),
            (away_team, game_info['away_team_name'], game_info['home_team_name'])
        ]:
            team_id = team_data['id']
            opponent_id = away_team['id'] if team_id == home_team['id'] else home_team['id']
            home_away = 'home' if team_id == home_team['id'] else 'away'
            
            if 'players' not in team_data:
                continue
            
            for player_data in team_data['players']:
                try:
                    # Extract basic info
                    player_id = player_data['id']
                    player_name = player_data['full_name']
                    starter = player_data.get('starter', False)
                    position = player_data.get('position', '')
                    
                    # Extract statistics
                    stats = player_data.get('statistics', {})
                    
                    # Minutes in MM:SS format
                    minutes = stats.get('minutes', '00:00')
                    if isinstance(minutes, (int, float)):
                        minutes = f"{int(minutes//60):02d}:{int(minutes%60):02d}"
                    
                    # Basic stats
                    points = int(stats.get('points', 0))
                    field_goals_made = int(stats.get('field_goals_made', 0))
                    field_goals_attempted = int(stats.get('field_goals_attempted', 0))
                    field_goal_percentage = float(stats.get('field_goal_percentage', 0.0))
                    
                    three_pointers_made = int(stats.get('three_pointers_made', 0))
                    three_pointers_attempted = int(stats.get('three_pointers_attempted', 0))
                    three_point_percentage = float(stats.get('three_point_percentage', 0.0))
                    
                    free_throws_made = int(stats.get('free_throws_made', 0))
                    free_throws_attempted = int(stats.get('free_throws_attempted', 0))
                    free_throw_percentage = float(stats.get('free_throw_percentage', 0.0))
                    
                    # Advanced stats
                    rebounds = int(stats.get('rebounds', 0))
                    assists = int(stats.get('assists', 0))
                    steals = int(stats.get('steals', 0))
                    blocks = int(stats.get('blocks', 0))
                    turnovers = int(stats.get('turnovers', 0))
                    personal_fouls = int(stats.get('personal_fouls', 0))
                    plus_minus = int(stats.get('plus_minus', 0))
                    
                    player_stats = PerGamePlayerStats(
                        game_id=game_id,
                        game_date=game_date,
                        team_id=team_id,
                        team_name=team_info,
                        opponent_id=opponent_id,
                        opponent_name=opponent_info,
                        home_away=home_away,
                        player_id=player_id,
                        player_name=player_name,
                        starter=starter,
                        position=position,
                        minutes=minutes,
                        points=points,
                        field_goals_made=field_goals_made,
                        field_goals_attempted=field_goals_attempted,
                        field_goal_percentage=field_goal_percentage,
                        three_pointers_made=three_pointers_made,
                        three_pointers_attempted=three_pointers_attempted,
                        three_point_percentage=three_point_percentage,
                        free_throws_made=free_throws_made,
                        free_throws_attempted=free_throws_attempted,
                        free_throw_percentage=free_throw_percentage,
                        rebounds=rebounds,
                        assists=assists,
                        steals=steals,
                        blocks=blocks,
                        turnovers=turnovers,
                        personal_fouls=personal_fouls,
                        plus_minus=plus_minus
                    )
                    
                    players.append(player_stats)
                    self.stats['players_processed'] += 1
                    
                except Exception as e:
                    logger.error(f"Error parsing player stats for {player_data.get('full_name', 'Unknown')}: {e}")
                    continue
        
        self.stats['games_processed'] += 1
        return players
    
    def fetch_season_data(self, season: int = 2025, max_games: Optional[int] = None) -> List[PerGamePlayerStats]:
        """Fetch all per-game data for a season"""
        logger.info(f"Fetching per-game data for season {season}")
        
        # Get season schedule
        games = self.get_season_schedule(season)
        if not games:
            logger.error(f"No games found for season {season}")
            return []
        
        # Limit games if specified
        if max_games:
            games = games[:max_games]
            logger.info(f"Limited to {max_games} games")
        
        all_player_stats = []
        
        # Process games sequentially to respect rate limits
        for i, game in enumerate(games):
            logger.info(f"Processing game {i+1}/{len(games)}: {game['game_id']}")
            
            # Get boxscore
            boxscore_data = self.get_game_boxscore(game['game_id'])
            if not boxscore_data:
                logger.warning(f"No boxscore data for game {game['game_id']}")
                continue
            
            # Parse player stats
            player_stats = self.parse_player_stats(boxscore_data, game)
            all_player_stats.extend(player_stats)
            
            logger.info(f"Extracted {len(player_stats)} player records from game {game['game_id']}")
        
        logger.info(f"Total player records extracted: {len(all_player_stats)}")
        logger.info(f"Stats: {self.stats}")
        
        return all_player_stats
    
    def save_to_parquet(self, player_stats: List[PerGamePlayerStats], output_path: str):
        """Save player stats to Parquet file"""
        if not player_stats:
            logger.warning("No player stats to save")
            return
        
        # Convert to DataFrame
        data = []
        for stats in player_stats:
            data.append({
                'game_id': stats.game_id,
                'game_date': stats.game_date,
                'team_id': stats.team_id,
                'team_name': stats.team_name,
                'opponent_id': stats.opponent_id,
                'opponent_name': stats.opponent_name,
                'home_away': stats.home_away,
                'player_id': stats.player_id,
                'player_name': stats.player_name,
                'starter': stats.starter,
                'position': stats.position,
                'minutes': stats.minutes,
                'points': stats.points,
                'field_goals_made': stats.field_goals_made,
                'field_goals_attempted': stats.field_goals_attempted,
                'field_goal_percentage': stats.field_goal_percentage,
                'three_pointers_made': stats.three_pointers_made,
                'three_pointers_attempted': stats.three_pointers_attempted,
                'three_point_percentage': stats.three_point_percentage,
                'free_throws_made': stats.free_throws_made,
                'free_throws_attempted': stats.free_throws_attempted,
                'free_throw_percentage': stats.free_throw_percentage,
                'rebounds': stats.rebounds,
                'assists': stats.assists,
                'steals': stats.steals,
                'blocks': stats.blocks,
                'turnovers': stats.turnovers,
                'personal_fouls': stats.personal_fouls,
                'plus_minus': stats.plus_minus
            })
        
        df = pd.DataFrame(data)
        
        # Ensure output directory exists
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Save to Parquet
        df.to_parquet(output_path, index=False)
        logger.info(f"Saved {len(df)} player records to {output_path}")
        
        # Print summary statistics
        logger.info(f"Data summary:")
        logger.info(f"  Games: {df['game_id'].nunique()}")
        logger.info(f"  Players: {df['player_name'].nunique()}")
        logger.info(f"  Teams: {df['team_name'].nunique()}")
        logger.info(f"  Date range: {df['game_date'].min()} to {df['game_date'].max()}")
        
        # Show sample of data
        logger.info(f"Sample data:")
        sample_cols = ['player_name', 'team_name', 'game_date', 'minutes', 'points', 'rebounds', 'assists']
        logger.info(f"\n{df[sample_cols].head().to_string()}")

def main():
    """Main function for testing the fetcher"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Fetch WNBA per-game player stats from Sportradar')
    parser.add_argument('--season', type=int, default=2025, help='Season year')
    parser.add_argument('--max-games', type=int, help='Maximum number of games to process')
    parser.add_argument('--output', type=str, default='data/player_stats/wnba_per_game_stats.parquet', 
                       help='Output Parquet file path')
    
    args = parser.parse_args()
    
    try:
        fetcher = SportradarPerGameFetcher()
        player_stats = fetcher.fetch_season_data(args.season, args.max_games)
        fetcher.save_to_parquet(player_stats, args.output)
        
        print(f"\n✅ Successfully fetched {len(player_stats)} player records")
        print(f"📁 Data saved to: {args.output}")
        
    except Exception as e:
        logger.error(f"Failed to fetch data: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())
