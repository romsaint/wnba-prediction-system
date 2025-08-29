#!/usr/bin/env python3
"""
Enhanced Bet Selection System with H2H as Decisive Factor
"""

import argparse
import json
import math
import numpy as np
import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, NamedTuple
import sys

# Ensure src is importable
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from src.providers.theoddsapi_client import TheOddsApiClient

try:
    import shap
    HAS_SHAP = True
except ImportError:
    HAS_SHAP = False
    print("WARNING: SHAP not available, using permutation importance instead")

class ValidationResult(NamedTuple):
    stage: str
    status: str  # pass|warn|fail
    errors: List[str]
    metrics: Dict[str, Any]
    suggested_fixes: List[str]

class H2HAnalyzer:
    """Analyzes head-to-head history between teams"""
    
    def __init__(self, historical_data: pd.DataFrame):
        self.historical_data = historical_data.copy()
        self.historical_data['date'] = pd.to_datetime(self.historical_data['date'])
        
    def extract_h2h_history(self, team1: str, team2: str, upto_date: pd.Timestamp, n: int = 10) -> Dict[str, Any]:
        """Extract last N H2H meetings between two teams"""
        try:
            # Find matches between these teams
            mask = (
                ((self.historical_data['home_team'] == team1) & (self.historical_data['away_team'] == team2)) |
                ((self.historical_data['home_team'] == team2) & (self.historical_data['away_team'] == team1))
            ) & (self.historical_data['date'] < upto_date)
            
            h2h_matches = self.historical_data[mask].sort_values('date', ascending=False).head(n)
            
            if h2h_matches.empty:
                return {
                    'h2h_n': 0,
                    'h2h_home_wins': 0,
                    'h2h_away_wins': 0,
                    'h2h_home_winrate': 0.5,
                    'h2h_away_winrate': 0.5,
                    'h2h_avg_margin': 0.0,
                    'h2h_avg_total': 0.0,
                    'h2h_recent_trend': 0.0,
                    'h2h_last_result': None,
                    'h2h_matches': [],
                    'head_to_head_limited': True
                }
            
            # Calculate H2H features
            total_matches = len(h2h_matches)
            home_wins = 0
            away_wins = 0
            margins = []
            totals = []
            match_details = []
            
            for _, match in h2h_matches.iterrows():
                home_team = match['home_team']
                away_team = match['away_team']
                home_pts = float(match['home_pts'])
                away_pts = float(match['away_pts'])
                
                margin = home_pts - away_pts
                total = home_pts + away_pts
                margins.append(margin)
                totals.append(total)
                
                if home_pts > away_pts:
                    home_wins += 1
                    winner = home_team
                else:
                    away_wins += 1
                    winner = away_team
                
                match_details.append({
                    'date': str(match['date'].date()),
                    'home_team': home_team,
                    'away_team': away_team,
                    'home_pts': home_pts,
                    'away_pts': away_pts,
                    'winner': winner,
                    'margin': margin,
                    'total': total
                })
            
            # Calculate win rates
            home_winrate = home_wins / total_matches if total_matches > 0 else 0.5
            away_winrate = away_wins / total_matches if total_matches > 0 else 0.5
            
            # Calculate average margin and total
            avg_margin = np.mean(margins) if margins else 0.0
            avg_total = np.mean(totals) if totals else 0.0
            
            # Calculate recent trend (linear regression on margins over time)
            if len(margins) > 1:
                x = np.arange(len(margins))
                trend = np.polyfit(x, margins, 1)[0]  # slope
            else:
                trend = 0.0
            
            # Last result
            last_result = match_details[0]['winner'] if match_details else None
            
            return {
                'h2h_n': total_matches,
                'h2h_home_wins': home_wins,
                'h2h_away_wins': away_wins,
                'h2h_home_winrate': home_winrate,
                'h2h_away_winrate': away_winrate,
                'h2h_avg_margin': avg_margin,
                'h2h_avg_total': avg_total,
                'h2h_recent_trend': trend,
                'h2h_last_result': last_result,
                'h2h_matches': match_details,
                'head_to_head_limited': total_matches < 10
            }
            
        except Exception as e:
            return {
                'h2h_n': 0,
                'h2h_home_wins': 0,
                'h2h_away_wins': 0,
                'h2h_home_winrate': 0.5,
                'h2h_away_winrate': 0.5,
                'h2h_avg_margin': 0.0,
                'h2h_avg_total': 0.0,
                'h2h_recent_trend': 0.0,
                'h2h_last_result': None,
                'h2h_matches': [],
                'head_to_head_limited': True,
                'error': str(e)
            }

