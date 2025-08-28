import os
import time
import logging
from typing import Dict, List, Optional, Any
import requests
import json
from pathlib import Path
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

        # Team name normalization (ESPN short -> TheOddsAPI full)
        # Load TEAM_NAME_MAP from JSON if present, else fallback defaults
        self._team_map: Dict[str, str] = {
            "Aces": "Las Vegas Aces",
            "Dream": "Atlanta Dream",
            "Sun": "Connecticut Sun",
            "Liberty": "New York Liberty",
            "Sky": "Chicago Sky",
            "Fever": "Indiana Fever",
            "Mystics": "Washington Mystics",
            "Sparks": "Los Angeles Sparks",
            "Storm": "Seattle Storm",
            "Lynx": "Minnesota Lynx",
            "Wings": "Dallas Wings",
            "Mercury": "Phoenix Mercury",
            "Valkyries": "Golden State Valkyries"
        }
        try:
            import json as _json
            from pathlib import Path as _Path
            path = _Path('src/team_name_map.json')
            if path.exists():
                with path.open('r', encoding='utf-8') as _f:
                    loaded = _json.load(_f)
                    if isinstance(loaded, dict):
                        self._team_map.update(loaded)
                        logger.info(f"Loaded TEAM_NAME_MAP from {path}")
        except Exception as _e:
            logger.warning(f"Failed to load team_name_map.json: {_e}")

    def _normalize_team(self, name: str) -> str:
        if not name:
            return name
        return self._team_map.get(name, name)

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
            # Fallback to cached odds files under data/raw if present
            try:
                raw_dir = Path('data') / 'raw'
                rows: List[Dict[str, Any]] = []
                if raw_dir.exists():
                    for p in sorted(raw_dir.glob('theoddsapi_*.json')):
                        try:
                            data = json.loads(p.read_text(encoding='utf-8'))
                            if isinstance(data, list):
                                rows.extend(data)
                            elif isinstance(data, dict) and 'data' in data and isinstance(data['data'], list):
                                rows.extend(data['data'])
                        except Exception:
                            continue
                if rows:
                    self._odds_cache[cache_key] = {'ts': time.time(), 'data': rows}
                    logger.info(f"Loaded cached odds from files: {len(rows)} events")
                    return rows
            except Exception as e:
                logger.warning(f"Failed to load cached odds: {e}")
            logger.warning("No THEODDS_API_KEY/ODDS_API_KEY set; odds unavailable and no cache found")
            return None
        try:
            if self._odds_client is None and TheOddsApiClient is not None:
                self._odds_client = TheOddsApiClient(api_key=self.odds_key, cache_ttl_seconds=0)
            if self._odds_client is None:
                raise RuntimeError("TheOddsApiClient unavailable")
            params = {"regions": "us", "markets": "h2h", "oddsFormat": "decimal", "dateFormat": "iso"}
            data = self._odds_client.get_odds("basketball_wnba", params=params, use_cache=False)
            # Save raw for traceability
            try:
                os.makedirs('data/raw', exist_ok=True)
                ts = int(time.time())
                out_path = os.path.join('data/raw', f'odds_{ts}.json')
                with open(out_path, 'w', encoding='utf-8') as f:
                    import json
                    json.dump(data, f, ensure_ascii=False)
                logger.debug(f"Saved raw odds JSON to {out_path}")
            except Exception as e:
                logger.warning(f"Failed to save raw odds JSON: {e}")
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

    def load_odds_dataframe(self) -> Optional['pd.DataFrame']:
        """Return a flat DataFrame with home/away odds if possible, else None.

        Offline-friendly: will use cached TheOddsAPI files under data/raw when API key is absent.
        """
        try:
            import pandas as pd
        except Exception:
            return None
        odds = self.fetch_odds()
        if not odds:
            return None
        rows: List[Dict[str, Any]] = []
        for ev in odds:
            try:
                home = ev.get('home_team')
                away = ev.get('away_team')
                if not home or not away:
                    continue
                home_price = None
                away_price = None
                for bm in ev.get('bookmakers') or []:
                    for mk in bm.get('markets') or []:
                        if mk.get('key') == 'h2h':
                            for out in mk.get('outcomes') or []:
                                if str(out.get('name')) == str(home):
                                    home_price = out.get('price')
                                if str(out.get('name')) == str(away):
                                    away_price = out.get('price')
                rows.append({'home_team': home, 'away_team': away, 'home_odds': home_price, 'away_odds': away_price})
            except Exception:
                continue
        return pd.DataFrame(rows)

    def get_match_odds_detail(self, home_team: str, away_team: str) -> Optional[Dict[str, Any]]:
        """Return detailed odds info for a match: bookmaker, markets, and raw file path if available."""
        odds = self.fetch_odds()
        if not odds:
            return None
        best: Optional[Dict[str, Any]] = None
        try:
            # Normalize incoming team names to TheOddsAPI full names
            home_norm = self._normalize_team(home_team)
            away_norm = self._normalize_team(away_team)
            for ev in odds:
                ev_home = ev.get('home_team')
                ev_away = ev.get('away_team')
                if not ev_home or not ev_away:
                    continue
                if ev_home.lower() == home_norm.lower() and ev_away.lower() == away_norm.lower():
                    # choose first bookmaker with h2h
                    for bm in ev.get('bookmakers') or []:
                        h2h = next((m for m in bm.get('markets', []) if m.get('key') == 'h2h'), None)
                        if not h2h:
                            continue
                        outcomes = h2h.get('outcomes', [])
                        home_price = next((o.get('price') for o in outcomes if str(o.get('name','')).lower() == home_norm.lower()), None)
                        away_price = next((o.get('price') for o in outcomes if str(o.get('name','')).lower() == away_norm.lower()), None)
                        if isinstance(home_price, (int, float)) and isinstance(away_price, (int, float)):
                            best = {
                                'bookmaker': bm.get('title') or bm.get('key'),
                                'home_odds': float(home_price),
                                'away_odds': float(away_price),
                                'event_id': ev.get('id'),
                                'sport_key': ev.get('sport_key'),
                                'commence_time': ev.get('commence_time'),
                                'raw_saved': None,
                            }
                            break
                    break
        except Exception:
            return None
        return best



