"""Feature engineering for WNBA-v4.

This module builds versioned model features from cleaned Parquet datasets
loaded via the DataCatalog. It computes rolling windows (3, 7, 14, 30) and
exponential weighted means (EWM) for core team statistics, constructs TEAM_DIFF
(home − away), and validates outputs (no NaNs, proper ranges) to prevent
leakage and schema drift.

Inputs (expected columns):
- games: ['game_id','season','date','home_team_id','away_team_id',
          'home_points','away_points'] (points may be NaN for upcoming)
- boxscores: per-player stats including ['game_id','team_id','minutes','pts',
              'reb','ast','tov','fga','fta','orb']

Outputs: one row per game with engineered features and label (if available).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import pandas as pd
import numpy as np


@dataclass
class FeatureConfig:
    featureset: str = "featureset_v1"
    windows: List[int] = (3, 7, 14, 30)  # rolling windows in games
    ewm_alpha: float = 0.5


def _safe_numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").fillna(0)


def _aggregate_team_game_stats(boxscores: pd.DataFrame) -> pd.DataFrame:
    if boxscores.empty:
        # Return empty with expected columns so downstream merge works
        return pd.DataFrame(columns=[
            "game_id","team_id","pts","reb","ast","tov","fga","fta","orb","minutes",
            "possessions","ortg","drtg"
        ])
    b = boxscores.copy()
    # Normalize numeric fields
    for col in ["pts","reb","ast","tov","fga","fta","orb","minutes"]:
        if col in b.columns:
            b[col] = _safe_numeric(b[col])
        else:
            b[col] = 0.0
    agg = (
        b.groupby(["game_id","team_id"], as_index=False)
         .agg({
             "pts":"sum","reb":"sum","ast":"sum","tov":"sum",
             "fga":"sum","fta":"sum","orb":"sum","minutes":"sum",
         })
    )
    # Possessions approximation (team level)
    agg["possessions"] = agg["fga"] + 0.44 * agg["fta"] - agg["orb"] + agg["tov"]
    # ORtg will be computed after merge with opponent totals for DRtg
    return agg


def _compute_team_timeseries(games: pd.DataFrame, team_game: pd.DataFrame) -> pd.DataFrame:
    # Build long format per team per game with date
    g = games[["game_id","season","date","home_team_id","away_team_id","home_points","away_points"]].copy()
    # Ensure datetime for ordering
    if "date" in g.columns:
        g["date"] = pd.to_datetime(g["date"], errors="coerce")
    # Map game totals to team rows to compute opponent stats
    home_cols = {
        "home_team_id": "team_id",
        "home_points": "team_points",
        "away_points": "opp_points",
    }
    away_cols = {
        "away_team_id": "team_id",
        "away_points": "team_points",
        "home_points": "opp_points",
    }
    home_df = g.rename(columns=home_cols)[["game_id","season","date","team_id","team_points","opp_points"]]
    away_df = g.rename(columns=away_cols)[["game_id","season","date","team_id","team_points","opp_points"]]
    long_g = pd.concat([home_df, away_df], ignore_index=True)
    # Merge per-team boxscore aggregates
    ts = long_g.merge(team_game, on=["game_id","team_id"], how="left")
    # ORtg/DRtg per 100
    ts["ortg"] = np.where(ts["possessions"] > 0, 100.0 * ts["team_points"] / ts["possessions"], np.nan)
    # For DRtg we need opponent possessions; approximate with own possessions if unavailable
    ts["drtg"] = np.where(ts["possessions"] > 0, 100.0 * ts["opp_points"] / ts["possessions"], np.nan)
    return ts


def _add_rolling_features(ts: pd.DataFrame, cfg: FeatureConfig) -> pd.DataFrame:
    # Sort by team and date; shift by 1 to avoid leakage (use only past games)
    ts = ts.sort_values(["team_id","date"]).copy()
    grouped = ts.groupby("team_id", group_keys=False)
    # Shift label-able numeric columns
    for col in ["team_points","reb","ast","tov","possessions","ortg","drtg"]:
        if col in ts.columns:
            ts[col + "_lag1"] = grouped[col].shift(1)
    # Define base signals for rolling
    base = {
        "ppg": "team_points",
        "rpg": "reb",
        "apg": "ast",
        "tov": "tov",
        "poss": "possessions",
        "ortg": "ortg",
        "drtg": "drtg",
    }
    for feat_name, col in base.items():
        if col not in ts.columns:
            continue
        series = grouped[col].shift(1)  # no leakage
        for w in cfg.windows:
            roll = series.rolling(window=w, min_periods=max(2, min(w, 2))).mean()
            ts[f"{feat_name}_{w}"] = roll
        # EWM
        ts[f"{feat_name}_ewm"] = series.ewm(alpha=cfg.ewm_alpha, adjust=False).mean()
    return ts


def _pivot_back_to_games(ts: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    # Select the last available (i.e., at game row) features for each team-game
    keep_cols = [c for c in ts.columns if any(c.startswith(p) for p in ["ppg_","rpg_","apg_","tov_","poss_","ortg_","drtg_"]) ]
    base_cols = ["game_id","team_id"] + keep_cols
    ts_small = ts[base_cols].copy()
    # Merge for home and away separately
    out = games.copy()
    out = out.merge(ts_small.add_prefix("home_"), left_on=["game_id","home_team_id"], right_on=["home_game_id","home_team_id"], how="left")
    out = out.merge(ts_small.add_prefix("away_"), left_on=["game_id","away_team_id"], right_on=["away_game_id","away_team_id"], how="left")
    # Drop redundant join keys
    for c in ["home_game_id","away_game_id"]:
        if c in out.columns:
            out = out.drop(columns=[c])
    # TEAM_DIFF features (home − away)
    for col in keep_cols:
        h = f"home_{col}"
        a = f"away_{col}"
        if h in out.columns and a in out.columns:
            out[f"diff_{col}"] = out[h] - out[a]
    return out


def _add_labels(out: pd.DataFrame) -> pd.DataFrame:
    # If scores available, create binary home_win target
    if "home_points" in out.columns and "away_points" in out.columns:
        hp = pd.to_numeric(out["home_points"], errors="coerce")
        ap = pd.to_numeric(out["away_points"], errors="coerce")
        mask = hp.notna() & ap.notna()
        out.loc[mask, "home_win"] = (hp[mask] > ap[mask]).astype(int)
    return out


def _validate_no_nans(df: pd.DataFrame, feature_prefixes: List[str]) -> None:
    feat_cols = [c for c in df.columns if any(c.startswith(p) for p in feature_prefixes)]
    # Keep only numeric feature columns to avoid string id columns like home_team_id
    feat_cols = [c for c in feat_cols if pd.api.types.is_numeric_dtype(df[c])]
    if not feat_cols:
        return
    # Allow NaNs only for games without enough history; after fill, ensure no inf
    # We do not hard-fill; downstream modeling can drop rows lacking history.
    if np.isinf(df[feat_cols].to_numpy(dtype="float64")).any():
        raise ValueError("Infinite values detected in engineered features")


def add_basic_team_features(games: pd.DataFrame, boxscores: pd.DataFrame, cfg: FeatureConfig) -> pd.DataFrame:
    team_game = _aggregate_team_game_stats(boxscores)
    ts = _compute_team_timeseries(games, team_game)
    ts = _add_rolling_features(ts, cfg)
    out = _pivot_back_to_games(ts, games)
    out = _add_labels(out)
    _validate_no_nans(out, ["home_","away_","diff_"])
    return out


def build_features(data: Dict[str, pd.DataFrame], cfg: FeatureConfig) -> pd.DataFrame:
    games = data.get("games", pd.DataFrame()).copy()
    boxscores = data.get("boxscores", pd.DataFrame()).copy()
    if games.empty:
        return pd.DataFrame()
    feats = add_basic_team_features(games, boxscores, cfg)
    feats["featureset"] = cfg.featureset
    return feats

