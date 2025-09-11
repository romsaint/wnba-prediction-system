"""Data schema and quality validator for WNBA-v4 (scaffold)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List
import hashlib
from pathlib import Path

import pandas as pd


@dataclass
class TableRule:
    required_columns: List[str]
    dtypes: Dict[str, str] | None = None
    unique_key: List[str] | None = None


DEFAULT_RULES: Dict[str, TableRule] = {
    "games": TableRule([
        "game_id","final_score_home","final_score_away","margin","total_pts"
    ], {"game_id": "object"}, ["game_id"]),
    "boxscores": TableRule([
        "game_id","player_id","minutes","pts"
    ], {"game_id": "object", "player_id": "object"}, ["game_id","player_id"]),
}


def validate_table(df: pd.DataFrame, rule: TableRule) -> Dict[str, int]:
    issues = {"missing_cols": 0, "dupes": 0, "dtype_mismatch": 0, "missing_values": 0}
    missing = [c for c in rule.required_columns if c not in df.columns]
    issues["missing_cols"] = len(missing)
    if rule.unique_key and all(c in df.columns for c in rule.unique_key):
        issues["dupes"] = int(df.duplicated(rule.unique_key).sum())
    if rule.dtypes:
        for col, expected in rule.dtypes.items():
            if col in df.columns and str(df[col].dtype) != expected:
                issues["dtype_mismatch"] += 1
    # missing values on required columns
    req = [c for c in rule.required_columns if c in df.columns]
    if req:
        issues["missing_values"] = int(df[req].isna().any(axis=1).sum())
    return issues


def file_checksum(path: Path) -> str:
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest()


def validate_alignment(pbp: pd.DataFrame, box: pd.DataFrame, odds: pd.DataFrame) -> Dict[str, int]:
    """Check cross-table consistency across key identifiers and totals.

    - Ensure game_id overlap
    - If available, sum of team points from boxscore equals final totals in odds/derived
    """
    issues = {"missing_game_overlap": 0, "score_mismatch": 0}
    if not pbp.empty and not box.empty:
        inter = set(pbp.get("game_id", pd.Series(dtype=object))) & set(box.get("game_id", pd.Series(dtype=object)))
        if not inter:
            issues["missing_game_overlap"] = 1
    # Score reconciliation placeholder: depends on cleaned tables
    return issues


