import os
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
try:
    # Optional: load .env if present to align with my.py behavior
    from dotenv import load_dotenv  # type: ignore
    load_dotenv(override=True)
except Exception:
    pass


class TheOddsApiClient:
    """Thin client for The Odds API v4 endpoints we use.

    Implemented endpoints (per docs in theoddsapi/docs.txt):
    - GET /v4/sports
    - GET /v4/sports/{sport}/events
    - GET /v4/sports/{sport}/odds
    - GET /v4/sports/{sport}/scores
    - GET /v4/sports/{sport}/events/{eventId}/odds
    """

    BASE_URL = "https://api.the-odds-api.com/v4"

    def __init__(self, api_key: Optional[str] = None, cache_dir: str = "data/cache/theoddsapi", cache_ttl_seconds: int = 300):
        # Prefer THEODDS_API_KEY to mirror working my.py; fallback to ODDS_API_KEY
        env_key = os.getenv("THEODDS_API_KEY") or os.getenv("ODDS_API_KEY") or ""
        self.api_key = (api_key or env_key).strip()
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_ttl = timedelta(seconds=cache_ttl_seconds)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "wnba-betting/1.0"})

    # --------------- Internal cache helpers ---------------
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

    def _request(self, path: str, params: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, str]]:
        if not self.api_key:
            raise RuntimeError("ODDS_API_KEY missing")
        p = {"apiKey": self.api_key}
        p.update(params or {})
        url = f"{self.BASE_URL}{path}"
        try:
            resp = self.session.get(url, params=p, timeout=20)
            resp.raise_for_status()
        except Exception as e:
            # Detailed logging without exposing api key
            try:
                from urllib.parse import urlencode
                safe = dict(p)
                if "apiKey" in safe:
                    safe["apiKey"] = f"***len{len(str(self.api_key))}***"
                import logging as _logging
                _logger = _logging.getLogger(__name__)
                status = getattr(resp, 'status_code', 'NO_RESPONSE')
                body = getattr(resp, 'text', str(e))
                _logger.error(f"TheOddsAPI error: {url}?{urlencode(safe)} status={status} body_len={len(body)} body_snippet={body[:300] if isinstance(body,str) else type(body)}")
                if status == 401:
                    _logger.error("401 Unauthorized: ODDS_API_KEY invalid or not provided to runtime")
            except Exception:
                pass
            raise
        headers = {
            "x-requests-remaining": resp.headers.get("x-requests-remaining", ""),
            "x-requests-used": resp.headers.get("x-requests-used", ""),
            "x-requests-last": resp.headers.get("x-requests-last", ""),
        }
        return resp.json(), headers

    # --------------- Public endpoints ---------------
    def get_sports(self, use_cache: bool = True) -> List[Dict[str, Any]]:
        key = "sports"
        if use_cache:
            cached = self._read_cache(key)
            if cached is not None:
                return cached
        data, _ = self._request("/sports", {})
        self._write_cache(key, data)
        return data

    def get_events(self, sport_key: str, params: Optional[Dict[str, Any]] = None, use_cache: bool = True) -> List[Dict[str, Any]]:
        key = f"events_{sport_key}_{json.dumps(params or {}, sort_keys=True)}"
        if use_cache:
            cached = self._read_cache(key)
            if cached is not None:
                return cached
        data, _ = self._request(f"/sports/{sport_key}/events", params or {})
        self._write_cache(key, data)
        return data

    def get_odds(self, sport_key: str, params: Optional[Dict[str, Any]] = None, use_cache: bool = True) -> List[Dict[str, Any]]:
        # Set default parameters for odds endpoint
        # IMPORTANT: Use decimal odds and ISO dates to align with downstream consumers
        default_params = {
            "regions": "us",
            "markets": "h2h,spreads,totals",
            "oddsFormat": "decimal",
            "dateFormat": "iso",
        }
        if params:
            default_params.update(params)

        key = f"odds_{sport_key}_{json.dumps(default_params, sort_keys=True)}"
        if use_cache:
            cached = self._read_cache(key)
            if cached is not None:
                if isinstance(cached, dict) and "data" in cached:
                    return cached.get("data") or []
                return cached
        data, _headers = self._request(f"/sports/{sport_key}/odds", default_params)
        if use_cache:
            # Cache ONLY the raw data to keep return shape consistent across cached/non-cached paths
            self._write_cache(key, data)
        return data

    def get_scores(self, sport_key: str, params: Optional[Dict[str, Any]] = None, use_cache: bool = True) -> List[Dict[str, Any]]:
        key = f"scores_{sport_key}_{json.dumps(params or {}, sort_keys=True)}"
        if use_cache:
            cached = self._read_cache(key)
            if cached is not None:
                return cached
        data, _ = self._request(f"/sports/{sport_key}/scores", params or {})
        self._write_cache(key, data)
        return data

    def get_event_odds(self, sport_key: str, event_id: str, params: Optional[Dict[str, Any]] = None, use_cache: bool = True) -> Dict[str, Any]:
        # Set default parameters for event odds endpoint
        default_params = {
            "regions": "us",
            "markets": "h2h,spreads,totals",
            "oddsFormat": "decimal",
            "dateFormat": "iso",
        }
        if params:
            default_params.update(params)

        key = f"event_odds_{sport_key}_{event_id}_{json.dumps(default_params, sort_keys=True)}"
        if use_cache:
            cached = self._read_cache(key)
            if cached is not None:
                if isinstance(cached, dict) and "data" in cached:
                    return cached.get("data") or {}
                return cached
        data, _headers = self._request(f"/sports/{sport_key}/events/{event_id}/odds", default_params)
        if use_cache:
            self._write_cache(key, data)
        return data


