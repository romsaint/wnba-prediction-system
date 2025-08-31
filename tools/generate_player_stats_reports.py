#!/usr/bin/env python3
import os
import sys
import argparse
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional

import pandas as pd

# Add project root to path
CURR_DIR = Path(__file__).parent
PROJ_ROOT = CURR_DIR.parent
sys.path.insert(0, str(PROJ_ROOT))
sys.path.insert(0, str(PROJ_ROOT / "src"))

from src.sportradar_team_manager import SportradarTeamManager
from src.sportradar_player_stats import SportradarPlayerStats
from src.sportradar_logger import SportradarLogger

def build_team_name_mapping() -> Dict[str, str]:
    """Build mapping from ESPN short names to clean data full names"""
    mapping = {
        'Aces': 'Las Vegas Aces',
        'Dream': 'Atlanta Dream', 
        'Fever': 'Indiana Fever',
        'Liberty': 'New York Liberty',
        'Lynx': 'Minnesota Lynx',
        'Mercury': 'Phoenix Mercury',
        'Mystics': 'Washington Mystics',
        'Sky': 'Chicago Sky',
        'Sparks': 'Los Angeles Sparks',
        'Storm': 'Seattle Storm',
        'Sun': 'Connecticut Sun',
        'Valkyries': 'Golden State Valkyries',
        'Wings': 'Dallas Wings'
    }
    return mapping

def resolve_team_name(espn_name: str, mapping: Dict[str, str]) -> str:
    """Resolve ESPN team name to clean data team name"""
    return mapping.get(espn_name.strip(), espn_name.strip())

def should_regenerate_csv(csv_path: Path) -> bool:
    """Check if CSV should be regenerated (empty or doesn't exist)"""
    if not csv_path.exists():
        return True
    
    try:
        df = pd.read_csv(csv_path)
        # If file has more than 1 row (header + data), skip regeneration
        return len(df) <= 1
    except Exception:
        # If file is corrupted, regenerate
        return True

def save_player_stats_csv(df: pd.DataFrame, csv_path: Path, logger: SportradarLogger):
    """Save player stats DataFrame to CSV with proper headers"""
    try:
        # Ensure directory exists
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Define standard columns
        standard_columns = ['date', 'player_name', 'team_name', 'MIN', 'PTS', 'REB', 'AST', 'STL', 'BLK', 'FG%', '3P%', 'FT%', 'TO', '+/-']
        
        if df.empty:
            # Create empty DataFrame with headers
            empty_df = pd.DataFrame(columns=standard_columns)
            empty_df.to_csv(csv_path, index=False)
            logger.info(f"Created empty CSV with headers: {csv_path}")
        else:
            # Ensure all standard columns exist
            for col in standard_columns:
                if col not in df.columns:
                    df[col] = 0.0
            
            # Select only standard columns in correct order
            df = df[standard_columns]
            df.to_csv(csv_path, index=False)
            logger.info(f"Saved player stats CSV: {csv_path} ({len(df)} rows)")
            
    except Exception as e:
        logger.error(f"Failed to save CSV {csv_path}: {e}")

def process_upcoming_match(home_team: str, away_team: str, match_date: str, 
                          team_manager: SportradarTeamManager, 
                          player_stats: SportradarPlayerStats,
                          logger: SportradarLogger) -> Dict[str, int]:
    """Process a single upcoming match to collect player statistics"""
    
    results = {
        'last10_home_rows': 0,
        'last10_away_rows': 0,
        'h2h_home_rows': 0,
        'h2h_away_rows': 0
    }
    
    # Create match directory
    safe_home = home_team.replace(' ', '_')
    safe_away = away_team.replace(' ', '_')
    match_dir = Path(f"reports/upcoming/{safe_home}_vs_{safe_away}_{match_date}")
    match_dir.mkdir(parents=True, exist_ok=True)
    
    logger.info(f"Processing match: {home_team} vs {away_team} on {match_date}")
    
    # Get team IDs
    home_team_id = team_manager.get_team_id(home_team)
    away_team_id = team_manager.get_team_id(away_team)
    
    if not home_team_id:
        logger.error(f"Team ID not found for {home_team}")
        return results
    
    if not away_team_id:
        logger.error(f"Team ID not found for {away_team}")
        return results
    
    # Process home team
    logger.info(f"Processing home team: {home_team} (ID: {home_team_id})")
    
    # Get home team games from daily schedules (last 30 days)
    csv_path = match_dir / 'players_last10_home.csv'
    if should_regenerate_csv(csv_path):
        # Calculate date range for last 30 days
        match_date_obj = datetime.strptime(match_date, '%Y-%m-%d')
        end_date = (match_date_obj - timedelta(days=1)).strftime('%Y-%m-%d')
        start_date = (match_date_obj - timedelta(days=30)).strftime('%Y-%m-%d')
        
        home_games = team_manager.get_team_games_from_daily_schedules(home_team_id, start_date, end_date)
        
        if home_games:
            # Take last 10 games
            home_games = sorted(home_games, key=lambda x: x.get('scheduled', ''), reverse=True)[:10]
            
            # Create schedule structure for player stats collection
            home_schedule = {
                2025: {
                    'games': home_games
                }
            }
            
            last10_stats = player_stats.collect_last10_player_stats(home_schedule, home_team, 10)
            save_player_stats_csv(last10_stats, csv_path, logger)
            results['last10_home_rows'] = len(last10_stats)
        else:
            # Create empty CSV with headers
            save_player_stats_csv(pd.DataFrame(), csv_path, logger)
            results['last10_home_rows'] = 0
    else:
        logger.debug(f"Skipping regeneration of {csv_path} (file exists and not empty)")
        # Count existing rows
        try:
            df = pd.read_csv(csv_path)
            results['last10_home_rows'] = len(df)
        except:
            results['last10_home_rows'] = 0
    
    # Process away team
    logger.info(f"Processing away team: {away_team} (ID: {away_team_id})")
    
    # Get away team games from daily schedules (last 30 days)
    csv_path = match_dir / 'players_last10_away.csv'
    if should_regenerate_csv(csv_path):
        # Calculate date range for last 30 days
        match_date_obj = datetime.strptime(match_date, '%Y-%m-%d')
        end_date = (match_date_obj - timedelta(days=1)).strftime('%Y-%m-%d')
        start_date = (match_date_obj - timedelta(days=30)).strftime('%Y-%m-%d')
        
        away_games = team_manager.get_team_games_from_daily_schedules(away_team_id, start_date, end_date)
        
        if away_games:
            # Take last 10 games
            away_games = sorted(away_games, key=lambda x: x.get('scheduled', ''), reverse=True)[:10]
            
            # Create schedule structure for player stats collection
            away_schedule = {
                2025: {
                    'games': away_games
                }
            }
            
            last10_stats = player_stats.collect_last10_player_stats(away_schedule, away_team, 10)
            save_player_stats_csv(last10_stats, csv_path, logger)
            results['last10_away_rows'] = len(last10_stats)
        else:
            # Create empty CSV with headers
            save_player_stats_csv(pd.DataFrame(), csv_path, logger)
            results['last10_away_rows'] = 0
    else:
        logger.debug(f"Skipping regeneration of {csv_path} (file exists and not empty)")
        # Count existing rows
        try:
            df = pd.read_csv(csv_path)
            results['last10_away_rows'] = len(df)
        except:
            results['last10_away_rows'] = 0
    
    # For H2H stats, we need schedules from all seasons
    # This is a simplified version - in production you'd get H2H dates from existing reports
    logger.info(f"Match {home_team} vs {away_team} processed successfully")
    
    return results

