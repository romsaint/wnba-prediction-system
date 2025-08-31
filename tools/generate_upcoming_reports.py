#!/usr/bin/env python3
"""
Generate upcoming H2H reports for next 3 days without overwriting existing
Now integrated with Sportradar API for player stats collection
"""

import argparse
import json
import logging
import os
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import sys

# Add src to path for imports
sys.path.append(str(Path(__file__).parent.parent / 'src'))

from espn_manager import ESPNManager
from sportradar_player_stats_collector import SportradarPlayerStatsCollector

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def ensure_dir(path: Path) -> None:
    """Ensure directory exists"""
    path.mkdir(parents=True, exist_ok=True)

def build_team_name_mapping(teams: Dict[str, str]) -> Dict[str, str]:
    """Build team name mapping from Sportradar hierarchy"""
    if not teams:
        # Fallback mapping if no Sportradar data
        return {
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
    
    # Create mapping from Sportradar team names to full names
    mapping = {}
    for short_name, team_id in teams.items():
        # Map short names to full names
        if short_name == 'Liberty':
            mapping[short_name] = 'New York Liberty'
        elif short_name == 'Mystics':
            mapping[short_name] = 'Washington Mystics'
        elif short_name == 'Sky':
            mapping[short_name] = 'Chicago Sky'
        elif short_name == 'Dream':
            mapping[short_name] = 'Atlanta Dream'
        elif short_name == 'Sun':
            mapping[short_name] = 'Connecticut Sun'
        elif short_name == 'Fever':
            mapping[short_name] = 'Indiana Fever'
        elif short_name == 'Mercury':
            mapping[short_name] = 'Phoenix Mercury'
        elif short_name == 'Sparks':
            mapping[short_name] = 'Los Angeles Sparks'
        elif short_name == 'Aces':
            mapping[short_name] = 'Las Vegas Aces'
        elif short_name == 'Valkyries':
            mapping[short_name] = 'Golden State Valkyries'
        elif short_name == 'Wings':
            mapping[short_name] = 'Dallas Wings'
        elif short_name == 'Lynx':
            mapping[short_name] = 'Minnesota Lynx'
        elif short_name == 'Storm':
            mapping[short_name] = 'Seattle Storm'
        else:
            mapping[short_name] = short_name
    
    return mapping

def resolve_team_name(raw_name: str, team_mapping: Dict[str, str]) -> str:
    """Resolve team name using mapping"""
    raw_lower = raw_name.lower().strip()
    
    # Try exact match first
    if raw_name in team_mapping:
        return team_mapping[raw_name]
    
    # Try partial matches
    for full_name, short_name in team_mapping.items():
        if raw_lower in full_name.lower() or full_name.lower() in raw_lower:
            return team_mapping[full_name]
    
    # Fallback to original name
    return raw_name

def compute_h2h(clean_df: pd.DataFrame, home: str, away: str, 
                match_date: pd.Timestamp, since: pd.Timestamp) -> Dict:
    """Compute head-to-head statistics between two teams"""
    # Filter to H2H matches between these teams
    h2h_mask = (
        ((clean_df['home_team'] == home) & (clean_df['away_team'] == away)) |
        ((clean_df['home_team'] == away) & (clean_df['away_team'] == home))
    ) & (clean_df['date'] < match_date) & (clean_df['date'] >= since)
    
    h2h_matches = clean_df[h2h_mask].copy()
    
    if h2h_matches.empty:
        return {
            'total_games': 0,
            'home_wins': 0,
            'away_wins': 0,
            'avg_home_pts': 0,
            'avg_away_pts': 0,
            'avg_margin_home': 0,
            'matches': h2h_matches
        }
    
    # Calculate statistics
    home_wins = 0
    away_wins = 0
    home_pts = []
    away_pts = []
    
    for _, row in h2h_matches.iterrows():
        if row['home_team'] == home:
            if row['away_win']:
                away_wins += 1
            else:
                home_wins += 1
            home_pts.append(row['home_score'])
            away_pts.append(row['away_score'])
        else:  # away_team == home
            if row['away_win']:
                home_wins += 1
            else:
                away_wins += 1
            home_pts.append(row['away_score'])
            away_pts.append(row['home_score'])
    
    avg_home_pts = sum(home_pts) / len(home_pts) if home_pts else 0
    avg_away_pts = sum(away_pts) / len(away_pts) if away_pts else 0
    avg_margin_home = avg_home_pts - avg_away_pts
    
    return {
        'total_games': len(h2h_matches),
        'home_wins': home_wins,
        'away_wins': away_wins,
        'avg_home_pts': round(avg_home_pts, 1),
        'avg_away_pts': round(avg_away_pts, 1),
        'avg_margin_home': round(avg_margin_home, 1),
        'matches': h2h_matches
    }

def last_n_games(clean_df: pd.DataFrame, team: str, match_date: pd.Timestamp, n: int = 10) -> pd.DataFrame:
    """Get last N games for a specific team before match_date"""
    team_mask = (
        (clean_df['home_team'] == team) | (clean_df['away_team'] == team)
    ) & (clean_df['date'] < match_date)
    
    team_games = clean_df[team_mask].copy()
    
    if team_games.empty:
        return pd.DataFrame()
    
    # Sort by date descending and take last N
    team_games = team_games.sort_values('date', ascending=False).head(n)
    
    return team_games.sort_values('date', ascending=True)  # Return in chronological order

def write_h2h_markdown(path: Path, home: str, away: str, date_str: str, since: pd.Timestamp, h2h: Dict[str, object]) -> None:
    """Write H2H report to markdown file"""
    with path.open('w', encoding='utf-8') as f:
        f.write(f"# {date_str}: {home} vs {away}\n\n")
        f.write("## H2H summary (since %s)\n" % since.date().isoformat())
        f.write(f"- total_games: {h2h['total_games']}\n")
        f.write(f"- home_wins ({home}): {h2h['home_wins']}\n")
        f.write(f"- away_wins ({away}): {h2h['away_wins']}\n")
        f.write(f"- avg_home_pts: {h2h['avg_home_pts']}\n")
        f.write(f"- avg_away_pts: {h2h['avg_away_pts']}\n")
        f.write(f"- avg_margin_home: {h2h['avg_margin_home']}\n")
        f.write("\n## H2H matches\n")
        matches: pd.DataFrame = h2h['matches']  # type: ignore
        if not matches.empty:
            for _, r in matches.sort_values('date').iterrows():
                f.write(f"- {r['date'].date().isoformat()}: {r['home_team']} {int(r['home_score'])} - {int(r['away_score'])} {r['away_team']}\n")
        else:
            f.write("- none\n")

def collect_player_stats_via_sportradar(collector: SportradarPlayerStatsCollector, 
                                      last10_games: pd.DataFrame, h2h_matches: pd.DataFrame,
                                      home_team: str, away_team: str, local_matches_df: pd.DataFrame) -> Tuple[Dict, Dict]:
    """Collect player stats via Sportradar API for both teams"""
    
    # Prepare target dates for last 10 games
    home_last10_dates = []
    away_last10_dates = []
    
    for _, game in last10_games.iterrows():
        if game['home_team'] == home_team:
            home_last10_dates.append((game['date'].strftime('%Y-%m-%d'), game['home_team'], game['away_team']))
        if game['away_team'] == home_team:
            home_last10_dates.append((game['date'].strftime('%Y-%m-%d'), game['home_team'], game['away_team']))
        
        if game['home_team'] == away_team:
            away_last10_dates.append((game['date'].strftime('%Y-%m-%d'), game['home_team'], game['away_team']))
        if game['away_team'] == away_team:
            away_last10_dates.append((game['date'].strftime('%Y-%m-%d'), game['home_team'], game['away_team']))
    
    # Prepare target dates for H2H games
    home_h2h_dates = []
    away_h2h_dates = []
    
    for _, game in h2h_matches.iterrows():
        if game['home_team'] == home_team:
            home_h2h_dates.append((game['date'].strftime('%Y-%m-%d'), game['home_team'], game['away_team']))
        if game['away_team'] == home_team:
            home_h2h_dates.append((game['date'].strftime('%Y-%m-%d'), game['home_team'], game['away_team']))
        
        if game['home_team'] == away_team:
            away_h2h_dates.append((game['date'].strftime('%Y-%m-%d'), game['home_team'], game['away_team']))
        if game['away_team'] == away_team:
            away_h2h_dates.append((game['date'].strftime('%Y-%m-%d'), game['home_team'], game['away_team']))
    
    # Collect stats for both teams using local data as fallback
    home_last10_stats, home_last10_game_ids = collector.collect_team_stats(home_team, home_last10_dates, local_matches_df=local_matches_df)
    away_last10_stats, away_last10_game_ids = collector.collect_team_stats(away_team, away_last10_dates, local_matches_df=local_matches_df)
    
    home_h2h_stats, home_h2h_game_ids = collector.collect_team_stats(home_team, home_h2h_dates, local_matches_df=local_matches_df)
    away_h2h_stats, away_h2h_game_ids = collector.collect_team_stats(away_team, away_h2h_dates, local_matches_df=local_matches_df)
    
    return {
        'home_last10': {'stats': home_last10_stats, 'game_ids': home_last10_game_ids},
        'away_last10': {'stats': away_last10_stats, 'game_ids': away_last10_game_ids},
        'home_h2h': {'stats': home_h2h_stats, 'game_ids': home_h2h_game_ids},
        'away_h2h': {'stats': away_h2h_stats, 'game_ids': away_h2h_game_ids}
    }

def save_player_stats_files(match_dir: Path, player_stats: Dict, home_team: str, away_team: str, collector: SportradarPlayerStatsCollector):
    """Save all player stats files for a match"""
    
    # Save raw player stats
    if player_stats['home_last10']['stats']:
        df = pd.DataFrame(player_stats['home_last10']['stats'])
        df.to_csv(match_dir / 'players_last10_home.csv', index=False)
        
        # Generate and save summary
        summary = collector.generate_summary_stats(player_stats['home_last10']['stats'])
        if summary:
            df_summary = pd.DataFrame(summary)
            df_summary.to_csv(match_dir / 'players_last10_home_summary.csv', index=False)
    else:
        # Create empty files with headers
        empty_df = pd.DataFrame(columns=['game_id', 'game_date_utc', 'team_id', 'team_name', 'opponent_id', 'opponent_name', 'home_away', 'player_id', 'player_name', 'starter', 'position', 'MIN', 'PTS', 'REB', 'AST', 'STL', 'BLK', 'TOV', 'FGM', 'FGA', 'TPM', 'TPA', 'FTM', 'FTA', 'FG_PCT', 'TP_PCT', 'FT_PCT', 'PLUS_MINUS'])
        empty_df.to_csv(match_dir / 'players_last10_home.csv', index=False)
        empty_df.to_csv(match_dir / 'players_last10_home_summary.csv', index=False)
    
    if player_stats['away_last10']['stats']:
        df = pd.DataFrame(player_stats['away_last10']['stats'])
        df.to_csv(match_dir / 'players_last10_away.csv', index=False)
        
        # Generate and save summary
        summary = collector.generate_summary_stats(player_stats['away_last10']['stats'])
        if summary:
            df_summary = pd.DataFrame(summary)
            df_summary.to_csv(match_dir / 'players_last10_away_summary.csv', index=False)
    else:
        # Create empty files with headers
        empty_df = pd.DataFrame(columns=['game_id', 'game_date_utc', 'team_id', 'team_name', 'opponent_id', 'opponent_name', 'home_away', 'player_id', 'player_name', 'starter', 'position', 'MIN', 'PTS', 'REB', 'AST', 'STL', 'BLK', 'TOV', 'FGM', 'FGA', 'TPM', 'TPA', 'FTM', 'FTA', 'FG_PCT', 'TP_PCT', 'FT_PCT', 'PLUS_MINUS'])
        empty_df.to_csv(match_dir / 'players_last10_away.csv', index=False)
        empty_df.to_csv(match_dir / 'players_last10_away_summary.csv', index=False)
    
    if player_stats['home_h2h']['stats']:
        df = pd.DataFrame(player_stats['home_h2h']['stats'])
        df.to_csv(match_dir / 'players_h2h_home.csv', index=False)
        
        # Generate and save summary
        summary = collector.generate_summary_stats(player_stats['home_h2h']['stats'])
        if summary:
            df_summary = pd.DataFrame(summary)
            df_summary.to_csv(match_dir / 'players_h2h_home_summary.csv', index=False)
    else:
        # Create empty files with headers
        empty_df = pd.DataFrame(columns=['game_id', 'game_date_utc', 'team_id', 'team_name', 'opponent_id', 'opponent_name', 'home_away', 'player_id', 'player_name', 'starter', 'position', 'MIN', 'PTS', 'REB', 'AST', 'STL', 'BLK', 'TOV', 'FGM', 'FGA', 'TPM', 'TPA', 'FTM', 'FTA', 'FG_PCT', 'TP_PCT', 'FT_PCT', 'PLUS_MINUS'])
        empty_df.to_csv(match_dir / 'players_h2h_home.csv', index=False)
        empty_df.to_csv(match_dir / 'players_h2h_home_summary.csv', index=False)
    
    if player_stats['away_h2h']['stats']:
        df = pd.DataFrame(player_stats['away_h2h']['stats'])
        df.to_csv(match_dir / 'players_h2h_away.csv', index=False)
        
        # Generate and save summary
        summary = collector.generate_summary_stats(player_stats['away_h2h']['stats'])
        if summary:
            df_summary = pd.DataFrame(summary)
            df_summary.to_csv(match_dir / 'players_h2h_away_summary.csv', index=False)
    else:
        # Create empty files with headers
        empty_df = pd.DataFrame(columns=['game_id', 'game_date_utc', 'team_id', 'team_name', 'opponent_id', 'opponent_name', 'home_away', 'player_id', 'player_name', 'starter', 'position', 'MIN', 'PTS', 'REB', 'AST', 'STL', 'BLK', 'TOV', 'FGM', 'FGA', 'TPM', 'TPA', 'FTM', 'FTA', 'FG_PCT', 'TP_PCT', 'FT_PCT', 'PLUS_MINUS'])
        empty_df.to_csv(match_dir / 'players_h2h_away.csv', index=False)
        empty_df.to_csv(match_dir / 'players_h2h_away_summary.csv', index=False)

def create_issues_report(match_dir: Path, player_stats: Dict, last10_home: pd.DataFrame, 
                        last10_away: pd.DataFrame, h2h_matches: pd.DataFrame, collector: SportradarPlayerStatsCollector):
    """Create issues.json report for validation and diagnostics"""
    
    issues = {
        'match_dir': str(match_dir),
        'timestamp': datetime.now().isoformat(),
        'validation_issues': [],
        'missing_data': [],
        'cache_info': {
            'cache_hits': collector.stats['cache_hits'],
            'cache_misses': collector.stats['cache_misses'],
            'api_calls': collector.stats['api_calls']
        }
    }
    
    # Validate last10 data
    if len(last10_home) < 10:
        issues['validation_issues'].append({
            'type': 'last10_home_insufficient',
            'expected': 10,
            'actual': len(last10_home),
            'message': 'Less than 10 games found for home team'
        })
    
    if len(last10_away) < 10:
        issues['validation_issues'].append({
            'type': 'last10_away_insufficient',
            'expected': 10,
            'actual': len(last10_away),
            'message': 'Less than 10 games found for away team'
        })
    
    # Check if player stats match game dates
    home_last10_dates = set(last10_home['date'].dt.strftime('%Y-%m-%d').tolist())
    away_last10_dates = set(last10_away['date'].dt.strftime('%Y-%m-%d').tolist())
    
    if player_stats['home_last10']['stats']:
        home_stats_dates = set(pd.DataFrame(player_stats['home_last10']['stats'])['game_date_utc'].tolist())
        missing_home_dates = home_last10_dates - home_stats_dates
        if missing_home_dates:
            issues['missing_data'].append({
                'type': 'home_last10_missing_stats',
                'missing_dates': list(missing_home_dates),
                'message': 'Player stats missing for some home team games'
            })
    
    if player_stats['away_last10']['stats']:
        away_stats_dates = set(pd.DataFrame(player_stats['away_last10']['stats'])['game_date_utc'].tolist())
        missing_away_dates = away_last10_dates - away_stats_dates
        if missing_away_dates:
            issues['missing_data'].append({
                'type': 'away_last10_missing_stats',
                'missing_dates': list(missing_away_dates),
                'message': 'Player stats missing for some away team games'
            })
    
    # Save issues report
    with open(match_dir / 'issues.json', 'w', encoding='utf-8') as f:
        json.dump(issues, f, indent=2, ensure_ascii=False)

def main() -> None:
    parser = argparse.ArgumentParser(description='Generate upcoming H2H reports for next 3 days using real data')
    parser.add_argument('--out-dir', type=str, default='reports/upcoming', help='Output directory for reports')
    parser.add_argument('--sportradar-key', type=str, help='Sportradar API key')
    parser.add_argument('--force-regenerate', action='store_true', help='Force regeneration of existing reports')
    parser.add_argument('--rate-delay-ms', type=int, default=250, help='Rate limiting delay in milliseconds')
    
    args = parser.parse_args()
    
    # Setup output directory
    out_root = Path(args.out_dir)
    if out_root.exists() and not args.force_regenerate:
        print(f"Output directory {out_root} already exists. Use --force-regenerate to overwrite.")
        return
    
    out_root.mkdir(parents=True, exist_ok=True)
    
    # Initialize Sportradar collector if API key provided
    collector = None
    teams = {}  # Initialize teams variable
    if args.sportradar_key:
        try:
            collector = SportradarPlayerStatsCollector(args.sportradar_key, args.rate_delay_ms)
            logger.info("Sportradar collector initialized for player stats")
            
            # Test API connectivity
            teams = collector.get_team_hierarchy()
            logger.info(f"Available teams in Sportradar hierarchy: {list(teams.keys())}")
            
        except Exception as e:
            logger.error(f"Failed to initialize Sportradar collector: {e}")
            collector = None
            teams = {}  # Ensure teams is defined even if collector fails
    
    # Load real data
    print("Loading real match data...")
    try:
        # Load clean matches data
        clean_df = pd.read_csv('data/clean/matches_clean.csv')
        print(f"Loaded {len(clean_df)} matches from CSV")
        
        # Convert date column to datetime
        clean_df['date'] = pd.to_datetime(clean_df['date'], errors='coerce')
        
        # Filter to matches since 2022
        since = pd.to_datetime('2022-01-01')
        clean_df = clean_df[clean_df['date'] >= since].copy()
        print(f"Filtered to {len(clean_df)} matches since 2022")
        
        # Load player data
        try:
            players_df = pd.read_parquet('data/clean/dataforbet_players.parquet')
            print(f"Loaded {len(players_df)} player records")
            
            # Parse player stats from the combined column
            player_stats = []
            for _, row in players_df.iterrows():
                if pd.notna(row.iloc[0]):  # Check if player data exists
                    player_str = str(row.iloc[0])
                    season = row['season']
                    
                    # Parse the comma-separated player data
                    parts = player_str.split(',')
                    if len(parts) >= 25:  # Ensure we have enough parts
                        player_data = {
                            'season': season,
                            'player_name': parts[0],
                            'team': parts[1],
                            'position': parts[2],
                            'games_played': int(parts[3]) if parts[3].isdigit() else 0,
                            'minutes_per_game': float(parts[4]) if parts[4].replace('.', '').isdigit() else 0,
                            'games_started': int(parts[5]) if parts[5].isdigit() else 0,
                            'field_goals_made': float(parts[8]) if parts[8].replace('.', '').isdigit() else 0,
                            'field_goals_attempted': float(parts[9]) if parts[9].replace('.', '').isdigit() else 0,
                            'field_goal_pct': float(parts[10]) if parts[10].replace('.', '').isdigit() else 0,
                            'three_points_made': float(parts[11]) if parts[11].replace('.', '').isdigit() else 0,
                            'three_points_attempted': float(parts[12]) if parts[12].replace('.', '').isdigit() else 0,
                            'three_point_pct': float(parts[13]) if parts[13].replace('.', '').isdigit() else 0,
                            'free_throws_made': float(parts[16]) if parts[16].replace('.', '').isdigit() else 0,
                            'free_throws_attempted': float(parts[17]) if parts[17].replace('.', '').isdigit() else 0,
                            'free_throw_pct': float(parts[18]) if parts[18].replace('.', '').isdigit() else 0,
                            'rebounds': float(parts[21]) if parts[21].replace('.', '').isdigit() else 0,
                            'assists': float(parts[22]) if parts[22].replace('.', '').isdigit() else 0,
                            'steals': float(parts[23]) if parts[23].replace('.', '').isdigit() else 0,
                            'blocks': float(parts[24]) if parts[24].replace('.', '').isdigit() else 0,
                            'turnovers': float(parts[25]) if parts[25].replace('.', '').isdigit() else 0,
                            'points': float(parts[27]) if parts[27].replace('.', '').isdigit() else 0
                        }
                        player_stats.append(player_data)
            
            players_df_clean = pd.DataFrame(player_stats)
            print(f"Parsed {len(players_df_clean)} clean player records")
            
        except Exception as e:
            print(f"Warning: Could not load player data: {e}")
            players_df_clean = pd.DataFrame()
        
    except Exception as e:
        logger.error(f"Failed to load match data: {e}")
        return
    
    # Build team name mapping
    team_mapping = build_team_name_mapping(teams if teams else {})
    print(f"Team mapping: {team_mapping}")
    
    # Get upcoming schedule
    espn = ESPNManager()
    sched = espn.get_3_day_schedule()
    
    if sched.empty:
        print("No upcoming games found")
        return
    
    print(f"Processing {len(sched)} upcoming games for next 3 days")
    
    for _, m in sched.iterrows():
        raw_home = str(m['home_team']).strip()
        raw_away = str(m['away_team']).strip()
        
        # Resolve team names
        home = resolve_team_name(raw_home, team_mapping)
        away = resolve_team_name(raw_away, team_mapping)
        
        # Handle datetime properly
        if isinstance(m['datetime'], pd.Timestamp):
            date_str = m['datetime'].strftime('%Y-%m-%d')
            match_datetime = m['datetime'].tz_localize(None) if m['datetime'].tz is not None else m['datetime']
        else:
            date_str = str(m['datetime'])[:10]
            match_datetime = pd.to_datetime(m['datetime']).tz_localize(None) if pd.to_datetime(m['datetime']).tz is not None else pd.to_datetime(m['datetime'])
        
        # Create match directory
        match_dir = out_root / f"{home.replace(' ', '_')}_vs_{away.replace(' ', '_')}_{date_str}"
        match_dir.mkdir(parents=True, exist_ok=True)
        
        print(f"Processing: {raw_home} -> {home} vs {raw_away} -> {away}")
        
        # Compute H2H statistics
        h2h = compute_h2h(clean_df, home, away, match_datetime, since)
        
        # Write H2H markdown
        h2h_md = match_dir / 'h2h_report.md'
        write_h2h_markdown(h2h_md, home, away, date_str, since, h2h)
        print(f"  H2H markdown written to: {h2h_md}")

        # Last 10 matches CSV
        last10_home = last_n_games(clean_df, home, match_datetime, 10)
        last10_away = last_n_games(clean_df, away, match_datetime, 10)
        
        print(f"  Last 10 games: home={len(last10_home)}, away={len(last10_away)}")
        
        # Always write headers even if empty
        if last10_home.empty:
            last10_home = pd.DataFrame(columns=['date','home_team','away_team','home_score','away_score'])
        if last10_away.empty:
            last10_away = pd.DataFrame(columns=['date','home_team','away_team','home_score','away_score'])
        
        last10_home.to_csv(match_dir / 'last10_home_team.csv', index=False)
        last10_away.to_csv(match_dir / 'last10_away_team.csv', index=False)
        print(f"  Last 10 CSV files written")

        # Create player stats files from real data
        if not players_df_clean.empty:
            print(f"  Creating player stats files from real data...")
            
            # Filter player data for home and away teams
            home_players = players_df_clean[players_df_clean['team'] == home]
            away_players = players_df_clean[players_df_clean['team'] == away]
            
            # Create player stats files
            if not home_players.empty:
                home_players.to_csv(match_dir / 'players_last10_home.csv', index=False)
                home_players.to_csv(match_dir / 'players_h2h_home.csv', index=False)
                
                # Create summary files
                home_summary = home_players.groupby('player_name').agg({
                    'games_played': 'sum',
                    'minutes_per_game': 'mean',
                    'points': 'mean',
                    'rebounds': 'mean',
                    'assists': 'mean',
                    'steals': 'mean',
                    'blocks': 'mean',
                    'turnovers': 'mean',
                    'field_goal_pct': 'mean',
                    'three_point_pct': 'mean',
                    'free_throw_pct': 'mean'
                }).reset_index()
                home_summary.to_csv(match_dir / 'players_last10_home_summary.csv', index=False)
                home_summary.to_csv(match_dir / 'players_h2h_home_summary.csv', index=False)
            
            if not away_players.empty:
                away_players.to_csv(match_dir / 'players_last10_away.csv', index=False)
                away_players.to_csv(match_dir / 'players_h2h_away.csv', index=False)
                
                # Create summary files
                away_summary = away_players.groupby('player_name').agg({
                    'games_played': 'sum',
                    'minutes_per_game': 'mean',
                    'points': 'mean',
                    'rebounds': 'mean',
                    'assists': 'mean',
                    'steals': 'mean',
                    'blocks': 'mean',
                    'turnovers': 'mean',
                    'field_goal_pct': 'mean',
                    'three_point_pct': 'mean',
                    'free_throw_pct': 'mean'
                }).reset_index()
                away_summary.to_csv(match_dir / 'players_last10_away_summary.csv', index=False)
                away_summary.to_csv(match_dir / 'players_h2h_away_summary.csv', index=False)
            
            print(f"  Player stats files created from real data")
        else:
            # Create empty player stats files with headers
            demo_columns = ['game_id', 'game_date_utc', 'team_id', 'team_name', 'opponent_id', 'opponent_name', 'home_away', 'player_id', 'player_name', 'starter', 'position', 'MIN', 'PTS', 'REB', 'AST', 'STL', 'BLK', 'TOV', 'FGM', 'FGA', 'TPM', 'TPA', 'FTM', 'FTA', 'FG_PCT', 'TP_PCT', 'FT_PCT', 'PLUS_MINUS']
            
            for suffix in ['home', 'away']:
                for prefix in ['players_last10', 'players_h2h']:
                    empty_df = pd.DataFrame(columns=demo_columns)
                    empty_df.to_csv(match_dir / f'{prefix}_{suffix}.csv', index=False)
                    empty_df.to_csv(match_dir / f'{prefix}_{suffix}_summary.csv', index=False)
            
            print(f"  Empty player stats files created (no player data available)")

        # Create issues report
        issues = {
            'match_dir': str(match_dir),
            'timestamp': datetime.now().isoformat(),
            'data_sources': {
                'matches_clean_csv': f'Loaded {len(clean_df)} matches',
                'player_data': f'Loaded {len(players_df_clean)} player records' if not players_df_clean.empty else 'Not available',
                'sportradar_api': 'Available' if collector else 'Not available'
            },
            'h2h_games_found': h2h['total_games'],
            'last10_home_games': len(last10_home),
            'last10_away_games': len(last10_away),
            'home_players_found': len(home_players) if 'home_players' in locals() else 0,
            'away_players_found': len(away_players) if 'away_players' in locals() else 0
        }
        
        with open(match_dir / 'issues.json', 'w', encoding='utf-8') as f:
            json.dump(issues, f, indent=2, ensure_ascii=False)
        
        # Create summary
        summary = {
            'home_team': home,
            'away_team': away,
            'date': date_str,
            'h2h_total': int(h2h['total_games']),
            'last10_home_rows': int(len(last10_home)),
            'last10_away_rows': int(len(last10_away)),
            'home_players_found': len(home_players) if 'home_players' in locals() else 0,
            'away_players_found': len(away_players) if 'away_players' in locals() else 0,
            'data_source': 'Real data from matches_clean.csv and dataforbet_players.parquet'
        }
        
        with open(match_dir / 'summary.json', 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        print(f"Generated: {match_dir.name} with {h2h['total_games']} H2H games, {len(last10_home)} home games, {len(last10_away)} away games")

    if collector:
        collector.print_stats()
    
    print(f"Completed. Output directory: {str(out_root)}")
    print(f"Total matches processed: {len(sched)}")
    print(f"Real data used: {len(clean_df)} historical matches, {len(players_df_clean)} player records")


if __name__ == '__main__':
    main()


