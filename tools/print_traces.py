#!/usr/bin/env python3
import os
import json
from pathlib import Path


def main():
    traces_dir = Path('data/raw/traces')
    if not traces_dir.exists():
        print("No traces found.")
        return
    files = sorted(traces_dir.glob('trace_*.json'))
    files = files[-5:]
    for fp in files:
        try:
            with fp.open('r', encoding='utf-8') as f:
                data = json.load(f)
            print(f"=== {fp.name} ===")
            print(f"match: {data.get('match')}")
            print(f"favorite: {data.get('favorite')}")
            odds_detail = data.get('odds_detail')
            if odds_detail:
                print(f"bookmaker: {odds_detail.get('bookmaker')} home_odds: {odds_detail.get('home_odds')} away_odds: {odds_detail.get('away_odds')}")
            print(f"probs_raw: {data.get('probs_raw')}")
            print(f"favorite_prob: {data.get('favorite_prob')} implied_prob: {data.get('implied_prob')} adjusted_prob: {data.get('adjusted_prob')}")
            print(f"kelly_pct: {data.get('kelly_pct')} expected_return: {data.get('expected_return')}")
            print()
        except Exception as e:
            print(f"Failed to read {fp}: {e}")


if __name__ == '__main__':
    main()