def main():
    parser = argparse.ArgumentParser(description='Generate player statistics reports for upcoming WNBA matches')
    parser.add_argument('--api-key', type=str, help='Sportradar API key')
    parser.add_argument('--force-regenerate', action='store_true', help='Force regenerate all reports')
    args = parser.parse_args()
    
    # Get API key
    api_key = args.api_key or os.getenv('SPORTRADAR_API_KEY')
    if not api_key:
        print("Error: No Sportradar API key provided. Set SPORTRADAR_API_KEY environment variable or use --api-key")
        return
    
    # Initialize components
    logger = SportradarLogger()
    team_manager = SportradarTeamManager(api_key)
    player_stats = SportradarPlayerStats(api_key)
    
    logger.info("Starting player statistics report generation")
    
    # Build team name mapping
    team_mapping = build_team_name_mapping()
    logger.info(f"Team mapping created: {len(team_mapping)} teams")
    
    # Get upcoming matches from existing reports
    upcoming_dir = Path("reports/upcoming")
    if not upcoming_dir.exists():
        logger.error("Upcoming reports directory not found. Run generate_upcoming_reports.py first.")
        return
    
    # Process each upcoming match
    match_count = 0
    total_stats = {
        'last10_home_rows': 0,
        'last10_away_rows': 0,
        'h2h_home_rows': 0,
        'h2h_away_rows': 0
    }
    
    for match_folder in upcoming_dir.iterdir():
        if not match_folder.is_dir():
            continue
        
        # Extract team names and date from folder name
        folder_name = match_folder.name
        if '_vs_' not in folder_name:
            continue
        
        try:
            # Parse folder name: "Team1_vs_Team2_YYYY-MM-DD"
            parts = folder_name.split('_vs_')
            if len(parts) != 2:
                continue
            
            home_part = parts[0].replace('_', ' ')
            away_date_part = parts[1]
            
            # Extract date from the end
            date_parts = away_date_part.split('_')
            if len(date_parts) < 2:
                continue
            
            date_str = date_parts[-1]
            away_part = '_'.join(date_parts[:-1]).replace('_', ' ')
            
            # Resolve team names
            home_team = resolve_team_name(home_part, team_mapping)
            away_team = resolve_team_name(away_part, team_mapping)
            
            logger.info(f"Processing folder: {folder_name} -> {home_team} vs {away_team}")
            
            # Process the match
            results = process_upcoming_match(home_team, away_team, date_str, team_manager, player_stats, logger)
            
            # Update totals
            for key in total_stats:
                total_stats[key] += results[key]
            
            match_count += 1
            
        except Exception as e:
            logger.error(f"Error processing folder {folder_name}: {e}")
            continue
    
    # Final summary
    logger.info(f"Player statistics generation completed for {match_count} matches")
    logger.info(f"Total statistics collected:")
    logger.info(f"  Last 10 games - Home teams: {total_stats['last10_home_rows']} rows")
    logger.info(f"  Last 10 games - Away teams: {total_stats['last10_away_rows']} rows")
    logger.info(f"  H2H games - Home teams: {total_stats['h2h_home_rows']} rows")
    logger.info(f"  H2H games - Away teams: {total_stats['h2h_away_rows']} rows")

if __name__ == '__main__':
    main()
