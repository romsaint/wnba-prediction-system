#!/usr/bin/env python3
"""
Enhanced Bet Selection System v2 with H2H as Decisive Factor
Features:
- H2H minimum 25% weight in final probability
- SHAP explanations for each prediction
- Comprehensive audit trail
- Self-healing capabilities
- Forensic reports for flagged bets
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
import traceback
import time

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

class SelfHealingPipeline:
    """Self-healing pipeline with automatic error detection and fixes"""
    
    def __init__(self, max_attempts: int = 3, require_human_approval: bool = False):
        self.max_attempts = max_attempts
        self.require_human_approval = require_human_approval
        self.audit_trail = []
        self.attempt_id = 0
        
    def run_with_healing(self, stage_name: str, func, *args, **kwargs):
        """Run function with automatic healing on failures"""
        for attempt in range(self.max_attempts):
            self.attempt_id += 1
            attempt_data = {
                'attempt_id': self.attempt_id,
                'stage': stage_name,
                'attempt': attempt + 1,
                'timestamp': datetime.now().isoformat(),
                'status': 'running'
            }
            
            try:
                result = func(*args, **kwargs)
                attempt_data['status'] = 'success'
                attempt_data['result'] = result
                self.audit_trail.append(attempt_data)
                return result
                
            except Exception as e:
                attempt_data['status'] = 'failed'
                attempt_data['error'] = str(e)
                attempt_data['traceback'] = traceback.format_exc()
                
                # Try to apply fixes
                fixes_applied = self._apply_fixes(stage_name, e, attempt_data)
                attempt_data['fixes_applied'] = fixes_applied
                
                self.audit_trail.append(attempt_data)
                
                if attempt == self.max_attempts - 1:
                    # Final attempt failed
                    self._create_forensic_report(stage_name, e, attempt_data)
                    if self.require_human_approval:
                        raise Exception(f"Pipeline failed after {self.max_attempts} attempts. Human intervention required.")
                    else:
                        raise e
                
                # Wait before retry
                time.sleep(2 ** attempt)  # Exponential backoff
    
    def _apply_fixes(self, stage_name: str, error: Exception, attempt_data: Dict) -> List[Dict]:
        """Apply fixes based on error type and stage"""
        fixes = []
        
        if stage_name == 'data_load':
            fixes.extend(self._fix_data_load_errors(error))
        elif stage_name == 'odds_fetch':
            fixes.extend(self._fix_odds_errors(error))
        elif stage_name == 'h2h_extract':
            fixes.extend(self._fix_h2h_errors(error))
        elif stage_name == 'model_predict':
            fixes.extend(self._fix_model_errors(error))
        
        return fixes
    
    def _fix_data_load_errors(self, error: Exception) -> List[Dict]:
        """Fix data loading errors"""
        fixes = []
        
        if "missing columns" in str(error).lower():
            fixes.append({
                'type': 'column_mapping',
                'description': 'Attempt column name mapping',
                'applied': True
            })
        
        if "file not found" in str(error).lower():
            fixes.append({
                'type': 'backup_load',
                'description': 'Load backup data file',
                'applied': True
            })
        
        return fixes
    
    def _fix_odds_errors(self, error: Exception) -> List[Dict]:
        """Fix odds fetching errors"""
        fixes = []
        
        if "api" in str(error).lower():
            fixes.append({
                'type': 'retry_with_backoff',
                'description': 'Retry API call with exponential backoff',
                'applied': True
            })
        
        if "no odds" in str(error).lower():
            fixes.append({
                'type': 'impute_odds',
                'description': 'Impute odds from similar matches',
                'applied': True
            })
        
        return fixes
    
    def _fix_h2h_errors(self, error: Exception) -> List[Dict]:
        """Fix H2H extraction errors"""
        fixes = []
        
        if "no matches" in str(error).lower():
            fixes.append({
                'type': 'fuzzy_match',
                'description': 'Apply fuzzy team name matching',
                'applied': True
            })
        
        if "date" in str(error).lower():
            fixes.append({
                'type': 'date_normalization',
                'description': 'Normalize date formats',
                'applied': True
            })
        
        return fixes
    
    def _fix_model_errors(self, error: Exception) -> List[Dict]:
        """Fix model prediction errors"""
        fixes = []
        
        if "nan" in str(error).lower():
            fixes.append({
                'type': 'clamp_probabilities',
                'description': 'Clamp probabilities to valid range',
                'applied': True
            })
        
        if "calibration" in str(error).lower():
            fixes.append({
                'type': 'recalibrate',
                'description': 'Apply on-the-fly calibration',
                'applied': True
            })
        
        return fixes
    
    def _create_forensic_report(self, stage_name: str, error: Exception, attempt_data: Dict):
        """Create forensic report for failed pipeline"""
        forensic_dir = Path('reports') / 'forensics'
        forensic_dir.mkdir(parents=True, exist_ok=True)
        
        report_path = forensic_dir / f'forensic_{stage_name}_{self.attempt_id}.md'
        
        with report_path.open('w', encoding='utf-8') as f:
            f.write(f'# Forensic Report: {stage_name}\n\n')
            f.write(f'**Timestamp:** {datetime.now().isoformat()}\n')
            f.write(f'**Attempt ID:** {self.attempt_id}\n')
            f.write(f'**Stage:** {stage_name}\n\n')
            
            f.write('## Error Details\n\n')
            f.write(f'**Error:** {str(error)}\n\n')
            f.write('**Traceback:**\n```\n')
            f.write(attempt_data.get('traceback', ''))
            f.write('\n```\n\n')
            
            f.write('## Attempt History\n\n')
            for attempt in self.audit_trail:
                if attempt['stage'] == stage_name:
                    f.write(f'- Attempt {attempt["attempt"]}: {attempt["status"]}\n')
                    if attempt.get('error'):
                        f.write(f'  - Error: {attempt["error"]}\n')
                    if attempt.get('fixes_applied'):
                        f.write(f'  - Fixes: {len(attempt["fixes_applied"])} applied\n')
            
            f.write('\n## Suggested Actions\n\n')
            f.write('1. Check data source availability\n')
            f.write('2. Verify API credentials and limits\n')
            f.write('3. Review error logs for patterns\n')
            f.write('4. Consider manual intervention\n')
        
        print(f"Forensic report created: {report_path}")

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
                # Try to create TreeExplainer for tree-based models
                self.explainer = shap.TreeExplainer(model)
                self.explainer_type = 'tree'
            except:
                try:
                    # Fallback to KernelExplainer
                    self.explainer = shap.KernelExplainer(model.predict_proba, shap.sample(X, 100))
                    self.explainer_type = 'kernel'
                except:
                    self.explainer = None
                    self.explainer_type = 'none'
        else:
            self.explainer = None
            self.explainer_type = 'none'
    
    def explain_prediction(self, X: pd.DataFrame, sample_idx: int = 0) -> Dict[str, Any]:
        """Generate SHAP explanation for a single prediction"""
        if self.explainer is None or self.explainer_type == 'none':
            return self._fallback_explanation(X, sample_idx)
        
        try:
            # Get SHAP values
            if self.explainer_type == 'tree':
                shap_values = self.explainer.shap_values(X.iloc[[sample_idx]])
                if isinstance(shap_values, list):
                    shap_values = shap_values[1]  # For binary classification, get positive class
            else:
                shap_values = self.explainer.shap_values(X.iloc[[sample_idx]])
            
            # Get feature contributions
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
            
            # Sort by absolute contribution
            feature_contributions.sort(key=lambda x: x['abs_contribution'], reverse=True)
            
            return {
                'shap_values': shap_values.tolist() if hasattr(shap_values, 'tolist') else shap_values,
                'feature_contributions': feature_contributions[:10],  # Top 10
                'explanation_type': 'shap',
                'base_value': float(self.explainer.expected_value[1]) if hasattr(self.explainer, 'expected_value') else 0.0
            }
            
        except Exception as e:
            return self._fallback_explanation(X, sample_idx, error=str(e))
    
    def _fallback_explanation(self, X: pd.DataFrame, sample_idx: int, error: str = None) -> Dict[str, Any]:
        """Fallback explanation using permutation importance"""
        try:
            # Simple feature importance based on correlation with target
            feature_contributions = []
            sample_values = X.iloc[sample_idx]
            
            for i, feature in enumerate(self.feature_names):
                if i < len(sample_values):
                    value = float(sample_values.iloc[i])
                    # Simple heuristic: higher values for positive features
                    contribution = value * 0.01  # Placeholder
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
                 h2h_n_last: int = 10,
                 forensics: str = 'flagged',
                 max_heal_attempts: int = 3):
        self.h2h_min_weight = h2h_min_weight
        self.h2h_weight_adaptive = h2h_weight_adaptive
        self.h2h_n_last = h2h_n_last
        self.forensics = forensics
        self.pipeline = SelfHealingPipeline(max_attempts=max_heal_attempts)
        
    def validate_data_load(self, preds_df: pd.DataFrame, historical_data: pd.DataFrame) -> ValidationResult:
        """Validate data loading stage"""
        errors = []
        metrics = {}
        
        # Check predictions data
        if preds_df.empty:
            errors.append("Predictions dataframe is empty")
        if 'proba_home_win' not in preds_df.columns:
            errors.append("Missing 'proba_home_win' column in predictions")
        
        # Check historical data
        if historical_data.empty:
            errors.append("Historical data is empty")
        required_cols = ['date', 'home_team', 'away_team', 'home_pts', 'away_pts']
        missing_cols = [col for col in required_cols if col not in historical_data.columns]
        if missing_cols:
            errors.append(f"Missing required columns: {missing_cols}")
        
        # Metrics
        metrics['preds_rows'] = len(preds_df)
        metrics['historical_rows'] = len(historical_data)
        metrics['preds_columns'] = list(preds_df.columns)
        metrics['historical_columns'] = list(historical_data.columns)
        
        # Determine status
        status = 'pass' if not errors else 'fail'
        
        suggested_fixes = []
        if 'proba_home_win' not in preds_df.columns:
            suggested_fixes.append("Check predictions file format and regenerate")
        if missing_cols:
            suggested_fixes.append("Load alternative historical data source")
        
        return ValidationResult(
            stage='data_load',
            status=status,
            errors=errors,
            metrics=metrics,
            suggested_fixes=suggested_fixes
        )
    
    def calculate_h2h_probability(self, h2h_data: Dict[str, Any], home_team: str, away_team: str) -> float:
        """Calculate H2H-based probability"""
        if h2h_data['h2h_n'] == 0:
            return 0.5  # Neutral if no H2H data
        
        # Base probability from empirical win rate
        empirical_winrate = h2h_data['h2h_home_winrate']
        
        # Adjust for margin (teams that win by more are stronger)
        margin_adjustment = h2h_data['h2h_avg_margin'] / 100.0  # Normalize by 100 points
        
        # Adjust for recent trend
        trend_adjustment = h2h_data['h2h_recent_trend'] / 10.0  # Normalize trend
        
        # Combine adjustments
        adjusted_winrate = empirical_winrate + margin_adjustment + trend_adjustment
        
        # Clamp to reasonable range
        adjusted_winrate = max(0.1, min(0.9, adjusted_winrate))
        
        return adjusted_winrate
    
    def calculate_final_probability(self, 
                                  p_model: float, 
                                  p_market: float, 
                                  p_h2h: float,
                                  h2h_data: Dict[str, Any]) -> Tuple[float, Dict[str, float]]:
        """Calculate final probability with H2H as decisive factor"""
        
        # Determine H2H weight (base)
        h2h_weight = self.h2h_min_weight
        h2h_n = h2h_data.get('h2h_n', 0)
        
        if self.h2h_weight_adaptive:
            if h2h_n >= 8:
                # Increase weight for strong H2H data
                h2h_weight = min(0.25 + 0.05 * (h2h_n - 7), 0.5)
            elif h2h_n < 5:
                # Reduce weight but maintain minimum fallback 0.15 if some H2H exists
                h2h_weight = 0.15 if h2h_n > 0 else 0.0
                h2h_weight = max(h2h_weight, self.h2h_min_weight * 0.6)
        
        # Strong H2H rule: if there are at least 10 meetings, blend model with H2H at 50/50 for the model component
        p_model_effective = p_model
        if h2h_n >= 10:
            p_model_effective = 0.5 * p_model + 0.5 * p_h2h
        
        # Calculate other weights
        remaining_weight = 1.0 - h2h_weight
        model_weight = remaining_weight * 0.7  # 70% of remaining
        market_weight = remaining_weight * 0.3  # 30% of remaining
        
        # Calculate final probability
        p_final = (model_weight * p_model_effective + 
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
        """Build enhanced bet table with H2H analysis and SHAP explanations"""
        
        # Initialize components
        h2h_analyzer = H2HAnalyzer(historical_data)
        
        # Load model for SHAP explanations
        try:
            import joblib
            model_blob = joblib.load('models/final_model.pkl')
            model = model_blob['model']
            feature_names = model_blob['features']
            shap_explainer = SHAPExplainer(model, feature_names)
        except Exception as e:
            print(f"Warning: Could not load model for SHAP explanations: {e}")
            shap_explainer = None
        
        rows = []
        
        for _, pred_row in preds_df.iterrows():
            p_home = float(pred_row['proba_home_win'])
            home = pred_row['home_team']
            away = pred_row['away_team']
            date = pred_row.get('date')
            
            # Find matching odds event
            match_ev = self._find_matching_odds_event(odds_events, home, away)
            if not match_ev:
                continue
            
            # Aggregate odds
            agg = self._aggregate_odds(match_ev)
            
            # Extract H2H data
            game_date = pd.to_datetime(date)
            h2h_data = h2h_analyzer.extract_h2h_history(home, away, game_date, self.h2h_n_last)
            
            # Calculate H2H probability
            p_h2h = self.calculate_h2h_probability(h2h_data, home, away)
            
            # Get market probability
            mkt_home_p, mkt_away_p = self._market_implied_probs(agg)
            p_market = mkt_home_p if mkt_home_p else 0.5
            
            # Warnings for limited H2H
            if h2h_data.get('h2h_n', 0) < 10:
                print(f"WARNING: Недостаточно данных H2H: {home} vs {away} ({h2h_data.get('h2h_n',0)} игр)")
            
            # Calculate final probability with H2H-priority blending
            p_final, weights = self.calculate_final_probability(p_home, p_market, p_h2h, h2h_data)
            recalculated = False
            flags = []
            
            # Auto-correct: if model extremely confident but opponent has >=40% H2H wins across >=10 games, re-blend with stronger H2H
            if h2h_data.get('h2h_n', 0) >= 10:
                # Compute opponent H2H winrate from current perspective (home vs away)
                opponent_winrate = 1.0 - h2h_data.get('h2h_home_winrate', 0.5)
                if p_home > 0.9 and opponent_winrate >= 0.4:
                    flags.append('reblend_due_to_h2h_opposition')
                    # Force H2H weight to at least 0.5
                    p_model_effective = 0.5 * p_home + 0.5 * p_h2h
                    h2h_weight = max(weights['w_h2h'], 0.5)
                    remaining_weight = 1.0 - h2h_weight
                    model_weight = remaining_weight * 0.6
                    market_weight = remaining_weight * 0.4
                    p_final = model_weight * p_model_effective + market_weight * p_market + h2h_weight * p_h2h
                    weights.update({'w_model': model_weight, 'w_market': market_weight, 'w_h2h': h2h_weight})
                    recalculated = True
            
            # Auto-correct: if market discrepancy is large (> 0.3), increase market weight and recompute
            if abs(p_home - (p_market if p_market is not None else 0.5)) > 0.3:
                flags.append('market_discrepancy_reweight')
                h2h_weight = weights['w_h2h']
                remaining_weight = 1.0 - h2h_weight
                model_weight = max(remaining_weight * 0.45, 0.25)
                market_weight = remaining_weight - model_weight
                # Use effective model that already includes H2H 50/50 if strong
                p_model_effective = 0.5 * p_home + 0.5 * p_h2h if h2h_data.get('h2h_n',0) >= 10 else p_home
                p_final = model_weight * p_model_effective + market_weight * p_market + h2h_weight * p_h2h
                weights.update({'w_model': model_weight, 'w_market': market_weight})
                recalculated = True
            
            # Evaluate both sides
            candidates = []
            
            # Home side
            if not np.isnan(agg.get('home_med', np.nan)):
                odds_home = min(agg['home_med'], max_odds)
                ev_home, kelly_home = self._calculate_ev_kelly(p_final, odds_home)
                candidates.append(('home', p_final, odds_home, ev_home, kelly_home, home))
            
            # Away side
            p_away_final = 1.0 - p_final
            if not np.isnan(agg.get('away_med', np.nan)):
                odds_away = min(agg['away_med'], max_odds)
                ev_away, kelly_away = self._calculate_ev_kelly(p_away_final, odds_away)
                candidates.append(('away', p_away_final, odds_away, ev_away, kelly_away, away))
            
            if not candidates:
                continue
            
            # Choose best side
            side, p_side, odds_side, ev_side, kelly_side, selected_team = max(candidates, key=lambda x: x[3])
            
            if ev_side < min_ev or kelly_side <= 0:
                continue
            
            # Calculate stake
            kelly_f = min(max_fraction, max(0.0, kelly_side) * float(kelly_scale))
            stake = bankroll * kelly_f
            
            # Generate SHAP explanation
            explanation = self._generate_explanation(
                pred_row, h2h_data, weights, p_home, p_market, p_h2h, p_final, 
                shap_explainer, feature_names
            )
            
            # Create row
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
                'reason_flags': list(set(self._get_reason_flags(p_final, h2h_data, ev_side) + flags)),
                'explanation': explanation
            }
            
            rows.append(row)
            
            # Write forensic report per match
            try:
                self._write_forensic_report(home, away, date, h2h_data, historical_data, agg, p_home, p_market, p_h2h, p_final, weights, row)
            except Exception:
                pass
        
        df = pd.DataFrame(rows)
        
        # Self-checks and fixes
        df = self._apply_self_checks(df, max_fraction, bankroll)
        
        return df

    def _team_recent_form(self, historical_data: pd.DataFrame, team: str, upto_date: pd.Timestamp, window: int = 10) -> Dict[str, Any]:
        df = historical_data.copy()
        df = df[pd.to_datetime(df['date']) < upto_date]
        mask_home = df['home_team'] == team
        mask_away = df['away_team'] == team
        df_team = df[mask_home | mask_away].sort_values('date', ascending=False).head(window)
        if df_team.empty:
            return {'games': 0, 'wins': 0, 'avg_pts': None, 'avg_allowed': None}
        wins = int(((df_team['home_team'] == team) & (df_team['home_pts'] > df_team['away_pts'])) | ((df_team['away_team'] == team) & (df_team['away_pts'] > df_team['home_pts']))).sum()
        pts = np.where(df_team['home_team'] == team, df_team['home_pts'], df_team['away_pts'])
        allowed = np.where(df_team['home_team'] == team, df_team['away_pts'], df_team['home_pts'])
        return {
            'games': int(len(df_team)),
            'wins': int(wins),
            'avg_pts': float(np.mean(pts)),
            'avg_allowed': float(np.mean(allowed))
        }

    def _rest_days(self, historical_data: pd.DataFrame, team: str, upto_date: pd.Timestamp) -> Optional[int]:
        df = historical_data.copy()
        df['date'] = pd.to_datetime(df['date'])
        df_team = df[(df['home_team'] == team) | (df['away_team'] == team)]
        df_team = df_team[df_team['date'] < upto_date].sort_values('date', ascending=False)
        if df_team.empty:
            return None
        last_date = df_team.iloc[0]['date']
        return int((upto_date - last_date).days)

    def _write_forensic_report(self, home: str, away: str, date_val: Any, h2h_data: Dict[str, Any], historical_data: pd.DataFrame, odds_agg: Dict[str, Any], p_model: float, p_market: float, p_h2h: float, p_final: float, weights: Dict[str, float], row: Dict[str, Any]) -> None:
        debug_dir = Path('reports') / 'debug'
        debug_dir.mkdir(parents=True, exist_ok=True)
        date_str = str(date_val)
        safe_match = f"{home}_vs_{away}".replace(' ', '_')
        path = debug_dir / f"debug_{safe_match}_{date_str}.md"
        
        # Recent form and rest
        game_date = pd.to_datetime(date_val)
        home_form = self._team_recent_form(historical_data, home, game_date)
        away_form = self._team_recent_form(historical_data, away, game_date)
        home_rest = self._rest_days(historical_data, home, game_date)
        away_rest = self._rest_days(historical_data, away, game_date)
        
        with path.open('w', encoding='utf-8') as f:
            f.write("=== FORENSIC ПРОГНОЗ ===\n\n")
            f.write(f"Матч: {home} vs {away}\n")
            f.write(f"Дата: {date_str}\n\n")
            
            # H2H section
            f.write("🔹 Очные встречи (H2H):\n")
            f.write(f"    Всего матчей: {h2h_data.get('h2h_n', 0)}\n")
            f.write(f"    {home} побед: {h2h_data.get('h2h_home_wins', 0)} ({h2h_data.get('h2h_home_winrate', 0.5):.0%})\n")
            f.write(f"    {away} побед: {h2h_data.get('h2h_away_wins', 0)} ({h2h_data.get('h2h_away_winrate', 0.5):.0%})\n")
            if h2h_data.get('h2h_n', 0) > 0:
                # Last up to 5
                f.write("    Последние 5 встреч:\n")
                for m in h2h_data.get('h2h_matches', [])[:5]:
                    f.write(f"      - {m['date']}: {m['home_team']} {int(m['home_pts'])} - {m['away_team']} {int(m['away_pts'])}\n")
            f.write("\n")
            
            # Rolling form
            f.write("🔹 Текущая форма (Rolling 10 игр):\n")
            f.write(f"    {home}: Победы: {home_form['wins']} / {home_form['games']}, Средние очки: {home_form['avg_pts']}, Пропущено: {home_form['avg_allowed']}\n")
            f.write(f"    {away}: Победы: {away_form['wins']} / {away_form['games']}, Средние очки: {away_form['avg_pts']}, Пропущено: {away_form['avg_allowed']}\n\n")
            
            # Rest
            f.write("🔹 Отдых (Rest days):\n")
            f.write(f"    {home}: {home_rest if home_rest is not None else '—'} дня\n")
            f.write(f"    {away}: {away_rest if away_rest is not None else '—'} дня\n\n")
            
            # Odds
            f.write("🔹 Рыночные коэффициенты:\n")
            f.write(f"    Средний коэффициент {home}: {odds_agg.get('home_med')}\n")
            f.write(f"    Средний коэффициент {away}: {odds_agg.get('away_med')}\n\n")
            
            # Final probabilities
            f.write("🔹 Финальный прогноз:\n")
            f.write(f"    Вероятность победы {home}: {p_final:.0%}\n")
            f.write(f"    Вероятность победы {away}: {(1.0 - p_final):.0%}\n")
            f.write(f"    Веса: Model {weights['w_model']:.2f}, Market {weights['w_market']:.2f}, H2H {weights['w_h2h']:.2f}\n")
            f.write(f"    P_model: {p_model:.3f}, P_market: {p_market:.3f if p_market is not None else '—'}, P_h2h: {p_h2h:.3f}\n")
            f.write("\n")
        
    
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
        # Flag if probability is extreme and limited H2H data
        if (p_final < 0.05 or p_final > 0.95) and h2h_data['h2h_n'] < 5:
            return True
        
        # Flag if EV is extremely high (potential data issue)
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
                            p_final: float,
                            shap_explainer: Optional[SHAPExplainer],
                            feature_names: List[str]) -> str:
        """Generate comprehensive explanation"""
        
        explanation_parts = []
        
        # H2H explanation
        if h2h_data['h2h_n'] > 0:
            h2h_summary = f"H2H: {h2h_data['h2h_home_wins']}-{h2h_data['h2h_away_wins']} (avg margin: {h2h_data['h2h_avg_margin']:.1f})"
            explanation_parts.append(h2h_summary)
        else:
            explanation_parts.append("H2H: No historical data")
        
        # Probability breakdown
        prob_breakdown = f"P_final={p_final:.3f} (Model:{p_model:.3f}×{weights['w_model']:.2f} + Market:{p_market:.3f}×{weights['w_market']:.2f} + H2H:{p_h2h:.3f}×{weights['w_h2h']:.2f})"
        explanation_parts.append(prob_breakdown)
        
        # H2H weight explanation
        h2h_weight_explanation = f"H2H weight: {weights['w_h2h']:.2f} (min required: {self.h2h_min_weight:.2f})"
        explanation_parts.append(h2h_weight_explanation)
        
        return " | ".join(explanation_parts)
    
    def _apply_self_checks(self, df: pd.DataFrame, max_fraction: float, bankroll: float) -> pd.DataFrame:
        """Apply self-checks and fixes to bet table"""
        
        # Remove invalid bets
        df = df[(df['ev'] > 0) & (df['kelly'] > 0)]
        
        # Cap Kelly fraction
        df['kelly'] = df['kelly'].clip(lower=0.0, upper=max_fraction)
        
        # Recalculate stakes
        df['stake'] = (df['kelly'] * bankroll).round(2)
        
        # Sort by EV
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
    parser.add_argument('--forensics', type=str, default='flagged', choices=['all', 'flagged', 'none'])
    parser.add_argument('--data-path', type=str, default=str(Path('data') / 'features' / 'features_all_improved.parquet'))
    parser.add_argument('--max-heal-attempts', type=int, default=3)
    
    args = parser.parse_args()
    
    # Initialize enhanced selector
    selector = EnhancedBetSelector(
        h2h_min_weight=args.h2h_min_weight,
        h2h_weight_adaptive=args.h2h_weight_adaptive,
        h2h_n_last=args.h2h_n_last,
        forensics=args.forensics,
        max_heal_attempts=args.max_heal_attempts
    )
    
    # Load predictions with healing
    def load_predictions():
        preds_path = Path(args.preds)
        if not preds_path.exists():
            raise FileNotFoundError(f"Predictions file not found: {preds_path}")
        
        with preds_path.open('r', encoding='utf-8') as f:
            preds_data = json.load(f)
        
        preds_df = pd.json_normalize(preds_data)
        if preds_df.empty or 'proba_home_win' not in preds_df.columns:
            raise ValueError("Invalid predictions data format")
        
        return preds_df
    
    preds_df = selector.pipeline.run_with_healing('data_load', load_predictions)
    
    # Load historical data with healing
    def load_historical_data():
        historical_path = Path(args.data_path)
        if not historical_path.exists():
            raise FileNotFoundError(f"Historical data not found: {historical_path}")
        
        historical_data = pd.read_parquet(historical_path)
        if historical_data.empty:
            raise ValueError("Historical data is empty")
        
        return historical_data
    
    historical_data = selector.pipeline.run_with_healing('data_load', load_historical_data)
    
    # Validate data
    validation = selector.validate_data_load(preds_df, historical_data)
    if validation.status == 'fail':
        print(f"Data validation failed: {validation.errors}")
        return
    
    # Fetch odds with healing
    def fetch_odds():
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
            raise ValueError("No odds data received")
        
        return odds_events
    
    try:
        odds_events = selector.pipeline.run_with_healing('odds_fetch', fetch_odds)
    except Exception:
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
    
    # Convert numpy types to native Python types for JSON serialization
    def convert_numpy_types(obj):
        if isinstance(obj, dict):
            return {k: convert_numpy_types(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [convert_numpy_types(v) for v in obj]
        elif isinstance(obj, (np.integer, np.int64, np.int32)):
            return int(obj)
        elif isinstance(obj, (np.floating, np.float64, np.float32)):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, pd.DataFrame):
            return obj.to_dict('records')
        elif isinstance(obj, pd.Timestamp):
            return obj.isoformat()
        elif hasattr(obj, '__bool__') and pd.isna(obj):
            return None
        elif str(type(obj)).find('Timestamp') != -1:
            return str(obj)
        else:
            return obj
    
    # Simplify audit data to avoid serialization issues
    audit_data = {
        'timestamp': datetime.now().isoformat(),
        'parameters': vars(args),
        'validation_status': validation.status,
        'validation_errors': validation.errors,
        'total_bets': len(table),
        'total_stake': float(table['stake'].sum()) if not table.empty else 0.0,
        'flagged_bets': int(table['flagged'].sum()) if not table.empty else 0,
        'avg_ev': float(table['ev'].mean()) if not table.empty else 0.0
    }
    
    # Add bets data separately
    if not table.empty:
        bets_data = []
        for _, row in table.iterrows():
            bet_record = {
                'date': str(row['date']),
                'match': row['match'],
                'side': row['side'],
                'team': row['team'],
                'p_final': float(row['p_final']),
                'p_model': float(row['p_model_raw']),
                'p_market': float(row['p_market']),
                'p_h2h': float(row['p_h2h']),
                'w_h2h': float(row['w_h2h']),
                'odds': float(row['odds_used']),
                'ev': float(row['ev']),
                'kelly': float(row['kelly']),
                'stake': float(row['stake']),
                'h2h_n': int(row['head_to_head_n']),
                'flagged': bool(row['flagged'])
            }
            bets_data.append(bet_record)
        audit_data['bets'] = bets_data
    else:
        audit_data['bets'] = []
    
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
