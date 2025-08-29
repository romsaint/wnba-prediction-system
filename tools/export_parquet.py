#!/usr/bin/env python3
"""
Export historical WNBA datasets to Parquet with season partitioning.

Outputs (created if missing):
- data/parquet/matches/season=YYYY/*.parquet          (DataForBet+ESPN-aug matches)
- data/parquet/dataset_final/season=YYYY/*.parquet    (Unified dataset if CSV exists)

Notes:
- This script uses only season partitioning for maximum compatibility (no pyarrow.dataset requirement).
- If advanced unified CSVs are present (dataset_final.csv), they are converted too.
"""

from __future__ import annotations

import os
from pathlib import Path
import logging
import pandas as pd
import sys


logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
logger = logging.getLogger("export_parquet")


def _ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def export_matches_to_parquet(output_root: Path) -> int:
    """Load matches via DataForBetLoader and write Parquet partitioned by season (year)."""
    # Ensure src is importable when running from project root or tools/
    try:
        from src.dataforbet_loader import DataForBetLoader  # type: ignore
    except Exception:
        # Add project root and src to sys.path for reliable imports
        sys.path.insert(0, str(Path(__file__).parent.parent))
        sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
        from src.dataforbet_loader import DataForBetLoader  # type: ignore

    loader = DataForBetLoader()
    data = loader.load_all_data()
    matches = data.get('matches')
    if matches is None or matches.empty:
        logger.warning("No matches available to export")
        return 0

    # Normalize/rename season column
    df = matches.copy()
    if 'year' in df.columns:
        df.rename(columns={'year': 'season'}, inplace=True)
    # Ensure minimal types
    for col in ['home_score', 'away_score', 'total_points']:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')

    # Write one file per season
    out_dir = output_root / 'matches'
    _ensure_dir(out_dir)
    seasons = sorted([int(x) for x in df['season'].dropna().unique().tolist()]) if 'season' in df else [0]
    written = 0
    for season in seasons:
        part = df[df['season'] == season] if 'season' in df else df
        if part.empty:
            continue
        season_dir = out_dir / f"season={season}"
        _ensure_dir(season_dir)
        out_path = season_dir / f"matches_{season}.parquet"
        part.to_parquet(out_path, index=False)
        logger.info(f"Wrote {len(part)} rows -> {out_path}")
        written += len(part)
    return written


def export_unified_csv_to_parquet(output_root: Path) -> int:
    """If tools/build_unified_wnba_dataset.py outputs exist, convert them to Parquet with season partitioning."""
    csv_path = Path('data') / 'dataset_final.csv'
    if not csv_path.exists():
        logger.info("Unified dataset CSV not found; skipping: %s", csv_path)
        return 0
    try:
        df = pd.read_csv(csv_path)
    except Exception as e:
        logger.warning("Failed to read %s: %s", csv_path, e)
        return 0

    # Derive season if missing (from start_timestamp if present)
    if 'season' not in df.columns:
        if 'start_timestamp' in df.columns:
            try:
                dt = pd.to_datetime(df['start_timestamp'], errors='coerce')
                df['season'] = dt.dt.year
            except Exception:
                df['season'] = None
        else:
            df['season'] = None

    out_dir = output_root / 'dataset_final'
    _ensure_dir(out_dir)
    seasons = sorted([int(x) for x in df['season'].dropna().unique().tolist()]) if 'season' in df else [0]
    written = 0
    for season in seasons:
        part = df[df['season'] == season] if 'season' in df else df
        if part.empty:
            continue
        season_dir = out_dir / f"season={season}"
        _ensure_dir(season_dir)
        out_path = season_dir / f"dataset_final_{season}.parquet"
        part.to_parquet(out_path, index=False)
        logger.info(f"Wrote {len(part)} rows -> {out_path}")
        written += len(part)
    return written


def main() -> None:
    base = Path('data') / 'parquet'
    _ensure_dir(base)

    total = 0
    total += export_matches_to_parquet(base)
    total += export_unified_csv_to_parquet(base)
    logger.info("Total rows written to Parquet: %s", total)


if __name__ == '__main__':
    main()


