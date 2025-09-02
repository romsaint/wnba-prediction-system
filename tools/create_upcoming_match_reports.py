#!/usr/bin/env python3
"""
Create Upcoming Match Reports with All Stat Files
Creates comprehensive match reports in upcoming/ folders with all_stat files
"""

import pandas as pd
import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import sys
import os

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class UpcomingMatchReportGenerator:
    """Generates comprehensive match reports for upcoming matches"""
    
    def __init__(self):
        self.base_dir = Path(".")
        self.reports_dir = self.base_dir / "reports/upcoming"
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        
        # Ensure project root is importable for dynamic tool imports
        try:
            root_path = self.base_dir.resolve()
            if str(root_path) not in sys.path:
                sys.path.insert(0, str(root_path))
        except Exception:
            pass
        
        # Load our analysis data
        self.matches_df = self._load_data("data/parquet/matches/wnba_real_matches.parquet")
        self.h2h_df = self._load_data("data/analysis/h2h_analysis.parquet")
        self.last10_df = self._load_data("data/analysis/last10_analysis.parquet")
        self.player_df = self._load_data("data/analysis/player_analysis.parquet")
        self.team_df = self._load_data("data/analysis/team_analysis.parquet")
        self.predictions_df = self._load_data("data/predictions/wnba_match_predictions.parquet")
        # Load raw per-game player stats for last-10 player files
        self.player_game_df = self._load_data("data/player_stats/wnba_player_stats.parquet")
        
        # Lazy import holder for Sportradar fetcher
        self._sportradar_fetcher = None
        
        logger.info("Upcoming Match Report Generator initialized")
    
    def _load_data(self, file_path: str) -> pd.DataFrame:
        """Load data from parquet file"""
        path = Path(file_path)
        if path.exists():
            df = pd.read_parquet(path)
            logger.info(f"Loaded {len(df)} records from {file_path}")
            return df
        else:
            logger.warning(f"File not found: {file_path}")
            return pd.DataFrame()
    
    def create_upcoming_matches_list(self) -> List[Dict]:
        """Create list of upcoming matches for the next 3 days"""
        # Get today's date and next 2 days
        today = datetime.now().date()
        tomorrow = today + timedelta(days=1)
        day_after_tomorrow = today + timedelta(days=2)
        
        logger.info(f"Looking for matches on: {today}, {tomorrow}, {day_after_tomorrow}")
        
        # Load DataForBet schedule
        schedule_file = Path("dataforbet/schedules/2025-schedule.json")
        upcoming_matches = []
        
        if schedule_file.exists():
            try:
                with open(schedule_file, 'r', encoding='utf-8') as f:
                    schedule_data = json.load(f)
                
                games = schedule_data.get('games', [])
                logger.info(f"Loaded {len(games)} games from DataForBet schedule")
                
                # Find games for next 3 days
                target_dates = [today, tomorrow, day_after_tomorrow]
                target_dates_str = [d.strftime('%Y-%m-%d') for d in target_dates]
                
                for game in games:
                    if game.get('status') != 'scheduled':
                        continue
                    
                    scheduled_str = game.get('scheduled', '')
                    try:
                        scheduled_date = datetime.fromisoformat(scheduled_str.replace('Z', '+00:00')).date()
                        scheduled_date_str = scheduled_date.strftime('%Y-%m-%d')
                        
                        if scheduled_date_str in target_dates_str:
                            upcoming_matches.append({
                                'date': scheduled_date_str,
                                'home_team': game['home']['name'],
                                'away_team': game['away']['name'],
                                'venue': game.get('venue', {}).get('name', 'Unknown Venue'),
                                'time': 'TBD',
                                'game_id': game.get('id', ''),
                                'status': game.get('status', 'scheduled')
                            })
                            logger.info(f"Added DataForBet match: {game['away']['name']} @ {game['home']['name']} on {scheduled_date_str}")
                            
                    except Exception as e:
                        logger.warning(f"Failed to parse date for game: {e}")
                
                # Sort by date
                upcoming_matches.sort(key=lambda x: x['date'])
                
            except Exception as e:
                logger.error(f"Failed to load DataForBet schedule: {e}")
        
        # Only return real upcoming matches - no old matches!
        if len(upcoming_matches) == 0:
            logger.warning("No upcoming matches found for next 3 days. No reports will be created.")
            logger.info("Note: Only real future matches are processed. Old matches are ignored.")
        
        logger.info(f"Found {len(upcoming_matches)} real upcoming matches for next 3 days")
        return upcoming_matches
    
    def create_match_folder_name(self, match: Dict) -> str:
        """Create folder name for match"""
        home_team = match['home_team'].replace(' ', '_')
        away_team = match['away_team'].replace(' ', '_')
        date = match['date']
        return f"{home_team}_vs_{away_team}_{date}"
    
    def get_h2h_data(self, home_team: str, away_team: str) -> Dict:
        """Get H2H data between two teams"""
        # First try precomputed analysis
        if not self.h2h_df.empty:
            h2h_data = self.h2h_df[
                ((self.h2h_df['team1'] == home_team) & (self.h2h_df['team2'] == away_team)) |
                ((self.h2h_df['team1'] == away_team) & (self.h2h_df['team2'] == home_team))
            ]
            if not h2h_data.empty:
                h2h = h2h_data.iloc[0]
                # Determine which team is which
                if h2h['team1'] == home_team:
                    home_wins = h2h['team1_wins']
                    away_wins = h2h['team2_wins']
                    home_win_rate = h2h['team1_win_rate']
                    away_win_rate = h2h['team2_win_rate']
                else:
                    home_wins = h2h['team2_wins']
                    away_wins = h2h['team1_wins']
                    home_win_rate = h2h['team2_win_rate']
                    away_win_rate = h2h['team1_win_rate']
                return {
                    'games_count': h2h['games_count'],
                    'home_wins': home_wins,
                    'away_wins': away_wins,
                    'home_win_rate': home_win_rate,
                    'away_win_rate': away_win_rate,
                    'avg_total_points': h2h['avg_total_points'],
                    'last_meeting': h2h['last_meeting'],
                    'last_winner': h2h['last_meeting_winner']
                }

        # Fallback: derive H2H from matches_df
        if self.matches_df.empty:
            return {}
        h2h_matches = self.matches_df[
            ((self.matches_df['home_team_name'] == home_team) & (self.matches_df['away_team_name'] == away_team)) |
            ((self.matches_df['home_team_name'] == away_team) & (self.matches_df['away_team_name'] == home_team))
        ].copy()
        if h2h_matches.empty:
            return {}
        # Ensure proper dtypes
        try:
            h2h_matches['date'] = pd.to_datetime(h2h_matches['date'])
        except Exception:
            pass
        # Compute wins
        home_wins = ((h2h_matches['home_team_name'] == home_team) & (h2h_matches['home_win'] == True)).sum() + \
                    ((h2h_matches['away_team_name'] == home_team) & (h2h_matches['away_win'] == True)).sum()
        away_wins = ((h2h_matches['home_team_name'] == away_team) & (h2h_matches['home_win'] == True)).sum() + \
                    ((h2h_matches['away_team_name'] == away_team) & (h2h_matches['away_win'] == True)).sum()
        games_count = len(h2h_matches)
        home_win_rate = (home_wins / games_count) if games_count else 0.0
        away_win_rate = (away_wins / games_count) if games_count else 0.0
        # Average total points
        total_points_series = h2h_matches['home_points'].fillna(0) + h2h_matches['away_points'].fillna(0)
        avg_total_points = float(total_points_series.mean()) if not total_points_series.empty else 0.0
        # Last meeting
        last_row = h2h_matches.sort_values('date', ascending=False).iloc[0]
        last_meeting = last_row['date'].strftime('%Y-%m-%d') if hasattr(last_row['date'], 'strftime') else str(last_row['date'])
        last_winner = last_row.get('winner', '')
        return {
            'games_count': games_count,
            'home_wins': int(home_wins),
            'away_wins': int(away_wins),
            'home_win_rate': float(home_win_rate),
            'away_win_rate': float(away_win_rate),
            'avg_total_points': avg_total_points,
            'last_meeting': last_meeting,
            'last_winner': last_winner
        }
    
    def get_last10_data(self, team_name: str) -> Dict:
        """Get last 10 games data for a team"""
        if self.last10_df.empty:
            return {}
        
        # In last10 data, teams use full names
        team_data = self.last10_df[self.last10_df['team'] == team_name]
        
        if team_data.empty:
            logger.warning(f"No last10 data found for {team_name}")
            return {}
        
        team = team_data.iloc[0]
        return {
            'games_count': team['games_count'],
            'wins': team['wins'],
            'losses': team['losses'],
            'win_rate': team['win_rate'],
            'avg_points_for': team['avg_points_for'],
            'avg_points_against': team['avg_points_against'],
            'avg_margin': team['avg_margin'],
            'last_game_date': team['last_game_date']
        }
    
    def get_player_stats(self, team_name: str) -> List[Dict]:
        """Get player statistics for a team"""
        if self.player_df.empty:
            return []
        
        # Robust team matching across possible formats in player data
        # Build candidate aliases: full name, short name (last word), predefined mapping, and acronym
        mapping_short = {
            'Minnesota Lynx': 'Lynx',
            'Dallas Wings': 'Wings',
            'Las Vegas Aces': 'Aces',
            'Connecticut Sun': 'Sun',
            'New York Liberty': 'Liberty',
            'Phoenix Mercury': 'Mercury',
            'Seattle Storm': 'Storm',
            'Atlanta Dream': 'Dream',
            'Chicago Sky': 'Sky',
            'Indiana Fever': 'Fever',
            'Washington Mystics': 'Mystics',
            'Los Angeles Sparks': 'Sparks',
            'Golden State Valkyries': 'Valkyries'
        }
        
        def make_acronym(name: str) -> str:
            parts = [p for p in name.replace('-', ' ').split() if p]
            return ''.join(p[0] for p in parts).upper() if parts else name.upper()
        
        full = team_name
        short = mapping_short.get(team_name, team_name.split()[-1])
        acronym = make_acronym(team_name)
        
        candidates = {full, short, acronym}
        # Include lowercase variants for case-insensitive comparison
        candidates_lower = {c.lower() for c in candidates}
        
        if 'team' not in self.player_df.columns:
            logger.warning("player_df has no 'team' column; cannot match players")
            return []
        
        # Case-insensitive match; also allow substring match for safety (e.g., 'Minnesota Lynx' vs 'Lynx')
        df = self.player_df.copy()
        df['team__lower'] = df['team'].astype(str).str.lower()
        mask_exact = df['team__lower'].isin(candidates_lower)
        if not mask_exact.any():
            # try last token containment (e.g., 'lynx' in 'minnesota lynx')
            last_token = team_name.split()[-1].lower()
            mask_contains = df['team__lower'].str.contains(fr'\b{last_token}\b', regex=True)
            team_players = df[mask_contains]
            matched_by = f"contains '{last_token}'"
        else:
            team_players = df[mask_exact]
            matched_by = f"exact in {sorted(candidates)}"
        
        if team_players.empty:
            logger.warning(f"No player data found for {team_name}; tried {sorted(candidates)} and token/acro matches")
            return []
        else:
            logger.info(f"Matched player team for {team_name} by {matched_by}; rows={len(team_players)}")
        
        # Sort by efficiency and take top 10
        top_players = team_players.nlargest(10, 'efficiency')
        
        players_data = []
        for _, player in top_players.iterrows():
            players_data.append({
                'name': player['player_name'],
                'position': player.get('position', ''),
                'games_played': player['games_played'],
                'points': player['points'],
                'rebounds': player['rebounds'],
                'assists': player['assists'],
                'steals': player['steals'],
                'blocks': player['blocks'],
                'efficiency': player['efficiency']
            })
        
        logger.info(f"Found {len(players_data)} players for {team_name}")
        return players_data

    def _team_aliases(self, team_name: str) -> Dict[str, str]:
        """Build a set of aliases for a team: full, short(last token), acronym"""
        mapping_short = {
            'Minnesota Lynx': 'Lynx',
            'Dallas Wings': 'Wings',
            'Las Vegas Aces': 'Aces',
            'Connecticut Sun': 'Sun',
            'New York Liberty': 'Liberty',
            'Phoenix Mercury': 'Mercury',
            'Seattle Storm': 'Storm',
            'Atlanta Dream': 'Dream',
            'Chicago Sky': 'Sky',
            'Indiana Fever': 'Fever',
            'Washington Mystics': 'Mystics',
            'Los Angeles Sparks': 'Sparks',
            'Golden State Valkyries': 'Valkyries'
        }
        def make_acronym(name: str) -> str:
            parts = [p for p in name.replace('-', ' ').split() if p]
            return ''.join(p[0] for p in parts).upper() if parts else name.upper()
        full = team_name
        short = mapping_short.get(team_name, team_name.split()[-1])
        acronym = make_acronym(team_name)
        return { 'full': full, 'short': short, 'acronym': acronym }

    def _filter_df_by_team(self, df: pd.DataFrame, team_name: str) -> pd.DataFrame:
        """Filter a player-game DataFrame to rows belonging to team_name using robust alias matching."""
        if df.empty:
            return df
        aliases = self._team_aliases(team_name)
        team_full = aliases['full'].lower()
        team_tok = aliases['short'].lower()
        team_acr = aliases['acronym'].lower()
        df = df.copy()
        if 'team' not in df.columns:
            return df
        df['team__lower'] = df['team'].astype(str).str.lower()
        mask = (
            (df['team__lower'] == team_full) |
            (df['team__lower'] == team_tok) |
            (df['team__lower'] == team_acr) |
            (df['team__lower'].str.contains(fr'\b{team_tok}\b', regex=True))
        )
        return df[mask]

    def _get_last10_game_ids_for_team(self, team_name: str) -> List[str]:
        """Return game_ids for the team's last 10 completed games, sorted newest->oldest"""
        if self.matches_df.empty:
            return []
        df = self.matches_df.copy()
        # Ensure datetime sorting
        if 'date' in df.columns:
            try:
                df['date'] = pd.to_datetime(df['date'])
            except Exception:
                pass
        team_matches = df[(df['home_team_name'] == team_name) | (df['away_team_name'] == team_name)].copy()
        if team_matches.empty:
            return []
        team_matches = team_matches.sort_values('date', ascending=False).head(10)
        return team_matches['game_id'].astype(str).tolist() if 'game_id' in team_matches.columns else []

    def _build_players_last10(self, team_name: str) -> Dict[str, pd.DataFrame]:
        """Build per-game and per-player aggregate DataFrames for the team's last 10 games"""
        aliases = self._team_aliases(team_name)
        game_ids = self._get_last10_game_ids_for_team(team_name)
        if not game_ids:
            return { 'per_game': pd.DataFrame(), 'per_player': pd.DataFrame() }
        # Ensure player rows exist for these games
        self._ensure_player_game_rows(game_ids)
        if self.player_game_df.empty:
            return { 'per_game': pd.DataFrame(), 'per_player': pd.DataFrame() }
        df = self.player_game_df.copy()
        # Normalize types
        df['game_id'] = df['game_id'].astype(str)
        df['team'] = df['team'].astype(str)
        # Filter by game ids and team match (case-insensitive contains of last token or exact full)
        df['team__lower'] = df['team'].str.lower()
        last_token = aliases['short'].lower()
        mask_team = (df['team__lower'] == aliases['full'].lower()) | (df['team__lower'].str.contains(fr'\b{last_token}\b', regex=True))
        per_game = df[mask_team & df['game_id'].isin(game_ids)].copy()
        # Parse scheduled for sorting if present
        if 'scheduled' in per_game.columns:
            try:
                per_game['scheduled'] = pd.to_datetime(per_game['scheduled'])
            except Exception:
                pass
        sort_cols = ['scheduled'] if 'scheduled' in per_game.columns else (['game_id'])
        per_game = per_game.sort_values(sort_cols, ascending=True)
        # Aggregate per player across last 10 games
        agg_cols = {
            'points': 'mean', 'rebounds': 'mean', 'assists': 'mean', 'steals': 'mean', 'blocks': 'mean',
            'turnovers': 'mean', 'field_goal_percentage': 'mean', 'three_point_percentage': 'mean', 'free_throw_percentage': 'mean'
        }
        keep_cols = ['player_name', 'team']
        missing = [c for c in agg_cols.keys() if c not in per_game.columns]
        for c in missing:
            per_game[c] = 0.0
        per_player = per_game.groupby(keep_cols, dropna=False).agg(agg_cols).reset_index()
        per_player['games_count'] = per_game.groupby(keep_cols, dropna=False).size().values
        # Reorder columns
        per_player = per_player[
            ['player_name', 'team', 'games_count', 'points', 'rebounds', 'assists', 'steals', 'blocks', 'turnovers',
             'field_goal_percentage', 'three_point_percentage', 'free_throw_percentage']
        ]
        return { 'per_game': per_game, 'per_player': per_player }

    def _build_players_h2h_games(self, team_name: str, opponent_name: str) -> pd.DataFrame:
        """Return per-game player rows for games between team_name and opponent_name (both directions)"""
        # Derive h2h game_ids from matches_df first
        if self.matches_df.empty:
            return pd.DataFrame()
        h2h_matches = self.matches_df[
            ((self.matches_df['home_team_name'] == team_name) & (self.matches_df['away_team_name'] == opponent_name)) |
            ((self.matches_df['home_team_name'] == opponent_name) & (self.matches_df['away_team_name'] == team_name))
        ].copy()
        if h2h_matches.empty or 'game_id' not in h2h_matches.columns:
            return pd.DataFrame()
        game_ids = h2h_matches['game_id'].astype(str).tolist()
        # Ensure player rows exist for all these games
        self._ensure_player_game_rows(game_ids)
        if self.player_game_df.empty:
            return pd.DataFrame()
        df = self.player_game_df.copy()
        # Normalize
        for col in ['team', 'home_team', 'away_team']:
            if col in df.columns:
                df[col] = df[col].astype(str)
        # Robust team contains match on last token (handles Valkyries/Sun/Sparks abbreviations in player logs)
        aliases_a = self._team_aliases(team_name)
        aliases_b = self._team_aliases(opponent_name)
        df['home_team__lower'] = df.get('home_team', '').astype(str).str.lower()
        df['away_team__lower'] = df.get('away_team', '').astype(str).str.lower()
        a_full = aliases_a['full'].lower(); a_tok = aliases_a['short'].lower()
        b_full = aliases_b['full'].lower(); b_tok = aliases_b['short'].lower()
        cond1 = (
            (df['home_team__lower'].str.contains(fr'\b{a_tok}\b', regex=True) | (df['home_team__lower'] == a_full))
            &
            (df['away_team__lower'].str.contains(fr'\b{b_tok}\b', regex=True) | (df['away_team__lower'] == b_full))
        )
        cond2 = (
            (df['home_team__lower'].str.contains(fr'\b{b_tok}\b', regex=True) | (df['home_team__lower'] == b_full))
            &
            (df['away_team__lower'].str.contains(fr'\b{a_tok}\b', regex=True) | (df['away_team__lower'] == a_full))
        )
        mask_matchup = cond1 | cond2
        matchup_df = df[mask_matchup].copy()
        if 'scheduled' in matchup_df.columns:
            try:
                matchup_df['scheduled'] = pd.to_datetime(matchup_df['scheduled'])
            except Exception:
                pass
        sort_cols = ['scheduled'] if 'scheduled' in matchup_df.columns else (['game_id'])
        matchup_df = matchup_df.sort_values(sort_cols, ascending=True)
        return matchup_df

    def _ensure_player_game_rows(self, game_ids: List[str]) -> None:
        """Ensure player_game_df contains rows for all specified game_ids; fetch missing via Sportradar if needed and persist."""
        if not game_ids:
            return
        have_ids = set([] if self.player_game_df.empty or 'game_id' not in self.player_game_df.columns else self.player_game_df['game_id'].astype(str).unique())
        missing = [gid for gid in game_ids if gid not in have_ids]
        if not missing:
            return
        try:
            # Lazy import to avoid heavy deps when not needed
            if self._sportradar_fetcher is None:
                from tools.fetch_player_stats_sportradar import SportradarPlayerStatsFetcher
                self._sportradar_fetcher = SportradarPlayerStatsFetcher()
        except Exception as e:
            logger.warning(f"Could not initialize Sportradar fetcher: {e}")
            return
        new_rows = []
        for gid in missing:
            try:
                data = self._sportradar_fetcher.fetch_game_boxscore(gid)
                if data:
                    rows = self._sportradar_fetcher.parse_player_stats(data, gid)
                    if rows:
                        new_rows.extend(rows)
            except Exception as e:
                logger.warning(f"Failed fetching player stats for game {gid}: {e}")
        if new_rows:
            import pandas as pd  # local
            add_df = pd.DataFrame(new_rows)
            # Merge into in-memory df
            if self.player_game_df.empty:
                self.player_game_df = add_df
            else:
                self.player_game_df = pd.concat([self.player_game_df, add_df], ignore_index=True)
                # Drop duplicates by game_id+player_id or name
                if 'player_id' in self.player_game_df.columns:
                    self.player_game_df = self.player_game_df.drop_duplicates(subset=['game_id','player_id'], keep='last')
                else:
                    self.player_game_df = self.player_game_df.drop_duplicates(subset=['game_id','player_name'], keep='last')
            # Persist to parquet for future runs
            try:
                out_path = Path("data/player_stats/wnba_player_stats.parquet")
                self.player_game_df.to_parquet(out_path, index=False)
                logger.info(f"Appended {len(add_df)} player rows to {out_path}")
            except Exception as e:
                logger.warning(f"Failed to persist player stats parquet: {e}")
    
    def get_team_performance(self, team_name: str) -> Dict:
        """Get team performance data"""
        if self.team_df.empty:
            return {}
        
        # In team data, teams use full names
        team_data = self.team_df[self.team_df['team'] == team_name]
        
        if team_data.empty:
            logger.warning(f"No team performance data found for {team_name}")
            return {}
        
        team = team_data.iloc[0]
        return {
            'total_games': team['total_games'],
            'wins': team['wins'],
            'losses': team['losses'],
            'win_rate': team['win_rate'],
            'avg_points_for': team['avg_points_for'],
            'avg_points_against': team['avg_points_against'],
            'avg_margin': team['avg_margin']
        }
    
    def get_prediction_data(self, home_team: str, away_team: str) -> Dict:
        """Get prediction data for a match"""
        if self.predictions_df.empty:
            return {}
        
        match_prediction = self.predictions_df[
            (self.predictions_df['home_team'] == home_team) &
            (self.predictions_df['away_team'] == away_team)
        ]
        
        if match_prediction.empty:
            return {}
        
        pred = match_prediction.iloc[0]
        return {
            'predicted_winner': pred['predicted_winner'],
            'confidence': pred['confidence'],
            'home_win_probability': pred['home_win_probability'],
            'away_win_probability': pred['away_win_probability'],
            'predicted_total_points': pred['predicted_total_points']
        }
    
    def create_h2h_report(self, match: Dict, h2h_data: Dict) -> str:
        """Create H2H report markdown"""
        home_team = match['home_team']
        away_team = match['away_team']
        
        if not h2h_data:
            return f"# Head-to-Head Report\n\nNo H2H data available for {home_team} vs {away_team}"
        
        report = f"# Head-to-Head Report: {home_team} vs {away_team}\n\n"
        report += f"**Total Games**: {h2h_data['games_count']}\n\n"
        report += f"**{home_team}**: {h2h_data['home_wins']} wins ({h2h_data['home_win_rate']:.1%})\n"
        report += f"**{away_team}**: {h2h_data['away_wins']} wins ({h2h_data['away_win_rate']:.1%})\n\n"
        report += f"**Average Total Points**: {h2h_data['avg_total_points']:.1f}\n"
        report += f"**Last Meeting**: {h2h_data['last_meeting']}\n"
        report += f"**Last Winner**: {h2h_data['last_winner']}\n\n"
        
        # Get detailed H2H matches
        h2h_matches = self.matches_df[
            ((self.matches_df['home_team_name'] == home_team) & 
             (self.matches_df['away_team_name'] == away_team)) |
            ((self.matches_df['home_team_name'] == away_team) & 
             (self.matches_df['away_team_name'] == home_team))
        ].copy()
        
        if not h2h_matches.empty:
            # Sort by date (most recent first)
            h2h_matches = h2h_matches.sort_values('date', ascending=False)
            
            report += "## Detailed H2H Matches\n\n"
            report += "| Date | Home Team | Away Team | Home Score | Away Score | Winner | Total Points |\n"
            report += "|------|-----------|-----------|------------|------------|--------|--------------|\n"
            
            for _, h2h_match in h2h_matches.iterrows():
                home_team_name = h2h_match['home_team_name']
                away_team_name = h2h_match['away_team_name']
                home_score = h2h_match['home_points']
                away_score = h2h_match['away_points']
                winner = h2h_match['winner']
                total_points = home_score + away_score
                date = h2h_match['date'].strftime('%Y-%m-%d') if hasattr(h2h_match['date'], 'strftime') else str(h2h_match['date'])
                
                report += f"| {date} | {home_team_name} | {away_team_name} | {home_score} | {away_score} | {winner} | {total_points} |\n"
        
        return report
    
    def create_last10_report(self, team_name: str, last10_data: Dict) -> str:
        """Create last 10 games report"""
        if not last10_data:
            return f"# Last 10 Games: {team_name}\n\nNo recent data available"
        
        report = f"# Last 10 Games: {team_name}\n\n"
        report += f"**Record**: {last10_data['wins']}-{last10_data['losses']}\n"
        report += f"**Win Rate**: {last10_data['win_rate']:.1%}\n\n"
        report += f"**Average Points For**: {last10_data['avg_points_for']:.1f}\n"
        report += f"**Average Points Against**: {last10_data['avg_points_against']:.1f}\n"
        report += f"**Average Margin**: {last10_data['avg_margin']:+.1f}\n"
        report += f"**Last Game**: {last10_data['last_game_date']}\n\n"
        
        # Get detailed last 10 matches for this team
        team_matches = self.matches_df[
            (self.matches_df['home_team_name'] == team_name) |
            (self.matches_df['away_team_name'] == team_name)
        ].copy()
        
        if not team_matches.empty:
            # Sort by date and take last 10
            team_matches = team_matches.sort_values('date', ascending=False).head(10)
            
            report += "## Detailed Last 10 Matches\n\n"
            report += "| Date | Opponent | Home/Away | Score | Result |\n"
            report += "|------|----------|-----------|-------|--------|\n"
            
            for _, match in team_matches.iterrows():
                if match['home_team_name'] == team_name:
                    opponent = match['away_team_name']
                    home_away = "Home"
                    team_score = match['home_points']
                    opponent_score = match['away_points']
                    result = "W" if match['home_win'] else "L"
                else:
                    opponent = match['home_team_name']
                    home_away = "Away"
                    team_score = match['away_points']
                    opponent_score = match['home_points']
                    result = "W" if match['away_win'] else "L"
                
                score = f"{team_score}-{opponent_score}"
                date = match['date'].strftime('%Y-%m-%d') if hasattr(match['date'], 'strftime') else str(match['date'])
                
                report += f"| {date} | {opponent} | {home_away} | {score} | {result} |\n"
        
        return report
    
    def create_players_report(self, team_name: str, players_data: List[Dict]) -> str:
        """Create players report"""
        if not players_data:
            return f"# Player Statistics: {team_name}\n\nNo player data available"
        
        report = f"# Player Statistics: {team_name}\n\n"
        report += "## Top 10 Players by Efficiency\n\n"
        report += "| Player | Pos | GP | PTS | REB | AST | STL | BLK | EFF |\n"
        report += "|--------|-----|----|-----|-----|-----|-----|-----|-----|\n"
        
        for player in players_data:
            report += f"| {player['name']} | {player['position']} | {player['games_played']} | "
            report += f"{player['points']:.1f} | {player['rebounds']:.1f} | {player['assists']:.1f} | "
            report += f"{player['steals']:.1f} | {player['blocks']:.1f} | {player['efficiency']:.1f} |\n"
        
        return report
    
    def create_all_stat_file(self, match: Dict, h2h_data: Dict, home_last10: Dict, 
                            away_last10: Dict, home_players: List[Dict], away_players: List[Dict],
                            prediction_data: Dict) -> str:
        """Create comprehensive all_stat file with ALL FULL DATA"""
        home_team = match['home_team']
        away_team = match['away_team']
        date = match['date']
        venue = match['venue']
        time = match['time']
        
        all_stat = f"# ALL STAT REPORT - COMPLETE DATA\n\n"
        all_stat += f"**Match**: {home_team} vs {away_team}\n"
        all_stat += f"**Date**: {date}\n"
        all_stat += f"**Venue**: {venue}\n"
        all_stat += f"**Time**: {time}\n\n"
        
        # Prediction data
        if prediction_data:
            all_stat += "## PREDICTION\n\n"
            all_stat += f"**Predicted Winner**: {prediction_data['predicted_winner']}\n"
            all_stat += f"**Confidence**: {prediction_data['confidence']:.1%}\n"
            all_stat += f"**Home Win Probability**: {prediction_data['home_win_probability']:.1%}\n"
            all_stat += f"**Away Win Probability**: {prediction_data['away_win_probability']:.1%}\n"
            all_stat += f"**Predicted Total Points**: {prediction_data['predicted_total_points']:.0f}\n\n"
        
        # COMPLETE H2H DATA
        if h2h_data:
            all_stat += "## COMPLETE HEAD-TO-HEAD DATA\n\n"
            all_stat += f"**Total Games**: {h2h_data['games_count']}\n"
            all_stat += f"**{home_team}**: {h2h_data['home_wins']} wins ({h2h_data['home_win_rate']:.1%})\n"
            all_stat += f"**{away_team}**: {h2h_data['away_wins']} wins ({h2h_data['away_win_rate']:.1%})\n"
            all_stat += f"**Average Total Points**: {h2h_data['avg_total_points']:.1f}\n"
            all_stat += f"**Last Meeting**: {h2h_data['last_meeting']}\n"
            all_stat += f"**Last Winner**: {h2h_data['last_winner']}\n\n"
            
            # Get detailed H2H matches for complete data
            h2h_matches = self.matches_df[
                ((self.matches_df['home_team_name'] == home_team) & 
                 (self.matches_df['away_team_name'] == away_team)) |
                ((self.matches_df['home_team_name'] == away_team) & 
                 (self.matches_df['away_team_name'] == home_team))
            ].copy()
            
            if not h2h_matches.empty:
                h2h_matches = h2h_matches.sort_values('date', ascending=False)
                all_stat += "### ALL H2H MATCHES WITH SCORES\n\n"
                all_stat += "| Date | Home Team | Away Team | Home Score | Away Score | Winner | Total Points |\n"
                all_stat += "|------|-----------|-----------|------------|------------|--------|--------------|\n"
                
                for _, h2h_match in h2h_matches.iterrows():
                    home_team_name = h2h_match['home_team_name']
                    away_team_name = h2h_match['away_team_name']
                    home_score = h2h_match['home_points']
                    away_score = h2h_match['away_points']
                    winner = h2h_match['winner']
                    total_points = home_score + away_score
                    date = h2h_match['date'].strftime('%Y-%m-%d') if hasattr(h2h_match['date'], 'strftime') else str(h2h_match['date'])
                    
                    all_stat += f"| {date} | {home_team_name} | {away_team_name} | {home_score} | {away_score} | {winner} | {total_points} |\n"
                all_stat += "\n"
        
        # COMPLETE LAST 10 GAMES DATA
        all_stat += "## COMPLETE LAST 10 GAMES DATA\n\n"
        
        # Home team complete last 10
        if home_last10:
            all_stat += f"### {home_team} - COMPLETE LAST 10 GAMES\n\n"
            all_stat += f"**Record**: {home_last10['wins']}-{home_last10['losses']} ({home_last10['win_rate']:.1%})\n"
            all_stat += f"**Games Count**: {home_last10['games_count']}\n"
            all_stat += f"**Average Points For**: {home_last10['avg_points_for']:.1f}\n"
            all_stat += f"**Average Points Against**: {home_last10['avg_points_against']:.1f}\n"
            all_stat += f"**Average Margin**: {home_last10['avg_margin']:+.1f}\n"
            all_stat += f"**Last Game**: {home_last10['last_game_date']}\n\n"
            
            # Get detailed last 10 matches for home team
            home_matches = self.matches_df[
                (self.matches_df['home_team_name'] == home_team) |
                (self.matches_df['away_team_name'] == home_team)
            ].copy()
            
            if not home_matches.empty:
                home_matches = home_matches.sort_values('date', ascending=False).head(10)
                all_stat += "#### DETAILED LAST 10 MATCHES\n\n"
                all_stat += "| Date | Opponent | Home/Away | Score | Result |\n"
                all_stat += "|------|----------|-----------|-------|--------|\n"
                
                for _, match in home_matches.iterrows():
                    if match['home_team_name'] == home_team:
                        opponent = match['away_team_name']
                        home_away = "Home"
                        team_score = match['home_points']
                        opponent_score = match['away_points']
                        result = "W" if match['home_win'] else "L"
                    else:
                        opponent = match['home_team_name']
                        home_away = "Away"
                        team_score = match['away_points']
                        opponent_score = match['home_points']
                        result = "W" if match['away_win'] else "L"
                    
                    score = f"{team_score}-{opponent_score}"
                    date = match['date'].strftime('%Y-%m-%d') if hasattr(match['date'], 'strftime') else str(match['date'])
                    
                    all_stat += f"| {date} | {opponent} | {home_away} | {score} | {result} |\n"
                all_stat += "\n"
        
        # Away team complete last 10
        if away_last10:
            all_stat += f"### {away_team} - COMPLETE LAST 10 GAMES\n\n"
            all_stat += f"**Record**: {away_last10['wins']}-{away_last10['losses']} ({away_last10['win_rate']:.1%})\n"
            all_stat += f"**Games Count**: {away_last10['games_count']}\n"
            all_stat += f"**Average Points For**: {away_last10['avg_points_for']:.1f}\n"
            all_stat += f"**Average Points Against**: {away_last10['avg_points_against']:.1f}\n"
            all_stat += f"**Average Margin**: {away_last10['avg_margin']:+.1f}\n"
            all_stat += f"**Last Game**: {away_last10['last_game_date']}\n\n"
            
            # Get detailed last 10 matches for away team
            away_matches = self.matches_df[
                (self.matches_df['home_team_name'] == away_team) |
                (self.matches_df['away_team_name'] == away_team)
            ].copy()
            
            if not away_matches.empty:
                away_matches = away_matches.sort_values('date', ascending=False).head(10)
                all_stat += "#### DETAILED LAST 10 MATCHES\n\n"
                all_stat += "| Date | Opponent | Home/Away | Score | Result |\n"
                all_stat += "|------|----------|-----------|-------|--------|\n"
                
                for _, match in away_matches.iterrows():
                    if match['home_team_name'] == away_team:
                        opponent = match['away_team_name']
                        home_away = "Home"
                        team_score = match['home_points']
                        opponent_score = match['away_points']
                        result = "W" if match['home_win'] else "L"
                    else:
                        opponent = match['home_team_name']
                        home_away = "Away"
                        team_score = match['away_points']
                        opponent_score = match['home_points']
                        result = "W" if match['away_win'] else "L"
                    
                    score = f"{team_score}-{opponent_score}"
                    date = match['date'].strftime('%Y-%m-%d') if hasattr(match['date'], 'strftime') else str(match['date'])
                    
                    all_stat += f"| {date} | {opponent} | {home_away} | {score} | {result} |\n"
                all_stat += "\n"
        
        # COMPLETE PLAYER STATISTICS
        all_stat += "## COMPLETE PLAYER STATISTICS\n\n"
        
        if home_players:
            all_stat += f"### {home_team} - COMPLETE TOP 10 PLAYERS\n\n"
            all_stat += "| Player | Position | GP | PTS | REB | AST | STL | BLK | EFF |\n"
            all_stat += "|--------|----------|----|-----|-----|-----|-----|-----|-----|\n"
            
            for player in home_players:
                all_stat += f"| {player['name']} | {player['position']} | {player['games_played']} | "
                all_stat += f"{player['points']:.1f} | {player['rebounds']:.1f} | {player['assists']:.1f} | "
                all_stat += f"{player['steals']:.1f} | {player['blocks']:.1f} | {player['efficiency']:.1f} |\n"
            all_stat += "\n"
        
        if away_players:
            all_stat += f"### {away_team} - COMPLETE TOP 10 PLAYERS\n\n"
            all_stat += "| Player | Position | GP | PTS | REB | AST | STL | BLK | EFF |\n"
            all_stat += "|--------|----------|----|-----|-----|-----|-----|-----|-----|\n"
            
            for player in away_players:
                all_stat += f"| {player['name']} | {player['position']} | {player['games_played']} | "
                all_stat += f"{player['points']:.1f} | {player['rebounds']:.1f} | {player['assists']:.1f} | "
                all_stat += f"{player['steals']:.1f} | {player['blocks']:.1f} | {player['efficiency']:.1f} |\n"
            all_stat += "\n"

        # Detailed player boxscores for Last 10 games per team
        all_stat += "### PLAYER BOXSCORES - LAST 10 GAMES\n\n"
        for team in [(home_team, "Home"), (away_team, "Away")]:
            tname, label = team
            last10_df = self._build_players_last10(tname)['per_game']
            if last10_df.empty:
                all_stat += f"#### {tname} ({label}) - No player boxscores available for last 10\n\n"
                continue
            all_stat += f"#### {tname} ({label})\n\n"
            # Group by game_id and print a table per game
            if 'scheduled' in last10_df.columns:
                try:
                    last10_df = last10_df.sort_values('scheduled')
                except Exception:
                    pass
            for gid, gdf in last10_df.groupby('game_id'):
                game_date = ''
                if 'scheduled' in gdf.columns and not gdf['scheduled'].isna().all():
                    try:
                        game_date = pd.to_datetime(gdf['scheduled'].iloc[0]).strftime('%Y-%m-%d')
                    except Exception:
                        game_date = str(gdf['scheduled'].iloc[0])
                # Determine opponent from home/away columns
                opponent = ''
                if 'home_team' in gdf.columns and 'away_team' in gdf.columns:
                    ht = str(gdf['home_team'].iloc[0])
                    at = str(gdf['away_team'].iloc[0])
                    opponent = at if ht == tname else ht
                all_stat += f"- Game {gid} | Date: {game_date} | Opponent: {opponent}\n\n"
                all_stat += "| Player | MIN | PTS | REB | AST | STL | BLK | TOV | FG% | 3P% | FT% |\n"
                all_stat += "|--------|-----|-----|-----|-----|-----|-----|-----|-----|-----|-----|\n"
                def fmt(v):
                    try:
                        return f"{float(v):.1f}"
                    except Exception:
                        return str(v)
                for _, row in gdf.iterrows():
                    all_stat += (
                        f"| {row.get('player_name','')} | {row.get('minutes','')} | {fmt(row.get('points',0))} | {fmt(row.get('rebounds',0))} | "
                        f"{fmt(row.get('assists',0))} | {fmt(row.get('steals',0))} | {fmt(row.get('blocks',0))} | {fmt(row.get('turnovers',0))} | "
                        f"{fmt(row.get('field_goal_percentage',0))} | {fmt(row.get('three_point_percentage',0))} | {fmt(row.get('free_throw_percentage',0))} |\n"
                    )
                all_stat += "\n"

        # Detailed player boxscores for H2H games between the two teams
        all_stat += "### PLAYER BOXSCORES - H2H MATCHES\n\n"
        for tname, opp in [(home_team, away_team), (away_team, home_team)]:
            h2h_df = self._build_players_h2h_games(tname, opp)
            if h2h_df.empty:
                all_stat += f"#### {tname} vs {opp} - No player boxscores available\n\n"
                continue
            all_stat += f"#### {tname} vs {opp}\n\n"
            if 'scheduled' in h2h_df.columns:
                try:
                    h2h_df = h2h_df.sort_values('scheduled')
                except Exception:
                    pass
            for gid, gdf in h2h_df.groupby('game_id'):
                game_date = ''
                if 'scheduled' in gdf.columns and not gdf['scheduled'].isna().all():
                    try:
                        game_date = pd.to_datetime(gdf['scheduled'].iloc[0]).strftime('%Y-%m-%d')
                    except Exception:
                        game_date = str(gdf['scheduled'].iloc[0])
                all_stat += f"- Game {gid} | Date: {game_date}\n\n"
                all_stat += "| Player | MIN | PTS | REB | AST | STL | BLK | TOV | FG% | 3P% | FT% |\n"
                all_stat += "|--------|-----|-----|-----|-----|-----|-----|-----|-----|-----|-----|\n"
                def fmt2(v):
                    try:
                        return f"{float(v):.1f}"
                    except Exception:
                        return str(v)
                # Only rows where 'team' == tname
                gdf_team = self._filter_df_by_team(gdf, tname)
                for _, row in gdf_team.iterrows():
                    all_stat += (
                        f"| {row.get('player_name','')} | {row.get('minutes','')} | {fmt2(row.get('points',0))} | {fmt2(row.get('rebounds',0))} | "
                        f"{fmt2(row.get('assists',0))} | {fmt2(row.get('steals',0))} | {fmt2(row.get('blocks',0))} | {fmt2(row.get('turnovers',0))} | "
                        f"{fmt2(row.get('field_goal_percentage',0))} | {fmt2(row.get('three_point_percentage',0))} | {fmt2(row.get('free_throw_percentage',0))} |\n"
                    )
                all_stat += "\n"
        
        all_stat += "---\n"
        all_stat += "*This report contains ALL COMPLETE DATA from h2h_report.md, last10_home.md, last10_away.md, players_home.md, and players_away.md*\n"
        
        return all_stat
    
    def create_match_report(self, match: Dict):
        """Create complete match report folder with all files"""
        folder_name = self.create_match_folder_name(match)
        match_dir = self.reports_dir / folder_name
        match_dir.mkdir(exist_ok=True)
        
        logger.info(f"Creating report for {match['home_team']} vs {match['away_team']}")
        
        # Get data for this match
        h2h_data = self.get_h2h_data(match['home_team'], match['away_team'])
        home_last10 = self.get_last10_data(match['home_team'])
        away_last10 = self.get_last10_data(match['away_team'])
        home_players = self.get_player_stats(match['home_team'])
        away_players = self.get_player_stats(match['away_team'])
        prediction_data = self.get_prediction_data(match['home_team'], match['away_team'])
        
        # Create H2H report
        h2h_report = self.create_h2h_report(match, h2h_data)
        h2h_file = match_dir / "h2h_report.md"
        with open(h2h_file, 'w', encoding='utf-8') as f:
            f.write(h2h_report)
        logger.info(f"Created H2H report: {h2h_file}")
        
        # Create last10 reports
        home_last10_report = self.create_last10_report(match['home_team'], home_last10)
        home_last10_file = match_dir / "last10_home.md"
        with open(home_last10_file, 'w', encoding='utf-8') as f:
            f.write(home_last10_report)
        logger.info(f"Created home last10 report: {home_last10_file}")
        
        away_last10_report = self.create_last10_report(match['away_team'], away_last10)
        away_last10_file = match_dir / "last10_away.md"
        with open(away_last10_file, 'w', encoding='utf-8') as f:
            f.write(away_last10_report)
        logger.info(f"Created away last10 report: {away_last10_file}")
        
        # Create players last-10 CSV reports (per-player aggregate and per-game detailed)
        home_last10_players = self._build_players_last10(match['home_team'])
        home_safe = match['home_team'].replace(' ', '_')
        if not home_last10_players['per_player'].empty:
            home_last10_players['per_player'].to_csv(match_dir / f'players_last10_{home_safe}.csv', index=False)
        if not home_last10_players['per_game'].empty:
            home_last10_players['per_game'].to_csv(match_dir / f'players_last10_{home_safe}_games.csv', index=False)
        logger.info(f"Created home players last-10 CSVs in: {match_dir}")
        
        away_last10_players = self._build_players_last10(match['away_team'])
        away_safe = match['away_team'].replace(' ', '_')
        if not away_last10_players['per_player'].empty:
            away_last10_players['per_player'].to_csv(match_dir / f'players_last10_{away_safe}.csv', index=False)
        if not away_last10_players['per_game'].empty:
            away_last10_players['per_game'].to_csv(match_dir / f'players_last10_{away_safe}_games.csv', index=False)
        logger.info(f"Created away players last-10 CSVs in: {match_dir}")

        # Create H2H per-game player CSVs for both teams
        h2h_games_df = self._build_players_h2h_games(match['home_team'], match['away_team'])
        if not h2h_games_df.empty:
            # Filter rows by robust team alias logic (like players_last*)
            home_rows = self._filter_df_by_team(h2h_games_df, match['home_team'])
            away_rows = self._filter_df_by_team(h2h_games_df, match['away_team'])
            if not home_rows.empty:
                home_rows.to_csv(match_dir / f'players_h2h_{home_safe}.csv', index=False)
            if not away_rows.empty:
                away_rows.to_csv(match_dir / f'players_h2h_{away_safe}.csv', index=False)
            logger.info(f"Created H2H players CSVs in: {match_dir}")
        
        # Create all_stat file
        all_stat_content = self.create_all_stat_file(
            match, h2h_data, home_last10, away_last10, 
            home_players, away_players, prediction_data
        )
        all_stat_file = match_dir / "all_stat.md"
        with open(all_stat_file, 'w', encoding='utf-8') as f:
            f.write(all_stat_content)
        logger.info(f"Created all_stat file: {all_stat_file}")
        
        logger.info(f"Created complete report in {match_dir}")
        return match_dir
    
    def create_all_reports(self):
        """Create reports for all upcoming matches"""
        upcoming_matches = self.create_upcoming_matches_list()
        
        created_reports = []
        for match in upcoming_matches:
            try:
                report_dir = self.create_match_report(match)
                created_reports.append(report_dir)
            except Exception as e:
                logger.error(f"Failed to create report for {match['home_team']} vs {match['away_team']}: {e}")
        
        logger.info(f"Successfully created {len(created_reports)} match reports")
        return created_reports

def main():
    """Main execution function"""
    print("[REPORTS] Creating Upcoming Match Reports")
    print("=" * 60)
    
    generator = UpcomingMatchReportGenerator()
    
    try:
        created_reports = generator.create_all_reports()
        
        print(f"\n[SUCCESS] Created {len(created_reports)} match reports!")
        print(f"[SAVE] Reports saved to: {generator.reports_dir}")
        
        print("\n[INFO] Created Reports:")
        for report_dir in created_reports:
            print(f"  - {report_dir.name}")
        
        print(f"\n[INFO] Each report contains:")
        print("  - h2h_report.md (Head-to-Head analysis)")
        print("  - last10_home.md (Home team last 10 games)")
        print("  - last10_away.md (Away team last 10 games)")
        print("  - players_home.md (Home team player stats)")
        print("  - players_away.md (Away team player stats)")
        print("  - all_stat.md (Comprehensive summary)")
        
    except Exception as e:
        print(f"[ERROR] Failed to create reports: {e}")
        return False
    
    return True

if __name__ == "__main__":
    success = main()
    if success:
        print("\n[SUCCESS] All match reports created successfully!")
    else:
        print("\n[ERROR] Failed to create match reports")
