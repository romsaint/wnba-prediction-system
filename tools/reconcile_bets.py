#!/usr/bin/env python3
import re
import json
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple


TEAM_ALIASES = {
    # short -> full
    "Aces": "Las Vegas Aces",
    "Dream": "Atlanta Dream",
    "Sun": "Connecticut Sun",
    "Liberty": "New York Liberty",
    "Sky": "Chicago Sky",
    "Fever": "Indiana Fever",
    "Mystics": "Washington Mystics",
    "Sparks": "Los Angeles Sparks",
    "Storm": "Seattle Storm",
    "Lynx": "Minnesota Lynx",
    "Wings": "Dallas Wings",
    "Mercury": "Phoenix Mercury",
    "Valkyries": "Golden State Valkyries",
}


def normalize_team(name: str) -> str:
    if not isinstance(name, str):
        return str(name)
    n = name.strip()
    # direct alias mapping
    if n in TEAM_ALIASES:
        return TEAM_ALIASES[n]
    # if already full
    if any(n.lower() in v.lower() for v in TEAM_ALIASES.values()):
        # choose the canonical full name containing n
        for v in TEAM_ALIASES.values():
            if n.lower() == v.lower() or n.lower() in v.lower() or v.lower() in n.lower():
                return v
    return n


def parse_all_stat(path: Path) -> Optional[Dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None

    # Match line: **Match**: Team A vs Team B
    m_match = re.search(r"\*\*Match\*\*:\s*(.+?)\s+vs\s+(.+)", text)
    if not m_match:
        return None
    home_raw = m_match.group(1).strip()
    away_raw = m_match.group(2).strip()

    # Date
    m_date = re.search(r"\*\*Date\*\*:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", text)
    date_str = m_date.group(1) if m_date else None

    # Moneyline section: lines like '**Atlanta Dream**: 3.15'
    odds: Dict[str, float] = {}
    for line in text.splitlines():
        line = line.strip()
        m = re.match(r"\*\*(.+?)\*\*:\s*([0-9]+\.?[0-9]*)$", line)
        if m:
            tname = normalize_team(m.group(1))
            try:
                odds[tname] = float(m.group(2))
            except Exception:
                pass

    home = normalize_team(home_raw)
    away = normalize_team(away_raw)
    home_odds = odds.get(home)
    away_odds = odds.get(away)

    return {
        "home_team": home,
        "away_team": away,
        "date": date_str,
        "home_odds": home_odds,
        "away_odds": away_odds,
        "source_file": str(path),
    }


def load_allstat_index(root: Path) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for sub in root.glob("*/all_stat.md"):
        rec = parse_all_stat(sub)
        if rec:
            results.append(rec)
    return results


def load_upcoming_predictions(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    # normalize team names to full
    for d in data:
        d["home_team_full"] = normalize_team(str(d.get("home_team", "")))
        d["away_team_full"] = normalize_team(str(d.get("away_team", "")))
    return data


def implied_from_decimal(odds: Optional[float]) -> Optional[float]:
    if odds is None:
        return None
    try:
        if odds <= 1.0:
            return None
        return 1.0 / float(odds)
    except Exception:
        return None


def normalize_overround(p1: Optional[float], p2: Optional[float]) -> Tuple[Optional[float], Optional[float]]:
    if p1 is None or p2 is None:
        return (p1, p2)
    s = p1 + p2
    if s and s > 0:
        return (p1 / s, p2 / s)
    return (p1, p2)


def kelly_fraction(p: float, dec_odds: float) -> float:
    b = dec_odds - 1.0
    if b <= 0:
        return 0.0
    q = 1.0 - p
    f = (b * p - q) / b
    return max(0.0, f)


def main() -> None:
    upc_dir = Path("reports/predictions")
    bets_dir = Path("reports/betting")
    upc_path = upc_dir / "upcoming.json"
    allstat_root = Path("reports/upcoming")
    bets_dir.mkdir(parents=True, exist_ok=True)

    preds = load_upcoming_predictions(upc_path)
    allstats = load_allstat_index(allstat_root)

    # Build index for joining
    def key(home: str, away: str) -> str:
        return f"{normalize_team(home).lower()}|{normalize_team(away).lower()}"

    idx_all: Dict[str, Dict[str, Any]] = {}
    for r in allstats:
        idx_all[key(r["home_team"], r["away_team"])] = r

    rows: List[Dict[str, Any]] = []
    for p in preds:
        hk = key(p.get("home_team_full", ""), p.get("away_team_full", ""))
        match = idx_all.get(hk)
        if not match:
            # try swapped
            hk2 = key(p.get("away_team_full", ""), p.get("home_team_full", ""))
            match = idx_all.get(hk2)
            swapped = True
        else:
            swapped = False
        if not match:
            continue

        ph = float(p.get("proba_home_win", 0.0))
        if swapped:
            # align probabilities to all_stat home
            ph = 1.0 - ph

        oh = match.get("home_odds")
        oa = match.get("away_odds")
        ih = implied_from_decimal(oh)
        ia = implied_from_decimal(oa)
        ih, ia = normalize_overround(ih, ia)

        edge_home = None if ih is None else ph - ih
        edge_away = None if ia is None else (1.0 - ph) - ia

        kelly_home = kelly_fraction(ph, oh) if (oh and edge_home is not None and edge_home > 0) else 0.0
        kelly_away = kelly_fraction(1.0 - ph, oa) if (oa and edge_away is not None and edge_away > 0) else 0.0

        rec = {
            "date_all_stat": match.get("date"),
            "date_pred": p.get("date"),
            "home_team": match.get("home_team"),
            "away_team": match.get("away_team"),
            "model_probability_home": round(ph, 3),
            "home_odds": oh,
            "away_odds": oa,
            "implied_home": round(ih, 3) if ih is not None else None,
            "implied_away": round(ia, 3) if ia is not None else None,
            "edge_home": round(edge_home, 3) if edge_home is not None else None,
            "edge_away": round(edge_away, 3) if edge_away is not None else None,
            "kelly_home": round(kelly_home, 3),
            "kelly_away": round(kelly_away, 3),
            "source_all_stat": match.get("source_file"),
        }
        rows.append(rec)

    # Write markdown
    md = ["# Reconciled Betting Recommendations (aligned with all_stat.md)", ""]
    if not rows:
        md.append("No matches reconciled.")
    else:
        md.append("| Date (all_stat) | Match | Model P(home) | Odds H | Odds A | Impl H | Impl A | Edge H | Edge A | Kelly H | Kelly A |")
        md.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for r in rows:
            match_str = f"{r['home_team']} vs {r['away_team']}"
            md.append(
                f"| {r['date_all_stat'] or ''} | {match_str} | {r['model_probability_home']:.3f} | "
                f"{(r['home_odds'] or float('nan')):.2f} | {(r['away_odds'] or float('nan')):.2f} | "
                f"{(r['implied_home'] if r['implied_home'] is not None else float('nan')):.3f} | "
                f"{(r['implied_away'] if r['implied_away'] is not None else float('nan')):.3f} | "
                f"{(r['edge_home'] if r['edge_home'] is not None else float('nan')):.3f} | "
                f"{(r['edge_away'] if r['edge_away'] is not None else float('nan')):.3f} | "
                f"{r['kelly_home']:.3f} | {r['kelly_away']:.3f} |")

        # Top positive edge bets summary (> 0.03 edge)
        md.append("\n## Top Recommendations (edge > 3%)\n")
        for r in rows:
            side = None
            edge = None
            kelly = 0.0
            if r["edge_home"] is not None and r["edge_home"] > 0.03:
                side = "HOME"
                edge = r["edge_home"]
                kelly = r["kelly_home"]
            if r["edge_away"] is not None and (edge is None or r["edge_away"] > edge) and r["edge_away"] > 0.03:
                side = "AWAY"
                edge = r["edge_away"]
                kelly = r["kelly_away"]
            if side:
                md.append(f"- {r['home_team']} vs {r['away_team']} — {side} (edge {edge:.3f}, Kelly {kelly:.3f})")

    out_path = Path("reports/betting/reconciled_bets.md")
    out_path.write_text("\n".join(md), encoding="utf-8")
    print(str(out_path))


if __name__ == "__main__":
    main()



