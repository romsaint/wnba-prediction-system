#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path
import pandas as pd


def load_latest_predictions() -> Path | None:
    data_dir = Path('data')
    files = sorted(data_dir.glob('wnba_predictions_v3_*.json'), key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0] if files else None


def normalize_record(rec: dict) -> dict:
    return {
        'date': rec.get('date'),
        'home_team': rec.get('home_team'),
        'away_team': rec.get('away_team'),
        'favorite': rec.get('predicted_winner'),
        'model_confidence': rec.get('model_confidence'),
        'implied_probability': rec.get('implied_probability'),
        'final_confidence': rec.get('final_confidence'),
        'edge': rec.get('edge'),
        'sanity_flag': rec.get('sanity_flag'),
        'home_odds': rec.get('home_odds'),
        'away_odds': rec.get('away_odds'),
        'book': rec.get('best_book'),
        'kelly': rec.get('kelly_fraction'),
        'expected_return': rec.get('expected_return'),
    }


def main() -> None:
    latest = load_latest_predictions()
    out_dir = Path('reports') / 'exports'
    out_dir.mkdir(parents=True, exist_ok=True)
    if not latest:
        print('no_predictions')
        return
    with latest.open('r', encoding='utf-8') as f:
        data = json.load(f)
    # Normalize data shape
    if isinstance(data, dict):
        candidates = []
        for key in ['predictions', 'data', 'items', 'matches']:
            if isinstance(data.get(key), list):
                candidates = data[key]
                break
        data_list = candidates if candidates else []
    elif isinstance(data, list):
        data_list = data
    else:
        data_list = []
    # Handle list of strings (NDJSON-like embedded JSON strings)
    normalized: list[dict] = []
    for rec in data_list:
        if isinstance(rec, dict):
            normalized.append(normalize_record(rec))
        elif isinstance(rec, str):
            try:
                obj = json.loads(rec)
                if isinstance(obj, dict):
                    normalized.append(normalize_record(obj))
            except Exception:
                continue
    rows = normalized
    df = pd.DataFrame(rows)
    csv_path = out_dir / 'predictions_next3_days.csv'
    df.to_csv(csv_path, index=False)
    print(str(csv_path))


if __name__ == '__main__':
    main()


