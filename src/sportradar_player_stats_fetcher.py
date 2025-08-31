#!/usr/bin/env python3
"""
Sportradar Player Stats Fetcher

Comprehensive module for fetching player statistics from Sportradar API
with caching, rate limiting, and robust error handling.
"""

import json
import time
import logging
import requests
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
class GameMatch:
    """Represents a game match with all necessary information"""
    date: str
    home_team: str
    away_team: str
    home_score: Optional[int] = None
    away_score: Optional[int] = None
    game_id: Optional[str] = None
    confidence: float = 0.0
    source: str = "local"

@dataclass
class PlayerStats:
    """Represents player statistics for a game"""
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
    minutes: str
    points: int
    rebounds: int
    assists: int
    steals: int
    blocks: int
    turnovers: int
    field_goals_made: int
    field_goals_attempted: int
    three_points_made: int
    three_points_attempted: int
    free_throws_made: int
    free_throws_attempted: int
    field_goal_pct: float
    three_point_pct: float
    free_throw_pct: float
    plus_minus: int

class TeamNameNormalizer:
    """Handles team name normalization and aliases"""
    
    def __init__(self):
        self.aliases = {
            # Short names to full names
            'LA Sparks': 'Los Angeles Sparks',
            'LA': 'Los Angeles Sparks',
            'L.A.': 'Los Angeles Sparks',
            'L.A. Sparks': 'Los Angeles Sparks',
            'NY Liberty': 'New York Liberty',
            'NY': 'New York Liberty',
            'New York': 'New York Liberty',
            'Chicago': 'Chicago Sky',
            'Washington': 'Washington Mystics',
            'Atlanta': 'Atlanta Dream',
            'Connecticut': 'Connecticut Sun',
            'Indiana': 'Indiana Fever',
            'Phoenix': 'Phoenix Mercury',
            'Las Vegas': 'Las Vegas Aces',
            'Golden State': 'Golden State Valkyries',
            'Dallas': 'Dallas Wings',
            'Minnesota': 'Minnesota Lynx',
            'Seattle': 'Seattle Storm',
            
            # Common variations
            'Sparks': 'Los Angeles Sparks',
            'Liberty': 'New York Liberty',
            'Sky': 'Chicago Sky',
            'Mystics': 'Washington Mystics',
            'Dream': 'Atlanta Dream',
            'Sun': 'Connecticut Sun',
            'Fever': 'Indiana Fever',
            'Mercury': 'Phoenix Mercury',
            'Aces': 'Las Vegas Aces',
            'Valkyries': 'Golden State Valkyries',
            'Wings': 'Dallas Wings',
            'Lynx': 'Minnesota Lynx',
            'Storm': 'Seattle Storm',
        }
    
    def normalize(self, team_name: str) -> str:
        """Normalize team name using aliases"""
        if not team_name:
            return ""
        
        # Clean the name
        name = team_name.strip()
        
        # Check exact match first
        if name in self.aliases:
            return self.aliases[name]
        
        # Check case-insensitive match
        for alias, canonical in self.aliases.items():
            if name.lower() == alias.lower():
                return canonical
        
        # Return original if no match found
        return name

