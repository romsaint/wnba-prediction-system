#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

try:
    from src.espn_manager import ESPNManager  # type: ignore
except Exception:
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))
    from src.espn_manager import ESPNManager  # type: ignore

# Try import feature engineer
try:
    from src.features import WNBAFeatureEngineer  # type: ignore
    HAS_ENGINEER = True
except Exception:
    HAS_ENGINEER = False

# Optional odds client
try:
    from src.providers.theoddsapi_client import TheOddsApiClient  # type: ignore
    HAS_ODDS = True
except Exception:
    HAS_ODDS = False


def _fallback_from_precomputed(upcoming: pd.DataFrame, feature_columns: List[str]) -> pd.DataFrame:
    feats_path = Path('data') / 'features' / 'features_all.parquet'
    try:
        base = pd.read_parquet(feats_path)
    except Exception:
        base = None
    rows: List[Dict[str, Any]] = []
    for _, r in upcoming.iterrows():
        row: Dict[str, Any] = {c: 0.0 for c in feature_columns}
        game_date = pd.to_datetime(r.get('date'), errors='coerce') if 'date' in r else None
        row['season'] = int(game_date.year) if pd.notna(game_date) else 0
        if base is not None and pd.notna(game_date):
            base = base.copy()
            base['date'] = pd.to_datetime(base['date'], errors='coerce')
            home = r.get('home_team'); away = r.get('away_team')
            hist = base[base['date'] < game_date]
            h_last = hist[(hist['home_team'] == home) | (hist['away_team'] == home)].sort_values('date').tail(1)
            a_last = hist[(hist['home_team'] == away) | (hist['away_team'] == away)].sort_values('date').tail(1)
            # Fill some core diffs if present
            def val(df: pd.DataFrame, col: str, default: float = 0.0) -> float:
                try:
                    return float(df.iloc[0][col]) if (not df.empty and col in df.columns and pd.notna(df.iloc[0][col])) else default
                except Exception:
                    return default
            if not h_last.empty and not a_last.empty:
                # Elo
                if 'elo_rating_diff' in feature_columns:
                    hr = val(h_last, 'elo_home_rating', 0.0) or val(h_last, 'elo_away_rating', 0.0)
                    ar = val(a_last, 'elo_home_rating', 0.0) or val(a_last, 'elo_away_rating', 0.0)
                    row['elo_rating_diff'] = hr - ar
                # Rolling win rates diffs
                if 'rolling_5_win_rate_diff' in feature_columns:
                    row['rolling_5_win_rate_diff'] = val(h_last, 'rolling_5_win_rate', 0.5) - val(a_last, 'rolling_5_win_rate', 0.5)
                if 'rolling_10_win_rate_diff' in feature_columns:
                    row['rolling_10_win_rate_diff'] = val(h_last, 'rolling_10_win_rate', 0.5) - val(a_last, 'rolling_10_win_rate', 0.5)
                # EWMA points diffs
                if 'ewm_pts_diff' in feature_columns:
                    hp = val(h_last, 'ewm_pts_scored', 0.0) - val(h_last, 'ewm_pts_allowed', 0.0)
                    ap = val(a_last, 'ewm_pts_scored', 0.0) - val(a_last, 'ewm_pts_allowed', 0.0)
                    row['ewm_pts_diff'] = hp - ap
                # Rest/H2H diffs
                for name in ['rest_days_diff', 'h2h_wins_diff', 'h2h_avg_pts_diff']:
                    if name in feature_columns and name in h_last.columns:
                        row[name] = val(h_last, name, 0.0)
        rows.append(row)
    X = pd.DataFrame(rows)
    return X.reindex(columns=feature_columns, fill_value=0.0)


