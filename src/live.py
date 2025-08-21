"""
Live predictions for upcoming WNBA games using real odds (TheOddsAPI) and Elo-based probabilities.
"""
import argparse
import logging
from pathlib import Path
from typing import Dict, List
from datetime import datetime

import pandas as pd

from utils import (
    load_json,
    ensure_dir,
    calculate_kelly_stake,
    expected_value,
)
from fetch_data import WNBADataFetcher

logger = logging.getLogger(__name__)


def _elo_sigmoid(diff: float) -> float:
    return 1.0 / (1.0 + 10 ** (-diff / 400.0))


def compute_final_elo_ratings(games: pd.DataFrame, k: float = 20.0, home_adv: float = 60.0) -> Dict[str, float]:
    ratings: Dict[str, float] = {}
    for _, row in games.sort_values('date').iterrows():
        home = row['home_team']
        away = row['away_team']
        if home not in ratings:
            ratings[home] = 1500.0
        if away not in ratings:
            ratings[away] = 1500.0
        diff = (ratings[home] + home_adv) - ratings[away]
        p_home = _elo_sigmoid(diff)
        outcome = float(row['home_win'])
        ratings[home] += k * (outcome - p_home)
        ratings[away] += k * ((1.0 - outcome) - (1.0 - p_home))
    return ratings


def build_live_recommendations(games_csv: str, bankroll: float, min_edge: float, kelly_frac: float) -> pd.DataFrame:
    # Load historical games
    df_games = pd.read_csv(games_csv)
    df_games['date'] = pd.to_datetime(df_games['date'])
    df_games = df_games.sort_values('date').reset_index(drop=True)

    # Compute Elo ratings as of now
    ratings = compute_final_elo_ratings(df_games)

    # Fetch odds now
    fetcher = WNBADataFetcher()
    odds_df = fetcher.fetch_odds()
    if odds_df.empty:
        logger.warning("No odds returned from TheOddsAPI")
        return pd.DataFrame()

    # Compute model probability from Elo
    home_probs = []
    for _, r in odds_df.iterrows():
        home = r['home_team']
        away = r['away_team']
        h_rating = ratings.get(home, 1500.0)
        a_rating = ratings.get(away, 1500.0)
        diff = (h_rating + 60.0) - a_rating
        p_home = _elo_sigmoid(diff)
        home_probs.append(p_home)
    odds_df['model_home_prob'] = home_probs

    # Implied probabilities
    odds_df['implied_home_prob'] = 1.0 / odds_df['home_odds']
    odds_df['implied_away_prob'] = 1.0 / odds_df['away_odds']

    # Edges
    odds_df['home_edge'] = odds_df['model_home_prob'] - odds_df['implied_home_prob']
    odds_df['away_edge'] = (1.0 - odds_df['model_home_prob']) - odds_df['implied_away_prob']

    # Kelly stakes (fraction of bankroll)
    odds_df['home_kelly'] = odds_df.apply(
        lambda r: calculate_kelly_stake(r['model_home_prob'], r['home_odds'], kelly_frac), axis=1
    )
    odds_df['away_kelly'] = odds_df.apply(
        lambda r: calculate_kelly_stake(1.0 - r['model_home_prob'], r['away_odds'], kelly_frac), axis=1
    )

    # Choose best side
    rows: List[Dict] = []
    for _, r in odds_df.iterrows():
        home_ev = expected_value(r['model_home_prob'], r['home_odds'])
        away_ev = expected_value(1.0 - r['model_home_prob'], r['away_odds'])
        best_side = 'HOME' if home_ev >= away_ev else 'AWAY'
        best_edge = r['home_edge'] if best_side == 'HOME' else r['away_edge']
        best_prob = r['model_home_prob'] if best_side == 'HOME' else (1.0 - r['model_home_prob'])
        best_odds = r['home_odds'] if best_side == 'HOME' else r['away_odds']
        best_kelly = r['home_kelly'] if best_side == 'HOME' else r['away_kelly']
        stake_amount = float(max(0.0, best_kelly) * bankroll)
        if best_edge >= min_edge and stake_amount > 0:
            rows.append({
                'commence_time': r.get('commence_time'),
                'game': f"{r['away_team']} @ {r['home_team']}",
                'bet_on': best_side,
                'prob': round(best_prob, 3),
                'odds': round(float(best_odds), 2),
                'edge': round(float(best_edge), 3),
                'stake_frac': round(float(best_kelly), 3),
                'stake_amount': round(stake_amount, 2)
            })
    recs = pd.DataFrame(rows)
    if not recs.empty:
        recs = recs.sort_values(['edge', 'stake_amount'], ascending=False)
    return recs


def main():
    parser = argparse.ArgumentParser(description='Live WNBA recommendations (Elo + Kelly)')
    parser.add_argument('--games', default='data/processed/wnba_games.csv')
    parser.add_argument('--bank', type=float, default=1000.0)
    parser.add_argument('--min-edge', type=float, default=0.05)
    parser.add_argument('--kelly', type=float, default=0.25)
    parser.add_argument('--out', default='data/processed/live_recommendations.csv')
    parser.add_argument('--report', default='reports/live_report.md')
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)

    recs = build_live_recommendations(args.games, args.bank, args.min_edge, args.kelly)
    if recs.empty:
        print('No +EV bets found now.')
        return 0

    # Save
    out_csv = Path(args.out)
    ensure_dir(out_csv.parent)
    recs.to_csv(out_csv, index=False)

    # Report
    report = [
        '# Live WNBA Recommendations',
        f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
        '',
        '| Time | Game | Bet | Prob | Odds | Edge | Stake |',
        '|---|---|---|---|---|---|---|'
    ]
    for _, r in recs.iterrows():
        report.append(
            f"| {r['commence_time']} | {r['game']} | {r['bet_on']} | {r['prob']:.3f} | {r['odds']:.2f} | {r['edge']:.3f} | ${r['stake_amount']:.2f} |")
    report_md = '\n'.join(report)
    report_path = Path(args.report)
    ensure_dir(report_path.parent)
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report_md)
    print(f'Recommendations saved to {out_csv}\nReport: {report_path}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
