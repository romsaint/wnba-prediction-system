import json
import os
import sys
import pathlib
from typing import Dict, List, Tuple

# Ensure project root is on sys.path
PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
import pandas as pd

from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier

import xgboost as xgb
import lightgbm as lgb

from wnba_betting_v3 import WNBABettingV3


def ensure_numeric_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    # Convert all to numeric where possible
    numeric_df = df.apply(pd.to_numeric, errors='coerce')
    # Replace infs with NaN
    numeric_df = numeric_df.replace([np.inf, -np.inf], np.nan)
    # Fill column-wise medians
    col_medians = numeric_df.median(numeric_only=True)
    numeric_df = numeric_df.fillna(col_medians)
    # Fill any remaining NaNs (e.g., all-NaN columns) with 0.0
    numeric_df = numeric_df.fillna(0.0)
    return numeric_df


def build_dataset() -> Tuple[pd.DataFrame, pd.Series]:
    system = WNBABettingV3()
    system.load_data()
    X, y = system.prepare_training_data()
    X = ensure_numeric_dataframe(X)
    y = y.astype(int)
    return X, y


def _fit_xgb_with_early_stopping(model: xgb.XGBClassifier, X_tr, y_tr, X_val, y_val):
    # Common params
    model.set_params(n_estimators=200, learning_rate=0.05, reg_alpha=0.5, reg_lambda=1.0,
                     subsample=0.9, colsample_bytree=0.9, max_depth=5, random_state=42,
                     eval_metric='logloss')
    try:
        # Prefer callbacks API (modern XGBoost)
        es_cb = xgb.callback.EarlyStopping(rounds=30, save_best=True)
        model.fit(X_tr, y_tr, eval_set=[(X_val, y_val)], callbacks=[es_cb], verbose=False)
    except Exception:
        # Fallback: try legacy kwargs without callbacks
        try:
            model.fit(X_tr, y_tr, eval_set=[(X_val, y_val)], early_stopping_rounds=30, verbose=False)
        except Exception:
            # Final fallback: fit without early stopping
            model.fit(X_tr, y_tr)


def evaluate_model_cv(model, X: pd.DataFrame, y: pd.Series, cv_splits: int = 5) -> Dict[str, float]:
    skf = StratifiedKFold(n_splits=cv_splits, shuffle=True, random_state=42)
    accs, f1s, aucs = [], [], []
    for train_idx, val_idx in skf.split(X, y):
        X_tr, X_val = X.iloc[train_idx], X.iloc[val_idx]
        y_tr, y_val = y.iloc[train_idx], y.iloc[val_idx]

        # Scale only for linear model; trees handle raw
        if isinstance(model, LogisticRegression):
            scaler = StandardScaler()
            X_tr_s = scaler.fit_transform(X_tr)
            X_val_s = scaler.transform(X_val)
            model.fit(X_tr_s, y_tr)
            y_proba = model.predict_proba(X_val_s)[:, 1]
        elif isinstance(model, xgb.XGBClassifier):
            _fit_xgb_with_early_stopping(model, X_tr, y_tr, X_val, y_val)
            y_proba = model.predict_proba(X_val)[:, 1]
        elif isinstance(model, lgb.LGBMClassifier):
            model.set_params(n_estimators=300, learning_rate=0.05, reg_alpha=0.5, reg_lambda=1.0,
                             subsample=0.9, colsample_bytree=0.9, max_depth=-1, random_state=42)
            try:
                model.fit(X_tr, y_tr, eval_set=[(X_val, y_val)], eval_metric='logloss',
                          callbacks=[lgb.early_stopping(stopping_rounds=30, verbose=False)])
            except Exception:
                model.fit(X_tr, y_tr)
            y_proba = model.predict_proba(X_val)[:, 1]
        else:
            model.fit(X_tr, y_tr)
            y_proba = model.predict_proba(X_val)[:, 1]

        y_pred = (y_proba >= 0.5).astype(int)
        accs.append(accuracy_score(y_val, y_pred))
        f1s.append(f1_score(y_val, y_pred))
        try:
            aucs.append(roc_auc_score(y_val, y_proba))
        except ValueError:
            aucs.append(np.nan)

    return {
        'accuracy': float(np.nanmean(accs)),
        'f1': float(np.nanmean(f1s)),
        'roc_auc': float(np.nanmean(aucs)),
    }