def _build_from_clean_history(upcoming: pd.DataFrame, feature_columns: List[str]) -> pd.DataFrame:
    """Build pregame features per matchup from historical clean matches only (no cache).
    Computes rolling (3/5/10) points for/against, win rates, EWMA proxies, rest-day diffs if available.
    """
    clean_path = Path('data') / 'clean' / 'matches_clean.parquet'
    if not clean_path.exists():
        return pd.DataFrame(columns=feature_columns)
    hist = pd.read_parquet(clean_path)
    if hist.empty:
        return pd.DataFrame(columns=feature_columns)
    hist = hist.copy()
    # Normalize
    hist['date'] = pd.to_datetime(hist['date'], errors='coerce')
    # Handle score column variants
    if 'home_pts' not in hist.columns and 'home_score' in hist.columns:
        hist = hist.rename(columns={'home_score': 'home_pts'})
    if 'away_pts' not in hist.columns and 'away_score' in hist.columns:
        hist = hist.rename(columns={'away_score': 'away_pts'})
    # If scores still missing, cannot compute rolling; return empty to trigger fallback path
    if 'home_pts' not in hist.columns or 'away_pts' not in hist.columns:
        return pd.DataFrame(columns=feature_columns)
    if 'home_win' not in hist.columns:
        hist['home_win'] = (hist['home_pts'] > hist['away_pts']).astype(int)
    # Build per-team perspective
    home_view = hist[['date', 'home_team', 'away_team', 'home_pts', 'away_pts', 'home_win']].copy()
    home_view = home_view.rename(columns={'home_team': 'team', 'away_team': 'opp', 'home_pts': 'pts_for', 'away_pts': 'pts_against'})
    home_view['won'] = home_view['home_win'].astype(int)
    away_view = hist[['date', 'home_team', 'away_team', 'home_pts', 'away_pts', 'home_win']].copy()
    away_view = away_view.rename(columns={'away_team': 'team', 'home_team': 'opp', 'away_pts': 'pts_for', 'home_pts': 'pts_against'})
    away_view['won'] = 1 - away_view['home_win'].astype(int)
    team_hist = pd.concat([home_view[['date', 'team', 'opp', 'pts_for', 'pts_against', 'won']],
                           away_view[['date', 'team', 'opp', 'pts_for', 'pts_against', 'won']]], ignore_index=True)
    team_hist = team_hist.sort_values(['team', 'date']).reset_index(drop=True)

    # Build team normalization map from historical full names
    hist_teams = pd.unique(pd.concat([hist['home_team'], hist['away_team']], ignore_index=True).astype(str))
    hist_teams_lower = [t.lower() for t in hist_teams]
    def map_team_name(name: Any) -> str:
        if not isinstance(name, str):
            return str(name)
        n = name.strip().lower()
        # exact lower
        for t, tl in zip(hist_teams, hist_teams_lower):
            if n == tl:
                return t
        # substring match (e.g., 'Liberty' in 'New York Liberty')
        for t, tl in zip(hist_teams, hist_teams_lower):
            if n in tl or tl in n:
                return t
        return name

    # Compute simple Elo ratings from historical matches for extra variation
    def compute_elo_ratings(upto_date: pd.Timestamp, K: float = 20.0) -> Dict[str, float]:
        ratings: Dict[str, float] = {}
        games = hist[hist['date'] < upto_date].sort_values('date')
        for _, gm in games.iterrows():
            home = str(gm['home_team']); away = str(gm['away_team'])
            rh = ratings.get(home, 1500.0); ra = ratings.get(away, 1500.0)
            exp_h = 1.0 / (1.0 + 10 ** (-(rh - ra) / 400.0))
            outcome_h = 1.0 if int(gm['home_win']) == 1 else 0.0
            rh_new = rh + K * (outcome_h - exp_h)
            ra_new = ra + K * ((1.0 - outcome_h) - (1.0 - exp_h))
            ratings[home] = rh_new
            ratings[away] = ra_new
        return ratings
    rows: List[Dict[str, Any]] = []

    # Helper: recent head-to-head last N meetings prior to date
    def compute_h2h_summary(cur_home: str, cur_away: str, upto_date: pd.Timestamp, n: int = 10) -> Dict[str, Any]:
        try:
            mask = (
                ((hist['home_team'] == cur_home) & (hist['away_team'] == cur_away)) |
                ((hist['home_team'] == cur_away) & (hist['away_team'] == cur_home))
            ) & (hist['date'] < upto_date)
            h2h = hist[mask].sort_values('date', ascending=False).head(n)
            total = int(len(h2h))
            wins_home_side = 0
            wins_away_side = 0
            margins: List[float] = []
            lines: List[str] = []
            for _, gm in h2h.sort_values('date', ascending=False).iterrows():
                d = gm['date']
                h = str(gm['home_team']); a = str(gm['away_team'])
                hp = float(gm['home_pts']); ap = float(gm['away_pts'])
                home_win = bool(gm['home_win']) if 'home_win' in gm else (hp > ap)
                winner = h if home_win else a
                margin = abs(hp - ap)
                margins.append(margin)
                if winner == cur_home:
                    wins_home_side += 1
                elif winner == cur_away:
                    wins_away_side += 1
                lines.append(f"{d.date()}: {winner} {max(hp, ap):.0f}-{min(hp, ap):.0f}")
            avg_margin = float(np.mean(margins)) if margins else float('nan')
            summary = {
                'h2h_last_n_total': total,
                'h2h_last_n_home_wins': wins_home_side,
                'h2h_last_n_away_wins': wins_away_side,
                'h2h_last_n_avg_margin': avg_margin,
                'h2h_last_n_lines': lines,
            }
            return summary
        except Exception:
            return {
                'h2h_last_n_total': 0,
                'h2h_last_n_home_wins': 0,
                'h2h_last_n_away_wins': 0,
                'h2h_last_n_avg_margin': float('nan'),
                'h2h_last_n_lines': [],
            }
    for _, g in upcoming.iterrows():
        date_g = pd.to_datetime(g.get('date'), errors='coerce')
        home = map_team_name(g.get('home_team')); away = map_team_name(g.get('away_team'))
        row: Dict[str, Any] = {c: 0.0 for c in feature_columns}
        if pd.isna(date_g) or not isinstance(home, str) or not isinstance(away, str):
            rows.append(row); continue
        # Last games for each team before date_g
        h_hist = team_hist[(team_hist['team'] == home) & (team_hist['date'] < date_g)].tail(20)
        a_hist = team_hist[(team_hist['team'] == away) & (team_hist['date'] < date_g)].tail(20)
        def agg_block(df: pd.DataFrame, k: int) -> Dict[str, float]:
            d = df.tail(k)
            return {
                f'rolling_{k}_pts_scored': float(d['pts_for'].mean()) if not d.empty else 0.0,
                f'rolling_{k}_pts_allowed': float(d['pts_against'].mean()) if not d.empty else 0.0,
                f'rolling_{k}_win_rate': float(d['won'].mean()) if not d.empty else 0.5,
                f'rolling_{k}_pts_scored_std': float(d['pts_for'].std(ddof=0)) if len(d) > 1 else 0.0,
                f'rolling_{k}_pts_allowed_std': float(d['pts_against'].std(ddof=0)) if len(d) > 1 else 0.0,
                f'rolling_{k}_total_pts': float((d['pts_for'] + d['pts_against']).mean()) if not d.empty else 0.0,
            }
        def ewma_block(df: pd.DataFrame, span: int = 7) -> Dict[str, float]:
            if df.empty:
                return {'ewm_pts_scored': 0.0, 'ewm_pts_allowed': 0.0, 'ewm_win_rate': 0.5}
            s = df['pts_for'].ewm(span=span, adjust=False).mean().iloc[-1]
            a = df['pts_against'].ewm(span=span, adjust=False).mean().iloc[-1]
            w = df['won'].ewm(span=span, adjust=False).mean().iloc[-1]
            return {'ewm_pts_scored': float(s), 'ewm_pts_allowed': float(a), 'ewm_win_rate': float(w)}
        # Home aggregates
        h3, h5, h10 = agg_block(h_hist, 3), agg_block(h_hist, 5), agg_block(h_hist, 10)
        he = ewma_block(h_hist)
        # Away aggregates (suffix _away)
        a3, a5, a10 = agg_block(a_hist, 3), agg_block(a_hist, 5), agg_block(a_hist, 10)
        ae = ewma_block(a_hist)
        # Elo injection
        elo = compute_elo_ratings(date_g)
        hr = elo.get(str(home), 1500.0)
        ar = elo.get(str(away), 1500.0)
        diff = hr - ar
        p_home = 1.0 / (1.0 + 10 ** (-(diff) / 400.0))
        # Fill row for expected feature names when present
        def set_if(feature: str, value: float) -> None:
            if feature in row:
                row[feature] = value
        # Basic calendar
        if 'season' in row:
            row['season'] = int(date_g.year)
        if 'month' in row:
            row['month'] = float(date_g.month)
        if 'day_of_week' in row:
            row['day_of_week'] = float(date_g.weekday())
        # Elo fields
        set_if('elo_home_rating', float(hr))
        set_if('elo_away_rating', float(ar))
        set_if('elo_rating_diff', float(diff))
        set_if('elo_home_win_prob', float(p_home))
        set_if('elo_away_win_prob', float(1.0 - p_home))
        # Rolling home
        for k, blk in [(3, h3), (5, h5), (10, h10)]:
            set_if(f'rolling_{k}_pts_scored', blk[f'rolling_{k}_pts_scored'])
            set_if(f'rolling_{k}_pts_allowed', blk[f'rolling_{k}_pts_allowed'])
            set_if(f'rolling_{k}_win_rate', blk[f'rolling_{k}_win_rate'])
            set_if(f'rolling_{k}_pts_scored_std', blk[f'rolling_{k}_pts_scored_std'])
            set_if(f'rolling_{k}_pts_allowed_std', blk[f'rolling_{k}_pts_allowed_std'])
            set_if(f'rolling_{k}_total_pts', blk[f'rolling_{k}_total_pts'])
        # Rolling away (suffix _away)
        for k, blk in [(3, a3), (5, a5), (10, a10)]:
            set_if(f'rolling_{k}_pts_scored_away', blk[f'rolling_{k}_pts_scored'])
            set_if(f'rolling_{k}_pts_allowed_away', blk[f'rolling_{k}_pts_allowed'])
            set_if(f'rolling_{k}_win_rate_away', blk[f'rolling_{k}_win_rate'])
            set_if(f'rolling_{k}_pts_scored_std_away', blk[f'rolling_{k}_pts_scored_std'])
            set_if(f'rolling_{k}_pts_allowed_std_away', blk[f'rolling_{k}_pts_allowed_std'])
            set_if(f'rolling_{k}_total_pts_away', blk[f'rolling_{k}_total_pts'])
        # EWMA
        set_if('ewm_pts_scored', he['ewm_pts_scored'])
        set_if('ewm_pts_allowed', he['ewm_pts_allowed'])
        set_if('ewm_win_rate', he['ewm_win_rate'])
        set_if('ewm_pts_scored_away', ae['ewm_pts_scored'])
        set_if('ewm_pts_allowed_away', ae['ewm_pts_allowed'])
        set_if('ewm_win_rate_away', ae['ewm_win_rate'])
        # Diffs
        set_if('rolling_3_pts_diff', h3['rolling_3_pts_scored'] - a3['rolling_3_pts_scored'])
        set_if('rolling_3_pts_allowed_diff', h3['rolling_3_pts_allowed'] - a3['rolling_3_pts_allowed'])
        set_if('rolling_3_win_rate_diff', h3['rolling_3_win_rate'] - a3['rolling_3_win_rate'])
        set_if('rolling_5_pts_diff', h5['rolling_5_pts_scored'] - a5['rolling_5_pts_scored'])
        set_if('rolling_5_pts_allowed_diff', h5['rolling_5_pts_allowed'] - a5['rolling_5_pts_allowed'])
        set_if('rolling_5_win_rate_diff', h5['rolling_5_win_rate'] - a5['rolling_5_win_rate'])
        set_if('rolling_10_pts_diff', h10['rolling_10_pts_scored'] - a10['rolling_10_pts_scored'])
        set_if('rolling_10_pts_allowed_diff', h10['rolling_10_pts_allowed'] - a10['rolling_10_pts_allowed'])
        set_if('rolling_10_win_rate_diff', h10['rolling_10_win_rate'] - a10['rolling_10_win_rate'])
        set_if('ewm_pts_diff', (he['ewm_pts_scored'] - he['ewm_pts_allowed']) - (ae['ewm_pts_scored'] - ae['ewm_pts_allowed']))
        set_if('ewm_pts_allowed_diff', he['ewm_pts_allowed'] - ae['ewm_pts_allowed'])
        set_if('ewm_win_rate_diff', he['ewm_win_rate'] - ae['ewm_win_rate'])
        # Rest-day proxy (days since last game)
        def rest_days(df: pd.DataFrame) -> float:
            if df.empty:
                return 7.0
            dlast = df['date'].iloc[-1]
            try:
                return float((date_g - dlast).days)
            except Exception:
                return 7.0
        rd_home = rest_days(team_hist[(team_hist['team'] == home) & (team_hist['date'] < date_g)])
        rd_away = rest_days(team_hist[(team_hist['team'] == away) & (team_hist['date'] < date_g)])
        set_if('home_rest_days', rd_home)
        set_if('away_rest_days', rd_away)
        set_if('rest_days_diff', rd_home - rd_away)

        # Attach H2H summary for explanations only (not model features)
        h2h = compute_h2h_summary(home, away, date_g, n=10)
        row['h2h_last10_total'] = h2h['h2h_last_n_total']
        row['h2h_last10_home_wins'] = h2h['h2h_last_n_home_wins']
        row['h2h_last10_away_wins'] = h2h['h2h_last_n_away_wins']
        row['h2h_last10_avg_margin'] = h2h['h2h_last_n_avg_margin']
        # Keep a compact preview string for downstream report
        preview = ''
        if h2h['h2h_last_n_total'] > 0:
            head_lines = h2h['h2h_last_n_lines'][:5]
            preview = ' | '.join(head_lines)
        row['h2h_last10_preview'] = preview
        rows.append(row)
    X = pd.DataFrame(rows)
    return X.reindex(columns=feature_columns, fill_value=0.0)