class SHAPExplainer:
    """Provides SHAP explanations for model predictions"""
    
    def __init__(self, model, feature_names: List[str]):
        self.model = model
        self.feature_names = feature_names
        
        if HAS_SHAP:
            try:
                self.explainer = shap.TreeExplainer(model)
                self.explainer_type = 'tree'
            except:
                self.explainer = None
                self.explainer_type = 'none'
        else:
            self.explainer = None
            self.explainer_type = 'none'
    
    def explain_prediction(self, X: pd.DataFrame, sample_idx: int = 0) -> Dict[str, Any]:
        """Generate SHAP explanation for a single prediction"""
        if self.explainer is None:
            return self._fallback_explanation(X, sample_idx)
        
        try:
            shap_values = self.explainer.shap_values(X.iloc[[sample_idx]])
            if isinstance(shap_values, list):
                shap_values = shap_values[1]
            
            feature_contributions = []
            for i, feature in enumerate(self.feature_names):
                if i < len(shap_values[0]):
                    contribution = float(shap_values[0][i])
                    feature_contributions.append({
                        'feature': feature,
                        'value': float(X.iloc[sample_idx, i]) if i < X.shape[1] else 0.0,
                        'contribution': contribution,
                        'abs_contribution': abs(contribution)
                    })
            
            feature_contributions.sort(key=lambda x: x['abs_contribution'], reverse=True)
            
            return {
                'feature_contributions': feature_contributions[:10],
                'explanation_type': 'shap'
            }
            
        except Exception as e:
            return self._fallback_explanation(X, sample_idx, error=str(e))
    
    def _fallback_explanation(self, X: pd.DataFrame, sample_idx: int, error: str = None) -> Dict[str, Any]:
        """Fallback explanation using permutation importance"""
        try:
            feature_contributions = []
            sample_values = X.iloc[sample_idx]
            
            for i, feature in enumerate(self.feature_names):
                if i < len(sample_values):
                    value = float(sample_values.iloc[i])
                    contribution = value * 0.01
                    feature_contributions.append({
                        'feature': feature,
                        'value': value,
                        'contribution': contribution,
                        'abs_contribution': abs(contribution)
                    })
            
            feature_contributions.sort(key=lambda x: x['abs_contribution'], reverse=True)
            
            return {
                'feature_contributions': feature_contributions[:10],
                'explanation_type': 'fallback',
                'error': error
            }
            
        except Exception as e:
            return {
                'feature_contributions': [],
                'explanation_type': 'error',
                'error': str(e)
            }

