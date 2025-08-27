import os
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Optional

import requests


class SportradarClient:
    """Sportradar WNBA v8 client using documented trial endpoints.

    Base URL pattern (trial): http://api.sportradar.com/wnba/trial/v8
    Auth: x-api-key header (SPORTRADAR_API_KEY)
    Locale: usually 'en'
    Caching: 5 minutes by default
    """

    BASE_URL = "http://api.sportradar.com/wnba/trial/v8"

    def __init__(self, api_key: Optional[str] = None, locale: str = "en", cache_dir: str = "data/cache/sportradar", cache_ttl_seconds: int = 300):
        self.api_key = (api_key or os.getenv("SPORTRADAR_API_KEY", "")).strip()
        self.locale = locale
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_ttl = timedelta(seconds=cache_ttl_seconds)
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "wnba-betting/1.0",
            "x-api-key": self.api_key or ""
        })

    def _ensure_key(self) -> None:
        if not self.api_key:
            raise RuntimeError("SPORTRADAR_API_KEY missing")

    def _cache_path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json"

    def _read_cache(self, key: str) -> Optional[Any]:
        fp = self._cache_path(key)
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

    def _write_cache(self, key: str, data: Any) -> None:
        try:
            with self._cache_path(key).open("w", encoding="utf-8") as f:
                json.dump({"timestamp": datetime.now().isoformat(), "data": data}, f, ensure_ascii=False)
        except Exception:
            pass

    def _get(self, path: str, cache_key: str, use_cache: bool = True) -> Dict[str, Any]:
        self._ensure_key()
        if use_cache:
            cached = self._read_cache(cache_key)
            if cached is not None:
                return cached
        url = f"{self.BASE_URL}/{self.locale}{path}"
        resp = self.session.get(url, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        self._write_cache(cache_key, data)
        return data

    # -------- Endpoints --------
    def daily_changes(self, year: int, month: int, day: int, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/league/{year:04d}/{month:02d}/{day:02d}/changes.json"
        key = f"changes_{year:04d}{month:02d}{day:02d}"
        return self._get(path, key, use_cache)

    def daily_injuries(self, year: int, month: int, day: int, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/league/{year:04d}/{month:02d}/{day:02d}/daily_injuries.json"
        key = f"inj_{year:04d}{month:02d}{day:02d}"
        return self._get(path, key, use_cache)

    def daily_schedule(self, year: int, month: int, day: int, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/games/{year:04d}/{month:02d}/{day:02d}/schedule.json"
        key = f"sched_{year:04d}{month:02d}{day:02d}"
        return self._get(path, key, use_cache)

    def transfers(self, year: int, month: int, day: int, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/league/{year:04d}/{month:02d}/{day:02d}/transfers.json"
        key = f"trans_{year:04d}{month:02d}{day:02d}"
        return self._get(path, key, use_cache)

    def free_agents(self, use_cache: bool = True) -> Dict[str, Any]:
        path = "/league/free_agents.json"
        key = "free_agents"
        return self._get(path, key, use_cache)

    def game_boxscore(self, game_id: str, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/games/{game_id}/boxscore.json"
        key = f"box_{game_id}"
        return self._get(path, key, use_cache)

    def game_summary(self, game_id: str, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/games/{game_id}/summary.json"
        key = f"sum_{game_id}"
        return self._get(path, key, use_cache)

    def injuries(self, use_cache: bool = True) -> Dict[str, Any]:
        path = "/league/injuries.json"
        key = "injuries"
        return self._get(path, key, use_cache)

    def hierarchy(self, use_cache: bool = True) -> Dict[str, Any]:
        path = "/league/hierarchy.json"
        key = "hierarchy"
        return self._get(path, key, use_cache)

    def season_leaders(self, season_year: int, season_type: str, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/seasons/{season_year}/{season_type}/leaders.json"
        key = f"leaders_{season_year}_{season_type}"
        return self._get(path, key, use_cache)

    def pbp(self, game_id: str, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/games/{game_id}/pbp.json"
        key = f"pbp_{game_id}"
        return self._get(path, key, use_cache)

    def player_profile(self, player_id: str, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/players/{player_id}/profile.json"
        key = f"player_{player_id}"
        return self._get(path, key, use_cache)

    def rankings(self, season_year: int, season_type: str, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/seasons/{season_year}/{season_type}/rankings.json"
        key = f"rank_{season_year}_{season_type}"
        return self._get(path, key, use_cache)

    def season_schedule(self, season_year: int, season_type: str, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/games/{season_year}/{season_type}/schedule.json"
        key = f"seas_sched_{season_year}_{season_type}"
        return self._get(path, key, use_cache)

    def season_team_statistics(self, season_year: int, season_type: str, team_id: str, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/seasons/{season_year}/{season_type}/teams/{team_id}/statistics.json"
        key = f"team_stats_{season_year}_{season_type}_{team_id}"
        return self._get(path, key, use_cache)

    def seasons(self, use_cache: bool = True) -> Dict[str, Any]:
        path = "/league/seasons.json"
        key = "seasons"
        return self._get(path, key, use_cache)

    def series_schedule(self, season_year: int, season_type: str, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/series/{season_year}/{season_type}/schedule.json"
        key = f"series_sched_{season_year}_{season_type}"
        return self._get(path, key, use_cache)

    def series_team_statistics(self, series_id: str, team_id: str, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/series/{series_id}/teams/{team_id}/statistics.json"
        key = f"series_team_stats_{series_id}_{team_id}"
        return self._get(path, key, use_cache)

    def standings(self, season_year: int, season_type: str, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/seasons/{season_year}/{season_type}/standings.json"
        key = f"standings_{season_year}_{season_type}"
        return self._get(path, key, use_cache)

    def team_profile(self, team_id: str, use_cache: bool = True) -> Dict[str, Any]:
        path = f"/teams/{team_id}/profile.json"
        key = f"team_{team_id}"
        return self._get(path, key, use_cache)

    def teams(self, use_cache: bool = True) -> Dict[str, Any]:
        path = "/league/teams.json"
        key = "teams"
        return self._get(path, key, use_cache)


