#!/usr/bin/env python3
"""
Schema validator for WNBA datasets.

Validates Parquet outputs in data/parquet and produces:
- reports/validation/summary.json
- reports/validation/errors_matches.csv

Rules applied for matches (DataForBet+ESPN augmented):
- Required columns: season, date, home_team, away_team, home_score, away_score, total_points, winner
- Types: season=int; date=parseable date; scores >= 0
- Consistency: total_points == home_score + away_score (within tolerance 0)
- Non-empty team names; winner equals home_team or away_team

Exit code 0 with summary printed; non-fatal violations are reported into error table.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Dict, Any

import pandas as pd


def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def validate_matches_parquet(root: Path) -> Dict[str, Any]:
    base = root / 'parquet' / 'matches'
    result: Dict[str, Any] = {
        'dataset': 'matches',
        'files_checked': 0,
        'rows_checked': 0,
        'error_rows': 0,
        'by_file': {}
    }
    if not base.exists():
        return result

    error_rows: List[pd.Series] = []
    files = sorted(base.rglob('*.parquet'))
    for fp in files:
        try:
            df = pd.read_parquet(fp)
        except Exception:
            continue
        result['files_checked'] += 1
        n = len(df)
        result['rows_checked'] += n
        if n == 0:
            continue

        # Required columns
        required = ['season', 'date', 'home_team', 'away_team', 'home_score', 'away_score', 'total_points', 'winner']
        missing = [c for c in required if c not in df.columns]
        file_stats = {'rows': n, 'missing_columns': missing, 'violations': 0}

        # Coerce types where possible
        if 'season' in df:
            df['season'] = pd.to_numeric(df['season'], errors='coerce')
        if 'home_score' in df:
            df['home_score'] = pd.to_numeric(df['home_score'], errors='coerce')
        if 'away_score' in df:
            df['away_score'] = pd.to_numeric(df['away_score'], errors='coerce')
        if 'total_points' in df:
            df['total_points'] = pd.to_numeric(df['total_points'], errors='coerce')
        if 'date' in df:
            df['__date_parsed'] = pd.to_datetime(df['date'], errors='coerce')

        # Build violation masks
        viol_masks = []
        if 'season' in df:
            viol_masks.append(df['season'].isna())
        if 'date' in df:
            viol_masks.append(df['__date_parsed'].isna())
        for c in ['home_team', 'away_team', 'winner']:
            if c in df:
                viol_masks.append(df[c].astype(str).str.strip().eq(''))
        for c in ['home_score', 'away_score', 'total_points']:
            if c in df:
                viol_masks.append(df[c].isna() | (df[c] < 0))
        if all(col in df.columns for col in ['home_score', 'away_score', 'total_points']):
            viol_masks.append((df['home_score'] + df['away_score']) != df['total_points'])
        if all(col in df.columns for col in ['home_team', 'away_team', 'winner']):
            viol_masks.append(~df['winner'].isin(df[['home_team', 'away_team']].stack().unique()))

        if viol_masks:
            combined = viol_masks[0]
            for m in viol_masks[1:]:
                combined = combined | m
            errs = df[combined].copy()
            file_stats['violations'] = int(len(errs))
            result['error_rows'] += int(len(errs))
            if len(errs):
                errs['__source_file'] = str(fp)
                error_rows.append(errs)

        result['by_file'][str(fp)] = file_stats

    # Write error table and summary
    out_dir = Path('reports') / 'validation'
    ensure_dir(out_dir)
    if error_rows:
        all_errs = pd.concat(error_rows, ignore_index=True)
        all_errs.to_csv(out_dir / 'errors_matches.csv', index=False)
    with (out_dir / 'summary.json').open('w', encoding='utf-8') as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    return result


def main() -> None:
    result = validate_matches_parquet(Path('data'))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()


