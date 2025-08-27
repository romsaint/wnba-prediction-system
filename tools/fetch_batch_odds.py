import os
import json
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from pathlib import Path

try:
	from dotenv import load_dotenv  # type: ignore
	load_dotenv(override=True)
except Exception:
	pass

from providers.theoddsapi_client import TheOddsApiClient
from src.espn_manager import ESPNManager
from src.odds_cache import OddsDiskCache


def get_schedule(days: int = 7) -> List[Dict[str, Any]]:
	mgr = ESPNManager()
	df = mgr.get_7_day_schedule()
	if df is None or df.empty:
		return []
	return df.to_dict(orient='records')


def main() -> None:
	api_key = (os.getenv('THEODDS_API_KEY') or os.getenv('ODDS_API_KEY') or '').strip()
	client = TheOddsApiClient(api_key=api_key, cache_ttl_seconds=0)
	cache = OddsDiskCache()
	# upcoming schedule only; for historical, user can adjust to seasons
	events = get_schedule(days=7)
	TEAM_NAME_MAP = {
		"Aces": "Las Vegas Aces",
		"Dream": "Atlanta Dream",
		"Sun": "Connecticut Sun",
		"Liberty": "New York Liberty",
		"Sky": "Chicago Sky",
		"Fever": "Indiana Fever",
		"Mystics": "Washington Mystics",
		"Sparks": "Los Angeles Sparks",
		"Storm": "Seattle Storm",
		"Lynx": "Minnesota Lynx",
		"Wings": "Dallas Wings",
		"Mercury": "Phoenix Mercury",
	}
	for ev in events:
		# derive a stable event key: home@away_commence
		home = (ev.get('home_team') or '').strip()
		away = (ev.get('away_team') or '').strip()
		# Normalize for TheOddsAPI matching
		home_norm = TEAM_NAME_MAP.get(home, home)
		away_norm = TEAM_NAME_MAP.get(away, away)
		when = (ev.get('date') or '').replace(':', '').replace('-', '')
		if not home or not away:
			continue
		event_key = f"{home_norm}_vs_{away_norm}_{when}"
		if cache.read_event(event_key):
			continue
		params = {"regions": "us", "markets": "h2h,spreads,totals", "oddsFormat": "decimal", "dateFormat": "iso"}
		try:
			data = client.get_odds('basketball_wnba', params=params, use_cache=False)
			# filter for our match on normalized names
			matches = [d for d in data if str(d.get('home_team','')).lower() == home_norm.lower() and str(d.get('away_team','')).lower() == away_norm.lower()]
			if matches:
				cache.write_event(event_key, matches[0])
		except Exception:
			# skip on error; continue batch
			continue

	print('Batch odds fetch completed')


if __name__ == '__main__':
	main()
