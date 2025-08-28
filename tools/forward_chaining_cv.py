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
from sklearn.inspection import permutation_importance

# Use the enhanced feature engineering (rolling/EWMA) for stronger signals
try:
    from src.features import WNBAFeatureEngineer  # type: ignore
    HAS_ENGINEER = True  # Enable engineered features in CV for realistic metrics
except Exception:
    HAS_ENGINEER = False

# Optional: offline odds loader (used when live API key is absent)
def _load_offline_odds_df() -> pd.DataFrame | None:
    try:
        from src.external_apis import load_odds_dataframe  # type: ignore
    except Exception:
        return None
    try:
        odds_df = load_odds_dataframe()
        if isinstance(odds_df, pd.DataFrame) and not odds_df.empty:
            return odds_df
    except Exception:
        return None
    return None


def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def prepare_dataset(df: pd.DataFrame) -> pd.DataFrame:
    # Ensure types
    df = df.copy()
    df['date'] = pd.to_datetime(df['date'], errors='coerce')
    # normalize expected column names for feature engineer
    if 'home_pts' not in df.columns and 'home_score' in df.columns:
        df = df.rename(columns={'home_score': 'home_pts'})
    if 'away_pts' not in df.columns and 'away_score' in df.columns:
        df = df.rename(columns={'away_score': 'away_pts'})
    # target: 1 if home wins
    if 'home_win' in df.columns:
        df['target'] = df['home_win'].astype(int)
    elif 'winner' in df.columns:
        df['target'] = (df['winner'] == df['home_team']).astype(int)
        df['home_win'] = df['target']
    else:
        df['target'] = ((df['home_pts'] > df['away_pts']).astype(int))
        df['home_win'] = df['target']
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
            hpts = g['home_pts'] if 'home_pts' in g.index else g.get('home_score')
            apts = g['away_pts'] if 'away_pts' in g.index else g.get('away_score')
            wins += int(float(hpts) > float(apts))
            pts_for.append(float(hpts))
            pts_against.append(float(apts))
        else:
            hpts = g['home_pts'] if 'home_pts' in g.index else g.get('home_score')
            apts = g['away_pts'] if 'away_pts' in g.index else g.get('away_score')
            wins += int(float(apts) > float(hpts))
            pts_for.append(float(apts))
            pts_against.append(float(hpts))
    # last 10 variability
    pts_for10: List[float] = []
    pts_against10: List[float] = []
    wins10 = 0
    for _, g in t10.iterrows():
        if g['home_team'] == team:
            hpts = g['home_pts'] if 'home_pts' in g.index else g.get('home_score')
            apts = g['away_pts'] if 'away_pts' in g.index else g.get('away_score')
            wins10 += int(float(hpts) > float(apts))
            pts_for10.append(float(hpts))
            pts_against10.append(float(apts))
        else:
            hpts = g['home_pts'] if 'home_pts' in g.index else g.get('home_score')
            apts = g['away_pts'] if 'away_pts' in g.index else g.get('away_score')
            wins10 += int(float(apts) > float(hpts))
            pts_for10.append(float(apts))
            pts_against10.append(float(hpts))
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


