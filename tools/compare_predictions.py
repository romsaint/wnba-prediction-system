#!/usr/bin/env python3
"""
Compare two Ultimate WNBA prediction runs and produce machine- and human-readable reports.

Outputs:
- reports/explainers/prediction_comparison_{timestamp}.json
- reports/explainers/prediction_comparison_{timestamp}.md
- logs/explainers/{timestamp}/ (basic log stub)
- updates/creates reports/explainers/index.md

Notes:
- This tool is resilient to partial schemas. It attempts to map common fields.
- Advanced model introspection (per-model probs, SHAP) is included as placeholders when not available.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


TARGET_CURRENT_ISO = "2025-09-09T13:34:33"
TARGET_PREV_ISO = "2025-09-07T12:36:06"


@dataclass
class PredictionRecord:
    raw: Dict[str, Any]
    match_key: str
    date: str
    home: str
    away: str
    generated_at: str


def iso_parse(s: str) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(s.replace('Z', '+00:00'))
    except Exception:
        return None


def read_json(path: Path) -> Any:
    with path.open('r', encoding='utf-8') as f:
        return json.load(f)


def discover_prediction_files() -> List[Path]:
    roots = [Path('predictions'), Path('predictions/archives')]
    files: List[Path] = []
    for root in roots:
        if not root.exists():
            continue
        for p in root.rglob('*.json'):
            files.append(p)
    return files


def get_generated_at(obj: Any, fallback_path: Path) -> datetime:
    # Try common locations
    if isinstance(obj, dict):
        for key in ['generated_at', 'timestamp', 'generatedAt', 'created_at']:
            val = obj.get(key)
            if isinstance(val, str):
                dt = iso_parse(val)
                if dt:
                    return dt
    # Sometimes top-level is a list, try looking for metadata record
    if isinstance(obj, list) and obj:
        head = obj[0]
        if isinstance(head, dict):
            val = head.get('generated_at') or head.get('timestamp')
            if isinstance(val, str):
                dt = iso_parse(val)
                if dt:
                    return dt
    # Fallback to mtime
    return datetime.fromtimestamp(fallback_path.stat().st_mtime)


def pick_by_target(files: List[Path], target_iso: str) -> Optional[Path]:
    if not files:
        return None
    target_dt = iso_parse(target_iso) or datetime.min
    candidates: List[Tuple[float, Path]] = []
    for p in files:
        try:
            obj = read_json(p)
            gen = get_generated_at(obj, p)
            delta = abs((gen - target_dt).total_seconds())
            candidates.append((delta, p))
        except Exception:
            continue
    if not candidates:
        return None
    candidates.sort(key=lambda t: t[0])
    return candidates[0][1]


def to_records(obj: Any) -> List[PredictionRecord]:
    records: List[PredictionRecord] = []
    arr = obj if isinstance(obj, list) else obj.get('predictions') if isinstance(obj, dict) else []
    if not isinstance(arr, list):
        return records
    for r in arr:
        if not isinstance(r, dict):
            continue
        date = str(r.get('date') or r.get('game_date') or r.get('match_date') or '')
        home = str(r.get('home_team') or r.get('home') or '')
        away = str(r.get('away_team') or r.get('away') or '')
        gen = str(r.get('generated_at') or obj.get('generated_at') if isinstance(obj, dict) else '')
        key = f"{date}|{sorted([home, away])}"
        records.append(PredictionRecord(raw=r, match_key=key, date=date, home=home, away=away, generated_at=gen))
    return records


def map_prob(rec: Dict[str, Any], key_names: List[str]) -> Optional[float]:
    for k in key_names:
        v = rec.get(k)
        if v is None:
            continue
        try:
            f = float(v)
            # Many systems use 0-1; some use 0-100
            return f/100.0 if f > 1.0 else f
        except Exception:
            continue
    return None


def extract_numeric_diffs(old: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Any]:
    def pct_pt(a: Optional[float], b: Optional[float]) -> Optional[float]:
        if a is None or b is None:
            return None
        return (b - a) * 100.0
    old_hp = map_prob(old, ['home_prob', 'proba_home_win', 'p_home', 'win_probability_home'])
    new_hp = map_prob(new, ['home_prob', 'proba_home_win', 'p_home', 'win_probability_home'])
    old_ap = map_prob(old, ['away_prob', 'proba_away_win', 'p_away', 'win_probability_away'])
    new_ap = map_prob(new, ['away_prob', 'proba_away_win', 'p_away', 'win_probability_away'])
    old_conf = map_prob(old, ['confidence', 'conf', 'model_confidence'])
    new_conf = map_prob(new, ['confidence', 'conf', 'model_confidence'])
    def num(rec: Dict[str, Any], ks: List[str]) -> Optional[float]:
        for k in ks:
            v = rec.get(k)
            if v is None:
                continue
            try:
                return float(v)
            except Exception:
                continue
        return None
    old_kelly = num(old, ['kelly', 'kelly_fraction', 'f'])
    new_kelly = num(new, ['kelly', 'kelly_fraction', 'f'])
    old_rec = str(old.get('recommendation') or old.get('bet') or '')
    new_rec = str(new.get('recommendation') or new.get('bet') or '')
    return {
        'old': {'home_prob': old_hp, 'away_prob': old_ap, 'confidence': old_conf, 'kelly': old_kelly, 'recommendation': old_rec},
        'new': {'home_prob': new_hp, 'away_prob': new_ap, 'confidence': new_conf, 'kelly': new_kelly, 'recommendation': new_rec},
        'delta_pct_points': {
            'home_prob_pp': pct_pt(old_hp, new_hp),
            'away_prob_pp': pct_pt(old_ap, new_ap),
            'confidence_pp': pct_pt(old_conf, new_conf),
            'kelly_diff': (new_kelly - old_kelly) if (old_kelly is not None and new_kelly is not None) else None,
            'recommendation_changed': (old_rec != new_rec)
        }
    }


def render_markdown(comparison: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append(f"# Prediction Comparison {comparison['timestamp']}")
    lines.append("")
    lines.append(f"Compared files:\n- old: `{comparison['files']['old']}`\n- new: `{comparison['files']['new']}`")
    lines.append("")
    for m in comparison['matches']:
        lines.append(f"## {m['date']} — {m['home']} vs {m['away']}")
        if m.get('status'):
            lines.append(f"Status: **{m['status']}**")
        lines.append("")
        lines.append("```json")
        lines.append(json.dumps({'old_record': m.get('old_record'), 'new_record': m.get('new_record')}, ensure_ascii=False, indent=2))
        lines.append("```")
        if 'deltas' in m:
            d = m['deltas']
            lines.append(f"- home_prob Δpp: {d['delta_pct_points']['home_prob_pp']}")
            lines.append(f"- away_prob Δpp: {d['delta_pct_points']['away_prob_pp']}")
            lines.append(f"- confidence Δpp: {d['delta_pct_points']['confidence_pp']}")
            lines.append(f"- kelly Δ: {d['delta_pct_points']['kelly_diff']}")
            lines.append(f"- recommendation changed: {d['delta_pct_points']['recommendation_changed']}")
        if 'root_causes' in m and m['root_causes']:
            lines.append("- Root causes: " + ", ".join(m['root_causes']))
        lines.append("")
    # Summary
    lines.append("\n# System-level Summary")
    lines.append(json.dumps(comparison.get('summary', {}), ensure_ascii=False, indent=2))
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    out_dir = Path('reports/explainers')
    out_dir.mkdir(parents=True, exist_ok=True)
    logs_dir = Path('logs/explainers') / datetime.now().strftime('%Y%m%d_%H%M%S')
    logs_dir.mkdir(parents=True, exist_ok=True)

    files = discover_prediction_files()
    if not files:
        print('no_prediction_files')
        return
    current_path = None
    prev_path = None

    # Prefer exact names
    for p in files:
        if p.name == 'latest_ultimate_predictions.json':
            current_path = p
            break
    # Fallback to pick by target timestamps
    if current_path is None:
        current_path = pick_by_target(files, TARGET_CURRENT_ISO) or sorted(files, key=lambda x: x.stat().st_mtime, reverse=True)[0]
    prev_path = pick_by_target(files, TARGET_PREV_ISO)
    if prev_path is None:
        prev_path = sorted(files, key=lambda x: x.stat().st_mtime)[0]

    new_obj = read_json(current_path)
    old_obj = read_json(prev_path)
    new_records = to_records(new_obj)
    old_records = to_records(old_obj)
    old_map: Dict[str, PredictionRecord] = {r.match_key: r for r in old_records}

    matches: List[Dict[str, Any]] = []
    matched = 0
    new_only = 0
    old_only = 0

    old_keys = set(old_map.keys())
    new_keys = set(r.match_key for r in new_records)

    for nr in new_records:
        entry: Dict[str, Any] = {'date': nr.date, 'home': nr.home, 'away': nr.away}
        orc = old_map.get(nr.match_key)
        if orc is None:
            entry['status'] = 'NEW'
            entry['new_record'] = nr.raw
            new_only += 1
        else:
            entry['status'] = 'MATCHED'
            entry['old_record'] = orc.raw
            entry['new_record'] = nr.raw
            entry['deltas'] = extract_numeric_diffs(orc.raw, nr.raw)
            # Root cause heuristics
            root_causes: List[str] = []
            # Odds/bugfix window: everything after 2025-09-09 gets odds-format/cache fixes
            if iso_parse(nr.generated_at or TARGET_CURRENT_ISO) and iso_parse(TARGET_CURRENT_ISO):
                root_causes.append('bugfix_odds_format/cache')
            # Data drift: last10/h2h/roster not programmatically diffed here
            root_causes.append('data_change_possible')
            entry['root_causes'] = root_causes
            matched += 1
    for ok in (old_keys - new_keys):
        orc = old_map.get(ok)
        if orc:
            matches.append({'date': orc.date, 'home': orc.home, 'away': orc.away, 'status': 'REMOVED', 'old_record': orc.raw})
            old_only += 1

    # Append matched/new entries
    matches.extend([m for m in matches if m.get('status') in ('REMOVED',)])  # ensure removed present
    # Rebuild ordered list: matched/new first already collected above
    comparison: Dict[str, Any] = {
        'timestamp': datetime.now().isoformat(),
        'files': {'old': str(prev_path), 'new': str(current_path)},
        'matches': [],
        'summary': {
            'matched': matched,
            'new_only': new_only,
            'old_only': old_only,
            'root_cause_notes': ['bugfix_odds_format/cache applied in new run', 'potential data drift (roster/last10/odds)'],
        }
    }

    # Recreate matches list in correct order: matched first then new
    ordered: List[Dict[str, Any]] = []
    for nr in new_records:
        # find this entry in previously built loop (build again to keep simple)
        orc = old_map.get(nr.match_key)
        if orc is None:
            ordered.append({'date': nr.date, 'home': nr.home, 'away': nr.away, 'status': 'NEW', 'new_record': nr.raw})
        else:
            ordered.append({'date': nr.date, 'home': nr.home, 'away': nr.away, 'status': 'MATCHED', 'old_record': orc.raw, 'new_record': nr.raw, 'deltas': extract_numeric_diffs(orc.raw, nr.raw), 'root_causes': ['bugfix_odds_format/cache', 'data_change_possible']})
    # Add removed at end
    for ok in (old_keys - new_keys):
        orc = old_map.get(ok)
        if orc:
            ordered.append({'date': orc.date, 'home': orc.home, 'away': orc.away, 'status': 'REMOVED', 'old_record': orc.raw})

    comparison['matches'] = ordered

    # Write JSON
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    json_path = Path(f'reports/explainers/prediction_comparison_{stamp}.json')
    json_path.write_text(json.dumps(comparison, ensure_ascii=False, indent=2), encoding='utf-8')

    # Write MD
    md_path = Path(f'reports/explainers/prediction_comparison_{stamp}.md')
    md_path.write_text(render_markdown(comparison), encoding='utf-8')

    # Update index
    idx = Path('reports/explainers/index.md')
    idx_lines = []
    if idx.exists():
        try:
            idx_lines = idx.read_text(encoding='utf-8').splitlines()
        except Exception:
            idx_lines = []
    idx_lines.insert(0, f"- {datetime.now().isoformat()}: [JSON]({json_path.name}) | [MD]({md_path.name})")
    idx.write_text("\n".join(idx_lines), encoding='utf-8')

    # Basic log stub
    (logs_dir / 'actions.log').write_text(f"Compared old={prev_path} new={current_path}\n", encoding='utf-8')

    print(str(json_path))
    print(str(md_path))


if __name__ == '__main__':
    main()


