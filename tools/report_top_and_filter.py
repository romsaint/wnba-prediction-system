import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def load_items(path: Path) -> List[Dict[str, Any]]:
    with path.open('r', encoding='utf-8') as f:
        payload = json.load(f)
    if isinstance(payload, dict) and 'predictions' in payload:
        items = payload['predictions']
    elif isinstance(payload, list):
        items = payload
    else:
        items = []
    out: List[Dict[str, Any]] = []
    for it in items:
        if isinstance(it, dict):
            out.append(it)
        elif isinstance(it, str):
            try:
                obj = json.loads(it)
                if isinstance(obj, dict):
                    out.append(obj)
            except Exception:
                continue
    return out


def conf_str_to_float(conf: Any) -> float:
    try:
        return float(str(conf).replace('%', ''))
    except Exception:
        return 0.0


def implied_from_odds(odds: Any) -> float | None:
    try:
        o = float(odds)
        return 1.0 / o if o > 1.0 else None
    except Exception:
        return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--file', required=True, help='Predictions JSON file')
    ap.add_argument('--date', required=True, help='YYYY-MM-DD to filter')
    ap.add_argument('--warn_diff', type=float, default=0.10, help='Warn if confidence - implied > warn_diff')
    ap.add_argument('--top', type=int, default=5, help='Show top N by confidence')
    ap.add_argument('--out', default='data/predictions_filtered.json', help='Where to write filtered-by-date picks')
    args = ap.parse_args()

    src = Path(args.file)
    items = load_items(src)
    items_sorted = sorted(items, key=lambda p: conf_str_to_float(p.get('confidence', 0.0)), reverse=True)

    print('Top calibrated picks (with sanity warnings):')
    for i, p in enumerate(items_sorted[: args.top], 1):
        c = conf_str_to_float(p.get('confidence')) / 100.0
        imp = implied_from_odds(p.get('odds'))
        warn = (imp is not None and c - imp > args.warn_diff)
        print(f"{i:2d}. {p.get('date')} | {p.get('match')} | Conf={p.get('confidence')} | Odds={p.get('odds')} | ER={p.get('expected_return')}" + ("  <-- WARN" if warn else ""))

    filtered = [p for p in items if p.get('date') == args.date]
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open('w', encoding='utf-8') as f:
        json.dump(filtered, f, ensure_ascii=False, indent=2)
    print(f"Saved {len(filtered)} picks for {args.date} to {out_path}")


if __name__ == '__main__':
    main()


