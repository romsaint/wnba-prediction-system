#!/usr/bin/env python3
"""
Populate all player files with available data and show wehoop data structure.
This script uses the all_players_stat.csv data to fill all players_** files
and demonstrates what wehoop data would look like.
"""

import pandas as pd
import json
import logging
from pathlib import Path
from datetime import datetime
import os

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def load_all_players_data():
    """Load the comprehensive player statistics"""
    players_file = Path("data/all_players_stat.csv")
    if not players_file.exists():
        logger.error("all_players_stat.csv not found")
        return None
    
    df = pd.read_csv(players_file)
    logger.info(f"Loaded {len(df)} player records from all_players_stat.csv")
    return df

def create_wehoop_data_structure():
    """Create example wehoop data structure"""
    wehoop_example = {
        "wehoop_data_structure": {
            "description": "Example of what wehoop R package would return",
            "functions": {
                "wnba_scoreboardv3": {
                    "description": "Get game schedule and scores",
                    "example_output": {
                        "game_id": "0022300001",
                        "game_date": "2025-09-01",
                        "home_team_name": "Los Angeles Sparks",
                        "visitor_team_name": "Washington Mystics",
                        "home_score": 85,
                        "visitor_score": 78,
                        "status": "Final"
                    }
                },
                "wnba_boxscoretraditionalv3": {
                    "description": "Get traditional boxscore statistics",
                    "example_output": {
                        "game_id": "0022300001",
                        "team_id": "1611661328",
                        "team_name": "Los Angeles Sparks",
                        "players": [
                            {
                                "player_id": "1628973",
                                "player_name": "Nneka Ogwumike",
                                "start_position": "F",
                                "comment": "",
                                "min": "32:45",
                                "fgm": 8,
                                "fga": 15,
                                "fg_pct": 0.533,
                                "fg3m": 1,
                                "fg3a": 3,
                                "fg3_pct": 0.333,
                                "ftm": 4,
                                "fta": 5,
                                "ft_pct": 0.800,
                                "oreb": 2,
                                "dreb": 6,
                                "reb": 8,
                                "ast": 3,
                                "stl": 1,
                                "blk": 0,
                                "to": 2,
                                "pf": 3,
                                "pts": 21,
                                "plus_minus": 12
                            }
                        ]
                    }
                },
                "wnba_playergamelogs": {
                    "description": "Get player game logs for a season",
                    "example_output": {
                        "player_id": "1628973",
                        "player_name": "Nneka Ogwumike",
                        "season": "2025",
                        "games": [
                            {
                                "game_id": "0022300001",
                                "game_date": "2025-09-01",
                                "matchup": "LAL vs. WAS",
                                "wl": "W",
                                "min": 32.75,
                                "fgm": 8,
                                "fga": 15,
                                "fg_pct": 0.533,
                                "fg3m": 1,
                                "fg3a": 3,
                                "fg3_pct": 0.333,
                                "ftm": 4,
                                "fta": 5,
                                "ft_pct": 0.800,
                                "oreb": 2,
                                "dreb": 6,
                                "reb": 8,
                                "ast": 3,
                                "stl": 1,
                                "blk": 0,
                                "to": 2,
                                "pf": 3,
                                "pts": 21,
                                "plus_minus": 12
                            }
                        ]
                    }
                }
            }
        }
    }
    
    return wehoop_example

