#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
from typing import Dict, Any

import pandas as pd


def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def summarize(df: pd.DataFrame) -> Dict[str, Any]:
    num = df.select_dtypes(include=['number'])
    const_cols = [c for c in num.columns if num[c].nunique(dropna=True) <= 1]
    allnan_cols = [c for c in num.columns if num[c].isna().all()]
    nan_share = num.isna().mean().sort_values(ascending=False).head(50).to_dict()
    return {
        'rows': int(len(df)),
        'num_cols': int(num.shape[1]),
        'constant_cols': const_cols[:200],
        'allnan_cols': allnan_cols[:200],
        'top_nan_share': {k: float(v) for k, v in nan_share.items()},
    }


def main() -> None:
    feats_path = Path('data') / 'features' / 'features_all.parquet'
    if not feats_path.exists():
        print('missing_features_all')
        return
    df = pd.read_parquet(feats_path)
    out_dir = Path('reports') / 'data_quality'
    ensure_dir(out_dir)
    s = summarize(df)
    pd.Series(s).to_json(out_dir / 'summary.json', indent=2)
    # odds and wehoop presence checks
    has_odds = [c for c in df.columns if 'odds' in c.lower()]
    has_wehoop = [c for c in df.columns if 'wehoop' in c.lower()]
    pd.Series({'odds_cols': len(has_odds), 'wehoop_cols': len(has_wehoop)}).to_json(out_dir / 'sources.json', indent=2)
    print('dq_done')


if __name__ == '__main__':
    main()