def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def load_model() -> Dict[str, Any]:
    mpath = Path('models') / 'final_model.pkl'
    if not mpath.exists():
        raise FileNotFoundError('final_model_missing')
    return joblib.load(mpath)


def build_feature_rows(upcoming: pd.DataFrame, feature_columns: List[str]) -> pd.DataFrame:
    # Preferred: use full feature engineer on historical matches with leakage-safe shift, then select upcoming rows
    clean_path = Path('data') / 'clean' / 'matches_clean.parquet'
    # Try history-based builder first for robust pregame vectors
    X_hist = _build_from_clean_history(upcoming, feature_columns)
    if not X_hist.empty and (X_hist.nunique(dropna=True) == 1).mean() < 0.999:
        X = X_hist
    elif HAS_ENGINEER and clean_path.exists():
        try:
            matches = pd.read_parquet(clean_path)
            matches = matches.copy()
            matches['date'] = pd.to_datetime(matches['date'], errors='coerce')
            # Build placeholder upcoming rows and append to history
            upc = upcoming.copy()
            upc['date'] = pd.to_datetime(upc['date'], errors='coerce')
            upc['home_win'] = np.nan
            # Minimal required columns alignment
            needed = ['date', 'home_team', 'away_team', 'home_win']
            for c in needed:
                if c not in upc.columns:
                    upc[c] = np.nan
            combined = pd.concat([matches[needed], upc[needed]], ignore_index=True).sort_values('date').reset_index(drop=True)
            eng = WNBAFeatureEngineer(config={})
            # require_target=False to avoid relying on post-game fields
            feats = eng.create_features(combined, odds_df=None, require_target=False)
            # Filter back upcoming rows by matching dates/teams present in upcoming
            key_cols = ['date', 'home_team', 'away_team']
            for c in key_cols:
                if c not in feats.columns and c in combined.columns:
                    feats[c] = combined[c]
            upc_key = upc[key_cols]
            feats_upc = upc_key.merge(feats, on=key_cols, how='left')
            X = feats_upc.select_dtypes(include=['number']).reindex(columns=feature_columns, fill_value=0.0)
        except Exception:
            X = pd.DataFrame(columns=feature_columns)
            X = X.reindex(columns=feature_columns, fill_value=0.0)
    else:
        # Fallback: keep previous simple approach (may be less informative)
        X = _fallback_from_precomputed(upcoming, feature_columns)
    # If empty or constant, fallback to precomputed mapping
    if X.empty or (X.nunique(dropna=True) == 1).mean() >= 0.999:
        X = _fallback_from_precomputed(upcoming, feature_columns)
    # Diagnostics
    print('Upcoming features shape:', X.shape)
    try:
        nunique_share = float((X.nunique(dropna=True) == 1).mean())
        print('Share of constant cols:', nunique_share)
        print('Column min/max sample:')
        if X.shape[1] > 0:
            desc = pd.DataFrame({'min': X.min(numeric_only=True), 'max': X.max(numeric_only=True)}).head(10)
            print(desc)
        print('Sample upcoming features (head 5):')
        print(X.head(5))
    except Exception:
        pass
    return X


