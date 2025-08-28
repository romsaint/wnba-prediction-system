#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path
import subprocess


def should_retrain() -> bool:
    mon = Path('reports') / 'monitoring' / 'drift_report.json'
    econ = Path('reports') / 'economics' / 'summary.json'
    drift_flag = False
    roi_flag = False
    brier_flag = False
    if mon.exists():
        try:
            d = json.loads(mon.read_text(encoding='utf-8'))
            drift = float(d.get('avg_bin_delta', 0.0))
            drift_flag = drift > 0.10
        except Exception:
            pass
    if econ.exists():
        try:
            e = json.loads(econ.read_text(encoding='utf-8'))
            roi = e.get('roi')
            if roi is not None:
                roi_flag = float(roi) < -0.05
        except Exception:
            pass
    cv_metrics = Path('reports') / 'cv' / 'metrics.json'
    if cv_metrics.exists():
        try:
            m = json.loads(cv_metrics.read_text(encoding='utf-8'))
            brier = float(m.get('mean_brier', 0.0))
            brier_flag = brier > 0.15
        except Exception:
            pass
    return drift_flag or roi_flag or brier_flag


def main() -> None:
    if should_retrain():
        # Re-run the orchestrator end-to-end for 3 days window
        subprocess.run(['python', 'tools', 'run_all.py', '--days', '3'], check=False)
        print('retrained')
    else:
        print('no_action')


if __name__ == '__main__':
    main()


