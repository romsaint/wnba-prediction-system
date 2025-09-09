#!/usr/bin/env python3
"""
Production cleanup utility
- Remove predictions/explain artifacts
- Keep only the latest predictions/upcoming files
- Write reports/production_cleanup_summary.json with deleted/kept and pipeline status
"""

import os
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict

ROOT = Path(__file__).resolve().parents[1]
PRED_DIR = ROOT / 'predictions'
EXPLAIN_DIR = PRED_DIR / 'explain'
UPCOMING_DIR = PRED_DIR / 'upcoming'
REPORTS_DIR = ROOT / 'reports'


def list_files(dir_path: Path) -> List[Path]:
	return sorted([p for p in dir_path.glob('*') if p.is_file()], key=lambda p: p.stat().st_mtime, reverse=True)


def ensure_dirs():
	REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def cleanup() -> Dict:
	deleted: List[str] = []
	kept: List[str] = []
	kept_latest: List[str] = []

	# Remove explain artifacts entirely
	if EXPLAIN_DIR.exists():
		for p in sorted(EXPLAIN_DIR.rglob('*'), reverse=True):
			try:
				if p.is_file():
					p.unlink()
				else:
					p.rmdir()
			except Exception:
				pass
		try:
			EXPLAIN_DIR.rmdir()
			deleted.append(str(EXPLAIN_DIR))
		except Exception:
			pass

	# Trim upcoming: keep only the newest json/md pair, delete others
	if UPCOMING_DIR.exists():
		files = list_files(UPCOMING_DIR)
		if files:
			latest = files[0]
			# keep the newest json/md with same timestamp prefix if present
			latest_ts = latest.stem.split('_')[-1]
			to_keep = []
			for f in files:
				if latest_ts in f.stem:
					to_keep.append(f)
			for f in files:
				if f not in to_keep:
					try:
						deleted.append(str(f))
						f.unlink()
					except Exception:
						pass
			kept_latest = [str(f) for f in to_keep]

	# Kept roots
	for path in ['src','tools','theoddsapi','predictions/upcoming','tools/generate_upcoming_predictions.py','tools/simplified_explain_wnba_system.py','src/espn_manager.py','src/external_apis.py']:
		p = ROOT / path
		if p.exists():
			kept.append(str(p))

	return {
		'timestamp': datetime.now().isoformat(),
		'deleted': deleted,
		'kept': kept,
		'kept_upcoming_latest': kept_latest,
	}


def main():
	ensure_dirs()
	summary = cleanup()
	# pipeline status will be updated by the caller after running generation
	summary['pipeline'] = {'status': 'pending', 'latest_json': None, 'latest_md': None}
	out_path = REPORTS_DIR / 'production_cleanup_summary.json'
	out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
	print(str(out_path))


if __name__ == '__main__':
	main()
