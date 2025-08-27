import os
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Optional

try:
    from dotenv import load_dotenv  # type: ignore
    load_dotenv(override=True)
except Exception:
    pass

import logging

from py_ball.utils import api_call, parse_api_call  # type: ignore


class PyBallClient:
    """Thin wrapper around py_ball with on-disk caching and simple rate limiting.

    Notes:
    - WNBA league_id is '10'
    - stats.nba.com requires realistic headers; set User-Agent
    - Caches each endpoint+params JSON for cache_ttl seconds
    """

    def __init__(self, cache_dir: str = "data/cache/pyball", cache_ttl_seconds: int = 3600):
        self.logger = logging.getLogger(__name__)
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_ttl = timedelta(seconds=cache_ttl_seconds)
        self.headers = {
            "User-Agent": os.getenv(
                "PYBALL_USER_AGENT",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            ),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": "https://stats.nba.com/",
            "Origin": "https://stats.nba.com",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
            "Connection": "keep-alive",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
        }
        self._last_call_ts = 0.0
        self._min_interval = 1.0  # Increased to 1 second between calls
        self._retry_count = 0
        self._max_retries = 3

    # --------------- cache helpers ---------------
    def _cache_path(self, endpoint: str, params: Dict[str, Any]) -> Path:
        key = json.dumps({"ep": endpoint, "p": params}, sort_keys=True)
        safe = str(abs(hash(key)))
        return self.cache_dir / f"{safe}.json"

    def _read_cache(self, endpoint: str, params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        fp = self._cache_path(endpoint, params)
        if not fp.exists():
            return None
        try:
            with fp.open("r", encoding="utf-8") as f:
                payload = json.load(f)
            ts = datetime.fromisoformat(payload.get("timestamp"))
            if datetime.now() - ts <= self.cache_ttl:
                return payload.get("data")
        except Exception:
            return None
        return None

    def _write_cache(self, endpoint: str, params: Dict[str, Any], data: Dict[str, Any]) -> None:
        fp = self._cache_path(endpoint, params)
        try:
            with fp.open("w", encoding="utf-8") as f:
                json.dump({"timestamp": datetime.now().isoformat(), "data": data}, f, ensure_ascii=False)
        except Exception:
            pass

    def _throttle(self) -> None:
        now = time.time()
        elapsed = now - self._last_call_ts
        if elapsed < self._min_interval:
            time.sleep(self._min_interval - elapsed)
        self._last_call_ts = time.time()

    # --------------- core call with retry logic ---------------
    def call(self, endpoint: str, params: Dict[str, Any], use_cache: bool = True) -> Dict[str, Any]:
        if use_cache:
            cached = self._read_cache(endpoint, params)
            if cached is not None:
                return cached

        for attempt in range(self._max_retries):
            try:
                self._throttle()
                self.logger.info(f"API call attempt {attempt + 1}: {endpoint} with params {params}")
                
                resp = api_call(endpoint, params, self.headers)
                parsed = parse_api_call(resp)
                
                # Success - cache and return
                self._write_cache(endpoint, params, parsed)
                self._retry_count = 0  # Reset retry counter on success
                return parsed
                
            except Exception as e:
                self.logger.warning(f"API call attempt {attempt + 1} failed: {e}")
                
                if "403" in str(e) or "Forbidden" in str(e):
                    # Rate limiting - wait longer
                    wait_time = (attempt + 1) * 5  # Progressive backoff
                    self.logger.info(f"Rate limited, waiting {wait_time} seconds...")
                    time.sleep(wait_time)
                    self._min_interval = max(self._min_interval, 2.0)  # Increase interval
                elif "429" in str(e) or "Too Many Requests" in str(e):
                    # Too many requests - wait even longer
                    wait_time = (attempt + 1) * 10
                    self.logger.info(f"Too many requests, waiting {wait_time} seconds...")
                    time.sleep(wait_time)
                    self._min_interval = max(self._min_interval, 5.0)
                else:
                    # Other error - wait a bit and retry
                    time.sleep(2)
                
                if attempt == self._max_retries - 1:
                    self.logger.error(f"All {self._max_retries} attempts failed for {endpoint}")
                    raise e

        # Should never reach here due to raise above
        raise RuntimeError("Unexpected error in API call retry logic")

    # --------------- convenience methods ---------------
    def scoreboard_v2(self, game_date_mmddyyyy: str, league_id: str = "10", day_offset: str = "0", use_cache: bool = True) -> Dict[str, Any]:
        return self.call(
            "scoreboardv2",
            {"LeagueID": league_id, "GameDate": game_date_mmddyyyy, "DayOffset": day_offset},
            use_cache=use_cache,
        )

    def team_gamelog(self, season: str, team_id: str, league_id: str = "10", use_cache: bool = True) -> Dict[str, Any]:
        return self.call(
            "teamgamelog",
            {"LeagueID": league_id, "Season": season, "TeamID": team_id},
            use_cache=use_cache,
        )

    def player_gamelog(self, season: str, player_id: str, league_id: str = "10", use_cache: bool = True) -> Dict[str, Any]:
        return self.call(
            "playergamelog",
            {"LeagueID": league_id, "Season": season, "PlayerID": player_id},
            use_cache=use_cache,
        )

    def boxscore_summary(self, game_id: str, use_cache: bool = True) -> Dict[str, Any]:
        return self.call("boxscoresummaryv2", {"GameID": game_id}, use_cache=use_cache)

    def boxscore_advanced(self, game_id: str, use_cache: bool = True) -> Dict[str, Any]:
        return self.call("boxscoreadvancedv2", {"GameID": game_id}, use_cache=use_cache)

    def play_by_play_v2(self, game_id: str, start_period: str = "1", end_period: str = "10", use_cache: bool = True) -> Dict[str, Any]:
        return self.call(
            "playbyplayv2",
            {"GameID": game_id, "StartPeriod": start_period, "EndPeriod": end_period},
            use_cache=use_cache,
        )

    def test_connection(self) -> bool:
        """Test if the API connection works with a simple call."""
        try:
            # Try to get today's scoreboard
            today = datetime.now().strftime("%m/%d/%Y")
            result = self.scoreboard_v2(today, league_id="10")
            self.logger.info("API connection test successful")
            return True
        except Exception as e:
            self.logger.error(f"API connection test failed: {e}")
            return False


