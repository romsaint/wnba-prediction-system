#!/usr/bin/env python3
"""
Normalize matches Parquet files to include required columns:
home_team, away_team, home_score, away_score, total_points, winner

Writes updates in-place under data/parquet/matches/*.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

sys.path.append('src')
try:
    from src.utils import canonical_team_name  # type: ignore
except Exception:
    canonical_team_name = None  # type: ignore


REQUIRED_COLS = [
    'home_team', 'away_team', 'home_score', 'away_score', 'total_points', 'winner'
]

HOME_TEAM_CANDIDATES = ['home_team', 'home_team_name', 'home', 'home_name']
AWAY_TEAM_CANDIDATES = ['away_team', 'away_team_name', 'away', 'away_name']
HOME_SCORE_CANDIDATES = ['home_score', 'home_pts', 'home_points', 'home_final', 'score_home']
AWAY_SCORE_CANDIDATES = ['away_score', 'away_pts', 'away_points', 'away_final', 'score_away']


def pick_first(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    for c in candidates:
        if c in df.columns:
            return c
    return None


def to_int_series(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors='coerce').round(0).astype('Int64')


def normalize_team(s: pd.Series) -> pd.Series:
    if canonical_team_name is None:
        return s.astype(str)
    return s.astype(str).apply(lambda x: canonical_team_name(x) or x)


def fix_file(fp: Path) -> Dict[str, int]:
    df = pd.read_parquet(fp)
    changed = 0

    # Teams
    hc = pick_first(df, HOME_TEAM_CANDIDATES)
    ac = pick_first(df, AWAY_TEAM_CANDIDATES)
    if hc is not None:
        home_val = normalize_team(df[hc])
        if 'home_team' not in df.columns or not home_val.equals(df.get('home_team')):
            df['home_team'] = home_val
            changed += 1
    if ac is not None:
        away_val = normalize_team(df[ac])
        if 'away_team' not in df.columns or not away_val.equals(df.get('away_team')):
            df['away_team'] = away_val
            changed += 1

    # Scores
    hsc = pick_first(df, HOME_SCORE_CANDIDATES)
    asc = pick_first(df, AWAY_SCORE_CANDIDATES)
    if hsc is not None:
        hser = to_int_series(df[hsc])
        if 'home_score' not in df.columns or not hser.equals(df.get('home_score')):
            df['home_score'] = hser
            changed += 1
    if asc is not None:
        aser = to_int_series(df[asc])
        if 'away_score' not in df.columns or not aser.equals(df.get('away_score')):
            df['away_score'] = aser
            changed += 1

    # total_points
    if 'home_score' in df.columns and 'away_score' in df.columns:
        tp = (pd.to_numeric(df['home_score'], errors='coerce') + pd.to_numeric(df['away_score'], errors='coerce'))
        tp = tp.round(0).astype('Int64')
        if 'total_points' not in df.columns or not tp.equals(df.get('total_points')):
            df['total_points'] = tp
            changed += 1

    # winner
    if 'home_score' in df.columns and 'away_score' in df.columns and 'home_team' in df.columns and 'away_team' in df.columns:
        def winner_row(r):
            try:
                hs = int(r['home_score']) if pd.notna(r['home_score']) else None
                as_ = int(r['away_score']) if pd.notna(r['away_score']) else None
                if hs is None or as_ is None:
                    return None
                return r['home_team'] if hs > as_ else (r['away_team'] if as_ > hs else None)
            except Exception:
                return None
        win = df.apply(winner_row, axis=1)
        if 'winner' not in df.columns or not win.equals(df.get('winner')):
            df['winner'] = win
            changed += 1

    # Write back only if changed
    if changed:
        df.to_parquet(fp, index=False)
    return {'changed': changed, 'rows': len(df)}


def main() -> int:
    base = Path('data') / 'parquet' / 'matches'
    if not base.exists():
        print('no_matches_dir')
        return 1
    files = sorted([*base.rglob('*.parquet')])
    total_changed = 0
    total_rows = 0
    for fp in files:
        try:
            res = fix_file(fp)
            total_changed += res['changed']
            total_rows += res['rows']
            print(f"fixed {fp} changed_fields={res['changed']} rows={res['rows']}")
        except Exception as e:
            print(f"error {fp} {e}")
    print(f"SUMMARY rows={total_rows} total_field_updates={total_changed}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())


