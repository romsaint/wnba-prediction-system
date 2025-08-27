#!/usr/bin/env python3
"""
Economic backtester for CV predictions.

Inputs:
- reports/cv/preds.csv with columns: date, season, home_team, away_team, target (1 if home wins), proba_home_win
- data/raw/odds_*.json (cached TheOddsAPI responses saved by the pipeline)

Process:
- Merge cached odds by (date, home_team, away_team) using TEAM_NAME_MAP normalization
- Compute implied probabilities and simulate fractional Kelly (0.25) bankroll
- Output summary JSON with ROI, hit rate, drawdown; CSV with per-bet logs

If odds are unavailable, the script still writes a summary explaining the absence.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any, List

import pandas as pd
import numpy as np


def implied_prob(decimal_odds: float) -> float:
    return 1.0 / decimal_odds if decimal_odds and decimal_odds > 1.0 else np.nan


def fractional_kelly(p: float, b: float, fraction: float = 0.25) -> float:
    # b is net odds (decimal - 1)
    edge = p * b - (1 - p)
    f_star = edge / b if b > 0 else 0.0
    return max(0.0, f_star) * fraction


def load_preds() -> pd.DataFrame:
    path = Path('reports') / 'cv' / 'preds.csv'
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def _load_team_map() -> Dict[str, str]:
    try:
        mpath = Path('src') / 'team_name_map.json'
        if mpath.exists():
            with mpath.open('r', encoding='utf-8') as f:
                mp = json.load(f)
                return {str(k).lower(): str(v) for k, v in mp.items()}
    except Exception:
        pass
    return {}


def _normalize(name: str, team_map: Dict[str, str]) -> str:
    if not isinstance(name, str):
        return str(name)
    n = name.strip()
    return team_map.get(n.lower(), n)


def _iter_odds_files() -> List[Path]:
    raw_dir = Path('data') / 'raw'
    if not raw_dir.exists():
        return []
    return sorted(raw_dir.glob('odds_*.json'))


def load_historical_odds() -> pd.DataFrame:
    files = _iter_odds_files()
    if not files:
        return pd.DataFrame()
    rows: List[Dict[str, Any]] = []
    for fp in files:
        try:
            with fp.open('r', encoding='utf-8') as f:
                data = json.load(f)
            # Expect list of events
            for ev in (data if isinstance(data, list) else []):
                home = ev.get('home_team')
                away = ev.get('away_team')
                dt = ev.get('commence_time') or ev.get('commence_time_utc')
                home_odds = np.nan
                away_odds = np.nan
                for bk in ev.get('bookmakers', []):
                    for market in bk.get('markets', []):
                        if market.get('key') == 'h2h':
                            for out in market.get('outcomes', []):
                                price = out.get('price')
                                if isinstance(price, (int, float)):
                                    if out.get('name') == home:
                                        home_odds = float(price)
                                    elif out.get('name') == away:
                                        away_odds = float(price)
                rows.append({
                    'date': str(dt)[:10] if dt else None,
                    'home_team_full': home,
                    'away_team_full': away,
                    'home_decimal_odds': home_odds,
                    'away_decimal_odds': away_odds
                })
        except Exception:
            # Skip unreadable file silently
            continue
    return pd.DataFrame(rows)


def main() -> None:
    preds = load_preds()
    out_dir = Path('reports') / 'economics'
    out_dir.mkdir(parents=True, exist_ok=True)
    if preds.empty:
        with (out_dir / 'summary.json').open('w', encoding='utf-8') as f:
            json.dump({'status': 'no_predictions'}, f, indent=2, ensure_ascii=False)
        print('no_predictions')
        return

    team_map = _load_team_map()
    odds_df = load_historical_odds()

    # Base model bet-side/confidence
    preds['bet_side'] = np.where(preds['proba_home_win'] >= 0.5, 'home', 'away')
    preds['model_conf'] = np.where(preds['bet_side'] == 'home', preds['proba_home_win'], 1 - preds['proba_home_win'])

    # Attempt to merge odds by normalized names and date
    if not odds_df.empty and {'date','home_team','away_team'}.issubset(preds.columns):
        tmp = preds.copy()
        tmp['date_key'] = tmp['date'].astype(str).str[:10]
        tmp['home_team_full'] = tmp['home_team'].apply(lambda x: _normalize(str(x), team_map))
        tmp['away_team_full'] = tmp['away_team'].apply(lambda x: _normalize(str(x), team_map))
        merged = tmp.merge(
            odds_df,
            how='left',
            left_on=['date_key','home_team_full','away_team_full'],
            right_on=['date','home_team_full','away_team_full']
        )
        preds = merged
    else:
        preds = preds.assign(home_decimal_odds=np.nan, away_decimal_odds=np.nan)

    # Compute implied probs and simulate fractional Kelly (0.25)
    preds['decimal_odds'] = np.where(
        preds['bet_side'] == 'home', preds['home_decimal_odds'], preds['away_decimal_odds']
    )
    preds['implied_prob'] = preds['decimal_odds'].apply(implied_prob)
    preds['kelly_fraction'] = preds.apply(
        lambda r: fractional_kelly(r['model_conf'], (r['decimal_odds'] - 1.0) if pd.notna(r['decimal_odds']) else 0.0, 0.25),
        axis=1
    )

    bankroll = 1000.0
    stakes: List[float] = []
    pnl_list: List[float] = []
    b_before: List[float] = []
    b_after: List[float] = []
    wins = 0
    bets_count = 0
    max_drawdown = 0.0
    peak = bankroll

    for _, r in preds.iterrows():
        b_before.append(bankroll)
        dec = r.get('decimal_odds')
        if not pd.isna(dec) and dec and dec > 1.0 and r['kelly_fraction'] > 0.0:
            stake = bankroll * float(r['kelly_fraction'])
            bets_count += 1
            # Resolve outcome based on target (1 => home win)
            if (r['bet_side'] == 'home' and int(r.get('target', 0)) == 1) or (r['bet_side'] == 'away' and int(r.get('target', 0)) == 0):
                profit = stake * (float(dec) - 1.0)
                wins += 1
            else:
                profit = -stake
            bankroll += profit
            pnl = profit
        else:
            stake = 0.0
            pnl = 0.0
        stakes.append(stake)
        pnl_list.append(pnl)
        peak = max(peak, bankroll)
        drawdown = (peak - bankroll) / peak if peak > 0 else 0.0
        max_drawdown = max(max_drawdown, drawdown)
        b_after.append(bankroll)

    preds['stake'] = stakes
    preds['pnl'] = pnl_list
    preds['bankroll_before'] = b_before
    preds['bankroll_after'] = b_after

    roi = (bankroll - 1000.0) / 1000.0 if bets_count > 0 else None
    hit_rate = (wins / bets_count) if bets_count > 0 else None
    summary = {
        'bets': int(bets_count),
        'roi': roi,
        'hit_rate': hit_rate,
        'max_drawdown': float(max_drawdown) if bets_count > 0 else None,
        'note': 'Merged with cached odds when available.' if bets_count > 0 else 'No usable odds matched; ensure raw odds caches exist.'
    }

    preds.to_csv(out_dir / 'bets.csv', index=False)
    with (out_dir / 'summary.json').open('w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()


