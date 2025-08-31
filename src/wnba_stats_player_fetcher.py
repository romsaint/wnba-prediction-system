#!/usr/bin/env python3
"""
WNBA Stats API Player Fetcher

This module fetches WNBA player statistics directly from the official WNBA Stats API
without requiring R or wehoop package.
"""

import requests
import json
import pandas as pd
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import logging
from dataclasses import dataclass
import time

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class GameMatch:
    """Represents a WNBA game match"""
    date: str
    home_team: str
    away_team: str
    home_score: Optional[int] = None
    away_score: Optional[int] = None
    game_id: Optional[str] = None
    confidence: float = 0.0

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

class WNBAStatsPlayerFetcher:
    """Fetches WNBA player statistics using official WNBA Stats API"""
    
    def __init__(self, output_dir: str = "data/players_wnba_stats"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # WNBA Stats API base URL
        self.base_url = "https://stats.wnba.com/api"
        
        # Headers to mimic browser request
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Referer': 'https://stats.wnba.com/',
            'Origin': 'https://stats.wnba.com'
        }
        
        # Statistics tracking
        self.stats = {
            'game_ids_found': 0,
            'game_ids_not_found': 0,
            'successful_fetches': 0,
            'errors': 0,
            'total_matches': 0
        }
        
        # Issues tracking
        self.issues = []
        
        # Team name mapping for WNBA Stats API
        self.team_mapping = {
            'Los Angeles Sparks': 'LAS',
            'Washington Mystics': 'WAS',
            'Connecticut Sun': 'CON',
            'Atlanta Dream': 'ATL',
            'Minnesota Lynx': 'MIN',
            'Dallas Wings': 'DAL',
            'Seattle Storm': 'SEA',
            'Golden State Valkyries': 'GSW',
            'Indiana Fever': 'IND',
            'New York Liberty': 'NYL',
            'Phoenix Mercury': 'PHX',
            'Las Vegas Aces': 'LVA',
            'Chicago Sky': 'CHI'
        }
        
        # Reverse mapping
        self.reverse_team_mapping = {v: k for k, v in self.team_mapping.items()}
    
    def _make_request(self, url: str, params: Dict = None) -> Optional[Dict]:
        """Make HTTP request to WNBA Stats API"""
        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=30)
            response.raise_for_status()
            
            # Add delay to be respectful to the API
            time.sleep(1)
            
            return response.json()
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error for {url}: {e}")
            self.stats['errors'] += 1
            return None
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error for {url}: {e}")
            self.stats['errors'] += 1
            return None
    
    def find_game_id(self, match: GameMatch) -> Optional[str]:
        """Find game_id using WNBA Stats API scoreboard endpoint"""
        try:
            # Extract year from date
            year = pd.to_datetime(match.date).year
            
            # Format date for API (YYYY-MM-DD)
            formatted_date = pd.to_datetime(match.date).strftime('%Y-%m-%d')
            
            # Get scoreboard for the specific date
            scoreboard_url = f"{self.base_url}/scoreboard"
            params = {
                'GameDate': formatted_date,
                'LeagueID': '10',  # WNBA League ID
                'DayOffset': '0'
            }
            
            data = self._make_request(scoreboard_url, params)
            if not data or 'GameHeader' not in data:
                logger.warning(f"No scoreboard data for {formatted_date}")
                return None
            
            # Search for matching game
            home_team_abbr = self.team_mapping.get(match.home_team, match.home_team)
            away_team_abbr = self.team_mapping.get(match.away_team, match.away_team)
            
            for game in data['GameHeader']:
                home_team = game.get('HOME_TEAM_ABBREVIATION', '')
                away_team = game.get('VISITOR_TEAM_ABBREVIATION', '')
                
                if home_team == home_team_abbr and away_team == away_team_abbr:
                    game_id = game.get('GAME_ID')
                    if game_id:
                        match.game_id = game_id
                        match.confidence = 1.0
                        self.stats['game_ids_found'] += 1
                        logger.info(f"Found game_id {game_id} for {match.home_team} vs {match.away_team} on {match.date}")
                        return game_id
            
            # If not found, try alternative team names
            for game in data['GameHeader']:
                home_team = game.get('HOME_TEAM_NAME', '')
                away_team = game.get('VISITOR_TEAM_NAME', '')
                
                if (match.home_team.lower() in home_team.lower() and 
                    match.away_team.lower() in away_team.lower()):
                    game_id = game.get('GAME_ID')
                    if game_id:
                        match.game_id = game_id
                        match.confidence = 0.8
                        self.stats['game_ids_found'] += 1
                        logger.info(f"Found game_id {game_id} for {match.home_team} vs {match.away_team} on {match.date} (fuzzy match)")
                        return game_id
            
            # Not found
            self.stats['game_ids_not_found'] += 1
            self.issues.append({
                'type': 'game_id_not_found',
                'match': {
                    'date': match.date,
                    'home_team': match.home_team,
                    'away_team': match.away_team
                },
                'timestamp': datetime.now().isoformat()
            })
            logger.warning(f"Game ID not found for {match.home_team} vs {match.away_team} on {match.date}")
            return None
                
        except Exception as e:
            logger.error(f"Error finding game_id: {e}")
            self.stats['errors'] += 1
            return None
    
    def fetch_player_stats(self, game_id: str, game_date: str) -> Optional[List[PlayerStats]]:
        """Fetch player statistics for a specific game using WNBA Stats API"""
        try:
            # Get boxscore for the game
            boxscore_url = f"{self.base_url}/boxscoretraditionalv3"
            params = {
                'GameID': game_id,
                'StartPeriod': '0',
                'EndPeriod': '0',
                'StartRange': '0',
                'EndRange': '0',
                'RangeType': '0'
            }
            
            data = self._make_request(boxscore_url, params)
            if not data or 'PlayerStats' not in data:
                logger.error(f"No boxscore data for game_id {game_id}")
                return None
            
            return self._extract_player_stats(data, game_id, game_date)
                
        except Exception as e:
            logger.error(f"Error fetching player stats: {e}")
            self.stats['errors'] += 1
            return None
    
    def _extract_player_stats(self, boxscore_data: Dict, game_id: str, game_date: str) -> List[PlayerStats]:
        """Extract player statistics from WNBA Stats API boxscore data"""
        players = []
        
        try:
            # Get player stats from boxscore
            player_stats = boxscore_data.get('PlayerStats', [])
            
            for player_data in player_stats:
                try:
                    # Determine team info
                    team_abbr = player_data.get('TEAM_ABBREVIATION', '')
                    team_name = self.reverse_team_mapping.get(team_abbr, team_abbr)
                    
                    # Determine home/away
                    home_away = 'home' if player_data.get('HOME_TEAM', False) else 'away'
                    
                    # Create PlayerStats object
                    player = PlayerStats(
                        game_id=game_id,
                        game_date=game_date,
                        team_id=player_data.get('TEAM_ID', ''),
                        team_name=team_name,
                        opponent_id='',  # Will be filled later
                        opponent_name='',  # Will be filled later
                        home_away=home_away,
                        player_id=player_data.get('PLAYER_ID', ''),
                        player_name=player_data.get('PLAYER_NAME', ''),
                        starter=player_data.get('START_POSITION', '') != '',
                        position=player_data.get('START_POSITION', ''),
                        minutes=player_data.get('MIN', '0:00'),
                        points=player_data.get('PTS', 0),
                        rebounds=player_data.get('REB', 0),
                        assists=player_data.get('AST', 0),
                        steals=player_data.get('STL', 0),
                        blocks=player_data.get('BLK', 0),
                        turnovers=player_data.get('TO', 0),
                        field_goals_made=player_data.get('FGM', 0),
                        field_goals_attempted=player_data.get('FGA', 0),
                        three_points_made=player_data.get('FG3M', 0),
                        three_points_attempted=player_data.get('FG3A', 0),
                        free_throws_made=player_data.get('FTM', 0),
                        free_throws_attempted=player_data.get('FTA', 0),
                        field_goal_pct=player_data.get('FG_PCT', 0.0),
                        three_point_pct=player_data.get('FG3_PCT', 0.0),
                        free_throw_pct=player_data.get('FT_PCT', 0.0),
                        plus_minus=player_data.get('PLUS_MINUS', 0)
                    )
                    players.append(player)
                    
                except Exception as e:
                    logger.error(f"Error extracting player stats: {e}")
                    continue
            
            # Fill opponent info
            for player in players:
                if player.home_away == 'home':
                    # Find away team
                    away_players = [p for p in players if p.home_away == 'away']
                    if away_players:
                        player.opponent_name = away_players[0].team_name
                else:
                    # Find home team
                    home_players = [p for p in players if p.home_away == 'home']
                    if home_players:
                        player.opponent_name = home_players[0].team_name
            
            self.stats['successful_fetches'] += 1
            logger.info(f"Extracted {len(players)} player records for game_id {game_id}")
            
        except Exception as e:
            logger.error(f"Error extracting player stats from boxscore: {e}")
            self.stats['errors'] += 1
        
        return players
    
    def save_player_stats_csv(self, players: List[PlayerStats], game_id: str):
        """Save player statistics to CSV file"""
        if not players:
            return
        
        csv_path = self.output_dir / f"{game_id}.csv"
        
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
        logger.info(f"Saved player stats to {csv_path}")
    
    def process_matches(self, matches: List[GameMatch]) -> Dict[str, List[PlayerStats]]:
        """Process a list of matches and fetch player statistics"""
        results = {}
        
        self.stats['total_matches'] = len(matches)
        
        for i, match in enumerate(matches, 1):
            logger.info(f"Processing match {i}/{len(matches)}: {match.home_team} vs {match.away_team} on {match.date}")
            
            # Find game_id
            game_id = self.find_game_id(match)
            if not game_id:
                continue
            
            # Fetch player stats
            players = self.fetch_player_stats(game_id, match.date)
            if players:
                # Save to CSV
                self.save_player_stats_csv(players, game_id)
                results[game_id] = players
        
        return results
    
    def save_issues(self, output_path: str = "data/wnba_stats_issues.json"):
        """Save issues to JSON file"""
        issues_path = Path(output_path)
        issues_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(issues_path, 'w', encoding='utf-8') as f:
            json.dump(self.issues, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Saved {len(self.issues)} issues to {issues_path}")
    
    def print_statistics(self):
        """Print processing statistics"""
        print("\n" + "="*60)
        print("📊 WNBA STATS API PLAYER FETCHER STATISTICS")
        print("="*60)
        print(f"Total matches processed: {self.stats['total_matches']}")
        print(f"Game IDs found: {self.stats['game_ids_found']}")
        print(f"Game IDs not found: {self.stats['game_ids_not_found']}")
        print(f"Successful fetches: {self.stats['successful_fetches']}")
        print(f"Errors: {self.stats['errors']}")
        print(f"Success rate: {self.stats['successful_fetches']/max(1, self.stats['total_matches'])*100:.1f}%")
        print("="*60)
