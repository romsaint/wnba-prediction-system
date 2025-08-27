#!/usr/bin/env python3
"""
WNBA Dataset Builder using py_ball

Iterates through WNBA seasons to collect comprehensive training data:
- Scoreboard/schedule data
- Team game logs and stats
- Player game logs and stats  
- Box scores (summary + advanced)
- Play-by-play data

Outputs parquet files ready for ML training.
"""

import os
import sys
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional
import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from providers.pyball_client import PyBallClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/pyball_dataset_build.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# WNBA seasons to process (format: "2023-24")
SEASONS = ["2023-24", "2022-23", "2021-22", "2020-21", "2019-20"]

# WNBA team IDs (from py_ball)
TEAM_IDS = {
    "1611661317": "Atlanta Dream",
    "1611661318": "Chicago Sky", 
    "1611661319": "Connecticut Sun",
    "1611661320": "Dallas Wings",
    "1611661321": "Indiana Fever",
    "1611661322": "Las Vegas Aces",
    "1611661323": "Los Angeles Sparks",
    "1611661324": "Minnesota Lynx",
    "1611661325": "New York Liberty",
    "1611661326": "Phoenix Mercury",
    "1611661327": "Seattle Storm",
    "1611661328": "Washington Mystics"
}

class WNBADatasetBuilder:
    """Builds comprehensive WNBA training datasets using py_ball."""
    
    def __init__(self, output_dir: str = "data/pyball_datasets"):
        self.client = PyBallClient()
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Data storage
        self.games_data = []
        self.team_stats = []
        self.player_stats = []
        self.boxscores = []
        self.play_by_play = []
        
    def build_season_dataset(self, season: str) -> None:
        """Build dataset for a specific WNBA season."""
        logger.info(f"Building dataset for season: {season}")
        
        # Get season schedule (approximate dates)
        season_start = self._get_season_start_date(season)
        season_end = self._get_season_end_date(season)
        
        current_date = season_start
        while current_date <= season_end:
            date_str = current_date.strftime("%m/%d/%Y")
            logger.info(f"Processing date: {date_str}")
            
            try:
                # Get scoreboard for this date
                scoreboard = self.client.scoreboard_v2(date_str, league_id="10")
                if scoreboard and "GameHeader" in scoreboard:
                    games = scoreboard["GameHeader"]
                    for game in games:
                        self._process_game(game, season, date_str)
                        
            except Exception as e:
                logger.error(f"Error processing {date_str}: {e}")
                
            current_date += timedelta(days=1)
            
        logger.info(f"Completed season {season}")
        
    def _get_season_start_date(self, season: str) -> datetime:
        """Get approximate start date for WNBA season."""
        year = int(season.split("-")[0])
        # WNBA typically starts in May
        return datetime(year, 5, 1)
        
    def _get_season_end_date(self, season: str) -> datetime:
        """Get approximate end date for WNBA season."""
        year = int(season.split("-")[0])
        # WNBA typically ends in September
        return datetime(year, 9, 30)
        
    def _process_game(self, game: Dict[str, Any], season: str, game_date: str) -> None:
        """Process a single game and collect all available data."""
        game_id = game.get("GAME_ID")
        if not game_id:
            return
            
        logger.info(f"Processing game: {game_id}")
        
        # Basic game info
        game_data = {
            "game_id": game_id,
            "season": season,
            "game_date": game_date,
            "home_team_id": game.get("HOME_TEAM_ID"),
            "away_team_id": game.get("VISITOR_TEAM_ID"),
            "home_team_name": TEAM_IDS.get(str(game.get("HOME_TEAM_ID")), "Unknown"),
            "away_team_name": TEAM_IDS.get(str(game.get("VISITOR_TEAM_ID")), "Unknown"),
            "home_score": game.get("HOME_TEAM_SCORE"),
            "away_score": game.get("VISITOR_TEAM_SCORE"),
            "game_status": game.get("GAME_STATUS_TEXT"),
            "game_time": game.get("GAME_TIME_UTC")
        }
        self.games_data.append(game_data)
        
        # Get box score data
        try:
            boxscore = self.client.boxscore_summary(game_id)
            if boxscore:
                self._process_boxscore(boxscore, game_id, season)
        except Exception as e:
            logger.warning(f"Could not fetch boxscore for {game_id}: {e}")
            
        # Get play-by-play data
        try:
            pbp = self.client.play_by_play_v2(game_id)
            if pbp:
                self._process_play_by_play(pbp, game_id, season)
        except Exception as e:
            logger.warning(f"Could not fetch PBP for {game_id}: {e}")
            
        # Get team stats for this game
        try:
            self._get_team_game_stats(game_id, season)
        except Exception as e:
            logger.warning(f"Could not fetch team stats for {game_id}: {e}")
            
    def _process_boxscore(self, boxscore: Dict[str, Any], game_id: str, season: str) -> None:
        """Process box score data."""
        if "PlayerStats" in boxscore:
            for player in boxscore["PlayerStats"]:
                player_data = {
                    "game_id": game_id,
                    "season": season,
                    "player_id": player.get("PLAYER_ID"),
                    "player_name": player.get("PLAYER_NAME"),
                    "team_id": player.get("TEAM_ID"),
                    "team_name": TEAM_IDS.get(str(player.get("TEAM_ID")), "Unknown"),
                    "minutes": player.get("MIN"),
                    "points": player.get("PTS"),
                    "rebounds": player.get("REB"),
                    "assists": player.get("AST"),
                    "steals": player.get("STL"),
                    "blocks": player.get("BLK"),
                    "turnovers": player.get("TO"),
                    "fouls": player.get("PF"),
                    "field_goals_made": player.get("FGM"),
                    "field_goals_attempted": player.get("FGA"),
                    "three_points_made": player.get("FG3M"),
                    "three_points_attempted": player.get("FG3A"),
                    "free_throws_made": player.get("FTM"),
                    "free_throws_attempted": player.get("FTA"),
                    "plus_minus": player.get("PLUS_MINUS")
                }
                self.player_stats.append(player_data)
                
    def _process_play_by_play(self, pbp: Dict[str, Any], game_id: str, season: str) -> None:
        """Process play-by-play data."""
        if "PlayByPlay" in pbp:
            for play in pbp["PlayByPlay"]:
                play_data = {
                    "game_id": game_id,
                    "season": season,
                    "period": play.get("PERIOD"),
                    "time": play.get("GAME_CLOCK"),
                    "score": play.get("SCORE"),
                    "score_margin": play.get("SCOREMARGIN"),
                    "description": play.get("HOMEDESCRIPTION") or play.get("VISITORDESCRIPTION"),
                    "play_type": play.get("EVENTMSGTYPE"),
                    "team_id": play.get("TEAM_ID"),
                    "player_id": play.get("PLAYER1_ID")
                }
                self.play_by_play.append(play_data)
                
    def _get_team_game_stats(self, game_id: str, season: str) -> None:
        """Get team-level game statistics."""
        # This would require additional API calls to get team game logs
        # For now, we'll collect basic team stats from boxscore
        pass
        
    def export_datasets(self) -> None:
        """Export all collected data to parquet files."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Export games data
        if self.games_data:
            games_df = pd.DataFrame(self.games_data)
            games_file = self.output_dir / f"wnba_games_{timestamp}.parquet"
            games_df.to_parquet(games_file, index=False)
            logger.info(f"Exported {len(self.games_data)} games to {games_file}")
            
        # Export player stats
        if self.player_stats:
            players_df = pd.DataFrame(self.player_stats)
            players_file = self.output_dir / f"wnba_player_stats_{timestamp}.parquet"
            players_df.to_parquet(players_file, index=False)
            logger.info(f"Exported {len(self.player_stats)} player stats to {players_file}")
            
        # Export play-by-play
        if self.play_by_play:
            pbp_df = pd.DataFrame(self.play_by_play)
            pbp_file = self.output_dir / f"wnba_play_by_play_{timestamp}.parquet"
            pbp_df.to_parquet(pbp_file, index=False)
            logger.info(f"Exported {len(self.play_by_play)} PBP records to {pbp_file}")
            
        # Create summary report
        summary = {
            "timestamp": timestamp,
            "total_games": len(self.games_data),
            "total_player_stats": len(self.player_stats),
            "total_pbp_records": len(self.play_by_play),
            "seasons_processed": SEASONS,
            "output_directory": str(self.output_dir)
        }
        
        summary_file = self.output_dir / f"dataset_summary_{timestamp}.json"
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)
            
        logger.info(f"Dataset build complete. Summary: {summary_file}")
        
    def run(self) -> None:
        """Run the complete dataset build process."""
        logger.info("Starting WNBA dataset build process...")
        
        # Create logs directory
        Path("logs").mkdir(exist_ok=True)
        
        try:
            for season in SEASONS:
                self.build_season_dataset(season)
                
            self.export_datasets()
            
        except KeyboardInterrupt:
            logger.info("Dataset build interrupted by user")
        except Exception as e:
            logger.error(f"Dataset build failed: {e}")
            raise


def main():
    """Main entry point."""
    builder = WNBADatasetBuilder()
    builder.run()


if __name__ == "__main__":
    main()
