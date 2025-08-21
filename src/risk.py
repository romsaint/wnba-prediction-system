"""
Risk management utilities
"""
from typing import List, Dict
import pandas as pd


def summarize_bets(bets_df: pd.DataFrame, bank: float = 1000.0) -> Dict[str, float]:
    df = bets_df.copy()
    if 'stake' not in df.columns:
        # Compute stake from kelly stake fraction * bank if needed
        if 'home_kelly_stake' in df.columns:
            df['stake'] = df['home_kelly_stake'].fillna(0) * bank
        else:
            df['stake'] = 0.0
    total_stake = float(df['stake'].sum())
    avg_edge = float(df.get('home_edge', pd.Series([0])).mean())
    num_bets = int((df.get('bet_recommendation') != 'NO_BET').sum()) if 'bet_recommendation' in df.columns else 0
    return {
        'total_stake': total_stake,
        'avg_edge': avg_edge,
        'num_bets': num_bets,
        'stake_pct': total_stake / bank if bank > 0 else 0.0
    }
