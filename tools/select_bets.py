#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

# Ensure src is importable when running from tools/
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from src.providers.theoddsapi_client import TheOddsApiClient  # type: ignore


def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def _to_decimal(offer: Dict[str, Any]) -> Optional[float]:
    # Try 'price' as decimal first
    v = offer.get('price')
    if isinstance(v, (int, float)) and v > 0:
        return float(v)
    # Fallback to american odds
    am = offer.get('american') or offer.get('odds_american')
    try:
        am = float(am)
    except Exception:
        return None
    if am > 0:
        return 1.0 + (100.0 / am)
    if am < 0:
        return 1.0 + (-am / 100.0)
    return None


def _normalize(name: Any) -> str:
    return str(name).strip().lower()


def _team_match(event_team: str, pred_team: str) -> bool:
    a = _normalize(event_team)
    b = _normalize(pred_team)
    return a == b or a in b or b in a


def fetch_moneyline_odds(api: TheOddsApiClient, sport_key: str = 'basketball_wnba') -> List[Dict[str, Any]]:
    params = {
        'markets': 'h2h',
        'regions': 'us,eu,uk',
        'oddsFormat': 'decimal',
        'dateFormat': 'iso',
    }
    data = api.get_odds(sport_key, params=params, use_cache=False)
    # If cached wrapper structure used, unwrap
    if isinstance(data, dict) and 'data' in data:
        data = data['data']
    return data or []


def _aggregate_odds(ev: Dict[str, Any]) -> Dict[str, Any]:
    """Compute best and median decimal odds for both sides from event structure."""
    home = ev.get('home_team'); away = ev.get('away_team')
    home_odds: List[float] = []
    away_odds: List[float] = []
    home_books: List[str] = []
    away_books: List[str] = []
    for bk in ev.get('bookmakers', []) or []:
        for mk in bk.get('markets', []) or []:
            if mk.get('key') != 'h2h':
                continue
            for oc in mk.get('outcomes', []) or []:
                dec = _to_decimal(oc)
                if not dec:
                    continue
                nm = oc.get('name')
                if isinstance(nm, str):
                    if _team_match(nm, home):
                        home_odds.append(float(dec)); home_books.append(bk.get('title') or bk.get('key'))
                    elif _team_match(nm, away):
                        away_odds.append(float(dec)); away_books.append(bk.get('title') or bk.get('key'))
    def stats(vals: List[float]) -> Tuple[float, float]:
        if not vals:
            return (float('nan'), float('nan'))
        arr = np.array(vals, dtype=float)
        return (float(np.nanmedian(arr)), float(np.nanmax(arr)))
    home_med, home_best = stats(home_odds)
    away_med, away_best = stats(away_odds)
    return {
        'home_med': home_med,
        'home_best': home_best,
        'away_med': away_med,
        'away_best': away_best,
        'home_any_book': home_books[0] if home_books else None,
        'away_any_book': away_books[0] if away_books else None,
    }


