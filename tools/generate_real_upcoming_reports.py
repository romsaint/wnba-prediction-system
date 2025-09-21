#!/usr/bin/env python3
"""
Generate REAL upcoming WNBA reports (next 3 days, Europe/Warsaw)
- Sportradar-first for schedule and boxscores; ESPN fallback
- TheOddsAPI for odds
- Writes required CSV/MD/JSON structure and manifest per spec
"""
import json
import logging
import os
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any

import pandas as pd
import sys

try:
    # Python 3.9+
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover
    ZoneInfo = None  # type: ignore

# Ensure project root is in sys.path
try:
    project_root = Path(__file__).resolve().parents[1]
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
except Exception:
    pass

from src.providers.optimized_sportradar_client import OptimizedSportradarClient
from src.espn_manager import ESPNManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _now_warsaw() -> datetime:
    if ZoneInfo is None:
        return datetime.now(timezone.utc)
    return datetime.now(ZoneInfo("Europe/Warsaw"))


def normalize_team_name(name: str) -> str:
    if not name:
        return ""
    replacements = {
        "ny ": "new york ",
        "n.y.": "new york",
        "la ": "los angeles ",
        "l.a.": "los angeles",
        "gs ": "golden state ",
        "g.s.": "golden state",
        "valkyrie": "valkyries",
    }
    import re
    s = name.lower()
    s = re.sub(r"[\._]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    for k, v in replacements.items():
        if k in s:
            s = s.replace(k, v)
    return s


@dataclass
class UpcomingMatch:
    home_team_name: str
    away_team_name: str
    scheduled_iso: str
    source: str  # "sportradar" | "espn"
    source_game_id: Optional[str]


def fetch_sportradar_upcoming(warsaw_today: datetime) -> List[UpcomingMatch]:
    client = OptimizedSportradarClient()
    matches: List[UpcomingMatch] = []

    for delta in range(0, 3):
        day = warsaw_today.date() + timedelta(days=delta)
        data = client.get_daily_schedule_optimized(day.year, day.month, day.day, force_fresh=(delta == 0))
        if not data or "games" not in data:
            continue
        for g in data.get("games", []):
            try:
                scheduled = g.get("scheduled") or g.get("start_time") or ""
                if not scheduled:
                    continue
                # Keep only pregame/upcoming
                status = g.get("status", "scheduled")
                if status not in ["scheduled", "created", "time-tbd", "pre-game"]:
                    continue
                home = (g.get("home", {}) or {}).get("name") or (g.get("home", {}) or {}).get("alias")
                away = (g.get("away", {}) or {}).get("name") or (g.get("away", {}) or {}).get("alias")
                if not home or not away:
                    continue
                source_id = g.get("id") or g.get("game", {}).get("id")
                matches.append(UpcomingMatch(
                    home_team_name=str(home),
                    away_team_name=str(away),
                    scheduled_iso=str(scheduled),
                    source="sportradar",
                    source_game_id=str(source_id) if source_id else None,
                ))
            except Exception:
                continue
    logger.info(f"Sportradar upcoming collected: {len(matches)}")
    return matches


def fetch_espn_upcoming_warsaw_window(warsaw_today: datetime) -> List[UpcomingMatch]:
    mgr = ESPNManager()
    df = mgr.get_7_day_schedule(start_date=warsaw_today)
    if df is None or df.empty:
        return []
    start_dt = warsaw_today.replace(hour=0, minute=0, second=0, microsecond=0)
    end_dt = (warsaw_today + timedelta(days=2)).replace(hour=23, minute=59, second=59, microsecond=0)
    # ESPN df uses local naive datetime; interpret as Warsaw for windowing
    def _within(row_dt: pd.Timestamp) -> bool:
        try:
            dt = pd.to_datetime(row_dt)
            return start_dt <= dt <= end_dt
        except Exception:
            return False
    pending = []
    for _, r in df.iterrows():
        if r.get("status") not in ["STATUS_SCHEDULED", "STATUS_PRE_GAME", "STATUS_WARMUP", "scheduled", "pre-game", "warmup"]:
            continue
        if not _within(r.get("datetime")):
            continue
        pending.append(UpcomingMatch(
            home_team_name=str(r.get("home_team", "")),
            away_team_name=str(r.get("away_team", "")),
            scheduled_iso=str(pd.to_datetime(r.get("datetime")).isoformat()),
            source="espn",
            source_game_id=str(r.get("game_id")) if r.get("game_id") else None,
        ))
    logger.info(f"ESPN upcoming collected: {len(pending)}")
    return pending


def build_team_crosswalk(matches: List[UpcomingMatch]) -> Dict[str, Dict[str, Any]]:
    crosswalk: Dict[str, Dict[str, Any]] = {}
    for m in matches:
        for nm in [m.home_team_name, m.away_team_name]:
            norm = normalize_team_name(nm)
            if nm not in crosswalk:
                crosswalk[nm] = {
                    "normalized": norm,
                    "canonical": norm.title(),
                    "confidence": 0.9,
                }
    return crosswalk


def main() -> int:
    base_reports = Path("reports/upcoming")
    base_reports.mkdir(parents=True, exist_ok=True)

    warsaw_now = _now_warsaw()
    logger.info(f"Europe/Warsaw now: {warsaw_now.isoformat()}")

    # B. Upcoming discovery: Sportradar first, fallback ESPN
    sr_matches = fetch_sportradar_upcoming(warsaw_now)
    matches = list(sr_matches)
    if not matches:
        matches = fetch_espn_upcoming_warsaw_window(warsaw_now)
    else:
        # Also include ESPN-only games not present in SR by normalized pair/time
        espn_matches = fetch_espn_upcoming_warsaw_window(warsaw_now)
        sr_keys = set(
            (
                normalize_team_name(m.home_team_name),
                normalize_team_name(m.away_team_name),
                m.scheduled_iso[:10],
            )
            for m in matches
        )
        for em in espn_matches:
            key = (
                normalize_team_name(em.home_team_name),
                normalize_team_name(em.away_team_name),
                em.scheduled_iso[:10],
            )
            if key not in sr_keys:
                matches.append(em)

    # C. Team normalization and crosswalk
    crosswalk = build_team_crosswalk(matches)
    crosswalk_path = base_reports / "team_name_mappings.json"
    with open(crosswalk_path, "w", encoding="utf-8") as f:
        json.dump(crosswalk, f, ensure_ascii=False, indent=2)
    logger.info(f"Saved team name crosswalk: {crosswalk_path}")

    # H. Run manifest skeleton
    run_ts = warsaw_now.strftime("%Y%m%dT%H%M%S")
    manifest = {
        "run_timestamp": run_ts,
        "timezone": "Europe/Warsaw",
        "upcoming_matches": [asdict(m) for m in matches],
        "api_calls": [],
        "errors": [],
        "notes": [
            "This run only performed discovery (B) and name normalization (C).",
            "Next steps: D/E/F/G to generate per-match outputs."
        ],
    }
    manifest_path = base_reports / f"_manifest_{run_ts}.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    logger.info(f"Saved manifest: {manifest_path}")

    # Simple run log
    log_path = base_reports / f"run_log_{run_ts}.txt"
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(f"Warsaw now: {warsaw_now.isoformat()}\n")
        f.write(f"Discovered matches: {len(matches)}\n")
        for m in matches:
            f.write(f"- {m.away_team_name} @ {m.home_team_name} | {m.scheduled_iso} | {m.source} | {m.source_game_id}\n")
    logger.info(f"Saved run log: {log_path}")

    # D1/D4. Build last10 and H2H match lists from local dataset and save CSVs per upcoming match
    matches_parquet = Path("data/parquet/matches/wnba_real_matches.parquet")
    if matches and matches_parquet.exists():
        df = pd.read_parquet(matches_parquet)
        # Normalize helper on df
        df = df.copy()
        for col in ["home_team_name", "away_team_name"]:
            if col in df.columns:
                df[col + "__norm"] = df[col].astype(str).map(normalize_team_name)
        # Ensure scheduled exists
        if "scheduled" in df.columns:
            try:
                df["scheduled_dt"] = pd.to_datetime(df["scheduled"])  # may contain tz-naive
            except Exception:
                df["scheduled_dt"] = pd.NaT
        else:
            df["scheduled_dt"] = pd.NaT

        for m in matches:
            home_canon = crosswalk.get(m.home_team_name, {}).get("canonical") or m.home_team_name
            away_canon = crosswalk.get(m.away_team_name, {}).get("canonical") or m.away_team_name
            folder = base_reports / f"{home_canon.replace(' ', '_')}_vs_{away_canon.replace(' ', '_')}_{m.scheduled_iso[:10]}"
            folder.mkdir(parents=True, exist_ok=True)

            # Meta.json
            meta = {
                "home": m.home_team_name,
                "away": m.away_team_name,
                "home_canonical": home_canon,
                "away_canonical": away_canon,
                "scheduled": m.scheduled_iso,
                "source": m.source,
                "source_game_id": m.source_game_id,
            }
            with open(folder / "meta.json", "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False, indent=2)

            home_norm = normalize_team_name(m.home_team_name)
            away_norm = normalize_team_name(m.away_team_name)

            # H2H filter
            if {"home_team_name__norm", "away_team_name__norm"}.issubset(df.columns):
                h2h = df[((df["home_team_name__norm"] == home_norm) & (df["away_team_name__norm"] == away_norm)) |
                         ((df["home_team_name__norm"] == away_norm) & (df["away_team_name__norm"] == home_norm))].copy()
            else:
                h2h = pd.DataFrame()
            # Last10 for home
            home_all = df[(df.get("home_team_name__norm", "") == home_norm) | (df.get("away_team_name__norm", "") == home_norm)].copy()
            home_all = home_all.sort_values("scheduled_dt", ascending=False).head(10)
            # Last10 for away
            away_all = df[(df.get("home_team_name__norm", "") == away_norm) | (df.get("away_team_name__norm", "") == away_norm)].copy()
            away_all = away_all.sort_values("scheduled_dt", ascending=False).head(10)

            # Prepare required columns for match CSVs
            def prepare_matches(table: pd.DataFrame) -> pd.DataFrame:
                if table.empty:
                    return table
                cols = {
                    "game_id": "game_id",
                    "scheduled": "scheduled",
                    "home_team_name": "home_team",
                    "away_team_name": "away_team",
                    "home_score": "home_score",
                    "away_score": "away_score",
                    "venue": "venue",
                    "season": "season",
                    "overtime": "overtime",
                }
                out = pd.DataFrame()
                for src, dst in cols.items():
                    if src in table.columns:
                        out[dst] = table[src]
                    else:
                        out[dst] = None
                # margin
                try:
                    out["margin"] = out["home_score"].astype(float) - out["away_score"].astype(float)
                except Exception:
                    out["margin"] = 0
                # source column (unknown per-row, mark as "local-dataset")
                out["source"] = "local-dataset"
                return out

            # Save CSVs
            prepare_matches(h2h).to_csv(folder / "h2h_matches.csv", index=False)
            prepare_matches(home_all).to_csv(folder / "last10_home_matches.csv", index=False)
            prepare_matches(away_all).to_csv(folder / "last10_away_matches.csv", index=False)
    else:
        logger.warning("No upcoming matches or local matches parquet missing. Skipping last10/H2H CSV build.")

    print(f"[OK] Discovery complete. Matches: {len(matches)}")
    print(f"Crosswalk: {crosswalk_path}")
    print(f"Manifest:  {manifest_path}")
    print(f"Run log:   {log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
