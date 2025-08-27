#!/usr/bin/env python3
"""
Advanced Odds Management System for WNBA (Live-only, no caching)
Features: Multiple API support, Rate limiting, Fallback mechanisms (live only)
"""

import os
import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
import time
from typing import Dict, List, Optional, Any
import json

logger = logging.getLogger(__name__)

try:
    from providers.theoddsapi_client import TheOddsApiClient
except Exception:
    TheOddsApiClient = None  # fallback if path missing

class AdvancedOddsManager:
    """Advanced odds management system with multiple APIs and fallback mechanisms"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        
        # API Configuration
        self.primary_api = {
            "name": "The Odds API",
            "key": os.getenv("THEODDS_API_KEY") or os.getenv("ODDS_API_KEY") or self.config.get("ODDS_API_KEY", ""),
            "base_url": "https://api.the-odds-api.com/v4",
            "rate_limit": 1.0,  # requests per second
            "last_request": 0
        }
        
        self.fallback_apis = [
            {
                "name": "ESPN API",
                "base_url": "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard",
                "rate_limit": 0.5,
                "last_request": 0
            },
            {
                "name": "SportsData.io",
                "key": self.config.get("SPORTSDATA_API_KEY", ""),
                "base_url": "https://api.sportsdata.io/v3/wnba/scores/json/GamesByDate",
                "rate_limit": 0.2,
                "last_request": 0
            }
        ]
        
        # Rate Limiting
        self.request_history = []
        self.max_requests_per_minute = 60
        
        # Data Quality Metrics
        self.data_quality_metrics = {
            "completeness": 0.0,
            "freshness": 0.0,
            "consistency": 0.0
        }
    
    def _rate_limit_check(self, api_name: str) -> bool:
        """Check if we can make a request to the API"""
        current_time = time.time()
        
        # Check overall rate limiting
        recent_requests = [req for req in self.request_history if current_time - req < 60]
        if len(recent_requests) >= self.max_requests_per_minute:
            logger.warning("Rate limit exceeded for all APIs")
            return False
        
        # Check specific API rate limiting
        if api_name == "The Odds API":
            api = self.primary_api
        else:
            api = next((api for api in self.fallback_apis if api["name"] == api_name), None)
            if not api:
                return False
        
        if current_time - api["last_request"] < api["rate_limit"]:
            return False
        
        return True
    
    def _update_rate_limit(self, api_name: str):
        """Update rate limit tracking"""
        current_time = time.time()
        
        if api_name == "The Odds API":
            self.primary_api["last_request"] = current_time
        else:
            for api in self.fallback_apis:
                if api["name"] == api_name:
                    api["last_request"] = current_time
                    break
        
        self.request_history.append(current_time)
        
        # Clean old requests
        self.request_history = [req for req in self.request_history if current_time - req < 60]
    
    # All caching removed by design
    
    def fetch_odds_comprehensive(self) -> pd.DataFrame:
        """Fetch odds from multiple sources with comprehensive data"""
        logger.info("Fetching comprehensive odds data...")
        
        all_odds = []
        
        # Try primary API first
        primary_odds = self._fetch_from_primary_api()
        if not primary_odds.empty:
            all_odds.append(primary_odds)
            logger.info(f"Primary API returned {len(primary_odds)} events")
        
        # Try fallback APIs
        for fallback_api in self.fallback_apis:
            if self._rate_limit_check(fallback_api["name"]):
                fallback_odds = self._fetch_from_fallback_api(fallback_api)
                if not fallback_odds.empty:
                    all_odds.append(fallback_odds)
                    logger.info(f"Fallback API {fallback_api['name']} returned {len(fallback_odds)} events")
        
        # Combine and deduplicate odds
        if all_odds:
            combined_odds = self._combine_odds_data(all_odds)
            self._update_data_quality_metrics(combined_odds)
            return combined_odds
        else:
            logger.error("All APIs failed to return odds data")
            return pd.DataFrame()
    
    def _fetch_from_primary_api(self) -> pd.DataFrame:
        """Fetch odds from The Odds API"""
        if not self._rate_limit_check("The Odds API"):
            logger.warning("Rate limit exceeded for The Odds API")
            return pd.DataFrame()
        
        try:
            sport_key = "basketball_wnba"
            params = {
                "regions": "us",
                "markets": "h2h,spreads,totals",
                "oddsFormat": "decimal",
                "dateFormat": "iso"
            }
            api_key = os.getenv("THEODDS_API_KEY") or os.getenv("ODDS_API_KEY") or self.primary_api.get("key")
            if not api_key:
                logger.error("TheOddsAPI key missing. Set ODDS_API_KEY in environment.")
                return pd.DataFrame()
            url = f"{self.primary_api['base_url']}/sports/{sport_key}/odds"
            q = {"apiKey": api_key, **params}
            logger.info(f"TheOddsAPI GET {url} params={q}")
            data = self._request_with_retry(url, params=q)
            if data is None:
                return pd.DataFrame()
            
            # Process data
            processed_data = self._process_odds_data(data)
            
            self._update_rate_limit("The Odds API")
            return pd.DataFrame(processed_data)
            
        except Exception as e:
            logger.error(f"Primary API failed: {e}")
            return pd.DataFrame()
    
    def _fetch_from_fallback_api(self, api_config: Dict[str, Any]) -> pd.DataFrame:
        """Fetch odds from fallback API"""
        if not self._rate_limit_check(api_config["name"]):
            return pd.DataFrame()
        
        try:
            if api_config["name"] == "ESPN API":
                return self._fetch_from_espn_api(api_config)
            elif api_config["name"] == "SportsData.io":
                return self._fetch_from_sportsdata_api(api_config)
            else:
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"Fallback API {api_config['name']} failed: {e}")
            return pd.DataFrame()
    
    def _fetch_from_espn_api(self, api_config: Dict[str, Any]) -> pd.DataFrame:
        """Fetch odds from ESPN API"""
        try:
            url = api_config["base_url"]
            params = {
                "dates": datetime.now().strftime("%Y%m%d"),
                "limit": 50
            }
            logger.info(f"ESPN GET {url} params={params}")
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Process ESPN data format
            processed_data = self._process_espn_data(data)
            
            self._update_rate_limit(api_config["name"])
            return pd.DataFrame(processed_data)
            
        except Exception as e:
            try:
                logger.error(f"ESPN API failed: {e}, status={getattr(e.response,'status_code',None)}, body={getattr(e.response,'text',None)}")
            except Exception:
                logger.error(f"ESPN API failed: {e}")
            return pd.DataFrame()
    
    def _fetch_from_sportsdata_api(self, api_config: Dict[str, Any]) -> pd.DataFrame:
        """Fetch odds from SportsData.io API"""
        try:
            if not api_config.get("key"):
                logger.warning("SportsData.io API key not configured")
                return pd.DataFrame()
            
            url = f"{api_config['base_url']}/{datetime.now().strftime('%Y-%m-%d')}"
            headers = {"Ocp-Apim-Subscription-Key": api_config["key"]}
            logger.info(f"SportsData GET {url} headers={headers}")
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Process SportsData.io format
            processed_data = self._process_sportsdata_data(data)
            
            self._update_rate_limit(api_config["name"])
            return pd.DataFrame(processed_data)
            
        except Exception as e:
            try:
                logger.error(f"SportsData.io API failed: {e}, status={getattr(e.response,'status_code',None)}, body={getattr(e.response,'text',None)}")
            except Exception:
                logger.error(f"SportsData.io API failed: {e}")
            return pd.DataFrame()
    
    def _process_odds_data(self, data: List[Dict]) -> List[Dict]:
        """Process raw odds data from The Odds API"""
        processed_data = []
        
        for event in data:
            try:
                home_team = event.get("home_team", "")
                away_team = event.get("away_team", "")
                commence_time = event.get("commence_time", "")
                
                # Extract comprehensive odds data
                odds_info = self._extract_comprehensive_odds(event)
                
                if odds_info["home_odds"] and odds_info["away_odds"]:
                    processed_data.append({
                        "commence_time": commence_time,
                        "home_team": home_team,
                        "away_team": away_team,
                        "home_odds": odds_info["home_odds"],
                        "away_odds": odds_info["away_odds"],
                        "home_odds_std": odds_info["home_odds_std"],
                        "away_odds_std": odds_info["away_odds_std"],
                        "spread": odds_info["spread"],
                        "total": odds_info["total"],
                        "over_odds": odds_info["over_odds"],
                        "under_odds": odds_info["under_odds"],
                        "num_bookmakers": odds_info["num_bookmakers"],
                        "bookmakers": odds_info["bookmakers"],
                        "data_source": "The Odds API",
                        "data_quality_score": odds_info["quality_score"]
                    })
            
            except Exception as e:
                logger.debug(f"Failed to process odds event: {e}")
                continue
        
        return processed_data
    
    def _extract_comprehensive_odds(self, event: Dict) -> Dict[str, Any]:
        """Extract comprehensive odds information from event"""
        home_team = event.get("home_team", "")
        away_team = event.get("away_team", "")
        
        # Initialize odds containers
        home_odds = []
        away_odds = []
        spreads = []
        totals = []
        over_odds = []
        under_odds = []
        bookmaker_names = []
        
        # Extract from all bookmakers
        for bookmaker in event.get("bookmakers", []):
            bookmaker_name = bookmaker.get("key", "unknown")
            bookmaker_names.append(bookmaker_name)
            
            for market in bookmaker.get("markets", []):
                market_key = market.get("key")
                
                if market_key == "h2h":
                    outcomes = {o.get("name"): float(o.get("price")) for o in market.get("outcomes", [])}
                    if home_team in outcomes and away_team in outcomes:
                        home_odds.append(outcomes[home_team])
                        away_odds.append(outcomes[away_team])
                
                elif market_key == "spreads":
                    for outcome in market.get("outcomes", []):
                        if outcome.get("name") == home_team:
                            spreads.append(float(outcome.get("point", 0)))
                
                elif market_key == "totals":
                    for outcome in market.get("outcomes", []):
                        if outcome.get("name") == "Over":
                            over_odds.append(float(outcome.get("price", 0)))
                            totals.append(float(outcome.get("point", 0)))
                        elif outcome.get("name") == "Under":
                            under_odds.append(float(outcome.get("price", 0)))
        
        # Calculate statistics from raw API data (no placeholders)
        home_odds_avg = np.mean(home_odds) if home_odds else None
        away_odds_avg = np.mean(away_odds) if away_odds else None
        home_odds_std = np.std(home_odds) if len(home_odds) > 1 else 0
        away_odds_std = np.std(away_odds) if len(away_odds) > 1 else 0
        
        spread_avg = np.mean(spreads) if spreads else None
        total_avg = np.mean(totals) if totals else None
        over_odds_avg = np.mean(over_odds) if over_odds else None
        under_odds_avg = np.mean(under_odds) if under_odds else None
        
        # Calculate data quality score
        quality_score = self._calculate_data_quality_score(
            len(home_odds), len(away_odds), home_odds_std, away_odds_std
        )
        
        return {
            "home_odds": home_odds_avg,
            "away_odds": away_odds_avg,
            "home_odds_std": home_odds_std,
            "away_odds_std": away_odds_std,
            "spread": spread_avg,
            "total": total_avg,
            "over_odds": over_odds_avg,
            "under_odds": under_odds_avg,
            "num_bookmakers": len(set(bookmaker_names)),
            "bookmakers": ", ".join(set(bookmaker_names)),
            "quality_score": quality_score
        }
    
    def _calculate_data_quality_score(self, home_count: int, away_count: int, 
                                    home_std: float, away_std: float) -> float:
        """Calculate data quality score (0-1)"""
        # Completeness (number of bookmakers)
        completeness = min(home_count / 5, 1.0)  # Normalize to 5+ bookmakers
        
        # Consistency (lower std = higher quality)
        consistency = max(0, 1 - (home_std + away_std) / 2)
        
        # Overall quality score
        quality_score = (completeness + consistency) / 2
        
        return round(quality_score, 3)
    
    def _process_espn_data(self, data: Dict) -> List[Dict]:
        """Process ESPN API data format"""
        processed_data = []
        
        try:
            events = data.get("events", [])
            
            for event in events:
                try:
                    # Extract basic game information
                    home_team = event.get("competitions", [{}])[0].get("competitors", [])
                    if len(home_team) >= 2:
                        home_team_name = home_team[0].get("team", {}).get("name", "")
                        away_team_name = home_team[1].get("team", {}).get("name", "")
                        
                        # ESPN doesn't provide odds, so we create placeholder data
                        processed_data.append({
                            "commence_time": event.get("date", ""),
                            "home_team": home_team_name,
                            "away_team": away_team_name,
                            "home_odds": None,
                            "away_odds": None,
                            "home_odds_std": 0,
                            "away_odds_std": 0,
                            "spread": None,
                            "total": None,
                            "over_odds": None,
                            "under_odds": None,
                            "num_bookmakers": 0,
                            "bookmakers": "",
                            "data_source": "ESPN API",
                            "data_quality_score": 0.1  # Low score due to no odds
                        })
                
                except Exception as e:
                    logger.debug(f"Failed to process ESPN event: {e}")
                    continue
        
        except Exception as e:
            logger.error(f"Failed to process ESPN data: {e}")
        
        return processed_data
    
    def _process_sportsdata_data(self, data: List[Dict]) -> List[Dict]:
        """Process SportsData.io API data format"""
        processed_data = []
        
        try:
            for game in data:
                try:
                    # Extract game information
                    home_team = game.get("HomeTeam", "")
                    away_team = game.get("AwayTeam", "")
                    game_time = game.get("DateTime", "")
                    
                    # SportsData.io doesn't provide odds, so we create placeholder data
                    processed_data.append({
                        "commence_time": game_time,
                        "home_team": home_team,
                        "away_team": away_team,
                        "home_odds": None,
                        "away_odds": None,
                        "home_odds_std": 0,
                        "away_odds_std": 0,
                        "spread": None,
                        "total": None,
                        "over_odds": None,
                        "under_odds": None,
                        "num_bookmakers": 0,
                        "bookmakers": "",
                        "data_source": "SportsData.io",
                        "data_quality_score": 0.1  # Low score due to no odds
                    })
                
                except Exception as e:
                    logger.debug(f"Failed to process SportsData.io game: {e}")
                    continue
        
        except Exception as e:
            logger.error(f"Failed to process SportsData.io data: {e}")
        
        return processed_data
    
    def _combine_odds_data(self, odds_dataframes: List[pd.DataFrame]) -> pd.DataFrame:
        """Combine and deduplicate odds data from multiple sources"""
        if not odds_dataframes:
            return pd.DataFrame()
        
        # Combine all dataframes
        combined_df = pd.concat(odds_dataframes, ignore_index=True)
        
        # Remove duplicates based on team combination and time
        combined_df = combined_df.drop_duplicates(
            subset=['home_team', 'away_team', 'commence_time'],
            keep='first'
        )
        
        # Sort by data quality score (highest first)
        combined_df = combined_df.sort_values('data_quality_score', ascending=False)
        
        logger.info(f"Combined {len(combined_df)} unique events from {len(odds_dataframes)} sources")
        return combined_df
    
    # Removed estimation to avoid dummy values; we only return real API odds
    
    def _update_data_quality_metrics(self, odds_df: pd.DataFrame):
        """Update data quality metrics"""
        if odds_df.empty:
            return
        
        # Completeness: percentage of events with odds
        completeness = 1 - odds_df['home_odds'].isna().sum() / len(odds_df)
        
        # Freshness: how recent the data is
        try:
            commence_times = pd.to_datetime(odds_df['commence_time'])
            time_diff = datetime.now() - commence_times.min()
            freshness = max(0, 1 - time_diff.total_seconds() / 3600)  # 1 hour = 0 freshness
        except:
            freshness = 0.5
        
        # Consistency: average quality score
        consistency = odds_df['data_quality_score'].mean()
        
        self.data_quality_metrics = {
            "completeness": round(completeness, 3),
            "freshness": round(freshness, 3),
            "consistency": round(consistency, 3)
        }
        
        logger.info(f"Data quality metrics updated: {self.data_quality_metrics}")
    
    def test_api_connection(self) -> bool:
        """Test if The Odds API connection is working"""
        try:
            # Try to get a simple response from the API
            test_url = f"{self.primary_api['base_url']}/sports"
            response = requests.get(test_url, params={'apiKey': self.primary_api['key']})
            return response.status_code == 200
        except Exception as e:
            logger.error(f"API connection test failed: {e}")
            return False
    
    def get_match_odds(self, home_team: str, away_team: str) -> Optional[Dict[str, Any]]:
        """Get odds for a specific match"""
        try:
            # Fetch odds for WNBA
            odds_df = self.fetch_odds_comprehensive()
            
            if odds_df.empty:
                return None
            
            # Find the specific match
            match_mask = (
                (odds_df['home_team'].str.contains(home_team, case=False, na=False)) &
                (odds_df['away_team'].str.contains(away_team, case=False, na=False))
            ) | (
                (odds_df['home_team'].str.contains(away_team, case=False, na=False)) &
                (odds_df['away_team'].str.contains(home_team, case=False, na=False))
            )
            
            match_odds = odds_df[match_mask]
            
            if match_odds.empty:
                return None
            
            # Return the first match found
            match = match_odds.iloc[0]
            
            return {
                'home_team': match['home_team'],
                'away_team': match['away_team'],
                'home_odds': match['home_odds'],
                'away_odds': match['away_odds'],
                'spread': match['spread'],
                'total': match['total'],
                'over_odds': match['over_odds'],
                'under_odds': match['under_odds'],
                'commence_time': match['commence_time'],
                'data_quality_score': match['data_quality_score']
            }
            
        except Exception as e:
            logger.error(f"Failed to get match odds for {home_team} vs {away_team}: {e}")
            return None
    
    def get_data_quality_report(self) -> Dict[str, Any]:
        """Get comprehensive data quality report"""
        report = {
            "metrics": self.data_quality_metrics,
            "overall_score": np.mean(list(self.data_quality_metrics.values())),
            "last_update": datetime.now().isoformat(),
            "rate_limit_status": {
                "requests_last_minute": len(self.request_history),
                "max_requests_per_minute": self.max_requests_per_minute
            }
        }
        return report
    
    # Cache clearing removed (no cache by design)

    def _request_with_retry(self, url: str, params: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None, max_retries: int = 3) -> Optional[Any]:
        attempt = 0
        while attempt < max_retries:
            try:
                resp = requests.get(url, params=params, headers=headers, timeout=30)
                if resp.status_code == 401:
                    logger.error(f"401 Unauthorized: url={url} params={params} headers={headers} body={resp.text}")
                    return None
                if resp.status_code == 429:
                    wait = min(2 ** attempt, 10)
                    logger.warning(f"429 Rate limited: waiting {wait}s then retry. url={url}")
                    time.sleep(wait)
                    attempt += 1
                    continue
                resp.raise_for_status()
                try:
                    return resp.json()
                except Exception:
                    logger.error(f"Failed to parse JSON: {resp.text[:500]}")
                    return None
            except requests.RequestException as e:
                status = getattr(e.response, 'status_code', None)
                body = getattr(e.response, 'text', None)
                logger.error(f"Request failed: {e}, status={status}, body={body}")
                attempt += 1
                time.sleep(min(2 ** attempt, 10))
        return None

def test_api_connection() -> bool:
    """Test TheOddsAPI key by calling /sports endpoint"""
    mgr = AdvancedOddsManager()
    url = f"{mgr.primary_api['base_url']}/sports"
    params = {"apiKey": os.getenv("ODDS_API_KEY") or mgr.primary_api.get("key")}
    logger.info(f"Testing TheOddsAPI connection: {url} params={params}")
    data = mgr._request_with_retry(url, params=params, max_retries=1)
    ok = bool(data)
    if not ok:
        logger.error("TheOddsAPI connection failed. Check ODDS_API_KEY or rate limits.")
    return ok

def _kelly(prob: float, decimal_odds: float) -> float:
    """Kelly fraction in percent given estimated win prob and decimal odds."""
    if decimal_odds <= 1.0 or prob <= 0 or prob >= 1:
        return 0.0
    b = decimal_odds - 1.0
    q = 1.0 - prob
    k = (b * prob - q) / b
    return max(0.0, k) * 100.0

def main():
    """Live fetch odds for a sample WNBA matchup and print details."""
    logging.basicConfig(level=logging.INFO)
    if not test_api_connection():
        print("❌ TheOddsAPI connection failed (see logs).")
        return
    mgr = AdvancedOddsManager()
    df = mgr.fetch_odds_comprehensive()
    if df.empty:
        print("❌ No odds returned.")
        return
    # Print first event with complete odds
    row = df.dropna(subset=["home_odds", "away_odds"]).head(1)
    if row.empty:
        print("⚠️ No events with complete odds.")
        print(df.head(3))
        return
    r = row.iloc[0]
    print(f"Match: {r['away_team']} @ {r['home_team']} at {r['commence_time']}")
    print(f"home_odds={r['home_odds']}, away_odds={r['away_odds']}, spread={r['spread']}, total={r['total']}, over_odds={r['over_odds']}, under_odds={r['under_odds']}")
    # Example Kelly using a hypothetical model prob
    p = 0.55
    fav_odds = min(r['home_odds'], r['away_odds']) if (r['home_odds'] and r['away_odds']) else None
    if fav_odds:
        print(f"Kelly (p=0.55, odds={fav_odds}) = {_kelly(p, fav_odds):.2f}%")

if __name__ == "__main__":
    main()
