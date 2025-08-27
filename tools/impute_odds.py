import json
import os
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd


def compute_team_season_avg(df_matches: pd.DataFrame) -> Dict[str, float]:
	avg: Dict[str, float] = {}
	if df_matches.empty:
		return avg
	# expected: columns ['team','odds_decimal'] per appearance; this is a simple placeholder
	for team, grp in df_matches.groupby('team'):
		try:
			avg[team] = float(grp['odds_decimal'].astype(float).mean())
		except Exception:
			continue
	return avg


def imply_probability_from_point_diff(point_diff: float) -> float:
	# Sigmoid approximation from point spread to win prob
	import math
	return 1.0 / (1.0 + math.exp(-0.1 * point_diff))


def main() -> None:
	# Load plays dataset for heuristic diff if needed
	plays_csv = os.getenv('WNBA_PLAYS_DATASET', 'data/wnba_plays_dataset.csv')
	out_path = os.getenv('WNBA_IMPUTED_ODDS', 'data/imputed_odds.csv')
	if not Path(plays_csv).exists():
		print('No plays dataset found; skipping')
		return
	df = pd.read_csv(plays_csv)
	# Aggregate last known score diff per game as a simple proxy
	df_last = df.sort_values(['gameId', 'period', 'seconds']).groupby('gameId').tail(1)
	df_last['point_diff'] = df_last['diffScore']
	# Convert to implied probability for home team
	df_last['home_win_prob_proxy'] = df_last['point_diff'].apply(lambda d: imply_probability_from_point_diff(float(d)) if pd.notnull(d) else 0.5)
	df_last[['gameId', 'homeTeamId', 'awayTeamId', 'home_win_prob_proxy']].to_csv(out_path, index=False)
	print(f'Wrote imputed odds proxy to {out_path}')


if __name__ == '__main__':
	main()
