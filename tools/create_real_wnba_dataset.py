#!/usr/bin/env python3
"""
Create Real WNBA Dataset from dataforbet
Parses real schedule data and creates comprehensive parquet files
"""

import pandas as pd
import json
from pathlib import Path
import logging
from datetime import datetime
import requests
from typing import Dict, List, Optional

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class RealWNBADataProcessor:
    """Process real WNBA data from dataforbet schedules"""
    
    def __init__(self):
        self.data_dir = Path("dataforbet/schedules")
        self.output_dir = Path("data/parquet/matches")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Sportradar API key (if available)
        self.sportradar_key = None
        self._load_api_key()
    
    def _load_api_key(self):
        """Load Sportradar API key from environment or config"""
        try:
            # Try to load from environment or config file
            import os
            self.sportradar_key = os.getenv('SPORTRADAR_API_KEY')
            if self.sportradar_key:
                logger.info("Sportradar API key loaded")
            else:
                logger.warning("No Sportradar API key found - will use schedule data only")
        except Exception as e:
            logger.warning(f"Could not load API key: {e}")
    
    def parse_schedule_file(self, file_path: Path) -> List[Dict]:
        """Parse a single schedule JSON file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            season = data['season']['year']
            games = data.get('games', [])
            
            parsed_games = []
            for game in games:
                try:
                    # Extract game data
                    game_data = {
                        'season': season,
                        'game_id': game['id'],
                        'sr_id': game.get('sr_id', ''),
                        'reference': game.get('reference', ''),
                        'status': game.get('status', ''),
                        'scheduled': game.get('scheduled', ''),
                        'home_points': game.get('home_points'),
                        'away_points': game.get('away_points'),
                        'track_on_court': game.get('track_on_court', False),
                        'cc_cup': game.get('cc_cup', False)
                    }
                    
                    # Extract venue info
                    if 'venue' in game:
                        venue = game['venue']
                        game_data.update({
                            'venue_id': venue.get('id', ''),
                            'venue_name': venue.get('name', ''),
                            'venue_capacity': venue.get('capacity', 0),
                            'venue_city': venue.get('city', ''),
                            'venue_state': venue.get('state', ''),
                            'venue_country': venue.get('country', '')
                        })
                    
                    # Extract team info
                    if 'home' in game:
                        home = game['home']
                        game_data.update({
                            'home_team_id': home.get('id', ''),
                            'home_team_name': home.get('name', ''),
                            'home_team_alias': home.get('alias', ''),
                            'home_team_sr_id': home.get('sr_id', '')
                        })
                    
                    if 'away' in game:
                        away = game['away']
                        game_data.update({
                            'away_team_id': away.get('id', ''),
                            'away_team_name': away.get('name', ''),
                            'away_team_alias': away.get('alias', ''),
                            'away_team_sr_id': away.get('sr_id', '')
                        })
                    
                    # Extract broadcast info
                    if 'broadcasts' in game and game['broadcasts']:
                        broadcast = game['broadcasts'][0]
                        game_data.update({
                            'broadcast_network': broadcast.get('network', ''),
                            'broadcast_type': broadcast.get('type', ''),
                            'broadcast_locale': broadcast.get('locale', '')
                        })
                    
                    # Extract timezone info
                    if 'time_zones' in game:
                        tz = game['time_zones']
                        game_data.update({
                            'venue_timezone': tz.get('venue', ''),
                            'home_timezone': tz.get('home', ''),
                            'away_timezone': tz.get('away', '')
                        })
                    
                    parsed_games.append(game_data)
                    
                except Exception as e:
                    logger.error(f"Error parsing game {game.get('id', 'unknown')}: {e}")
                    continue
            
            logger.info(f"Parsed {len(parsed_games)} games from {file_path.name}")
            return parsed_games
            
        except Exception as e:
            logger.error(f"Error reading {file_path}: {e}")
            return []
    
    def fetch_player_stats_from_sportradar(self, game_id: str) -> Optional[Dict]:
        """Fetch player statistics from Sportradar API"""
        if not self.sportradar_key:
            logger.warning("No Sportradar API key available")
            return None
        
        try:
            url = f"https://api.sportradar.com/wnba/trial/v8/en/games/{game_id}/boxscore.json?api_key={self.sportradar_key}"
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                logger.info(f"Successfully fetched player stats for game {game_id}")
                return data
            else:
                logger.warning(f"Failed to fetch player stats for game {game_id}: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error fetching player stats for game {game_id}: {e}")
            return None
    
    def process_all_schedules(self) -> pd.DataFrame:
        """Process all schedule files and create comprehensive dataset"""
        logger.info("Processing all schedule files...")
        
        all_games = []
        
        # Process each season
        for season_file in sorted(self.data_dir.glob("*-schedule.json")):
            logger.info(f"Processing {season_file.name}")
            games = self.parse_schedule_file(season_file)
            all_games.extend(games)
        
        if not all_games:
            logger.error("No games found in schedule files")
            return pd.DataFrame()
        
        # Create DataFrame
        df = pd.DataFrame(all_games)
        
        # Clean and process data
        df = self._clean_dataframe(df)
        
        logger.info(f"Created dataset with {len(df)} games across {df['season'].nunique()} seasons")
        return df
    
    def _clean_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Clean and process the dataframe"""
        # Convert scheduled to datetime
        df['scheduled'] = pd.to_datetime(df['scheduled'], utc=True)
        df['date'] = df['scheduled'].dt.date.astype(str)
        df['time'] = df['scheduled'].dt.time.astype(str)
        
        # Add calculated fields
        df['total_points'] = df['home_points'].fillna(0) + df['away_points'].fillna(0)
        df['margin'] = abs(df['home_points'].fillna(0) - df['away_points'].fillna(0))
        
        # Determine winner
        df['home_win'] = df['home_points'] > df['away_points']
        df['away_win'] = df['away_points'] > df['home_points']
        df['winner'] = df.apply(lambda x: x['home_team_name'] if x['home_win'] else x['away_team_name'], axis=1)
        
        # Filter only completed games
        completed_games = df[df['status'] == 'closed'].copy()
        logger.info(f"Found {len(completed_games)} completed games out of {len(df)} total")
        
        return completed_games
    
    def save_datasets(self, df: pd.DataFrame):
        """Save datasets to parquet files"""
        if df.empty:
            logger.error("No data to save")
            return
        
        # Save main dataset
        main_path = self.output_dir / "wnba_real_matches.parquet"
        df.to_parquet(main_path, index=False)
        logger.info(f"Saved main dataset to {main_path}")
        
        # Save by season
        for season in sorted(df['season'].unique()):
            season_df = df[df['season'] == season].copy()
            season_dir = self.output_dir / f"season={season}"
            season_dir.mkdir(exist_ok=True)
            
            season_path = season_dir / f"matches_{season}.parquet"
            season_df.to_parquet(season_path, index=False)
            logger.info(f"Saved season {season} to {season_path} ({len(season_df)} matches)")
        
        # Create summary
        self._create_summary_report(df)
    
    def _create_summary_report(self, df: pd.DataFrame):
        """Create a summary report"""
        report_path = self.output_dir / "real_data_summary.md"
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("# Real WNBA Data Summary\n\n")
            f.write(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            f.write("## Overview\n\n")
            f.write(f"- **Total Games**: {len(df)}\n")
            f.write(f"- **Seasons Covered**: {', '.join(map(str, sorted(df['season'].unique())))}\n")
            f.write(f"- **Teams**: {len(df['home_team_name'].unique())}\n")
            f.write(f"- **Date Range**: {df['date'].min()} to {df['date'].max()}\n\n")
            
            f.write("## Season Breakdown\n\n")
            for season in sorted(df['season'].unique()):
                season_df = df[df['season'] == season]
                f.write(f"- **{season}**: {len(season_df)} games\n")
            
            f.write("\n## Team Statistics\n\n")
            team_stats = df.groupby('home_team_name').size().sort_values(ascending=False)
            for team, count in team_stats.items():
                f.write(f"- **{team}**: {count} home games\n")
            
            f.write("\n## Data Quality\n\n")
            f.write(f"- **Games with scores**: {len(df[df['home_points'].notna() & df['away_points'].notna()])}\n")
            f.write(f"- **Games with venue info**: {len(df[df['venue_name'].notna()])}\n")
            f.write(f"- **Games with broadcast info**: {len(df[df['broadcast_network'].notna()])}\n")
        
        logger.info(f"Created summary report at {report_path}")

def main():
    """Main execution function"""
    processor = RealWNBADataProcessor()
    
    # Process all schedules
    df = processor.process_all_schedules()
    
    if not df.empty:
        # Save datasets
        processor.save_datasets(df)
        
        print(f"\n[SUCCESS] Successfully created real WNBA dataset!")
        print(f"[INFO] Total games: {len(df)}")
        print(f"[INFO] Seasons: {', '.join(map(str, sorted(df['season'].unique())))}")
        print(f"[INFO] Teams: {len(df['home_team_name'].unique())}")
        print(f"[INFO] Saved to: {processor.output_dir}")
    else:
        print("[ERROR] Failed to create dataset")

if __name__ == "__main__":
    main()
