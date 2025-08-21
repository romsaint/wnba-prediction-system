"""
Walk-forward backtesting for WNBA Betting System
"""

import logging
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
from datetime import datetime

import pandas as pd
import numpy as np

from utils import log_execution_time, ensure_dir
from features import WNBAFeatureEngineer
from train import WNBAModelTrainer

logger = logging.getLogger(__name__)


def _split_walk_forward(df: pd.DataFrame, date_col: str, train_start: str, train_end: str, test_end: str) -> Tuple[pd.DataFrame, pd.DataFrame]:
    train_mask = (df[date_col] >= train_start) & (df[date_col] <= train_end)
    test_mask = (df[date_col] > train_end) & (df[date_col] <= test_end)
    return df.loc[train_mask].copy(), df.loc[test_mask].copy()


@log_execution_time
def run_walk_forward_backtest(
    games_csv: str = "data/processed/wnba_games.csv",
    odds_csv: Optional[str] = None,
    output_dir: str = "data/processed",
    train_window_days: int = 365 * 2,
    step_days: int = 30,
    start_date: str = "2020-01-01",
    end_date: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    logging.basicConfig(level=logging.INFO)
    if config is None:
        config = {}

    df_games = pd.read_csv(games_csv)
    df_games['date'] = pd.to_datetime(df_games['date'])
    df_games = df_games.sort_values('date').reset_index(drop=True)

    # Optional odds
    df_odds = None
    if odds_csv and Path(odds_csv).exists():
        df_odds = pd.read_csv(odds_csv)

    engineer = WNBAFeatureEngineer(config)

    # Date range
    if end_date is None:
        end_date = df_games['date'].max().strftime('%Y-%m-%d')

    results = []
    metrics_rows = []

    current_start = pd.to_datetime(start_date)
    final_end = pd.to_datetime(end_date)

    while current_start + pd.Timedelta(days=train_window_days + step_days) <= final_end:
        train_start = current_start
        train_end = current_start + pd.Timedelta(days=train_window_days)
        test_end = train_end + pd.Timedelta(days=step_days)

        train_df_raw, test_df_raw = _split_walk_forward(
            df_games, 'date', train_start, train_end, test_end
        )

        if len(train_df_raw) < 200 or len(test_df_raw) < 10:
            current_start += pd.Timedelta(days=step_days)
            continue

        # Features
        train_feat = engineer.create_features(train_df_raw, df_odds, require_target=True)
        test_feat = engineer.create_features(test_df_raw, df_odds, require_target=True)

        # Align features
        common_cols = [c for c in train_feat.columns if c in test_feat.columns]
        train_feat = train_feat[common_cols]
        test_feat = test_feat[common_cols]

        # Train
        trainer = WNBAModelTrainer(config)
        # Use trainer.prepare_data to ensure only numeric features are used
        train_prepared_X, train_prepared_y = trainer.prepare_data(train_feat)
        test_prepared_X, test_prepared_y = trainer.prepare_data(test_feat)

        models = trainer.train_models(train_prepared_X, train_prepared_y)
        trainer.calibrate_probabilities(train_prepared_X, train_prepared_y)
        eval_train = trainer.evaluate_models(train_prepared_X, train_prepared_y)
        eval_test = trainer.evaluate_models(test_prepared_X, test_prepared_y)

        # Collect
        metrics_rows.append({
            'train_start': train_start.strftime('%Y-%m-%d'),
            'train_end': train_end.strftime('%Y-%m-%d'),
            'test_end': test_end.strftime('%Y-%m-%d'),
            'train_logloss': eval_train.get('calibrated_ensemble', {}).get('log_loss'),
            'test_logloss': eval_test.get('calibrated_ensemble', {}).get('log_loss'),
            'train_roc_auc': eval_train.get('calibrated_ensemble', {}).get('roc_auc'),
            'test_roc_auc': eval_test.get('calibrated_ensemble', {}).get('roc_auc'),
        })

        current_start += pd.Timedelta(days=step_days)

    metrics_df = pd.DataFrame(metrics_rows)
    ensure_dir(output_dir)
    out_csv = Path(output_dir) / 'walk_forward_metrics.csv'
    metrics_df.to_csv(out_csv, index=False)
    logger.info(f"Walk-forward metrics saved to {out_csv}")

    summary = {
        'avg_test_logloss': float(metrics_df['test_logloss'].dropna().mean()) if not metrics_df.empty else None,
        'avg_test_roc_auc': float(metrics_df['test_roc_auc'].dropna().mean()) if not metrics_df.empty else None,
        'periods': len(metrics_df),
        'metrics_file': str(out_csv)
    }
    return summary


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Walk-forward backtesting')
    parser.add_argument('--games', default='data/processed/wnba_games.csv')
    parser.add_argument('--odds', default=None)
    parser.add_argument('--output', default='data/processed')
    parser.add_argument('--train-window-days', type=int, default=365*2)
    parser.add_argument('--step-days', type=int, default=30)
    parser.add_argument('--start', default='2020-01-01')
    parser.add_argument('--end', default=None)
    args = parser.parse_args()

    summary = run_walk_forward_backtest(
        games_csv=args.games,
        odds_csv=args.odds,
        output_dir=args.output,
        train_window_days=args.train_window_days,
        step_days=args.step_days,
        start_date=args.start,
        end_date=args.end
    )
    print(summary)


if __name__ == '__main__':
    main()
