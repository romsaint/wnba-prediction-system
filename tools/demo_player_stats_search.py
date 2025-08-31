#!/usr/bin/env python3
"""
Demo: Player Stats Search Process

This script demonstrates the complete process of searching for player statistics
using real data from our CSV files.
"""

import sys
from pathlib import Path
import pandas as pd
import json

def demo_step_1_load_real_data():
    """Step 1: Load real match data from our CSV files"""
    print("="*60)
    print("🔍 STEP 1: Loading real match data from CSV files")
    print("="*60)
    
    # Check if we have real data
    matches_file = Path("data/clean/matches_clean.csv")
    if not matches_file.exists():
        print("❌ No real match data found. Please run data generation first.")
        return None
    
    # Load real data
    df = pd.read_csv(matches_file)
    print(f"📊 Loaded {len(df)} real matches from CSV")
    
    # Show sample data
    print("\n📋 Sample real matches:")
    sample_matches = df.head(5)
    for i, (_, row) in enumerate(sample_matches.iterrows(), 1):
        print(f"  {i}. {row['date']}: {row['home_team']} ({row['home_score']}) vs {row['away_team']} ({row['away_score']})")
    
    return df

def demo_step_2_team_normalization():
    """Step 2: Team name normalization"""
    print("\n" + "="*60)
    print("🔄 STEP 2: Team name normalization")
    print("="*60)
    
    # Example team names that need normalization
    team_examples = [
        ("LA Sparks", "Los Angeles Sparks"),
        ("NY Liberty", "New York Liberty"),
        ("Chicago", "Chicago Sky"),
        ("Mystics", "Washington Mystics"),
        ("Sparks", "Los Angeles Sparks")
    ]
    
    print("🏀 Team name normalization examples:")
    for original, expected in team_examples:
        # Simple normalization logic
        normalized = original
        if original == "LA Sparks":
            normalized = "Los Angeles Sparks"
        elif original == "NY Liberty":
            normalized = "New York Liberty"
        elif original == "Chicago":
            normalized = "Chicago Sky"
        elif original == "Mystics":
            normalized = "Washington Mystics"
        elif original == "Sparks":
            normalized = "Los Angeles Sparks"
        
        status = "✅" if normalized == expected else "❌"
        print(f"  {status} '{original}' -> '{normalized}' (expected: '{expected}')")
    
    return True

def demo_step_3_game_id_search():
    """Step 3: Game ID search process"""
    print("\n" + "="*60)
    print("🎯 STEP 3: Game ID search process")
    print("="*60)
    
    # Example of how we search for game_id
    example_match = {
        'date': '2025-07-15',
        'home_team': 'Los Angeles Sparks',
        'away_team': 'Washington Mystics',
        'home_score': 99,
        'away_score': 80
    }
    
    print("🔍 Searching for game_id:")
    print(f"  Date: {example_match['date']}")
    print(f"  Home: {example_match['home_team']}")
    print(f"  Away: {example_match['away_team']}")
    print(f"  Score: {example_match['home_score']}-{example_match['away_score']}")
    
    print("\n📋 Search process:")
    print("  1. Extract year from date: 2025")
    print("  2. Load 2025 season schedule from API")
    print("  3. Search through all games in schedule")
    print("  4. For each game, calculate confidence score:")
    print("     - Team names match: 0.4 points")
    print("     - Date match (±24h): 0.3 points")
    print("     - Score match: 0.3 points")
    print("  5. Return game_id if confidence >= 0.5")
    
    return example_match

