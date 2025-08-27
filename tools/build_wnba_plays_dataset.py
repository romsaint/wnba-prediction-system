import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd


def parse_clock_to_seconds(clock_display: Optional[str]) -> Optional[int]:
    if not clock_display or not isinstance(clock_display, str):
        return None
    try:
        parts = clock_display.split(":")
        if len(parts) != 2:
            return None
        minutes = int(parts[0])
        seconds = int(parts[1])
        return minutes * 60 + seconds
    except Exception:
        return None


def extract_participants(play: Dict[str, Any]) -> List[str]:
    participants: List[str] = []
    try:
        # keys like participants.0.athlete.id, participants.1.athlete.id, ...
        for key, value in play.items():
            if key.startswith("participants") and key.endswith("athlete.id"):
                if value is None:
                    continue
                participants.append(str(value))
    except Exception:
        pass
    return participants


def process_game_file(fp: Path) -> pd.DataFrame:
    with fp.open("r", encoding="utf-8") as f:
        data = json.load(f)

    game_id = data.get("gameId") or data.get("id")
    home_team_id = data.get("homeTeamId") or data.get("home_team_id")
    away_team_id = data.get("awayTeamId") or data.get("away_team_id")
    season = data.get("season")
    season_type = data.get("seasonType")

    plays: List[Dict[str, Any]] = data.get("plays") or []

    # Determine winner from final scores if present in game-level or last play
    home_final = data.get("homeScore")
    away_final = data.get("awayScore")
    if (home_final is None or away_final is None) and plays:
        # try last scoring snapshot in plays
        for p in reversed(plays):
            if p.get("homeScore") is not None and p.get("awayScore") is not None:
                home_final = p.get("homeScore")
                away_final = p.get("awayScore")
                break

    winner = None
    try:
        if home_final is not None and away_final is not None:
            winner = home_team_id if int(home_final) > int(away_final) else away_team_id
    except Exception:
        winner = None

    rows: List[Dict[str, Any]] = []
    for p in plays:
        period = p.get("period.number") or p.get("period", {}).get("number")
        clock_display = p.get("clock.displayValue")
        seconds = parse_clock_to_seconds(clock_display)
        home_score = p.get("homeScore")
        away_score = p.get("awayScore")
        diff_score = None
        if home_score is not None and away_score is not None:
            try:
                diff_score = int(home_score) - int(away_score)
            except Exception:
                diff_score = None
        shooting_play = bool(p.get("shootingPlay", False))
        scoring_play = bool(p.get("scoringPlay", False))
        participants = extract_participants(p)

        rows.append({
            "gameId": game_id,
            "period": period,
            "seconds": seconds,
            "homeScore": home_score,
            "awayScore": away_score,
            "diffScore": diff_score,
            "shootingPlay": shooting_play,
            "scoringPlay": scoring_play,
            "homeTeamId": home_team_id,
            "awayTeamId": away_team_id,
            "season": season,
            "seasonType": season_type,
            "winner": winner,
            "participants": participants,
        })

    return pd.DataFrame(rows)


def build_dataset(input_dir: str, output_csv: str) -> None:
    src = Path(input_dir)
    assert src.exists() and src.is_dir(), f"Input directory not found: {input_dir}"
    all_rows: List[pd.DataFrame] = []
    for fp in sorted(src.glob("*.json")):
        try:
            df = process_game_file(fp)
            if not df.empty:
                all_rows.append(df)
        except Exception:
            # Skip corrupted files gracefully
            continue
    if not all_rows:
        pd.DataFrame(columns=[
            "gameId","period","seconds","homeScore","awayScore","diffScore",
            "shootingPlay","scoringPlay","homeTeamId","awayTeamId","season","seasonType","winner","participants"
        ]).to_csv(output_csv, index=False)
        return
    out_df = pd.concat(all_rows, ignore_index=True)
    # Normalize participants list to JSON strings for CSV friendliness
    out_df["participants"] = out_df["participants"].apply(lambda x: json.dumps(x, ensure_ascii=False) if isinstance(x, list) else "[]")
    Path(output_csv).parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(output_csv, index=False)


if __name__ == "__main__":
    # Default paths; can be overridden by environment variables
    input_dir = os.getenv("WNBA_PLAYS_INPUT_DIR", "d:/acode/wnba-betting/datawnba2")
    output_csv = os.getenv("WNBA_PLAYS_OUTPUT_CSV", "data/wnba_plays_dataset.csv")
    build_dataset(input_dir, output_csv)


