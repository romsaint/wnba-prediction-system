#!/usr/bin/env python3
"""
Fetch Player Stats using WNBA Stats API

This script uses the official WNBA Stats API to fetch player statistics for matches
from the upcoming reports folders.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import List, Dict, Optional
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from wnba_stats_player_fetcher import WNBAStatsPlayerFetcher, GameMatch

def load_matches_from_csv(csv_path: Path) -> List[GameMatch]:
    """Load matches from CSV file and convert to GameMatch objects"""
    if not csv_path.exists():
        print(f"CSV file not found: {csv_path}")
        return []
    
    try:
        df = pd.read_csv(csv_path)
        matches = []
        
        for _, row in df.iterrows():
            match = GameMatch(
                date=str(row['date']),
                home_team=str(row['home_team']),
                away_team=str(row['away_team']),
                home_score=int(row['home_score']) if pd.notna(row['home_score']) else None,
                away_score=int(row['away_score']) if pd.notna(row['away_score']) else None
            )
            matches.append(match)
        
        print(f"Loaded {len(matches)} matches from {csv_path}")
        return matches
        
    except Exception as e:
        print(f"Error loading CSV {csv_path}: {e}")
        return []

def load_matches_from_report_folder(report_folder: Path) -> Dict[str, List[GameMatch]]:
    """Load matches from a report folder containing last10 and H2H CSV files"""
    matches = {}
    
    # Look for last10 files
    last10_files = list(report_folder.glob("last10_*_team.csv"))
    for csv_file in last10_files:
        team_type = csv_file.stem.replace("last10_", "").replace("_team", "")
        team_matches = load_matches_from_csv(csv_file)
        if team_matches:
            matches[f"last10_{team_type}"] = team_matches
    
    # Look for H2H files (if they exist)
    h2h_files = list(report_folder.glob("h2h_*_team.csv"))
    for csv_file in h2h_files:
        team_type = csv_file.stem.replace("h2h_", "").replace("_team", "")
        team_matches = load_matches_from_csv(csv_file)
        if team_matches:
            matches[f"h2h_{team_type}"] = team_matches
    
    return matches

def process_report_folder(fetcher: WNBAStatsPlayerFetcher, report_folder: Path) -> Dict[str, List]:
    """Process a single report folder and fetch player stats for all matches"""
    print(f"\nProcessing report folder: {report_folder}")
    
    # Load matches from the folder
    all_matches = load_matches_from_report_folder(report_folder)
    
    if not all_matches:
        print(f"No matches found in {report_folder}")
        return {}
    
    # Combine all matches
    combined_matches = []
    for match_type, matches in all_matches.items():
        print(f"  {match_type}: {len(matches)} matches")
        combined_matches.extend(matches)
    
    # Remove duplicates based on date, home_team, away_team
    unique_matches = []
    seen = set()
    for match in combined_matches:
        key = (match.date, match.home_team, match.away_team)
        if key not in seen:
            seen.add(key)
            unique_matches.append(match)
    
    print(f"  Total unique matches: {len(unique_matches)}")
    
    # Process matches
    results = fetcher.process_matches(unique_matches)
    
    # Save results summary
    summary = {
        'report_folder': str(report_folder),
        'total_matches': len(unique_matches),
        'matches_with_stats': len(results),
        'game_ids_found': fetcher.stats['game_ids_found'],
        'game_ids_not_found': fetcher.stats['game_ids_not_found'],
        'successful_fetches': fetcher.stats['successful_fetches'],
        'errors': fetcher.stats['errors']
    }
    
    # Save summary to report folder
    summary_path = report_folder / "player_stats_wnba_api_summary.json"
    with open(summary_path, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    
    return results

def main():
    parser = argparse.ArgumentParser(description='Fetch player statistics using WNBA Stats API')
    parser.add_argument('--reports-dir', default='reports/upcoming', 
                       help='Directory containing report folders')
    parser.add_argument('--output-dir', default='data/players_wnba_stats',
                       help='Output directory for player stats CSV files')
    parser.add_argument('--match-folder', help='Process specific match folder only')
    parser.add_argument('--test-mode', action='store_true', 
                       help='Test mode with sample data')
    
    args = parser.parse_args()
    
    print("🏀 WNBA Stats API Player Fetcher")
    print("="*60)
    print(f"Reports directory: {args.reports_dir}")
    print(f"Output directory: {args.output_dir}")
    
    # Initialize fetcher
    fetcher = WNBAStatsPlayerFetcher(args.output_dir)
    
    if args.test_mode:
        print("\n🧪 Running in test mode...")
        # Create sample matches for testing
        test_matches = [
            GameMatch(
                date="2025-07-15",
                home_team="Los Angeles Sparks",
                away_team="Washington Mystics",
                home_score=99,
                away_score=80
            ),
            GameMatch(
                date="2025-07-22",
                home_team="Washington Mystics",
                away_team="Los Angeles Sparks",
                home_score=86,
                away_score=93
            )
        ]
        
        print(f"Testing with {len(test_matches)} sample matches...")
        results = fetcher.process_matches(test_matches)
        print(f"Test results: {len(results)} matches processed")
        
    else:
        reports_dir = Path(args.reports_dir)
        if not reports_dir.exists():
            print(f"❌ Reports directory not found: {reports_dir}")
            return 1
        
        if args.match_folder:
            # Process specific match folder
            match_folder = reports_dir / args.match_folder
            if not match_folder.exists():
                print(f"❌ Match folder not found: {match_folder}")
                return 1
            
            process_report_folder(fetcher, match_folder)
        else:
            # Process all report folders
            report_folders = [f for f in reports_dir.iterdir() if f.is_dir() and not f.name.startswith('_')]
            
            if not report_folders:
                print(f"❌ No report folders found in {reports_dir}")
                return 1
            
            print(f"\n📁 Found {len(report_folders)} report folders")
            
            for folder in report_folders:
                process_report_folder(fetcher, folder)
    
    # Print statistics
    fetcher.print_statistics()
    
    # Save issues
    fetcher.save_issues()
    
    print("\n✅ Player stats fetching complete!")
    print(f"📊 Check results in: {args.output_dir}")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
