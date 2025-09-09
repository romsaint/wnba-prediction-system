#!/usr/bin/env python3
"""
Generate upcoming WNBA predictions (next 7 days)
- Uses ESPN schedule
- Runs SimplifiedExplainWNBASystem per match
- Saves combined predictions under predictions/upcoming
"""

import os
import sys
import json
from pathlib import Path
from datetime import datetime
import logging

# Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Ensure paths are importable
ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT / 'src'
sys.path.append(str(ROOT))
sys.path.append(str(TOOLS_DIR))
sys.path.append(str(SRC_DIR))

# Imports
try:
	from src.espn_manager import ESPNManager  # type: ignore
except Exception as e:
	ESPNManager = None
	logger.warning(f"ESPNManager unavailable: {e}")

SimplifiedExplainWNBASystem = None
try:
	from simplified_explain_wnba_system import SimplifiedExplainWNBASystem as _SEWS
	SimplifiedExplainWNBASystem = _SEWS
except Exception as e1:
	try:
		from tools.simplified_explain_wnba_system import SimplifiedExplainWNBASystem as _SEWS2
		SimplifiedExplainWNBASystem = _SEWS2
	except Exception as e2:
		logger.error(f"Failed to import SimplifiedExplainWNBASystem: {e1} | {e2}")
		raise


def fetch_upcoming_matches() -> list:
	"""Fetch next 7 days schedule via ESPN; fallback to static pairs if empty."""
	matches = []
	if ESPNManager is not None:
		try:
			mgr = ESPNManager()
			df = mgr.get_7_day_schedule()
			if df is not None and not df.empty:
				for _, row in df.iterrows():
					home = str(row.get('home_team') or '').strip()
					away = str(row.get('away_team') or '').strip()
					date = str(row.get('date') or '')
					if home and away:
						matches.append({'date': date, 'home_team': home, 'away_team': away})
				logger.info(f"ESPN schedule loaded: {len(matches)} matches")
		except Exception as e:
			logger.warning(f"Failed to fetch ESPN schedule, will use fallback: {e}")
	
	if not matches:
		matches = [
			{'date': datetime.now().strftime('%Y-%m-%d'), 'home_team': 'Liberty', 'away_team': 'Sun'},
			{'date': datetime.now().strftime('%Y-%m-%d'), 'home_team': 'Aces', 'away_team': 'Storm'},
			{'date': datetime.now().strftime('%Y-%m-%d'), 'home_team': 'Sky', 'away_team': 'Fever'},
		]
		logger.info(f"Using fallback schedule: {len(matches)} matches")
	return matches


def to_markdown(preds: list, meta: dict) -> str:
	lines = []
	lines.append('# Upcoming WNBA Predictions (Simplified Explain)')
	lines.append('')
	lines.append(f"Дата формирования: {meta['created_at']}")
	lines.append(f"Период: 7 дней")
	lines.append('')
	for i, p in enumerate(preds, 1):
		lines.append(f"### {i}. {p['match']} ({p['date']})")
		lines.append(f"- Фаворит: {p['favorite']}")
		lines.append(f"- Уверенность: {p['confidence']}")
		lines.append(f"- Kelly: {p.get('kelly', 'N/A')}")
		lines.append(f"- Рекомендация: {p['recommendation']}")
		lines.append('')
	return "\n".join(lines)


def main():
	out_dir = Path('predictions') / 'upcoming'
	out_dir.mkdir(parents=True, exist_ok=True)

	# Build system
	system = SimplifiedExplainWNBASystem()
	system.load_data()

	# Fetch schedule
	matches = fetch_upcoming_matches()

	predictions = []
	for m in matches:
		home = m['home_team']
		away = m['away_team']
		date = m.get('date') or ''
		try:
			report = system.generate_comprehensive_report(home, away)
			sum_ = report.get('summary', {})
			predictions.append({
				'date': date,
				'match': f"{away} @ {home}",
				'favorite': sum_.get('favorite'),
				'confidence': sum_.get('confidence'),
				'kelly': sum_.get('kelly_percentage'),
				'recommendation': sum_.get('recommendation'),
				'per_model': report.get('predictions', {}).get('per_model_probabilities', {}),
				'features_count': report.get('features', {}).get('count'),
			})
		except Exception as e:
			logger.error(f"Prediction failed for {away} @ {home}: {e}")
			continue

	# Save combined
	ts = datetime.now().strftime('%Y%m%d_%H%M%S')
	json_path = out_dir / f'ultimate_wnba_predictions_{ts}.json'
	md_path = out_dir / f'ultimate_wnba_predictions_{ts}.md'

	bundle = {
		'meta': {
			'created_at': datetime.now().isoformat(),
			'system': 'Simplified Ultimate WNBA Explain System',
			'window_days': 7,
			'count': len(predictions),
		},
		'predictions': predictions,
	}
	json_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding='utf-8')
	md_path.write_text(to_markdown(predictions, bundle['meta']), encoding='utf-8')

	print('Saved:')
	print(json_path)
	print(md_path)


if __name__ == '__main__':
	main()
