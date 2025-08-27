import os
import json
import traceback
from datetime import datetime

try:
    from dotenv import load_dotenv  # type: ignore
    load_dotenv(override=True)
except Exception:
    pass

from providers.theoddsapi_client import TheOddsApiClient
from providers.sportradar_client import SportradarClient
def main() -> None:
    odds_key = (os.getenv("THEODDS_API_KEY") or os.getenv("ODDS_API_KEY") or "").strip()
    sr_key = (os.getenv("SPORTRADAR_API_KEY") or "").strip()

    result = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "errors": [],
    }

    # TheOddsAPI validation via /sports then odds (live, no cache)
    try:
        if not odds_key:
            raise RuntimeError("ODDS_API_KEY missing")
        odds_client = TheOddsApiClient(api_key=odds_key, cache_ttl_seconds=0)
        # quick key validation
        try:
            sports = odds_client.get_sports(use_cache=False)
            result["sports_count"] = len(sports) if isinstance(sports, list) else None
        except Exception:
            result["errors"].append("TheOddsAPI /sports: " + traceback.format_exc())
        params = {
            "regions": "us",
            "markets": "h2h,spreads,totals",
            "oddsFormat": "decimal",
            "dateFormat": "iso",
        }
        odds_data = odds_client.get_odds("basketball_wnba", params=params, use_cache=False)
        result["odds_count"] = len(odds_data) if isinstance(odds_data, list) else None
        result["odds_sample"] = (odds_data[:1] if isinstance(odds_data, list) else odds_data)
    except Exception:
        result["errors"].append("TheOddsAPI: " + traceback.format_exc())
        result["odds_count"] = None

    # Sportradar daily schedule (live, no cache)
    try:
        if not sr_key:
            raise RuntimeError("SPORTRADAR_API_KEY missing")
        today = datetime.utcnow().date()
        sr_client = SportradarClient(api_key=sr_key, cache_ttl_seconds=0)
        sched = sr_client.daily_schedule(today.year, today.month, today.day, use_cache=False)
        result["sportradar_has_schedule"] = bool(sched)
        if isinstance(sched, dict):
            result["sportradar_sample_keys"] = list(sched.keys())[:10]
        else:
            result["sportradar_sample_keys"] = None
    except Exception:
        result["errors"].append("Sportradar: " + traceback.format_exc())
        result["sportradar_has_schedule"] = None

    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()


