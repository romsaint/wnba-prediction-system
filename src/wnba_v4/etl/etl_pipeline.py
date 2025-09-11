"""ETL pipeline scaffold for WNBA-v4.

Goals:
- Async ingestion for raw layers: games, boxscore, pbp, lineups, odds, tracking (optional)
- Persist raw JSON/CSV to S3/local disk; load to Postgres (raw schemas)
- Transform to cleaned tables: games, team_stats_daily, player_stats_daily, lineup_stats
- Enforce time-awareness and provenance logging
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import aiohttp
import pandas as pd
from src.wnba_v4.validators.data_schema_validator import (
    DEFAULT_RULES,
    validate_table,
    validate_alignment,
)


@dataclass
class ETLConfig:
    raw_dir: Path = Path("data/raw/")
    clean_dir: Path = Path("data/clean/")
    season_start: int = 2022
    season_end: int = 2025
    concurrency: int = 8
    user_agent: str = "wnba-v4-etl/0.1"


class ProvenanceLogger:
    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def log(self, artifact: str, metadata: Dict[str, Any]) -> None:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        path = self.base_dir / f"{artifact}.{timestamp}.json"
        path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")


async def _fetch_json(session: aiohttp.ClientSession, url: str, params: Optional[Dict[str, Any]] = None) -> Any:
    async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=30)) as resp:
        resp.raise_for_status()
        return await resp.json()


class ETLPipeline:
    def __init__(self, cfg: ETLConfig) -> None:
        self.cfg = cfg
        self.prov = ProvenanceLogger(Path("reports/provenance"))
        self.cfg.raw_dir.mkdir(parents=True, exist_ok=True)
        self.cfg.clean_dir.mkdir(parents=True, exist_ok=True)

    def _checksum(self, data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    async def ingest_games(self, season: int) -> Path:
        # Placeholder: engineer to plug real endpoints (stats.wnba.com or others)
        season_dir = self.cfg.raw_dir / str(season)
        season_dir.mkdir(parents=True, exist_ok=True)
        out = season_dir / "games_raw.jsonl"
        if not out.exists():
            out.write_text("", encoding="utf-8")
        self.prov.log("games_raw", {"path": str(out), "season": season})
        return out

    async def ingest_boxscores(self, season: int) -> Path:
        season_dir = self.cfg.raw_dir / str(season)
        season_dir.mkdir(parents=True, exist_ok=True)
        out = season_dir / "boxscore_raw.jsonl"
        if not out.exists():
            out.write_text("", encoding="utf-8")
        self.prov.log("boxscore_raw", {"path": str(out), "season": season})
        return out

    async def ingest_pbp(self, season: int) -> Path:
        season_dir = self.cfg.raw_dir / str(season)
        season_dir.mkdir(parents=True, exist_ok=True)
        out = season_dir / "pbp_raw.jsonl"
        if not out.exists():
            out.write_text("", encoding="utf-8")
        self.prov.log("pbp_raw", {"path": str(out), "season": season})
        return out

    async def ingest_lineups(self, season: int) -> Path:
        season_dir = self.cfg.raw_dir / str(season)
        season_dir.mkdir(parents=True, exist_ok=True)
        out = season_dir / "lineups_raw.jsonl"
        if not out.exists():
            out.write_text("", encoding="utf-8")
        self.prov.log("lineups_raw", {"path": str(out), "season": season})
        return out

    async def ingest_odds(self, season: int) -> Path:
        season_dir = self.cfg.raw_dir / str(season)
        season_dir.mkdir(parents=True, exist_ok=True)
        out = season_dir / "odds_raw.jsonl"
        if not out.exists():
            out.write_text("", encoding="utf-8")
        self.prov.log("odds_raw", {"path": str(out), "season": season})
        return out

    # tracking optional
    async def ingest_tracking(self, season: int) -> Path:
        season_dir = self.cfg.raw_dir / str(season)
        season_dir.mkdir(parents=True, exist_ok=True)
        out = season_dir / "tracking_raw.jsonl"
        if not out.exists():
            out.write_text("", encoding="utf-8")
        self.prov.log("tracking_raw", {"path": str(out), "season": season})
        return out

    def transform_clean_layers(self, games_path: Path, box_path: Path, pbp_path: Path, lineups_path: Path, odds_path: Path, season: int) -> Dict[str, Path]:
        clean_paths: Dict[str, Path] = {}
        # games -> games (derived), versioned by season
        games_clean = self.cfg.clean_dir / f"games_{season}.parquet"
        pd.DataFrame(columns=["game_id","final_score_home","final_score_away","margin","total_pts"]).to_parquet(games_clean, index=False)
        clean_paths["games"] = games_clean

        # team_stats_daily
        team_daily = self.cfg.clean_dir / f"team_stats_daily_{season}.parquet"
        pd.DataFrame(columns=["season","date","team_id","elo","off_rating","def_rating","pace","turnover_rate","last_n_form"]).to_parquet(team_daily, index=False)
        clean_paths["team_stats_daily"] = team_daily

        # player_stats_daily
        player_daily = self.cfg.clean_dir / f"player_stats_daily_{season}.parquet"
        pd.DataFrame(columns=["date","player_id","team_id","usage","per36_pts","per36_reb","per36_ast","on_off_net","recent_minutes"]).to_parquet(player_daily, index=False)
        clean_paths["player_stats_daily"] = player_daily

        # lineup_stats
        lineup_stats = self.cfg.clean_dir / f"lineup_stats_{season}.parquet"
        pd.DataFrame(columns=["lineup_id","minutes","net_rating","games_together"]).to_parquet(lineup_stats, index=False)
        clean_paths["lineup_stats"] = lineup_stats

        self.prov.log("clean_layers", {k: str(v) for k, v in clean_paths.items()})

        # Validation hooks on empty scaffolds (extend once populated)
        games_df = pd.read_parquet(clean_paths["games"]) if clean_paths["games"].exists() else pd.DataFrame()
        g_issues = validate_table(games_df, DEFAULT_RULES["games"]) if not games_df.empty else {"missing_cols": 0, "dupes": 0, "dtype_mismatch": 0, "missing_values": 0}
        self.prov.log("validate_games", {"season": season, **g_issues})
        return clean_paths

    async def run(self) -> Dict[str, Path]:
        results: Dict[str, Path] = {}
        for season in range(self.cfg.season_start, self.cfg.season_end + 1):
            games, box, pbp, lineups, odds = await asyncio.gather(
                self.ingest_games(season),
                self.ingest_boxscores(season),
                self.ingest_pbp(season),
                self.ingest_lineups(season),
                self.ingest_odds(season),
            )
            clean = self.transform_clean_layers(games, box, pbp, lineups, odds, season)
            results.update({f"{k}_{season}": v for k, v in clean.items()})
        return results


def main() -> bool:
    cfg = ETLConfig()
    pipeline = ETLPipeline(cfg)
    asyncio.run(pipeline.run())
    return True


if __name__ == "__main__":
    ok = main()
    print("[ETL] Completed" if ok else "[ETL] Failed")


