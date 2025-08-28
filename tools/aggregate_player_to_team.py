#!/usr/bin/env python3
"""
Aggregate player-level advanced data to per-match, per-team features.

Input: advanced-data/*.json (each containing player-game rows with fields like Minutes, PTS, REB, AST, EFGP, TSP, USGP, NBAEff, WinSc, etc.)
Output:
- data/aggregated/team_match_stats.parquet (one row per game_id x team_id)

Metrics:
- Sums: pts_sum, reb_sum, ast_sum, tov_sum, pf_sum
- Minutes-weighted means: efgp_w, tsp_w, usgp_w, nbag_eff_w, winsc_w
- Composition: top3_pts_share, players_gt20min, minutes_sum
- Per-100 approximations: pts_per100 = 100 * pts_sum / minutes_sum * 5 (assuming 5 players on court)

If no advanced-data is present, the script exits gracefully.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Dict, Any
import json
import logging
import pandas as pd
import numpy as np

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
logger = logging.getLogger('aggregate_player_to_team')


def load_advanced_json(dir_path: Path) -> pd.DataFrame:
    files = sorted(dir_path.glob('*.json'))
    rows: List[Dict[str, Any]] = []
    for fp in files:
        try:
            with fp.open('r', encoding='utf-8') as f:
                data = json.load(f)
            # Data could be list or dict
            if isinstance(data, list):
                it = data
            elif isinstance(data, dict):
                it = data.get('rows') or data.get('data') or []
                if isinstance(it, dict):
                    it = list(it.values())
            else:
                it = []
            for rec in it:
                if not isinstance(rec, dict):
                    continue
                rows.append(rec)
        except Exception:
            continue
    return pd.DataFrame(rows)


def to_float(df: pd.DataFrame, col: str) -> None:
    if col in df.columns:
        df[col] = pd.to_numeric(df[col], errors='coerce')


def main() -> None:
    src = Path('advanced-data')
    if not src.exists():
        logger.info('advanced-data directory not found; skipping aggregation')
        return
    df = load_advanced_json(src)
    if df.empty:
        logger.info('No advanced-data rows found; skipping aggregation')
        return

    # Normalize likely column names
    # Try multiple keys for IDs
    df['game_id'] = df.get('Game ID') if 'Game ID' in df else df.get('game_id')
    df['team_id'] = df.get('Team ID') if 'Team ID' in df else df.get('team_id')
    df['minutes'] = df.get('Minutes') if 'Minutes' in df else df.get('minutes')
    # Basic stats
    for c in ['PTS', 'REB', 'AST', 'TurnO', 'PF', 'EFGP', 'TSP', 'USGP', 'NBAEff', 'WinSc']:
        if c in df.columns:
            to_float(df, c)
    to_float(df, 'minutes')

    # Drop rows missing keys
    df = df[pd.notna(df['game_id']) & pd.notna(df['team_id']) & pd.notna(df['minutes'])]
    if df.empty:
        logger.info('No valid rows after filtering; skipping aggregation')
        return

    # Group by match-team
    grp = df.groupby(['game_id', 'team_id'], as_index=False)
    def _safe_series(df: pd.DataFrame, col: str) -> pd.Series:
        return pd.to_numeric(df[col], errors='coerce') if col in df.columns else pd.Series(dtype=float)

    def _weighted_avg(vals: pd.Series, weights: pd.Series) -> float:
        vals = pd.to_numeric(vals, errors='coerce').fillna(0.0)
        weights = pd.to_numeric(weights, errors='coerce').fillna(0.0)
        denom = float(np.nansum(weights))
        return float(np.nansum(vals * weights) / max(denom, 1.0))

    def _agg(g: pd.DataFrame) -> pd.Series:
        minutes = _safe_series(g, 'minutes')
        pts = _safe_series(g, 'PTS')
        reb = _safe_series(g, 'REB')
        ast = _safe_series(g, 'AST')
        tov = _safe_series(g, 'TurnO')
        pf = _safe_series(g, 'PF')
        efgp = _safe_series(g, 'EFGP')
        tsp = _safe_series(g, 'TSP')
        usgp = _safe_series(g, 'USGP')
        nbag = _safe_series(g, 'NBAEff')
        winsc = _safe_series(g, 'WinSc')

        minutes_sum = float(np.nansum(minutes))
        players_gt20 = int(np.sum(minutes > 20))
        top3_share = float(np.nansum(np.sort(pts.to_numpy(dtype=float))[-3:]) / max(float(np.nansum(pts)), 1.0)) if len(pts) else np.nan

        return pd.Series({
            'minutes_sum': minutes_sum,
            'pts_sum': float(np.nansum(pts)) if len(pts) else np.nan,
            'reb_sum': float(np.nansum(reb)) if len(reb) else np.nan,
            'ast_sum': float(np.nansum(ast)) if len(ast) else np.nan,
            'tov_sum': float(np.nansum(tov)) if len(tov) else np.nan,
            'pf_sum': float(np.nansum(pf)) if len(pf) else np.nan,
            'efgp_w': _weighted_avg(efgp, minutes) if len(efgp) else np.nan,
            'tsp_w': _weighted_avg(tsp, minutes) if len(tsp) else np.nan,
            'usgp_w': _weighted_avg(usgp, minutes) if len(usgp) else np.nan,
            'nbaeff_w': _weighted_avg(nbag, minutes) if len(nbag) else np.nan,
            'winsc_w': _weighted_avg(winsc, minutes) if len(winsc) else np.nan,
            'players_gt20min': players_gt20,
            'top3_pts_share': top3_share
        })

    out = grp.apply(_agg).reset_index(drop=True)

    # Per-100 possessions approximation via minutes
    out['pts_per100'] = 100.0 * out['pts_sum'] / out['minutes_sum'] * 5.0

    # Top-5 contributions by minutes and points (shares within team for the game)
    def _top_k_share(series: pd.Series, k: int) -> float:
        arr = pd.to_numeric(series, errors='coerce').fillna(0.0).to_numpy()
        if arr.size == 0:
            return float('nan')
        arr_sorted = np.sort(arr)
        top = float(np.nansum(arr_sorted[-k:]))
        total = float(np.nansum(arr_sorted))
        return float(top / total) if total > 0 else float('nan')

    grp_raw = df.groupby(['game_id', 'team_id'])
    mins_shares: List[float] = []
    pts_shares: List[float] = []
    for (gid, tid), g in grp_raw:
        mins_shares.append(_top_k_share(g.get('minutes', pd.Series(dtype=float)), 5))
        pts_shares.append(_top_k_share(g.get('PTS', pd.Series(dtype=float)), 5))

    out['top5_minutes_share'] = mins_shares
    out['top5_points_share'] = pts_shares

    dst = Path('data') / 'aggregated'
    dst.mkdir(parents=True, exist_ok=True)
    out_path = dst / 'team_match_stats.parquet'
    out.to_parquet(out_path, index=False)
    logger.info('Wrote %d rows to %s', len(out), out_path)


if __name__ == '__main__':
    main()


