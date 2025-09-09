#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path
import math


def main() -> None:
    src = Path('reports/predictions/upcoming.json')
    if not src.exists():
        print('no_upcoming_json')
        return
    try:
        data = json.loads(src.read_text(encoding='utf-8'))
        if not isinstance(data, list):
            print('upcoming_not_list')
            return
    except Exception:
        print('bad_upcoming_json')
        return

    out = Path('reports/predictions_explanations.md')
    lines: list[str] = []
    lines.append('# WNBA: Объяснения по предиктам (ближайшие дни)\n')
    lines.append('\n')
    for r in data:
        date = str(r.get('date', ''))
        home = str(r.get('home_team', ''))
        away = str(r.get('away_team', ''))
        try:
            ph = float(r.get('proba_home_win') or 0.0)
        except Exception:
            ph = 0.0
        winner, wprob = (home, ph) if ph >= 0.5 else (away, 1.0 - ph)
        def ffloat(key: str) -> float:
            try:
                v = r.get(key)
                return float(v) if v is not None else float('nan')
            except Exception:
                return float('nan')
        elo_p = ffloat('elo_home_win_prob')
        elo_diff = ffloat('elo_rating_diff')
        rw5 = ffloat('rolling_5_win_rate_diff')
        rw10 = ffloat('rolling_10_win_rate_diff')
        ewm = ffloat('ewm_win_rate_diff')
        rest = ffloat('rest_days_diff')

        lines.append(f"\n## {date}: {home} vs {away}\n")
        lines.append(f"- **Победитель**: {winner} ({wprob:.1%})\n")
        reasons: list[str] = []
        if not math.isnan(elo_diff):
            reasons.append(f"Elo дифф {elo_diff:+.0f}")
        if not math.isnan(elo_p) and elo_p > 0:
            reasons.append(f"Elo P(home)={elo_p:.2f}")
        if not math.isnan(rw5):
            reasons.append(f"Форма diff (5 игр) {rw5:+.2f}")
        if not math.isnan(rw10):
            reasons.append(f"Форма diff (10 игр) {rw10:+.2f}")
        if not math.isnan(ewm):
            reasons.append(f"EWMA побед diff {ewm:+.2f}")
        if not math.isnan(rest) and rest != 0:
            reasons.append(f"Дни отдыха diff {rest:+.0f}")
        if reasons:
            lines.append("- **Факторы**: " + ", ".join(reasons) + "\n")
        else:
            lines.append("- **Факторы**: данные ограничены, преимущество по совокупности метрик\n")
        lines.append("- **Комментарий**: шансы меняются из-за обновлений Elo, текущей формы (rolling/EWMA) и расписания (rest).\n")

    out.write_text(''.join(lines), encoding='utf-8')
    print(str(out))


if __name__ == '__main__':
    main()


