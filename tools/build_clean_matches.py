#!/usr/bin/env python3
"""
Build a cleaned matches dataset from Parquet (data/parquet/matches/*),
applying the same validation rules and writing consolidated clean outputs:
- data/clean/matches_clean.parquet
- data/clean/matches_clean.csv
Also writes a brief JSON summary to reports/validation/clean_summary.json
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Dict, Any

import pandas as pd


def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def load_all_match_parquets(root: Path) -> pd.DataFrame:
    files = sorted((root / 'parquet' / 'matches').rglob('*.parquet'))
    frames: List[pd.DataFrame] = []
    for fp in files:
        try:
            df = pd.read_parquet(fp)
            df['__source_file'] = str(fp)
            frames.append(df)
        except Exception:
            continue
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def validate_and_filter(df: pd.DataFrame) -> tuple[pd.DataFrame, Dict[str, Any]]:
    required = ['season', 'date', 'home_team', 'away_team', 'home_score', 'away_score', 'total_points', 'winner']
    for c in required:
        if c not in df.columns:
            df[c] = None

    # Coerce types
    df['season'] = pd.to_numeric(df['season'], errors='coerce')
    df['home_score'] = pd.to_numeric(df['home_score'], errors='coerce')
    df['away_score'] = pd.to_numeric(df['away_score'], errors='coerce')
    df['total_points'] = pd.to_numeric(df['total_points'], errors='coerce')
    # Parse dates with multiple strategies
    df['__date_parsed'] = pd.to_datetime(df['date'], errors='coerce', infer_datetime_format=True, dayfirst=False)
    # Second attempt with dayfirst True if still NaT
    nat_mask = df['__date_parsed'].isna() & df['date'].notna()
    if nat_mask.any():
        df.loc[nat_mask, '__date_parsed'] = pd.to_datetime(df.loc[nat_mask, 'date'], errors='coerce', infer_datetime_format=True, dayfirst=True)

    # Winner consistency fix: if missing winner but scores present, derive
    missing_winner = df['winner'].isna() & df['home_score'].notna() & df['away_score'].notna()
    df.loc[missing_winner & (df['home_score'] > df['away_score']), 'winner'] = df['home_team']
    df.loc[missing_winner & (df['home_score'] < df['away_score']), 'winner'] = df['away_team']

    # Recompute totals where possible
    can_sum = df['home_score'].notna() & df['away_score'].notna()
    df.loc[can_sum, 'total_points'] = (df.loc[can_sum, 'home_score'] + df.loc[can_sum, 'away_score']).astype(float)

    # Violation mask
    mask_ok = (
        df['season'].notna() &
        df['__date_parsed'].notna() &
        df['home_team'].astype(str).str.strip().ne('') &
        df['away_team'].astype(str).str.strip().ne('') &
        df['winner'].astype(str).str.strip().ne('') &
        df['home_score'].notna() & (df['home_score'] >= 0) &
        df['away_score'].notna() & (df['away_score'] >= 0) &
        df['total_points'].notna() & (df['total_points'] >= 0) &
        ((df['home_score'] + df['away_score']).astype(float) == df['total_points'].astype(float)) &
        df['winner'].isin(df[['home_team', 'away_team']].stack().unique())
    )

    clean = df[mask_ok].copy()
    # Normalize date to YYYY-MM-DD from parsed source
    clean['date'] = pd.to_datetime(clean['__date_parsed'], errors='coerce').dt.strftime('%Y-%m-%d')

    summary = {
        'input_rows': int(len(df)),
        'clean_rows': int(len(clean)),
        'dropped_rows': int(len(df) - len(clean)),
        'seasons': sorted([int(x) for x in clean['season'].dropna().unique().tolist()]) if 'season' in clean else []
    }
    return clean, summary


def main() -> None:
    data_root = Path('data')
    df = load_all_match_parquets(data_root)
    if df.empty:
        print('No match parquet files found.')
        return
    clean, summary = validate_and_filter(df)

    out_dir = Path('data') / 'clean'
    ensure_dir(out_dir)
    clean.to_parquet(out_dir / 'matches_clean.parquet', index=False)
    clean.to_csv(out_dir / 'matches_clean.csv', index=False)

    rep_dir = Path('reports') / 'validation'
    ensure_dir(rep_dir)
    with (rep_dir / 'clean_summary.json').open('w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()


