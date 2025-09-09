#!/usr/bin/env python3
"""
Production TheOddsAPI Client for WNBA Betting Odds
Provides robust, production-ready access to TheOddsAPI for WNBA betting data
"""

import os
import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import logging
import time
import json
from pathlib import Path
import hashlib

logger = logging.getLogger(__name__)

class ProductionOddsClient:
    """
    Production-ready TheOddsAPI client with robust error handling,
    rate limiting, caching, and comprehensive data validation
    """
    
    def __init__(self, api_key: Optional[str] = None, cache_dir: str = "data/cache/odds"):
        self.api_key = api_key or os.getenv('THEODDS_API_KEY') or os.getenv('ODDS_API_KEY')
        if not self.api_key:
            raise ValueError("THEODDS_API_KEY not found in environment variables")
        
        self.base_url = "https://api.the-odds-api.com/v4"
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Rate limiting
        self.requests_per_second = 1.0  # Conservative rate limit
        self.last_request_time = 0
        self.request_count = 0
        self.request_window_start = time.time()
        
        # Retry configuration
        self.max_retries = 3
        self.retry_delay = 1.0
        self.backoff_multiplier = 2.0
        
        # Cache configuration
        self.cache_ttl_minutes = 30  # Cache for 30 minutes (odds change frequently)
        
        # Team name mapping for WNBA
        self.team_mapping = {
            'Atlanta Dream': 'atlanta-dream',
            'Chicago Sky': 'chicago-sky',
            'Connecticut Sun': 'connecticut-sun',
            'Dallas Wings': 'dallas-wings',
            'Indiana Fever': 'indiana-fever',
            'Las Vegas Aces': 'las-vegas-aces',
            'Los Angeles Sparks': 'los-angeles-sparks',
            'Minnesota Lynx': 'minnesota-lynx',
            'New York Liberty': 'new-york-liberty',
            'Phoenix Mercury': 'phoenix-mercury',
            'Seattle Storm': 'seattle-storm',
            'Washington Mystics': 'washington-mystics',
            'Golden State Valkyries': 'golden-state-valkyries'
        }
        
    def _rate_limit(self):
        """Enforce rate limiting"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        min_interval = 1.0 / self.requests_per_second
        
        if time_since_last < min_interval:
            sleep_time = min_interval - time_since_last
            time.sleep(sleep_time)
        
        self.last_request_time = time.time()
        self.request_count += 1
        
        # Reset counter every minute
        if current_time - self.request_window_start > 60:
            self.request_count = 0
            self.request_window_start = current_time
    
    def _get_cache_path(self, endpoint: str, params: Dict[str, Any]) -> Path:
        """Generate cache file path for request"""
        # Create a hash of the endpoint and parameters
        cache_key = f"{endpoint}_{hashlib.md5(json.dumps(params, sort_keys=True).encode()).hexdigest()}"
        return self.cache_dir / f"{cache_key}.json"
    
    def _is_cache_valid(self, cache_path: Path) -> bool:
        """Check if cache file is still valid"""
        if not cache_path.exists():
            return False
        
        # Check if cache is older than TTL
        cache_age = time.time() - cache_path.stat().st_mtime
        return cache_age < (self.cache_ttl_minutes * 60)
    
    def _load_from_cache(self, cache_path: Path) -> Optional[Dict[str, Any]]:
        """Load data from cache"""
        try:
            with open(cache_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load cache: {e}")
            return None
    
    def _save_to_cache(self, data: Dict[str, Any], cache_path: Path):
        """Save data to cache"""
        try:
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.warning(f"Failed to save cache: {e}")
    
    def _make_request(self, endpoint: str, params: Dict[str, Any] = None, use_cache: bool = True) -> Optional[List[Dict[str, Any]]]:
        """Make API request with rate limiting, caching, and retry logic"""
        if params is None:
            params = {}
        
        # Add API key to params
        params['api_key'] = self.api_key
        
        # Check cache first
        if use_cache:
            cache_path = self._get_cache_path(endpoint, params)
            if self._is_cache_valid(cache_path):
                logger.debug(f"Loading from cache: {cache_path}")
                cached_data = self._load_from_cache(cache_path)
                if cached_data:
                    return cached_data
        
        # Make request with retry logic
        for attempt in range(self.max_retries):
            try:
                self._rate_limit()
                
                url = f"{self.base_url}/{endpoint}"
                logger.debug(f"Making request to: {url}")
                
                response = requests.get(url, params=params, timeout=30)
                
                if response.status_code == 200:
                    data = response.json()
                    
                    # Save to cache
                    if use_cache:
                        self._save_to_cache(data, cache_path)
                    
                    return data
                
                elif response.status_code == 429:
                    # Rate limited - wait longer
                    wait_time = self.retry_delay * (self.backoff_multiplier ** attempt)
                    logger.warning(f"Rate limited. Waiting {wait_time}s before retry {attempt + 1}")
                    time.sleep(wait_time)
                    continue
                
                elif response.status_code == 401:
                    logger.error("Invalid API key")
                    return None
                
                elif response.status_code == 404:
                    logger.warning(f"Resource not found: {url}")
                    return []
                
                else:
                    logger.error(f"API request failed with status {response.status_code}: {response.text}")
                    if attempt < self.max_retries - 1:
                        wait_time = self.retry_delay * (self.backoff_multiplier ** attempt)
                        time.sleep(wait_time)
                        continue
                    return []
            
            except requests.exceptions.RequestException as e:
                logger.error(f"Request failed (attempt {attempt + 1}): {e}")
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (self.backoff_multiplier ** attempt)
                    time.sleep(wait_time)
                    continue
                return []
        
        return []
    
    def get_wnba_odds(self, markets: str = "h2h", regions: str = "us", odds_format: str = "american") -> pd.DataFrame:
        """Get WNBA odds for specified markets and regions"""
        logger.info(f"Fetching WNBA odds for markets: {markets}, regions: {regions}")
        
        params = {
            'sport': 'basketball_wnba',
            'markets': markets,
            'regions': regions,
            'oddsFormat': odds_format,
            'dateFormat': 'iso'
        }
        
        data = self._make_request('sports/basketball_wnba/odds', params)
        
        if not data:
            logger.warning("No odds data received")
            return pd.DataFrame()
        
        # Parse odds data
        odds_list = []
        for event in data:
            try:
                odds_info = self._parse_odds_event(event)
                if odds_info:
                    odds_list.append(odds_info)
            except Exception as e:
                logger.warning(f"Failed to parse odds event: {e}")
                continue
        
        return pd.DataFrame(odds_list)
    
    def _parse_odds_event(self, event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Parse individual odds event"""
        try:
            # Extract basic event info
            event_id = event.get('id', '')
            commence_time = event.get('commence_time', '')
            home_team = event.get('home_team', '')
            away_team = event.get('away_team', '')
            
            if not all([event_id, commence_time, home_team, away_team]):
                return None
            
            # Parse commence time
            try:
                commence_dt = datetime.fromisoformat(commence_time.replace('Z', '+00:00'))
            except:
                commence_dt = None
            
            # Extract bookmaker odds
            bookmaker_odds = []
            for bookmaker in event.get('bookmakers', []):
                bookmaker_name = bookmaker.get('title', '')
                
                for market in bookmaker.get('markets', []):
                    if market.get('key') == 'h2h':  # Head-to-head market
                        for outcome in market.get('outcomes', []):
                            team_name = outcome.get('name', '')
                            odds = outcome.get('price', 0)
                            
                            bookmaker_odds.append({
                                'bookmaker': bookmaker_name,
                                'team': team_name,
                                'odds': odds
                            })
            
            # Calculate best odds for each team
            home_odds = [o['odds'] for o in bookmaker_odds if o['team'] == home_team]
            away_odds = [o['odds'] for o in bookmaker_odds if o['team'] == away_team]
            
            best_home_odds = max(home_odds) if home_odds else 0
            best_away_odds = max(away_odds) if away_odds else 0
            
            # Calculate implied probabilities
            home_prob = self._odds_to_probability(best_home_odds) if best_home_odds else 0
            away_prob = self._odds_to_probability(best_away_odds) if best_away_odds else 0
            
            return {
                'event_id': event_id,
                'commence_time': commence_time,
                'commence_datetime': commence_dt,
                'home_team': home_team,
                'away_team': away_team,
                'best_home_odds': best_home_odds,
                'best_away_odds': best_away_odds,
                'home_probability': home_prob,
                'away_probability': away_prob,
                'num_bookmakers': len(set(o['bookmaker'] for o in bookmaker_odds)),
                'bookmaker_odds': bookmaker_odds,
                'last_updated': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.warning(f"Failed to parse odds event: {e}")
            return None
    
    def _odds_to_probability(self, odds: float) -> float:
        """Convert American odds to probability"""
        if odds > 0:
            return 100 / (odds + 100)
        else:
            return abs(odds) / (abs(odds) + 100)
    
    def get_match_odds(self, home_team: str, away_team: str) -> Optional[Dict[str, Any]]:
        """Get odds for a specific match"""
        logger.info(f"Fetching odds for {away_team} @ {home_team}")
        
        # Get all WNBA odds
        odds_df = self.get_wnba_odds()
        
        if odds_df.empty:
            return None
        
        # Find matching game
        match = odds_df[
            (odds_df['home_team'].str.contains(home_team, case=False, na=False)) &
            (odds_df['away_team'].str.contains(away_team, case=False, na=False))
        ]
        
        if match.empty:
            logger.warning(f"No odds found for {away_team} @ {home_team}")
            return None
        
        return match.iloc[0].to_dict()
    
    def get_upcoming_games(self, days_ahead: int = 7) -> pd.DataFrame:
        """Get upcoming WNBA games with odds"""
        logger.info(f"Fetching upcoming games for next {days_ahead} days")
        
        odds_df = self.get_wnba_odds()
        
        if odds_df.empty:
            return pd.DataFrame()
        
        # Filter for upcoming games
        now = datetime.now()
        future_cutoff = now + timedelta(days=days_ahead)
        
        upcoming_games = odds_df[
            (odds_df['commence_datetime'] >= now) &
            (odds_df['commence_datetime'] <= future_cutoff)
        ].copy()
        
        # Sort by commence time
        upcoming_games = upcoming_games.sort_values('commence_datetime')
        
        logger.info(f"Found {len(upcoming_games)} upcoming games")
        return upcoming_games
    
    def get_historical_odds(self, start_date: str, end_date: str) -> pd.DataFrame:
        """Get historical odds for a date range"""
        logger.info(f"Fetching historical odds from {start_date} to {end_date}")
        
        # Note: TheOddsAPI doesn't provide historical odds in the free tier
        # This would require a paid subscription
        logger.warning("Historical odds require paid subscription to TheOddsAPI")
        return pd.DataFrame()
    
    def validate_api_key(self) -> bool:
        """Validate API key by making a simple request"""
        try:
            # Try to get WNBA odds
            data = self.get_wnba_odds()
            return True
        except Exception as e:
            logger.error(f"API key validation failed: {e}")
            return False
    
    def get_usage_info(self) -> Dict[str, Any]:
        """Get API usage information"""
        try:
            response = requests.get(f"{self.base_url}/usage", params={'api_key': self.api_key})
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Failed to get usage info: {response.status_code}")
                return {}
        except Exception as e:
            logger.error(f"Failed to get usage info: {e}")
            return {}

def main():
    """Test the odds client"""
    import logging
    logging.basicConfig(level=logging.INFO)
    
    client = ProductionOddsClient()
    
    # Test API key
    if not client.validate_api_key():
        print("❌ API key validation failed")
        return
    
    print("✅ API key validated")
    
    # Test getting WNBA odds
    odds_df = client.get_wnba_odds()
    print(f"📊 WNBA odds: {len(odds_df)} games")
    
    if not odds_df.empty:
        print("Upcoming games:")
        for _, game in odds_df.head().iterrows():
            print(f"  {game['away_team']} @ {game['home_team']} ({game['commence_time']})")
            print(f"    Home: {game['best_home_odds']} ({game['home_probability']:.1%})")
            print(f"    Away: {game['best_away_odds']} ({game['away_probability']:.1%})")
    
    # Test usage info
    usage = client.get_usage_info()
    if usage:
        print(f"📈 API Usage: {usage.get('requests_used', 0)}/{usage.get('requests_remaining', 0)}")

if __name__ == "__main__":
    main()


