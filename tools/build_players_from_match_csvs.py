#!/usr/bin/env python3
"""
Build player-level CSVs (last10 and H2H) for each upcoming match folder
using ONLY existing match CSVs with game_id and direct Sportradar boxscore fetches.

Outputs per folder (if data available):
  - players_last10_home.csv
  - players_last10_away.csv
  - players_h2h_home.csv
  - players_h2h_away.csv

Notes:
- No raw responses are saved. Only compact CSVs are written.
- ESPN fallback is skipped for speed; relies on Sportradar only.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime

import pandas as pd

# Local imports
import sys
sys.path.append(str(Path(__file__).resolve().parents[1] / 'src'))
from providers.optimized_sportradar_client import OptimizedSportradarClient  # type: ignore


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def _collect_game_ids(folder: Path) -> Dict[str, List[Dict[str, Any]]]:
    out: Dict[str, List[Dict[str, Any]]] = {
        "last10_home": [],
        "last10_away": [],
        "h2h": [],
    }
    for name, key in [
        ("last10_home_matches.csv", "last10_home"),
        ("last10_away_matches.csv", "last10_away"),
        ("h2h_matches.csv", "h2h"),
    ]:
        df = _read_csv(folder / name)
        if df.empty:
            continue
        # Normalize expected columns
        cols = {c.lower(): c for c in df.columns}
        gid_col = cols.get("game_id") or "game_id"
        sched_col = cols.get("scheduled") or "scheduled"
        home_col = cols.get("home_team") or cols.get("home_team_name") or "home_team"
        away_col = cols.get("away_team") or cols.get("away_team_name") or "away_team"
        for _, r in df.iterrows():
            out[key].append({
                "game_id": str(r.get(gid_col, "")).strip(),
                "scheduled": str(r.get(sched_col, "")),
                "home": str(r.get(home_col, "")),
                "away": str(r.get(away_col, "")),
            })
    return out


def _normalize_sportradar_players(srd: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    """Extract per-player rows and team names from Sportradar boxscore JSON.
    Returns (players, teams) where teams = {"home": name, "away": name}
    """
    players: List[Dict[str, Any]] = []
    teams = {"home": "", "away": ""}
    try:
        game = srd.get("game", {})
        teams["home"] = game.get("home", {}).get("name", "")
        teams["away"] = game.get("away", {}).get("name", "")
        # Team stats include players
        for side in ("home", "away"):
            tnode = srd.get("statistics", {}).get(side, {})
            tname = tnode.get("team", {}).get("name", teams[side])
            for p in tnode.get("players", []) or []:
                st = p.get("statistics", {}) or {}
                players.append({
                    "player_id": p.get("id", ""),
                    "player_name": p.get("full_name", ""),
                    "team": tname,
                    "minutes": st.get("minutes", 0),
                    "points": st.get("points", 0),
                    "rebounds": st.get("rebounds", 0),
                    "assists": st.get("assists", 0),
                    "steals": st.get("steals", 0),
                    "blocks": st.get("blocks", 0),
                    "turnovers": st.get("turnovers", 0),
                    "fgm": st.get("field_goals_made", 0),
                    "fga": st.get("field_goals_att", 0),
                    "fg_pct": st.get("field_goal_pct", 0),
                    "tpm": st.get("three_points_made", 0),
                    "tpa": st.get("three_points_att", 0),
                    "tp_pct": st.get("three_point_pct", 0),
                    "ftm": st.get("free_throws_made", 0),
                    "fta": st.get("free_throws_att", 0),
                    "ft_pct": st.get("free_throw_pct", 0),
                })
    except Exception:
        pass
    return players, teams


def _write_players_csv(rows: List[Dict[str, Any]], path: Path) -> None:
    cols = [
        "game_id", "date", "team", "opponent", "home_or_away",
        "player_id", "player_name", "minutes", "points", "rebounds", "assists",
        "steals", "blocks", "turnovers", "fgm", "fga", "fg_pct",
        "tpm", "tpa", "tp_pct", "ftm", "fta", "ft_pct",
    ]
    df = pd.DataFrame(rows)
    # Ensure all columns exist
    for c in cols:
        if c not in df.columns:
            df[c] = None
    df = df[cols]
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8")


def process_match_folder(client: OptimizedSportradarClient, folder: Path) -> None:
    """Build player CSVs for a single match folder."""
    ids = _collect_game_ids(folder)
    if not any(ids.values()):
        return

    # Parse teams from folder name
    name = folder.name
    if "_vs_" not in name:
        return
    home_name = name.split("_vs_")[0].replace("_", " ")
    away_date = name.split("_vs_")[1]
    parts = away_date.rsplit("_", 1)
    away_name = parts[0].replace("_", " ") if len(parts) == 2 else away_date.replace("_", " ")

    def fetch_rows(game_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for g in game_list:
            gid = g.get("game_id")
            if not gid:
                continue
            data = client.get_boxscore(str(gid), use_cache=True)
            if not data:
                continue
            players, tm = _normalize_sportradar_players(data)
            # Determine opponent/home-away by matching to normalized team names if possible
            for pr in players:
                team = pr.get("team") or ""
                # Heuristic: if equals to home_name/away_name case-insensitive
                if team.lower() == home_name.lower():
                    opponent = away_name
                    hoa = "home"
                elif team.lower() == away_name.lower():
                    opponent = home_name
                    hoa = "away"
                else:
                    # Fallback using SR teams map
                    if team == tm.get("home"):
                        opponent = tm.get("away", "")
                        hoa = "home"
                    elif team == tm.get("away"):
                        opponent = tm.get("home", "")
                        hoa = "away"
                    else:
                        opponent = ""
                        hoa = ""
                rows.append({
                    **pr,
                    "game_id": gid,
                    "date": g.get("scheduled", ""),
                    "team": team,
                    "opponent": opponent,
                    "home_or_away": hoa,
                })
        return rows

    # Build lists
    last10_home_rows = fetch_rows(ids.get("last10_home", []))
    last10_away_rows = fetch_rows(ids.get("last10_away", []))
    h2h_rows = fetch_rows(ids.get("h2h", []))

    # Split h2h by side for clearer files
    h2h_home_rows = [r for r in h2h_rows if r.get("team", "").lower() == home_name.lower()]
    h2h_away_rows = [r for r in h2h_rows if r.get("team", "").lower() == away_name.lower()]

    # Write
    _write_players_csv(last10_home_rows, folder / "players_last10_home.csv")
    _write_players_csv(last10_away_rows, folder / "players_last10_away.csv")
    _write_players_csv(h2h_home_rows, folder / "players_h2h_home.csv")
    _write_players_csv(h2h_away_rows, folder / "players_h2h_away.csv")


def main() -> int:
    # Require Sportradar API key
    api_key = os.getenv("SPORTRADAR_API_KEY")
    if not api_key:
        print("Error: SPORTRADAR_API_KEY not set")
        return 1
    client = OptimizedSportradarClient(api_key=api_key)

    base = Path("reports/upcoming")
    if not base.exists():
        print("Error: reports/upcoming not found")
        return 1

    folders = [p for p in base.iterdir() if p.is_dir()]
    for f in folders:
        process_match_folder(client, f)
    print(f"OK: player CSVs built for {len(folders)} folders")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