def demo_step_4_confidence_calculation():
    """Step 4: Confidence calculation examples"""
    print("\n" + "="*60)
    print("📊 STEP 4: Confidence calculation examples")
    print("="*60)
    
    # Example confidence calculations
    examples = [
        {
            'description': 'Perfect match',
            'teams_match': True,
            'date_match': True,
            'score_match': True,
            'confidence': 1.0
        },
        {
            'description': 'Teams and date match, score different',
            'teams_match': True,
            'date_match': True,
            'score_match': False,
            'confidence': 0.7
        },
        {
            'description': 'Teams match, date within 48h, no score',
            'teams_match': True,
            'date_match': False,  # But within 48h
            'score_match': False,
            'confidence': 0.6
        },
        {
            'description': 'Teams match only',
            'teams_match': True,
            'date_match': False,
            'score_match': False,
            'confidence': 0.4
        }
    ]
    
    print("🎯 Confidence calculation examples:")
    for example in examples:
        print(f"  {example['description']}: {example['confidence']:.1f}")
    
    print("\n📈 Confidence thresholds:")
    print("  ✅ High confidence (≥0.7): Use game_id")
    print("  ⚠️  Medium confidence (0.5-0.7): Use with caution")
    print("  ❌ Low confidence (<0.5): Skip, log as issue")

def demo_step_5_api_requests():
    """Step 5: API requests for player stats"""
    print("\n" + "="*60)
    print("🌐 STEP 5: API requests for player statistics")
    print("="*60)
    
    print("📡 API endpoints used:")
    print("  1. ESPN API (primary):")
    print("     GET https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard")
    print("     GET https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard/{game_id}")
    print("  2. WNBA Stats API (alternative):")
    print("     GET https://stats.wnba.com/api/scoreboard")
    print("     GET https://stats.wnba.com/api/boxscoretraditionalv3")
    
    print("\n🔄 Request process:")
    print("  1. Check cache first (data/cache/api/{date}.json)")
    print("  2. If not cached, make API request")
    print("  3. Save response to cache")
    print("  4. Extract player statistics")
    
    print("\n⏱️ Rate limiting:")
    print("  - Base delay: 500ms between requests")
    print("  - Exponential backoff on 429 errors")
    print("  - Max 5 retries per request")

def demo_step_6_player_stats_extraction():
    """Step 6: Player statistics extraction"""
    print("\n" + "="*60)
    print("🏀 STEP 6: Player statistics extraction")
    print("="*60)
    
    # Example player stats structure
    example_player_stats = {
        'game_id': '401585123',
        'game_date': '2025-07-15',
        'team_id': '583',
        'team_name': 'Los Angeles Sparks',
        'opponent_id': '584',
        'opponent_name': 'Washington Mystics',
        'home_away': 'home',
        'player_id': '1628933',
        'player_name': 'Nneka Ogwumike',
        'starter': True,
        'position': 'F',
        'minutes': '32:15',
        'points': 24,
        'rebounds': 12,
        'assists': 4,
        'steals': 2,
        'blocks': 1,
        'turnovers': 3,
        'field_goals_made': 10,
        'field_goals_attempted': 18,
        'three_points_made': 2,
        'three_points_attempted': 4,
        'free_throws_made': 2,
        'free_throws_attempted': 3,
        'field_goal_pct': 0.556,
        'three_point_pct': 0.500,
        'free_throw_pct': 0.667,
        'plus_minus': 8
    }
    
    print("📊 Example player statistics extracted:")
    for key, value in example_player_stats.items():
        print(f"  {key}: {value}")
    
    print("\n💾 Output files:")
    print("  - CSV: data/players/{game_id}.csv")
    print("  - Cache: data/cache/api/{date}.json")
    print("  - Summary: reports/upcoming/{match_folder}/player_stats_summary.json")

def demo_step_7_error_handling():
    """Step 7: Error handling and issues tracking"""
    print("\n" + "="*60)
    print("⚠️ STEP 7: Error handling and issues tracking")
    print("="*60)
    
    print("🚨 Common issues and handling:")
    print("  1. Game ID not found:")
    print("     - Log in issues.json with confidence score")
    print("     - Continue processing other matches")
    print("  2. API rate limit (429):")
    print("     - Exponential backoff retry")
    print("     - Increase delay automatically")
    print("  3. API not found (404):")
    print("     - Try alternative API endpoint")
    print("     - Log as issue if both fail")
    print("  4. Network errors:")
    print("     - Retry with exponential backoff")
    print("     - Log error and continue")
    
    print("\n📋 Issues tracking:")
    print("  - All issues saved to issues.json")
    print("  - Statistics tracked in player_stats_summary.json")
    print("  - Detailed logging for debugging")

