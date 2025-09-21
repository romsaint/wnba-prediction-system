#!/usr/bin/env python3
"""
Build upcoming folders from ESPN schedule (3 days) and write last10/h2h match CSVs
using local real matches parquet only. No model data, no raw responses.
"""
from __future__ import annotations

import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any

import sys
sys.path.append('src')
from espn_manager import ESPNManager  # type: ignore


def warsaw_today() -> datetime:
    try:
        import zoneinfo
        tz = zoneinfo.ZoneInfo('Europe/Warsaw')
        return datetime.now(tz)
    except Exception:
        return datetime.now(timezone.utc)


def normalize_team(name: str) -> str:
    name = str(name or '').strip()
    mapping = {
        'Aces': 'Las Vegas Aces',
        'Dream': 'Atlanta Dream', 
        'Fever': 'Indiana Fever',
        'Liberty': 'New York Liberty',
        'Lynx': 'Minnesota Lynx',
        'Mercury': 'Phoenix Mercury',
        'Mystics': 'Washington Mystics',
        'Sky': 'Chicago Sky',
        'Sparks': 'Los Angeles Sparks',
        'Storm': 'Seattle Storm',
        'Sun': 'Connecticut Sun',
        'Valkyries': 'Golden State Valkyries',
        'Wings': 'Dallas Wings',
    }
    return mapping.get(name, name)


def load_matches_parquet(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_parquet(path)
    except Exception:
        return pd.DataFrame()


def save_csv(df: pd.DataFrame, path: Path, columns: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if df is None or df.empty:
        empty = pd.DataFrame(columns=columns)
        empty.to_csv(path, index=False, encoding='utf-8')
    else:
        # Ensure column order/superset
        for c in columns:
            if c not in df.columns:
                df[c] = None
        df = df[columns]
        df.to_csv(path, index=False, encoding='utf-8')


def build_last10(df_matches: pd.DataFrame, team: str) -> pd.DataFrame:
    if df_matches.empty:
        return pd.DataFrame()
    t = normalize_team(team)
    df = df_matches[(df_matches['home_team_name'] == t) | (df_matches['away_team_name'] == t)].copy()
    if df.empty:
        return pd.DataFrame()
    df['scheduled'] = pd.to_datetime(df.get('scheduled'))
    df = df.sort_values('scheduled', ascending=False).head(10)
    # Standardize columns
    out = pd.DataFrame({
        'game_id': df.get('game_id'),
        'scheduled': df.get('scheduled').dt.strftime('%Y-%m-%dT%H:%M:%S%z') if 'scheduled' in df else None,
        'home_team': df.get('home_team_name'),
        'away_team': df.get('away_team_name'),
        'home_score': df.get('home_score'),
        'away_score': df.get('away_score'),
        'venue': df.get('venue'),
        'season': df.get('season'),
        'overtime': df.get('overtime'),
        'margin': (df.get('home_score') - df.get('away_score')) if 'home_score' in df and 'away_score' in df else None,
    })
    return out


def build_h2h(df_matches: pd.DataFrame, home: str, away: str) -> pd.DataFrame:
    if df_matches.empty:
        return pd.DataFrame()
    h = normalize_team(home)
    a = normalize_team(away)
    df = df_matches[
        ((df_matches['home_team_name'] == h) & (df_matches['away_team_name'] == a)) |
        ((df_matches['home_team_name'] == a) & (df_matches['away_team_name'] == h))
    ].copy()
    if df.empty:
        return pd.DataFrame()
    df['scheduled'] = pd.to_datetime(df.get('scheduled'))
    df = df.sort_values('scheduled', ascending=False)
    out = pd.DataFrame({
        'game_id': df.get('game_id'),
        'scheduled': df.get('scheduled').dt.strftime('%Y-%m-%dT%H:%M:%S%z') if 'scheduled' in df else None,
        'home_team': df.get('home_team_name'),
        'away_team': df.get('away_team_name'),
        'home_score': df.get('home_score'),
        'away_score': df.get('away_score'),
        'venue': df.get('venue'),
        'season': df.get('season'),
        'overtime': df.get('overtime'),
        'margin': (df.get('home_score') - df.get('away_score')) if 'home_score' in df and 'away_score' in df else None,
    })
    return out


def main() -> int:
    reports_dir = Path('reports/upcoming')
    reports_dir.mkdir(parents=True, exist_ok=True)

    # ESPN schedule 3-day
    em = ESPNManager()
    sched = em.get_3_day_schedule()
    if sched is None or len(sched) == 0:
        print('No ESPN schedule available for next 3 days')
        return 0

    # Load local real matches parquet
    parquet = Path('data/parquet/matches/wnba_real_matches.parquet')
    matches = load_matches_parquet(parquet)
    if matches.empty:
        print('Local matches parquet empty; cannot build last10/h2h')
        return 1

    # Iterate events
    count = 0
    for _, r in sched.iterrows():
        # ESPNManager returns columns: date, home_team, away_team (short); provide .*_full_name elsewhere
        home = normalize_team(r.get('home_team_full_name') or r.get('home_team') or r.get('home') or '')
        away = normalize_team(r.get('away_team_full_name') or r.get('away_team') or r.get('away') or '')
        date_raw = r.get('date') or r.get('game_date') or ''
        date_str = str(date_raw)[:10]
        if not home or not away or not date_str:
            continue
        folder = reports_dir / f"{home.replace(' ','_')}_vs_{away.replace(' ','_')}_{date_str}"
        folder.mkdir(parents=True, exist_ok=True)

        # Build CSVs
        h2h = build_h2h(matches, home, away)
        last10_home = build_last10(matches, home)
        last10_away = build_last10(matches, away)

        base_cols = ['game_id','scheduled','home_team','away_team','home_score','away_score','venue','season','overtime','margin']
        save_csv(h2h, folder / 'h2h_matches.csv', base_cols)
        save_csv(last10_home, folder / 'last10_home_matches.csv', base_cols)
        save_csv(last10_away, folder / 'last10_away_matches.csv', base_cols)
        count += 1

    print(f'OK: built base last10/h2h for {count} folders')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())


