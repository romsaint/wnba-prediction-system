#!/usr/bin/env python3
"""
Forward-chaining cross-validation for winner prediction using cleaned matches.

Input: data/clean/matches_clean.parquet
Process:
- Build features minimally from historical rows strictly before each fold (leakage-safe)
- Train LightGBM (or fallback to LogisticRegression if lgb not available)
- Evaluate per fold on AUC, LogLoss, Brier; write reports/model snapshots

Outputs:
- reports/cv/metrics.json (per-fold + overall)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any, List, Tuple

import numpy as np
import pandas as pd

try:
    import lightgbm as lgb  # type: ignore
    HAS_LGB = True
except Exception:
    from sklearn.linear_model import LogisticRegression
    HAS_LGB = False

try:
    from catboost import CatBoostClassifier  # type: ignore
    HAS_CAT = True
except Exception:
    HAS_CAT = False

from sklearn.metrics import roc_auc_score, log_loss, brier_score_loss


def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def prepare_dataset(df: pd.DataFrame) -> pd.DataFrame:
    # Ensure types
    df = df.copy()
    df['date'] = pd.to_datetime(df['date'], errors='coerce')
    # target: 1 if home wins
    df['target'] = (df['winner'] == df['home_team']).astype(int)
    # basic features (no leakage): season, is_home (always 1 for home rows),
    # recent aggregates will be computed per-fold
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
    # last 10 variability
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


def load_team_match_agg() -> pd.DataFrame:
    path = Path('data') / 'aggregated' / 'team_match_stats.parquet'
    if path.exists():
        try:
            df = pd.read_parquet(path)
            return df
        except Exception:
            return pd.DataFrame()
    return pd.DataFrame()


def build_fold_matrix(train_df: pd.DataFrame, test_df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series]:
    team_agg = load_team_match_agg()
    rows: List[Dict[str, Any]] = []
    for _, m in test_df.iterrows():
        cutoff = m['date']
        hist = train_df[train_df['date'] < cutoff]
        home = str(m['home_team'])
        away = str(m['away_team'])
        fh = compute_recent_features(hist, home, window=5)
        fa = compute_recent_features(hist, away, window=5)
        # Optional merge of aggregated player->team features if we can map by season/team and approximate
        # We don't have consistent team_id here, so we avoid joining directly; use only recent aggregates.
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


def _load_best_lgb_params() -> Dict[str, Any]:
    # Attempt to read tuned params; fall back to sensible defaults
    tuned_path = Path('reports') / 'tuning' / 'best_params.json'
    if tuned_path.exists():
        try:
            with tuned_path.open('r', encoding='utf-8') as f:
                data = json.load(f)
            best = data.get('lightgbm_best')
            if isinstance(best, dict):
                return best
        except Exception:
            pass
    return {
        'n_estimators': 500,
        'learning_rate': 0.05,
        'max_depth': -1,
        'subsample': 0.9,
        'colsample_bytree': 0.9,
        'reg_alpha': 0.1,
        'reg_lambda': 0.3,
        'random_state': 42
    }


def _load_best_cat_params() -> Dict[str, Any]:
    tuned_path = Path('reports') / 'tuning' / 'best_params.json'
    if tuned_path.exists():
        try:
            with tuned_path.open('r', encoding='utf-8') as f:
                data = json.load(f)
            best = data.get('catboost_best')
            if isinstance(best, dict):
                return best
        except Exception:
            pass
    return {
        'iterations': 600,
        'learning_rate': 0.03,
        'depth': 6,
        'l2_leaf_reg': 3.0,
        'random_seed': 42,
        'loss_function': 'Logloss',
        'eval_metric': 'Logloss',
        'verbose': False
    }


def train_predict(train_X: pd.DataFrame, train_y: pd.Series, test_X: pd.DataFrame) -> np.ndarray:
    # If both models available, do simple stacking (average probabilities)
    preds: List[np.ndarray] = []
    if HAS_LGB:
        params = _load_best_lgb_params()
        lgb_model = lgb.LGBMClassifier(**params)
        lgb_model.fit(train_X, train_y)
        preds.append(lgb_model.predict_proba(test_X)[:, 1])
    if HAS_CAT:
        cparams = _load_best_cat_params()
        cat_model = CatBoostClassifier(**cparams)
        cat_model.fit(train_X, train_y, verbose=False)
        preds.append(cat_model.predict_proba(test_X)[:, 1])
    if preds:
        return np.mean(np.vstack(preds), axis=0)
    # fallback to logistic regression
    lr = LogisticRegression(max_iter=1000)
    lr.fit(train_X, train_y)
    return lr.predict_proba(test_X)[:, 1]


def forward_chaining(df: pd.DataFrame, n_folds: int = 3) -> Dict[str, Any]:
    seasons = sorted([int(x) for x in df['season'].dropna().unique().tolist()])
    # Build folds as rolling seasons windows
    folds: List[Tuple[List[int], int]] = []  # (train_seasons, test_season)
    for i in range(len(seasons) - 1):
        train_seasons = seasons[: i + 1]
        test_season = seasons[i + 1]
        folds.append((train_seasons, test_season))
    metrics = []
    preds_out: List[Dict[str, Any]] = []
    for train_seasons, test_season in folds:
        tr = df[df['season'].isin(train_seasons)].copy()
        te = df[df['season'] == test_season].copy()
        if tr.empty or te.empty:
            continue
        # Sort by date for temporal integrity
        tr = tr.sort_values('date')
        te = te.sort_values('date')
        X_train, y_train = build_fold_matrix(tr, tr)  # train features built with prior-only windows
        X_test, y_test = build_fold_matrix(tr, te)
        if X_train.empty or X_test.empty:
            continue
        proba_tr = train_predict(X_train, y_train, X_train)
        proba_te = train_predict(X_train, y_train, X_test)
        # Metrics on test
        try:
            auc = roc_auc_score(y_test, proba_te)
        except Exception:
            auc = float('nan')
        try:
            ll = log_loss(y_test, proba_te, labels=[0, 1])
        except Exception:
            ll = float('nan')
        try:
            brier = brier_score_loss(y_test, proba_te)
        except Exception:
            brier = float('nan')
        metrics.append({'train_seasons': train_seasons, 'test_season': test_season, 'auc': auc, 'log_loss': ll, 'brier': brier, 'n_test': int(len(y_test))})
        # attach identity columns to test rows
        te_cols = ['season', 'date', 'home_team', 'away_team', 'target']
        te_reset = te.reset_index(drop=True)
        te_view = pd.DataFrame({c: te_reset[c].values for c in te_cols}) if all(c in te_reset.columns for c in te_cols) else te_reset[[]]
        for i, p in enumerate(proba_te):
            row = {
                'season': int(test_season),
                'proba_home_win': float(p)
            }
            if not te_view.empty and i < len(te_view):
                row.update({
                    'date': str(te_view.at[i, 'date']),
                    'home_team': str(te_view.at[i, 'home_team']),
                    'away_team': str(te_view.at[i, 'away_team']),
                    'target': int(te_view.at[i, 'target'])
                })
            preds_out.append(row)
    return {'folds': metrics, 'overall': {
        'mean_auc': float(np.nanmean([m['auc'] for m in metrics])) if metrics else float('nan'),
        'mean_log_loss': float(np.nanmean([m['log_loss'] for m in metrics])) if metrics else float('nan'),
        'mean_brier': float(np.nanmean([m['brier'] for m in metrics])) if metrics else float('nan'),
        'folds': len(metrics)
    }, 'preds': preds_out}


def main() -> None:
    clean_path = Path('data') / 'clean' / 'matches_clean.parquet'
    if not clean_path.exists():
        print('Clean dataset not found. Run tools/build_clean_matches.py first.')
        return
    df = pd.read_parquet(clean_path)
    if df.empty:
        print('Clean dataset is empty.')
        return
    df = prepare_dataset(df)
    report = forward_chaining(df)
    out_dir = Path('reports') / 'cv'
    ensure_dir(out_dir)
    with (out_dir / 'metrics.json').open('w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    # Save predictions CSV for calibration/economic analysis
    try:
        preds_df = pd.DataFrame(report.get('preds', []))
        if not preds_df.empty:
            preds_df.to_csv(out_dir / 'preds.csv', index=False)
            # Calibration bins (reliability curve)
            if 'target' in preds_df.columns and 'proba_home_win' in preds_df.columns:
                def calibrate(df: pd.DataFrame, bins: int = 10) -> pd.DataFrame:
                    tmp = df[['proba_home_win', 'target']].dropna()
                    if tmp.empty:
                        return pd.DataFrame()
                    tmp = tmp.copy()
                    tmp['bin'] = pd.qcut(tmp['proba_home_win'], q=bins, duplicates='drop')
                    agg = tmp.groupby('bin', as_index=False).agg(
                        n=('target', 'size'),
                        avg_pred=('proba_home_win', 'mean'),
                        avg_obs=('target', 'mean')
                    )
                    return agg
                # overall
                overall_cal = calibrate(preds_df)
                if not overall_cal.empty:
                    overall_cal.to_csv(out_dir / 'calibration_overall.csv', index=False)
                # per-season
                if 'season' in preds_df.columns:
                    per_season_rows = []
                    for s, g in preds_df.groupby('season'):
                        cal_s = calibrate(g)
                        if not cal_s.empty:
                            cal_s = cal_s.assign(season=s)
                            per_season_rows.append(cal_s)
                    if per_season_rows:
                        pd.concat(per_season_rows, ignore_index=True).to_csv(out_dir / 'calibration_by_season.csv', index=False)
    except Exception:
        pass
    # Optional MLflow logging
    try:
        import mlflow
        mlflow.set_experiment('wnba_cv')
        with mlflow.start_run(run_name='forward_chaining_cv'):
            mlflow.log_metric('mean_auc', report['overall']['mean_auc'])
            mlflow.log_metric('mean_log_loss', report['overall']['mean_log_loss'])
            mlflow.log_metric('mean_brier', report['overall']['mean_brier'])
            # Log artifacts if exist
            for fname in ['metrics.json', 'preds.csv', 'calibration_overall.csv', 'calibration_by_season.csv']:
                fpath = out_dir / fname
                if fpath.exists():
                    mlflow.log_artifact(str(fpath))
    except Exception:
        # MLflow is optional; ignore if unavailable
        pass
    print(json.dumps(report['overall'], indent=2))


if __name__ == '__main__':
    main()


