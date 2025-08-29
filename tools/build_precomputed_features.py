#!/usr/bin/env python3
from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, Any, List, Optional
import argparse
import time

import pandas as pd
import numpy as np

# Ensure src is importable when running from project root or tools/
try:
    from src.features import WNBAFeatureEngineer  # type: ignore
    from src.utils import normalize_team_name  # type: ignore
except Exception:
    import sys
    # Add project root and src to sys.path for reliable imports
    sys.path.insert(0, str(Path(__file__).parent.parent))
    sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
    from src.features import WNBAFeatureEngineer  # type: ignore
    from src.utils import normalize_team_name  # type: ignore


def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def _read_wehoop_csv(path: Path) -> Optional[pd.DataFrame]:
    if path.exists():
        try:
            df = pd.read_csv(path)
            return df
        except Exception as e:
            print(f"wehoop_read_error: {path.name}: {e}")
            return None
    return None


def _detect_team_column(df: pd.DataFrame) -> Optional[str]:
    candidates = [
        'team', 'team_name', 'teamName', 'TEAM_NAME', 'Team', 'team_abbreviation',
        'TEAM_ABBREVIATION', 'teamAbbreviation'
    ]
    for c in candidates:
        if c in df.columns:
            return c
    # Some wehoop frames have separate columns city/name; fallback to abbreviation-like
    for col in df.columns:
        if 'team' in col.lower():
            return col
    return None


