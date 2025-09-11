"""FastAPI app for WNBA-v4 predictions."""
from __future__ import annotations

from pathlib import Path
import numpy as np
import joblib
from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional

from src.wnba_v4.etl.catalog import DataCatalog
from src.wnba_v4.features.features_engineering import FeatureConfig, build_features
from src.wnba_v4.sim.betting_simulator import decide_bet, BettingConfig, expected_value

app = FastAPI(title="WNBA-v4 API", version="0.2.0")

MODEL_PATH = Path("models/checkpoints/baseline_lgbm.joblib")
_MODEL_CACHE = None


def _load_model():
    global _MODEL_CACHE
    if _MODEL_CACHE is None and MODEL_PATH.exists():
        _MODEL_CACHE = joblib.load(MODEL_PATH)
    return _MODEL_CACHE


class PredictRequest(BaseModel):
    game_id: Optional[str] = None
    home_team_id: str
    away_team_id: str
    market_moneyline_home: float
    market_moneyline_away: float


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/predict")
def predict(req: PredictRequest):
    model = _load_model()
    catalog = DataCatalog()
    data = catalog.load_latest()
    feats = build_features(data, FeatureConfig())

    # choose row by game_id or latest
    row = None
    if not feats.empty:
        if req.game_id and "game_id" in feats.columns:
            sel = feats.loc[feats["game_id"] == req.game_id]
            row = sel if not sel.empty else feats.tail(1)
        else:
            row = feats.tail(1)

    if model and row is not None and not row.empty:
        feature_cols = model.get("feature_cols", [])
        X = row[feature_cols].fillna(0.0).to_numpy(dtype=np.float32)
        p_home = float(model["pipeline"].predict_proba(X)[:, 1][0])
        calib = model.get("calibration", {})
        if "isotonic" in calib:
            p_home = float(calib["isotonic"].transform([p_home])[0])
    else:
        p_home = 0.55
    p_away = 1 - p_home

    cfg = BettingConfig()
    decision = decide_bet(p_home, req.market_moneyline_home, cfg)
    ev_home = expected_value(p_home, decision.get("decimal_odds", (req.market_moneyline_home/100 + 1) if req.market_moneyline_home > 0 else (100/(-req.market_moneyline_home) + 1)))

    return {
        "p_home": p_home,
        "p_away": p_away,
        "model_version": (model or {}).get("model_name", "none"),
        "featureset": (model or {}).get("featureset"),
        "bet_decision": decision,
        "ev_home": ev_home,
    }


@app.get("/metrics")
def metrics():
    model = _load_model()
    if not model:
        return {"status": "no_model"}
    return {
        "log_loss_cv": model.get("metrics_cv", {}).get("log_loss"),
        "brier_cv": model.get("metrics_cv", {}).get("brier"),
        "auc_cv": model.get("metrics_cv", {}).get("auc"),
    }


