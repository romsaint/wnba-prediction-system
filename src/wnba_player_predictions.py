import json
import os
import time
import math
import gzip
import uuid
import queue
import atexit
import signal
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

try:
    import lightgbm as lgb
except Exception:  # noqa: BLE001
    lgb = None

try:
    from xgboost import XGBClassifier
except Exception:  # noqa: BLE001
    XGBClassifier = None

from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import log_loss
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from dateutil import parser as date_parser
import pytz
from datetime import datetime, timedelta
import joblib
import logging


LOGS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
os.makedirs(LOGS_DIR, exist_ok=True)

logging.basicConfig(
    filename=os.path.join(LOGS_DIR, "player_system.log"),
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)


def utc_now() -> datetime:
    return datetime.utcnow().replace(tzinfo=pytz.UTC)


def load_dotenv_if_present() -> None:
    dotenv_path = os.path.join(os.getcwd(), ".env")
    if os.path.exists(dotenv_path):
        try:
            with open(dotenv_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip().strip('"').strip("'")
                    if key and val and key not in os.environ:
                        os.environ[key] = val
        except Exception as e:  # noqa: BLE001
            logging.warning("Failed loading .env: %s", e)


class CachingHTTPClient:
    def __init__(self, cache_ttl_seconds: int = 300) -> None:
        self.cache_ttl_seconds = cache_ttl_seconds
        self._cache: Dict[str, Tuple[float, Any]] = {}
        self._session = requests.Session()
        retry = Retry(
            total=3,
            read=3,
            connect=3,
            backoff_factor=0.5,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry)
        self._session.mount("http://", adapter)
        self._session.mount("https://", adapter)

    def get_json(self, url: str, headers: Optional[Dict[str, str]] = None, params: Optional[Dict[str, Any]] = None) -> Any:
        cache_key = f"GET::{url}::{json.dumps(params or {}, sort_keys=True)}"
        now = time.time()
        if cache_key in self._cache:
            cached_at, payload = self._cache[cache_key]
            if now - cached_at < self.cache_ttl_seconds:
                return payload
        response = self._session.get(url, headers=headers, params=params, timeout=15)
        response.raise_for_status()
        payload = response.json()
        self._cache[cache_key] = (now, payload)
        return payload


class ESPNClient:
    BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba"

    def __init__(self, http: CachingHTTPClient) -> None:
        self.http = http

    def get_upcoming_schedule(self, start_date: datetime, end_date: datetime) -> List[Dict[str, Any]]:
        start_str = start_date.strftime("%Y%m%d")
        end_str = end_date.strftime("%Y%m%d")
        url = f"{self.BASE}/scoreboard"
        params = {"dates": f"{start_str}-{end_str}"}
        data = self.http.get_json(url, params=params)
        events = data.get("events", [])
        return events

    def extract_matches(self, events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        matches: List[Dict[str, Any]] = []
        for ev in events:
            competitions = ev.get("competitions", [])
            if not competitions:
                continue
            comp = competitions[0]
            competitors = comp.get("competitors", [])
            if len(competitors) != 2:
                continue
            home = next((c for c in competitors if c.get("homeAway") == "home"), None)
            away = next((c for c in competitors if c.get("homeAway") == "away"), None)
            if not home or not away:
                continue
            date_str = ev.get("date")
            try:
                start_time = date_parser.isoparse(date_str)
            except Exception:  # noqa: BLE001
                start_time = utc_now()
            matches.append(
                {
                    "id": ev.get("id"),
                    "start_time": start_time,
                    "home_team": home.get("team", {}).get("displayName"),
                    "away_team": away.get("team", {}).get("displayName"),
                    "home_team_id": home.get("team", {}).get("id"),
                    "away_team_id": away.get("team", {}).get("id"),
                }
            )
        return matches

    def get_team_roster(self, team_id: str) -> List[Dict[str, Any]]:
        url = f"{self.BASE}/teams/{team_id}"
        data = self.http.get_json(url)
        athletes = data.get("team", {}).get("athletes", [])
        roster: List[Dict[str, Any]] = []
        for grp in athletes:
            for a in grp.get("items", []):
                roster.append(
                    {
                        "id": a.get("id"),
                        "fullName": a.get("fullName"),
                        "position": a.get("position", {}).get("abbreviation"),
                    }
                )
        return roster


class SportradarClient:
    BASE = "https://api.sportradar.us/wnba/trial/v8/en"

    def __init__(self, http: CachingHTTPClient, api_key: Optional[str]) -> None:
        self.http = http
        self.api_key = api_key

    def _auth_params(self) -> Dict[str, Any]:
        if not self.api_key:
            return {}
        return {"api_key": self.api_key}

    def get_player_profile(self, player_id: str) -> Dict[str, Any]:
        url = f"{self.BASE}/players/{player_id}/profile.json"
        try:
            return self.http.get_json(url, params=self._auth_params())
        except Exception as e:  # noqa: BLE001
            logging.warning("Sportradar profile error for %s: %s", player_id, e)
            return {}

    def get_player_season_stats(self, season_year: int) -> Dict[str, Any]:
        url = f"{self.BASE}/seasons/{season_year}/REG/leaders.json"
        try:
            return self.http.get_json(url, params=self._auth_params())
        except Exception as e:  # noqa: BLE001
            logging.warning("Sportradar season stats error: %s", e)
            return {}

    def get_player_game_logs(self, player_id: str, season_year: int) -> Dict[str, Any]:
        url = f"{self.BASE}/seasons/{season_year}/REG/players/{player_id}/gamelogs.json"
        try:
            return self.http.get_json(url, params=self._auth_params())
        except Exception as e:  # noqa: BLE001
            logging.warning("Sportradar game logs error for %s: %s", player_id, e)
            return {}


class OddsApiClient:
    BASE = "https://api.the-odds-api.com/v4/sports/basketball_wnba/odds"

    def __init__(self, http: CachingHTTPClient, api_key: Optional[str]) -> None:
        self.http = http
        self.api_key = api_key

    def get_match_odds(self) -> List[Dict[str, Any]]:
        if not self.api_key:
            return []
        params = {"apiKey": self.api_key, "regions": "us", "markets": "h2h,totals,spreads"}
        try:
            data = self.http.get_json(self.BASE, params=params)
            return data if isinstance(data, list) else []
        except Exception as e:  # noqa: BLE001
            logging.warning("Odds API error: %s", e)
            return []


class PlayerDataLoader:
    def __init__(self, base_dir: str) -> None:
        self.base_dir = base_dir

    def _read_txt(self, filename: str) -> pd.DataFrame:
        path = os.path.join(self.base_dir, filename)
        if not os.path.exists(path):
            logging.warning("Player file missing: %s", path)
            return pd.DataFrame()
        try:
            df = pd.read_csv(path, sep=r",|\t|;|\|", engine="python")
        except Exception:
            df = pd.read_csv(path)
        # normalize column names
        df.columns = [str(c).strip() for c in df.columns]
        lower_map = {c: c.lower() for c in df.columns}
        df = df.rename(columns=lower_map)
        for col in df.columns:
            if "date" in col.lower():
                try:
                    df[col] = pd.to_datetime(df[col], errors="coerce")
                except Exception:  # noqa: BLE001
                    pass
        return df

    def load_all(self) -> pd.DataFrame:
        df2024 = self._read_txt("2024-players.txt")
        df2025 = self._read_txt("2025-players.txt")
        frames = [df for df in [df2024, df2025] if not df.empty]
        if not frames:
            return pd.DataFrame()
        df = pd.concat(frames, ignore_index=True, sort=False)
        # standardize identifiers
        if "player_id" not in df.columns:
            for alt in ["id", "playerid", "player_id", "sr_player_id"]:
                if alt in df.columns:
                    df = df.rename(columns={alt: "player_id"})
                    break
        if "player" not in df.columns:
            for alt in ["player_name", "name", "fullname"]:
                if alt in df.columns:
                    df = df.rename(columns={alt: "player"})
                    break
        if "team" not in df.columns:
            for alt in ["team_name", "team_full", "team_abbr", "teamid", "team_id", "teamcode"]:
                if alt in df.columns:
                    df = df.rename(columns={alt: "team"})
                    break
        if "team" in df.columns:
            df["team"] = df["team"].astype(str).str.strip()
        if "player" in df.columns:
            df["player"] = df["player"].astype(str).str.strip()
        # map common stat aliases
        alias_map = {
            "pts": "points",
            "reb": "rebounds",
            "oreb": "offensive_rebounds",
            "dreb": "defensive_rebounds",
            "ast": "assists",
            "min": "minutes",
            "mp": "minutes",
            "fg%": "fg_pct",
            "fg3%": "fg3_pct",
            "usg%": "usage_rate",
        }
        for alt, std in alias_map.items():
            if alt in df.columns and std not in df.columns:
                df = df.rename(columns={alt: std})
        numeric_cols = [c for c in df.columns if c not in {"player_id", "player", "team", "opponent", "position"} and not str(c).lower().endswith("date")]
        for c in numeric_cols:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        return df


class PlayerFeatureEngineer:
    def __init__(self, min_games_window: int = 3) -> None:
        self.min_games_window = min_games_window

    def compute_player_rolling(self, df: pd.DataFrame, player_id_col: str = "player_id", date_col: str = "date") -> pd.DataFrame:
        if df.empty or player_id_col not in df.columns:
            return df
        work = df.copy()
        if date_col in work.columns:
            work = work.sort_values([player_id_col, date_col])
        value_columns = [
            "points", "rebounds", "assists", "minutes", "fg_pct", "fg3_pct", "usage_rate",
        ]
        existing_values = [c for c in value_columns if c in work.columns]
        for c in existing_values:
            work[f"{c}_roll3"] = work.groupby(player_id_col)[c].transform(lambda s: s.rolling(window=3, min_periods=self.min_games_window).mean())
            work[f"{c}_roll5"] = work.groupby(player_id_col)[c].transform(lambda s: s.rolling(window=5, min_periods=self.min_games_window).mean())
            work[f"{c}_roll10"] = work.groupby(player_id_col)[c].transform(lambda s: s.rolling(window=10, min_periods=self.min_games_window).mean())
        if "minutes" in work.columns:
            work["fatigue_index"] = work.groupby(player_id_col)["minutes"].transform(lambda s: s.rolling(window=5, min_periods=self.min_games_window).sum())
        return work

    def aggregate_team_features(self, df_players: pd.DataFrame, team_col: str = "team") -> pd.DataFrame:
        if df_players.empty:
            return pd.DataFrame()
        if team_col not in df_players.columns:
            # try to discover team column heuristically
            candidates = [c for c in df_players.columns if c.lower() in {"team", "team_name", "team_full", "team_abbr", "teamid", "team_id"}]
            if candidates:
                team_col = candidates[0]
            else:
                logging.warning("No team column found in player data; cannot aggregate team features")
                return pd.DataFrame()
        agg_map: Dict[str, List[str]] = {}
        numeric_cols = df_players.select_dtypes(include=[np.number]).columns.tolist()
        if not numeric_cols:
            logging.warning("No numeric columns found in player data; cannot aggregate team features")
            return pd.DataFrame()
        for c in numeric_cols:
            agg_map[c] = ["mean", "sum"]
        grouped = df_players.groupby(team_col).agg(agg_map)
        grouped.columns = [f"{a}_{b}" for a, b in grouped.columns]
        grouped = grouped.reset_index().rename(columns={team_col: "team"})
        return grouped


class ModelManager:
    def __init__(self, models_dir: str) -> None:
        self.models_dir = models_dir
        os.makedirs(self.models_dir, exist_ok=True)

    def _winner_model_path(self) -> str:
        return os.path.join(self.models_dir, "winner_model.joblib")

    def _totals_model_path(self) -> str:
        return os.path.join(self.models_dir, "totals_model.joblib")

    def _scaler_path(self) -> str:
        return os.path.join(self.models_dir, "feature_scaler.joblib")

    def _feature_list_path(self) -> str:
        return os.path.join(self.models_dir, "feature_list.json")

    def load_models(self) -> Tuple[Optional[Any], Optional[Any], Optional[StandardScaler], List[str]]:
        winner_model = joblib.load(self._winner_model_path()) if os.path.exists(self._winner_model_path()) else None
        totals_model = joblib.load(self._totals_model_path()) if os.path.exists(self._totals_model_path()) else None
        scaler = joblib.load(self._scaler_path()) if os.path.exists(self._scaler_path()) else None
        feature_list: List[str] = []
        if os.path.exists(self._feature_list_path()):
            with open(self._feature_list_path(), "r", encoding="utf-8") as f:
                feature_list = json.load(f)
        return winner_model, totals_model, scaler, feature_list

    def save_models(self, winner_model: Any, totals_model: Any, scaler: StandardScaler, feature_list: List[str]) -> None:
        joblib.dump(winner_model, self._winner_model_path())
        joblib.dump(totals_model, self._totals_model_path())
        joblib.dump(scaler, self._scaler_path())
        with open(self._feature_list_path(), "w", encoding="utf-8") as f:
            json.dump(feature_list, f)

    def train_or_reuse_models(
        self,
        features: pd.DataFrame,
        target_winner: pd.Series,
        target_total_over: Optional[pd.Series],
    ) -> Tuple[Any, Any, StandardScaler, List[str]]:
        feature_cols = [c for c in features.columns if c not in {"match_id", "home_team", "away_team"}]
        X = features[feature_cols].fillna(0.0).astype(float)
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)
        winner_model: Any
        totals_model: Any
        if X.shape[0] >= 200 and target_winner is not None:
            winner_model = self._fit_winner_model(X_scaled, target_winner)
        else:
            loaded_winner, _, loaded_scaler, loaded_features = self.load_models()
            if loaded_winner is not None and loaded_scaler is not None and loaded_features:
                scaler = loaded_scaler
                winner_model = loaded_winner
                feature_cols = loaded_features
                X = features[feature_cols].fillna(0.0).astype(float)
                X_scaled = scaler.transform(X)
            else:
                winner_model = self._fallback_winner_model()
        if target_total_over is not None and X.shape[0] >= 200:
            totals_model = self._fit_totals_model(X_scaled, target_total_over)
        else:
            loaded_winner, loaded_totals, loaded_scaler, loaded_features = self.load_models()
            if loaded_totals is not None and loaded_scaler is not None and loaded_features:
                totals_model = loaded_totals
                scaler = loaded_scaler
                feature_cols = loaded_features
            else:
                totals_model = self._fallback_totals_model()
        self.save_models(winner_model, totals_model, scaler, feature_cols)
        return winner_model, totals_model, scaler, feature_cols

    def _fit_winner_model(self, X: np.ndarray, y: pd.Series) -> Any:
        if XGBClassifier is not None:
            model = XGBClassifier(
                n_estimators=400,
                max_depth=5,
                learning_rate=0.05,
                subsample=0.9,
                colsample_bytree=0.9,
                reg_lambda=1.0,
                objective="binary:logistic",
                eval_metric="logloss",
                n_jobs=4,
            )
            model.fit(X, y)
            return model
        model = RandomForestClassifier(n_estimators=400, max_depth=6, random_state=42, n_jobs=4)
        model.fit(X, y)
        return model

    def _fit_totals_model(self, X: np.ndarray, y: pd.Series) -> Any:
        if lgb is not None:
            model = lgb.LGBMClassifier(
                n_estimators=400,
                max_depth=-1,
                learning_rate=0.05,
                subsample=0.9,
                colsample_bytree=0.9,
                objective="binary",
                reg_lambda=1.0,
                n_jobs=4,
            )
            model.fit(X, y)
            return model
        model = LogisticRegression(max_iter=200)
        model.fit(X, y)
        return model

    def _fallback_winner_model(self) -> Any:
        return LogisticRegression(max_iter=100)

    def _fallback_totals_model(self) -> Any:
        return LogisticRegression(max_iter=100)


class PredictionOrchestrator:
    def __init__(
        self,
        data_dir: str,
        models_dir: str,
        output_json_path: str,
        min_probability_filter: float = 0.60,
    ) -> None:
        load_dotenv_if_present()
        self.http = CachingHTTPClient(cache_ttl_seconds=300)
        self.espn = ESPNClient(self.http)
        self.sr = SportradarClient(self.http, os.getenv("SPORTRADAR_API_KEY"))
        self.odds = OddsApiClient(self.http, os.getenv("ODDS_API_KEY"))
        self.loader = PlayerDataLoader(data_dir)
        self.fe = PlayerFeatureEngineer()
        self.mm = ModelManager(models_dir)
        self.output_json_path = output_json_path
        self.min_probability_filter = min_probability_filter
        self.team_name_map = self._build_team_name_map()

    def run(self, start_date: Optional[str] = None, end_date: Optional[str] = None) -> List[Dict[str, Any]]:
        start_dt, end_dt = self._resolve_dates(start_date, end_date)
        logging.info("Fetching ESPN schedule for %s - %s", start_dt, end_dt)
        events = self.espn.get_upcoming_schedule(start_dt, end_dt)
        matches = self.espn.extract_matches(events)
        if not matches:
            logging.info("No upcoming matches found")
            return []
        logging.info("Loading local player stats")
        players_df = self.loader.load_all()
        players_df = self.fe.compute_player_rolling(players_df)
        team_agg = self.fe.aggregate_team_features(players_df)
        odds_payload = self.odds.get_match_odds()
        match_odds = self._map_odds_by_team(odds_payload)
        features, meta = self._build_match_features(matches, team_agg, players_df, match_odds)
        if features.empty:
            logging.info("No features generated")
            return []
        target_winner, target_total = self._build_targets_placeholder(features)
        winner_model, totals_model, scaler, feature_cols = self.mm.train_or_reuse_models(features, target_winner, target_total)
        X_pred = features[feature_cols].fillna(0.0).astype(float)
        Xs = scaler.transform(X_pred) if scaler is not None else X_pred.values
        win_probs = self._predict_proba(winner_model, Xs)
        over_probs = self._predict_proba(totals_model, Xs)
        output = self._assemble_output(features, meta, win_probs, over_probs)
        filtered = [o for o in output if o.get("win_probability", 0.0) >= self.min_probability_filter * 100.0]
        self._append_json_results(filtered)
        return filtered

    def _build_team_name_map(self) -> Dict[str, str]:
        # Map ESPN display names to abbreviations used in player files
        return {
            "Atlanta Dream": "ATL",
            "Chicago Sky": "CHI",
            "Connecticut Sun": "CON",
            "Dallas Wings": "DAL",
            "Indiana Fever": "IND",
            "Las Vegas Aces": "LVA",
            "Los Angeles Sparks": "LAS",
            "Minnesota Lynx": "MIN",
            "New York Liberty": "NYL",
            "Phoenix Mercury": "PHO",
            "Seattle Storm": "SEA",
            "Washington Mystics": "WAS",
            # 2025 expansion team
            "Golden State Valkyries": "GSV",
        }

    def _resolve_dates(self, start_date: Optional[str], end_date: Optional[str]) -> Tuple[datetime, datetime]:
        eastern = pytz.timezone("US/Eastern")
        if start_date:
            s = date_parser.parse(start_date)
        else:
            s = utc_now().astimezone(eastern)
        if end_date:
            e = date_parser.parse(end_date)
        else:
            e = s + timedelta(days=6)
        return s, e

    def _map_odds_by_team(self, odds_payload: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        mapping: Dict[str, Dict[str, Any]] = {}
        for ev in odds_payload:
            teams = ev.get("bookmakers", [{}])[0].get("markets", [])
            home = ev.get("home_team")
            away = ev.get("away_team")
            mapping_key = f"{away} @ {home}"
            mapping[mapping_key] = {"raw": ev, "home": home, "away": away}
        return mapping

    def _build_match_features(
        self,
        matches: List[Dict[str, Any]],
        team_agg: pd.DataFrame,
        players_df: pd.DataFrame,
        match_odds: Dict[str, Dict[str, Any]],
    ) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
        rows: List[Dict[str, Any]] = []
        meta: List[Dict[str, Any]] = []
        for m in matches:
            home_disp = str(m["home_team"]).strip()
            away_disp = str(m["away_team"]).strip()
            home = self.team_name_map.get(home_disp, home_disp)
            away = self.team_name_map.get(away_disp, away_disp)
            match_id = m.get("id") or str(uuid.uuid4())
            home_row = team_agg[team_agg["team"] == home]
            away_row = team_agg[team_agg["team"] == away]
            if home_row.empty or away_row.empty:
                continue
            feature_row: Dict[str, float] = {"match_id": match_id, "home_team": home, "away_team": away}
            for col in home_row.columns:
                if col == "team":
                    continue
                feature_row[f"home_{col}"] = float(home_row[col].values[0])
            for col in away_row.columns:
                if col == "team":
                    continue
                feature_row[f"away_{col}"] = float(away_row[col].values[0])
            feature_row["home_advantage"] = 1.0
            feature_row["rest_days_home"] = 2.0
            feature_row["rest_days_away"] = 2.0
            feature_row["odds_home_money"] = np.nan
            feature_row["odds_away_money"] = np.nan
            key = f"{away} @ {home}"
            if key in match_odds:
                raw = match_odds[key]["raw"]
                try:
                    bookmakers = raw.get("bookmakers", [])
                    if bookmakers:
                        markets = bookmakers[0].get("markets", [])
                        for mk in markets:
                            if mk.get("key") == "h2h":
                                outcomes = mk.get("outcomes", [])
                                for o in outcomes:
                                    if o.get("name") == home:
                                        feature_row["odds_home_money"] = float(o.get("price", np.nan))
                                    elif o.get("name") == away:
                                        feature_row["odds_away_money"] = float(o.get("price", np.nan))
                except Exception:  # noqa: BLE001
                    pass
            rows.append(feature_row)
            meta.append(
                {
                    "match_id": match_id,
                    "start_time": m.get("start_time"),
                    "match": f"{away_disp} @ {home_disp}",
                    "home": home_disp,
                    "away": away_disp,
                }
            )
        return pd.DataFrame(rows), meta

    def _build_targets_placeholder(self, features: pd.DataFrame) -> Tuple[pd.Series, Optional[pd.Series]]:
        y = pd.Series(np.zeros(len(features), dtype=int))
        y_totals = pd.Series(np.zeros(len(features), dtype=int))
        return y, y_totals

    def _predict_proba(self, model: Any, X: np.ndarray) -> np.ndarray:
        try:
            proba = model.predict_proba(X)
            if proba.ndim == 2 and proba.shape[1] == 2:
                return proba[:, 1]
            if proba.ndim == 1:
                return proba
        except Exception:
            try:
                preds = model.predict(X)
                return np.clip(preds.astype(float), 0.0, 1.0)
            except Exception:  # noqa: BLE001
                return np.full(X.shape[0], 0.5)
        return np.full(X.shape[0], 0.5)

    def _assemble_output(
        self,
        features: pd.DataFrame,
        meta: List[Dict[str, Any]],
        win_probs: np.ndarray,
        over_probs: np.ndarray,
    ) -> List[Dict[str, Any]]:
        output: List[Dict[str, Any]] = []
        for i, m in enumerate(meta):
            home = m["home"]
            away = m["away"]
            wp = float(win_probs[i])
            predicted_winner = home if wp >= 0.5 else away
            win_probability_pct = 100.0 * max(wp, 1.0 - wp)
            expected_total = 160.0 + 10.0 * float(over_probs[i] - 0.5)
            total_line = 161.5
            under_over_recommendation = "Over 161.5" if expected_total >= total_line else "Under 161.5"
            bookmaker_odds = self._extract_odds_for_match(features, m["match_id"], self.team_name_map.get(home, home), self.team_name_map.get(away, away))
            pred_for_odds = self.team_name_map.get(predicted_winner, predicted_winner)
            value_bet = self._detect_value_bet(pred_for_odds, win_probability_pct, bookmaker_odds)
            key_players = self._select_key_players(away_disp if predicted_winner == away_disp else home_disp)
            output.append(
                {
                    "date": (m.get("start_time") or utc_now()).strftime("%Y-%m-%d"),
                    "match": f"{home} vs {away}",
                    "predicted_winner": predicted_winner,
                    "win_probability": round(win_probability_pct, 2),
                    "expected_total": round(expected_total, 1),
                    "under_over_recommendation": under_over_recommendation,
                    "key_players": key_players,
                    "bookmaker_odds": bookmaker_odds,
                    "value_bet": value_bet,
                }
            )
        return output

    def _select_key_players(self, team_display_name: str) -> List[Dict[str, Any]]:
        # Placeholder until full roster/stats join: return empty for now
        return []

    def _extract_odds_for_match(self, features: pd.DataFrame, match_id: str, home: str, away: str) -> Dict[str, Any]:
        row = features[features["match_id"] == match_id]
        if row.empty:
            return {home: None, away: None, "total_line": 161.5}
        r = row.iloc[0]
        home_price = r.get("odds_home_money")
        away_price = r.get("odds_away_money")
        return {home: float(home_price) if pd.notna(home_price) else None, away: float(away_price) if pd.notna(away_price) else None, "total_line": 161.5}

    def _american_to_implied(self, price: Optional[float]) -> Optional[float]:
        if price is None or price == 0:
            return None
        if price > 0:
            return 100.0 / (price + 100.0)
        return (-price) / ((-price) + 100.0)

    def _detect_value_bet(self, predicted_winner: str, win_prob_pct: float, bookmaker_odds: Dict[str, Any]) -> bool:
        implied_home = self._american_to_implied(bookmaker_odds.get(predicted_winner))
        if implied_home is None:
            return False
        model_prob = win_prob_pct / 100.0
        return model_prob - implied_home >= 0.05

    def _append_json_results(self, results: List[Dict[str, Any]]) -> None:
        if not results:
            return
        os.makedirs(os.path.dirname(self.output_json_path), exist_ok=True)
        with open(self.output_json_path, "a", encoding="utf-8") as f:
            for r in results:
                r_with_ts = dict(r)
                r_with_ts["timestamp"] = utc_now().isoformat()
                f.write(json.dumps(r_with_ts, ensure_ascii=False) + "\n")


def main() -> None:
    base_dir = os.getcwd()
    data_dir = base_dir
    models_dir = os.path.join(base_dir, "models", "wnba_player")
    output_path = os.path.join(base_dir, "reports", "player_predictions.jsonl")
    orchestrator = PredictionOrchestrator(
        data_dir=data_dir,
        models_dir=models_dir,
        output_json_path=output_path,
        min_probability_filter=0.60,
    )
    start_date = os.getenv("PRED_START_DATE")
    end_date = os.getenv("PRED_END_DATE")
    results = orchestrator.run(start_date=start_date, end_date=end_date)
    print(json.dumps({"num_predictions": len(results), "filtered_threshold": 0.60}, ensure_ascii=False))
    for r in results:
        print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()


