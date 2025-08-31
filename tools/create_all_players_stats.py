#!/usr/bin/env python3
"""
Create comprehensive all_players_stat file from available data sources.
This script parses the dataforbet_players.parquet file and creates a structured
all_players_stat.csv with all player statistics.
"""

import pandas as pd
import json
import logging
from pathlib import Path
from datetime import datetime
import re

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def parse_player_stats_string(stats_string):
    """
    Parse the player stats string from dataforbet_players.parquet
    Format: "Player,Team,Pos,G,MP,G,GS,MP,FG,FGA,FG%,3P,3PA,3P%,2P,2PA,2P%,FT,FTA,FT%,ORB,TRB,AST,STL,BLK,TOV,PF,PTS"
    """
    if not stats_string or pd.isna(stats_string):
        return None
    
    # Split by comma, but handle quoted values
    parts = stats_string.split(',')
    
    if len(parts) < 28:  # Minimum expected columns
        logger.warning(f"Invalid stats string format: {stats_string[:100]}...")
        return None
    
    try:
        player_data = {
            'Player': parts[0],
            'Team': parts[1],
            'Pos': parts[2],
            'G': parts[3],
            'MP': parts[4],
            'G_2': parts[5],  # Duplicate G column
            'GS': parts[6],
            'MP_2': parts[7],  # Duplicate MP column
            'FG': parts[8],
            'FGA': parts[9],
            'FG%': parts[10],
            '3P': parts[11],
            '3PA': parts[12],
            '3P%': parts[13],
            '2P': parts[14],
            '2PA': parts[15],
            '2P%': parts[16],
            'FT': parts[17],
            'FTA': parts[18],
            'FT%': parts[19],
            'ORB': parts[20],
            'TRB': parts[21],
            'AST': parts[22],
            'STL': parts[23],
            'BLK': parts[24],
            'TOV': parts[25],
            'PF': parts[26],
            'PTS': parts[27]
        }
        
        # Clean numeric values
        numeric_fields = ['G', 'MP', 'GS', 'FG', 'FGA', '3P', '3PA', '2P', '2PA', 'FT', 'FTA', 'ORB', 'TRB', 'AST', 'STL', 'BLK', 'TOV', 'PF', 'PTS']
        percentage_fields = ['FG%', '3P%', '2P%', 'FT%']
        
        for field in numeric_fields:
            if field in player_data:
                try:
                    value = player_data[field]
                    if value and value != '':
                        # Remove any non-numeric characters except decimal point
                        clean_value = re.sub(r'[^\d.]', '', str(value))
                        if clean_value:
                            player_data[field] = float(clean_value)
                        else:
                            player_data[field] = 0.0
                    else:
                        player_data[field] = 0.0
                except (ValueError, TypeError):
                    player_data[field] = 0.0
        
        for field in percentage_fields:
            if field in player_data:
                try:
                    value = player_data[field]
                    if value and value != '':
                        # Handle percentage values (e.g., ".430" should be 0.430)
                        clean_value = str(value).replace('%', '')
                        if clean_value.startswith('.'):
                            clean_value = '0' + clean_value
                        if clean_value:
                            player_data[field] = float(clean_value)
                        else:
                            player_data[field] = 0.0
                    else:
                        player_data[field] = 0.0
                except (ValueError, TypeError):
                    player_data[field] = 0.0
        
        return player_data
        
    except Exception as e:
        logger.error(f"Error parsing player stats: {e}")
        return None

