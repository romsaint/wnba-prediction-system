#!/usr/bin/env python3
"""
Advanced Odds Management System for WNBA
Features: Multiple API support, Rate limiting, Fallback mechanisms
"""

import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
import time
from typing import Dict, List, Optional, Any
from pathlib import Path
import json
import hashlib

logger = logging.getLogger(__name__)

class AdvancedOddsManager:
    """Advanced odds management system with multiple APIs and fallback mechanisms"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        
        # API Configuration
        self.primary_api = {
            "name": "The Odds API",
            "key": self.config.get("ODDS_API_KEY", "26aba56f074d2364a9bc74a58d403e03"),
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
        
        # Cache Configuration
        self.cache_dir = Path(self.config.get("CACHE_DIR", "data/cache"))
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_ttl = self.config.get("CACHE_TTL_HOURS", 1)  # 1 hour
        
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
    
    def _get_cache_key(self, api_name: str, params: Dict[str, Any]) -> str:
        """Generate cache key for API request"""
        cache_string = f"{api_name}_{json.dumps(params, sort_keys=True)}"
        return hashlib.md5(cache_string.encode()).hexdigest()
    
    def _get_cached_data(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """Get cached data if available and fresh"""
        cache_file = self.cache_dir / f"{cache_key}.json"
        
        if not cache_file.exists():
            return None
        
        try:
            with open(cache_file, 'r', encoding='utf-8') as f:
                cached_data = json.load(f)
            
            # Check if cache is still valid
            cache_time = datetime.fromisoformat(cached_data["timestamp"])
            if datetime.now() - cache_time < timedelta(hours=self.cache_ttl):
                logger.info(f"Using cached data for {cache_key}")
                return cached_data["data"]
            else:
                logger.info(f"Cache expired for {cache_key}")
                return None
                
        except Exception as e:
            logger.warning(f"Failed to read cache: {e}")
            return None
    
    def _save_to_cache(self, cache_key: str, data: Any):
        """Save data to cache"""
        try:
            cache_file = self.cache_dir / f"{cache_key}.json"
            cache_data = {
                "timestamp": datetime.now().isoformat(),
                "data": data
            }
            
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(cache_data, f, indent=2, ensure_ascii=False)
            
            logger.debug(f"Data cached: {cache_key}")
            
        except Exception as e:
            logger.warning(f"Failed to save cache: {e}")
    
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
        
        cache_key = self._get_cache_key("The Odds API", {"endpoint": "odds"})
        cached_data = self._get_cached_data(cache_key)
        
        if cached_data is not None:
            return pd.DataFrame(cached_data)
        
        try:
            url = f"{self.primary_api['base_url']}/sports/basketball_wnba/odds"
            params = {
                "apiKey": self.primary_api["key"],
                "regions": "us",
                "markets": "h2h,spreads,totals",
                "oddsFormat": "decimal",
                "dateFormat": "iso"
            }
            
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Process and cache data
            processed_data = self._process_odds_data(data)
            self._save_to_cache(cache_key, processed_data)
            
            self._update_rate_limit("The Odds API")
            return pd.DataFrame(processed_data)
            
        except Exception as e:
            logger.error(f"Primary API failed: {e}")
            return pd.DataFrame()
    
    def _fetch_from_fallback_api(self, api_config: Dict[str, Any]) -> pd.DataFrame:
        """Fetch odds from fallback API"""
        if not self._rate_limit_check(api_config["name"]):
            return pd.DataFrame()
        
        cache_key = self._get_cache_key(api_config["name"], {"endpoint": "odds"})
        cached_data = self._get_cached_data(cache_key)
        
        if cached_data is not None:
            return pd.DataFrame(cached_data)
        
        try:
            if api_config["name"] == "ESPN API":
                return self._fetch_from_espn_api(api_config, cache_key)
            elif api_config["name"] == "SportsData.io":
                return self._fetch_from_sportsdata_api(api_config, cache_key)
            else:
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"Fallback API {api_config['name']} failed: {e}")
            return pd.DataFrame()
    
    def _fetch_from_espn_api(self, api_config: Dict[str, Any], cache_key: str) -> pd.DataFrame:
        """Fetch odds from ESPN API"""
        try:
            url = api_config["base_url"]
            params = {
                "dates": datetime.now().strftime("%Y%m%d"),
                "limit": 50
            }
            
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Process ESPN data format
            processed_data = self._process_espn_data(data)
            self._save_to_cache(cache_key, processed_data)
            
            self._update_rate_limit(api_config["name"])
            return pd.DataFrame(processed_data)
            
        except Exception as e:
            logger.error(f"ESPN API failed: {e}")
            return pd.DataFrame()
    
    def _fetch_from_sportsdata_api(self, api_config: Dict[str, Any], cache_key: str) -> pd.DataFrame:
        """Fetch odds from SportsData.io API"""
        try:
            if not api_config.get("key"):
                logger.warning("SportsData.io API key not configured")
                return pd.DataFrame()
            
            url = f"{api_config['base_url']}/{datetime.now().strftime('%Y-%m-%d')}"
            headers = {"Ocp-Apim-Subscription-Key": api_config["key"]}
            
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Process SportsData.io format
            processed_data = self._process_sportsdata_data(data)
            self._save_to_cache(cache_key, processed_data)
            
            self._update_rate_limit(api_config["name"])
            return pd.DataFrame(processed_data)
            
        except Exception as e:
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
        
        # Calculate statistics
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
        
        # Fill missing odds with best available data
        combined_df = self._fill_missing_odds(combined_df)
        
        logger.info(f"Combined {len(combined_df)} unique events from {len(odds_dataframes)} sources")
        return combined_df
    
    def _fill_missing_odds(self, df: pd.DataFrame) -> pd.DataFrame:
        """Fill missing odds data using best available information"""
        # For events without odds, try to estimate based on similar teams
        # This is a simplified approach - in production you might use more sophisticated methods
        
        for idx, row in df.iterrows():
            if pd.isna(row['home_odds']) or pd.isna(row['away_odds']):
                # Try to find similar team matchups with odds
                similar_games = df[
                    (df['home_team'] == row['home_team']) | 
                    (df['away_team'] == row['away_team'])
                ]
                
                if not similar_games.empty:
                    # Use average odds from similar games
                    avg_home_odds = similar_games['home_odds'].dropna().mean()
                    avg_away_odds = similar_games['away_odds'].dropna().mean()
                    
                    if not pd.isna(avg_home_odds) and not pd.isna(avg_away_odds):
                        df.at[idx, 'home_odds'] = avg_home_odds
                        df.at[idx, 'away_odds'] = avg_away_odds
                        df.at[idx, 'data_quality_score'] = 0.5  # Medium quality for estimated odds
        
        return df
    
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
        return {
            "metrics": self.data_quality_metrics,
            "overall_score": np.mean(list(self.data_quality_metrics.values())),
            "last_update": datetime.now().isoformat(),
            "cache_status": {
                "cache_dir": str(self.cache_dir),
                "cache_files": len(list(self.cache_dir.glob("*.json")))
            },
            "rate_limit_status": {
                "requests_last_minute": len(self.request_history),
                "max_requests_per_minute": self.max_requests_per_minute
            }
        }
    
    def clear_cache(self):
        """Clear all cached data"""
        try:
            cache_files = list(self.cache_dir.glob("*.json"))
            for cache_file in cache_files:
                cache_file.unlink()
            
            logger.info(f"Cleared {len(cache_files)} cache files")
            
        except Exception as e:
            logger.error(f"Failed to clear cache: {e}")

def main():
    """Main function for testing"""
    # Configuration
    config = {
        "ODDS_API_KEY": "26aba56f074d2364a9bc74a58d403e03",
        "SPORTSDATA_API_KEY": "",  # Add your key if available
        "CACHE_TTL_HOURS": 1,
        "CACHE_DIR": "data/cache"
    }
    
    # Initialize odds manager
    odds_manager = AdvancedOddsManager(config)
    
    print("🚀 Advanced Odds Management System Initialized!")
    print(f"📁 Cache directory: {odds_manager.cache_dir}")
    print(f"🔑 Primary API: {odds_manager.primary_api['name']}")
    print(f"🔄 Fallback APIs: {len(odds_manager.fallback_apis)}")
    
    # Fetch odds
    print("\n📊 Fetching odds data...")
    odds_df = odds_manager.fetch_odds_comprehensive()
    
    if not odds_df.empty:
        print(f"✅ Retrieved {len(odds_df)} events")
        print(f"📈 Data quality: {odds_manager.data_quality_metrics}")
        
        # Show sample data
        print("\n📋 Sample odds data:")
        print(odds_df[['home_team', 'away_team', 'home_odds', 'away_odds', 'data_quality_score']].head())
    else:
        print("❌ Failed to retrieve odds data")
    
    # Show quality report
    print("\n📊 Data Quality Report:")
    quality_report = odds_manager.get_data_quality_report()
    for key, value in quality_report.items():
        print(f"  {key}: {value}")

if __name__ == "__main__":
    main()
