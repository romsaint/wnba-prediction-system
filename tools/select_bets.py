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


def _market_implied_probs(agg: Dict[str, Any]) -> Tuple[Optional[float], Optional[float]]:
    """Return normalized market-implied probabilities (home, away) using median odds and removing overround."""
    oh = agg.get('home_med'); oa = agg.get('away_med')
    try:
        oh_f = float(oh) if oh and not math.isnan(oh) else float('nan')
        oa_f = float(oa) if oa and not math.isnan(oa) else float('nan')
    except Exception:
        return (None, None)
    if math.isnan(oh_f) or math.isnan(oa_f) or oh_f <= 1.0 or oa_f <= 1.0:
        return (None, None)
    ih = 1.0 / oh_f
    ia = 1.0 / oa_f
    overround = ih + ia
    if overround <= 0:
        return (None, None)
    return (ih / overround, ia / overround)


def build_bet_table(preds: pd.DataFrame, odds_events: List[Dict[str, Any]], bankroll: float, kelly_scale: float,
                    max_fraction: float, min_ev: float,
                    max_odds: float = 6.5,
                    use_conservative_odds: bool = True,
                    p_blend_with_market: float = 0.7,
                    market_guard_band: float = 0.05) -> pd.DataFrame:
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
        # Compute market implied probabilities (normalized) from median odds
        mkt_home_p, mkt_away_p = _market_implied_probs(agg)
        # Evaluate both sides using guarded odds and blended probabilities
        def ev_kelly(p: float, odds: float) -> Tuple[float, float]:
            ev = p * (odds - 1.0) - (1.0 - p)
            edge = (odds - 1.0) * p - (1.0 - p)
            denom = (odds - 1.0) if odds > 1.0 else np.nan
            f = edge / denom if denom and denom > 0 else -1.0
            return ev, f
        # Home
        odds_home_best = float(agg['home_best']) if not math.isnan(agg['home_best']) else np.nan
        odds_home_med = float(agg['home_med']) if not math.isnan(agg['home_med']) else np.nan
        odds_home_used = odds_home_best
        if use_conservative_odds and not math.isnan(odds_home_med):
            odds_home_used = min(odds_home_best, odds_home_med)
        if not math.isnan(odds_home_used):
            odds_home_used = min(odds_home_used, max_odds)
        # Blend model probability with market if model is far from market by guard band
        if mkt_home_p is not None:
            diff = abs(p_home - mkt_home_p)
            p_home_eff = (p_blend_with_market * p_home + (1.0 - p_blend_with_market) * mkt_home_p) if diff > market_guard_band else p_home
        else:
            p_home_eff = p_home
        ev_h, f_h = ev_kelly(p_home_eff, odds_home_used)
        # Away
        p_away = 1.0 - p_home
        odds_away_best = float(agg['away_best']) if not math.isnan(agg['away_best']) else np.nan
        odds_away_med = float(agg['away_med']) if not math.isnan(agg['away_med']) else np.nan
        odds_away_used = odds_away_best
        if use_conservative_odds and not math.isnan(odds_away_med):
            odds_away_used = min(odds_away_best, odds_away_med)
        if not math.isnan(odds_away_used):
            odds_away_used = min(odds_away_used, max_odds)
        if mkt_away_p is not None:
            diff_a = abs(p_away - mkt_away_p)
            p_away_eff = (p_blend_with_market * p_away + (1.0 - p_blend_with_market) * mkt_away_p) if diff_a > market_guard_band else p_away
        else:
            p_away_eff = p_away
        ev_a, f_a = ev_kelly(p_away_eff, odds_away_used)
        # Choose side with higher EV
        candidates = []
        # Track whether blending applied
        home_blended = (mkt_home_p is not None and abs(p_home - mkt_home_p) > market_guard_band)
        away_blended = (mkt_away_p is not None and abs(p_away - mkt_away_p) > market_guard_band)
        if not np.isnan(odds_home_used):
            candidates.append(('home', p_home_eff, odds_home_used, ev_h, f_h, home_blended, p_home, mkt_home_p))
        if not np.isnan(odds_away_used):
            candidates.append(('away', p_away_eff, odds_away_used, ev_a, f_a, away_blended, p_away, mkt_away_p))
        if not candidates:
            continue
        side, p_side, odds_side, ev_side, f_side, blended_applied, p_model_raw, p_market_raw = max(candidates, key=lambda t: t[3])
        if ev_side < min_ev or f_side <= 0:
            continue
        kelly_f = min(max_fraction, max(0.0, f_side) * float(kelly_scale))
        stake = bankroll * kelly_f
        explanation = []
        # Diagnostics
        explanation.append(f"P_model_raw={p_model_raw:.3f}")
        if p_market_raw is not None:
            explanation.append(f"P_mkt={p_market_raw:.3f}")
        if blended_applied:
            explanation.append(f"P_blended_used={p_side:.3f}")
            explanation.append("FLAGGED:model_vs_market_divergence")
        explanation.append(f"odds_used={odds_side:.2f}")
        best_key = 'home_best' if side == 'home' else 'away_best'
        med_key = 'home_med' if side == 'home' else 'away_med'
        if not math.isnan(agg.get(best_key, float('nan'))):
            explanation.append(f"best={agg[best_key]:.2f}")
        med_key = 'home_med' if side == 'home' else 'away_med'
        if not math.isnan(agg.get(med_key, float('nan'))):
            explanation.append(f"median={agg[med_key]:.2f}")
        if odds_side >= max_odds:
            explanation.append(f"capped_at={max_odds:.2f}")
        explanation.append(f"EV={ev_side:.3f}; Kelly={kelly_f:.3f}")
        selected_team = home if side == 'home' else away
        # Build human-readable reasons using available diffs from predictions file when present
        reasons: List[str] = []
        # Pull auxiliary signals if predictions dataframe carried them
        elo_home_win_prob = float(r.get('elo_home_win_prob')) if 'elo_home_win_prob' in preds.columns else float('nan')
        elo_diff = float(r.get('elo_rating_diff')) if 'elo_rating_diff' in preds.columns else float('nan')
        r5 = float(r.get('rolling_5_win_rate_diff')) if 'rolling_5_win_rate_diff' in preds.columns else float('nan')
        r10 = float(r.get('rolling_10_win_rate_diff')) if 'rolling_10_win_rate_diff' in preds.columns else float('nan')
        ewm = float(r.get('ewm_win_rate_diff')) if 'ewm_win_rate_diff' in preds.columns else float('nan')
        rest = float(r.get('rest_days_diff')) if 'rest_days_diff' in preds.columns else float('nan')
        # Map diffs to the selected side perspective
        def side_signed(val: float, for_side: str) -> float:
            if math.isnan(val):
                return val
            return val if for_side == 'home' else -val
        if not math.isnan(elo_diff):
            reasons.append(f"Elo edge {side_signed(elo_diff, side):+.0f}")
        if not math.isnan(elo_home_win_prob):
            reasons.append(f"Elo P(home)={elo_home_win_prob:.2f}")
        if not math.isnan(r5):
            reasons.append(f"Form(5) diff {side_signed(r5, side):+.2f}")
        if not math.isnan(r10):
            reasons.append(f"Form(10) diff {side_signed(r10, side):+.2f}")
        if not math.isnan(ewm):
            reasons.append(f"Momentum diff {side_signed(ewm, side):+.2f}")
        if not math.isnan(rest):
            reasons.append(f"Rest diff {side_signed(rest, side):+.0f}d")
        if reasons:
            explanation.append(' | '.join(reasons))
        rows.append({
            'date': date,
            'match': f"{home} vs {away}",
            'side': side,
            'team': selected_team,
            'p': p_side,
            'odds_best': agg.get(best_key),
            'odds_med': agg.get('home_med' if side=='home' else 'away_med'),
            'odds_used': odds_side,
            'ev': ev_side,
            'kelly_fraction': kelly_f,
            'stake': stake,
            'p_model_raw': p_model_raw,
            'p_market': p_market_raw,
            'flagged': bool(blended_applied),
            'h2h_last10_total': r.get('h2h_last10_total'),
            'h2h_last10_home_wins': r.get('h2h_last10_home_wins'),
            'h2h_last10_away_wins': r.get('h2h_last10_away_wins'),
            'h2h_last10_avg_margin': r.get('h2h_last10_avg_margin'),
            'h2h_last10_preview': r.get('h2h_last10_preview'),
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
    parser.add_argument('--max-odds', type=float, default=6.5, help='cap decimal odds to this maximum')
    parser.add_argument('--no-conservative-odds', action='store_true', help='use best odds only (no median cap)')
    parser.add_argument('--p-blend', type=float, default=0.7, help='weight for model prob when blending with market (0-1)')
    parser.add_argument('--market-guard-band', type=float, default=0.05, help='only blend if |model-market| exceeds this')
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
    try:
        odds_events = fetch_moneyline_odds(api, sport_key=args.sport)
    except Exception:
        odds_events = []
    table = build_bet_table(
        preds_df,
        odds_events,
        bankroll=args.bankroll,
        kelly_scale=args.kelly_scale,
        max_fraction=args.max_fraction,
        min_ev=args.min_ev,
        max_odds=args.max_odds,
        use_conservative_odds=not args.no_conservative_odds,
        p_blend_with_market=max(0.0, min(1.0, args.p_blend)),
        market_guard_band=max(0.0, args.market_guard_band),
    )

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
        f.write('| date | match | side | team | p | odds_used | odds_best | odds_med | ev | kelly_fraction | stake | flagged | H2H last10 (H-A, margin) | explanation |\n')
        f.write('|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|\n')
        for _, r in table.iterrows():
            h2h_summary = ''
            try:
                if pd.notna(r.get('h2h_last10_total')) and int(r.get('h2h_last10_total')) > 0:
                    h2h_summary = f"{int(r.get('h2h_last10_home_wins', 0))}-{int(r.get('h2h_last10_away_wins', 0))}, avg margin {float(r.get('h2h_last10_avg_margin', 0)):.1f}"
                    preview = r.get('h2h_last10_preview')
                    if isinstance(preview, str) and preview:
                        h2h_summary += f" | {preview}"
            except Exception:
                pass
            f.write(f"| {r['date']} | {r['match']} | {r['side']} | {r['team']} | {r['p']:.3f} | {r['odds_used']:.2f} | {r['odds_best'] if not pd.isna(r['odds_best']) else ''} | {r['odds_med'] if not pd.isna(r['odds_med']) else ''} | {r['ev']:.3f} | {r['kelly_fraction']:.3f} | {r['stake']:.2f} | {('YES' if r['flagged'] else '')} | {h2h_summary} | {r['explanation']} |\n")

    print(str(csv_path))


if __name__ == '__main__':
    main()


