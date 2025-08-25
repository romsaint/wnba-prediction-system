import requests
import logging
import time
import os
import json
from pathlib import Path
from typing import List, Dict, Any, Optional

BALLEDONTLIE_API_KEY = os.getenv("BALLDONTLIE_API_KEY", "1a6398fa-c06e-4475-895e-7df2b75ac680")
BASE_URL = "https://api.balldontlie.io/v1"
CACHE_DIR = Path("data/cache/balldontlie")
CACHE_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger(__name__)

class NBADataFetcher:
    """
    Fetches NBA data from balldontlie API with local caching and rate limiting.
    Supports teams, players, and stats endpoints.
    """
    def __init__(self, api_key: Optional[str] = None, rate_limit: float = 1.0):
        self.api_key = api_key or BALLEDONTLIE_API_KEY
        self.rate_limit = rate_limit  # seconds between requests
        self.last_request = 0.0
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.api_key}",
            "User-Agent": "NBA-Betting-System/1.0"
        })

    def _wait_for_rate_limit(self):
        now = time.time()
        elapsed = now - self.last_request
        if elapsed < self.rate_limit:
            time.sleep(self.rate_limit - elapsed)
        self.last_request = time.time()

    def _cache_path(self, endpoint: str, params: Optional[dict] = None) -> Path:
        key = endpoint
        if params:
            key += "_" + json.dumps(params, sort_keys=True)
        fname = f"{hash(key)}.json"
        return CACHE_DIR / fname

    def _get_cached(self, path: Path) -> Optional[Any]:
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load cache {path}: {e}")
        return None

    def _save_cache(self, path: Path, data: Any):
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
        except Exception as e:
            logger.warning(f"Failed to save cache {path}: {e}")

    def _get(self, endpoint: str, params: Optional[dict] = None, use_cache: bool = True) -> Any:
        cache_path = self._cache_path(endpoint, params)
        if use_cache:
            cached = self._get_cached(cache_path)
            if cached is not None:
                logger.info(f"Using cached data for {endpoint} {params}")
                return cached
        self._wait_for_rate_limit()
        url = f"{BASE_URL}/{endpoint}"
        try:
            resp = self.session.get(url, params=params, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            self._save_cache(cache_path, data)
            return data
        except Exception as e:
            logger.error(f"API request failed for {endpoint}: {e}")
            if use_cache:
                cached = self._get_cached(cache_path)
                if cached is not None:
                    logger.warning(f"Returning stale cache for {endpoint}")
                    return cached
            raise

    def get_teams(self, use_cache: bool = True) -> List[Dict[str, Any]]:
        """Fetch all NBA teams."""
        data = self._get("teams", use_cache=use_cache)
        return data.get("data", [])

    def get_players(self, team_id: int, season: Optional[int] = None, use_cache: bool = True) -> List[Dict[str, Any]]:
        """Fetch all players for a team (optionally for a season)."""
        params = {"team_ids[]": team_id}
        if season:
            params["season[]"] = season
        data = self._get("players", params=params, use_cache=use_cache)
        return data.get("data", [])

    def get_team_stats(self, team_id: int, season: int, use_cache: bool = True) -> List[Dict[str, Any]]:
        """Fetch all stats for a team in a season."""
        params = {"team_ids[]": team_id, "season[]": season, "per_page": 100}
        data = self._get("stats", params=params, use_cache=use_cache)
        return data.get("data", [])

    def get_player_stats(self, player_id: int, season: int, use_cache: bool = True) -> List[Dict[str, Any]]:
        """Fetch all stats for a player in a season."""
        params = {"player_ids[]": player_id, "season[]": season, "per_page": 100}
        data = self._get("stats", params=params, use_cache=use_cache)
        return data.get("data", [])