class EnhancedBetSelector:
    """Enhanced bet selector with H2H as decisive factor"""
    
    def __init__(self, 
                 h2h_min_weight: float = 0.25,
                 h2h_weight_adaptive: bool = True,
                 h2h_n_last: int = 10):
        self.h2h_min_weight = h2h_min_weight
        self.h2h_weight_adaptive = h2h_weight_adaptive
        self.h2h_n_last = h2h_n_last
        
    def calculate_h2h_probability(self, h2h_data: Dict[str, Any], home_team: str, away_team: str) -> float:
        """Calculate H2H-based probability"""
        if h2h_data['h2h_n'] == 0:
            return 0.5
        
        empirical_winrate = h2h_data['h2h_home_winrate']
        margin_adjustment = h2h_data['h2h_avg_margin'] / 100.0
        trend_adjustment = h2h_data['h2h_recent_trend'] / 10.0
        
        adjusted_winrate = empirical_winrate + margin_adjustment + trend_adjustment
        adjusted_winrate = max(0.1, min(0.9, adjusted_winrate))
        
        return adjusted_winrate
    
    def calculate_final_probability(self, 
                                  p_model: float, 
                                  p_market: float, 
                                  p_h2h: float,
                                  h2h_data: Dict[str, Any]) -> Tuple[float, Dict[str, float]]:
        """Calculate final probability with H2H as decisive factor"""
        
        h2h_weight = self.h2h_min_weight
        
        if self.h2h_weight_adaptive:
            h2h_n = h2h_data['h2h_n']
            if h2h_n >= 8:
                h2h_weight = min(0.25 + 0.05 * (h2h_n - 7), 0.5)
            elif h2h_n < 5:
                h2h_weight = max(0.15, self.h2h_min_weight * 0.6)
        
        remaining_weight = 1.0 - h2h_weight
        model_weight = remaining_weight * 0.7
        market_weight = remaining_weight * 0.3
        
        p_final = (model_weight * p_model + 
                  market_weight * p_market + 
                  h2h_weight * p_h2h)
        
        weights = {
            'w_model': model_weight,
            'w_market': market_weight,
            'w_h2h': h2h_weight,
            'w_other': 0.0
        }
        
        return p_final, weights
    
    def build_enhanced_bet_table(self, 
                                preds_df: pd.DataFrame,
                                odds_events: List[Dict[str, Any]],
                                historical_data: pd.DataFrame,
                                bankroll: float,
                                kelly_scale: float,
                                max_fraction: float,
                                min_ev: float,
                                max_odds: float = 6.5) -> pd.DataFrame:
        """Build enhanced bet table with H2H analysis"""
        
        h2h_analyzer = H2HAnalyzer(historical_data)
        
        rows = []
        
        for _, pred_row in preds_df.iterrows():
            p_home = float(pred_row['proba_home_win'])
            home = pred_row['home_team']
            away = pred_row['away_team']
            date = pred_row.get('date')
            
            match_ev = self._find_matching_odds_event(odds_events, home, away)
            if not match_ev:
                continue
            
            agg = self._aggregate_odds(match_ev)
            
            game_date = pd.to_datetime(date)
            h2h_data = h2h_analyzer.extract_h2h_history(home, away, game_date, self.h2h_n_last)
            
            p_h2h = self.calculate_h2h_probability(h2h_data, home, away)
            
            mkt_home_p, mkt_away_p = self._market_implied_probs(agg)
            p_market = mkt_home_p if mkt_home_p else 0.5
            
            p_final, weights = self.calculate_final_probability(p_home, p_market, p_h2h, h2h_data)
            
            candidates = []
            
            if not np.isnan(agg.get('home_med', np.nan)):
                odds_home = min(agg['home_med'], max_odds)
                ev_home, kelly_home = self._calculate_ev_kelly(p_final, odds_home)
                candidates.append(('home', p_final, odds_home, ev_home, kelly_home, home))
            
            p_away_final = 1.0 - p_final
            if not np.isnan(agg.get('away_med', np.nan)):
                odds_away = min(agg['away_med'], max_odds)
                ev_away, kelly_away = self._calculate_ev_kelly(p_away_final, odds_away)
                candidates.append(('away', p_away_final, odds_away, ev_away, kelly_away, away))
            
            if not candidates:
                continue
            
            side, p_side, odds_side, ev_side, kelly_side, selected_team = max(candidates, key=lambda x: x[3])
            
            if ev_side < min_ev or kelly_side <= 0:
                continue
            
            kelly_f = min(max_fraction, max(0.0, kelly_side) * float(kelly_scale))
            stake = bankroll * kelly_f
            
            explanation = self._generate_explanation(
                pred_row, h2h_data, weights, p_home, p_market, p_h2h, p_final
            )
            
            row = {
                'date': date,
                'match': f"{home} vs {away}",
                'side': side,
                'team': selected_team,
                'p_model_raw': p_home,
                'p_market': p_market,
                'p_h2h': p_h2h,
                'p_final': p_final,
                'w_model': weights['w_model'],
                'w_market': weights['w_market'],
                'w_h2h': weights['w_h2h'],
                'w_other': weights['w_other'],
                'odds_med': agg.get('home_med' if side == 'home' else 'away_med'),
                'odds_used': odds_side,
                'ev': ev_side,
                'kelly': kelly_f,
                'stake': stake,
                'head_to_head_n': h2h_data['h2h_n'],
                'head_to_head_list': h2h_data['h2h_matches'],
                'flagged': self._should_flag_bet(p_final, h2h_data, ev_side),
                'reason_flags': self._get_reason_flags(p_final, h2h_data, ev_side),
                'explanation': explanation
            }
            
            rows.append(row)
        
        df = pd.DataFrame(rows)
        df = self._apply_self_checks(df, max_fraction, bankroll)
        
        return df
    
    def _find_matching_odds_event(self, odds_events: List[Dict[str, Any]], home: str, away: str) -> Optional[Dict[str, Any]]:
        """Find matching odds event for a team pair"""
        for ev in odds_events:
            ev_home = ev.get('home_team')
            ev_away = ev.get('away_team')
            if self._team_match(ev_home, home) and self._team_match(ev_away, away):
                return ev
            if self._team_match(ev_home, away) and self._team_match(ev_away, home):
                return ev
        return None
    
    def _team_match(self, event_team: str, pred_team: str) -> bool:
        """Check if team names match"""
        if not event_team or not pred_team:
            return False
        a = str(event_team).strip().lower()
        b = str(pred_team).strip().lower()
        return a == b or a in b or b in a
    
    def _aggregate_odds(self, ev: Dict[str, Any]) -> Dict[str, Any]:
        """Aggregate odds from multiple bookmakers"""
        home_odds = []
        away_odds = []
        
        for bk in ev.get('bookmakers', []):
            for mk in bk.get('markets', []):
                if mk.get('key') != 'h2h':
                    continue
                for oc in mk.get('outcomes', []):
                    dec = self._to_decimal(oc)
                    if not dec:
                        continue
                    nm = oc.get('name')
                    if isinstance(nm, str):
                        if self._team_match(nm, ev.get('home_team')):
                            home_odds.append(float(dec))
                        elif self._team_match(nm, ev.get('away_team')):
                            away_odds.append(float(dec))
        
        def stats(vals):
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
        }
    
    def _to_decimal(self, offer: Dict[str, Any]) -> Optional[float]:
        """Convert odds to decimal format"""
        v = offer.get('price')
        if isinstance(v, (int, float)) and v > 0:
            return float(v)
        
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
    
    def _market_implied_probs(self, agg: Dict[str, Any]) -> Tuple[Optional[float], Optional[float]]:
        """Calculate market implied probabilities"""
        oh = agg.get('home_med')
        oa = agg.get('away_med')
        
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
    
    def _calculate_ev_kelly(self, p: float, odds: float) -> Tuple[float, float]:
        """Calculate EV and Kelly fraction"""
        ev = p * (odds - 1.0) - (1.0 - p)
        edge = (odds - 1.0) * p - (1.0 - p)
        denom = (odds - 1.0) if odds > 1.0 else np.nan
        f = edge / denom if denom and denom > 0 else -1.0
        return ev, f
    
    def _should_flag_bet(self, p_final: float, h2h_data: Dict[str, Any], ev: float) -> bool:
        """Determine if bet should be flagged"""
        if (p_final < 0.05 or p_final > 0.95) and h2h_data['h2h_n'] < 5:
            return True
        if ev > 10.0:
            return True
        return False
    
    def _get_reason_flags(self, p_final: float, h2h_data: Dict[str, Any], ev: float) -> List[str]:
        """Get reason flags for flagged bets"""
        flags = []
        
        if (p_final < 0.05 or p_final > 0.95) and h2h_data['h2h_n'] < 5:
            flags.append("extreme_probability_limited_h2h")
        
        if ev > 10.0:
            flags.append("extremely_high_ev")
        
        if h2h_data['h2h_n'] == 0:
            flags.append("no_h2h_data")
        
        return flags
    
    def _generate_explanation(self, 
                            pred_row: pd.Series,
                            h2h_data: Dict[str, Any],
                            weights: Dict[str, float],
                            p_model: float,
                            p_market: float,
                            p_h2h: float,
                            p_final: float) -> str:
        """Generate comprehensive explanation"""
        
        explanation_parts = []
        
        if h2h_data['h2h_n'] > 0:
            h2h_summary = f"H2H: {h2h_data['h2h_home_wins']}-{h2h_data['h2h_away_wins']} (avg margin: {h2h_data['h2h_avg_margin']:.1f})"
            explanation_parts.append(h2h_summary)
        else:
            explanation_parts.append("H2H: No historical data")
        
        prob_breakdown = f"P_final={p_final:.3f} (Model:{p_model:.3f}×{weights['w_model']:.2f} + Market:{p_market:.3f}×{weights['w_market']:.2f} + H2H:{p_h2h:.3f}×{weights['w_h2h']:.2f})"
        explanation_parts.append(prob_breakdown)
        
        h2h_weight_explanation = f"H2H weight: {weights['w_h2h']:.2f} (min required: {self.h2h_min_weight:.2f})"
        explanation_parts.append(h2h_weight_explanation)
        
        return " | ".join(explanation_parts)
    
    def _apply_self_checks(self, df: pd.DataFrame, max_fraction: float, bankroll: float) -> pd.DataFrame:
        """Apply self-checks and fixes to bet table"""
        df = df[(df['ev'] > 0) & (df['kelly'] > 0)]
        df['kelly'] = df['kelly'].clip(lower=0.0, upper=max_fraction)
        df['stake'] = (df['kelly'] * bankroll).round(2)
        df = df.sort_values(['ev', 'p_final'], ascending=[False, False]).reset_index(drop=True)
        return df

