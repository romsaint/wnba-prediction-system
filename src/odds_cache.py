import json
import os
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class OddsCacheConfig:
    base_dir: str = "data/cache/odds_by_event"
    ttl_seconds: int = 24 * 3600  # refresh daily


class OddsDiskCache:
    def __init__(self, config: Optional[OddsCacheConfig] = None) -> None:
        self.config = config or OddsCacheConfig()
        self.base = Path(self.config.base_dir)
        self.base.mkdir(parents=True, exist_ok=True)
        self.index_path = self.base / "index.csv"

    def _event_path(self, event_id: str) -> Path:
        return self.base / f"{event_id}.json"

    def read_event(self, event_id: str) -> Optional[Dict[str, Any]]:
        fp = self._event_path(event_id)
        if not fp.exists():
            return None
        try:
            with fp.open("r", encoding="utf-8") as f:
                payload = json.load(f)
            ts = payload.get("_cached_at")
            if ts:
                try:
                    cached_at = datetime.fromisoformat(ts.replace("Z", ""))
                    if (datetime.utcnow() - cached_at).total_seconds() > self.config.ttl_seconds:
                        return None
                except Exception:
                    pass
            return payload
        except Exception:
            return None

    def write_event(self, event_id: str, data: Dict[str, Any]) -> None:
        payload = dict(data)
        payload["_cached_at"] = datetime.utcnow().isoformat() + "Z"
        fp = self._event_path(event_id)
        try:
            with fp.open("w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False)
        except Exception:
            pass


