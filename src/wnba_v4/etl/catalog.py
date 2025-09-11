"""Data catalog for Parquet-based WNBA-v4 datasets.

Responsibilities:
- Resolve latest/available seasons
- Load versioned Parquet datasets into DataFrames
- Provide convenience accessors for games, boxscores, pbp, odds
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd


@dataclass
class CatalogConfig:
    raw_root: Path = Path("data/raw")
    clean_root: Path = Path("data/clean")


class DataCatalog:
    def __init__(self, cfg: Optional[CatalogConfig] = None) -> None:
        self.cfg = cfg or CatalogConfig()
        self.cfg.raw_root.mkdir(parents=True, exist_ok=True)
        self.cfg.clean_root.mkdir(parents=True, exist_ok=True)

    def available_seasons(self) -> List[int]:
        seasons: List[int] = []
        for p in sorted(self.cfg.clean_root.glob("*")):
            if p.is_file() and p.suffix == ".parquet":
                # Expect filenames like games_YYYY.parquet
                name = p.stem
                if name.endswith(tuple(["_" + str(y) for y in range(1997, 2100)])):
                    try:
                        year = int(name.split("_")[-1])
                        seasons.append(year)
                    except Exception:
                        pass
        return sorted(list(set(seasons)))

    def _load(self, kind: str, season: int) -> pd.DataFrame:
        path = self.cfg.clean_root / f"{kind}_{season}.parquet"
        if not path.exists():
            return pd.DataFrame()
        return pd.read_parquet(path)

    def load_latest(self) -> Dict[str, pd.DataFrame]:
        seasons = self.available_seasons()
        if not seasons:
            return {"games": pd.DataFrame(), "boxscores": pd.DataFrame(), "pbp": pd.DataFrame(), "odds": pd.DataFrame()}
        latest = seasons[-1]
        return self.load_by_season(latest)

    def load_by_season(self, season: int) -> Dict[str, pd.DataFrame]:
        return {
            "games": self._load("games", season),
            "boxscores": self._load("boxscores", season),
            "pbp": self._load("pbp", season),
            "odds": self._load("odds", season),
        }