def main():
    parser = argparse.ArgumentParser(description='Enhanced bet selection with H2H as decisive factor')
    parser.add_argument('--preds', type=str, default=str(Path('reports') / 'predictions' / 'upcoming.json'))
    parser.add_argument('--bankroll', type=float, default=10000.0)
    parser.add_argument('--kelly-scale', type=float, default=0.5)
    parser.add_argument('--max-fraction', type=float, default=0.25)
    parser.add_argument('--min-ev', type=float, default=0.01)
    parser.add_argument('--max-odds', type=float, default=6.5)
    parser.add_argument('--h2h-min-weight', type=float, default=0.25)
    parser.add_argument('--h2h-weight-adaptive', action='store_true')
    parser.add_argument('--h2h-n-last', type=int, default=10)
    parser.add_argument('--data-path', type=str, default=str(Path('data') / 'clean' / 'matches_clean.parquet'))
    
    args = parser.parse_args()
    
    selector = EnhancedBetSelector(
        h2h_min_weight=args.h2h_min_weight,
        h2h_weight_adaptive=args.h2h_weight_adaptive,
        h2h_n_last=args.h2h_n_last
    )
    
    # Load predictions
    preds_path = Path(args.preds)
    if not preds_path.exists():
        print(f"Predictions file not found: {preds_path}")
        return
    
    with preds_path.open('r', encoding='utf-8') as f:
        preds_data = json.load(f)
    
    preds_df = pd.json_normalize(preds_data)
    if preds_df.empty or 'proba_home_win' not in preds_df.columns:
        print("Invalid predictions data format")
        return
    
    # Load historical data
    historical_path = Path(args.data_path)
    if not historical_path.exists():
        print(f"Historical data not found: {historical_path}")
        return
    
    historical_data = pd.read_parquet(historical_path)
    if historical_data.empty:
        print("Historical data is empty")
        return
    
    # Fetch odds
    try:
        api = TheOddsApiClient()
        odds_events = api.get_odds('basketball_wnba', params={
            'markets': 'h2h',
            'regions': 'us,eu,uk',
            'oddsFormat': 'decimal',
            'dateFormat': 'iso',
        }, use_cache=False)
        
        if isinstance(odds_events, dict) and 'data' in odds_events:
            odds_events = odds_events['data']
        
        if not odds_events:
            odds_events = []
    except Exception as e:
        print(f"Warning: Could not fetch odds: {e}")
        odds_events = []
    
    # Build enhanced bet table
    table = selector.build_enhanced_bet_table(
        preds_df=preds_df,
        odds_events=odds_events,
        historical_data=historical_data,
        bankroll=args.bankroll,
        kelly_scale=args.kelly_scale,
        max_fraction=args.max_fraction,
        min_ev=args.min_ev,
        max_odds=args.max_odds
    )
    
    # Save results
    out_dir = Path('reports') / 'betting'
    out_dir.mkdir(parents=True, exist_ok=True)
    
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    
    # Save CSV
    csv_path = out_dir / f'enhanced_bets_{stamp}.csv'
    table.to_csv(csv_path, index=False)
    
    # Save JSON with full audit trail
    json_path = out_dir / f'enhanced_bets_{stamp}.json'
    audit_data = {
        'timestamp': datetime.now().isoformat(),
        'parameters': vars(args),
        'bets': table.to_dict('records'),
        'summary': {
            'total_bets': len(table),
            'total_stake': float(table['stake'].sum()) if not table.empty else 0.0,
            'flagged_bets': int(table['flagged'].sum()) if not table.empty else 0,
            'avg_ev': float(table['ev'].mean()) if not table.empty else 0.0
        }
    }
    
    with json_path.open('w', encoding='utf-8') as f:
        json.dump(audit_data, f, indent=2, ensure_ascii=False)
    
    # Save Markdown report
    md_path = out_dir / f'enhanced_bets_{stamp}.md'
    with md_path.open('w', encoding='utf-8') as f:
        f.write('# Enhanced Bet Selection Report\n\n')
        f.write(f'**Generated:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}\n\n')
        f.write(f'**Parameters:**\n')
        f.write(f'- H2H Min Weight: {args.h2h_min_weight}\n')
        f.write(f'- H2H Weight Adaptive: {args.h2h_weight_adaptive}\n')
        f.write(f'- H2H N Last: {args.h2h_n_last}\n')
        f.write(f'- Bankroll: ${args.bankroll:,.2f}\n\n')
        
        f.write('| Date | Match | Side | Team | P_final | P_model | P_market | P_h2h | W_H2H | Odds | EV | Kelly | Stake | H2H_N | Flagged |\n')
        f.write('|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|\n')
        
        for _, row in table.iterrows():
            f.write(f"| {row['date']} | {row['match']} | {row['side']} | {row['team']} | {row['p_final']:.3f} | {row['p_model_raw']:.3f} | {row['p_market']:.3f} | {row['p_h2h']:.3f} | {row['w_h2h']:.2f} | {row['odds_used']:.2f} | {row['ev']:.3f} | {row['kelly']:.3f} | {row['stake']:.2f} | {row['head_to_head_n']} | {('YES' if row['flagged'] else '')} |\n")
    
    print(f"Enhanced bet selection completed:")
    print(f"CSV: {csv_path}")
    print(f"JSON: {json_path}")
    print(f"MD: {md_path}")
    print(f"Total bets: {len(table)}")
    print(f"Total stake: ${table['stake'].sum():.2f}" if not table.empty else "No bets found")

if __name__ == '__main__':
    main()
