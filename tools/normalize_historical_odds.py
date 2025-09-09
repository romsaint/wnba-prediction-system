#!/usr/bin/env python3
import pandas as pd
import numpy as np
from pathlib import Path

BASE = Path('data/historical_odds')
PARQUET = BASE / 'wnba_historical_odds_full.parquet'
CSV = BASE / 'wnba_historical_odds_full.csv'
JSON = BASE / 'wnba_historical_odds_full.json'

REQUIRED_COLUMNS = ['date','time','year','home_team','away_team','home_score','away_score','home_odds','away_odds','bookies_count','source','scraped_at']

def load_all() -> pd.DataFrame:
	"""Load all three formats and align columns."""
	dfp = pd.read_parquet(PARQUET)
	dfc = pd.read_csv(CSV)
	dfj = pd.read_json(JSON)
	# Ensure required columns exist
	for frame in (dfp, dfc, dfj):
		for col in REQUIRED_COLUMNS:
			if col not in frame.columns:
				frame[col] = np.nan
	# Align order
	dfp = dfp[REQUIRED_COLUMNS]
	dfc = dfc[REQUIRED_COLUMNS]
	dfj = dfj[REQUIRED_COLUMNS]
	# Concatenate
	all_df = pd.concat([dfp, dfc, dfj], ignore_index=True)
	return all_df

def normalize(df: pd.DataFrame) -> pd.DataFrame:
	"""Normalize dtypes and content for reproducible hashes across formats."""
	out = df.copy()
	# Date to ISO YYYY-MM-DD
	out['date'] = pd.to_datetime(out['date'], errors='coerce').dt.strftime('%Y-%m-%d')
	# Strings
	for c in ['time','home_team','away_team','source']:
		out[c] = out[c].astype('string')
	# Scores numeric (NaN for missing → JSON null)
	for c in ['home_score','away_score']:
		out[c] = pd.to_numeric(out[c], errors='coerce')
	# Odds float64
	for c in ['home_odds','away_odds']:
		out[c] = pd.to_numeric(out[c], errors='coerce').astype('float64')
	# Integers (nullable)
	for c in ['year','bookies_count']:
		out[c] = pd.to_numeric(out[c], errors='coerce').astype('Int64')
	# Drop dups, sort rows
	out = out.drop_duplicates(subset=['date','home_team','away_team']).sort_values(['date','home_team','away_team']).reset_index(drop=True)
	# Stable column order
	out = out[REQUIRED_COLUMNS]
	return out

def write_all(df: pd.DataFrame) -> None:
	"""Write unified dataframe to all three formats deterministically."""
	# Parquet
	df.to_parquet(PARQUET, index=False)
	# CSV: explicit NA representation
	df.to_csv(CSV, index=False, na_rep='')
	# JSON: records, ensure NaN -> null
	df.to_json(JSON, orient='records', indent=2, date_format='iso')

if __name__ == '__main__':
	all_df = load_all()
	uni = normalize(all_df)
	write_all(uni)
	print({'rows': len(uni), 'null_home_score': int(uni['home_score'].isna().sum()), 'null_away_score': int(uni['away_score'].isna().sum())})