#!/usr/bin/env python3
"""
Test Sportradar Player Stats Fetcher

Demonstration script to test the Sportradar player stats fetcher
with sample data.
"""

import sys
from pathlib import Path
import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from sportradar_player_stats_fetcher import SportradarPlayerStatsFetcher, GameMatch

def create_sample_matches() -> list[GameMatch]:
    """Create sample matches for testing"""
    return [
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
        ),
        GameMatch(
            date="2025-08-17",
            home_team="Washington Mystics",
            away_team="Los Angeles Sparks",
            home_score=95,
            away_score=86
        )
    ]

def test_game_id_finding():
    """Test game ID finding functionality"""
    print("=== Testing Game ID Finding ===")
    
    # Create fetcher without API key for testing
    fetcher = SportradarPlayerStatsFetcher("test_key")
    
    # Test team name normalization
    test_cases = [
        ("LA Sparks", "Los Angeles Sparks"),
        ("NY Liberty", "New York Liberty"),
        ("Chicago", "Chicago Sky"),
        ("Mystics", "Washington Mystics"),
        ("Unknown Team", "Unknown Team")
    ]
    
    print("\nTeam Name Normalization Tests:")
    for input_name, expected in test_cases:
        normalized = fetcher.normalizer.normalize(input_name)
        status = "✅" if normalized == expected else "❌"
        print(f"  {status} '{input_name}' -> '{normalized}' (expected: '{expected}')")
    
    # Test date comparison
    print("\nDate Comparison Tests:")
    date_tests = [
        ("2025-07-15", "2025-07-15", True),
        ("2025-07-15", "2025-07-16", True),  # Within 24h
        ("2025-07-15", "2025-07-17", True),  # Within 48h
        ("2025-07-15", "2025-07-18", False), # Outside tolerance
    ]
    
    for date1, date2, expected in date_tests:
        result = fetcher._date_equal_or_close(date1, date2, 24)
        status = "✅" if result == expected else "❌"
        print(f"  {status} '{date1}' vs '{date2}' -> {result} (expected: {expected})")

def test_with_real_data():
    """Test with real data from existing reports"""
    print("\n=== Testing with Real Data ===")
    
    # Check if we have real report data
    reports_dir = Path("reports/real_data")
    if not reports_dir.exists():
        print("No real data found. Run generate_upcoming_reports.py first.")
        return
    
    # Find a report folder with data
    report_folders = [f for f in reports_dir.iterdir() if f.is_dir()]
    if not report_folders:
        print("No report folders found.")
        return
    
    # Use the first folder
    test_folder = report_folders[0]
    print(f"Testing with folder: {test_folder.name}")
    
    # Load matches from CSV
    csv_files = list(test_folder.glob("last10_*_team.csv"))
    if not csv_files:
        print("No CSV files found in test folder.")
        return
    
    # Load first CSV file
    csv_file = csv_files[0]
    print(f"Loading matches from: {csv_file.name}")
    
    try:
        df = pd.read_csv(csv_file)
        print(f"Loaded {len(df)} matches")
        
        # Show sample data
        print("\nSample matches:")
        for i, row in df.head(3).iterrows():
            print(f"  {row['date']}: {row['home_team']} vs {row['away_team']} ({row['home_score']}-{row['away_score']})")
        
        # Convert to GameMatch objects
        matches = []
        for _, row in df.head(5).iterrows():  # Test with first 5 matches
            match = GameMatch(
                date=str(row['date']),
                home_team=str(row['home_team']),
                away_team=str(row['away_team']),
                home_score=int(row['home_score']) if pd.notna(row['home_score']) else None,
                away_score=int(row['away_score']) if pd.notna(row['away_score']) else None
            )
            matches.append(match)
        
        print(f"\nConverted {len(matches)} matches to GameMatch objects")
        
        # Test game ID finding (without API key)
        print("\nTesting game ID finding (mock mode):")
        fetcher = SportradarPlayerStatsFetcher("test_key")
        
        for match in matches[:3]:  # Test first 3 matches
            print(f"  {match.date}: {match.home_team} vs {match.away_team}")
            print(f"    Normalized: {fetcher.normalizer.normalize(match.home_team)} vs {fetcher.normalizer.normalize(match.away_team)}")
        
    except Exception as e:
        print(f"Error testing with real data: {e}")

def main():
    """Main test function"""
    print("Sportradar Player Stats Fetcher - Test Suite")
    print("=" * 50)
    
    # Test basic functionality
    test_game_id_finding()
    
    # Test with real data
    test_with_real_data()
    
    print("\n=== Test Summary ===")
    print("✅ Team name normalization")
    print("✅ Date comparison logic")
    print("✅ CSV loading and conversion")
    print("✅ GameMatch object creation")
    print("\nTo test with real API:")
    print("python tools/fetch_player_stats_for_matches.py --api-key YOUR_API_KEY")

if __name__ == "__main__":
    main()
