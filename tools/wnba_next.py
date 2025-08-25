#!/usr/bin/env python3
"""
Run WNBA predictions for the next N days with a configurable win probability filter.

Usage examples:
  python tools/wnba_next.py --days 7 --op gte --threshold 0.60
  python tools/wnba_next.py --days 7 --op lte --threshold 0.55

Outputs JSON to data/wnba_predictions_next_{days}d.json
"""

import argparse
import os
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any

import pandas as pd

from wnba_prediction_system_v2 import WNBAPredictionSystemV2


def build_predictions(system: WNBAPredictionSystemV2, start: str, end: str) -> List[Dict[str, Any]]:
    # Prepare data and train models once
    features_df = system.load_and_prepare_data()
    system.train_models(features_df)
    schedule = system.api_manager.get_wnba_schedule(start, end)

    results: List[Dict[str, Any]] = []
    for game in schedule:
        home = game.get('home_team', '')
        away = game.get('away_team', '')
        if not home or not away:
            continue

        # Features for this match
        feats = system.feature_engineer.create_match_features(home, away, system.historical_data)

        # Winner prediction via trained model (with feature alignment handled inside)
        winner_label, home_prob, away_prob = system.ml_models.predict_winner(feats)
        predicted_winner = home if winner_label == 'home' else away
        winner_probability = float(max(home_prob, away_prob))

        # Totals prediction via trained model
        totals_label, over_prob, under_prob, expected_total = system.ml_models.predict_totals(feats)

        # Real odds from The Odds API (NA if unavailable)
        odds = system.api_manager.get_bookmaker_odds(home, away)

        results.append({
            'timestamp': datetime.now().isoformat(),
            'date': str(game.get('date', ''))[:10],
            'home_team': home,
            'away_team': away,
            'predicted_winner': predicted_winner,
            'winner_probability': winner_probability,
            'over_under_161_5': totals_label,
            'over_probability': float(over_prob) if isinstance(over_prob, (int, float)) else over_prob,
            'under_probability': float(under_prob) if isinstance(under_prob, (int, float)) else under_prob,
            'expected_total': float(expected_total) if isinstance(expected_total, (int, float)) else expected_total,
            'bookmaker_odds': odds,
            'game_id': game.get('id', ''),
            'confidence_level': 'High' if winner_probability >= 0.70 else ('Medium' if winner_probability >= 0.60 else 'Low')
        })

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description='Run WNBA predictions for next N days with probability filter')
    parser.add_argument('--days', type=int, default=7, help='Number of days ahead to predict (default: 7)')
    parser.add_argument('--op', choices=['gte', 'lte', 'all'], default='gte', help='Filter operator on winner probability (>=, <=, or all)')
    parser.add_argument('--threshold', type=float, default=0.60, help='Win probability threshold (default: 0.60)')
    args = parser.parse_args()

    days = int(args.days)
    start = datetime.now().strftime('%Y%m%d')
    end = (datetime.now() + timedelta(days=days)).strftime('%Y%m%d')

    system = WNBAPredictionSystemV2()
    preds = build_predictions(system, start, end)

    if args.op == 'gte':
        preds = [p for p in preds if float(p['winner_probability']) >= args.threshold]
    elif args.op == 'lte':
        preds = [p for p in preds if float(p['winner_probability']) <= args.threshold]
    # else 'all' leaves list untouched

    out = {
        'start_date': start,
        'end_date': end,
        'generated_at': datetime.now().isoformat(),
        'filter': {'op': args.op, 'threshold': args.threshold},
        'count': len(preds),
        'predictions': sorted(preds, key=lambda x: (x['date'], x['home_team'], x['away_team']))
    }

    os.makedirs('data', exist_ok=True)
    out_path = os.path.join('data', f'wnba_predictions_next_{days}d.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    # Append to XLSX as well
    xlsx_path = os.path.join('data', f'wnba_predictions_next_{days}d.xlsx')
    new_df = pd.DataFrame(out['predictions'])
    if os.path.exists(xlsx_path):
        try:
            old_df = pd.read_excel(xlsx_path)
            out_df = pd.concat([old_df, new_df], ignore_index=True)
        except Exception:
            out_df = new_df
    else:
        out_df = new_df
    out_df.to_excel(xlsx_path, index=False)

    print(out_path)


if __name__ == '__main__':
    main()


