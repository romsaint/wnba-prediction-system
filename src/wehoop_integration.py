#!/usr/bin/env python3
"""
Wehoop Integration Module for WNBA Player Statistics
This module provides comprehensive integration with the wehoop R package
to fetch real-time WNBA player statistics and game data.
"""

import pandas as pd
import json
import logging
import subprocess
import tempfile
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import time

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class WehoopIntegration:
    """Comprehensive wehoop integration for WNBA data"""
    
    def __init__(self, cache_dir: str = "data/cache/wehoop"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.rate_limit_delay = 1.0  # seconds between requests
        
        # Team name mappings for wehoop
        self.team_mapping = {
            'Atlanta Dream': 'ATL',
            'Chicago Sky': 'CHI', 
            'Connecticut Sun': 'CON',
            'Dallas Wings': 'DAL',
            'Indiana Fever': 'IND',
            'Las Vegas Aces': 'LVA',
            'Los Angeles Sparks': 'LAS',
            'Minnesota Lynx': 'MIN',
            'New York Liberty': 'NYL',
            'Phoenix Mercury': 'PHO',
            'Seattle Storm': 'SEA',
            'Washington Mystics': 'WAS',
            'Golden State Valkyries': 'GSV'
        }
        
        # Reverse mapping
        self.reverse_team_mapping = {v: k for k, v in self.team_mapping.items()}
    
    def check_wehoop_installation(self) -> bool:
        """Check if wehoop is properly installed"""
        try:
            result = subprocess.run([
                'Rscript', '-e', 
                'library(wehoop); cat("wehoop version:", packageVersion("wehoop"), "\n")'
            ], capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                logger.info(f"✅ wehoop is installed: {result.stdout.strip()}")
                return True
            else:
                logger.error(f"❌ wehoop installation check failed: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            logger.error("❌ wehoop installation check timed out")
            return False
        except Exception as e:
            logger.error(f"❌ Error checking wehoop installation: {e}")
            return False
    
    def get_scoreboard(self, date: str) -> Optional[Dict]:
        """Get scoreboard for a specific date using wehoop"""
        cache_file = self.cache_dir / f"scoreboard_{date}.json"
        
        # Check cache first
        if cache_file.exists():
            with open(cache_file, 'r') as f:
                logger.info(f"📋 Using cached scoreboard for {date}")
                return json.load(f)
        
        # Create R script for scoreboard
        r_script = f"""
        library(wehoop)
        library(jsonlite)
        
        try {{
            # Get scoreboard for the date
            scoreboard <- wnba_scoreboardv3(date = "{date}")
            
            # Convert to JSON
            scoreboard_json <- toJSON(scoreboard, auto_unbox = TRUE, pretty = TRUE)
            cat(scoreboard_json)
        }} catch (e) {{
            cat('{{"error": "', e$message, '"}}')
        }}
        """
        
        try:
            result = subprocess.run([
                'Rscript', '-e', r_script
            ], capture_output=True, text=True, timeout=60)
            
            if result.returncode == 0 and result.stdout.strip():
                data = json.loads(result.stdout)
                
                # Cache the result
                with open(cache_file, 'w') as f:
                    json.dump(data, f, indent=2)
                
                logger.info(f"✅ Retrieved scoreboard for {date}")
                return data
            else:
                logger.error(f"❌ Failed to get scoreboard for {date}: {result.stderr}")
                return None
                
        except Exception as e:
            logger.error(f"❌ Error getting scoreboard for {date}: {e}")
            return None
    
    def get_boxscore(self, game_id: str) -> Optional[Dict]:
        """Get traditional boxscore for a specific game"""
        cache_file = self.cache_dir / f"boxscore_{game_id}.json"
        
        # Check cache first
        if cache_file.exists():
            with open(cache_file, 'r') as f:
                logger.info(f"📋 Using cached boxscore for game {game_id}")
                return json.load(f)
        
        # Create R script for boxscore
        r_script = f"""
        library(wehoop)
        library(jsonlite)
        
        try {{
            # Get traditional boxscore
            boxscore <- wnba_boxscoretraditionalv3(game_id = "{game_id}")
            
            # Convert to JSON
            boxscore_json <- toJSON(boxscore, auto_unbox = TRUE, pretty = TRUE)
            cat(boxscore_json)
        }} catch (e) {{
            cat('{{"error": "', e$message, '"}}')
        }}
        """
        
        try:
            result = subprocess.run([
                'Rscript', '-e', r_script
            ], capture_output=True, text=True, timeout=60)
            
            if result.returncode == 0 and result.stdout.strip():
                data = json.loads(result.stdout)
                
                # Cache the result
                with open(cache_file, 'w') as f:
                    json.dump(data, f, indent=2)
                
                logger.info(f"✅ Retrieved boxscore for game {game_id}")
                return data
            else:
                logger.error(f"❌ Failed to get boxscore for game {game_id}: {result.stderr}")
                return None
                
        except Exception as e:
            logger.error(f"❌ Error getting boxscore for game {game_id}: {e}")
            return None
    
    def get_player_gamelogs(self, season: str = "2025") -> Optional[Dict]:
        """Get player game logs for a season"""
        cache_file = self.cache_dir / f"gamelogs_{season}.json"
        
        # Check cache first
        if cache_file.exists():
            with open(cache_file, 'r') as f:
                logger.info(f"📋 Using cached gamelogs for season {season}")
                return json.load(f)
        
        # Create R script for gamelogs
        r_script = f"""
        library(wehoop)
        library(jsonlite)
        
        try {{
            # Get player game logs for the season
            gamelogs <- wnba_playergamelogs(season = "{season}")
            
            # Convert to JSON
            gamelogs_json <- toJSON(gamelogs, auto_unbox = TRUE, pretty = TRUE)
            cat(gamelogs_json)
        }} catch (e) {{
            cat('{{"error": "', e$message, '"}}')
        }}
        """
        
        try:
            result = subprocess.run([
                'Rscript', '-e', r_script
            ], capture_output=True, text=True, timeout=120)
            
            if result.returncode == 0 and result.stdout.strip():
                data = json.loads(result.stdout)
                
                # Cache the result
                with open(cache_file, 'w') as f:
                    json.dump(data, f, indent=2)
                
                logger.info(f"✅ Retrieved gamelogs for season {season}")
                return data
            else:
                logger.error(f"❌ Failed to get gamelogs for season {season}: {result.stderr}")
                return None
                
        except Exception as e:
            logger.error(f"❌ Error getting gamelogs for season {season}: {e}")
            return None
    
    def get_advanced_boxscore(self, game_id: str) -> Optional[Dict]:
        """Get advanced boxscore for a specific game"""
        cache_file = self.cache_dir / f"advanced_boxscore_{game_id}.json"
        
        # Check cache first
        if cache_file.exists():
            with open(cache_file, 'r') as f:
                logger.info(f"📋 Using cached advanced boxscore for game {game_id}")
                return json.load(f)
        
        # Create R script for advanced boxscore
        r_script = f"""
        library(wehoop)
        library(jsonlite)
        
        try {{
            # Get advanced boxscore
            advanced_boxscore <- wnba_boxscoreadvancedv3(game_id = "{game_id}")
            
            # Convert to JSON
            advanced_boxscore_json <- toJSON(advanced_boxscore, auto_unbox = TRUE, pretty = TRUE)
            cat(advanced_boxscore_json)
        }} catch (e) {{
            cat('{{"error": "', e$message, '"}}')
        }}
        """
        
        try:
            result = subprocess.run([
                'Rscript', '-e', r_script
            ], capture_output=True, text=True, timeout=60)
            
            if result.returncode == 0 and result.stdout.strip():
                data = json.loads(result.stdout)
                
                # Cache the result
                with open(cache_file, 'w') as f:
                    json.dump(data, f, indent=2)
                
                logger.info(f"✅ Retrieved advanced boxscore for game {game_id}")
                return data
            else:
                logger.error(f"❌ Failed to get advanced boxscore for game {game_id}: {result.stderr}")
                return None
                
        except Exception as e:
            logger.error(f"❌ Error getting advanced boxscore for game {game_id}: {e}")
            return None
    
    def get_team_players(self, team_abbr: str, season: str = "2025") -> Optional[List[Dict]]:
        """Get all players for a specific team"""
        gamelogs = self.get_player_gamelogs(season)
        if not gamelogs or 'error' in gamelogs:
            return None
        
        # Filter players by team
        team_players = []
        for player in gamelogs.get('players', []):
            if player.get('team_abbreviation') == team_abbr:
                team_players.append(player)
        
        return team_players
    
    def get_player_stats_for_game(self, game_id: str, team_abbr: str) -> Optional[List[Dict]]:
        """Get player statistics for a specific game and team"""
        boxscore = self.get_boxscore(game_id)
        if not boxscore or 'error' in boxscore:
            return None
        
        # Find the team's boxscore data
        for team_data in boxscore.get('teams', []):
            if team_data.get('team_abbreviation') == team_abbr:
                return team_data.get('players', [])
        
        return None
    
    def create_comprehensive_player_stats(self, output_file: str = "data/all_players_stat_wehoop.csv") -> bool:
        """Create comprehensive player statistics using wehoop data"""
        logger.info("🏀 Creating comprehensive player statistics using wehoop...")
        
        # Get current season gamelogs
        gamelogs = self.get_player_gamelogs("2025")
        if not gamelogs or 'error' in gamelogs:
            logger.error("❌ Failed to get gamelogs for comprehensive stats")
            return False
        
        # Convert to DataFrame
        players_data = []
        for player in gamelogs.get('players', []):
            player_row = {
                'Player': player.get('player_name', ''),
                'Team': self.reverse_team_mapping.get(player.get('team_abbreviation', ''), player.get('team_abbreviation', '')),
                'Pos': player.get('position', ''),
                'G': player.get('games_played', 0),
                'MP': player.get('minutes_played', 0),
                'GS': player.get('games_started', 0),
                'FG': player.get('field_goals_made', 0),
                'FGA': player.get('field_goals_attempted', 0),
                'FG%': player.get('field_goal_percentage', 0),
                '3P': player.get('three_pointers_made', 0),
                '3PA': player.get('three_pointers_attempted', 0),
                '3P%': player.get('three_point_percentage', 0),
                '2P': player.get('two_pointers_made', 0),
                '2PA': player.get('two_pointers_attempted', 0),
                '2P%': player.get('two_point_percentage', 0),
                'FT': player.get('free_throws_made', 0),
                'FTA': player.get('free_throws_attempted', 0),
                'FT%': player.get('free_throw_percentage', 0),
                'ORB': player.get('offensive_rebounds', 0),
                'TRB': player.get('total_rebounds', 0),
                'AST': player.get('assists', 0),
                'STL': player.get('steals', 0),
                'BLK': player.get('blocks', 0),
                'TOV': player.get('turnovers', 0),
                'PF': player.get('personal_fouls', 0),
                'PTS': player.get('points', 0),
                'season': '2025',
                'source': 'wehoop'
            }
            players_data.append(player_row)
        
        # Create DataFrame and save
        df = pd.DataFrame(players_data)
        df.to_csv(output_file, index=False)
        
        logger.info(f"✅ Created comprehensive player stats: {len(df)} players saved to {output_file}")
        return True
    
    def populate_match_player_files(self, match_date: str, home_team: str, away_team: str, 
                                  output_dir: str) -> bool:
        """Populate player files for a specific match using wehoop data"""
        logger.info(f"🏀 Populating player files for {home_team} vs {away_team} on {match_date}")
        
        # Get scoreboard for the date
        scoreboard = self.get_scoreboard(match_date)
        if not scoreboard or 'error' in scoreboard:
            logger.error(f"❌ Failed to get scoreboard for {match_date}")
            return False
        
        # Find the specific game
        game_id = None
        for game in scoreboard.get('games', []):
            home_abbr = self.team_mapping.get(home_team, home_team)
            away_abbr = self.team_mapping.get(away_team, away_team)
            
            if (game.get('home_team_abbreviation') == home_abbr and 
                game.get('away_team_abbreviation') == away_abbr):
                game_id = game.get('game_id')
                break
        
        if not game_id:
            logger.error(f"❌ Game not found for {home_team} vs {away_team} on {match_date}")
            return False
        
        # Get player stats for both teams
        home_abbr = self.team_mapping.get(home_team, home_team)
        away_abbr = self.team_mapping.get(away_team, away_team)
        
        home_players = self.get_player_stats_for_game(game_id, home_abbr)
        away_players = self.get_player_stats_for_game(game_id, away_abbr)
        
        # Create output directory
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Save player files
        files_created = []
        
        # Home team files
        if home_players:
            home_df = pd.DataFrame(home_players)
            home_df.to_csv(output_path / "players_last10_home.csv", index=False)
            files_created.append("players_last10_home.csv")
        
        # Away team files
        if away_players:
            away_df = pd.DataFrame(away_players)
            away_df.to_csv(output_path / "players_last10_away.csv", index=False)
            files_created.append("players_last10_away.csv")
        
        logger.info(f"✅ Created {len(files_created)} player files: {', '.join(files_created)}")
        return True

def main():
    """Main function to demonstrate wehoop integration"""
    print("🏀 Wehoop Integration Demo")
    print("=" * 50)
    
    wehoop = WehoopIntegration()
    
    # Check installation
    if not wehoop.check_wehoop_installation():
        print("❌ wehoop is not properly installed")
        print("💡 Run: powershell -ExecutionPolicy Bypass -File tools/install_wehoop.ps1")
        return
    
    # Demo functionality
    print("✅ wehoop is installed and ready!")
    
    # Get recent scoreboard
    today = datetime.now().strftime("%Y-%m-%d")
    scoreboard = wehoop.get_scoreboard(today)
    
    if scoreboard and 'error' not in scoreboard:
        print(f"📊 Retrieved scoreboard for {today}")
        print(f"   Games found: {len(scoreboard.get('games', []))}")
    else:
        print(f"⚠️  No scoreboard data for {today}")
    
    # Create comprehensive stats
    if wehoop.create_comprehensive_player_stats():
        print("✅ Created comprehensive player statistics")
    else:
        print("❌ Failed to create comprehensive player statistics")
    
    print("\n🎉 Wehoop integration demo complete!")

if __name__ == "__main__":
    main()
