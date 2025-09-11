#!/usr/bin/env python3
"""
ESPN Roster Client for WNBA Data Pipeline
Fetches current team rosters to validate player names and availability
"""

import requests
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Set
import time
import os

logger = logging.getLogger(__name__)

class RosterClient:
    """Client for fetching current team rosters from ESPN"""
    
    def __init__(self, cache_dir: str = "data/cache/rosters"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 0.2  # 200ms between requests
        
        # Team ID mapping (ESPN team IDs for WNBA)
        self.team_ids = {
            "Atlanta Dream": "1",
            "Chicago Sky": "2", 
            "Connecticut Sun": "3",
            "Dallas Wings": "4",
            "Indiana Fever": "5",
            "Las Vegas Aces": "6",
            "Los Angeles Sparks": "7",
            "Minnesota Lynx": "8",
            "New York Liberty": "9",
            "Phoenix Mercury": "10",
            "Seattle Storm": "11",
            "Washington Mystics": "12",
            "Golden State Valkyries": "13",  # New team
        }
        
        logger.info(f"RosterClient initialized with cache_dir: {self.cache_dir}")
    
    def _rate_limit(self):
        """Ensure we don't exceed rate limits"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        if time_since_last < self.min_request_interval:
            time.sleep(self.min_request_interval - time_since_last)
        self.last_request_time = time.time()
    
    def _is_fresh_cache(self, cache_file: Path, max_age_hours: int = 6) -> bool:
        """Check if roster cache is fresh enough (6 hours for rosters)"""
        if not cache_file.exists():
            return False
        
        file_age = datetime.now() - datetime.fromtimestamp(cache_file.stat().st_mtime)
        return file_age < timedelta(hours=max_age_hours)
    
    def _fetch_team_roster(self, team_id: str) -> Optional[Dict]:
        """Fetch team roster from ESPN API"""
        self._rate_limit()
        
        url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/teams/{team_id}/roster"
        
        try:
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                logger.info(f"[RosterClient] Team {team_id}: fetched {len(data.get('athletes', []))} players")
                return data
            else:
                logger.warning(f"[RosterClient] Team {team_id}: ESPN error {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"[RosterClient] Team {team_id}: exception: {e}")
            return None
    
    def get_team_roster(self, team_name: str, force_fresh: bool = False) -> List[Dict]:
        """
        Get current roster for a team
        
        Args:
            team_name: Canonical team name
            force_fresh: Skip cache and fetch fresh data
        
        Returns:
            List of player dictionaries with name, position, etc.
        """
        team_id = self.team_ids.get(team_name)
        if not team_id:
            logger.warning(f"[RosterClient] Unknown team: {team_name}")
            return []
        
        cache_file = self.cache_dir / f"{team_id}.json"
        
        # Check cache first
        if not force_fresh and cache_file.exists():
            if self._is_fresh_cache(cache_file):
                logger.info(f"[RosterClient] Team {team_name}: using fresh cache")
                with open(cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return data.get('athletes', [])
            else:
                logger.info(f"[RosterClient] Team {team_name}: cache stale, fetching fresh")
        
        # Fetch fresh data
        data = self._fetch_team_roster(team_id)
        if not data:
            logger.error(f"[RosterClient] Failed to fetch roster for {team_name}")
            return []
        
        # Normalize player data
        athletes = data.get('athletes', [])
        normalized_players = []
        
        for athlete in athletes:
            player_data = {
                "id": athlete.get('id', ''),
                "name": athlete.get('displayName', ''),
                "position": athlete.get('position', {}).get('displayName', ''),
                "jersey": athlete.get('jersey', ''),
                "age": athlete.get('age', 0),
                "height": athlete.get('height', ''),
                "weight": athlete.get('weight', 0),
                "status": athlete.get('status', {}).get('displayName', 'Active'),
                "injured": athlete.get('injured', False),
                "headshot": athlete.get('headshot', {}).get('href', ''),
            }
            normalized_players.append(player_data)
        
        # Cache the result
        cache_data = {
            "team_name": team_name,
            "team_id": team_id,
            "fetched_at": datetime.now().isoformat(),
            "athletes": normalized_players
        }
        
        with open(cache_file, 'w', encoding='utf-8') as f:
            json.dump(cache_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"[RosterClient] Team {team_name}: cached {len(normalized_players)} players")
        return normalized_players
    
    def get_all_rosters(self, force_fresh: bool = False) -> Dict[str, List[Dict]]:
        """
        Get rosters for all teams
        
        Args:
            force_fresh: Skip cache and fetch fresh data
        
        Returns:
            Dict mapping team names to player lists
        """
        all_rosters = {}
        
        for team_name in self.team_ids.keys():
            logger.info(f"[RosterClient] Fetching roster for {team_name}")
            roster = self.get_team_roster(team_name, force_fresh)
            all_rosters[team_name] = roster
        
        logger.info(f"[RosterClient] Fetched rosters for {len(all_rosters)} teams")
        return all_rosters
    
    def validate_player_names(self, boxscore_players: List[Dict], 
                            team_name: str) -> List[Dict]:
        """
        Validate and normalize player names against current roster
        
        Args:
            boxscore_players: List of players from boxscore
            team_name: Team name for roster lookup
        
        Returns:
            List of validated players with corrected names
        """
        current_roster = self.get_team_roster(team_name)
        roster_names = {player['name'].lower() for player in current_roster}
        
        validated_players = []
        
        for player in boxscore_players:
            player_name = player.get('name', '')
            
            # Check if player exists in current roster
            if player_name.lower() in roster_names:
                # Player exists, keep as is
                validated_players.append(player)
            else:
                # Try to find similar name in roster
                similar_player = self._find_similar_player(player_name, current_roster)
                if similar_player:
                    # Update with correct name
                    player['name'] = similar_player['name']
                    player['validated'] = True
                    logger.info(f"[RosterClient] Corrected player name: {player_name} -> {similar_player['name']}")
                    validated_players.append(player)
                else:
                    # Player not found in current roster, skip
                    logger.warning(f"[RosterClient] Player {player_name} not found in current roster for {team_name}")
                    continue
        
        return validated_players
    
    def _find_similar_player(self, name: str, roster: List[Dict]) -> Optional[Dict]:
        """Find similar player name in roster using fuzzy matching"""
        name_lower = name.lower()
        
        # Try exact match first
        for player in roster:
            if player['name'].lower() == name_lower:
                return player
        
        # Try partial matches
        for player in roster:
            player_name = player['name'].lower()
            
            # Check if any part of the name matches
            if any(part in player_name for part in name_lower.split() if len(part) > 2):
                return player
            
            # Check if any part of the player name matches
            if any(part in name_lower for part in player_name.split() if len(part) > 2):
                return player
        
        return None
    
    def get_injured_players(self, team_name: str) -> List[Dict]:
        """Get list of injured players for a team"""
        roster = self.get_team_roster(team_name)
        return [player for player in roster if player.get('injured', False)]
    
    def get_player_status(self, player_name: str, team_name: str) -> Optional[Dict]:
        """Get status of a specific player"""
        roster = self.get_team_roster(team_name)
        
        for player in roster:
            if player['name'].lower() == player_name.lower():
                return {
                    "name": player['name'],
                    "status": player['status'],
                    "injured": player['injured'],
                    "position": player['position']
                }
        
        return None


def main():
    """Test the RosterClient"""
    client = RosterClient()
    
    # Test with a known team
    roster = client.get_team_roster("New York Liberty")
    print(f"New York Liberty roster: {len(roster)} players")
    
    for player in roster[:5]:  # Show first 5 players
        print(f"- {player['name']} ({player['position']}) - {player['status']}")


if __name__ == "__main__":
    main()


