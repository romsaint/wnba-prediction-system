import os
import glob
import json
from datetime import datetime
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
import joblib


def utcnow() -> str:
    return datetime.utcnow().isoformat()


def latest_file(pattern: str) -> str:
    files = glob.glob(pattern)
    if not files:
        return ""
    return max(files, key=os.path.getmtime)


def load_models() -> Tuple[str, Any, str, Any]:
    win_meta = latest_file(os.path.join("models", "metadata_winner_v*.json"))
    tot_meta = latest_file(os.path.join("models", "metadata_totals_v*.json"))
    if not win_meta or not tot_meta:
        raise FileNotFoundError("Model metadata not found")
    with open(win_meta, "r", encoding="utf-8") as f:
        wj = json.load(f)
    with open(tot_meta, "r", encoding="utf-8") as f:
        tj = json.load(f)
    win_model = joblib.load(latest_file(os.path.join("models", "winner_v*.joblib")))
    tot_model = joblib.load(latest_file(os.path.join("models", "totals_v*.joblib")))
    return wj, win_model, tj, tot_model


def load_features() -> pd.DataFrame:
    base = os.path.join("models", "feature_store")
    versions = sorted(os.listdir(base), reverse=True)
    for v in versions:
        for fname in ("features.parquet", "features.csv"):
            p = os.path.join(base, v, fname)
            if os.path.exists(p):
                try:
                    return pd.read_parquet(p) if fname.endswith("parquet") else pd.read_csv(p)
                except Exception:
                    continue
    raise FileNotFoundError("No features found for evaluation")


def predict_proba(model: Any, X: pd.DataFrame) -> np.ndarray:
    if hasattr(model, "predict_proba"):
        p = model.predict_proba(X)
        if isinstance(p, np.ndarray) and p.ndim == 2:
            return p[:, 1]
        return p
    return np.clip(model.predict(X).astype(float), 0, 1)


def backtest_roi(matches: pd.DataFrame, probs: np.ndarray) -> Dict[str, float]:
    # Requires columns: home_odds, away_odds; bet on higher prob side with prob>0.6 and value > 2%
    roi_sum = 0.0
    bets = 0
    kelly_avg = 0.0
    for i, row in matches.iterrows():
        ph = float(probs[i])
        pa = 1.0 - ph
        home_odds = row.get("home_odds")
        away_odds = row.get("away_odds")
        try:
            home_odds = float(home_odds)
            away_odds = float(away_odds)
        except Exception:
            continue
        implied_h = 1.0 / home_odds if home_odds > 0 else np.nan
        implied_a = 1.0 / away_odds if away_odds > 0 else np.nan
        side = "home" if ph >= pa else "away"
        p = ph if side == "home" else pa
        implied = implied_h if side == "home" else implied_a
        odds = home_odds if side == "home" else away_odds
        if np.isnan(implied) or p < 0.6 or (p - implied) < 0.02:
            continue
        b = odds - 1.0
        f = max(0.0, min(0.25, (b * p - (1 - p)) / b))
        # Assume expected value bet (no actual result), compute expected ROI per stake f
        ev = (odds - 1) * p - (1 - p)
        roi_sum += ev * f
        kelly_avg += f
        bets += 1
    return {"bets": float(bets), "avg_kelly": (kelly_avg / bets) if bets else 0.0, "expected_roi": roi_sum}


def main() -> None:
    os.makedirs("reports", exist_ok=True)
    win_meta, win_model, tot_meta, tot_model = load_models()
    feats = load_features()
    # Feature columns used during training
    win_cols = win_meta.get("features", feats.select_dtypes(include=[np.number]).columns.tolist())
    tot_cols = tot_meta.get("features", win_cols)
    Xw = feats[win_cols].fillna(0.0).astype(float)
    Xt = feats[tot_cols].fillna(0.0).astype(float)
    pw = predict_proba(win_model, Xw)
    pt = predict_proba(tot_model, Xt)
    # Backtest vs odds
    roi = backtest_roi(feats, pw)
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    out = {
        "created_at": utcnow(),
        "winner_model": {"meta": win_meta, "mean_prob": float(np.nanmean(pw))},
        "totals_model": {"meta": tot_meta, "mean_prob": float(np.nanmean(pt))},
        "backtest": roi,
    }
    out_path = os.path.join("reports", f"model_eval_{ts}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(out_path)


if __name__ == "__main__":
    main()





