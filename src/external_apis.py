import os
import time
import logging
from typing import Dict, List, Optional
import requests
try:
    from dotenv import load_dotenv  # type: ignore
    load_dotenv(override=True)
except Exception:
    pass

try:
    from providers.theoddsapi_client import TheOddsApiClient
except Exception:
    TheOddsApiClient = None

logger = logging.getLogger(__name__)


class ExternalAPIs:
    """Thin client for Sportradar and TheOddsAPI with simple in-process caching."""

    def __init__(self):
        self.sportradar_key = os.getenv('SPORTRADAR_API_KEY')
        # Prefer THEODDS_API_KEY; fallback to ODDS_API_KEY
        self.odds_key = os.getenv('THEODDS_API_KEY') or os.getenv('ODDS_API_KEY')
        self._odds_cache: Dict[str, Dict] = {}
        self._standings_cache: Optional[Dict] = None
        self._h2h_cache: Dict[str, Dict] = {}
        self._last_fetch_ts: Dict[str, float] = {}
        # unified odds client if available
        self._odds_client = None
        if TheOddsApiClient is not None and (self.odds_key or os.getenv('THEODDS_API_KEY') or os.getenv('ODDS_API_KEY')):
            try:
                self._odds_client = TheOddsApiClient(api_key=self.odds_key, cache_ttl_seconds=0)
            except Exception:
                self._odds_client = None

    def _throttle(self, key: str, ttl_seconds: int) -> bool:
        now = time.time()
        last = self._last_fetch_ts.get(key, 0)
        if now - last < ttl_seconds:
            return False
        self._last_fetch_ts[key] = now
        return True

    def fetch_standings(self, season: int = 2025) -> Optional[Dict]:
        if self._standings_cache is not None:
            return self._standings_cache
        if not self.sportradar_key:
            logger.warning("No SPORTRADAR_API_KEY set; standings unavailable")
            return None
        url = f"https://api.sportradar.us/wnba/trial/v8/en/seasons/{season}/REG/standings.json?api_key={self.sportradar_key}"
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            self._standings_cache = data
            return data
        except Exception as e:
            logger.error(f"Failed to fetch standings: {e}")
            return None

    def fetch_odds(self) -> Optional[List[Dict]]:
        # Cache for a few minutes
        cache_key = 'odds_h2h'
        if cache_key in self._odds_cache and time.time() - self._odds_cache[cache_key]['ts'] < 300:
            return self._odds_cache[cache_key]['data']
        if not (self.odds_key or os.getenv('THEODDS_API_KEY') or os.getenv('ODDS_API_KEY')):
            logger.warning("No THEODDS_API_KEY/ODDS_API_KEY set; odds unavailable")
            return None
        try:
            if self._odds_client is None and TheOddsApiClient is not None:
                self._odds_client = TheOddsApiClient(api_key=self.odds_key, cache_ttl_seconds=0)
            if self._odds_client is None:
                raise RuntimeError("TheOddsApiClient unavailable")
            params = {"regions": "us", "markets": "h2h", "oddsFormat": "decimal", "dateFormat": "iso"}
            data = self._odds_client.get_odds("basketball_wnba", params=params, use_cache=False)
            self._odds_cache[cache_key] = {'ts': time.time(), 'data': data}
            return data
        except Exception as e:
            logger.error(f"Failed to fetch odds: {e}")
            return None

    def find_match_odds(self, home_team: str, away_team: str) -> Optional[float]:
        """Return decimal odds for favorite (home if listed favorite, otherwise away)."""
        odds = self.fetch_odds()
        if not odds:
            return None
        # TheOddsAPI returns events with team names in full
        for ev in odds:
            try:
                home = ev.get('home_team')
                away = ev.get('away_team')
                if not home or not away:
                    continue
                if home.lower() == home_team.lower() and away.lower() == away_team.lower():
                    # Use first bookmaker market
                    bms = ev.get('bookmakers') or []
                    for bm in bms:
                        for mk in bm.get('markets', []):
                            if mk.get('key') == 'h2h':
                                outcomes = mk.get('outcomes', [])
                                # pick favorite lowest price
                                prices = [o for o in outcomes if o.get('price')]
                                if not prices:
                                    continue
                                prices.sort(key=lambda o: o['price'])
                                return float(prices[0]['price'])
            except Exception:
                continue
        return None



