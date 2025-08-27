#!/usr/bin/env python3
import os
import sys
from datetime import datetime, timedelta


def main() -> None:
	# Ensure project root on sys.path
	project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
	if project_root not in sys.path:
		sys.path.append(project_root)

	# Ensure env
	os.environ.setdefault('PREDICTION_DAYS', '7')

	# Lazy import to allow PYTHONPATH resolution
	from wnba_prediction_system_v2 import WNBAPredictionSystemV2

	system = WNBAPredictionSystemV2()

	today = datetime.now()
	start_date = today.strftime('%Y%m%d')
	end_date = (today + timedelta(days=7)).strftime('%Y%m%d')

	ok = system.run_full_pipeline(start_date, end_date)
	if ok:
		print(system.predictions_file)
	else:
		raise SystemExit(1)


if __name__ == '__main__':
	main()


