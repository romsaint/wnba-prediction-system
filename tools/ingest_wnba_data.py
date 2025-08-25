import os
import json
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


ESPN_BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba"


def utc_now() -> str:
    return datetime.utcnow().isoformat()


def log_init() -> Dict[str, str]:
    os.makedirs("logs", exist_ok=True)
    return {
        "overhaul": os.path.join("logs", "overhaul.log"),
        "errors": os.path.join("logs", "errors.log"),
    }


def wlog(paths: Dict[str, str], msg: str) -> None:
    with open(paths["overhaul"], "a", encoding="utf-8") as f:
        f.write(f"{utc_now()} {msg}\n")


def werr(paths: Dict[str, str], msg: str) -> None:
    with open(paths["errors"], "a", encoding="utf-8") as f:
        f.write(f"{utc_now()} {msg}\n")


def make_http() -> requests.Session:
    sess = requests.Session()
    retry = Retry(total=3, backoff_factor=0.5, status_forcelist=[429, 500, 502, 503, 504])
    adapter = HTTPAdapter(max_retries=retry)
    sess.mount("http://", adapter)
    sess.mount("https://", adapter)
    sess.headers.update({"User-Agent": "wnba-betting-overhaul/1.0"})
    return sess


def read_local_players(logs: Dict[str, str]) -> pd.DataFrame:
    paths = ["2024-players.txt", "2025-players.txt"]
    frames: List[pd.DataFrame] = []
    for p in paths:
        if os.path.exists(p):
            try:
                df = pd.read_csv(p)
                frames.append(df)
                wlog(logs, f"Loaded {p} rows={len(df)}")
            except Exception as e:
                werr(logs, f"Failed reading {p}: {e}")
        else:
            wlog(logs, f"Missing local player file: {p}")
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True, sort=False)
    # normalize columns
    df.columns = [str(c).strip() for c in df.columns]
    if "Team" in df.columns and "team" not in df.columns:
        df = df.rename(columns={"Team": "team"})
    if "Player" in df.columns and "player" not in df.columns:
        df = df.rename(columns={"Player": "player"})
    return df


def espn_schedule(sess: requests.Session, logs: Dict[str, str], start: str, end: str) -> List[Dict[str, Any]]:
    try:
        url = f"{ESPN_BASE}/scoreboard"
        params = {"dates": f"{start}-{end}"}
        wlog(logs, f"GET {url} {params}")
        r = sess.get(url, params=params, timeout=20)
        r.raise_for_status()
        data = r.json()
        return data.get("events", [])
    except Exception as e:
        werr(logs, f"ESPN schedule error: {e}")
        return []


def espn_team_roster(sess: requests.Session, logs: Dict[str, str], team_id: str) -> List[Dict[str, Any]]:
    try:
        url = f"{ESPN_BASE}/teams/{team_id}"
        wlog(logs, f"GET {url}")
        r = sess.get(url, timeout=20)
        r.raise_for_status()
        data = r.json()
        athletes = data.get("team", {}).get("athletes", [])
        roster: List[Dict[str, Any]] = []
        for grp in athletes:
            for a in grp.get("items", []):
                roster.append({
                    "espn_player_id": a.get("id"),
                    "fullName": a.get("fullName"),
                    "position": a.get("position", {}).get("abbreviation"),
                })
        return roster
    except Exception as e:
        werr(logs, f"ESPN roster error {team_id}: {e}")
        return []


def odds_api(sess: requests.Session, logs: Dict[str, str]) -> List[Dict[str, Any]]:
    key = os.getenv("ODDS_API_KEY")
    if not key:
        wlog(logs, "ODDS_API_KEY missing; odds will be NA")
        return []
    try:
        url = "https://api.the-odds-api.com/v4/sports/basketball_wnba/odds"
        params = {"apiKey": key, "regions": "us", "markets": "h2h,totals"}
        wlog(logs, f"GET {url} {params}")
        r = sess.get(url, params=params, timeout=20)
        r.raise_for_status()
        data = r.json()
        return data if isinstance(data, list) else []
    except Exception as e:
        werr(logs, f"Odds API error: {e}")
        return []


def sportradar_player(sess: requests.Session, logs: Dict[str, str], player_id: str, season_year: int) -> Dict[str, Any]:
    api_key = os.getenv("SPORTRADAR_API_KEY")
    if not api_key:
        return {"status": "NA"}
    base = "https://api.sportradar.us/wnba/trial/v8/en"
    url = f"{base}/seasons/{season_year}/REG/players/{player_id}/gamelogs.json"
    try:
        params = {"api_key": api_key}
        wlog(logs, f"GET {url}")
        r = sess.get(url, params=params, timeout=20)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        werr(logs, f"Sportradar logs error {player_id}: {e}")
        return {"status": "NA"}


