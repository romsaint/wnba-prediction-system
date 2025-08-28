#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path
from typing import List

import joblib
import numpy as np
import pandas as pd

try:
    import lightgbm as lgb  # type: ignore
except Exception as e:  # noqa: BLE001
    lgb = None
    raise


def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def select_features(df: pd.DataFrame) -> pd.DataFrame:
    drop_cols: List[str] = [
        'date', 'datetime', 'time', 'winner', 'home_team', 'away_team',
        'home_abbreviation', 'away_abbreviation', 'home_team_id', 'away_team_id',
        'status', 'status_description', 'short_name', 'full_name', 'venue', 'city', 'state',
        # odds/meta identifiers that shouldn't leak
        'source', 'source_odds', 'commence_time', 'id', 'game_id',
    ]
    # Drop obvious leakage and identifiers
    for c in drop_cols:
        if c in df.columns:
            df = df.drop(columns=[c])
    # Remove post-game outcome columns that leak label information
    leakage_cols: List[str] = [
        'home_pts', 'away_pts', 'total_points', 'away_win', 'point_differential',
        'home_pts_scored', 'away_pts_scored', 'home_pts_allowed', 'away_pts_allowed'
    ]
    for c in leakage_cols:
        if c in df.columns:
            df = df.drop(columns=[c])
    # Place target at the end if present
    if 'home_win' not in df.columns and 'target' in df.columns:
        df = df.rename(columns={'target': 'home_win'})
    return df


def main() -> None:
    feats_path = Path('data') / 'features' / 'features_all.parquet'
    if not feats_path.exists():
        print('missing_features_all')
        return
    df = pd.read_parquet(feats_path)
    if df.empty:
        print('empty_features_all')
        return
    df = select_features(df)
    if 'home_win' not in df.columns:
        print('no_target')
        return
    y = df['home_win'].astype(int)
    X = df.drop(columns=['home_win'])
    # keep only numeric
    X = X.select_dtypes(include=[np.number]).fillna(0.0)
    # Drop zero-variance columns
    zero_var = [c for c in X.columns if float(X[c].std(skipna=True) or 0.0) == 0.0]
    if zero_var:
        X = X.drop(columns=zero_var)

    params = {
        'n_estimators': 600,
        'learning_rate': 0.05,
        'max_depth': -1,
        'subsample': 0.8,
        'colsample_bytree': 0.8,
        'reg_alpha': 0.2,
        'reg_lambda': 0.6,
        'num_leaves': 63,
        'min_data_in_leaf': 10,
        'n_jobs': -1,
        'random_state': 42,
    }
    model = lgb.LGBMClassifier(**params)
    model.fit(X, y)

    out_dir = Path('models')
    ensure_dir(out_dir)
    model_path = out_dir / 'final_model.pkl'
    meta_path = out_dir / 'final_model_meta.json'
    joblib.dump({'model': model, 'features': X.columns.tolist()}, model_path)
    with meta_path.open('w', encoding='utf-8') as f:
        json.dump({'features': X.columns.tolist(), 'params': params, 'rows': int(len(X))}, f, indent=2)
    print(str(model_path))

    # Export feature importance for diagnostics
    try:
        fi = None
        if hasattr(model, 'feature_importances_'):
            fi = pd.DataFrame({'feature': X.columns, 'importance': model.feature_importances_.tolist()})
        elif hasattr(model, 'booster_'):
            # Fallback for raw booster
            booster = model.booster_
            gain = booster.feature_importance(importance_type='gain')
            fi = pd.DataFrame({'feature': X.columns, 'importance': list(gain)})
        if fi is not None:
            fi = fi.sort_values('importance', ascending=False)
            out_rep = Path('reports')
            ensure_dir(out_rep)
            fi.to_csv(out_rep / 'feature_importance.csv', index=False)
    except Exception:
        pass


if __name__ == '__main__':
    main()



