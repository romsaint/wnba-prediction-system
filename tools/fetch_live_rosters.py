#!/usr/bin/env python3
"""
Helper script to fetch ESPN live schedule (3-day), team rosters, and injuries,
and write roster_check.md into each reports/upcoming/<match>/ folder.
Optionally computes basic advanced metrics placeholders (ORTG/DRTG/Pace) if sources allow.
"""

import sys
import io
from pathlib import Path
from typing import List, Dict

sys.path.append('src')

from espn_manager import ESPNManager  # type: ignore


def write_roster_check(match_dir: Path, date: str, home_team: str, away_team: str,
                       home_names: List[str], away_names: List[str], injuries_df) -> None:
    buf = io.StringIO()
    buf.write(f"Live Roster Check ({date})\n\n")
    buf.write(f"Home: {home_team}\n")
    for n in home_names:
        buf.write(f"- {n}\n")
    buf.write("\n")
    buf.write(f"Away: {away_team}\n")
    for n in away_names:
        buf.write(f"- {n}\n")
    # Injuries summary (if available)
    try:
        if injuries_df is not None and not injuries_df.empty:
            buf.write("\nInjuries (ESPN)\n")
            for _, r in injuries_df.iterrows():
                team = r.get('team_name', '')
                player = r.get('player_name', '')
                status = r.get('status', '')
                desc = r.get('description', '')
                if team in (home_team, away_team):
                    buf.write(f"- {team}: {player} — {status} ({desc})\n")
    except Exception:
        pass
    (match_dir / 'roster_check.md').write_text(buf.getvalue(), encoding='utf-8')


def to_names(df) -> List[str]:
    try:
        return [str(x) for x in df['name'].tolist()]
    except Exception:
        return []


def main() -> None:
    base = Path('reports/upcoming')
    base.mkdir(parents=True, exist_ok=True)

    mgr = ESPNManager()
    sched = mgr.get_3_day_schedule()
    if sched is None or sched.empty:
        print('no_schedule')
        return

    injuries_df = mgr.get_injuries()

    for _, r in sched.iterrows():
        date = r['date']
        home_team = r['home_team']
        away_team = r['away_team']
        home_id = str(r.get('home_team_id', ''))
        away_id = str(r.get('away_team_id', ''))

        match_dir = base / f"{home_team.replace(' ', '_')}_vs_{away_team.replace(' ', '_')}_{date}"
        match_dir.mkdir(parents=True, exist_ok=True)

        home_roster = mgr.get_team_roster(home_id) if home_id else None
        away_roster = mgr.get_team_roster(away_id) if away_id else None

        home_names = to_names(home_roster) if home_roster is not None else []
        away_names = to_names(away_roster) if away_roster is not None else []

        write_roster_check(match_dir, date, home_team, away_team, home_names, away_names, injuries_df)

    print('done')


if __name__ == '__main__':
    main()


