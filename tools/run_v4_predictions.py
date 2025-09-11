#!/usr/bin/env python3
"""Produce first WNBA-v4 predictions from real historical data.

Uses historical matches parquet to build Elo, fits logistic on Elo diff,
then scores upcoming match folders under reports/upcoming/* and writes
reports/prediction.md with probabilities and context.
"""
from __future__ import annotations

from pathlib import Path
import os
import pandas as pd
import numpy as np
from sklearn.linear_model import LogisticRegression


def build_elo(matches: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, float]]:
    m = matches.copy()
    if "date" in m.columns:
        try:
            m["date"] = pd.to_datetime(m["date"])  # type: ignore
        except Exception:
            pass
    m = m.dropna(subset=["home_points", "away_points"]).copy()
    teams = pd.unique(pd.concat([m["home_team_name"], m["away_team_name"]], ignore_index=True))
    elo: dict[str, float] = {t: 1500.0 for t in teams}
    home_elos: list[float] = []
    away_elos: list[float] = []
    for _, row in m.sort_values(["season", "date"]).iterrows():
        h = row["home_team_name"]
        a = row["away_team_name"]
        he = elo.get(h, 1500.0)
        ae = elo.get(a, 1500.0)
        home_elos.append(he)
        away_elos.append(ae)
        hp = row.get("home_points")
        ap = row.get("away_points")
        if pd.notna(hp) and pd.notna(ap):
            margin = float(hp) - float(ap)
            k = 24.0
            pe = 1.0 / (1.0 + 10 ** ((ae - he) / 400.0))
            se = 1.0 if margin > 0 else 0.0
            delta = k * (se - pe)
            elo[h] = he + delta
            elo[a] = ae - delta
    m["home_elo"] = home_elos
    m["away_elo"] = away_elos
    return m, elo


def main() -> bool:
    matches_p = Path("data/parquet/matches/wnba_real_matches.parquet")
    if not matches_p.exists():
        print("[ERROR] Missing historical matches parquet:", matches_p)
        return False
    matches = pd.read_parquet(matches_p)
    hist, elo_map = build_elo(matches)
    X = (hist["home_elo"] - hist["away_elo"]).to_numpy().reshape(-1, 1)
    y = (hist["home_points"] > hist["away_points"]).astype(int).to_numpy()
    if len(np.unique(y)) < 2:
        print("[ERROR] Not enough label diversity to train.")
        return False
    model = LogisticRegression(max_iter=1000)
    model.fit(X, y)

    upcoming_root = Path("reports/upcoming")
    matchups: list[tuple[str, str, str, Path]] = []
    if upcoming_root.exists():
        for name in sorted(os.listdir(upcoming_root)):
            d = upcoming_root / name
            if not d.is_dir():
                continue
            try:
                parts = name.split("_vs_")
                home = parts[0].replace("_", " ")
                rest = parts[1]
                away = rest.rsplit("_", 1)[0].replace("_", " ")
                date = rest.rsplit("_", 1)[1]
            except Exception:
                continue
            matchups.append((home, away, date, d))

    lines: list[str] = ["# WNBA-v4 Predictions (Elo Logistic)\n"]
    for home, away, date, mdir in matchups:
        he = elo_map.get(home, 1500.0)
        ae = elo_map.get(away, 1500.0)
        p_home = float(model.predict_proba(np.array([[he - ae]]))[:, 1])
        lines.append(f"## {home} vs {away} ({date})")
        lines.append(f"- P(home) = {p_home:.3f}, P(away) = {1.0 - p_home:.3f}")
        lines.append(f"- Elo: {home} {he:.1f} vs {away} {ae:.1f}")
        pred_md = mdir / "prediction.md"
        lines.append("- Odds context present in match report." if pred_md.exists() else "- No odds context found")
        lines.append("")

    out = Path("reports/prediction.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print("[OK] Wrote", out)
    return True


if __name__ == "__main__":
    ok = main()
    raise SystemExit(0 if ok else 1)


