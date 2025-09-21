#!/usr/bin/env python3
"""
End-to-end builder for REAL upcoming match stats (next 3 days):
- Creates per-match folder in reports/upcoming
- Saves meta.json
- Computes last10_home_matches.csv (for home team), last10_away_matches.csv (for away team)
- Computes h2h_matches.csv
- Fetches team-focused boxscores for last10 (home as home-side rows, away as away-side rows) and h2h (both sides)
- Generates all_stat.md (compact summary stub)
"""
import json
from datetime import datetime
from pathlib import Path
from typing import List
import pandas as pd

import sys
from pathlib import Path as _P
root = _P(__file__).resolve().parents[1]
if str(root) not in sys.path:
    sys.path.insert(0, str(root))
from tools.fetch_team_boxscores_for_matches import run as run_team_fetch


def norm(s: str) -> str:
    return (s or '').lower().replace('.', '').replace('_', ' ').strip()


def is_team(name: str, keys: List[str]) -> bool:
    n = norm(name)
    return any(k in n for k in keys)


def prepare_last10_and_h2h(parquet_path: Path, home_name: str, away_name: str, cutoff_iso: str, out_dir: Path) -> None:
    df = pd.read_parquet(parquet_path)
    df = df[df['home_score'].notna() & df['away_score'].notna()].copy()
    df['scheduled_dt'] = pd.to_datetime(df['scheduled'], errors='coerce', utc=True)
    cutoff = pd.to_datetime(cutoff_iso).tz_convert('UTC') if pd.to_datetime(cutoff_iso).tzinfo else pd.to_datetime(cutoff_iso).tz_localize('UTC')

    home_keys = [norm(home_name), home_name.lower()]
    away_keys = [norm(away_name), away_name.lower()]

    def mask_team(keys):
        return df['home_team_name'].apply(lambda x: is_team(x, keys)) | df['away_team_name'].apply(lambda x: is_team(x, keys))

    last10_home = df[(df['scheduled_dt'] < cutoff) & mask_team(home_keys)].sort_values('scheduled_dt', ascending=False).head(10)
    last10_away = df[(df['scheduled_dt'] < cutoff) & mask_team(away_keys)].sort_values('scheduled_dt', ascending=False).head(10)

    h2h = df[
        (df['home_team_name'].apply(lambda x: is_team(x, home_keys)) & df['away_team_name'].apply(lambda x: is_team(x, away_keys))) |
        (df['home_team_name'].apply(lambda x: is_team(x, away_keys)) & df['away_team_name'].apply(lambda x: is_team(x, home_keys)))
    ].sort_values('scheduled_dt', ascending=True)

    def prep(table: pd.DataFrame) -> pd.DataFrame:
        if table.empty:
            return table
        cols = ['game_id', 'scheduled', 'home_team_name', 'away_team_name', 'home_score', 'away_score', 'venue', 'season']
        out = pd.DataFrame({c: table[c] if c in table.columns else None for c in cols})
        try:
            out['margin'] = out['home_score'].astype(float) - out['away_score'].astype(float)
        except Exception:
            out['margin'] = 0
        return out

    out_dir.mkdir(parents=True, exist_ok=True)
    prep(h2h).to_csv(out_dir / 'h2h_matches.csv', index=False)
    prep(last10_home).to_csv(out_dir / 'last10_home_matches.csv', index=False)
    prep(last10_away).to_csv(out_dir / 'last10_away_matches.csv', index=False)


def write_all_stat(folder: Path, home: str, away: str) -> None:
    lines = []
    lines.append(f"# {home} vs {away}")
    for name in ['h2h_matches.csv', 'last10_home_matches.csv', 'last10_away_matches.csv', 'team_boxscores_home.csv', 'team_boxscores_away.csv']:
        p = folder / name
        if p.exists():
            try:
                df = pd.read_csv(p)
                lines.append(f"\n## {name} ({len(df)} rows)")
                lines.append(df.head(10).to_string(index=False))
            except Exception:
                pass
        else:
            lines.append(f"\n## {name} (missing)")
    (folder / 'all_stat.md').write_text('\n'.join(lines), encoding='utf-8')


def main() -> int:
    base = Path('reports/upcoming')
    manifest = sorted(base.glob('_manifest_*.json'))
    if not manifest:
        print('[ERROR] No manifest found. Run tools/generate_real_upcoming_reports.py')
        return 1
    man_path = manifest[-1]
    man = json.loads(man_path.read_text(encoding='utf-8'))
    upcoming = man.get('upcoming_matches', [])
    parquet = Path('data/parquet/matches/wnba_real_matches.parquet')
    if not parquet.exists():
        print('[ERROR] matches parquet missing')
        return 1

    built = 0
    for m in upcoming:
        home = m['home_team_name']
        away = m['away_team_name']
        date_str = str(m['scheduled_iso'])[:10]
        folder = base / f"{home.replace(' ', '_')}_vs_{away.replace(' ', '_')}_{date_str}"

        # meta.json
        meta = {
            'home': home,
            'away': away,
            'home_canonical': home,
            'away_canonical': away,
            'scheduled': m['scheduled_iso'],
            'source': m.get('source'),
            'source_game_id': m.get('source_game_id'),
        }
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')

        # last10/h2h CSVs
        prepare_last10_and_h2h(parquet, home, away, m['scheduled_iso'], folder)

        # Team-focused boxscores for last10 and h2h
        run_team_fetch(folder, [norm(home), home.lower()], folder / 'team_boxscores_home.csv')
        run_team_fetch(folder, [norm(away), away.lower()], folder / 'team_boxscores_away.csv')

        # all_stat.md
        write_all_stat(folder, home, away)
        built += 1

    print(f"[OK] Built {built} match folders with all stats")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())


