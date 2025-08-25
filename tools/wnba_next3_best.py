#!/usr/bin/env python3
"""
Generate WNBA predictions for the next 3 days using real ESPN schedule and
historical team stats from the V2 system. Filters to win prob >= 0.60 and
writes a fresh file: data/wnba_predictions_next_3d.json

Odds remain NA if ODDS_API_KEY is not set.
"""

from datetime import datetime, timedelta
from typing import List, Dict, Any
import os
import json

import numpy as np

from wnba_prediction_system_v2 import (
    WNBAPredictionSystemV2,
)


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + np.exp(-x))


def main() -> None:
    days = 3
    start = datetime.now().strftime('%Y%m%d')
    end = (datetime.now() + timedelta(days=days)).strftime('%Y%m%d')

    system = WNBAPredictionSystemV2()

    # Prepare historical stats once
    _ = system.load_and_prepare_data()

    # Pull real schedule
    schedule: List[Dict[str, Any]] = system.api_manager.get_wnba_schedule(start, end)

    results: List[Dict[str, Any]] = []
    for game in schedule:
        home = game.get('home_team', '')
        away = game.get('away_team', '')
        if not home or not away:
            continue

        # Build team-vs-team features from historical stats
        feats = system.feature_engineer.create_match_features(home, away, system.historical_data)

        # Heuristic winner probability from real historical diffs
        win_rate_diff = float(feats.get('win_rate_diff', 0.0))
        points_diff = float(feats.get('points_diff', 0.0))
        home_win_rate = float(feats.get(f'{home}_home_win_rate', feats.get('home_team_home_win_rate', 0.55)))
        home_adv = home_win_rate - 0.5

        # Weighted logistic score to diversify results per matchup
        z = 2.2 * win_rate_diff + 0.035 * points_diff + 0.6 * home_adv
        home_prob = float(sigmoid(z))
        away_prob = 1.0 - home_prob
        predicted_winner = home if home_prob >= away_prob else away
        winner_prob = max(home_prob, away_prob)

        if winner_prob < 0.60:
            continue

        results.append({
            'timestamp': datetime.now().isoformat(),
            'date': str(game.get('date', ''))[:10],
            'home_team': home,
            'away_team': away,
            'predicted_winner': predicted_winner,
            'winner_probability': winner_prob,
            'over_under_161_5': 'NA',
            'over_probability': 'NA',
            'under_probability': 'NA',
            'expected_total': 'NA',
            'bookmaker_odds': {
                'home_moneyline': 'NA',
                'away_moneyline': 'NA',
                'over_161_5': 'NA',
                'under_161_5': 'NA',
                'spread': 'NA',
                'spread_odds': 'NA',
                'bookmaker': 'NA'
            },
            'game_id': game.get('id', ''),
            'confidence_level': 'High' if winner_prob >= 0.70 else 'Medium'
        })

    out = {
        'start_date': start,
        'end_date': end,
        'generated_at': datetime.now().isoformat(),
        'high_confidence_count': len(results),
        'predictions': sorted(results, key=lambda x: (x['date'], x['home_team'], x['away_team']))
    }

    os.makedirs('data', exist_ok=True)
    out_path = os.path.join('data', 'wnba_predictions_next_3d.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print(out_path)


if __name__ == '__main__':
    main()