def main() -> None:
    logs = log_init()
    os.makedirs("data", exist_ok=True)
    os.makedirs("reports", exist_ok=True)
    sess = make_http()

    start_env = os.getenv("PRED_START_DATE")
    end_env = os.getenv("PRED_END_DATE")
    start_dt = datetime.strptime(start_env, "%Y-%m-%d") if start_env else datetime.utcnow()
    end_dt = datetime.strptime(end_env, "%Y-%m-%d") if end_env else (start_dt + timedelta(days=6))
    start = start_dt.strftime("%Y%m%d")
    end = end_dt.strftime("%Y%m%d")

    # Local players
    players_df = read_local_players(logs)

    # ESPN schedule
    events = espn_schedule(sess, logs, start, end)
    # Serialize raw schedule
    sched_path = os.path.join("data", f"schedule_{start}_{end}.json")
    with open(sched_path, "w", encoding="utf-8") as f:
        json.dump({"events": events, "timestamp": utc_now()}, f, ensure_ascii=False, indent=2)

    # Build matches dataset
    rows: List[Dict[str, Any]] = []
    team_name_map = {
        "Atlanta Dream": "ATL", "Chicago Sky": "CHI", "Connecticut Sun": "CON", "Dallas Wings": "DAL",
        "Indiana Fever": "IND", "Las Vegas Aces": "LVA", "Los Angeles Sparks": "LAS", "Minnesota Lynx": "MIN",
        "New York Liberty": "NYL", "Phoenix Mercury": "PHO", "Seattle Storm": "SEA", "Washington Mystics": "WAS",
        "Golden State Valkyries": "GSV",
    }
    for ev in events:
        comp = (ev.get("competitions") or [{}])[0]
        comps = comp.get("competitors", [])
        if len(comps) != 2:
            continue
        home = next((c for c in comps if c.get("homeAway") == "home"), None)
        away = next((c for c in comps if c.get("homeAway") == "away"), None)
        if not home or not away:
            continue
        home_name = home.get("team", {}).get("displayName")
        away_name = away.get("team", {}).get("displayName")
        home_abbr = team_name_map.get(home_name, home_name)
        away_abbr = team_name_map.get(away_name, away_name)
        rows.append({
            "match_id": ev.get("id"),
            "date": ev.get("date"),
            "home_team": home_name,
            "away_team": away_name,
            "home_abbr": home_abbr,
            "away_abbr": away_abbr,
            "home_team_id": home.get("team", {}).get("id"),
            "away_team_id": away.get("team", {}).get("id"),
        })

    matches_df = pd.DataFrame(rows)

    # ESPN rosters per team
    rosters: List[Dict[str, Any]] = []
    seen_team_ids: set = set()
    for team_id in list(matches_df.get("home_team_id", [])) + list(matches_df.get("away_team_id", [])):
        if not team_id or team_id in seen_team_ids:
            continue
        seen_team_ids.add(team_id)
        roster = espn_team_roster(sess, logs, str(team_id))
        for p in roster:
            p["team_id"] = team_id
            rosters.append(p)
        time.sleep(0.25)
    roster_df = pd.DataFrame(rosters)

    # Odds
    odds_payload = odds_api(sess, logs)
    odds_rows: List[Dict[str, Any]] = []
    for it in odds_payload:
        home_team = it.get("home_team")
        away_team = it.get("away_team")
        row: Dict[str, Any] = {"home_team": home_team, "away_team": away_team, "home_odds": "NA", "away_odds": "NA", "total_line": "NA"}
        bms = it.get("bookmakers", [])
        if bms:
            markets = bms[0].get("markets", [])
            for mk in markets:
                if mk.get("key") == "h2h":
                    for o in mk.get("outcomes", []):
                        if o.get("name") == home_team:
                            row["home_odds"] = o.get("price", "NA")
                        elif o.get("name") == away_team:
                            row["away_odds"] = o.get("price", "NA")
                if mk.get("key") == "totals":
                    outs = mk.get("outcomes", [])
                    if outs:
                        row["total_line"] = outs[0].get("point", "NA")
        odds_rows.append(row)
    odds_df = pd.DataFrame(odds_rows)

    # Minimal enrichment join by team abbreviations to attach some local aggregates
    team_stats = pd.DataFrame()
    if not players_df.empty and "team" in players_df.columns:
        # Basic per-team averages
        numeric_cols = players_df.select_dtypes(include=["number"]).columns.tolist()
        if numeric_cols:
            team_stats = players_df.groupby("team")[numeric_cols].mean().reset_index().rename(columns={"team": "abbr"})

    # Merge matches with odds (robust to missing odds or schema)
    enriched = matches_df.copy()
    if not odds_df.empty and {"home_team", "away_team"}.issubset(odds_df.columns):
        enriched = matches_df.merge(
            odds_df[["home_team", "away_team", "home_odds", "away_odds", "total_line"]],
            how="left",
            on=["home_team", "away_team"],
        )
    else:
        enriched["home_odds"] = "NA"
        enriched["away_odds"] = "NA"
        enriched["total_line"] = "NA"
    # Attach team features if present
    if not team_stats.empty:
        enriched = enriched.merge(team_stats.add_prefix("home_"), how="left", left_on="home_abbr", right_on="home_abbr")
        enriched = enriched.merge(team_stats.add_prefix("away_"), how="left", left_on="away_abbr", right_on="away_abbr")

    # Save outputs
    players_out = os.path.join("data", "players_enriched.parquet")
    matches_out = os.path.join("data", "matches_enriched.parquet")
    players_csv = os.path.join("data", "players_enriched.csv")
    matches_csv = os.path.join("data", "matches_enriched.csv")
    teammap_out = os.path.join("reports", "team_name_map.json")
    try:
        if not players_df.empty:
            try:
                players_df.to_parquet(players_out, index=False)
            except Exception:
                players_df.to_csv(players_csv, index=False)
                players_out = players_csv
        try:
            enriched.to_parquet(matches_out, index=False)
        except Exception:
            enriched.to_csv(matches_csv, index=False)
            matches_out = matches_csv
        with open(teammap_out, "w", encoding="utf-8") as f:
            json.dump(team_name_map, f, ensure_ascii=False, indent=2)
        print(json.dumps({
            "players_output": players_out if not players_df.empty else "NA",
            "matches_output": matches_out,
            "schedule_json": sched_path,
            "team_name_map": teammap_out,
        }))
    except Exception as e:
        werr(logs, f"Failed saving outputs: {e}")
        print(json.dumps({"error": str(e)}))


if __name__ == "__main__":
    main()


