#!/usr/bin/env python3
from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import Path

from src.espn_manager import ESPNManager
from src.providers.theoddsapi_client import TheOddsApiClient


def main() -> None:
    api_key = (os.getenv('THEODDS_API_KEY') or os.getenv('ODDS_API_KEY') or '').strip()
    client = TheOddsApiClient(api_key=api_key)
    em = ESPNManager()
    today = datetime.utcnow().date()
    # ESPNManager.get_7_day_schedule expects optional start datetime only
    sched_df = em.get_7_day_schedule(datetime.utcnow())
    sched = []
    if hasattr(sched_df, 'iterrows'):
        for _, r in sched_df.iterrows():
            sched.append({'home_team': r.get('home_team'), 'away_team': r.get('away_team')})
    out_dir = Path('data') / 'raw'
    out_dir.mkdir(parents=True, exist_ok=True)
    # Trigger caches by calling events endpoint once
    _ = client.get_sports()
    # Save per-day odds dumps if needed (fetch_batch already saves raw); here we just invoke odds detail to warm cache
    for m in sched:
        home = m.get('home_team')
        away = m.get('away_team')
        if not home or not away:
            continue
        try:
            _ = client.get_match_odds_detail(home_team=home, away_team=away)
        except Exception:
            continue
    print('ok')


if __name__ == '__main__':
    main()


