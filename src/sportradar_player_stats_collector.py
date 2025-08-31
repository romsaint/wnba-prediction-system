#!/usr/bin/env python3
"""
Sportradar Player Stats Collector for WNBA
Collects player boxscore data strictly by game_id, not by "last X days"
"""

import json
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import pandas as pd
import requests

logger = logging.getLogger(__name__)

class SportradarPlayerStatsCollector:
    """Collects player stats from Sportradar API by game_id"""
    
    def __init__(self, api_key: str, rate_delay_ms: int = 250, cache_dir: str = "data/cache/sportradar"):
        self.api_key = api_key
        self.rate_delay_ms = rate_delay_ms
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Create subdirectories
        (self.cache_dir / "schedules").mkdir(exist_ok=True)
        (self.cache_dir / "games").mkdir(exist_ok=True)
        
        # Setup logging
        self.log_file = Path("reports/upcoming/_logs/sportradar_requests.log")
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Stats tracking
        self.stats = {
            'cache_hits': 0,
            'cache_misses': 0,
            'api_calls': 0,
            'total_games': 0,
            'total_game_ids': 0
        }
    
    def _log_request(self, url: str, status: str, response_time: float):
        """Log API request details"""
        safe_url = url.replace(self.api_key, "***")
        log_entry = f"{datetime.now().isoformat()},{safe_url},{status},{response_time:.3f}\n"
        
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(log_entry)
    
    def _rate_limit(self):
        """Apply rate limiting"""
        time.sleep(self.rate_delay_ms / 1000.0)
    
    def _make_request(self, url: str) -> Optional[Dict]:
        """Make rate-limited API request with caching"""
        start_time = time.time()
        
        # Check cache first
        cache_key = url.replace(self.api_key, "***").replace("/", "_").replace("?", "_")
        cache_file = self.cache_dir / f"{cache_key}.json"
        
        logger.info(f"Making request to: {url}")
        logger.info(f"Cache file: {cache_file}")
        
        if cache_file.exists():
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                self.stats['cache_hits'] += 1
                self._log_request(url, "CACHE_HIT", time.time() - start_time)
                logger.info("Using cached data")
                return data
            except Exception as e:
                logger.warning(f"Failed to read cache: {e}")
        
        # Make API request
        self._rate_limit()
        try:
            logger.info("Making fresh API request...")
            response = requests.get(url, timeout=30)
            logger.info(f"Response status: {response.status_code}")
            
            if response.status_code != 200:
                logger.error(f"API returned status {response.status_code}: {response.text}")
                return None
            
            response.raise_for_status()
            data = response.json()
            
            logger.info(f"Response data type: {type(data)}")
            if isinstance(data, dict):
                logger.info(f"Response keys: {list(data.keys())}")
            
            # Cache response
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
            
            self.stats['cache_misses'] += 1
            self.stats['api_calls'] += 1
            self._log_request(url, "SUCCESS", time.time() - start_time)
            
            return data
            
        except Exception as e:
            self._log_request(url, f"ERROR:{str(e)}", time.time() - start_time)
            logger.error(f"API request failed: {e}")
            return None
    
    def get_team_hierarchy(self) -> Dict[str, str]:
        """Get team hierarchy from Sportradar"""
        url = f"https://api.sportradar.com/wnba/trial/v8/en/league/hierarchy.json?api_key={self.api_key}"
        logger.info(f"Requesting team hierarchy from: {url}")
        
        data = self._make_request(url)
        
        if not data:
            logger.error("No data returned from team hierarchy API")
            return {}
        
        logger.info(f"Team hierarchy response keys: {list(data.keys()) if isinstance(data, dict) else 'Not a dict'}")
        
        teams = {}
        try:
            conferences = data.get('conferences', [])
            logger.info(f"Number of conferences: {len(conferences)}")
            
            for i, conference in enumerate(conferences):
                conf_name = conference.get('name', 'Unknown')
                logger.info(f"Processing conference {i+1}: {conf_name}")
                
                # Check if teams are directly in conference
                teams_in_conf = conference.get('teams', [])
                if teams_in_conf:
                    logger.info(f"  Teams directly in conference: {len(teams_in_conf)}")
                    for k, team in enumerate(teams_in_conf):
                        team_id = team.get('id')
                        team_name = team.get('name')
                        logger.info(f"    Team {k+1}: id={team_id}, name={team_name}")
                        
                        if team_id and team_name:
                            teams[team_name] = team_id
                            logger.info(f"    -> Added: {team_name} -> {team_id}")
                        else:
                            logger.warning(f"    -> Skipped: missing id or name")
                
                # Check divisions if they exist
                divisions = conference.get('divisions', [])
                logger.info(f"  Number of divisions: {len(divisions)}")
                
                for j, division in enumerate(divisions):
                    div_name = division.get('name', 'Unknown')
                    logger.info(f"  Processing division {j+1}: {div_name}")
                    
                    team_list = division.get('teams', [])
                    logger.info(f"    Number of teams: {len(team_list)}")
                    
                    for k, team in enumerate(team_list):
                        team_id = team.get('id')
                        team_name = team.get('name')
                        logger.info(f"    Team {k+1}: id={team_id}, name={team_name}")
                        
                        if team_id and team_name:
                            teams[team_name] = team_id
                            logger.info(f"    -> Added: {team_name} -> {team_id}")
                        else:
                            logger.warning(f"    -> Skipped: missing id or name")
                            
        except Exception as e:
            logger.error(f"Error parsing hierarchy: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
        
        logger.info(f"Total teams found: {len(teams)}")
        if teams:
            logger.info(f"Team names: {list(teams.keys())}")
        
        return teams
    
    def get_team_id_from_name(self, team_name: str) -> Optional[str]:
        """Get team ID from team name using mapping file"""
        try:
            import json
            mapping_file = Path("mappings/teams_sportradar.json")
            
            if not mapping_file.exists():
                logger.warning(f"Team mapping file not found: {mapping_file}")
                return None
            
            with open(mapping_file, 'r', encoding='utf-8') as f:
                mappings = json.load(f)
            
            # First try exact match
            if team_name in mappings:
                return mappings[team_name]['team_id']
            
            # Then try aliases
            for full_name, mapping in mappings.items():
                if team_name in mapping.get('aliases', []):
                    return mapping['team_id']
            
            logger.warning(f"Team '{team_name}' not found in mappings")
            return None
            
        except Exception as e:
            logger.error(f"Error reading team mappings: {e}")
            return None
    
    def get_season_schedule(self, season: str, team_id: str) -> Optional[Dict]:
        """Get season schedule for a specific team using correct endpoint"""
        # Use the correct endpoint: /teams/{team_id}/schedule.json
        url = f"https://api.sportradar.com/wnba/trial/v8/en/teams/{team_id}/schedule.json?api_key={self.api_key}"
        data = self._make_request(url)
        
        if not data:
            logger.warning(f"Team schedule endpoint not available for team {team_id}")
            # Fallback: return empty schedule to indicate we need to use local data
            return {'games': []}
        
        # Return the schedule data directly
        return data
    
    def get_local_game_data(self, target_dates: List[Tuple[str, str, str]], 
                           local_matches_df: pd.DataFrame) -> List[Dict]:
        """Get game data from local matches DataFrame when API is not available"""
        local_games = []
        
        for target_date, home_team, away_team in target_dates:
            # Find matching games in local data
            target_dt = pd.to_datetime(target_date)
            
            # Look for games within ±1 day
            mask = (
                ((local_matches_df['home_team'] == home_team) & 
                 (local_matches_df['away_team'] == away_team)) |
                ((local_matches_df['home_team'] == away_team) & 
                 (local_matches_df['away_team'] == home_team))
            ) & (
                (local_matches_df['date'] >= target_dt - pd.Timedelta(days=1)) &
                (local_matches_df['date'] <= target_dt + pd.Timedelta(days=1))
            )
            
            matching_games = local_matches_df[mask]
            
            for _, game in matching_games.iterrows():
                local_games.append({
                    'id': f"local_{game.name}",  # Use DataFrame index as local ID
                    'scheduled': game['date'].strftime('%Y-%m-%d'),
                    'home': {'id': home_team, 'name': home_team},
                    'away': {'id': away_team, 'name': away_team},
                    'local_data': True
                })
        
        return local_games
    
    def find_game_id(self, target_date: str, home_team_id: str, away_team_id: str, 
                     season: str, team_schedules: Dict[str, Dict]) -> Optional[str]:
        """Find game_id for a specific match using team schedules"""
        target_dt = pd.to_datetime(target_date)
        
        # Check both teams' schedules
        for team_id in [home_team_id, away_team_id]:
            if team_id not in team_schedules:
                continue
            
            schedule = team_schedules[team_id]
            for game in schedule.get('games', []):
                game_date = pd.to_datetime(game.get('scheduled'))
                game_home = game.get('home', {}).get('id')
                game_away = game.get('away', {}).get('id')
                
                # Check if this is the right match
                if (game_home == home_team_id and game_away == away_team_id) or \
                   (game_home == away_team_id and game_away == home_team_id):
                    
                    # Check date tolerance (±12 hours as per documentation)
                    date_diff = abs((game_date - target_dt).total_seconds() / 3600)
                    if date_diff <= 12:
                        return game.get('id')
        
        return None
    
    def get_game_boxscore(self, game_id: str) -> Optional[Dict]:
        """Get game boxscore from Sportradar"""
        # Try boxscore first, fallback to summary
        urls = [
            f"https://api.sportradar.com/wnba/trial/v8/en/games/{game_id}/boxscore.json?api_key={self.api_key}",
            f"https://api.sportradar.com/wnba/trial/v8/en/games/{game_id}/summary.json?api_key={self.api_key}"
        ]
        
        for url in urls:
            data = self._make_request(url)
            if data:
                return data
        
        return None
    
    def parse_player_stats(self, boxscore_data: Dict, game_id: str, target_team_id: str) -> List[Dict]:
        """Parse player stats from boxscore data"""
        players = []
        
        # Determine if target team is home or away
        home_team_id = boxscore_data.get('home', {}).get('id')
        away_team_id = boxscore_data.get('away', {}).get('id')
        
        if target_team_id == home_team_id:
            team_data = boxscore_data.get('home', {})
            home_away = 'home'
            opponent_id = away_team_id
            opponent_name = boxscore_data.get('away', {}).get('name', '')
        elif target_team_id == away_team_id:
            team_data = boxscore_data.get('away', {})
            home_away = 'away'
            opponent_id = home_team_id
            opponent_name = boxscore_data.get('home', {}).get('name', '')
        else:
            return []
        
        team_name = team_data.get('name', '')
        game_date = boxscore_data.get('scheduled', '')
        
        # Parse player statistics
        for player in team_data.get('players', []):
            if not player.get('played', False):
                continue
            
            stats = player.get('statistics', {})
            
            player_data = {
                'game_id': game_id,
                'game_date_utc': game_date,
                'team_id': target_team_id,
                'team_name': team_name,
                'opponent_id': opponent_id,
                'opponent_name': opponent_name,
                'home_away': home_away,
                'player_id': player.get('id', ''),
                'player_name': player.get('full_name', ''),
                'starter': player.get('starter', False),
                'position': player.get('position', ''),
                'MIN': stats.get('minutes', 0),
                'PTS': stats.get('points', 0),
                'REB': stats.get('rebounds', 0),
                'AST': stats.get('assists', 0),
                'STL': stats.get('steals', 0),
                'BLK': stats.get('blocks', 0),
                'TOV': stats.get('turnovers', 0),
                'FGM': stats.get('field_goals_made', 0),
                'FGA': stats.get('field_goals_attempted', 0),
                'TPM': stats.get('three_points_made', 0),
                'TPA': stats.get('three_points_attempted', 0),
                'FTM': stats.get('free_throws_made', 0),
                'FTA': stats.get('free_throws_attempted', 0),
                'FG_PCT': stats.get('field_goals_percentage', 0),
                'TP_PCT': stats.get('three_points_percentage', 0),
                'FT_PCT': stats.get('free_throws_percentage', 0),
                'PLUS_MINUS': stats.get('plus_minus', 0)
            }
            
            players.append(player_data)
        
        return players
    
    def collect_team_stats(self, team_name: str, target_dates: List[Tuple[str, str, str]], 
                           season: str = "2025", local_matches_df: Optional[pd.DataFrame] = None) -> Tuple[List[Dict], List[str]]:
        """Collect player stats for a team over specific dates"""
        # Get team ID using mapping
        team_id = self.get_team_id_from_name(team_name)
        
        if not team_id:
            logger.warning(f"Team {team_name} not found in mappings")
            return [], []
        
        # Get team schedule for this team
        schedule = self.get_season_schedule(season, team_id)
        
        # If no API schedule available, use local data
        if not schedule or not schedule.get('games'):
            if local_matches_df is not None:
                logger.info(f"Using local data for {team_name} since API schedule not available")
                local_games = self.get_local_game_data(target_dates, local_matches_df)
                schedule = {'games': local_games}
            else:
                logger.warning(f"No schedule found for {team_name} in season {season} and no local data provided")
                return [], []
        
        team_schedules = {team_id: schedule}
        
        # Find game_ids for target dates
        game_ids = []
        for target_date, home_team, away_team in target_dates:
            home_id = self.get_team_id_from_name(home_team)
            away_id = self.get_team_id_from_name(away_team)
            
            if not home_id or not away_id:
                logger.warning(f"Could not resolve team IDs for {home_team} vs {away_team}")
                continue
            
            game_id = self.find_game_id(target_date, home_id, away_id, season, team_schedules)
            if game_id:
                game_ids.append(game_id)
                logger.info(f"Found game_id {game_id} for {home_team} vs {away_team} on {target_date}")
            else:
                logger.warning(f"No game_id found for {home_team} vs {away_team} on {target_date}")
        
        # Collect boxscore data
        all_players = []
        for game_id in game_ids:
            # Check if this is a local game
            if game_id.startswith('local_'):
                # For local games, we can't get boxscore from API, so skip
                logger.info(f"Skipping local game {game_id} - no boxscore data available")
                continue
                
            boxscore = self.get_game_boxscore(game_id)
            if boxscore:
                players = self.parse_player_stats(boxscore, game_id, team_id)
                all_players.extend(players)
                logger.info(f"Collected stats for {len(players)} players from game {game_id}")
            else:
                logger.warning(f"No boxscore data available for game {game_id}")
        
        self.stats['total_games'] += len(target_dates)
        self.stats['total_game_ids'] += len(game_ids)
        
        return all_players, game_ids
    
    def generate_summary_stats(self, players_data: List[Dict]) -> List[Dict]:
        """Generate summary statistics from raw player data"""
        if not players_data:
            return []
        
        df = pd.DataFrame(players_data)
        
        # Group by player and aggregate
        summary = df.groupby(['player_id', 'player_name']).agg({
            'game_id': 'count',  # GP
            'MIN': ['mean', 'sum'],
            'PTS': ['mean', 'sum'],
            'REB': ['mean', 'sum'],
            'AST': ['mean', 'sum'],
            'STL': ['mean', 'sum'],
            'BLK': ['mean', 'sum'],
            'TOV': ['mean', 'sum'],
            'FG_PCT': 'mean',
            'TP_PCT': 'mean',
            'FT_PCT': 'mean',
            'PLUS_MINUS': 'mean'
        }).reset_index()
        
        # Flatten column names
        summary.columns = [
            'player_id', 'player_name', 'GP', 
            'MIN_avg', 'MIN_sum', 'PTS_avg', 'PTS_sum', 'REB_avg', 'REB_sum',
            'AST_avg', 'AST_sum', 'STL_avg', 'STL_sum', 'BLK_avg', 'BLK_sum',
            'TOV_avg', 'TOV_sum', 'FG_PCT', 'TP_PCT', 'FT_PCT', 'PLUS_MINUS_avg'
        ]
        
        # Sort by PTS_avg descending
        summary = summary.sort_values('PTS_avg', ascending=False)
        
        return summary.to_dict('records')
    
    def save_player_stats(self, players_data: List[Dict], summary_data: List[Dict], 
                         output_file: str, summary_file: str):
        """Save player stats to CSV files"""
        if players_data:
            df = pd.DataFrame(players_data)
            df.to_csv(output_file, index=False)
        
        if summary_data:
            df_summary = pd.DataFrame(summary_data)
            df_summary.to_csv(summary_file, index=False)
    
    def print_stats(self):
        """Print collection statistics"""
        logger.info(f"Collection completed:")
        logger.info(f"  Cache hits: {self.stats['cache_hits']}")
        logger.info(f"  Cache misses: {self.stats['cache_misses']}")
        logger.info(f"  API calls: {self.stats['api_calls']}")
        logger.info(f"  Total games: {self.stats['total_games']}")
        logger.info(f"  Total game IDs: {self.stats['total_game_ids']}")
