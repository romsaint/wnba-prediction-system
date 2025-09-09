#!/usr/bin/env python3
"""
Leakage-safe walk-forward backtest using only pregame-available features built sequentially.

Inputs: data/processed/features_all_improved.csv (as a proxy for matches table)
Required columns: date, home_team, away_team, home_pts, away_pts

Outputs: reports/cv/walk_forward_summary.json and reports/cv/walk_forward_summary.md
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Any, List, Tuple
import json

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, roc_auc_score, log_loss


def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def build_sequential_features(matches: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series]:
    df = matches.copy()
    df['date'] = pd.to_datetime(df['date'], errors='coerce')
    df = df.sort_values('date').reset_index(drop=True)
    # target
    y = (df['home_pts'] > df['away_pts']).astype(int)
    # state stores
    elo: Dict[str, float] = {}
    last_date: Dict[str, pd.Timestamp] = {}
    hist: Dict[str, List[int]] = {}  # wins history 1/0

    rows: List[Dict[str, float]] = []
    for _, r in df.iterrows():
        d = pd.to_datetime(r['date'], errors='coerce')
        home = str(r['home_team'])
        away = str(r['away_team'])
        # defaults
        elo.setdefault(home, 1500.0)
        elo.setdefault(away, 1500.0)
        last_date.setdefault(home, pd.NaT)
        last_date.setdefault(away, pd.NaT)
        hist.setdefault(home, [])
        hist.setdefault(away, [])
        # pregame features from prior state only
        hr, ar = elo[home], elo[away]
        elo_diff = hr - ar
        p_home = 1.0 / (1.0 + 10 ** (-(elo_diff) / 400.0))
        # rolling win rates (5/10) based on prior wins only
        def win_rate(team: str, k: int) -> float:
            h = hist.get(team, [])
            if not h:
                return 0.5
            s = h[-k:]
            return float(np.mean(s)) if len(s) > 0 else 0.5
        r5diff = win_rate(home, 5) - win_rate(away, 5)
        r10diff = win_rate(home, 10) - win_rate(away, 10)
        # EWMA on wins
        def ewma(team: str, alpha: float = 0.5) -> float:
            h = hist.get(team, [])
            if not h:
                return 0.5
            val = 0.5
            for w in h:
                val = alpha * w + (1 - alpha) * val
            return float(val)
        ewm_diff = ewma(home) - ewma(away)
        # rest days diff
        def rest_days(team: str) -> float:
            last = last_date.get(team, pd.NaT)
            if pd.isna(last):
                return 7.0
            try:
                return float((d - last).days)
            except Exception:
                return 7.0
        rest_diff = rest_days(home) - rest_days(away)

        rows.append({
            'elo_home_win_prob': p_home,
            'elo_rating_diff': elo_diff,
            'rolling_5_win_rate_diff': r5diff,
            'rolling_10_win_rate_diff': r10diff,
            'ewm_win_rate_diff': ewm_diff,
            'rest_days_diff': rest_diff,
        })

        # post-game update state (no effect on current row)
        home_win = int(r['home_pts'] > r['away_pts'])
        # Elo update (simple K)
        K = 20.0
        exp_h = 1.0 / (1.0 + 10 ** (-(hr - ar) / 400.0))
        elo[home] = hr + K * (home_win - exp_h)
        elo[away] = ar + K * ((1 - home_win) - (1 - exp_h))
        hist[home].append(home_win)
        hist[away].append(1 - home_win)
        last_date[home] = d
        last_date[away] = d

    X = pd.DataFrame(rows)
    return X, y


def walk_forward_eval(df_matches: pd.DataFrame) -> Dict[str, Any]:
    X, y = build_sequential_features(df_matches)
    # attach date for split
    dates = pd.to_datetime(df_matches['date'].values, errors='coerce')
    years = pd.Series(dates).dt.year.values
    unique_years = sorted(int(y) for y in pd.unique(years) if not np.isnan(y))
    periods: List[Dict[str, Any]] = []
    model = LogisticRegression(max_iter=2000)
    # walk by year
    trained_until_year = None
    for i in range(len(unique_years) - 1):
        train_years = unique_years[: i + 1]
        test_year = unique_years[i + 1]
        tr_mask = np.isin(years, train_years)
        te_mask = (years == test_year)
        if te_mask.sum() < 10 or tr_mask.sum() < 100:
            continue
        X_tr, y_tr = X[tr_mask].fillna(0), y[tr_mask]
        X_te, y_te = X[te_mask].fillna(0), y[te_mask]
        model.fit(X_tr, y_tr)
        proba = model.predict_proba(X_te)[:, 1]
        pred = (proba >= 0.5).astype(int)
        period = {
            'train_years': f"{min(train_years)}-{max(train_years)}",
            'test_year': int(test_year),
            'accuracy': float(accuracy_score(y_te, pred)),
            'roc_auc': float(roc_auc_score(y_te, proba)),
            'log_loss': float(log_loss(y_te, proba, labels=[0,1])),
            'n_test': int(len(y_te))
        }
        periods.append(period)
        trained_until_year = test_year

    summary = {
        'periods': periods,
        'avg_accuracy': float(np.mean([p['accuracy'] for p in periods])) if periods else None,
        'avg_roc_auc': float(np.mean([p['roc_auc'] for p in periods])) if periods else None,
        'avg_log_loss': float(np.mean([p['log_loss'] for p in periods])) if periods else None,
    }
    return summary


def main() -> None:
    in_path = Path('data/processed/features_all_improved.csv')
    if not in_path.exists():
        print('no_input')
        return
    df = pd.read_csv(in_path)
    required = ['date', 'home_team', 'away_team', 'home_pts', 'away_pts']
    if not all(c in df.columns for c in required):
        print('bad_input')
        return
    summary = walk_forward_eval(df)
    out_dir = Path('reports') / 'cv'
    ensure_dir(out_dir)
    (out_dir / 'walk_forward_summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding='utf-8')
    # Markdown
    lines = [
        '# Walk-forward Backtest (Leakage-safe)\n\n',
        f"Average Accuracy: {summary.get('avg_accuracy')}\n",
        f"Average ROC AUC: {summary.get('avg_roc_auc')}\n",
        f"Average Log Loss: {summary.get('avg_log_loss')}\n\n",
        '## Periods\n',
    ]
    for p in summary.get('periods', []):
        lines.append(f"- {p['train_years']} -> {p['test_year']}: acc={p['accuracy']:.3f}, auc={p['roc_auc']:.3f}, logloss={p['log_loss']:.3f}, n={p['n_test']}\n")
    (out_dir / 'walk_forward_summary.md').write_text(''.join(lines), encoding='utf-8')
    print(str(out_dir / 'walk_forward_summary.md'))


if __name__ == '__main__':
    main()