def create_all_players_stats():
    """Create comprehensive all_players_stat.csv file"""
    
    # Load the player data
    players_file = Path("data/clean/dataforbet_players.parquet")
    if not players_file.exists():
        logger.error("dataforbet_players.parquet not found")
        return False
    
    logger.info("Loading player data from parquet file...")
    df = pd.read_parquet(players_file)
    
    logger.info(f"Loaded {len(df)} player records")
    
    # Parse all player stats
    all_players = []
    valid_records = 0
    
    for idx, row in df.iterrows():
        stats_string = row.iloc[0]  # First column contains the stats string
        season = row['season']
        
        player_data = parse_player_stats_string(stats_string)
        if player_data:
            player_data['season'] = season
            all_players.append(player_data)
            valid_records += 1
    
    logger.info(f"Successfully parsed {valid_records} player records")
    
    if not all_players:
        logger.error("No valid player records found")
        return False
    
    # Create DataFrame
    players_df = pd.DataFrame(all_players)
    
    # Save to CSV
    output_file = Path("data/all_players_stat.csv")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    
    players_df.to_csv(output_file, index=False)
    logger.info(f"Saved {len(players_df)} player records to {output_file}")
    
    # Create summary statistics
    summary = {
        'total_players': len(players_df),
        'teams': players_df['Team'].nunique(),
        'positions': players_df['Pos'].nunique(),
        'seasons': players_df['season'].nunique(),
        'avg_points': players_df['PTS'].mean(),
        'avg_assists': players_df['AST'].mean(),
        'avg_rebounds': players_df['TRB'].mean(),
        'created_at': datetime.now().isoformat()
    }
    
    # Save summary
    summary_file = Path("data/all_players_stat_summary.json")
    with open(summary_file, 'w') as f:
        json.dump(summary, f, indent=2)
    
    logger.info(f"Summary saved to {summary_file}")
    
    # Print sample data
    print("\n📊 Sample player statistics:")
    print("=" * 80)
    sample_players = players_df.head(5)
    for _, player in sample_players.iterrows():
        print(f"  {player['Player']} ({player['Team']}) - {player['Pos']}")
        print(f"    Games: {player['G']}, Minutes: {player['MP']}, Points: {player['PTS']}")
        print(f"    FG: {player['FG']}/{player['FGA']} ({player['FG%']:.1%}), 3P: {player['3P']}/{player['3PA']} ({player['3P%']:.1%})")
        print(f"    Rebounds: {player['TRB']}, Assists: {player['AST']}, Steals: {player['STL']}, Blocks: {player['BLK']}")
        print()
    
    return True

def fix_player_data_parsing():
    """Fix the player data parsing in generate_upcoming_reports.py"""
    
    # Read the current generate_upcoming_reports.py
    script_file = Path("tools/generate_upcoming_reports.py")
    if not script_file.exists():
        logger.error("generate_upcoming_reports.py not found")
        return False
    
    with open(script_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Find and replace the player data parsing section
    old_pattern = r'# Parse combined player stats string.*?players_df_clean = pd\.DataFrame\(parsed_players\)'
    new_content = '''# Parse combined player stats string
    parsed_players = []
    for idx, row in players_df.iterrows():
        stats_string = row.iloc[0]  # First column contains the stats string
        if pd.notna(stats_string) and stats_string:
            # Parse the comma-separated stats string
            parts = stats_string.split(',')
            if len(parts) >= 28:
                try:
                    player_data = {
                        'Player': parts[0],
                        'Team': parts[1],
                        'Pos': parts[2],
                        'G': parts[3],
                        'MP': parts[4],
                        'GS': parts[6],
                        'FG': parts[8],
                        'FGA': parts[9],
                        'FG%': parts[10],
                        '3P': parts[11],
                        '3PA': parts[12],
                        '3P%': parts[13],
                        '2P': parts[14],
                        '2PA': parts[15],
                        '2P%': parts[16],
                        'FT': parts[17],
                        'FTA': parts[18],
                        'FT%': parts[19],
                        'ORB': parts[20],
                        'TRB': parts[21],
                        'AST': parts[22],
                        'STL': parts[23],
                        'BLK': parts[24],
                        'TOV': parts[25],
                        'PF': parts[26],
                        'PTS': parts[27]
                    }
                    parsed_players.append(player_data)
                except Exception as e:
                    logger.warning(f"Error parsing player stats row {idx}: {e}")
    
    players_df_clean = pd.DataFrame(parsed_players)'''
    
    # Use regex to replace the content
    import re
    new_content_full = re.sub(old_pattern, new_content, content, flags=re.DOTALL)
    
    if new_content_full != content:
        with open(script_file, 'w', encoding='utf-8') as f:
            f.write(new_content_full)
        logger.info("Fixed player data parsing in generate_upcoming_reports.py")
        return True
    else:
        logger.info("No changes needed in generate_upcoming_reports.py")
        return True

def main():
    """Main function"""
    print("🏀 Creating All Players Statistics")
    print("=" * 50)
    
    # Create all_players_stat.csv
    if create_all_players_stats():
        print("✅ Successfully created all_players_stat.csv")
    else:
        print("❌ Failed to create all_players_stat.csv")
        return
    
    # Fix player data parsing
    if fix_player_data_parsing():
        print("✅ Fixed player data parsing")
    else:
        print("❌ Failed to fix player data parsing")
        return
    
    print("\n🎉 All tasks completed successfully!")
    print("\n📁 Files created:")
    print("  - data/all_players_stat.csv (comprehensive player statistics)")
    print("  - data/all_players_stat_summary.json (summary statistics)")
    print("  - tools/generate_upcoming_reports.py (fixed player parsing)")

if __name__ == "__main__":
    main()