class SportradarPlayerStatsFetcher:
    """Main class for fetching player statistics from Sportradar API"""
    
    def __init__(self, api_key: str, base_delay: int = 500, batch_size: int = 2, max_retries: int = 5):
        self.api_key = api_key
        self.base_delay = base_delay / 1000.0  # Convert to seconds
        self.batch_size = batch_size
        self.max_retries = max_retries
        self.normalizer = TeamNameNormalizer()
        
        # API endpoints
        self.base_url = "https://api.sportradar.com/wnba/trial/v8/en"
        
        # Cache directories
        self.cache_dir = Path("data/cache/sportradar")
        self.games_cache_dir = self.cache_dir / "games"
        self.schedules_cache_dir = self.cache_dir / "schedules"
        self.players_dir = Path("data/players")
        
        # Create directories
        self.games_cache_dir.mkdir(parents=True, exist_ok=True)
        self.schedules_cache_dir.mkdir(parents=True, exist_ok=True)
        self.players_dir.mkdir(parents=True, exist_ok=True)
        
        # Statistics
        self.stats = {
            'requests_made': 0,
            'cache_hits': 0,
            'rate_limit_hits': 0,
            'errors': 0,
            'successful_fetches': 0,
            'game_ids_found': 0,
            'game_ids_not_found': 0
        }
        
        # Issues tracking
        self.issues = []
    
    def _make_request(self, url: str, retry_count: int = 0) -> Optional[Dict]:
        """Make API request with rate limiting and retry logic"""
        if retry_count > self.max_retries:
            logger.error(f"Max retries exceeded for URL: {url}")
            return None
        
        # Rate limiting
        time.sleep(self.base_delay)
        
        try:
            headers = {
                'accept': 'application/json',
                'x-api-key': self.api_key
            }
            
            response = requests.get(url, headers=headers, timeout=30)
            self.stats['requests_made'] += 1
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 429:
                self.stats['rate_limit_hits'] += 1
                logger.warning(f"Rate limit hit, retrying in {self.base_delay * (2 ** retry_count)}s")
                time.sleep(self.base_delay * (2 ** retry_count))
                return self._make_request(url, retry_count + 1)
            elif response.status_code == 404:
                logger.warning(f"404 Not Found: {url}")
                return None
            else:
                logger.error(f"API request failed: {response.status_code} - {url}")
                self.stats['errors'] += 1
                return None
                
        except Exception as e:
            logger.error(f"Request error: {e} - {url}")
            self.stats['errors'] += 1
            return None
    
    def _get_cached_data(self, cache_path: Path) -> Optional[Dict]:
        """Get data from cache if it exists"""
        if cache_path.exists():
            try:
                with open(cache_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                self.stats['cache_hits'] += 1
                return data
            except Exception as e:
                logger.error(f"Cache read error: {e}")
        return None
    
    def _save_to_cache(self, cache_path: Path, data: Dict):
        """Save data to cache"""
        try:
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Cache write error: {e}")
    
    def _load_schedule(self, season: int) -> Optional[Dict]:
        """Load season schedule from cache or API"""
        cache_path = self.schedules_cache_dir / f"{season}-schedule.json"
        
        # Try cache first
        cached = self._get_cached_data(cache_path)
        if cached:
            return cached
        
        # Load from local dataforbet schedules
        local_schedule_path = Path(f"dataforbet/schedules/{season}-schedule.json")
        if local_schedule_path.exists():
            try:
                with open(local_schedule_path, 'r', encoding='utf-8') as f:
                    schedule = json.load(f)
                self._save_to_cache(cache_path, schedule)
                return schedule
            except Exception as e:
                logger.error(f"Error loading local schedule {season}: {e}")
        
        # Try API as fallback
        url = f"{self.base_url}/games/{season}/REG/schedule.json"
        schedule = self._make_request(url)
        if schedule:
            self._save_to_cache(cache_path, schedule)
        
        return schedule
    
    def _date_equal_or_close(self, date1: str, date2: str, tolerance_hours: int = 24) -> bool:
        """Check if two dates are equal or within tolerance"""
        try:
            dt1 = pd.to_datetime(date1)
            dt2 = pd.to_datetime(date2)
            
            # Normalize timezone
            if dt1.tz is not None:
                dt1 = dt1.tz_localize(None)
            if dt2.tz is not None:
                dt2 = dt2.tz_localize(None)
            
            diff = abs((dt1 - dt2).total_seconds() / 3600)
            return diff <= tolerance_hours
        except Exception:
            return False
    
    def _calculate_confidence(self, game: Dict, match: GameMatch) -> float:
        """Calculate confidence score for game_id match"""
        confidence = 0.0
        
        # Team names match (0.4 points)
        home_match = self.normalizer.normalize(game.get('home', {}).get('name', '')) == self.normalizer.normalize(match.home_team)
        away_match = self.normalizer.normalize(game.get('away', {}).get('name', '')) == self.normalizer.normalize(match.away_team)
        
        if home_match and away_match:
            confidence += 0.4
        
        # Date match (0.3 points)
        if self._date_equal_or_close(game.get('scheduled', ''), match.date, 24):
            confidence += 0.3
        elif self._date_equal_or_close(game.get('scheduled', ''), match.date, 48):
            confidence += 0.2
        
        # Score match (0.3 points)
        if match.home_score and match.away_score:
            game_home_score = game.get('home', {}).get('points')
            game_away_score = game.get('away', {}).get('points')
            
            if game_home_score == match.home_score and game_away_score == match.away_score:
                confidence += 0.3
            elif game_home_score == match.home_score or game_away_score == match.away_score:
                confidence += 0.15
        
        return confidence
    
    def find_game_id(self, match: GameMatch) -> Optional[str]:
        """Find Sportradar game_id for a match"""
        # Extract year from date
        try:
            year = pd.to_datetime(match.date).year
        except:
            logger.error(f"Invalid date format: {match.date}")
            return None
        
        # Load schedule
        schedule = self._load_schedule(year)
        if not schedule or 'games' not in schedule:
            logger.error(f"No schedule found for year {year}")
            return None
        
        best_match = None
        best_confidence = 0.0
        
        # Search through games
        for game in schedule['games']:
            confidence = self._calculate_confidence(game, match)
            
            if confidence > best_confidence:
                best_confidence = confidence
                best_match = game
        
        # Return game_id if confidence is high enough
        if best_match and best_confidence >= 0.5:
            match.game_id = best_match.get('id')
            match.confidence = best_confidence
            self.stats['game_ids_found'] += 1
            return match.game_id
        else:
            self.stats['game_ids_not_found'] += 1
            self.issues.append({
                'type': 'game_id_not_found',
                'match': {
                    'date': match.date,
                    'home_team': match.home_team,
                    'away_team': match.away_team,
                    'home_score': match.home_score,
                    'away_score': match.away_score
                },
                'best_confidence': best_confidence,
                'timestamp': datetime.now().isoformat()
            })
            return None
    
    def _extract_player_stats(self, game_data: Dict, game_id: str, game_date: str) -> List[PlayerStats]:
        """Extract player statistics from game data"""
        players = []
        
        try:
            # Try boxscore format first
            if 'boxscore' in game_data and 'teams' in game_data['boxscore']:
                teams_data = game_data['boxscore']['teams']
            # Fallback to summary format
            elif 'home' in game_data and 'away' in game_data:
                teams_data = [game_data['home'], game_data['away']]
            else:
                logger.warning(f"Unknown game data format for {game_id}")
                return players
            
            for team_data in teams_data:
                team_id = team_data.get('id', '')
                team_name = team_data.get('name', '')
                home_away = 'home' if team_data.get('home', False) else 'away'
                
                # Get opponent info
                opponent_data = teams_data[1] if team_data == teams_data[0] else teams_data[0]
                opponent_id = opponent_data.get('id', '')
                opponent_name = opponent_data.get('name', '')
                
                # Extract players
                team_players = team_data.get('players', [])
                for player_data in team_players:
                    try:
                        player = PlayerStats(
                            game_id=game_id,
                            game_date=game_date,
                            team_id=team_id,
                            team_name=team_name,
                            opponent_id=opponent_id,
                            opponent_name=opponent_name,
                            home_away=home_away,
                            player_id=player_data.get('id', ''),
                            player_name=player_data.get('name', ''),
                            starter=player_data.get('starter', False),
                            position=player_data.get('position', ''),
                            minutes=player_data.get('minutes', '0:00'),
                            points=player_data.get('points', 0),
                            rebounds=player_data.get('rebounds', 0),
                            assists=player_data.get('assists', 0),
                            steals=player_data.get('steals', 0),
                            blocks=player_data.get('blocks', 0),
                            turnovers=player_data.get('turnovers', 0),
                            field_goals_made=player_data.get('field_goals_made', 0),
                            field_goals_attempted=player_data.get('field_goals_attempted', 0),
                            three_points_made=player_data.get('three_points_made', 0),
                            three_points_attempted=player_data.get('three_points_attempted', 0),
                            free_throws_made=player_data.get('free_throws_made', 0),
                            free_throws_attempted=player_data.get('free_throws_attempted', 0),
                            field_goal_pct=player_data.get('field_goal_percentage', 0.0),
                            three_point_pct=player_data.get('three_point_percentage', 0.0),
                            free_throw_pct=player_data.get('free_throw_percentage', 0.0),
                            plus_minus=player_data.get('plus_minus', 0)
                        )
                        players.append(player)
                    except Exception as e:
                        logger.error(f"Error extracting player stats: {e}")
                        continue
            
        except Exception as e:
            logger.error(f"Error extracting player stats from {game_id}: {e}")
        
        return players
    
    def fetch_game_stats(self, game_id: str, game_date: str) -> Optional[List[PlayerStats]]:
        """Fetch player statistics for a specific game"""
        # Check cache first
        boxscore_cache = self.games_cache_dir / f"{game_id}.boxscore.json"
        summary_cache = self.games_cache_dir / f"{game_id}.summary.json"
        
        cached_data = self._get_cached_data(boxscore_cache)
        if cached_data:
            return self._extract_player_stats(cached_data, game_id, game_date)
        
        cached_data = self._get_cached_data(summary_cache)
        if cached_data:
            return self._extract_player_stats(cached_data, game_id, game_date)
        
        # Try boxscore first
        boxscore_url = f"{self.base_url}/games/{game_id}/boxscore.json"
        boxscore_data = self._make_request(boxscore_url)
        
        if boxscore_data:
            self._save_to_cache(boxscore_cache, boxscore_data)
            self.stats['successful_fetches'] += 1
            return self._extract_player_stats(boxscore_data, game_id, game_date)
        
        # Fallback to summary
        summary_url = f"{self.base_url}/games/{game_id}/summary.json"
        summary_data = self._make_request(summary_url)
        
        if summary_data:
            self._save_to_cache(summary_cache, summary_data)
            self.stats['successful_fetches'] += 1
            return self._extract_player_stats(summary_data, game_id, game_date)
        
        # Log error
        self.issues.append({
            'type': 'game_stats_not_found',
            'game_id': game_id,
            'game_date': game_date,
            'timestamp': datetime.now().isoformat()
        })
        
        return None
    
    def save_player_stats_csv(self, players: List[PlayerStats], game_id: str):
        """Save player statistics to CSV file"""
        if not players:
            return
        
        csv_path = self.players_dir / f"{game_id}.csv"
        
        # Convert to DataFrame
        df_data = []
        for player in players:
            df_data.append({
                'game_id': player.game_id,
                'game_date': player.game_date,
                'team_id': player.team_id,
                'team_name': player.team_name,
                'opponent_id': player.opponent_id,
                'opponent_name': player.opponent_name,
                'home_away': player.home_away,
                'player_id': player.player_id,
                'player_name': player.player_name,
                'starter': player.starter,
                'position': player.position,
                'minutes': player.minutes,
                'points': player.points,
                'rebounds': player.rebounds,
                'assists': player.assists,
                'steals': player.steals,
                'blocks': player.blocks,
                'turnovers': player.turnovers,
                'field_goals_made': player.field_goals_made,
                'field_goals_attempted': player.field_goals_attempted,
                'three_points_made': player.three_points_made,
                'three_points_attempted': player.three_points_attempted,
                'free_throws_made': player.free_throws_made,
                'free_throws_attempted': player.free_throws_attempted,
                'field_goal_pct': player.field_goal_pct,
                'three_point_pct': player.three_point_pct,
                'free_throw_pct': player.free_throw_pct,
                'plus_minus': player.plus_minus
            })
        
        df = pd.DataFrame(df_data)
        df.to_csv(csv_path, index=False)
        logger.info(f"Saved {len(players)} player records to {csv_path}")
    
    def process_matches(self, matches: List[GameMatch]) -> Dict[str, List[PlayerStats]]:
        """Process a list of matches and fetch player statistics"""
        results = {}
        
        # Find game IDs for all matches
        for match in matches:
            if not match.game_id:
                match.game_id = self.find_game_id(match)
        
        # Fetch stats in batches
        matches_with_game_id = [m for m in matches if m.game_id]
        
        with ThreadPoolExecutor(max_workers=self.batch_size) as executor:
            future_to_match = {
                executor.submit(self.fetch_game_stats, match.game_id, match.date): match
                for match in matches_with_game_id
            }
            
            for future in as_completed(future_to_match):
                match = future_to_match[future]
                try:
                    players = future.result()
                    if players:
                        results[match.game_id] = players
                        self.save_player_stats_csv(players, match.game_id)
                except Exception as e:
                    logger.error(f"Error processing match {match.game_id}: {e}")
        
        return results
    
    def save_issues(self, output_path: str = "issues.json"):
        """Save issues to JSON file"""
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump({
                'issues': self.issues,
                'statistics': self.stats,
                'timestamp': datetime.now().isoformat()
            }, f, indent=2, ensure_ascii=False)
    
    def print_statistics(self):
        """Print current statistics"""
        print("\n=== Sportradar Player Stats Fetcher Statistics ===")
        print(f"Requests made: {self.stats['requests_made']}")
        print(f"Cache hits: {self.stats['cache_hits']}")
        print(f"Rate limit hits: {self.stats['rate_limit_hits']}")
        print(f"Errors: {self.stats['errors']}")
        print(f"Successful fetches: {self.stats['successful_fetches']}")
        print(f"Game IDs found: {self.stats['game_ids_found']}")
        print(f"Game IDs not found: {self.stats['game_ids_not_found']}")
        print(f"Total issues: {len(self.issues)}")
        print("=" * 50)