def _filter_next3_not_started(df: pd.DataFrame) -> pd.DataFrame:
    now_ts = pd.Timestamp.now()
    start_day = now_ts.normalize()
    end_day = start_day + pd.Timedelta(days=2)
    df = df.copy()
    if 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'], errors='coerce')
        date_mask = (df['date'] >= start_day) & (df['date'] <= end_day)
    else:
        date_mask = pd.Series([True] * len(df))
    if 'commence_time' in df.columns:
        ct = pd.to_datetime(df['commence_time'], errors='coerce')
        not_started = (ct.isna()) | (ct > now_ts)
    else:
        not_started = True
    filtered = df[date_mask & not_started].reset_index(drop=True)
    return filtered


def _fetch_odds_map() -> Dict[Tuple[str, str], Dict[str, Any]]:
    odds_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
    if not HAS_ODDS:
        return odds_map
    try:
        client = TheOddsApiClient()
        odds_list = client.get_odds("basketball_wnba")
        for event in odds_list or []:
            home_api = str(event.get('home_team', '')).strip()
            away_api = str(event.get('away_team', '')).strip()
            key = (home_api.upper(), away_api.upper())
            best_book = None
            home_ml: Optional[int] = None
            away_ml: Optional[int] = None
            if isinstance(event.get('bookmakers'), list):
                # Find best odds from all bookmakers
                best_home_ml = None
                best_away_ml = None
                best_home_book = None
                best_away_book = None
                
                for book in event['bookmakers']:
                    for market in book.get('markets', []):
                        if market.get('key') == 'h2h':
                            book_home_ml = None
                            book_away_ml = None
                            
                            for oc in market.get('outcomes', []):
                                nm = str(oc.get('name', '')).strip().upper()
                                price = oc.get('price')
                                if nm == key[0] and price is not None:
                                    book_home_ml = price
                                if nm == key[1] and price is not None:
                                    book_away_ml = price
                            
                            # Keep best (highest) odds
                            if book_home_ml is not None:
                                if best_home_ml is None or book_home_ml > best_home_ml:
                                    best_home_ml = book_home_ml
                                    best_home_book = book.get('title')
                            
                            if book_away_ml is not None:
                                if best_away_ml is None or book_away_ml > best_away_ml:
                                    best_away_ml = book_away_ml
                                    best_away_book = book.get('title')
                
                home_ml = best_home_ml
                away_ml = best_away_ml
                best_book = f"{best_home_book or 'N/A'}/{best_away_book or 'N/A'}"
            if home_ml is not None or away_ml is not None:
                def implied_from_american(ml: Optional[int]) -> Optional[float]:
                    if ml is None:
                        return None
                    try:
                        ml = int(ml)
                        return 1.0 / (1.0 + abs(ml) / 100.0) if ml < 0 else 100.0 / (100.0 + ml)
                    except Exception:
                        return None
                odds_map[key] = {
                    'home_moneyline': home_ml,
                    'away_moneyline': away_ml,
                    'home_implied': implied_from_american(home_ml),
                    'away_implied': implied_from_american(away_ml),
                    'bookmaker': best_book or 'N/A',
                }
    except Exception:
        return odds_map
    return odds_map