def _normalize_wehoop_team_column(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    team_col = _detect_team_column(df)
    if team_col is None:
        df['team_norm'] = np.nan
        return df
    df['team_norm'] = df[team_col].astype(str).apply(normalize_team_name)
    return df


def _season_from_filename(path: Path) -> Optional[int]:
    # Expect patterns like wehoop_team_stats_per_poss_2024.csv
    stem = path.stem
    parts = [s for s in stem.split('_') if s.isdigit()]
    if parts:
        try:
            return int(parts[-1])
        except Exception:
            return None
    return None


def build_wehoop_team_season_features(season: int) -> Optional[pd.DataFrame]:
    raw_dir = Path('data') / 'raw'
    per_poss_path = raw_dir / f'wehoop_team_stats_per_poss_{season}.csv'
    advanced_path = raw_dir / f'wehoop_team_stats_advanced_{season}.csv'
    player_adv_path = raw_dir / f'wehoop_player_stats_advanced_{season}.csv'
    pbp_path = raw_dir / f'wehoop_pbp_{season}.csv'

    dfs: List[pd.DataFrame] = []

    per_poss_df = _read_wehoop_csv(per_poss_path)
    if per_poss_df is not None and not per_poss_df.empty:
        per_poss_df = _normalize_wehoop_team_column(per_poss_df)
        # Select common per-possession metrics if present
        keep_cols = [c for c in per_poss_df.columns if c.lower() in {
            'off_rating', 'def_rating', 'net_rating', 'pace', 'poss', 'ast_pct', 'ast_to', 'oreb_pct', 'dreb_pct',
            'treb_pct', 'efg_pct', 'ts_pct', 'tov_pct', 'fta_rate', 'threep_ar', 'ft_rate'
        }]
        per_poss_df = per_poss_df[['team_norm'] + keep_cols].copy()
        per_poss_df.columns = ['team_norm'] + [f'wehoop_team_{c.lower()}' for c in keep_cols]
        dfs.append(per_poss_df)

    adv_df = _read_wehoop_csv(advanced_path)
    if adv_df is not None and not adv_df.empty:
        adv_df = _normalize_wehoop_team_column(adv_df)
        keep_cols = [c for c in adv_df.columns if c.lower() in {
            'off_rating', 'def_rating', 'net_rating', 'ts_pct', 'efg_pct', 'ftr', 'tov_pct', 'pace'
        }]
        # Avoid duplicates if already from per_poss
        keep_cols = [c for c in keep_cols if f'wehoop_team_{c.lower()}' not in (dfs[0].columns if dfs else [])]
        if keep_cols:
            adv_df = adv_df[['team_norm'] + keep_cols].copy()
            adv_df.columns = ['team_norm'] + [f'wehoop_team_{c.lower()}' for c in keep_cols]
            dfs.append(adv_df)

    # Aggregate player advanced to team-level (minutes-weighted if possible)
    pl_df = _read_wehoop_csv(player_adv_path)
    if pl_df is not None and not pl_df.empty:
        pl_df = _normalize_wehoop_team_column(pl_df)
        minutes_col = None
        for c in ['min', 'minutes', 'mp', 'MIN']:
            if c in pl_df.columns:
                minutes_col = c
                break
        value_cols = [c for c in pl_df.columns if c.lower() in {
            'usg_pct', 'ts_pct', 'efg_pct', 'obpm', 'dbpm', 'bpm', 'ws', 'ows', 'dws', 'vorp', 'ast_pct', 'tov_pct'
        }]
        if value_cols:
            grp = pl_df.groupby('team_norm', dropna=True)
            if minutes_col:
                # Weighted by minutes
                def wavg(x, w):
                    w = w.reindex(x.index).fillna(0)
                    denom = w.sum()
                    return (x.mul(w, axis=0).sum() / denom) if denom > 0 else x.mean()
                agg = grp.apply(lambda g: pd.Series({
                    f'wehoop_team_player_{col.lower()}': wavg(g[col], g[minutes_col]) for col in value_cols if col in g.columns
                }))
            else:
                agg = grp[value_cols].mean().rename(columns=lambda c: f'wehoop_team_player_{c.lower()}')
            agg = agg.reset_index()
            dfs.append(agg)

    # PBP-derived team-season features (flexible by available columns)
    pbp_df = _read_wehoop_csv(pbp_path)
    if pbp_df is not None and not pbp_df.empty:
        # Detect team column in PBP (often offense/defense or committing_team)
        team_col = None
        for c in ['team', 'committing_team', 'team_name', 'offense_team', 'defense_team', 'TEAM']:
            if c in pbp_df.columns:
                team_col = c
                break
        if team_col is None:
            # try any column with 'team' substring
            for c in pbp_df.columns:
                if 'team' in c.lower():
                    team_col = c
                    break
        event_col = None
        for c in ['event_type', 'event', 'description', 'play_type', 'EVENTMSGTYPE', 'EVENTMSGACTIONTYPE']:
            if c in pbp_df.columns:
                event_col = c
                break
        if team_col is not None:
            tmp = pbp_df.copy()
            tmp['team_norm'] = tmp[team_col].astype(str).apply(normalize_team_name)
            # Build counts for common event keywords if event column exists
            metrics = {}
            if event_col is not None:
                ev = tmp[event_col].astype(str).str.lower()
                tmp['_is_foul'] = ev.str.contains('foul')
                tmp['_is_turnover'] = ev.str.contains('turnover|to\b|bad pass|lost ball')
                tmp['_is_rebound'] = ev.str.contains('rebound|reb')
                tmp['_is_steal'] = ev.str.contains('steal')
                tmp['_is_block'] = ev.str.contains('block')
                tmp['_is_three'] = ev.str.contains('3pt|three')
                tmp['_is_ft'] = ev.str.contains('free throw|ft')
                metrics = {
                    'wehoop_pbp_fouls': '_is_foul',
                    'wehoop_pbp_turnovers': '_is_turnover',
                    'wehoop_pbp_rebounds': '_is_rebound',
                    'wehoop_pbp_steals': '_is_steal',
                    'wehoop_pbp_blocks': '_is_block',
                    'wehoop_pbp_threes': '_is_three',
                    'wehoop_pbp_free_throws': '_is_ft',
                }
            # Always include total plays per team if possible
            grp = tmp.groupby('team_norm', dropna=True)
            agg_df = grp.size().reset_index(name='wehoop_pbp_total_plays')
            for out_col, flag_col in metrics.items():
                if flag_col in tmp.columns:
                    a = grp[flag_col].sum().reset_index(name=out_col)
                    agg_df = agg_df.merge(a, on='team_norm', how='left')
            # Rates relative to total plays
            if 'wehoop_pbp_total_plays' in agg_df.columns:
                for c in list(agg_df.columns):
                    if c.startswith('wehoop_pbp_') and c != 'wehoop_pbp_total_plays':
                        rate_col = c + '_rate'
                        agg_df[rate_col] = (agg_df[c] / agg_df['wehoop_pbp_total_plays']).replace([np.inf, -np.inf], np.nan)
            dfs.append(agg_df)

    if not dfs:
        return None

    out = dfs[0]
    for add in dfs[1:]:
        out = out.merge(add, on='team_norm', how='outer')
    out['season'] = int(season)
    return out


def merge_wehoop_into_matches(sdf: pd.DataFrame, season: int) -> pd.DataFrame:
    enrich = build_wehoop_team_season_features(season)
    if enrich is None or enrich.empty:
        return sdf
    df = sdf.copy()
    # Normalize team names in match frame
    df['home_team_norm'] = df['home_team'].astype(str).apply(normalize_team_name)
    df['away_team_norm'] = df['away_team'].astype(str).apply(normalize_team_name)

    # Prepare home/away enriched frames with prefixes
    base_keys = ['season', 'team_norm']
    feature_cols = [c for c in enrich.columns if c not in base_keys]

    home_enrich = enrich.rename(columns={'team_norm': 'home_team_norm'})
    home_enrich = home_enrich[['season', 'home_team_norm'] + feature_cols].copy()
    home_enrich = home_enrich.rename(columns={c: f'home_{c}' for c in feature_cols})

    away_enrich = enrich.rename(columns={'team_norm': 'away_team_norm'})
    away_enrich = away_enrich[['season', 'away_team_norm'] + feature_cols].copy()
    away_enrich = away_enrich.rename(columns={c: f'away_{c}' for c in feature_cols})

    # Merge for home team
    df = df.merge(
        home_enrich,
        left_on=['season', 'home_team_norm'],
        right_on=['season', 'home_team_norm'],
        how='left'
    )

    # Merge for away team
    df = df.merge(
        away_enrich,
        left_on=['season', 'away_team_norm'],
        right_on=['season', 'away_team_norm'],
        how='left'
    )

    return df


def main() -> None:
    parser = argparse.ArgumentParser(description='Build precomputed WNBA features')
    parser.add_argument('--season', type=int, help='Build only this season')
    parser.add_argument('--min-season', type=int, help='Minimum season to include')
    parser.add_argument('--max-season', type=int, help='Maximum season to include')
    parser.add_argument('--disable-wehoop', action='store_true', help='Skip WeHoop enrichment')
    parser.add_argument('--disable-odds', action='store_true', help='Skip Odds enrichment')
    parser.add_argument('--batch-size', type=int, default=0, help='Cumulative batch size (0=all)')
    args = parser.parse_args()

    clean_path = Path('data') / 'clean' / 'matches_clean.parquet'
    if not clean_path.exists():
        print('missing_clean_dataset')
        return
    df = pd.read_parquet(clean_path)
    if df.empty:
        print('empty_clean_dataset')
        return
    # Normalize expected columns for the feature engineer
    # Rebuild date from __date_parsed if missing/NaT
    if 'date' not in df.columns or pd.to_datetime(df['date'], errors='coerce').isna().any():
        if '__date_parsed' in df.columns:
            df['date'] = pd.to_datetime(df['__date_parsed'], errors='coerce')
        else:
            df['date'] = pd.to_datetime(df['date'], errors='coerce')
    df['date'] = pd.to_datetime(df['date'], errors='coerce')
    if 'home_pts' not in df.columns and 'home_score' in df.columns:
        df = df.rename(columns={'home_score': 'home_pts'})
    if 'away_pts' not in df.columns and 'away_score' in df.columns:
        df = df.rename(columns={'away_score': 'away_pts'})
    if 'home_win' not in df.columns:
        if 'winner' in df.columns and 'home_team' in df.columns:
            df['home_win'] = (df['winner'] == df['home_team']).astype(int)
        else:
            df['home_win'] = (df['home_pts'] > df['away_pts']).astype(int)

    out_dir = Path('data') / 'features'
    ensure_dir(out_dir)

    seasons_all = sorted([int(x) for x in df['season'].dropna().unique().tolist()])
    # Apply season filters
    if args.season is not None:
        seasons = [args.season] if args.season in seasons_all else []
    else:
        seasons = [s for s in seasons_all if (args.min_season is None or s >= args.min_season) and (args.max_season is None or s <= args.max_season)]

    all_feats: List[pd.DataFrame] = []
    # Reasonable defaults to balance fidelity and compute
    engineer_cfg: Dict[str, Any] = {
        'ROLLING_WINDOWS': [3, 5, 10],
        'EWM_HALFLIFE': 3,
        'RANDOM_SEED': 42,
    }

    for s in seasons:
        t0 = time.perf_counter()
        sdf = df[df['season'] == s].copy()
        sdf['date'] = pd.to_datetime(sdf['date'], errors='coerce')
        sdf = sdf.dropna(subset=['date']).sort_values('date').reset_index(drop=True)
        if sdf.empty:
            continue
        batch_size = max(0, args.batch_size or 0)
        edges = [len(sdf)] if batch_size == 0 else list(range(batch_size, len(sdf)+batch_size, batch_size))
        last_rows_written = 0

        feats_path = out_dir / f'features_{s}.parquet'
        if feats_path.exists():
            feats_path.unlink()

        for edge in edges:
            t_batch0 = time.perf_counter()
            sdf_batch = sdf.iloc[:min(edge, len(sdf))].copy()

            # Integrate wehoop season-level enrichments when enabled
            if not args.disable_wehoop:
                t_wehoop0 = time.perf_counter()
                try:
                    sdf_batch = merge_wehoop_into_matches(sdf_batch, s)
                except Exception as e:
                    print(f"wehoop_merge_error[{s}]: {e}")
                print(f"[season {s}] wehoop_merge_seconds={time.perf_counter()-t_wehoop0:.3f}")

            # Attempt to load offline odds when enabled
            odds_df = None
            if not args.disable_odds:
                try:
                    from src.external_apis import ExternalAPIs  # type: ignore
                    api = ExternalAPIs()
                    odds_df = api.load_odds_dataframe() or None
                except Exception:
                    odds_df = None

            eng = WNBAFeatureEngineer(config=engineer_cfg)
            t_feat0 = time.perf_counter()
            feats_all = eng.create_features(sdf_batch, odds_df=odds_df, require_target=True)
            print(f"[season {s}] create_features_seconds={time.perf_counter()-t_feat0:.3f}")

            # Emit only newly created rows for this batch
            feats = feats_all.iloc[last_rows_written:].copy()
            last_rows_written = len(feats_all)
            if feats.empty:
                print(f"[season {s}] batch_rows=0 batch_seconds={time.perf_counter()-t_batch0:.3f}")
                continue

            if feats_path.exists():
                existing = pd.read_parquet(feats_path)
                out = pd.concat([existing, feats], ignore_index=True)
                out.to_parquet(feats_path, index=False)
            else:
                feats.to_parquet(feats_path, index=False)

            print(f"[season {s}] batch_rows={len(feats)} batch_seconds={time.perf_counter()-t_batch0:.3f}")

        print(f"[season {s}] total_seconds={time.perf_counter()-t0:.3f}")
        all_feats.append(pd.read_parquet(feats_path).assign(season=int(s)))

    if all_feats:
        all_df = pd.concat(all_feats, ignore_index=True)
        all_path = out_dir / 'features_all.parquet'
        all_df.to_parquet(all_path, index=False)
        print(str(all_path))
    else:
        print('no_features_generated')


if __name__ == '__main__':
    main()



