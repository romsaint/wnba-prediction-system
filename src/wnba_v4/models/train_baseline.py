#!/usr/bin/env python3
"""
WNBA-v4 Baseline Training
- Loads cleaned Parquet datasets via DataCatalog
- Builds team-level features using features_engineering
- Trains LightGBM (fallback: LogisticRegression) with rolling time-series CV
- Applies probability calibration (isotonic if available; fallback: Platt)
- Saves model and calibration artifacts under models/checkpoints/
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd

from src.wnba_v4.etl.catalog import DataCatalog
from src.wnba_v4.features.features_engineering import FeatureConfig, build_features

try:
    import lightgbm as lgb
except Exception:
    lgb = None

from sklearn.linear_model import LogisticRegression
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import log_loss, brier_score_loss, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
import joblib


logger = logging.getLogger(__name__)


@dataclass
class TrainConfig:
    n_splits: int = 5
    random_state: int = 42
    out_dir: Path = Path("models/checkpoints")


def _prepare_dataset(cat: DataCatalog) -> Tuple[pd.DataFrame, str]:
    data = cat.load_latest()
    games = data.get("games", pd.DataFrame())
    boxscores = data.get("boxscores", pd.DataFrame())
    if games.empty:
        raise RuntimeError("No games parquet found. Ensure data/clean/games_YYYY.parquet exists.")

    # Build engineered features (team-level, rolling windows)
    feats_cfg = FeatureConfig()
    feats_df = build_features({"games": games, "boxscores": boxscores}, feats_cfg)

    # Expect label: home_win (1/0)
    if "home_win" not in feats_df.columns:
        if {"home_score", "away_score"}.issubset(feats_df.columns):
            feats_df["home_win"] = (feats_df["home_score"] > feats_df["away_score"]).astype(int)
        else:
            raise RuntimeError("Label home_win not found and scores missing. Cannot train.")

    # Basic feature selection: numeric columns except identifiers and targets
    drop_cols = {"game_id", "date", "home_team", "away_team", "home_score", "away_score", "winner", "home_win"}
    feature_cols = [c for c in feats_df.columns if c not in drop_cols and pd.api.types.is_numeric_dtype(feats_df[c])]
    feats_df = feats_df.dropna(subset=feature_cols + ["home_win"]).reset_index(drop=True)

    model_id = f"baseline_v4_{len(feature_cols)}f"
    return feats_df[[*feature_cols, "home_win", "date"]], model_id


def _fit_calibrator(y_true: np.ndarray, y_pred: np.ndarray) -> Tuple[str, object]:
    """Try isotonic first; fallback to Platt scaling via LogisticRegression."""
    try:
        iso = IsotonicRegression(out_of_bounds="clip")
        iso.fit(y_pred, y_true)
        return ("isotonic", iso)
    except Exception:
        lr = LogisticRegression(max_iter=1000)
        # Platt scaling fits LR on predicted log-odds; here use probabilities as a proxy
        lr.fit(y_pred.reshape(-1, 1), y_true)
        return ("platt", lr)


def train_baseline(cfg: TrainConfig = TrainConfig()) -> Dict:
    cfg.out_dir.mkdir(parents=True, exist_ok=True)
    catalog = DataCatalog()
    df, model_id = _prepare_dataset(catalog)

    y = df["home_win"].values.astype(int)
    X = df.drop(columns=["home_win", "date"]).values

    splitter = TimeSeriesSplit(n_splits=cfg.n_splits)
    oof_pred = np.zeros(len(df))
    metrics = []

    # Choose model
    use_lgb = lgb is not None
    for fold, (trn_idx, val_idx) in enumerate(splitter.split(X)):
        X_tr, X_va = X[trn_idx], X[val_idx]
        y_tr, y_va = y[trn_idx], y[val_idx]

        if use_lgb:
            lgb_params = dict(
                objective="binary",
                learning_rate=0.05,
                num_leaves=63,
                feature_fraction=0.8,
                bagging_fraction=0.8,
                bagging_freq=1,
                min_data_in_leaf=20,
                random_state=cfg.random_state + fold,
                verbose=-1,
            )
            dtrain = lgb.Dataset(X_tr, label=y_tr)
            dvalid = lgb.Dataset(X_va, label=y_va)
            model = lgb.train(lgb_params, dtrain, num_boost_round=500, valid_sets=[dvalid],
                              valid_names=["val"], callbacks=[lgb.early_stopping(50, verbose=False)], verbose_eval=False)
            p_va = model.predict(X_va)
        else:
            pipe = Pipeline([
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=2000, solver="lbfgs")),
            ])
            model = pipe.fit(X_tr, y_tr)
            p_va = model.predict_proba(X_va)[:, 1]

        oof_pred[val_idx] = p_va
        metrics.append({
            "fold": fold,
            "logloss": float(log_loss(y_va, p_va, labels=[0, 1])),
            "brier": float(brier_score_loss(y_va, p_va)),
            "auc": float(roc_auc_score(y_va, p_va)),
        })

    # Calibrator on OOF
    cal_name, calibrator = _fit_calibrator(y, oof_pred)
    # Fit final model on full data
    if use_lgb:
        params = dict(objective="binary", learning_rate=0.05, num_leaves=63, feature_fraction=0.8,
                      bagging_fraction=0.8, bagging_freq=1, min_data_in_leaf=20, random_state=cfg.random_state, verbose=-1)
        model = lgb.train(params, lgb.Dataset(X, label=y), num_boost_round= int(1.2 *  np.mean([m.get('best_iteration', 300) if isinstance(m, dict) else 300 for m in [{}]*cfg.n_splits])) )
    else:
        model = Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=2000))]).fit(X, y)

    out = {
        "model_path": str(cfg.out_dir / "baseline_lgbm.joblib"),
        "calibrator_path": str(cfg.out_dir / "baseline_calibrator.joblib"),
        "metrics_path": str(cfg.out_dir / "baseline_metrics.json"),
        "features": list(df.drop(columns=["home_win", "date"]).columns),
        "model_id": model_id,
        "calibration": cal_name,
        "cv_metrics": metrics,
    }

    joblib.dump({"model": model, "features": out["features"]}, cfg.out_dir / "baseline_lgbm.joblib")
    joblib.dump({"name": cal_name, "calibrator": calibrator}, cfg.out_dir / "baseline_calibrator.joblib")
    with open(cfg.out_dir / "baseline_metrics.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)

    logger.info(f"Saved model to {out['model_path']}")
    return out


def main():
    logging.basicConfig(level=logging.INFO)
    res = train_baseline()
    print(json.dumps({k: v for k, v in res.items() if k not in ("cv_metrics",)}, indent=2))


if __name__ == "__main__":
    main()


