#!/usr/bin/env python3
"""
Unified Boxscore Client for WNBA Data Pipeline
Fetches fresh, accurate player-level and team-level stats for each game.
Primary: Sportradar API
Fallback: ESPN API
"""

import requests
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import pandas as pd
import time
import os

# Import optimized Sportradar client
try:
    from .optimized_sportradar_client import OptimizedSportradarClient
except ImportError:
    from src.providers.optimized_sportradar_client import OptimizedSportradarClient

logger = logging.getLogger(__name__)

class BoxscoreClient:
    """Unified client for fetching boxscore data from multiple sources"""
    
    def __init__(self, cache_dir: str = "data/cache/boxscores"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # API keys and toggles
        self.sportradar_key = os.getenv('SPORTRADAR_API_KEY')
        self.espn_key = os.getenv('ESPN_API_KEY')  # Optional
        self.espn_only = os.getenv('ESPN_ONLY', '0') == '1' or os.getenv('SPORTRADAR_DISABLED', '0') == '1'
        
        # Initialize optimized Sportradar client unless disabled
        self.optimized_sportradar = None
        if not self.espn_only and self.sportradar_key:
            self.optimized_sportradar = OptimizedSportradarClient()
        
        # Rate limiting (align with Sportradar trial limits ~1.1s)
        self.last_request_time = 0
        try:
            min_interval_ms = float(os.getenv('SPORTRADAR_MIN_INTERVAL_MS', '1100'))
        except Exception:
            min_interval_ms = 1100.0
        self.min_request_interval = max(0.0, min_interval_ms / 1000.0)
        
        # Failed fetches log
        self.failed_log_path = Path("logs/boxscore_failed.log")
        self.failed_log_path.parent.mkdir(exist_ok=True)
        
        logger.info(f"BoxscoreClient initialized with cache_dir: {self.cache_dir}")
        if self.optimized_sportradar:
            logger.info("Using optimized Sportradar client for reduced API calls")
        if self.espn_only:
            logger.info("ESPN_ONLY mode enabled: Sportradar is disabled for this client instance")
    
    def _rate_limit(self):
        """Ensure we don't exceed rate limits"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        if time_since_last < self.min_request_interval:
            time.sleep(self.min_request_interval - time_since_last)
        self.last_request_time = time.time()
    
    def _log_failed_fetch(self, game_id: str, source: str, error: str):
        """Log failed fetch attempts"""
        with open(self.failed_log_path, 'a', encoding='utf-8') as f:
            f.write(f"{datetime.now().isoformat()} | {game_id} | {source} | {error}\n")
    
    def _is_fresh_cache(self, cache_file: Path, max_age_hours: int = 24) -> bool:
        """Check if cache file is fresh enough"""
        if not cache_file.exists():
            return False
        
        file_age = datetime.now() - datetime.fromtimestamp(cache_file.stat().st_mtime)
        return file_age < timedelta(hours=max_age_hours)
    
    def _is_upcoming_game(self, game_date: str) -> bool:
        """Check if game is upcoming (today or future)"""
        try:
            game_dt = datetime.fromisoformat(game_date.replace('Z', '+00:00'))
            today = datetime.now().date()
            return game_dt.date() >= today
        except Exception:
            return False
    
    def _fetch_sportradar_boxscore(self, game_id: str) -> Optional[Dict]:
        """Fetch boxscore from Sportradar API using optimized client"""
        if self.espn_only:
            logger.info("ESPN_ONLY mode: skipping Sportradar fetch")
            return None
        if not self.sportradar_key:
            logger.warning("No Sportradar API key available")
            return None
        
        # Use optimized client if available
        if self.optimized_sportradar:
            try:
                data = self.optimized_sportradar.get_boxscore(game_id)
                if data:
                    logger.info(f"[BoxscoreFetcher] Game {game_id}: source=Sportradar (optimized) | status=200")
                    return data
                else:
                    logger.warning(f"[BoxscoreFetcher] Game {game_id}: Sportradar 404 - game not found")
                    return None
            except Exception as e:
                logger.error(f"[BoxscoreFetcher] Game {game_id}: Sportradar exception: {e}")
                self._log_failed_fetch(game_id, "Sportradar", str(e))
                return None
        
        # Fallback to direct API call
        self._rate_limit()
        
        url = f"https://api.sportradar.us/wnba/trial/v7/en/games/{game_id}/boxscore.json"
        params = {"api_key": self.sportradar_key}
        
        try:
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                logger.info(f"[BoxscoreFetcher] Game {game_id}: source=Sportradar | status=200")
                return data
            elif response.status_code == 404:
                logger.warning(f"[BoxscoreFetcher] Game {game_id}: Sportradar 404 - game not found")
                return None
            else:
                logger.warning(f"[BoxscoreFetcher] Game {game_id}: Sportradar error {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"[BoxscoreFetcher] Game {game_id}: Sportradar exception: {e}")
            self._log_failed_fetch(game_id, "Sportradar", str(e))
            return None
    
    def _fetch_espn_summary(self, espn_game_id: str) -> Optional[Dict]:
        """Fetch game summary from ESPN API"""
        self._rate_limit()
        
        url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/summary"
        params = {"event": espn_game_id}
        
        try:
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                logger.info(f"[BoxscoreFetcher] Game {espn_game_id}: source=ESPN | status=200")
                return data
            else:
                logger.warning(f"[BoxscoreFetcher] Game {espn_game_id}: ESPN error {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"[BoxscoreFetcher] Game {espn_game_id}: ESPN exception: {e}")
            self._log_failed_fetch(espn_game_id, "ESPN", str(e))
            return None

    def _fetch_espn_boxscore_v2(self, espn_event_id: str) -> Optional[Dict]:
        """
        Fetch ESPN core v2 boxscore to extract detailed player/team stats for completed games.
        Flow:
          1) GET events/{event_id} → competitions[0] (URI)
          2) GET {competition_uri} → boxscore (URI)
          3) GET {boxscore_uri} → teams and athletes with stats
        """
        try:
            self._rate_limit()
            base = "https://sports.core.api.espn.com/v2/sports/basketball/leagues/wnba"
            ev = requests.get(f"{base}/events/{espn_event_id}", timeout=20)
            if ev.status_code != 200:
                logger.warning(f"[BoxscoreFetcher] ESPN v2 events error {ev.status_code}")
                return None
            evj = ev.json()
            comps = evj.get('competitions') or []
            if not comps:
                return None
            comp_uri = comps[0].get('$ref') or comps[0]
            if not isinstance(comp_uri, str):
                return None
            self._rate_limit()
            comp = requests.get(comp_uri, timeout=20)
            if comp.status_code != 200:
                return None
            compj = comp.json()
            box_uri = compj.get('boxscore', {}).get('$ref') if isinstance(compj.get('boxscore'), dict) else compj.get('boxscore')
            if not box_uri:
                return None
            self._rate_limit()
            bx = requests.get(box_uri, timeout=20)
            if bx.status_code != 200:
                return None
            bxj = bx.json()

            # Normalize teams
            normalized_teams = {"home": {"name": "", "score": 0, "stats": {}},
                                "away": {"name": "", "score": 0, "stats": {}}}
            teams = bxj.get('teams') or []
            for t in teams:
                team_ref = t.get('team', {}).get('$ref')
                team_name = ''
                if team_ref:
                    try:
                        self._rate_limit()
                        tr = requests.get(team_ref, timeout=15)
                        if tr.status_code == 200:
                            tj = tr.json()
                            team_name = tj.get('displayName') or tj.get('name') or ''
                    except Exception:
                        pass
                side = (t.get('homeAway') or '').lower()
                key = 'home' if side == 'home' else 'away'
                normalized_teams[key]['name'] = team_name
                try:
                    normalized_teams[key]['score'] = int(t.get('score', 0))
                except Exception:
                    normalized_teams[key]['score'] = 0

            # Normalize players
            players: List[Dict[str, Any]] = []
            for t in teams:
                team_side = (t.get('homeAway') or '').lower()
                team_key = 'home' if team_side == 'home' else 'away'
                aths = t.get('statistics', {}).get('athletes') or []
                for a in aths:
                    ath_ref = a.get('athlete', {}).get('$ref')
                    mins = 0.0
                    stats_map = {}
                    # Stats array may contain mappings or name/value
                    if isinstance(a.get('stats'), dict):
                        stats_map = a['stats']
                    elif isinstance(a.get('stats'), list):
                        for s in a['stats']:
                            n = s.get('name')
                            v = s.get('value')
                            if n is not None:
                                stats_map[n] = v
                    # Common stat keys
                    def g(name, default=0.0):
                        try:
                            return float(stats_map.get(name, default) or 0)
                        except Exception:
                            return 0.0
                    mins = g('minutes', 0.0)
                    player_id = ''
                    player_name = ''
                    if ath_ref:
                        try:
                            self._rate_limit()
                            pr = requests.get(ath_ref, timeout=15)
                            if pr.status_code == 200:
                                pj = pr.json()
                                player_id = str(pj.get('id') or '')
                                player_name = pj.get('displayName') or pj.get('shortName') or ''
                        except Exception:
                            pass
                    players.append({
                        "player_id": player_id or f"espn_{player_name.replace(' ','_').lower()}",
                        "name": player_name,
                        "team": normalized_teams[team_key]['name'],
                        "MIN": mins,
                        "PTS": g('points'),
                        "REB": g('rebounds'),
                        "AST": g('assists'),
                        "STL": g('steals'),
                        "BLK": g('blocks'),
                        "TOV": g('turnovers'),
                        "FGM": g('fieldGoalsMade'),
                        "FGA": g('fieldGoalsAttempted'),
                        "3PM": g('threePointFieldGoalsMade'),
                        "3PA": g('threePointFieldGoalsAttempted'),
                        "FTM": g('freeThrowsMade'),
                        "FTA": g('freeThrowsAttempted'),
                        "FG%": g('fieldGoalPct'),
                        "3P%": g('threePointFieldGoalPct'),
                        "FT%": g('freeThrowPct'),
                    })

            return {
                "game_id": espn_event_id,
                "date": evj.get('date') or '',
                "teams": normalized_teams,
                "players": players
            }
        except Exception as e:
            logger.error(f"[BoxscoreFetcher] ESPN v2 boxscore error: {e}")
            return None
    
    def _normalize_sportradar_data(self, data: Dict) -> Dict:
        """Normalize Sportradar data to unified schema"""
        try:
            game = data.get('game', {})
            home_team = game.get('home', {})
            away_team = game.get('away', {})
            
            # Extract team stats
            home_stats = data.get('statistics', {}).get('home', {}).get('totals', {})
            away_stats = data.get('statistics', {}).get('away', {}).get('totals', {})
            
            # Extract player stats
            players = []
            for team_data in [data.get('statistics', {}).get('home', {}), data.get('statistics', {}).get('away', {})]:
                team_name = team_data.get('team', {}).get('name', '')
                team_players = team_data.get('players', [])
                
                for player in team_players:
                    player_stats = player.get('statistics', {})
                    players.append({
                        "player_id": player.get('id', ''),
                        "name": player.get('full_name', ''),
                        "team": team_name,
                        "MIN": player_stats.get('minutes', 0),
                        "PTS": player_stats.get('points', 0),
                        "REB": player_stats.get('rebounds', 0),
                        "AST": player_stats.get('assists', 0),
                        "STL": player_stats.get('steals', 0),
                        "BLK": player_stats.get('blocks', 0),
                        "TOV": player_stats.get('turnovers', 0),
                        "FGM": player_stats.get('field_goals_made', 0),
                        "FGA": player_stats.get('field_goals_att', 0),
                        "3PM": player_stats.get('three_points_made', 0),
                        "3PA": player_stats.get('three_points_att', 0),
                        "FTM": player_stats.get('free_throws_made', 0),
                        "FTA": player_stats.get('free_throws_att', 0),
                        "FG%": player_stats.get('field_goal_pct', 0),
                        "3P%": player_stats.get('three_point_pct', 0),
                        "FT%": player_stats.get('free_throw_pct', 0),
                    })
            
            return {
                "game_id": game.get('id', ''),
                "date": game.get('scheduled', ''),
                "teams": {
                    "home": {
                        "name": home_team.get('name', ''),
                        "score": home_team.get('points', 0),
                        "stats": home_stats
                    },
                    "away": {
                        "name": away_team.get('name', ''),
                        "score": away_team.get('points', 0),
                        "stats": away_stats
                    }
                },
                "players": players
            }
            
        except Exception as e:
            logger.error(f"Error normalizing Sportradar data: {e}")
            return {}
    
    def _normalize_espn_data(self, data: Dict) -> Dict:
        """Normalize ESPN data to unified schema"""
        try:
            game_info = data.get('gameInfo', {})
            header = data.get('header', {})
            boxscore = data.get('boxscore', {})

            teams_arr = boxscore.get('teams', []) or []
            # Build safe team structures
            normalized_teams = {"home": {"name": "", "score": 0, "stats": {}},
                                "away": {"name": "", "score": 0, "stats": {}}}

            # ESPN doesn't always guarantee order; map by homeAway when present
            for t in teams_arr:
                team_meta = t.get('team', {})
                name = team_meta.get('displayName', '') or team_meta.get('shortDisplayName', '')
                score = 0
                try:
                    # Sometimes score is provided in first statistics group
                    stats_groups = t.get('statistics', []) or []
                    if stats_groups and isinstance(stats_groups[0].get('stats'), list) and len(stats_groups[0]['stats']) > 1:
                        score = self._safe_float(stats_groups[0]['stats'][1])
                except Exception:
                    score = 0

                home_away = t.get('homeAway') or t.get('homeAwayTeam') or ''
                key = 'home' if str(home_away).lower() == 'home' else ('away' if str(home_away).lower() == 'away' else None)
                if key is None:
                    # Fallback by fill order
                    key = 'home' if not normalized_teams['home']['name'] else 'away'
                normalized_teams[key]['name'] = name
                normalized_teams[key]['score'] = score

            # If teams are still empty, attempt to use header.competitions.competitors
            if not normalized_teams['home']['name'] or not normalized_teams['away']['name']:
                try:
                    comps = (header.get('competitions') or [])[0]
                    for comp in comps.get('competitors', []) or []:
                        nm = comp.get('team', {}).get('displayName') or comp.get('team', {}).get('shortDisplayName', '')
                        sc = self._safe_float(comp.get('score', 0))
                        if (comp.get('homeAway') or '').lower() == 'home':
                            normalized_teams['home']['name'] = nm
                            normalized_teams['home']['score'] = sc
                        elif (comp.get('homeAway') or '').lower() == 'away':
                            normalized_teams['away']['name'] = nm
                            normalized_teams['away']['score'] = sc
                except Exception:
                    pass

            players: List[Dict[str, Any]] = []
            # ESPN summary format varies; skip players if not clearly structured
            # Prefer to return an empty list rather than fail normalization

            # Extract game id/date from header as fallback
            game_id = game_info.get('id') or header.get('id') or ''
            game_date = game_info.get('date')
            if not game_date:
                try:
                    comps = (header.get('competitions') or [])[0]
                    game_date = comps.get('date') or ''
                except Exception:
                    game_date = ''

            return {
                "game_id": game_id,
                "date": game_date,
                "teams": normalized_teams,
                "players": players
            }
            
        except Exception as e:
            logger.error(f"Error normalizing ESPN data: {e}")
            return {}
    
    def _safe_float(self, value) -> float:
        """Safely convert value to float"""
        try:
            return float(value) if value is not None else 0.0
        except (ValueError, TypeError):
            return 0.0
    
    def fetch_boxscore(self, game_id: str, espn_game_id: Optional[str] = None, 
                      force_fresh: bool = False) -> Optional[Dict]:
        """
        Fetch boxscore data for a game
        
        Args:
            game_id: Sportradar game ID
            espn_game_id: ESPN game ID for fallback
            force_fresh: Skip cache and fetch fresh data
        
        Returns:
            Normalized boxscore data or None if failed
        """
        cache_file = self.cache_dir / f"{game_id}.json"
        
        # Check if we should use cache
        if not force_fresh and cache_file.exists():
            if self._is_fresh_cache(cache_file):
                logger.info(f"[BoxscoreFetcher] Game {game_id}: using fresh cache")
                with open(cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            else:
                logger.info(f"[BoxscoreFetcher] Game {game_id}: cache stale, fetching fresh")
        
        # Try Sportradar first unless ESPN_ONLY
        if not self.espn_only:
            sportradar_data = self._fetch_sportradar_boxscore(game_id)
            if sportradar_data:
                normalized_data = self._normalize_sportradar_data(sportradar_data)
                if normalized_data:
                    # Cache the result
                    with open(cache_file, 'w', encoding='utf-8') as f:
                        json.dump(normalized_data, f, indent=2, ensure_ascii=False)
                    return normalized_data
        
        # Fallback to ESPN if Sportradar failed
        if espn_game_id:
            logger.info(f"[BoxscoreFetcher] Fallback to ESPN summary due to Sportradar 404")
            espn_data = self._fetch_espn_summary(espn_game_id)
            if espn_data:
                normalized_data = self._normalize_espn_data(espn_data)
                if normalized_data:
                    # Cache the result
                    with open(cache_file, 'w', encoding='utf-8') as f:
                        json.dump(normalized_data, f, indent=2, ensure_ascii=False)
                    return normalized_data
        
        logger.error(f"[BoxscoreFetcher] Game {game_id}: All sources failed")
        self._log_failed_fetch(game_id, "All", "No data available from any source")
        return None

    def fetch_boxscore_espn_event(self, espn_event_id: str, cache_key: Optional[str] = None,
                                  force_fresh: bool = False) -> Optional[Dict]:
        """
        Fetch boxscore using ESPN event id only (Sportradar disabled).
        Args:
            espn_event_id: ESPN event identifier (e.g., '401696123')
            cache_key: optional filename stem for cache; defaults to espn_event_id
            force_fresh: bypass cache
        Returns:
            Normalized boxscore dict or None
        """
        self.espn_only = True
        key = cache_key or f"espn_{espn_event_id}"
        cache_file = self.cache_dir / f"{key}.json"
        if not force_fresh and cache_file.exists() and self._is_fresh_cache(cache_file):
            with open(cache_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        data = self._fetch_espn_summary(espn_event_id)
        if not data:
            # Try v2 direct boxscore for completed games
            v2 = self._fetch_espn_boxscore_v2(espn_event_id)
            if not v2:
                return None
            normalized = v2
        else:
            normalized = self._normalize_espn_data(data)
            # If normalization returned no teams/players, attempt v2
            if not normalized or (not normalized.get('players') and not normalized.get('teams', {}).get('home', {}).get('name')):
                v2 = self._fetch_espn_boxscore_v2(espn_event_id)
                if v2:
                    normalized = v2
        # Ensure identifiers are set
        if isinstance(normalized, dict):
            if not normalized.get('game_id'):
                normalized['game_id'] = espn_event_id
            # Attempt to backfill date if missing
            if not normalized.get('date'):
                try:
                    header = data.get('header', {})
                    comps = (header.get('competitions') or [])[0]
                    normalized['date'] = comps.get('date') or ''
                except Exception:
                    pass
        # Save raw snapshot for debugging
        try:
            raw_dir = Path('logs/espn_snapshots')
            raw_dir.mkdir(parents=True, exist_ok=True)
            with open(raw_dir / f"{espn_event_id}.json", 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass
        if normalized:
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(normalized, f, indent=2, ensure_ascii=False)
        return normalized
    
    def fetch_multiple_boxscores(self, game_ids: List[Tuple[str, Optional[str]]], 
                                force_fresh: bool = False) -> Dict[str, Dict]:
        """
        Fetch multiple boxscores efficiently
        
        Args:
            game_ids: List of (sportradar_id, espn_id) tuples
            force_fresh: Skip cache for all games
        
        Returns:
            Dict mapping game_id to boxscore data
        """
        results = {}
        
        for sportradar_id, espn_id in game_ids:
            logger.info(f"[BoxscoreFetcher] Processing game {sportradar_id}")
            
            # Check if this is an upcoming game
            if not force_fresh:
                # Try to determine if it's upcoming from cache or other means
                cache_file = self.cache_dir / f"{sportradar_id}.json"
                if cache_file.exists():
                    try:
                        with open(cache_file, 'r', encoding='utf-8') as f:
                            cached_data = json.load(f)
                        if self._is_upcoming_game(cached_data.get('date', '')):
                            force_fresh = True
                    except Exception:
                        pass
            
            data = self.fetch_boxscore(sportradar_id, espn_id, force_fresh)
            if data:
                results[sportradar_id] = data
            else:
                logger.warning(f"[BoxscoreFetcher] Failed to fetch data for game {sportradar_id}")
        
        logger.info(f"[BoxscoreFetcher] Successfully fetched {len(results)}/{len(game_ids)} games")
        return results
    
    def get_api_stats(self) -> Optional[Dict]:
        """Get API call statistics from optimized Sportradar client"""
        if self.optimized_sportradar:
            stats = self.optimized_sportradar.get_stats()
            return {
                'daily_schedule_calls': stats.daily_schedule_calls,
                'league_schedule_calls': stats.league_schedule_calls,
                'boxscore_calls': stats.boxscore_calls,
                'total_calls': stats.total_calls,
                'cache_hits': stats.cache_hits,
                'cache_misses': stats.cache_misses
            }
        return None
    
    def print_api_stats(self) -> None:
        """Print API call statistics"""
        if self.optimized_sportradar:
            self.optimized_sportradar.print_stats()
        else:
            print("Optimized Sportradar client not available")


def main():
    """Test the BoxscoreClient"""
    client = BoxscoreClient()
    
    # Test with a known game ID
    test_game_id = "sr:match:46601521"  # Example from 2024
    result = client.fetch_boxscore(test_game_id)
    
    if result:
        print(f"Successfully fetched data for {test_game_id}")
        print(f"Teams: {result['teams']['home']['name']} vs {result['teams']['away']['name']}")
        print(f"Players: {len(result['players'])}")
    else:
        print(f"Failed to fetch data for {test_game_id}")


if __name__ == "__main__":
    main()

