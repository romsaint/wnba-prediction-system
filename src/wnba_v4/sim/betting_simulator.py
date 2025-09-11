"""Betting simulator with Kelly sizing, caps, and decision logging (scaffold)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple
from pathlib import Path
import numpy as np


@dataclass
class BettingConfig:
    fractional_kelly: float = 0.25
    max_kelly_cap: float = 0.07
    min_edge: float = 0.03


def moneyline_to_prob(ml: float) -> float:
    if ml > 0:
        return 100 / (ml + 100)
    return -ml / (-ml + 100)


def kelly_fraction(p: float, d: float) -> float:
    # p: model win prob, d: decimal odds
    b = d - 1.0
    return (p * (b + 1) - 1) / b if b > 0 else 0.0


def decide_bet(model_prob: float, market_ml: float, cfg: BettingConfig) -> Dict[str, float]:
    market_prob = moneyline_to_prob(market_ml)
    edge = model_prob - market_prob
    if edge < cfg.min_edge:
        return {"bet": 0.0, "edge": edge}
    # convert moneyline to decimal odds
    d = (market_ml / 100 + 1) if market_ml > 0 else (100 / -market_ml + 1)
    raw = kelly_fraction(model_prob, d)
    bet = max(0.0, min(cfg.fractional_kelly * raw, cfg.max_kelly_cap))
    return {"bet": bet, "edge": edge, "decimal_odds": d}


def simulate_scores(mu_margin: float, sigma_margin: float, n: int = 10000) -> Tuple[float, float]:
    """Monte Carlo simulate margin; return P(home win) and expected margin.
    Placeholder using Gaussian distribution.
    """
    sims = np.random.normal(mu_margin, sigma_margin, size=n)
    p_home = float((sims > 0).mean())
    exp_margin = float(sims.mean())
    return p_home, exp_margin



def expected_value(model_prob: float, decimal_odds: float) -> float:
    """Expected value per unit stake using decimal odds."""
    b = decimal_odds - 1.0
    return model_prob * b - (1.0 - model_prob)


def log_bet(decisions: list, *, game_id: str, team: str, model_prob: float, market_ml: float, bet_frac: float, decimal_odds: float, ev: float, reason: str) -> None:
    decisions.append({
        "game_id": game_id,
        "team": team,
        "model_prob": model_prob,
        "market_ml": market_ml,
        "decimal_odds": decimal_odds,
        "bet_fraction": bet_frac,
        "ev": ev,
        "reason": reason,
    })

