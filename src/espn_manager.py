#!/usr/bin/env python3
"""
ESPN API Manager for WNBA match schedules
Handles daylight saving time adjustment (+5 hours) and ESPN API data parsing
"""

import requests
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import logging
from pathlib import Path
import json
import time
import pytz

class ESPNManager:
    """
    Manages ESPN API integration for fetching WNBA match schedules
    with daylight saving time adjustment (+5 hours)
    """
    
    def __init__(self, base_url: str = "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard"):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'WNBA-Betting-System/1.0'
        })
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 1.0  # 1 second between requests
        
        # Cache for API responses - ИСПРАВЛЕНО: 5 минут вместо 1 часа
        self.cache_dir = Path("data/cache/espn")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_ttl = 300  # 5 minutes cache (300 seconds)
        
        # Timezone handling for daylight saving time adjustment
        self.utc_tz = pytz.UTC
        self.local_tz = pytz.timezone('US/Eastern')  # Eastern Time (EDT/EST)
        
        # Setup logging
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
    
    def _rate_limit(self):
        """Ensure we don't exceed API rate limits"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        if time_since_last < self.min_request_interval:
            time.sleep(self.min_request_interval - time_since_last)
        self.last_request_time = time.time()
    
    def _get_cache_path(self, dates: str) -> Path:
        """Generate cache file path for date range"""
        safe_name = dates.replace('-', '_')
        return self.cache_dir / f"scoreboard_{safe_name}.json"
    
    def _is_cache_valid(self, cache_path: Path) -> bool:
        """Check if cached data is still valid"""
        if not cache_path.exists():
            return False
        
        cache_age = time.time() - cache_path.stat().st_mtime
        return cache_age < self.cache_ttl
    
    def _load_cache(self, cache_path: Path) -> Optional[Dict]:
        """Load data from cache"""
        try:
            with open(cache_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return None
    
    def _save_cache(self, cache_path: Path, data: Dict):
        """Save data to cache"""
        try:
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self.logger.warning(f"Failed to save cache: {e}")
    
    def _adjust_for_daylight_saving(self, utc_time: str) -> datetime:
        """
        Adjust UTC time to local time with daylight saving time consideration (+5 hours)
        ESPN API returns UTC times, we need to convert to local time
        """
        try:
            # Parse UTC time from ESPN API
            if 'T' in utc_time:
                # Format: "2025-08-23T19:00:00Z" or "2025-08-23T19:00:00.000Z"
                if utc_time.endswith('Z'):
                    # Remove Z and add +00:00 for proper parsing
                    utc_dt = datetime.fromisoformat(utc_time.replace('Z', '+00:00'))
                else:
                    # Already has timezone info
                    utc_dt = datetime.fromisoformat(utc_time)
            else:
                # Format: "2025-08-23 19:00:00"
                utc_dt = datetime.fromisoformat(utc_time)
            
            # If datetime is naive (no timezone), make it UTC
            if utc_dt.tzinfo is None:
                utc_dt = self.utc_tz.localize(utc_dt)
            
            # Convert to local time (Eastern Time)
            local_dt = utc_dt.astimezone(self.local_tz)
            
            # Apply +5 hours adjustment as requested
            adjusted_dt = local_dt + timedelta(hours=5)
            
            return adjusted_dt
            
        except Exception as e:
            self.logger.error(f"Failed to parse time {utc_time}: {e}")
            # Fallback: return current time
            return datetime.now()
    
    def _make_request(self, dates: str, use_cache: bool = True) -> Optional[Dict]:
        """Make a rate-limited API request with optional caching"""
        cache_path = self._get_cache_path(dates)
        
        # Check cache first
        if use_cache and self._is_cache_valid(cache_path):
            cached_data = self._load_cache(cache_path)
            if cached_data:
                self.logger.info(f"Using cached data for dates {dates}")
                return cached_data
        
        # Make API request
        self._rate_limit()
        url = f"{self.base_url}?dates={dates}"
        
        try:
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Cache the response
            if use_cache:
                self._save_cache(cache_path, data)
            
            self.logger.info(f"Successfully fetched data for dates {dates}")
            return data
            
        except requests.exceptions.RequestException as e:
            self.logger.error(f"API request failed for dates {dates}: {e}")
            return None
    
    def get_3_day_schedule(self, start_date: Optional[datetime] = None) -> pd.DataFrame:
        """
        Get match schedule for the next 3 days starting from start_date
        Returns a DataFrame with match information including daylight saving time adjustment
        """
        if start_date is None:
            start_date = datetime.now()
        
        # Format dates for ESPN API (YYYYMMDD-YYYYMMDD)
        end_date = start_date + timedelta(days=2)  # Only 3 days total
        start_str = start_date.strftime('%Y%m%d')
        end_str = end_date.strftime('%Y%m%d')
        dates_param = f"{start_str}-{end_str}"
        
        self.logger.info(f"Fetching 3-day schedule from {start_str} to {end_str}")
        
        # Fetch data from ESPN API
        data = self._make_request(dates_param)
        
        if not data or 'events' not in data:
            self.logger.warning("No events data received from ESPN API")
            return pd.DataFrame()
        
        all_matches = []
        
        for event in data['events']:
            try:
                # Extract basic event info
                event_id = event.get('id')
                name = event.get('name', '')
                short_name = event.get('shortName', '')
                status = event.get('status', {})
                
                # Extract date and time
                date_obj = event.get('date')
                if not date_obj:
                    continue
                
                # Adjust for daylight saving time (+5 hours)
                adjusted_datetime = self._adjust_for_daylight_saving(date_obj)
                
                # Extract teams
                competitions = event.get('competitions', [])
                if not competitions:
                    continue
                
                competition = competitions[0]
                competitors = competition.get('competitors', [])
                
                home_team = None
                away_team = None
                
                for competitor in competitors:
                    if competitor.get('homeAway') == 'home':
                        home_team = {
                            'name': competitor.get('team', {}).get('name', ''),
                            'abbreviation': competitor.get('team', {}).get('abbreviation', ''),
                            'id': competitor.get('team', {}).get('id', ''),
                            'score': competitor.get('score', '0')
                        }
                    elif competitor.get('homeAway') == 'away':
                        away_team = {
                            'name': competitor.get('team', {}).get('name', ''),
                            'abbreviation': competitor.get('team', {}).get('abbreviation', ''),
                            'id': competitor.get('team', {}).get('id', ''),
                            'score': competitor.get('score', '0')
                        }
                
                if not home_team or not away_team:
                    continue
                
                # Extract venue information
                venue = competition.get('venue', {})
                venue_name = venue.get('fullName', '')
                venue_city = venue.get('address', {}).get('city', '')
                venue_state = venue.get('address', {}).get('state', '')
                
                # Create match data
                match_data = {
                    'date': adjusted_datetime.strftime('%Y-%m-%d'),
                    'datetime': adjusted_datetime,
                    'time': adjusted_datetime.strftime('%H:%M'),
                    'game_id': event_id,
                    'home_team': home_team['name'],
                    'away_team': away_team['name'],
                    'home_abbreviation': home_team['abbreviation'],
                    'away_abbreviation': away_team['abbreviation'],
                    'home_team_id': home_team['id'],
                    'away_team_id': away_team['id'],
                    'home_score': home_team['score'],
                    'away_score': away_team['score'],
                    'venue': venue_name,
                    'city': venue_city,
                    'state': venue_state,
                    'status': status.get('type', {}).get('name', 'scheduled'),
                    'status_description': status.get('type', {}).get('description', ''),
                    'short_name': short_name,
                    'full_name': name
                }
                
                # Only include matches that are scheduled (not started/finished)
                match_status = status.get('type', {}).get('name', '')
                # ESPN API returns STATUS_SCHEDULED, STATUS_FINAL, etc.
                if match_status in ['STATUS_SCHEDULED', 'STATUS_PRE_GAME', 'STATUS_WARMUP', 'scheduled', 'pre-game', 'warmup']:
                    all_matches.append(match_data)
                else:
                    self.logger.debug(f"Skipping match {event_id} with status: {match_status}")
                
            except Exception as e:
                self.logger.error(f"Failed to parse event {event.get('id', 'unknown')}: {e}")
                continue
        
        if all_matches:
            df = pd.DataFrame(all_matches)
            # Sort by datetime
            df = df.sort_values(['datetime', 'time'])
            
            self.logger.info(f"Successfully parsed {len(df)} matches from ESPN API")
            return df
        else:
            self.logger.warning("No matches found in ESPN API response")
            return pd.DataFrame()
    
    def get_7_day_schedule(self, start_date: Optional[datetime] = None) -> pd.DataFrame:
        """
        Get match schedule for the next 7 days starting from start_date
        Returns a DataFrame with match information including daylight saving time adjustment
        """
        if start_date is None:
            start_date = datetime.now()
        
        # Format dates for ESPN API (YYYYMMDD-YYYYMMDD)
        end_date = start_date + timedelta(days=6)
        start_str = start_date.strftime('%Y%m%d')
        end_str = end_date.strftime('%Y%m%d')
        dates_param = f"{start_str}-{end_str}"
        
        self.logger.info(f"Fetching 7-day schedule from {start_str} to {end_str}")
        
        # Fetch data from ESPN API
        data = self._make_request(dates_param)
        
        if not data or 'events' not in data:
            self.logger.warning("No events data received from ESPN API")
            return pd.DataFrame()
        
        all_matches = []
        
        for event in data['events']:
            try:
                # Extract basic event info
                event_id = event.get('id')
                name = event.get('name', '')
                short_name = event.get('shortName', '')
                status = event.get('status', {})
                
                # Extract date and time
                date_obj = event.get('date')
                if not date_obj:
                    continue
                
                # Adjust for daylight saving time (+5 hours)
                adjusted_datetime = self._adjust_for_daylight_saving(date_obj)
                
                # Extract teams
                competitions = event.get('competitions', [])
                if not competitions:
                    continue
                
                competition = competitions[0]
                competitors = competition.get('competitors', [])
                
                home_team = None
                away_team = None
                
                for competitor in competitors:
                    if competitor.get('homeAway') == 'home':
                        home_team = {
                            'name': competitor.get('team', {}).get('name', ''),
                            'abbreviation': competitor.get('team', {}).get('abbreviation', ''),
                            'id': competitor.get('team', {}).get('id', ''),
                            'score': competitor.get('score', '0')
                        }
                    elif competitor.get('homeAway') == 'away':
                        away_team = {
                            'name': competitor.get('team', {}).get('name', ''),
                            'abbreviation': competitor.get('team', {}).get('abbreviation', ''),
                            'id': competitor.get('team', {}).get('id', ''),
                            'score': competitor.get('score', '0')
                        }
                
                if not home_team or not away_team:
                    continue
                
                # Extract venue information
                venue = competition.get('venue', {})
                venue_name = venue.get('fullName', '')
                venue_city = venue.get('address', {}).get('city', '')
                venue_state = venue.get('address', {}).get('state', '')
                
                # Create match data
                match_data = {
                    'date': adjusted_datetime.strftime('%Y-%m-%d'),
                    'datetime': adjusted_datetime,
                    'time': adjusted_datetime.strftime('%H:%M'),
                    'game_id': event_id,
                    'home_team': home_team['name'],
                    'away_team': away_team['name'],
                    'home_abbreviation': home_team['abbreviation'],
                    'away_abbreviation': away_team['abbreviation'],
                    'home_team_id': home_team['id'],
                    'away_team_id': away_team['id'],
                    'home_score': home_team['score'],
                    'away_score': away_team['score'],
                    'venue': venue_name,
                    'city': venue_city,
                    'state': venue_state,
                    'status': status.get('type', {}).get('name', 'scheduled'),
                    'status_description': status.get('type', {}).get('description', ''),
                    'short_name': short_name,
                    'full_name': name
                }
                
                all_matches.append(match_data)
            
            except Exception as e:
                self.logger.error(f"Error processing event {event_id}: {e}")
                continue
        
        if not all_matches:
            self.logger.warning("No valid matches found in ESPN API response")
            return pd.DataFrame()
        
        # Create DataFrame and sort by datetime
        df = pd.DataFrame(all_matches)
        df = df.sort_values('datetime').reset_index(drop=True)
        
        self.logger.info(f"Successfully processed {len(df)} matches for 7-day schedule")
        return df
    
    def get_today_schedule(self) -> pd.DataFrame:
        """Get today's match schedule"""
        return self.get_7_day_schedule(datetime.now())
    
    def get_schedule_for_date(self, target_date: datetime) -> pd.DataFrame:
        """Get schedule for a specific date"""
        return self.get_7_day_schedule(target_date)
    
    def validate_api_connection(self) -> bool:
        """Test if the ESPN API is accessible"""
        try:
            # Try to get today's schedule as a simple test
            today = datetime.now()
            test_dates = f"{today.strftime('%Y%m%d')}-{today.strftime('%Y%m%d')}"
            
            data = self._make_request(test_dates, use_cache=False)
            return data is not None and 'events' in data
            
        except Exception as e:
            self.logger.error(f"ESPN API connection test failed: {e}")
            return False
    
    def get_team_info(self, team_id: str) -> Optional[Dict]:
        """Get detailed team information (placeholder for future implementation)"""
        # This could be implemented if ESPN provides team detail endpoints
        return None
    
    def get_player_stats(self, player_id: str) -> Optional[Dict]:
        """Get player statistics (placeholder for future implementation)"""
        # This could be implemented if ESPN provides player detail endpoints
        return None

    def get_wnba_teams(self) -> pd.DataFrame:
        """Получение списка всех команд WNBA"""
        url = "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/teams"
        
        try:
            self._rate_limit()
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            teams = []
            for team in data.get('sports', [{}])[0].get('leagues', [{}])[0].get('teams', []):
                team_info = team.get('team', {})
                record = team.get('record', [{}])[0] if team.get('record') else {}
                
                teams.append({
                    'team_id': team_info.get('id'),
                    'name': team_info.get('displayName'),
                    'abbreviation': team_info.get('abbreviation'),
                    'wins': record.get('wins', 0),
                    'losses': record.get('losses', 0),
                    'win_pct': record.get('percentage', 0.0)
                })
            
            return pd.DataFrame(teams)
            
        except Exception as e:
            self.logger.error(f"Failed to fetch WNBA teams: {e}")
            return pd.DataFrame()

    def get_team_roster(self, team_id: str) -> pd.DataFrame:
        """Получение ростера команды"""
        url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/teams/{team_id}/roster"
        
        try:
            self._rate_limit()
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            players = []
            for athlete in data.get('athletes', []):
                player_info = athlete.get('athlete', {})
                stats = athlete.get('statistics', {})
                
                players.append({
                    'player_id': player_info.get('id'),
                    'name': player_info.get('displayName'),
                    'position': player_info.get('position', {}).get('abbreviation'),
                    'jersey': player_info.get('jersey'),
                    'height': player_info.get('height'),
                    'weight': player_info.get('weight'),
                    'age': player_info.get('age'),
                    'injured': athlete.get('injuries', []) != [],
                    'injury_status': athlete.get('injuries', [{}])[0].get('status') if athlete.get('injuries') else None
                })
            
            return pd.DataFrame(players)
            
        except Exception as e:
            self.logger.error(f"Failed to fetch roster for team {team_id}: {e}")
            return pd.DataFrame()

    def get_game_summary(self, game_id: str) -> Optional[Dict]:
        """Получение детальной информации о матче (boxscore + odds + injuries)"""
        url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/summary?event={game_id}"
        
        try:
            self._rate_limit()
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Извлекаем odds
            odds = []
            for pick in data.get('picks', []):
                if pick.get('provider', {}).get('name') in ['DraftKings', 'Caesars', 'FanDuel']:
                    odds.append({
                        'provider': pick['provider']['name'],
                        'home_odds': pick.get('details', {}).get('homeOdds'),
                        'away_odds': pick.get('details', {}).get('awayOdds'),
                        'over_under': pick.get('details', {}).get('overUnder')
                    })
            
            # Извлекаем статистику игроков
            player_stats = []
            for team in data.get('boxscore', {}).get('teams', []):
                team_id = team.get('team', {}).get('id')
                for player in team.get('statistics', []):
                    for stat in player.get('stats', []):
                        player_stats.append({
                            'player_id': player.get('athlete', {}).get('id'),
                            'team_id': team_id,
                            'stat_name': stat.get('name'),
                            'stat_value': stat.get('value')
                        })
            
            return {
                'odds': odds,
                'player_stats': player_stats,
                'game_data': data
            }
            
        except Exception as e:
            self.logger.error(f"Failed to fetch game summary for {game_id}: {e}")
            return None

    def get_player_statistics(self, player_id: str) -> Optional[Dict]:
        """Получение статистики игрока"""
        url = f"https://sports.core.api.espn.com/v2/sports/basketball/leagues/wnba/athletes/{player_id}/statistics"
        
        try:
            self._rate_limit()
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            return data
            
        except Exception as e:
            self.logger.error(f"Failed to fetch player stats for {player_id}: {e}")
            return None

    def get_injuries(self) -> pd.DataFrame:
        """Получение списка травм"""
        url = "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/injuries"
        
        try:
            self._rate_limit()
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            injuries = []
            for injury in data.get('injuries', []):
                athlete = injury.get('athlete', {})
                team = injury.get('team', {})
                
                injuries.append({
                    'player_id': athlete.get('id'),
                    'player_name': athlete.get('displayName'),
                    'team_id': team.get('id'),
                    'team_name': team.get('displayName'),
                    'status': injury.get('status'),
                    'description': injury.get('description'),
                    'date': injury.get('date')
                })
            
            return pd.DataFrame(injuries)
            
        except Exception as e:
            self.logger.error(f"Failed to fetch injuries: {e}")
            return pd.DataFrame()

    def get_enhanced_schedule(self, days: int = 7) -> pd.DataFrame:
        """Получение расширенного расписания с дополнительной информацией"""
        schedule_df = self.get_7_day_schedule()
        
        if schedule_df.empty:
            return schedule_df
        
        # Добавляем информацию о командах
        teams_df = self.get_wnba_teams()
        if not teams_df.empty:
            # Merge с домашними командами
            schedule_df = schedule_df.merge(
                teams_df[['name', 'wins', 'losses', 'win_pct']], 
                left_on='home_team', right_on='name', how='left'
            ).rename(columns={
                'wins': 'home_wins', 'losses': 'home_losses', 'win_pct': 'home_win_pct'
            }).drop('name', axis=1)
            
            # Merge с гостевые командами
            schedule_df = schedule_df.merge(
                teams_df[['name', 'wins', 'losses', 'win_pct']], 
                left_on='away_team', right_on='name', how='left'
            ).rename(columns={
                'wins': 'away_wins', 'losses': 'away_losses', 'win_pct': 'away_win_pct'
            }).drop('name', axis=1)
        
        return schedule_df
