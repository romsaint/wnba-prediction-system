import argparse
import json
from typing import List, Dict, Any


def load_predictions(path: str) -> List[Dict[str, Any]]:
    with open(path, 'r', encoding='utf-8') as f:
        payload = json.load(f)
    # Normalize to list[dict]
    if isinstance(payload, dict):
        # common wrappers
        if 'predictions' in payload and isinstance(payload['predictions'], list):
            items = payload['predictions']
        else:
            items = [payload]
    elif isinstance(payload, list):
        items = payload
    else:
        items = []
    # If items are strings, attempt to parse each as JSON
    norm: List[Dict[str, Any]] = []
    for it in items:
        if isinstance(it, dict):
            norm.append(it)
        elif isinstance(it, str):
            try:
                obj = json.loads(it)
                if isinstance(obj, dict):
                    norm.append(obj)
            except Exception:
                continue
    return norm


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--file', required=True, help='Path to predictions JSON produced by v3 runner')
    parser.add_argument('--top', type=int, default=5, help='Show top N by confidence')
    args = parser.parse_args()

    preds = load_predictions(args.file)
    def parse_conf(p: Dict[str, Any]) -> float:
        try:
            return float(str(p.get('confidence','0')).replace('%',''))
        except Exception:
            return 0.0
    preds = sorted(preds, key=parse_conf, reverse=True)
    for i, p in enumerate(preds[: args.top], 1):
        print(f"{i:2d}. {p.get('date')} | {p.get('match')} | Conf={p.get('confidence')} | Odds={p.get('odds')} | ER={p.get('expected_return')}")


if __name__ == '__main__':
    main()


