import os
import json
from datetime import datetime
from typing import Dict, Any

import numpy as np
import pandas as pd


def utcnow() -> str:
    return datetime.utcnow().isoformat()


def load_csv_safe(path: str) -> pd.DataFrame:
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def engineer_features(matches_df: pd.DataFrame, players_df: pd.DataFrame) -> pd.DataFrame:
    df = matches_df.copy()
    # Ensure datetime
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
    # Odds features
    if "home_odds" in df.columns and "away_odds" in df.columns:
        def implied(x):
            try:
                x = float(x)
                if x <= 0:
                    return np.nan
                return 1.0 / x
            except Exception:
                return np.nan
        df["home_implied"] = df["home_odds"].apply(implied)
        df["away_implied"] = df["away_odds"].apply(implied)
        df["implied_delta"] = df["home_implied"] - df["away_implied"]
    else:
        df["home_implied"] = np.nan
        df["away_implied"] = np.nan
        df["implied_delta"] = np.nan
    # Team stats aggregation (basic means from players)
    if not players_df.empty and "team" in players_df.columns:
        num_cols = players_df.select_dtypes(include=["number"]).columns.tolist()
        if num_cols:
            per_team = players_df.groupby("team")[num_cols].mean().reset_index()
            per_team_home = per_team.add_prefix("home_stat_")
            per_team_home = per_team_home.rename(columns={"home_stat_team": "home_abbr"})
            per_team_away = per_team.add_prefix("away_stat_")
            per_team_away = per_team_away.rename(columns={"away_stat_team": "away_abbr"})
            df = df.merge(per_team_home, how="left", on="home_abbr")
            df = df.merge(per_team_away, how="left", on="away_abbr")
    # Simple rest feature placeholder (NA)
    df["rest_days_home"] = np.nan
    df["rest_days_away"] = np.nan
    # Label placeholders for training compatibility (not used now)
    df["target_home_win"] = np.nan
    df["target_over_161_5"] = np.nan
    return df


def save_feature_store(df: pd.DataFrame, meta: Dict[str, Any]) -> Dict[str, str]:
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    base = os.path.join("models", "feature_store", f"v{ts}")
    os.makedirs(base, exist_ok=True)
    data_path = os.path.join(base, "features.parquet")
    meta_path = os.path.join(base, "metadata.json")
    csv_fallback = os.path.join(base, "features.csv")
    try:
        df.to_parquet(data_path, index=False)
        written = data_path
    except Exception:
        df.to_csv(csv_fallback, index=False)
        written = csv_fallback
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return {"features": written, "metadata": meta_path}


def main() -> None:
    os.makedirs("logs", exist_ok=True)
    matches_path_csv = os.path.join("data", "matches_enriched.csv")
    players_path_csv = os.path.join("data", "players_enriched.csv")
    matches = load_csv_safe(matches_path_csv)
    players = load_csv_safe(players_path_csv)
    feats = engineer_features(matches, players)
    meta = {
        "created_at": utcnow(),
        "source_matches": matches_path_csv,
        "source_players": players_path_csv,
        "num_rows": int(len(feats)),
        "columns": feats.columns.tolist(),
    }
    paths = save_feature_store(feats, meta)
    print(json.dumps({"feature_store": paths, "rows": meta["num_rows"]}))


if __name__ == "__main__":
    main()





