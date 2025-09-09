#!/usr/bin/env python3
"""
Audit odds coverage for upcoming fixtures, distinguishing sources:
- live (TheOddsAPI)
- historical (OddsPortal)
- missing (genuinely no odds)

Outputs JSON to reports/validation/odds_coverage.json
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any, List

import pandas as pd

import sys
sys.path.append('.')
sys.path.append('src')
from tools.ultimate_wnba_predictions import UltimateWNBAPredictions
from src.utils import canonical_team_name


def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def main() -> int:
    out_dir = Path('reports') / 'validation'
    ensure_dir(out_dir)

    system = UltimateWNBAPredictions()
    matches = system.get_upcoming_matches(days_ahead=7)
    if not matches:
        payload = {'status': 'no_matches'}
        (out_dir / 'odds_coverage.json').write_text(json.dumps(payload, indent=2), encoding='utf-8')
        print('no_matches')
        return 0

    # Build keys consistent with system
    keys: List[str] = []
    for m in matches:
        mh = canonical_team_name(m['home_team']) or m['home_team']
        ma = canonical_team_name(m['away_team']) or m['away_team']
        keys.append(f"{mh}_vs_{ma}_{m['date']}")

    # Fetch odds combined
    combined = system.fetch_real_odds(matches)

    live, hist, missing = [], [], []
    for m, key in zip(matches, keys):
        rec = combined.get(key)
        if not rec:
            missing.append(key)
            continue
        src = rec.get('source')
        if src == 'TheOddsAPI_Real':
            live.append(key)
        elif src == 'Historical_OddsPortal':
            hist.append(key)
        else:
            # If both present, prefer TheOddsAPI
            if 'home_odds' in rec and 'away_odds' in rec:
                live.append(key)
            else:
                hist.append(key)

    result: Dict[str, Any] = {
        'total_matches': len(matches),
        'live_odds_count': len(live),
        'historical_odds_count': len(hist),
        'missing_odds_count': len(missing),
        'live_keys': live,
        'historical_keys': hist,
        'missing_keys': missing,
    }

    (out_dir / 'odds_coverage.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())


