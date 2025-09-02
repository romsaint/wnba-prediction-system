#!/usr/bin/env python3
"""
Complete WNBA System - Main Runner
Runs the entire pipeline from data creation to predictions
"""

import subprocess
import sys
from pathlib import Path
import time
from datetime import datetime

def run_command(command: str, description: str) -> bool:
    """Run a command and return success status"""
    print(f"\n[START] {description}")
    print("=" * 60)
    print(f"Command: {command}")
    
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print("[SUCCESS] Command completed successfully")
        if result.stdout:
            print("Output:")
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] Command failed with exit code {e.returncode}")
        if e.stderr:
            print("Error output:")
            print(e.stderr)
        return False
    except Exception as e:
        print(f"[ERROR] Unexpected error: {e}")
        return False

def check_file_exists(file_path: str, description: str) -> bool:
    """Check if a file exists and show its size"""
    path = Path(file_path)
    if path.exists():
        size_mb = path.stat().st_size / (1024 * 1024)
        print(f"[INFO] {description}: {path} ({size_mb:.2f} MB)")
        return True
    else:
        print(f"[ERROR] {description}: {path} - NOT FOUND")
        return False

def main():
    """Main execution function"""
    print("[BASKETBALL] Complete WNBA Analysis & Prediction System")
    print("=" * 60)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Step 1: Create real dataset from dataforbet
    print("\n[INFO] STEP 1: Creating Real WNBA Dataset")
    if not run_command("python tools/create_real_wnba_dataset.py", "Creating real dataset from dataforbet"):
        print("[ERROR] Failed to create dataset. Exiting.")
        return False
    
    # Step 2: Fetch player statistics from Sportradar
    print("\n[INFO] STEP 2: Fetching Player Statistics")
    if not run_command("python tools/fetch_player_stats_sportradar.py", "Fetching player stats from Sportradar API"):
        print("[WARNING] Warning: Player stats fetch failed, but continuing...")
    
    # Step 3: Run complete analysis
    print("\n[INFO] STEP 3: Running Complete Analysis")
    if not run_command("python tools/create_complete_wnba_analysis.py", "Running complete WNBA analysis"):
        print("[ERROR] Failed to run analysis. Exiting.")
        return False
    
    # Step 4: Create match predictions
    print("\n[INFO] STEP 4: Creating Match Predictions")
    if not run_command("python tools/create_match_predictions.py", "Creating match predictions"):
        print("[ERROR] Failed to create predictions. Exiting.")
        return False
    
    # Step 5: Create upcoming match reports
    print("\n[INFO] STEP 5: Creating Upcoming Match Reports")
    if not run_command("python tools/create_upcoming_match_reports.py", "Creating upcoming match reports"):
        print("[ERROR] Failed to create match reports. Exiting.")
        return False
    
    # Step 6: Verify all outputs
    print("\n[INFO] STEP 6: Verifying Outputs")
    print("=" * 60)
    
    # Check key files
    files_to_check = [
        ("data/parquet/matches/wnba_real_matches.parquet", "Real matches dataset"),
        ("data/player_stats/wnba_player_stats.parquet", "Player statistics"),
        ("data/analysis/h2h_analysis.parquet", "H2H analysis"),
        ("data/analysis/last10_analysis.parquet", "Last 10 analysis"),
        ("data/analysis/player_analysis.parquet", "Player analysis"),
        ("data/analysis/team_analysis.parquet", "Team analysis"),
        ("data/predictions/wnba_match_predictions.parquet", "Match predictions"),
        ("data/analysis/analysis_summary.md", "Analysis summary"),
        ("data/predictions/predictions_summary.md", "Predictions summary"),
        ("reports/upcoming", "Upcoming match reports")
    ]
    
    all_files_exist = True
    for file_path, description in files_to_check:
        if not check_file_exists(file_path, description):
            all_files_exist = False
    
    # Step 6: Show final summary
    print("\n[SUCCESS] FINAL SUMMARY")
    print("=" * 60)
    
    if all_files_exist:
        print("[SUCCESS] All components created successfully!")
        print("\n[INFO] System Components:")
        print("  [BASKETBALL] Real WNBA dataset from dataforbet")
        print("  [PLAYERS] Player statistics from Sportradar API")
        print("  [H2H] H2H analysis for all team pairs")
        print("  [LAST10] Last 10 games analysis")
        print("  [PERFORMANCE] Player performance analysis")
        print("  [TEAM] Team performance analysis")
        print("  [PREDICTIONS] Match predictions for upcoming games")
        print("  [REPORTS] Upcoming match reports with all_stat files")
        
        print("\n[INFO] Output Locations:")
        print("  [DATA] Data: data/parquet/matches/")
        print("  [PLAYERS] Players: data/player_stats/")
        print("  [ANALYSIS] Analysis: data/analysis/")
        print("  [PREDICTIONS] Predictions: data/predictions/")
        print("  [REPORTS] Match Reports: reports/upcoming/")
        
        print("\n[INFO] Next Steps:")
        print("  1. Review predictions in data/predictions/predictions_summary.md")
        print("  2. Analyze team performance in data/analysis/")
        print("  3. Use H2H data for betting analysis")
        print("  4. Monitor player statistics trends")
        print("  5. Check match reports in reports/upcoming/ for detailed analysis")
        
        return True
    else:
        print("[ERROR] Some components failed to create. Check the output above.")
        return False

if __name__ == "__main__":
    start_time = time.time()
    
    success = main()
    
    end_time = time.time()
    duration = end_time - start_time
    
    print(f"\n[TIME] Total execution time: {duration:.1f} seconds")
    
    if success:
        print("\n[SUCCESS] WNBA System completed successfully!")
        sys.exit(0)
    else:
        print("\n[ERROR] WNBA System failed. Check the errors above.")
        sys.exit(1)
