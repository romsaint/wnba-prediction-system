#!/usr/bin/env python3
"""
Fetch boxscore/summary for game_ids referenced in reports/upcoming/* match CSVs
- Reads h2h_matches.csv, last10_home_matches.csv, last10_away_matches.csv per folder
- Uses SportradarPlayerStatsFetcher with schedule-based 404 resolve
- Appends parsed per-player rows to data/player_stats/wnba_player_stats.parquet
- Saves raw responses under reports/upcoming/raw_responses (handled by fetcher)
"""
from pathlib import Path
import pandas as pd
from typing import List, Dict
from datetime import datetime

import sys
from pathlib import Path as _P
root = _P(__file__).resolve().parents[1]
if str(root) not in sys.path:
    sys.path.insert(0, str(root))
from tools.fetch_player_stats_sportradar import SportradarPlayerStatsFetcher
from src.espn_manager import ESPNManager


def read_game_rows(csv_path: Path) -> pd.DataFrame:
    if not csv_path.exists():
        return pd.DataFrame()
    try:
        df = pd.read_csv(csv_path)
        # Expected columns: game_id, scheduled, home_team, away_team
        return df
    except Exception:
        return pd.DataFrame()


def unique_games_for_folder(folder: Path) -> pd.DataFrame:
    dfs: List[pd.DataFrame] = []
    for name in ["h2h_matches.csv", "last10_home_matches.csv", "last10_away_matches.csv"]:
        dfs.append(read_game_rows(folder / name))
    pool = pd.concat([d for d in dfs if not d.empty], ignore_index=True) if any(not d.empty for d in dfs) else pd.DataFrame()
    if pool.empty:
        return pool
    if 'game_id' not in pool.columns:
        return pd.DataFrame()
    pool['scheduled'] = pd.to_datetime(pool.get('scheduled')) if 'scheduled' in pool.columns else pd.NaT
    pool = pool.drop_duplicates(subset=['game_id'], keep='last')
    return pool


def main():
    base_reports = Path('reports/upcoming')
    fetcher = SportradarPlayerStatsFetcher()
    espn = ESPNManager()

    total_games = 0
    total_rows = 0
    for folder in sorted([p for p in base_reports.iterdir() if p.is_dir()]):
        games_df = unique_games_for_folder(folder)
        if games_df.empty:
            continue
        for _, row in games_df.iterrows():
            gid = str(row.get('game_id'))
            scheduled_dt = row.get('scheduled')
            try:
                date_str = pd.to_datetime(scheduled_dt).strftime('%Y-%m-%d') if pd.notna(scheduled_dt) else None
            except Exception:
                date_str = None
            home = row.get('home_team') or row.get('home_team_name') or None
            away = row.get('away_team') or row.get('away_team_name') or None

            data = fetcher.fetch_game_boxscore(
                gid,
                bypass_cache=False,
                fallback_date=date_str,
                fallback_home_team=home,
                fallback_away_team=away,
            )
            rows = []
            if data:
                rows = fetcher.parse_player_stats(data, gid)
            else:
                # ESPN fallback by summary event id if provided in CSV; else skip
                try:
                    # Try to find ESPN event id in meta.json if present
                    meta_path = folder / 'meta.json'
                    espn_event_id = None
                    if meta_path.exists():
                        import json
                        meta = json.loads(meta_path.read_text(encoding='utf-8'))
                        espn_event_id = meta.get('espn_event_id')
                    if espn_event_id:
                        e = espn.get_game_summary(str(espn_event_id))
                        if e and 'player_stats' in e:
                            ps = e['player_stats']
                            # Map ESPN fields to our schema minimally
                            mapped = []
                            for s in ps:
                                mapped.append({
                                    'game_id': gid,
                                    'scheduled': date_str or '',
                                    'home_team': home or '',
                                    'away_team': away or '',
                                    'team': s.get('team_id', ''),
                                    'player_id': s.get('player_id', ''),
                                    'player_name': None,  # ESPN payload doesn't include full name here reliably
                                    'jersey_number': None,
                                    'position': None,
                                    'starter': None,
                                    'minutes': None,
                                    'points': s.get('stat_value') if s.get('stat_name') == 'points' else None,
                                    'rebounds': None,
                                    'offensive_rebounds': None,
                                    'defensive_rebounds': None,
                                    'assists': None,
                                    'steals': None,
                                    'blocks': None,
                                    'turnovers': None,
                                    'personal_fouls': None,
                                    'field_goals_made': None,
                                    'field_goals_attempted': None,
                                    'field_goal_percentage': None,
                                    'three_points_made': None,
                                    'three_points_attempted': None,
                                    'three_point_percentage': None,
                                    'free_throws_made': None,
                                    'free_throws_attempted': None,
                                    'free_throw_percentage': None,
                                    'plus_minus': None,
                                    'source': 'espn',
                                })
                            rows = mapped
                except Exception:
                    pass
            if rows:
                # Append to parquet via tools.create_upcoming_match_reports logic already writes; here return rows
                df_rows = pd.DataFrame(rows)
                out_parquet = Path('data/player_stats/wnba_player_stats.parquet')
                out_parquet.parent.mkdir(parents=True, exist_ok=True)
                if out_parquet.exists():
                    try:
                        prev = pd.read_parquet(out_parquet)
                        merged = pd.concat([prev, df_rows], ignore_index=True)
                    except Exception:
                        merged = df_rows
                else:
                    merged = df_rows
                # Drop dupes by game_id+player_id if present
                if {'game_id','player_id'}.issubset(merged.columns):
                    merged = merged.drop_duplicates(subset=['game_id','player_id'], keep='last')
                merged.to_parquet(out_parquet, index=False)
                total_rows += len(df_rows)
                total_games += 1

    print(f"[OK] Boxscores fetched: games={total_games}, player_rows={total_rows}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())


