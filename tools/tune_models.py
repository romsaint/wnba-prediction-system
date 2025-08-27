#!/usr/bin/env python3
"""
Simple hyperparameter tuning for LightGBM and CatBoost using forward-chaining splits.

Outputs under reports/tuning/: best_params.json and per-model metrics.json
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any, List, Tuple

import numpy as np
import pandas as pd

from sklearn.metrics import roc_auc_score, log_loss, brier_score_loss

try:
    import lightgbm as lgb  # type: ignore
    HAS_LGB = True
except Exception:
    HAS_LGB = False

try:
    from catboost import CatBoostClassifier  # type: ignore
    HAS_CAT = True
except Exception:
    HAS_CAT = False


def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def prepare_dataset(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df['date'] = pd.to_datetime(df['date'], errors='coerce')
    df['target'] = (df['winner'] == df['home_team']).astype(int)
    return df


def compute_recent_features(hist: pd.DataFrame, team: str, window: int = 5) -> Dict[str, float]:
    tgames = hist[(hist['home_team'] == team) | (hist['away_team'] == team)].sort_values('date')
    t5 = tgames.tail(window)
    t10 = tgames.tail(10)
    if tgames.empty:
        return {
            'recent_win_pct': 0.5,
            'recent_avg_points_for': 80.0,
            'recent_avg_points_against': 80.0,
            'recent_win_pct_10': 0.5,
            'recent_pts_for_std_10': 0.0,
            'recent_pts_against_std_10': 0.0,
            'games_played_10': 0
        }
    wins = 0
    pts_for: List[float] = []
    pts_against: List[float] = []
    for _, g in t5.iterrows():
        if g['home_team'] == team:
            wins += int(g['home_score'] > g['away_score'])
            pts_for.append(float(g['home_score']))
            pts_against.append(float(g['away_score']))
        else:
            wins += int(g['away_score'] > g['home_score'])
            pts_for.append(float(g['away_score']))
            pts_against.append(float(g['home_score']))
    pts_for10: List[float] = []
    pts_against10: List[float] = []
    wins10 = 0
    for _, g in t10.iterrows():
        if g['home_team'] == team:
            wins10 += int(g['home_score'] > g['away_score'])
            pts_for10.append(float(g['home_score']))
            pts_against10.append(float(g['away_score']))
        else:
            wins10 += int(g['away_score'] > g['home_score'])
            pts_for10.append(float(g['away_score']))
            pts_against10.append(float(g['home_score']))
    return {
        'recent_win_pct': wins / max(len(t5), 1),
        'recent_avg_points_for': float(np.mean(pts_for)) if pts_for else 80.0,
        'recent_avg_points_against': float(np.mean(pts_against)) if pts_against else 80.0,
        'recent_win_pct_10': wins10 / max(len(t10), 1) if len(t10) else 0.5,
        'recent_pts_for_std_10': float(np.std(pts_for10)) if len(pts_for10) else 0.0,
        'recent_pts_against_std_10': float(np.std(pts_against10)) if len(pts_against10) else 0.0,
        'games_played_10': int(len(t10))
    }


def build_fold_matrix(train_df: pd.DataFrame, test_df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series]:
    rows: List[Dict[str, Any]] = []
    for _, m in test_df.iterrows():
        cutoff = m['date']
        hist = train_df[train_df['date'] < cutoff]
        home = str(m['home_team'])
        away = str(m['away_team'])
        fh = compute_recent_features(hist, home, window=5)
        fa = compute_recent_features(hist, away, window=5)
        feat = {
            'season': int(m['season']),
            'h_recent_win_pct': fh['recent_win_pct'],
            'a_recent_win_pct': fa['recent_win_pct'],
            'h_recent_avg_for': fh['recent_avg_points_for'],
            'a_recent_avg_for': fa['recent_avg_points_for'],
            'h_recent_avg_against': fh['recent_avg_points_against'],
            'a_recent_avg_against': fa['recent_avg_points_against'],
            'h_recent_win_pct_10': fh['recent_win_pct_10'],
            'a_recent_win_pct_10': fa['recent_win_pct_10'],
            'h_pts_for_std_10': fh['recent_pts_for_std_10'],
            'a_pts_for_std_10': fa['recent_pts_for_std_10'],
            'h_pts_against_std_10': fh['recent_pts_against_std_10'],
            'a_pts_against_std_10': fa['recent_pts_against_std_10'],
            'h_games_10': fh['games_played_10'],
            'a_games_10': fa['games_played_10']
        }
        rows.append(feat)
    X = pd.DataFrame(rows)
    y = test_df['target'].astype(int)
    return X, y


def forward_folds(df: pd.DataFrame) -> List[Tuple[pd.DataFrame, pd.DataFrame]]:
    seasons = sorted([int(x) for x in df['season'].dropna().unique().tolist()])
    folds: List[Tuple[pd.DataFrame, pd.DataFrame]] = []
    for i in range(len(seasons) - 1):
        train_seasons = seasons[: i + 1]
        test_season = seasons[i + 1]
        tr = df[df['season'].isin(train_seasons)].copy()
        te = df[df['season'] == test_season].copy()
        if tr.empty or te.empty:
            continue
        tr = tr.sort_values('date')
        te = te.sort_values('date')
        folds.append((tr, te))
    return folds


def eval_model(p: np.ndarray, y: pd.Series) -> Dict[str, float]:
    try:
        auc = roc_auc_score(y, p)
    except Exception:
        auc = float('nan')
    try:
        ll = log_loss(y, p, labels=[0, 1])
    except Exception:
        ll = float('nan')
    try:
        brier = brier_score_loss(y, p)
    except Exception:
        brier = float('nan')
    return {'auc': float(auc), 'log_loss': float(ll), 'brier': float(brier)}


def train_lgb(trX: pd.DataFrame, trY: pd.Series, teX: pd.DataFrame, params: Dict[str, Any]) -> np.ndarray:
    model = lgb.LGBMClassifier(**params)
    model.fit(trX, trY)
    return model.predict_proba(teX)[:, 1]


def train_cat(trX: pd.DataFrame, trY: pd.Series, teX: pd.DataFrame, params: Dict[str, Any]) -> np.ndarray:
    model = CatBoostClassifier(**params)
    model.fit(trX, trY, verbose=False)
    return model.predict_proba(teX)[:, 1]


def main() -> None:
    clean_path = Path('data') / 'clean' / 'matches_clean.parquet'
    if not clean_path.exists():
        print('Clean dataset not found.')
        return
    df = pd.read_parquet(clean_path)
    if df.empty:
        print('Clean dataset empty.')
        return
    df = prepare_dataset(df)
    out_dir = Path('reports') / 'tuning'
    ensure_dir(out_dir)

    folds = forward_folds(df)
    if not folds:
        print('No folds available')
        return

    results: Dict[str, Any] = {}

    if HAS_LGB:
        lgb_spaces = [
            {'n_estimators': 400, 'learning_rate': 0.05, 'max_depth': -1, 'subsample': 0.9, 'colsample_bytree': 0.9, 'reg_alpha': 0.1, 'reg_lambda': 0.3, 'random_state': 42},
            {'n_estimators': 800, 'learning_rate': 0.03, 'max_depth': -1, 'subsample': 0.8, 'colsample_bytree': 0.8, 'reg_alpha': 0.0, 'reg_lambda': 0.5, 'random_state': 42},
        ]
        best_lgb = None
        best_ll = float('inf')
        for sp in lgb_spaces:
            fold_metrics: List[Dict[str, float]] = []
            for tr, te in folds:
                trX, trY = build_fold_matrix(tr, tr)
                teX, teY = build_fold_matrix(tr, te)
                if trX.empty or teX.empty:
                    continue
                p = train_lgb(trX, trY, teX, sp)
                fold_metrics.append(eval_model(p, teY))
            if fold_metrics:
                avg_ll = float(np.nanmean([m['log_loss'] for m in fold_metrics]))
                results[f"lightgbm_{len(results)}"] = {'params': sp, 'metrics': fold_metrics, 'mean_log_loss': avg_ll}
                if avg_ll < best_ll:
                    best_ll = avg_ll
                    best_lgb = sp
        if best_lgb is not None:
            results['lightgbm_best'] = best_lgb

    if HAS_CAT:
        cat_spaces = [
            {'iterations': 600, 'learning_rate': 0.03, 'depth': 6, 'l2_leaf_reg': 3.0, 'random_seed': 42, 'loss_function': 'Logloss', 'eval_metric': 'Logloss'},
            {'iterations': 800, 'learning_rate': 0.02, 'depth': 8, 'l2_leaf_reg': 5.0, 'random_seed': 42, 'loss_function': 'Logloss', 'eval_metric': 'Logloss'},
        ]
        best_cat = None
        best_ll_cat = float('inf')
        for sp in cat_spaces:
            fold_metrics = []
            for tr, te in folds:
                trX, trY = build_fold_matrix(tr, tr)
                teX, teY = build_fold_matrix(tr, te)
                if trX.empty or teX.empty:
                    continue
                p = train_cat(trX, trY, teX, sp)
                fold_metrics.append(eval_model(p, teY))
            if fold_metrics:
                avg_ll = float(np.nanmean([m['log_loss'] for m in fold_metrics]))
                results[f"catboost_{len(results)}"] = {'params': sp, 'metrics': fold_metrics, 'mean_log_loss': avg_ll}
                if avg_ll < best_ll_cat:
                    best_ll_cat = avg_ll
                    best_cat = sp
        if best_cat is not None:
            results['catboost_best'] = best_cat

    with (out_dir / 'best_params.json').open('w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(json.dumps({'status': 'ok', 'keys': list(results.keys())}, indent=2))


if __name__ == '__main__':
    main()