def build_fold_matrix(train_df: pd.DataFrame, test_df: pd.DataFrame) -> Tuple[Tuple[pd.DataFrame, pd.Series], Tuple[pd.DataFrame, pd.Series]]:
    # If the incoming frames are precomputed features (rich numeric set), use them directly
    num_train = train_df.select_dtypes(include=[np.number])
    if num_train.shape[1] >= 40 and ('home_win' in train_df.columns or 'target' in train_df.columns):
        tr = train_df.copy()
        te = test_df.copy()
        if 'home_win' not in tr.columns and 'target' in tr.columns:
            tr = tr.rename(columns={'target': 'home_win'})
        if 'home_win' not in te.columns and 'target' in te.columns:
            te = te.rename(columns={'target': 'home_win'})
        # Drop known leakage columns (post-game outcomes) and identifiers
        leakage_cols = [
            'home_pts', 'away_pts', 'total_points', 'away_win', 'point_differential',
            'home_pts_scored', 'away_pts_scored', 'home_pts_allowed', 'away_pts_allowed'
        ]
        id_cols = ['date', 'datetime', 'home_team', 'away_team', 'winner',
                   'home_abbreviation', 'away_abbreviation', 'home_team_id', 'away_team_id',
                   'status', 'status_description', 'short_name', 'full_name', 'venue', 'city', 'state',
                   'source', 'source_odds', 'commence_time', 'id', 'game_id']
        # Also drop 'target' explicitly to avoid label leakage
        drop_cols = [c for c in leakage_cols + id_cols + ['target'] if c in tr.columns]
        trX = tr.drop(columns=['home_win'] + drop_cols, errors='ignore').select_dtypes(include=[np.number]).fillna(0.0)
        te_drop_cols = [c for c in leakage_cols + id_cols + ['target'] if c in te.columns]
        teX = te.drop(columns=['home_win'] + te_drop_cols, errors='ignore').select_dtypes(include=[np.number]).fillna(0.0)
        # Safety: drop leakage if still present
        trX = trX.drop(columns=[c for c in leakage_cols if c in trX.columns], errors='ignore')
        teX = teX.drop(columns=[c for c in leakage_cols if c in teX.columns], errors='ignore')
        # Align test to train columns
        teX = teX.reindex(columns=trX.columns, fill_value=0.0)
        y_train = tr['home_win'].astype(int)
        y_test = te['home_win'].astype(int)
        return (trX, y_train), (teX, y_test)
    # Prefer engineered features if available; otherwise fallback to simple recents
    if HAS_ENGINEER:
        odds_df = _load_offline_odds_df()
        # Train features
        eng_train = WNBAFeatureEngineer(config={})
        tr_norm = train_df.copy()
        # Ensure single 'home_win' column and remove duplicates
        if 'home_win' not in tr_norm.columns:
            if 'target' in tr_norm.columns:
                tr_norm['home_win'] = tr_norm['target'].astype(int)
        # Drop 'target' to avoid duplicate renames inside engineer flow
        if 'target' in tr_norm.columns:
            tr_norm = tr_norm.drop(columns=['target'])
        tr_feats = eng_train.create_features(tr_norm, odds_df=odds_df, require_target=True)
        y_train = tr_feats['home_win'].astype(int)
        X_train = tr_feats.select_dtypes(include=[np.number]).drop(columns=['home_win'], errors='ignore')
        # Drop leakage columns from engineered features
        leakage_cols = [
            'home_pts', 'away_pts', 'total_points', 'away_win', 'point_differential',
            'home_pts_scored', 'away_pts_scored', 'home_pts_allowed', 'away_pts_allowed'
        ]
        X_train = X_train.drop(columns=[c for c in leakage_cols if c in X_train.columns], errors='ignore')
        # Build test features using combined data to allow rolling across boundary, with leakage-safe shift inside engineer
        te_norm = test_df.copy()
        if 'home_win' not in te_norm.columns:
            if 'target' in te_norm.columns:
                te_norm['home_win'] = te_norm['target'].astype(int)
        if 'target' in te_norm.columns:
            te_norm = te_norm.drop(columns=['target'])
        combined = pd.concat([tr_norm, te_norm], ignore_index=True).sort_values('date').reset_index(drop=True)
        eng_test = WNBAFeatureEngineer(config={})
        te_feats_all = eng_test.create_features(combined, odds_df=odds_df, require_target=True)
        # Align test rows by matching dates and teams present in test_df
        key_cols = ['date', 'home_team', 'away_team']
        for c in key_cols:
            if c not in te_feats_all.columns and c in combined.columns:
                te_feats_all[c] = combined[c]
        join_right = test_df.copy()
        # Ensure keys exist on right as well
        for c in key_cols:
            if c not in join_right.columns and c in combined.columns:
                join_right[c] = combined[c].iloc[-len(test_df):].values
        # Ensure a target column for evaluation
        if 'target' not in join_right.columns:
            if 'home_win' in join_right.columns:
                join_right['target'] = join_right['home_win'].astype(int)
        # Use left-join from test identity to preserve all test rows
        right_keys = key_cols + (['target'] if 'target' in join_right.columns else [])
        te_feats = join_right[right_keys].merge(te_feats_all, on=key_cols, how='left')
        # Derive y_test from available columns
        if 'home_win' in te_feats.columns:
            y_test = te_feats['home_win'].fillna(te_feats.get('target')).astype(int)
        else:
            y_test = te_feats['target'].astype(int)
        X_test = te_feats.select_dtypes(include=[np.number]).drop(columns=['home_win', 'target'], errors='ignore')
        # Drop leakage from test too
        X_test = X_test.drop(columns=[c for c in leakage_cols if c in X_test.columns], errors='ignore')
        return (X_train, y_train), (X_test, y_test)
    # Fallback: simple recent features for test
    rows: List[Dict[str, Any]] = []
    for _, m in test_df.iterrows():
        cutoff = m['date']
        hist = train_df[train_df['date'] < cutoff]
        home = str(m['home_team'])
        away = str(m['away_team'])
        fh = compute_recent_features(hist, home, window=5)
        fa = compute_recent_features(hist, away, window=5)
        rows.append({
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
        })
    X_test = pd.DataFrame(rows)
    y_test = test_df['target'].astype(int)
    # Build a simple train matrix from train_df using rolling aggregates against earlier history
    trows: List[Dict[str, Any]] = []
    for _, m in train_df.iterrows():
        cutoff = m['date']
        hist = train_df[train_df['date'] < cutoff]
        home = str(m['home_team'])
        away = str(m['away_team'])
        fh = compute_recent_features(hist, home, window=5)
        fa = compute_recent_features(hist, away, window=5)
        trows.append({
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
        })
    X_train = pd.DataFrame(trows)
    y_train = train_df['target'].astype(int)
    # Align columns
    X_train = X_train.reindex(columns=sorted(set(X_train.columns) | set(X_test.columns)), fill_value=0.0)
    X_test = X_test.reindex(columns=X_train.columns, fill_value=0.0)
    return (X_train, y_train), (X_test, y_test)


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
        'n_estimators': 200,
        'learning_rate': 0.05,
        'max_depth': -1,
        'subsample': 0.8,
        'colsample_bytree': 0.8,
        'reg_alpha': 0.2,
        'reg_lambda': 0.6,
        'num_leaves': 31,
        'min_data_in_leaf': 50,
        'n_jobs': -1,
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
    lr = LogisticRegression(max_iter=2000)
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
    importances: List[Dict[str, Any]] = []
    preds_out: List[Dict[str, Any]] = []
    for train_seasons, test_season in folds:
        tr = df[df['season'].isin(train_seasons)].copy()
        te = df[df['season'] == test_season].copy()
        if tr.empty or te.empty:
            continue
        # Sort by date for temporal integrity
        tr = tr.sort_values('date')
        te = te.sort_values('date')
        (X_train, y_train), (X_test, y_test) = build_fold_matrix(tr, te)
        if X_train.empty or X_test.empty:
            continue
        # Drop zero-variance and all-NaN columns; align columns between train/test
        keep_cols = [c for c in X_train.columns if X_train[c].nunique(dropna=True) > 1 and not X_train[c].isna().all()]
        X_train = X_train[keep_cols]
        X_test = X_test.reindex(columns=keep_cols, fill_value=0.0)
        if X_train.empty or X_test.empty:
            continue
        proba_tr = train_predict(X_train, y_train, X_train)
        proba_te = train_predict(X_train, y_train, X_test)
        # Permutation importance on test split with a lightweight model (logistic) to be deterministic
        try:
            from sklearn.linear_model import LogisticRegression
            lr = LogisticRegression(max_iter=2000)
            lr.fit(X_train, y_train)
            pi = permutation_importance(lr, X_test, y_test, n_repeats=5, random_state=42, scoring='neg_log_loss')
            fold_imp = pd.DataFrame({'feature': X_test.columns, 'importance_mean': pi.importances_mean, 'importance_std': pi.importances_std})
            fold_imp = fold_imp.sort_values('importance_mean', ascending=False)
            for _, r in fold_imp.iterrows():
                importances.append({'test_season': int(test_season), 'feature': str(r['feature']), 'importance_mean': float(r['importance_mean']), 'importance_std': float(r['importance_std'])})
        except Exception:
            pass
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
        metrics.append({'train_seasons': train_seasons, 'test_season': test_season, 'auc': auc, 'log_loss': ll, 'brier': brier, 'n_test': int(len(y_test)), 'n_features': int(X_train.shape[1])})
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
    }, 'preds': preds_out, 'permutation_importance': importances}


def main() -> None:
    clean_path = Path('data') / 'clean' / 'matches_clean.parquet'
    if not clean_path.exists():
        print('Clean dataset not found. Run tools/build_clean_matches.py first.')
        return
    # Prefer precomputed features if available
    precomp = Path('data') / 'features' / 'features_all.parquet'
    if precomp.exists():
        df = pd.read_parquet(precomp)
    else:
        df = pd.read_parquet(clean_path)
    if df.empty:
        print('Clean dataset is empty.')
        return
    # If precomputed, assume proper schema; else prepare
    if 'target' not in df.columns:
        df = prepare_dataset(df)
    report = forward_chaining(df)
    out_dir = Path('reports') / 'cv'
    ensure_dir(out_dir)
    with (out_dir / 'metrics.json').open('w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    # Save permutation importance aggregated
    try:
        pimps = pd.DataFrame(report.get('permutation_importance', []))
        if not pimps.empty:
            agg = pimps.groupby('feature', as_index=False).agg(mean_importance=('importance_mean', 'mean'))
            agg = agg.sort_values('mean_importance', ascending=False)
            agg.to_csv(out_dir / 'permutation_importance.csv', index=False)
    except Exception:
        pass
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


