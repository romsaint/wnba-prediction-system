#!/usr/bin/env python3
"""
Fetch Player Stats for Matches

Tool to fetch player statistics from Sportradar API for matches
from last10 and H2H analysis.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import List, Dict, Optional
import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from sportradar_player_stats_fetcher import SportradarPlayerStatsFetcher, GameMatch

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

def process_report_folder(fetcher: SportradarPlayerStatsFetcher, report_folder: Path) -> Dict[str, List]:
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
        'cache_hits': fetcher.stats['cache_hits'],
        'rate_limit_hits': fetcher.stats['rate_limit_hits'],
        'errors': fetcher.stats['errors']
    }
    
    # Save summary to report folder
    summary_path = report_folder / "player_stats_summary.json"
    with open(summary_path, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    
    return results

def main():
    parser = argparse.ArgumentParser(description='Fetch player statistics for matches from report folders')
    parser.add_argument('--api-key', required=True, help='Sportradar API key')
    parser.add_argument('--reports-dir', default='reports/upcoming', help='Directory containing report folders')
    parser.add_argument('--base-delay', type=int, default=500, help='Base delay between API requests in ms')
    parser.add_argument('--batch-size', type=int, default=2, help='Batch size for parallel requests')
    parser.add_argument('--max-retries', type=int, default=5, help='Maximum retries for failed requests')
    parser.add_argument('--specific-match', help='Process only specific match folder (e.g., "Los_Angeles_Sparks_vs_Washington_Mystics_2025-09-01")')
    
    args = parser.parse_args()
    
    # Initialize fetcher
    fetcher = SportradarPlayerStatsFetcher(
        api_key=args.api_key,
        base_delay=args.base_delay,
        batch_size=args.batch_size,
        max_retries=args.max_retries
    )
    
    reports_dir = Path(args.reports_dir)
    if not reports_dir.exists():
        print(f"Reports directory not found: {reports_dir}")
        return
    
    # Process specific match or all matches
    if args.specific_match:
        match_folder = reports_dir / args.specific_match
        if not match_folder.exists():
            print(f"Specific match folder not found: {match_folder}")
            return
        
        print(f"Processing specific match: {args.specific_match}")
        process_report_folder(fetcher, match_folder)
    else:
        # Process all report folders
        report_folders = [f for f in reports_dir.iterdir() if f.is_dir()]
        
        if not report_folders:
            print(f"No report folders found in {reports_dir}")
            return
        
        print(f"Found {len(report_folders)} report folders to process")
        
        total_results = {}
        for folder in report_folders:
            try:
                results = process_report_folder(fetcher, folder)
                total_results[folder.name] = results
            except Exception as e:
                print(f"Error processing {folder}: {e}")
                continue
    
    # Save overall issues
    fetcher.save_issues("player_stats_issues.json")
    
    # Print final statistics
    fetcher.print_statistics()
    
    print(f"\nPlayer stats CSV files saved to: {fetcher.players_dir}")
    print(f"Issues saved to: player_stats_issues.json")

if __name__ == "__main__":
    main()