def main() -> None:
    em = ESPNManager()
    sched = em.get_7_day_schedule()
    if sched is None or len(sched) == 0:
        print('no_upcoming')
        return
    # Filter to next 3 days and not-started
    sched = _filter_next3_not_started(sched)
    if len(sched) == 0:
        print('no_upcoming')
        return
    model_blob = load_model()
    model = model_blob['model']
    features: List[str] = model_blob['features']
    X = build_feature_rows(sched, features)
    proba = model.predict_proba(X)
    p = proba[:, 1] if isinstance(proba, np.ndarray) and proba.ndim == 2 else proba
    # Detect flat predictions
    if len(p) > 0 and np.allclose(p, p[0]):
        print('WARNING: Flat upcoming predictions detected:', float(p[0]))
    out_rows: List[Dict[str, Any]] = []
    odds_map = _fetch_odds_map()
    def match_odds_key(home_team: str, away_team: str) -> Optional[Tuple[str, str]]:
        if not odds_map:
            return None
        h = str(home_team).strip().upper()
        a = str(away_team).strip().upper()
        key = (h, a)
        return key if key in odds_map else None
    # Helper to safely pull feature signals for explanations
    def get_val(idx: int, col: str, default: float = 0.0) -> float:
        try:
            if 0 <= idx < len(X) and col in X.columns and pd.notna(X.iloc[idx][col]):
                return float(X.iloc[idx][col])
        except Exception:
            pass
        return default

    for i, (_, r) in enumerate(sched.iterrows()):
        # Ограничиваем вероятности, чтобы избежать экстремальных значений
        raw_prob = float(p[i]) if i < len(p) else None
        if raw_prob is not None:
            # Применяем ограничение: минимум 5%, максимум 95%
            proba_home_win_capped = np.clip(raw_prob, 0.05, 0.95)
        else:
            proba_home_win_capped = None
            
        row = {
            'date': str(r.get('date')),
            'home_team': r.get('home_team'),
            'away_team': r.get('away_team'),
            'proba_home_win': proba_home_win_capped
        }
        # Attach key explanatory features if available
        row['elo_home_win_prob'] = get_val(i, 'elo_home_win_prob', default=np.nan)
        row['elo_rating_diff'] = get_val(i, 'elo_rating_diff', default=np.nan)
        row['rolling_5_win_rate_diff'] = get_val(i, 'rolling_5_win_rate_diff', default=np.nan)
        row['rolling_10_win_rate_diff'] = get_val(i, 'rolling_10_win_rate_diff', default=np.nan)
        row['ewm_win_rate_diff'] = get_val(i, 'ewm_win_rate_diff', default=np.nan)
        row['rest_days_diff'] = get_val(i, 'rest_days_diff', default=np.nan)
        # Winner and probability (using capped probabilities)
        ph = float(row['proba_home_win']) if row['proba_home_win'] is not None else 0.0
        winner = row['home_team'] if ph >= 0.5 else row['away_team']
        winner_prob = ph if ph >= 0.5 else (1.0 - ph)
        row['predicted_winner'] = winner
        row['winner_probability'] = float(winner_prob)
        
        # Добавляем информацию об ограничении для прозрачности
        if raw_prob is not None and (raw_prob < 0.05 or raw_prob > 0.95):
            row['probability_capped'] = True
            row['original_probability'] = float(raw_prob)
        else:
            row['probability_capped'] = False

        # Odds/implied/edge if available
        key = match_odds_key(str(row['home_team']), str(row['away_team']))
        if key is not None:
            om = odds_map.get(key, {})
            row['odds'] = {
                'bookmaker': om.get('bookmaker'),
                'home_moneyline': om.get('home_moneyline'),
                'away_moneyline': om.get('away_moneyline'),
                'home_implied_prob': om.get('home_implied'),
                'away_implied_prob': om.get('away_implied'),
            }
            if om.get('home_implied') is not None:
                row['edge_home'] = float(ph - float(om['home_implied']))
            if om.get('away_implied') is not None:
                row['edge_away'] = float((1.0 - ph) - float(om['away_implied']))

        # Explanations (reasons)
        reasons: List[str] = []
        if not np.isnan(row.get('elo_rating_diff', np.nan)):
            reasons.append(f"Elo diff {row['elo_rating_diff']:+.0f}")
        if not np.isnan(row.get('elo_home_win_prob', np.nan)):
            reasons.append(f"Elo P(home)={row['elo_home_win_prob']:.2f}")
        for nm in ['rolling_5_win_rate_diff', 'rolling_10_win_rate_diff', 'ewm_win_rate_diff']:
            val = row.get(nm, np.nan)
            if not np.isnan(val):
                label = '5' if '5' in nm else ('10' if '10' in nm else 'EWMA')
                if label in ['5', '10']:
                    reasons.append(f"Форма diff ({label} игр) {val:+.2f}")
                else:
                    reasons.append(f"EWMA побед diff {val:+.2f}")
        rd = row.get('rest_days_diff', np.nan)
        if not np.isnan(rd) and rd != 0:
            reasons.append(f"Дни отдыха diff {rd:+.0f}")
        row['reasons'] = reasons

        out_rows.append(row)
    out_dir = Path('reports') / 'predictions'
    ensure_dir(out_dir)
    with (out_dir / 'upcoming.json').open('w', encoding='utf-8') as f:
        json.dump(out_rows, f, indent=2, ensure_ascii=False)
    print(str(out_dir / 'upcoming.json'))


if __name__ == '__main__':
    main()



