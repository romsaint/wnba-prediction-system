#!/usr/bin/env python3
import os
import json
from pathlib import Path
from datetime import datetime, timedelta

try:
	from dotenv import load_dotenv  # type: ignore
	load_dotenv(override=True)
except Exception:
	pass

import logging


def load_local_json(path: str):
	try:
		p = Path(path)
		if p.exists():
			with p.open('r', encoding='utf-8') as f:
				return json.load(f)
	except Exception:
		return None
	return None


def get_schedule(days: int = 3):
	try:
		from src.espn_manager import ESPNManager
		mgr = ESPNManager()
		df = mgr.get_7_day_schedule()
		if df is None or df.empty:
			return []
		today = datetime.utcnow().date()
		end = today + timedelta(days=days)
		out = []
		for _, row in df.iterrows():
			try:
				d = datetime.strptime(str(row.get('date')), '%Y-%m-%d').date()
			except Exception:
				continue
			if today <= d <= end:
				out.append({
					'date': str(d),
					'home_team': row.get('home_team'),
					'away_team': row.get('away_team')
				})
		return out
	except Exception:
		return []


def main():
	logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
	Path('data').mkdir(exist_ok=True)
	# Hooks: try to read pre-scraped external sources, or leave placeholders
	schedule = get_schedule(days=int(os.getenv('RUN_DAYS', '3')))
	# Placeholder loaders (user can drop files in data/external/..)
	espn_pick = load_local_json('data/external/espn_predictions.json') or {}
	sportsgambler_pick = load_local_json('data/external/sportsgambler_predictions.json') or {}
	bookmaker_lines = load_local_json('data/external/bookmaker_lines.json') or {}

	results = []
	for m in schedule:
		home = m.get('home_team')
		away = m.get('away_team')
		date = m.get('date')
		key = f"{away}@{home}:{date}"
		results.append({
			'match': key,
			'espn': espn_pick.get(key),
			'sportsgambler': sportsgambler_pick.get(key),
			'bookmakers': bookmaker_lines.get(key),
		})

	out = {
		'generated_at': datetime.now().isoformat(),
		'source_notes': 'This file aggregates external predictions if present in data/external/*.json. Keys use pattern away@home:YYYY-MM-DD',
		'entries': results
	}
	out_path = 'data/external_predictions.json'
	with open(out_path, 'w', encoding='utf-8') as f:
		json.dump(out, f, ensure_ascii=False, indent=2)
	logging.info(f'External predictions aggregated at {out_path}')


if __name__ == '__main__':
	main()
