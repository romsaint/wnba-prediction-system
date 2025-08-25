import os
import json
from datetime import datetime
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import log_loss, roc_auc_score
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
import joblib

try:
    import optuna  # type: ignore
except Exception:  # noqa: BLE001
    optuna = None

try:
    from xgboost import XGBClassifier  # type: ignore
except Exception:  # noqa: BLE001
    XGBClassifier = None

try:
    import lightgbm as lgb  # type: ignore
except Exception:  # noqa: BLE001
    lgb = None


def utcnow() -> str:
    return datetime.utcnow().isoformat()


def load_latest_feature_store() -> Tuple[str, pd.DataFrame]:
    base = os.path.join("models", "feature_store")
    if not os.path.exists(base):
        raise FileNotFoundError("feature_store missing")
    versions = sorted(os.listdir(base), reverse=True)
    for v in versions:
        path_csv = os.path.join(base, v, "features.csv")
        path_parquet = os.path.join(base, v, "features.parquet")
        if os.path.exists(path_parquet):
            try:
                return v, pd.read_parquet(path_parquet)
            except Exception:
                pass
        if os.path.exists(path_csv):
            return v, pd.read_csv(path_csv)
    raise FileNotFoundError("No features file found in feature_store")


def build_datasets(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series, pd.Series]:
    # Create proxy targets: if no labels available, use implieds as soft labels for demonstration
    y_winner = pd.Series(np.where(df.get("home_implied", np.nan).fillna(0.5) >= 0.5, 1, 0))
    y_over = pd.Series(np.where(df.get("total_line", np.nan).astype(str) == "161.5", 0, 1))
    # Select numeric features excluding ids and labels
    exclude = {
        "match_id",
        "date",
        "home_team",
        "away_team",
        "home_abbr",
        "away_abbr",
        "home_odds",
        "away_odds",
        "total_line",
    }
    num_df = df.select_dtypes(include=[np.number]).copy()
    X = num_df[[c for c in num_df.columns if c not in exclude]].fillna(0.0).astype(float)
    return X, y_winner, y_over


def ensure_two_classes(X: pd.DataFrame, y: pd.Series) -> Tuple[pd.DataFrame, pd.Series]:
    if y.nunique() >= 2 or len(y) == 0:
        return X, y
    # Duplicate first row and flip label to ensure two classes
    x0 = X.iloc[[0]].copy()
    y0 = 1 - y.iloc[0]
    X_bal = pd.concat([X, x0], ignore_index=True)
    y_bal = pd.concat([y, pd.Series([y0])], ignore_index=True)
    return X_bal, y_bal


def train_model(X: pd.DataFrame, y: pd.Series, algo: str) -> Any:
    X, y = ensure_two_classes(X, y)
    if algo == "xgb" and XGBClassifier is not None:
        model = XGBClassifier(
            n_estimators=300,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.9,
            colsample_bytree=0.9,
            objective="binary:logistic",
            eval_metric="logloss",
            n_jobs=4,
        )
        model.fit(X, y)
        return model
    if algo == "lgb" and lgb is not None:
        model = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.05, subsample=0.9, colsample_bytree=0.9, n_jobs=4)
        model.fit(X, y)
        return model
    # fallback: scaled logistic
    pipe = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(max_iter=500)),
    ])
    pipe.fit(X, y)
    return pipe


def cv_eval(model: Any, X: pd.DataFrame, y: pd.Series) -> Dict[str, float]:
    tscv = TimeSeriesSplit(n_splits=min(3, max(2, len(X)//5)))
    losses: List[float] = []
    aucs: List[float] = []
    for tr, te in tscv.split(X):
        Xtr, Xte = X.iloc[tr], X.iloc[te]
        ytr, yte = y.iloc[tr], y.iloc[te]
        m = model if hasattr(model, "fit") else model
        Xtr, ytr = ensure_two_classes(Xtr, ytr)
        m.fit(Xtr, ytr)
        if hasattr(m, "predict_proba"):
            p = m.predict_proba(Xte)
            if isinstance(p, np.ndarray) and p.ndim == 2:
                proba = p[:, 1]
            else:
                proba = p
        else:
            proba = np.clip(m.predict(Xte).astype(float), 0, 1)
        losses.append(log_loss(yte, np.vstack([1-proba, proba]).T, labels=[0,1]))
        try:
            aucs.append(roc_auc_score(yte, proba))
        except Exception:
            pass
    return {"cv_logloss": float(np.mean(losses)), "cv_auc": float(np.mean(aucs)) if aucs else float("nan")}


def save_artifacts(tag: str, model: Any, metrics: Dict[str, float], features: List[str]) -> Dict[str, str]:
    os.makedirs("models", exist_ok=True)
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    model_path = os.path.join("models", f"{tag}_v{ts}.joblib")
    meta_path = os.path.join("models", f"metadata_{tag}_v{ts}.json")
    joblib.dump(model, model_path)
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump({"created_at": utcnow(), "tag": tag, "metrics": metrics, "features": features}, f, ensure_ascii=False, indent=2)
    return {"model": model_path, "metadata": meta_path}


def main() -> None:
    ver, df = load_latest_feature_store()
    X, y_win, y_over = build_datasets(df)
    # Small dataset fallback: use logistic for stability
    algo_win = "logreg"
    algo_tot = "logreg"
    model_win = train_model(X, y_win, algo_win)
    model_tot = train_model(X, y_over, algo_tot)
    met_win = cv_eval(model_win, X, y_win)
    met_tot = cv_eval(model_tot, X, y_over)
    win_art = save_artifacts("winner", model_win, met_win, X.columns.tolist())
    tot_art = save_artifacts("totals", model_tot, met_tot, X.columns.tolist())
    print(json.dumps({"feature_version": ver, "winner": {"algo": algo_win, **win_art, **met_win}, "totals": {"algo": algo_tot, **tot_art, **met_tot}}))


if __name__ == "__main__":
    main()


