#!/usr/bin/env python3
"""
Build wnba_real_matches.parquet from schedules JSONs (schedules/*.json)
Each schedule file is expected to be a JSON list or object with games entries.
Output: data/parquet/matches/wnba_real_matches.parquet
"""
import json
from pathlib import Path
import pandas as pd

def load_schedule(path: Path) -> pd.DataFrame:
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        return pd.DataFrame()

    games = []
    # Accept both {"games": [...]} and list([...])
    raw_games = []
    if isinstance(data, dict) and 'games' in data:
        raw_games = data['games']
    elif isinstance(data, list):
        raw_games = data

    for g in raw_games:
        try:
            game_id = g.get('id') or g.get('game', {}).get('id') or g.get('game_id')
            scheduled = g.get('scheduled') or g.get('start_time')
            home = (g.get('home', {}) or {}).get('name') or (g.get('home', {}) or {}).get('alias')
            away = (g.get('away', {}) or {}).get('name') or (g.get('away', {}) or {}).get('alias')
            home_score = g.get('home_points') or g.get('home_score')
            away_score = g.get('away_points') or g.get('away_score')
            season = g.get('season', {}).get('year') if isinstance(g.get('season'), dict) else g.get('season')
            venue = (g.get('venue', {}) or {}).get('name')
            overtime = g.get('overtime') or False
            games.append({
                'game_id': game_id,
                'scheduled': scheduled,
                'home_team_name': home,
                'away_team_name': away,
                'home_score': home_score,
                'away_score': away_score,
                'venue': venue,
                'season': season,
                'overtime': overtime,
            })
        except Exception:
            continue

    return pd.DataFrame(games)


def main():
    schedules_dir = Path('schedules')
    out_path = Path('data/parquet/matches/wnba_real_matches.parquet')
    out_path.parent.mkdir(parents=True, exist_ok=True)

    dfs = []
    for p in sorted(schedules_dir.glob('*.json')):
        df = load_schedule(p)
        if not df.empty:
            dfs.append(df)

    if not dfs:
        print('[ERROR] No schedules loaded')
        return 1

    df_all = pd.concat(dfs, ignore_index=True)
    # Derive season from scheduled if missing
    if 'season' in df_all.columns and 'scheduled' in df_all.columns:
        def _derive_season(row):
            val = row.get('season')
            if pd.notna(val) and str(val) != 'None':
                return val
            sched = row.get('scheduled')
            if isinstance(sched, str) and len(sched) >= 4 and sched[:4].isdigit():
                return int(sched[:4])
            return None
        df_all['season'] = df_all.apply(_derive_season, axis=1)
    # Drop duplicates by game_id if present
    if 'game_id' in df_all.columns:
        df_all = df_all.drop_duplicates(subset=['game_id'], keep='last')
    df_all.to_parquet(out_path, index=False)
    print(f'[OK] Saved {len(df_all)} games to {out_path}')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())