def evaluate_overfit_gap(model, X: pd.DataFrame, y: pd.Series) -> float:
    X_tr, X_val, y_tr, y_val = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    if isinstance(model, LogisticRegression):
        scaler = StandardScaler()
        X_tr_s = scaler.fit_transform(X_tr)
        X_val_s = scaler.transform(X_val)
        model.fit(X_tr_s, y_tr)
        y_pred_tr = model.predict(X_tr_s)
        y_pred_val = model.predict(X_val_s)
    elif isinstance(model, xgb.XGBClassifier):
        _fit_xgb_with_early_stopping(model, X_tr, y_tr, X_val, y_val)
        y_pred_tr = (model.predict_proba(X_tr)[:, 1] >= 0.5).astype(int)
        y_pred_val = (model.predict_proba(X_val)[:, 1] >= 0.5).astype(int)
    elif isinstance(model, lgb.LGBMClassifier):
        model.set_params(n_estimators=300, learning_rate=0.05, reg_alpha=0.5, reg_lambda=1.0,
                         subsample=0.9, colsample_bytree=0.9, max_depth=-1, random_state=42)
        try:
            model.fit(X_tr, y_tr, eval_set=[(X_val, y_val)], eval_metric='logloss',
                      callbacks=[lgb.early_stopping(stopping_rounds=30, verbose=False)])
        except Exception:
            model.fit(X_tr, y_tr)
        y_pred_tr = (model.predict_proba(X_tr)[:, 1] >= 0.5).astype(int)
        y_pred_val = (model.predict_proba(X_val)[:, 1] >= 0.5).astype(int)
    else:
        model.fit(X_tr, y_tr)
        y_pred_tr = model.predict(X_tr)
        y_pred_val = model.predict(X_val)

    train_acc = accuracy_score(y_tr, y_pred_tr)
    val_acc = accuracy_score(y_val, y_pred_val)
    return float((train_acc - val_acc) * 100.0)  # percentage points


def correlation_filter(X: pd.DataFrame, y: pd.Series, threshold: float = 0.05) -> List[str]:
    corrs = {}
    for col in X.columns:
        try:
            corrs[col] = abs(np.corrcoef(X[col], y)[0, 1])
        except Exception:
            corrs[col] = 0.0
    kept = [c for c, v in corrs.items() if v >= threshold and not np.isnan(v)]
    return kept


def select_k_best(X: pd.DataFrame, y: pd.Series, k: int) -> List[str]:
    selector = SelectKBest(score_func=f_classif, k=min(k, X.shape[1]))
    selector.fit(X, y)
    mask = selector.get_support()
    return X.columns[mask].tolist()


