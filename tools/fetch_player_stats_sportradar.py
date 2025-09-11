#!/usr/bin/env python3
"""
Fetch Player Statistics from Sportradar API
Uses real game IDs from our dataset to get player stats
"""

import pandas as pd
import requests
import json
import time
from pathlib import Path
import logging
from datetime import datetime
from typing import Dict, List, Optional
import os

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SportradarPlayerStatsFetcher:
    """Fetch player statistics from Sportradar API"""
    
    def __init__(self):
        self.api_key = os.getenv('SPORTRADAR_API_KEY')
        if not self.api_key:
            raise ValueError("SPORTRADAR_API_KEY environment variable not set")
        
        self.base_url = "https://api.sportradar.com/wnba/trial/v8/en"
        self.output_dir = Path("data/player_stats")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Rate limiting (faster with upgraded API key)
        self.requests_per_second = 2.0  # 2 requests per second
        self.last_request_time = 0
        # Simple on-disk cache for game summaries to avoid repeated API calls
        self.cache_dir = self.output_dir / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    def _rate_limit(self):
        """Implement rate limiting"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        if time_since_last < (1.0 / self.requests_per_second):
            sleep_time = (1.0 / self.requests_per_second) - time_since_last
            time.sleep(sleep_time)
        self.last_request_time = time.time()
    
    def fetch_game_boxscore(self, game_id: str, bypass_cache: bool = False,
                            fallback_date: Optional[str] = None,
                            fallback_home_team: Optional[str] = None,
                            fallback_away_team: Optional[str] = None) -> Optional[Dict]:
        """Fetch game summary (player stats).
        If bypass_cache=True, do not read/write disk cache.
        If a 404 is encountered, optionally resolve real Sportradar game id via schedule
        using fallback_date (YYYY-MM-DD), fallback_home_team, fallback_away_team.
        """
        cache_path = self.cache_dir / f"{game_id}.json"
        if not bypass_cache and cache_path.exists():
            try:
                with open(cache_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass

        # Use summary endpoint instead of boxscore for player statistics
        url = f"{self.base_url}/games/{game_id}/summary.json?api_key={self.api_key}"

        max_retries = 4
        backoff = 0.5
        for attempt in range(1, max_retries + 1):
            self._rate_limit()
            try:
                logger.info(f"GET {url}")
                response = requests.get(url, timeout=20)
                status = response.status_code
                if status == 200:
                    data = response.json()
                    if not bypass_cache:
                        try:
                            with open(cache_path, 'w', encoding='utf-8') as f:
                                json.dump(data, f)
                        except Exception:
                            pass
                    logger.info(f"Fetched summary for game {game_id} (cached)")
                    return data
                if status == 404:
                    logger.warning(f"Game {game_id} not found (404)")
                    try:
                        logger.debug(f"Response body (404): {response.text[:1000]}")
                    except Exception:
                        pass
                    # Optional fallback: resolve via schedule by date and team names
                    if fallback_date and fallback_home_team and fallback_away_team:
                        resolved_id = self.find_game_id_by_date_and_teams(
                            date_str=fallback_date,
                            home_name=fallback_home_team,
                            away_name=fallback_away_team
                        )
                        if resolved_id and resolved_id != game_id:
                            logger.info(f"Resolved real game_id via schedule: {game_id} -> {resolved_id}")
                            # Try once with resolved id (no recursive fallback)
                            return self.fetch_game_boxscore(resolved_id, bypass_cache=bypass_cache)
                    return None
                if status == 403:
                    logger.error(f"Access denied for game {game_id} (403) - check API key")
                    return None
                if status == 429:
                    # Respect Retry-After if provided
                    retry_after = response.headers.get('Retry-After')
                    if retry_after:
                        try:
                            sleep_s = float(retry_after)
                        except Exception:
                            sleep_s = backoff
                    else:
                        sleep_s = backoff
                    logger.warning(f"Rate limited (429) for game {game_id}, attempt {attempt}/{max_retries}, sleeping {sleep_s:.2f}s")
                    time.sleep(sleep_s)
                    backoff = min(backoff * 2.0, 8.0)
                    continue
                if 500 <= status < 600:
                    logger.warning(f"Server error {status} for game {game_id}, attempt {attempt}/{max_retries}")
                    time.sleep(backoff)
                    backoff = min(backoff * 2.0, 8.0)
                    continue
                try:
                    body_snippet = response.text[:500]
                except Exception:
                    body_snippet = "<no body>"
                logger.warning(f"Failed to fetch game {game_id}: {status} body={body_snippet}")
                return None
            except requests.exceptions.Timeout:
                logger.error(f"Timeout fetching game {game_id}, attempt {attempt}/{max_retries}")
                time.sleep(backoff)
                backoff = min(backoff * 2.0, 8.0)
            except Exception as e:
                logger.error(f"Error fetching game {game_id}: {e}")
                time.sleep(backoff)
                backoff = min(backoff * 2.0, 8.0)
        logger.error(f"Exhausted retries for game {game_id}")
        return None

    def find_game_id_by_date_and_teams(self, date_str: str, home_name: str, away_name: str) -> Optional[str]:
        """Resolve Sportradar game.id using Daily Schedule by date and team names.
        date_str must be YYYY-MM-DD. Team names compared case-insensitively by substring.
        """
        try:
            y, m, d = date_str.split("-")
            endpoint = f"games/{y}/{m}/{d}/schedule.json"
            url = f"{self.base_url}/{endpoint}?api_key={self.api_key}"
            self._rate_limit()
            logger.info(f"GET {url}")
            r = requests.get(url, timeout=20)
            logger.info(f"GET {url} -> {r.status_code}")
            if r.status_code != 200:
                try:
                    logger.debug(f"Schedule response body: {r.text[:1000]}")
                except Exception:
                    pass
                return None
            data = r.json()
            games = data.get('games', [])
            hn = (home_name or '').lower()
            an = (away_name or '').lower()
            for g in games:
                home = (g.get('home', {}) or {}).get('name', '')
                away = (g.get('away', {}) or {}).get('name', '')
                if home and away:
                    if hn in home.lower() and an in away.lower():
                        return g.get('id') or g.get('game', {}).get('id') or g.get('game_id')
                    if hn in away.lower() and an in home.lower():
                        return g.get('id') or g.get('game', {}).get('id') or g.get('game_id')
            return None
        except Exception as e:
            logger.warning(f"Failed to resolve game id via schedule for {date_str} {home_name} vs {away_name}: {e}")
            return None
    
    def parse_player_stats(self, summary_data: Dict, game_id: str) -> List[Dict]:
        """Parse player statistics from summary data"""
        player_stats = []
        
        try:
            # Extract game info
            scheduled = summary_data.get('scheduled', '')
            home_team = summary_data.get('home', {}).get('name', '')
            away_team = summary_data.get('away', {}).get('name', '')
            
            # Parse home team players
            home_players = summary_data.get('home', {}).get('players', [])
            for player in home_players:
                if 'statistics' in player:
                    stats = player['statistics']
                    player_data = {
                        'game_id': game_id,
                        'scheduled': scheduled,
                        'home_team': home_team,
                        'away_team': away_team,
                        'team': home_team,
                        'player_id': player.get('id', ''),
                        'player_name': player.get('full_name', ''),
                        'jersey_number': player.get('jersey_number', ''),
                        'position': player.get('position', ''),
                        'starter': player.get('starter', False),
                        'minutes': stats.get('minutes', '0:00'),
                        'field_goals_made': stats.get('field_goals_made', 0),
                        'field_goals_attempted': stats.get('field_goals_att', 0),
                        'field_goal_percentage': stats.get('field_goals_pct', 0.0),
                        'three_points_made': stats.get('three_points_made', 0),
                        'three_points_attempted': stats.get('three_points_att', 0),
                        'three_point_percentage': stats.get('three_points_pct', 0.0),
                        'two_points_made': stats.get('two_points_made', 0),
                        'two_points_attempted': stats.get('two_points_att', 0),
                        'two_point_percentage': stats.get('two_points_pct', 0.0),
                        'free_throws_made': stats.get('free_throws_made', 0),
                        'free_throws_attempted': stats.get('free_throws_att', 0),
                        'free_throw_percentage': stats.get('free_throws_pct', 0.0),
                        'rebounds': stats.get('rebounds', 0),
                        'offensive_rebounds': stats.get('offensive_rebounds', 0),
                        'defensive_rebounds': stats.get('defensive_rebounds', 0),
                        'assists': stats.get('assists', 0),
                        'steals': stats.get('steals', 0),
                        'blocks': stats.get('blocks', 0),
                        'turnovers': stats.get('turnovers', 0),
                        'personal_fouls': stats.get('personal_fouls', 0),
                        'points': stats.get('points', 0),
                        'plus_minus': stats.get('plus_minus', 0)
                    }
                    player_stats.append(player_data)
            
            # Parse away team players
            away_players = summary_data.get('away', {}).get('players', [])
            for player in away_players:
                if 'statistics' in player:
                    stats = player['statistics']
                    player_data = {
                        'game_id': game_id,
                        'scheduled': scheduled,
                        'home_team': home_team,
                        'away_team': away_team,
                        'team': away_team,
                        'player_id': player.get('id', ''),
                        'player_name': player.get('full_name', ''),
                        'jersey_number': player.get('jersey_number', ''),
                        'position': player.get('position', ''),
                        'starter': player.get('starter', False),
                        'minutes': stats.get('minutes', '0:00'),
                        'field_goals_made': stats.get('field_goals_made', 0),
                        'field_goals_attempted': stats.get('field_goals_att', 0),
                        'field_goal_percentage': stats.get('field_goals_pct', 0.0),
                        'three_points_made': stats.get('three_points_made', 0),
                        'three_points_attempted': stats.get('three_points_att', 0),
                        'three_point_percentage': stats.get('three_points_pct', 0.0),
                        'two_points_made': stats.get('two_points_made', 0),
                        'two_points_attempted': stats.get('two_points_att', 0),
                        'two_point_percentage': stats.get('two_points_pct', 0.0),
                        'free_throws_made': stats.get('free_throws_made', 0),
                        'free_throws_attempted': stats.get('free_throws_att', 0),
                        'free_throw_percentage': stats.get('free_throws_pct', 0.0),
                        'rebounds': stats.get('rebounds', 0),
                        'offensive_rebounds': stats.get('offensive_rebounds', 0),
                        'defensive_rebounds': stats.get('defensive_rebounds', 0),
                        'assists': stats.get('assists', 0),
                        'steals': stats.get('steals', 0),
                        'blocks': stats.get('blocks', 0),
                        'turnovers': stats.get('turnovers', 0),
                        'personal_fouls': stats.get('personal_fouls', 0),
                        'points': stats.get('points', 0),
                        'plus_minus': stats.get('plus_minus', 0)
                    }
                    player_stats.append(player_data)
            
            logger.info(f"Parsed {len(player_stats)} player records for game {game_id}")
            
        except Exception as e:
            logger.error(f"Error parsing player stats for game {game_id}: {e}")
        
        return player_stats
    
    def fetch_all_player_stats(self, since_year: int = 2022, max_games: Optional[int] = None) -> pd.DataFrame:
        """Fetch player stats for all games in our dataset since a given season"""
        # Load our real matches dataset
        matches_path = Path("data/parquet/matches/wnba_real_matches.parquet")
        if not matches_path.exists():
            logger.error("Real matches dataset not found. Run create_real_wnba_dataset.py first.")
            return pd.DataFrame()
        
        df = pd.read_parquet(matches_path)
        logger.info(f"Loaded {len(df)} games from dataset")
        
        # Filter by season boundary to control scope
        recent_games = df[df['season'] >= since_year].copy()
        if max_games:
            recent_games = recent_games.head(max_games)
        
        logger.info(f"Will fetch player stats for {len(recent_games)} recent games")
        
        all_player_stats = []
        successful_games = 0
        failed_games = 0
        
        for idx, game in recent_games.iterrows():
            game_id = game['game_id']
            logger.info(f"Processing game {idx+1}/{len(recent_games)}: {game['home_team_name']} vs {game['away_team_name']}")
            
            # Fetch boxscore
            boxscore = self.fetch_game_boxscore(game_id)
            
            if boxscore:
                # Parse player stats
                player_stats = self.parse_player_stats(boxscore, game_id)
                if player_stats:
                    all_player_stats.extend(player_stats)
                    successful_games += 1
                else:
                    failed_games += 1
            else:
                failed_games += 1
            
            # Progress update
            if (idx + 1) % 10 == 0:
                logger.info(f"Progress: {idx+1}/{len(recent_games)} games processed")
        
        logger.info(f"Completed: {successful_games} successful, {failed_games} failed")
        
        if all_player_stats:
            # Create DataFrame
            player_df = pd.DataFrame(all_player_stats)
            
            # Save to file
            output_path = self.output_dir / "wnba_player_stats.parquet"
            player_df.to_parquet(output_path, index=False)
            logger.info(f"Saved {len(player_df)} player records to {output_path}")
            
            return player_df
        else:
            logger.warning("No player stats collected")
            return pd.DataFrame()

def main():
    """Main execution function"""
    try:
        fetcher = SportradarPlayerStatsFetcher()
        
        print("[BASKETBALL] Fetching WNBA Player Statistics from Sportradar API")
        print("=" * 60)
        
        # Fetch all games since 2022 (may take time due to rate limiting)
        print("Fetching all games since 2022...")
        df = fetcher.fetch_all_player_stats(since_year=2022, max_games=None)
        
        if not df.empty:
            print(f"\n[SUCCESS] Successfully fetched player statistics!")
            print(f"[INFO] Total player records: {len(df)}")
            print(f"[GAMES] Games processed: {df['game_id'].nunique()}")
            print(f"[PLAYERS] Players: {df['player_name'].nunique()}")
            print(f"[SAVE] Saved to: {fetcher.output_dir}")
        else:
            print("[ERROR] Failed to fetch player statistics")
            
    except ValueError as e:
        print(f"[ERROR] Configuration error: {e}")
        print("Please set SPORTRADAR_API_KEY environment variable")
    except Exception as e:
        print(f"[ERROR] Error: {e}")

if __name__ == "__main__":
    main()
