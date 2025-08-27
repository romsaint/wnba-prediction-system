#!/usr/bin/env python3
import os
import sys
import json
from pathlib import Path
from datetime import datetime, timedelta

try:
    from dotenv import load_dotenv  # type: ignore
    load_dotenv(override=True)
except Exception:
    pass

import logging


def _ensure_sys_paths() -> None:
    # Add project root and src to sys.path for module imports
    try:
        root = Path(__file__).resolve().parents[1]
        src = root / 'src'
        for p in [root, src]:
            sp = str(p)
            if sp not in sys.path:
                sys.path.insert(0, sp)
    except Exception:
        pass


def ensure_dirs() -> None:
    Path('logs').mkdir(exist_ok=True)
    Path('data/raw').mkdir(parents=True, exist_ok=True)
    Path('data/raw/traces').mkdir(parents=True, exist_ok=True)


def validate_theoddsapi() -> None:
    try:
        _ensure_sys_paths()
        from providers.theoddsapi_client import TheOddsApiClient
        api_key = (os.getenv('THEODDS_API_KEY') or os.getenv('ODDS_API_KEY') or '').strip()
        client = TheOddsApiClient(api_key=api_key, cache_ttl_seconds=0)
        sports = client.get_sports(use_cache=False)
        logging.info(f"TheOddsAPI sports fetched: {len(sports)} entries")
    except Exception as e:
        logging.warning(f"TheOddsAPI validation failed: {e}")


def fetch_odds_batch() -> None:
    try:
        # Run the odds fetcher script without requiring package imports
        import runpy
        runpy.run_path(str(Path('tools') / 'fetch_batch_odds.py'), run_name='__main__')
    except Exception as e:
        logging.warning(f"fetch_batch_odds failed: {e}")


def get_next_days_schedule(days: int = 3):
    try:
        _ensure_sys_paths()
        from src.espn_manager import ESPNManager
        mgr = ESPNManager()
        df = mgr.get_7_day_schedule()
        if df is None or df.empty:
            return []
        # filter to next N days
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


def run_predictions(days: int = 3, save_path: str | None = None) -> str:
    _ensure_sys_paths()
    try:
        import wnba_betting_v3 as wb3
    except Exception:
        # Fallback: load module from file path if import fails
        from importlib.machinery import SourceFileLoader
        mod = SourceFileLoader('wnba_betting_v3', str(Path('wnba_betting_v3.py'))).load_module()
        wb3 = mod  # type: ignore
    system = wb3.WNBABettingV3()
    system.load_data()
    system.train_system()
    schedule = get_next_days_schedule(days=days)
    if not schedule:
        # fallback: leave sample from main()
        schedule = [
            {'date': (datetime.utcnow().date()).isoformat(), 'home_team': 'Liberty', 'away_team': 'Sun'}
        ]
    preds = system.generate_predictions(schedule)
    fn = system.save_predictions(preds, filename=save_path)
    return fn


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('logs/run_all.log', encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    ensure_dirs()
    validate_theoddsapi()
    fetch_odds_batch()
    out_file = run_predictions(days=int(os.getenv('RUN_DAYS', '3')))
    # aggregate external predictions (optional inputs)
    try:
        import tools.aggregate_external_predictions as agg
        agg.main()
    except Exception as e:
        logging.warning(f"aggregate_external_predictions failed: {e}")
    logging.info(f"Predictions saved to {out_file}")
    # Print quick top 5 by confidence
    try:
        with open(out_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        preds = data.get('predictions', [])
        def conf_float(p):
            try:
                return float(str(p.get('confidence','0').rstrip('%')))
            except Exception:
                return 0.0
        preds_sorted = sorted(preds, key=conf_float, reverse=True)[:5]
        logging.info("Top 5 predictions by confidence:")
        for p in preds_sorted:
            logging.info(f"{p.get('date')} {p.get('match')} favorite={p.get('favorite')} conf={p.get('confidence')} odds={p.get('odds')} ER={p.get('expected_return')} Kelly={p.get('kelly')}")
    except Exception as e:
        logging.warning(f"Failed to print top 5: {e}")


if __name__ == '__main__':
    main()


