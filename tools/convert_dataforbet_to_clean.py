#!/usr/bin/env python3
"""
Convert existing DataForBet-derived parquet datasets into WNBA-v4 clean layer.

Inputs (existing):
- data/parquet/matches/season=YYYY/matches_YYYY.parquet (from create_real_wnba_dataset.py)

Outputs (clean):
- data/clean/games_YYYY.parquet with columns:
  ['game_id','season','date','home_team_id','away_team_id','home_points','away_points']

If team ids are not available, use team names as ids (string). Dates kept as ISO strings.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import List

import pandas as pd


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def find_season_paths(root: Path) -> List[Path]:
    return sorted([p for p in root.glob("season=*/matches_*.parquet") if p.is_file()])


def convert_one(src_path: Path, out_root: Path) -> Path:
    df = pd.read_parquet(src_path)
    # Heuristic extraction
    season = None
    try:
        season = int(src_path.stem.split("_")[-1])
    except Exception:
        # fallback try to read from column
        if "season" in df.columns:
            season = int(df["season"].iloc[0])
        else:
            raise RuntimeError(f"Cannot infer season from {src_path}")

    # Map columns
    out = pd.DataFrame()
    # game_id
    for cand in ["game_id", "id", "sr_id", "reference"]:
        if cand in df.columns:
            out["game_id"] = df[cand].astype(str)
            break
    if "game_id" not in out.columns:
        out["game_id"] = df.index.astype(str)

    out["season"] = season

    # date
    if "date" in df.columns:
        out["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date.astype(str)
    elif "scheduled" in df.columns:
        out["date"] = pd.to_datetime(df["scheduled"], errors="coerce").dt.date.astype(str)
    else:
        out["date"] = ""

    # teams as ids (fallback to names)
    if "home_team_id" in df.columns:
        out["home_team_id"] = df["home_team_id"].astype(str)
    elif "home_team_name" in df.columns:
        out["home_team_id"] = df["home_team_name"].astype(str)
    else:
        out["home_team_id"] = ""

    if "away_team_id" in df.columns:
        out["away_team_id"] = df["away_team_id"].astype(str)
    elif "away_team_name" in df.columns:
        out["away_team_id"] = df["away_team_name"].astype(str)
    else:
        out["away_team_id"] = ""

    # scores
    hp_col = "home_points" if "home_points" in df.columns else ("final_score_home" if "final_score_home" in df.columns else None)
    ap_col = "away_points" if "away_points" in df.columns else ("final_score_away" if "final_score_away" in df.columns else None)
    out["home_points"] = pd.to_numeric(df.get(hp_col, 0), errors="coerce") if hp_col else 0
    out["away_points"] = pd.to_numeric(df.get(ap_col, 0), errors="coerce") if ap_col else 0

    out_path = Path("data/clean") / f"games_{season}.parquet"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(out_path, index=False)
    logger.info(f"Wrote {len(out)} rows to {out_path}")
    return out_path


def main() -> bool:
    src_root = Path("data/parquet/matches")
    if not src_root.exists():
        logger.error("Source path data/parquet/matches not found. Run create_real_wnba_dataset.py first.")
        return False
    paths = find_season_paths(src_root)
    if not paths:
        logger.error("No season parquet files found under data/parquet/matches/")
        return False
    for p in paths:
        convert_one(p, Path("data/clean"))
    return True


if __name__ == "__main__":
    ok = main()
    print("[convert] done" if ok else "[convert] failed")


