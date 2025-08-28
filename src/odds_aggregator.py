from __future__ import annotations

import os
from typing import Optional, Dict, Any

from providers.theoddsapi_client import TheOddsApiClient


class OddsAggregator:
    """Combines multiple odds sources behind a single interface.

    For now, only TheOddsAPI is used; placeholders exist for additional providers.
    """

    def __init__(self) -> None:
        api_key = (os.getenv('THEODDS_API_KEY') or os.getenv('ODDS_API_KEY') or '').strip()
        self.theodds = TheOddsApiClient(api_key=api_key)
        # TODO: add fallback providers (e.g., SportsDataIO, BetFair) and round-robin logic

    def get_match_odds(self, home_team: str, away_team: str, commence_time_iso: Optional[str] = None) -> Dict[str, Any]:
        try:
            detail = self.theodds.get_match_odds_detail(home_team=home_team, away_team=away_team)
            return detail or {}
        except Exception:
            return {}


