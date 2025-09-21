#!/usr/bin/env python3
"""
Fetch team-focused boxscores for all upcoming match folders.
Uses SPORTRADAR_API_KEY from environment.
Output CSVs per folder:
  team_boxscores_home.csv
  team_boxscores_away.csv
"""
from pathlib import Path
import json
from typing import List

import sys
from pathlib import Path as _P
root = _P(__file__).resolve().parents[1]
if str(root) not in sys.path:
    sys.path.insert(0, str(root))
from tools.fetch_team_boxscores_for_matches import run as run_team_fetch


def make_keys(name: str) -> List[str]:
    n = (name or '').lower()
    return [n, n.replace('_', ' ').replace('.', ' ')]


def main() -> int:
    base = Path('reports/upcoming')
    if not base.exists():
        print('[ERROR] reports/upcoming not found')
        return 1
    folders = [p for p in base.iterdir() if p.is_dir()]
    total = 0
    for folder in sorted(folders):
        # Require presence of match CSVs with game_id
        needed = [folder / 'h2h_matches.csv', folder / 'last10_home_matches.csv', folder / 'last10_away_matches.csv']
        if not any(p.exists() for p in needed):
            continue
        home = None
        away = None
        meta_path = folder / 'meta.json'
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text(encoding='utf-8'))
                home = meta.get('home_canonical') or meta.get('home')
                away = meta.get('away_canonical') or meta.get('away')
            except Exception:
                pass
        # Derive from folder name if still missing: Home_vs_Away_YYYY-MM-DD
        if not home or not away:
            parts = folder.name.split('_vs_')
            if len(parts) >= 2:
                home = home or parts[0].replace('_', ' ')
                tail = parts[1].split('_')
                if len(tail) >= 3:
                    away = away or ' '.join(tail[:-3]).replace('_', ' ')
                else:
                    away = away or parts[1].replace('_', ' ')
        if not home or not away:
            continue

        # Home team
        out_home = folder / 'team_boxscores_home.csv'
        run_team_fetch(folder, make_keys(home), out_home)

        # Away team
        out_away = folder / 'team_boxscores_away.csv'
        run_team_fetch(folder, make_keys(away), out_away)

        total += 1
    print(f'[OK] Processed {total} folders')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())