def model_based_importance(X: pd.DataFrame, y: pd.Series, top_k: int) -> Dict[str, float]:
    importances: Dict[str, float] = {c: 0.0 for c in X.columns}

    rf = RandomForestClassifier(n_estimators=400, max_depth=None, random_state=42, n_jobs=-1)
    rf.fit(X, y)
    rf_imp = rf.feature_importances_

    xgb_clf = xgb.XGBClassifier(n_estimators=400, max_depth=5, learning_rate=0.05, subsample=0.9, colsample_bytree=0.9, reg_alpha=0.5, reg_lambda=1.0, random_state=42, eval_metric='logloss')
    xgb_clf.fit(X, y)
    xgb_imp = xgb_clf.feature_importances_

    lgb_clf = lgb.LGBMClassifier(n_estimators=500, learning_rate=0.05, subsample=0.9, colsample_bytree=0.9, reg_alpha=0.5, reg_lambda=1.0, random_state=42)
    lgb_clf.fit(X, y)
    lgb_imp = lgb_clf.feature_importances_

    for i, col in enumerate(X.columns):
        importances[col] = float(rf_imp[i]) + float(xgb_imp[i]) + float(lgb_imp[i])

    # Normalize
    total = sum(importances.values()) or 1.0
    for k in importances:
        importances[k] /= total

    # Keep only top_k entries in the return dict (sorted)
    sorted_items = sorted(importances.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
    return dict(sorted_items)


def aggregate_top_features(X: pd.DataFrame, y: pd.Series, corr_thresh: float, kbest_k: int, top_k: int) -> Tuple[List[str], pd.DataFrame]:
    kept_corr = correlation_filter(X, y, threshold=corr_thresh)
    X_corr = X[kept_corr] if kept_corr else X

    kbest_cols = select_k_best(X_corr, y, k=kbest_k)
    X_kbest = X_corr[kbest_cols] if kbest_cols else X_corr

    model_imp = model_based_importance(X_kbest, y, top_k=top_k)

    # Combine: take top_k from model_imp directly
    selected = list(model_imp.keys())

    # Build importance table
    table = pd.DataFrame({
        'feature': list(model_imp.keys()),
        'importance': list(model_imp.values()),
    }).sort_values('importance', ascending=False).reset_index(drop=True)

    return selected, table


def evaluate_before_after(X: pd.DataFrame, y: pd.Series, selected_cols: List[str]) -> Tuple[Dict[str, Dict[str, float]], Dict[str, Dict[str, float]]]:
    models = {
        'LogReg': LogisticRegression(max_iter=2000, solver='saga', penalty='elasticnet', l1_ratio=0.3, C=0.8, n_jobs=-1, random_state=42),
        'XGBoost': xgb.XGBClassifier(),
        'LightGBM': lgb.LGBMClassifier(),
        'RandomForest': RandomForestClassifier(n_estimators=400, random_state=42, n_jobs=-1),
    }

    metrics_before: Dict[str, Dict[str, float]] = {}
    metrics_after: Dict[str, Dict[str, float]] = {}

    for name, model in models.items():
        metrics_before[name] = evaluate_model_cv(model, X, y, cv_splits=5)
        gap = evaluate_overfit_gap(model, X, y)
        metrics_before[name]['overfit_gap_pct'] = gap

        X_sel = X[selected_cols]
        metrics_after[name] = evaluate_model_cv(model, X_sel, y, cv_splits=5)
        gap_after = evaluate_overfit_gap(model, X_sel, y)
        metrics_after[name]['overfit_gap_pct'] = gap_after

    return metrics_before, metrics_after


def print_metrics_table(title: str, metrics: Dict[str, Dict[str, float]]):
    print(title)
    print("model,accuracy,f1,roc_auc,overfit_gap_pct")
    for name, m in metrics.items():
        print(f"{name},{m.get('accuracy', np.nan):.4f},{m.get('f1', np.nan):.4f},{m.get('roc_auc', np.nan):.4f},{m.get('overfit_gap_pct', np.nan):.2f}")
    print()


def main(top_k: int = 25, corr_thresh: float = 0.05):
    print("Loading dataset...")
    X, y = build_dataset()
    print(f"Dataset: {X.shape[0]} samples, {X.shape[1]} features")

    # Determine k for SelectKBest dynamically
    kbest_k = min(max(10, int(np.sqrt(X.shape[1]) * 3)), X.shape[1])

    print("Selecting features (correlation -> KBest -> model importances)...")
    selected_cols, importance_table = aggregate_top_features(X, y, corr_thresh=corr_thresh, kbest_k=kbest_k, top_k=top_k)

    # Save selected features
    os.makedirs('data/processed', exist_ok=True)
    with open('data/processed/selected_features.json', 'w', encoding='utf-8') as f:
        json.dump({'selected_features': selected_cols}, f, indent=2, ensure_ascii=False)

    print("Top features (by aggregated model importances):")
    print("rank,feature,importance")
    for i, row in importance_table.iterrows():
        print(f"{i+1},{row['feature']},{row['importance']:.6f}")

    # Evaluate before/after
    print("\nEvaluating models (before vs after feature selection)...")
    metrics_before, metrics_after = evaluate_before_after(X, y, selected_cols)

    print_metrics_table("Before feature selection:", metrics_before)
    print_metrics_table("After feature selection:", metrics_after)

    # Summary deltas
    print("Summary (delta after - before):")
    print("model,Δaccuracy,Δf1,Δroc_auc,Δoverfit_gap_pct")
    for name in metrics_before.keys():
        da = metrics_after[name]['accuracy'] - metrics_before[name]['accuracy']
        df1 = metrics_after[name]['f1'] - metrics_before[name]['f1']
        dauc = metrics_after[name]['roc_auc'] - metrics_before[name]['roc_auc']
        dgap = metrics_after[name]['overfit_gap_pct'] - metrics_before[name]['overfit_gap_pct']
        print(f"{name},{da:.4f},{df1:.4f},{dauc:.4f},{dgap:.2f}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--top_k', type=int, default=25)
    parser.add_argument('--corr_thresh', type=float, default=0.05)
    args = parser.parse_args()

    main(top_k=args.top_k, corr_thresh=args.corr_thresh)