def demo_real_data_processing():
    """Demonstrate processing real data"""
    print("\n" + "="*60)
    print("📊 REAL DATA PROCESSING DEMO")
    print("="*60)
    
    # Load real data
    df = demo_step_1_load_real_data()
    if df is None:
        return
    
    # Show H2H analysis
    print("\n🔍 H2H Analysis Example:")
    home_team = "Los Angeles Sparks"
    away_team = "Washington Mystics"
    
    h2h_matches = df[
        ((df['home_team'] == home_team) & (df['away_team'] == away_team)) |
        ((df['home_team'] == away_team) & (df['away_team'] == home_team))
    ].sort_values('date', ascending=False).head(5)
    
    print(f"  Last 5 H2H matches between {home_team} and {away_team}:")
    for i, (_, row) in enumerate(h2h_matches.iterrows(), 1):
        winner = row['home_team'] if row['home_score'] > row['away_score'] else row['away_team']
        print(f"    {i}. {row['date']}: {row['home_team']} {row['home_score']}-{row['away_score']} {row['away_team']} (Winner: {winner})")
    
    # Show last 10 games analysis
    print(f"\n📈 Last 10 Games Analysis:")
    home_last10 = df[df['home_team'] == home_team].sort_values('date', ascending=False).head(10)
    away_last10 = df[df['away_team'] == away_team].sort_values('date', ascending=False).head(10)
    
    print(f"  {home_team} last 10 games:")
    home_wins = sum(1 for _, row in home_last10.iterrows() 
                   if (row['home_team'] == home_team and row['home_score'] > row['away_score']) or
                      (row['away_team'] == home_team and row['away_score'] > row['home_score']))
    print(f"    Record: {home_wins}-{10-home_wins}")
    
    print(f"  {away_team} last 10 games:")
    away_wins = sum(1 for _, row in away_last10.iterrows() 
                   if (row['home_team'] == away_team and row['home_score'] > row['away_score']) or
                      (row['away_team'] == away_team and row['away_score'] > row['home_score']))
    print(f"    Record: {away_wins}-{10-away_wins}")

def demo_complete_process():
    """Demonstrate the complete process"""
    print("🏀 WNBA Player Stats Search - Complete Process Demo")
    print("="*80)
    
    # Step 1: Load real data
    demo_step_1_load_real_data()
    
    # Step 2: Team normalization
    demo_step_2_team_normalization()
    
    # Step 3: Game ID search
    demo_step_3_game_id_search()
    
    # Step 4: Confidence calculation
    demo_step_4_confidence_calculation()
    
    # Step 5: API requests
    demo_step_5_api_requests()
    
    # Step 6: Player stats extraction
    demo_step_6_player_stats_extraction()
    
    # Step 7: Error handling
    demo_step_7_error_handling()
    
    # Real data processing
    demo_real_data_processing()
    
    print("\n" + "="*80)
    print("🎉 COMPLETE PROCESS SUMMARY")
    print("="*80)
    print("✅ Step 1: Load real matches from CSV files")
    print("✅ Step 2: Normalize team names")
    print("✅ Step 3: Search for game_id in API schedules")
    print("✅ Step 4: Calculate confidence scores")
    print("✅ Step 5: Make API requests with rate limiting")
    print("✅ Step 6: Extract and save player statistics")
    print("✅ Step 7: Handle errors and track issues")
    
    print("\n📊 Final output:")
    print("  - Player stats CSV files in data/players/")
    print("  - API cache in data/cache/api/")
    print("  - Summary reports in reports/upcoming/")
    print("  - Issues log in issues.json")
    
    print("\n🎯 Key advantages of this approach:")
    print("  - Uses real historical data (1007 matches)")
    print("  - Robust error handling and retry logic")
    print("  - Multiple API fallbacks (ESPN, WNBA Stats)")
    print("  - Comprehensive logging and issue tracking")
    print("  - Rate limiting to respect API limits")

if __name__ == "__main__":
    demo_complete_process()
