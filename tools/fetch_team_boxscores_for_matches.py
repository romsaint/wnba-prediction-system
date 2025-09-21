#!/usr/bin/env python3
"""
Fetch team-focused boxscore data from Sportradar for games listed in a match folder.

Usage:
  python tools/fetch_team_boxscores_for_matches.py --folder "reports/upcoming/Wings_vs_Mercury_2025-09-12" \
      --team_keys "wings,dallas wings" --out_csv team_boxscores_wings.csv

It will read h2h/last10 CSVs in the folder, fetch boxscore for each game_id via
  https://api.sportradar.com/wnba/trial/v8/en/games/{gameid}/boxscore.json?api_key=...
and extract team scoring breakdown for the team of interest (home/away) per game.

Requires env SPORTRADAR_API_KEY.
"""
import argparse
import os
from pathlib import Path
from typing import List, Dict, Any
import requests
import pandas as pd
import json


def norm(s: str) -> str:
    return (s or '').lower().replace('.', '').replace('_', ' ').strip()


def is_team(name: str, keys: List[str]) -> bool:
    n = norm(name)
    return any(k in n for k in keys)


def load_match_games(folder: Path) -> pd.DataFrame:
    dfs = []
    for fname in ["h2h_matches.csv", "last10_home_matches.csv", "last10_away_matches.csv"]:
        p = folder / fname
        if p.exists():
            try:
                df = pd.read_csv(p)
                dfs.append(df)
            except Exception:
                pass
    if not dfs:
        return pd.DataFrame()
    all_df = pd.concat(dfs, ignore_index=True)
    if 'game_id' not in all_df.columns:
        return pd.DataFrame()
    all_df = all_df.drop_duplicates(subset=['game_id'], keep='last')
    return all_df


def fetch_boxscore(game_id: str, api_key: str, raw_dir: Path) -> Dict[str, Any] | None:
    url = f"https://api.sportradar.com/wnba/trial/v8/en/games/{game_id}/boxscore.json?api_key={api_key}"
    try:
        r = requests.get(url, timeout=20)
        if r.status_code != 200:
            # Save raw error
            try:
                raw_dir.mkdir(parents=True, exist_ok=True)
                (raw_dir / f"sportradar_boxscore_{game_id}_error_{r.status_code}.txt").write_text(r.text[:4000], encoding='utf-8')
            except Exception:
                pass
            return None
        data = r.json()
        try:
            raw_dir.mkdir(parents=True, exist_ok=True)
            (raw_dir / f"sportradar_boxscore_{game_id}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
        except Exception:
            pass
        return data
    except Exception:
        return None


def extract_team_scoring(game_id: str, data: Dict[str, Any], team_keys: List[str]) -> Dict[str, Any] | None:
    # Determine whether interested team is home or away by name match
    home = (data.get('home') or data.get('team') or {}).get('name') if isinstance(data.get('home'), dict) else (data.get('home', {}) or {}).get('name')
    away = (data.get('away') or {}).get('name') if isinstance(data.get('away'), dict) else (data.get('away', {}) or {}).get('name')
    target_side = None
    if home and is_team(home, team_keys):
        target_side = 'home'
    elif away and is_team(away, team_keys):
        target_side = 'away'
    else:
        return None

    # Scoring by periods may be under team.scoring.quarter/half/overtime
    team = data.get(target_side, {})
    total_points = team.get('points')
    scoring = team.get('scoring', {}) if isinstance(team, dict) else {}
    periods = []
    for key in ['quarter', 'half']:
        seq = scoring.get(key, [])
        for p in seq:
            periods.append({'type': key, 'number': p.get('number'), 'points': p.get('points')})
    for p in scoring.get('overtime', []) or []:
        periods.append({'type': 'overtime', 'number': p.get('number'), 'points': p.get('points')})

    # Flatten periods to fixed columns Q1..Q4 and OT sum
    q_points: Dict[str, Any] = {}
    for p in periods:
        if p['type'] == 'quarter' and p['number'] in (1, 2, 3, 4):
            q_points[f"Q{p['number']}"] = p.get('points')
    ot_total = sum(x.get('points') or 0 for x in periods if x['type'] == 'overtime') if periods else 0

    row = {
        'game_id': game_id,
        'team_side': target_side,
        'team_name': home if target_side == 'home' else away,
        'total_points': total_points,
        'Q1': q_points.get('Q1'),
        'Q2': q_points.get('Q2'),
        'Q3': q_points.get('Q3'),
        'Q4': q_points.get('Q4'),
        'OT_total': ot_total,
    }
    return row


def run(folder: Path, team_keys: List[str], out_csv: Path) -> int:
    api_key = os.getenv('SPORTRADAR_API_KEY')
    if not api_key:
        print('[ERROR] SPORTRADAR_API_KEY is not set')
        return 1

    games = load_match_games(folder)
    if games.empty:
        print('[WARN] No games found in folder')
        return 0

    raw_dir = folder / 'raw_responses'
    rows: List[Dict[str, Any]] = []
    for _, r in games.iterrows():
        gid = str(r.get('game_id')) if r.get('game_id') is not None else None
        if not gid:
            continue
        data = fetch_boxscore(gid, api_key, raw_dir)
        if not data:
            continue
        row = extract_team_scoring(gid, data, team_keys)
        if row:
            rows.append(row)

    if rows:
        out_df = pd.DataFrame(rows)
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        out_df.to_csv(out_csv, index=False)
        print(f'[OK] Saved {len(out_df)} rows to {out_csv}')
    else:
        print('[INFO] No rows extracted')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--folder', required=True, help='Path to match folder under reports/upcoming')
    ap.add_argument('--team_keys', required=True, help='Comma-separated keys for matching the team of interest')
    ap.add_argument('--out_csv', required=True, help='Output CSV path')
    args = ap.parse_args()

    folder = Path(args.folder)
    team_keys = [k.strip() for k in args.team_keys.split(',') if k.strip()]
    out_csv = Path(args.out_csv)
    raise SystemExit(run(folder, team_keys, out_csv))


if __name__ == '__main__':
    main()




