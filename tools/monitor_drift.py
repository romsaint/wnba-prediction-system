#!/usr/bin/env python3
"""
Minimal monitoring: compares current preds calibration against a rolling baseline.

Inputs:
- reports/cv/calibration_overall.csv (current)
- reports/monitoring/baseline_calibration_overall.csv (baseline; created on first run)

Outputs:
- reports/monitoring/drift_report.json
"""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd


def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def main() -> None:
    cv_dir = Path('reports') / 'cv'
    mon_dir = Path('reports') / 'monitoring'
    ensure_dir(mon_dir)
    cur_path = cv_dir / 'calibration_overall.csv'
    if not cur_path.exists():
        print('no_calibration')
        return
    cur = pd.read_csv(cur_path)
    base_path = mon_dir / 'baseline_calibration_overall.csv'
    if not base_path.exists():
        cur.to_csv(base_path, index=False)
        with (mon_dir / 'drift_report.json').open('w', encoding='utf-8') as f:
            json.dump({'status': 'baseline_created'}, f, indent=2)
        print('baseline_created')
        return
    base = pd.read_csv(base_path)
    # Align by bin label string
    cur_s = cur.copy()
    base_s = base.copy()
    cur_s['bin'] = cur_s['bin'].astype(str)
    base_s['bin'] = base_s['bin'].astype(str)
    merged = cur_s.merge(base_s, on='bin', how='inner', suffixes=('_cur', '_base'))
    if merged.empty:
        with (mon_dir / 'drift_report.json').open('w', encoding='utf-8') as f:
            json.dump({'status': 'no_overlap'}, f, indent=2)
        print('no_overlap')
        return
    merged['abs_calib_diff'] = (merged['avg_pred_cur'] - merged['avg_obs_cur']).abs() - (merged['avg_pred_base'] - merged['avg_obs_base']).abs()
    mean_delta = float(merged['abs_calib_diff'].mean())
    report = {
        'bins_compared': int(len(merged)),
        'mean_abs_calibration_delta': mean_delta,
        'threshold_flag': mean_delta > 0.05
    }
    with (mon_dir / 'drift_report.json').open('w', encoding='utf-8') as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()