def build_bet_table(preds: pd.DataFrame, odds_events: List[Dict[str, Any]], bankroll: float, kelly_scale: float,
                    max_fraction: float, min_ev: float) -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    for _, r in preds.iterrows():
        p_home = float(r['proba_home_win'])
        home = r['home_team']
        away = r['away_team']
        date = r.get('date')
        # find matching event
        match_ev = None
        for ev in odds_events:
            ev_home = ev.get('home_team'); ev_away = ev.get('away_team')
            if isinstance(ev_home, str) and isinstance(ev_away, str) and _team_match(ev_home, home) and _team_match(ev_away, away):
                match_ev = ev; break
            if isinstance(ev_home, str) and isinstance(ev_away, str) and _team_match(ev_home, away) and _team_match(ev_away, home):
                # swap
                match_ev = ev; home, away = away, home; p_home = 1.0 - p_home; break
        if not match_ev:
            continue
        agg = _aggregate_odds(match_ev)
        # Evaluate both sides using best odds
        def ev_kelly(p: float, odds: float) -> Tuple[float, float]:
            ev = p * (odds - 1.0) - (1.0 - p)
            edge = (odds - 1.0) * p - (1.0 - p)
            denom = (odds - 1.0) if odds > 1.0 else np.nan
            f = edge / denom if denom and denom > 0 else -1.0
            return ev, f
        # Home
        odds_home_best = float(agg['home_best']) if not math.isnan(agg['home_best']) else np.nan
        ev_h, f_h = ev_kelly(p_home, odds_home_best)
        # Away
        p_away = 1.0 - p_home
        odds_away_best = float(agg['away_best']) if not math.isnan(agg['away_best']) else np.nan
        ev_a, f_a = ev_kelly(p_away, odds_away_best)
        # Choose side with higher EV
        candidates = []
        if not np.isnan(odds_home_best):
            candidates.append(('home', p_home, odds_home_best, ev_h, f_h))
        if not np.isnan(odds_away_best):
            candidates.append(('away', p_away, odds_away_best, ev_a, f_a))
        if not candidates:
            continue
        side, p_side, odds_side, ev_side, f_side = max(candidates, key=lambda t: t[3])
        if ev_side < min_ev or f_side <= 0:
            continue
        kelly_f = min(max_fraction, max(0.0, f_side) * float(kelly_scale))
        stake = bankroll * kelly_f
        explanation = []
        explanation.append(f"Model P({home if side=='home' else away})={p_side:.3f} vs best odds {odds_side:.2f}")
        med_key = 'home_med' if side == 'home' else 'away_med'
        if not math.isnan(agg.get(med_key, float('nan'))):
            explanation.append(f"Median market odds {agg[med_key]:.2f}")
        explanation.append(f"EV={ev_side:.3f}; Kelly={kelly_f:.3f}")
        rows.append({
            'date': date,
            'match': f"{home} vs {away}",
            'side': side,
            'p': p_side,
            'odds_best': odds_side,
            'odds_med': agg.get('home_med' if side=='home' else 'away_med'),
            'ev': ev_side,
            'kelly_fraction': kelly_f,
            'stake': stake,
            'explanation': '; '.join(explanation),
        })
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    # Self-checks and fixes
    # 1) remove invalid/negative EV and non-positive kelly
    df = df[(df['ev'] > 0) & (df['kelly_fraction'] > 0)]
    if df.empty:
        return df
    # 2) sanity bounds
    df['kelly_fraction'] = df['kelly_fraction'].clip(lower=0.0, upper=max_fraction)
    df['stake'] = (df['kelly_fraction'] * bankroll).round(2)
    # 3) sort by EV descending
    df = df.sort_values(['ev', 'p'], ascending=[False, False]).reset_index(drop=True)
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description='Select positive EV bets using Kelly sizing.')
    parser.add_argument('--preds', type=str, default=str(Path('reports') / 'predictions' / 'upcoming.json'))
    parser.add_argument('--bankroll', type=float, default=10000.0)
    parser.add_argument('--kelly-scale', type=float, default=0.5, help='fraction of Kelly to use (e.g., 0.5 = half Kelly)')
    parser.add_argument('--max-fraction', type=float, default=0.25, help='cap on Kelly fraction per bet')
    parser.add_argument('--sport', type=str, default='basketball_wnba')
    parser.add_argument('--min-ev', type=float, default=0.01)
    args = parser.parse_args()

    preds_path = Path(args.preds)
    if not preds_path.exists():
        print('preds_missing')
        return
    with preds_path.open('r', encoding='utf-8') as f:
        preds_data = json.load(f)
    # normalize predictions
    preds_df = pd.json_normalize(preds_data)
    if preds_df.empty or 'proba_home_win' not in preds_df.columns:
        print('preds_empty')
        return

    api = TheOddsApiClient()
    odds_events = fetch_moneyline_odds(api, sport_key=args.sport)
    table = build_bet_table(preds_df, odds_events, bankroll=args.bankroll, kelly_scale=args.kelly_scale,
                            max_fraction=args.max_fraction, min_ev=args.min_ev)

    out_dir = Path('reports') / 'betting'
    ensure_dir(out_dir)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    csv_path = out_dir / f'bets_{stamp}.csv'
    md_path = out_dir / f'bets_{stamp}.md'

    if table.empty:
        # Write empty report with header
        table.to_csv(csv_path, index=False)
        with md_path.open('w', encoding='utf-8') as f:
            f.write('| match | p_home | odds_home | ev_home | kelly_fraction | stake | bookmaker |\n')
            f.write('|---|---:|---:|---:|---:|---:|---|\n')
        print(str(csv_path))
        return

    # Save CSV
    table.to_csv(csv_path, index=False)

    # Save Markdown table
    with md_path.open('w', encoding='utf-8') as f:
        f.write('| date | match | side | p | odds_best | odds_med | ev | kelly_fraction | stake | explanation |\n')
        f.write('|---|---|---|---:|---:|---:|---:|---:|---:|---|\n')
        for _, r in table.iterrows():
            f.write(f"| {r['date']} | {r['match']} | {r['side']} | {r['p']:.3f} | {r['odds_best']:.2f} | {r['odds_med'] if not pd.isna(r['odds_med']) else ''} | {r['ev']:.3f} | {r['kelly_fraction']:.3f} | {r['stake']:.2f} | {r['explanation']} |\n")

    print(str(csv_path))


if __name__ == '__main__':
    main()


