#!/usr/bin/env python3
import argparse
from pathlib import Path
import pandas as pd


def norm(s: str) -> str:
    return (s or '').lower().replace('.', '').replace('_', ' ').strip()


def is_team(name: str, keys: list[str]) -> bool:
    n = norm(name)
    return any(k in n for k in keys)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--parquet', default='data/parquet/matches/wnba_real_matches.parquet')
    ap.add_argument('--home_keys', required=True, help='Comma-separated keys for home team matching')
    ap.add_argument('--away_keys', required=True, help='Comma-separated keys for away team matching')
    ap.add_argument('--cutoff', required=True, help='YYYY-MM-DD (only matches before this date)')
    args = ap.parse_args()

    df = pd.read_parquet(args.parquet)
    df = df[df['home_score'].notna() & df['away_score'].notna()].copy()
    df['scheduled_dt'] = pd.to_datetime(df['scheduled'], errors='coerce', utc=True)
    cutoff = pd.to_datetime(args.cutoff).tz_localize('UTC')

    home_keys = [k.strip() for k in args.home_keys.split(',') if k.strip()]
    away_keys = [k.strip() for k in args.away_keys.split(',') if k.strip()]

    cols = ['scheduled', 'home_team_name', 'away_team_name', 'home_score', 'away_score', 'venue']

    mask_home = (df['scheduled_dt'] < cutoff) & (
        df['home_team_name'].apply(lambda x: is_team(x, home_keys)) |
        df['away_team_name'].apply(lambda x: is_team(x, home_keys))
    )
    last10_home = df[mask_home].sort_values('scheduled_dt', ascending=False).head(10)

    mask_away = (df['scheduled_dt'] < cutoff) & (
        df['home_team_name'].apply(lambda x: is_team(x, away_keys)) |
        df['away_team_name'].apply(lambda x: is_team(x, away_keys))
    )
    last10_away = df[mask_away].sort_values('scheduled_dt', ascending=False).head(10)

    h2h = df[
        (
            df['home_team_name'].apply(lambda x: is_team(x, home_keys)) & df['away_team_name'].apply(lambda x: is_team(x, away_keys))
        ) |
        (
            df['home_team_name'].apply(lambda x: is_team(x, away_keys)) & df['away_team_name'].apply(lambda x: is_team(x, home_keys))
        )
    ].sort_values('scheduled_dt', ascending=True)

    print(f"Last 10 — {home_keys[0].title()} (<= {args.cutoff}): {len(last10_home)} games")
    if not last10_home.empty:
        print(last10_home[cols].to_string(index=False))
    print()
    print(f"Last 10 — {away_keys[0].title()} (<= {args.cutoff}): {len(last10_away)} games")
    if not last10_away.empty:
        print(last10_away[cols].to_string(index=False))
    print()
    print(f"H2H all-time {home_keys[0].title()} vs {away_keys[0].title()}: {len(h2h)} games")
    if not h2h.empty:
        print(h2h[cols].to_string(index=False))


if __name__ == '__main__':
    main()