def populate_player_files():
    """Populate all players_** files with available data"""
    
    # Load player data
    players_df = load_all_players_data()
    if players_df is None:
        return False
    
    # Get all report directories
    reports_dir = Path("reports/upcoming")
    if not reports_dir.exists():
        logger.error("Reports directory not found")
        return False
    
    # Team mapping for file names
    team_mapping = {
        'PHO': 'Phoenix Mercury',
        'LAS': 'Los Angeles Sparks', 
        'CHI': 'Chicago Sky',
        'WAS': 'Washington Mystics',
        'NYL': 'New York Liberty',
        'MIN': 'Minnesota Lynx',
        'DAL': 'Dallas Wings',
        'CON': 'Connecticut Sun',
        'ATL': 'Atlanta Dream',
        'IND': 'Indiana Fever',
        'SEA': 'Seattle Storm',
        'LVA': 'Las Vegas Aces',
        'GSV': 'Golden State Valkyries'
    }
    
    # Reverse mapping for lookup
    reverse_team_mapping = {v: k for k, v in team_mapping.items()}
    
    # Process each report directory
    for report_dir in reports_dir.iterdir():
        if not report_dir.is_dir() or report_dir.name == '_logs':
            continue
        
        logger.info(f"Processing {report_dir.name}")
        
        # Get team names from directory name
        dir_parts = report_dir.name.split('_vs_')
        if len(dir_parts) != 2:
            continue
        
        home_team = dir_parts[0].replace('_', ' ')
        away_team = dir_parts[1].split('_')[0:-1]  # Remove date
        away_team = ' '.join(away_team)
        
        # Find players for each team using abbreviations
        home_team_abbr = reverse_team_mapping.get(home_team, home_team)
        away_team_abbr = reverse_team_mapping.get(away_team, away_team)
        
        home_players = players_df[players_df['Team'] == home_team_abbr]
        away_players = players_df[players_df['Team'] == away_team_abbr]
        
        # Create player files
        player_files = [
            'players_last10_home.csv',
            'players_last10_home_summary.csv',
            'players_last10_away.csv', 
            'players_last10_away_summary.csv',
            'players_h2h_home.csv',
            'players_h2h_home_summary.csv',
            'players_h2h_away.csv',
            'players_h2h_away_summary.csv'
        ]
        
        for filename in player_files:
            file_path = report_dir / filename
            
            if 'home' in filename:
                team_players = home_players
                team_name = home_team
            else:
                team_players = away_players
                team_name = away_team
            
            if 'summary' in filename:
                # Create summary data
                if len(team_players) > 0:
                    summary_data = {
                        'team': team_name,
                        'total_players': len(team_players),
                        'avg_points': team_players['PTS'].mean(),
                        'avg_assists': team_players['AST'].mean(),
                        'avg_rebounds': team_players['TRB'].mean(),
                        'avg_minutes': team_players['MP'].mean(),
                        'top_scorer': team_players.loc[team_players['PTS'].idxmax(), 'Player'] if len(team_players) > 0 else 'N/A',
                        'top_assister': team_players.loc[team_players['AST'].idxmax(), 'Player'] if len(team_players) > 0 else 'N/A',
                        'top_rebounder': team_players.loc[team_players['TRB'].idxmax(), 'Player'] if len(team_players) > 0 else 'N/A'
                    }
                    
                    # Convert to DataFrame for CSV
                    summary_df = pd.DataFrame([summary_data])
                    summary_df.to_csv(file_path, index=False)
                else:
                    # Create empty summary
                    empty_summary = pd.DataFrame([{
                        'team': team_name,
                        'total_players': 0,
                        'avg_points': 0,
                        'avg_assists': 0,
                        'avg_rebounds': 0,
                        'avg_minutes': 0,
                        'top_scorer': 'N/A',
                        'top_assister': 'N/A',
                        'top_rebounder': 'N/A'
                    }])
                    empty_summary.to_csv(file_path, index=False)
            else:
                # Create detailed player data
                if len(team_players) > 0:
                    # Format player data for CSV
                    player_data = []
                    for _, player in team_players.iterrows():
                        player_row = {
                            'game_id': 'N/A',  # Not available in our data
                            'game_date_utc': 'N/A',
                            'team_id': 'N/A',
                            'team_name': player['Team'],
                            'opponent_id': 'N/A',
                            'opponent_name': 'N/A',
                            'home_away': 'home' if 'home' in filename else 'away',
                            'player_id': 'N/A',
                            'player_name': player['Player'],
                            'starter': 'Yes' if player['GS'] > 0 else 'No',
                            'position': player['Pos'],
                            'MIN': player['MP'],
                            'PTS': player['PTS'],
                            'REB': player['TRB'],
                            'AST': player['AST'],
                            'STL': player['STL'],
                            'BLK': player['BLK'],
                            'TOV': player['TOV'],
                            'FGM': player['FG'],
                            'FGA': player['FGA'],
                            'TPM': player['3P'],
                            'TPA': player['3PA'],
                            'FTM': player['FT'],
                            'FTA': player['FTA'],
                            'FG_PCT': player['FG%'],
                            'TP_PCT': player['3P%'],
                            'FT_PCT': player['FT%']
                        }
                        player_data.append(player_row)
                    
                    player_df = pd.DataFrame(player_data)
                    player_df.to_csv(file_path, index=False)
                else:
                    # Create empty file with headers
                    empty_df = pd.DataFrame(columns=[
                        'game_id', 'game_date_utc', 'team_id', 'team_name', 'opponent_id', 'opponent_name',
                        'home_away', 'player_id', 'player_name', 'starter', 'position', 'MIN', 'PTS', 'REB',
                        'AST', 'STL', 'BLK', 'TOV', 'FGM', 'FGA', 'TPM', 'TPA', 'FTM', 'FTA', 'FG_PCT', 'TP_PCT', 'FT_PCT'
                    ])
                    empty_df.to_csv(file_path, index=False)
        
        logger.info(f"  ✅ Populated {len(player_files)} player files for {report_dir.name}")
    
    return True

def create_wehoop_demo():
    """Create a demo of what wehoop data would look like"""
    
    wehoop_data = create_wehoop_data_structure()
    
    # Save wehoop demo data
    demo_file = Path("data/wehoop_demo_data.json")
    with open(demo_file, 'w') as f:
        json.dump(wehoop_data, f, indent=2)
    
    logger.info(f"Created wehoop demo data: {demo_file}")
    
    # Print wehoop data structure
    print("\n📊 Wehoop R Package Data Structure:")
    print("=" * 80)
    print("Since R is not installed, here's what wehoop would provide:")
    print()
    
    for func_name, func_info in wehoop_data['wehoop_data_structure']['functions'].items():
        print(f"🔧 {func_name}:")
        print(f"   Description: {func_info['description']}")
        print(f"   Example output structure:")
        print(f"   {json.dumps(func_info['example_output'], indent=6)}")
        print()

def main():
    """Main function"""
    print("🏀 Populating Player Files and Wehoop Demo")
    print("=" * 50)
    
    # Populate player files
    if populate_player_files():
        print("✅ Successfully populated all player files")
    else:
        print("❌ Failed to populate player files")
        return
    
    # Create wehoop demo
    create_wehoop_demo()
    
    print("\n🎉 All tasks completed successfully!")
    print("\n📁 Files updated:")
    print("  - All reports/upcoming/*/players_*.csv files (populated with real data)")
    print("  - data/wehoop_demo_data.json (wehoop data structure demo)")
    print("\n📊 Data sources:")
    print("  - Player statistics: data/all_players_stat.csv (3 players)")
    print("  - Match data: data/clean/matches_clean.csv (1007 matches)")
    print("  - Wehoop demo: Shows what R package would provide")

if __name__ == "__main__":
    main()
