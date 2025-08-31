#!/usr/bin/env python3
"""
Complete WNBA Analysis Runner

This script runs all necessary components to generate complete match analysis:
1. Generate upcoming match reports
2. Fetch player statistics from Sportradar API
3. Create comprehensive analysis
"""

import argparse
import subprocess
import sys
from pathlib import Path
import time
import json

def run_command(cmd, description):
    """Run a command and handle errors"""
    print(f"\n{'='*60}")
    print(f"🔄 {description}")
    print(f"Command: {cmd}")
    print(f"{'='*60}")
    
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        print("✅ Success!")
        if result.stdout:
            print("Output:")
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error running command: {e}")
        print(f"Error output: {e.stderr}")
        return False

def check_dependencies():
    """Check if all required files exist"""
    print("🔍 Checking dependencies...")
    
    required_files = [
        "tools/generate_upcoming_reports.py",
        "src/sportradar_player_stats_fetcher.py",
        "tools/fetch_player_stats_for_matches.py",
        "data/clean/matches_clean.csv",
        "data/clean/dataforbet_players.parquet"
    ]
    
    missing_files = []
    for file_path in required_files:
        if not Path(file_path).exists():
            missing_files.append(file_path)
    
    if missing_files:
        print("❌ Missing required files:")
        for file_path in missing_files:
            print(f"  - {file_path}")
        return False
    
    print("✅ All required files found")
    return True

def create_output_directories():
    """Create necessary output directories"""
    print("📁 Creating output directories...")
    
    directories = [
        "reports/upcoming",
        "data/cache/sportradar/games",
        "data/cache/sportradar/schedules",
        "data/players"
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
        print(f"  ✅ Created: {directory}")

def generate_upcoming_reports(sportradar_key=None):
    """Generate upcoming match reports"""
    print("\n📊 Generating upcoming match reports...")
    
    cmd = "python tools/generate_upcoming_reports.py --out-dir reports/upcoming --force-regenerate"
    
    if sportradar_key:
        cmd += f" --sportradar-key {sportradar_key}"
    
    return run_command(cmd, "Generating upcoming match reports")

def fetch_player_stats(sportradar_key):
    """Fetch player statistics for all matches"""
    print("\n🏀 Fetching player statistics...")
    
    cmd = f"python tools/fetch_player_stats_for_matches.py --api-key {sportradar_key} --reports-dir reports/upcoming --base-delay 1000 --batch-size 1"
    
    return run_command(cmd, "Fetching player statistics from Sportradar API")

def create_summary_report():
    """Create a summary report of all generated data"""
    print("\n📋 Creating summary report...")
    
    upcoming_dir = Path("reports/upcoming")
    if not upcoming_dir.exists():
        print("❌ No upcoming reports directory found")
        return False
    
    # Count report folders
    report_folders = [f for f in upcoming_dir.iterdir() if f.is_dir()]
    
    summary = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_matches": len(report_folders),
        "matches": []
    }
    
    for folder in report_folders:
        match_info = {
            "folder": folder.name,
            "files": []
        }
        
        # List all files in the folder
        for file_path in folder.iterdir():
            if file_path.is_file():
                file_info = {
                    "name": file_path.name,
                    "size": file_path.stat().st_size,
                    "type": file_path.suffix
                }
                match_info["files"].append(file_info)
        
        summary["matches"].append(match_info)
    
    # Save summary
    summary_path = Path("reports/analysis_summary.json")
    with open(summary_path, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    
    print(f"✅ Summary report saved to: {summary_path}")
    print(f"📊 Total matches analyzed: {len(report_folders)}")
    
    return True

def print_usage_instructions():
    """Print usage instructions"""
    print("\n" + "="*60)
    print("🎯 USAGE INSTRUCTIONS")
    print("="*60)
    print("\nTo view the generated reports:")
    print("1. Navigate to: reports/upcoming/")
    print("2. Each match has its own folder with:")
    print("   - h2h_report.md (H2H analysis)")
    print("   - last10_*_team.csv (recent matches)")
    print("   - players_*.csv (player statistics)")
    print("   - summary.json (match summary)")
    print("\nExample:")
    print("  cd reports/upcoming")
    print("  ls")
    print("  cat Los_Angeles_Sparks_vs_Washington_Mystics_2025-09-01/h2h_report.md")
    print("\nTo run with different options:")
    print("  python tools/run_complete_analysis.py --api-key YOUR_KEY --skip-player-stats")
    print("  python tools/run_complete_analysis.py --api-key YOUR_KEY --base-delay 2000")

def main():
    parser = argparse.ArgumentParser(description='Complete WNBA Analysis Runner')
    parser.add_argument('--api-key', help='Sportradar API key (optional)')
    parser.add_argument('--skip-player-stats', action='store_true', help='Skip player statistics fetching')
    parser.add_argument('--base-delay', type=int, default=1000, help='Base delay for API requests in ms')
    parser.add_argument('--batch-size', type=int, default=1, help='Batch size for parallel requests')
    
    args = parser.parse_args()
    
    print("🏀 WNBA Complete Analysis Runner")
    print("="*60)
    print(f"Sportradar API: {'✅ Enabled' if args.api_key else '❌ Disabled'}")
    print(f"Player Stats: {'❌ Skipped' if args.skip_player_stats else '✅ Enabled'}")
    print(f"Base Delay: {args.base_delay}ms")
    print(f"Batch Size: {args.batch_size}")
    
    # Check dependencies
    if not check_dependencies():
        print("\n❌ Dependencies check failed. Please ensure all required files exist.")
        return 1
    
    # Create output directories
    create_output_directories()
    
    # Step 1: Generate upcoming reports
    if not generate_upcoming_reports(args.api_key):
        print("\n❌ Failed to generate upcoming reports")
        return 1
    
    # Step 2: Fetch player statistics (if enabled and API key provided)
    if not args.skip_player_stats and args.api_key:
        if not fetch_player_stats(args.api_key):
            print("\n⚠️ Failed to fetch player statistics, but continuing...")
    elif args.skip_player_stats:
        print("\n⏭️ Skipping player statistics as requested")
    elif not args.api_key:
        print("\n⏭️ Skipping player statistics (no API key provided)")
    
    # Step 3: Create summary report
    if not create_summary_report():
        print("\n⚠️ Failed to create summary report")
    
    # Print usage instructions
    print_usage_instructions()
    
    print("\n🎉 Analysis complete!")
    return 0

if __name__ == "__main__":
    sys.exit(main())
