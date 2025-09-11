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
from typing import Dict, List, Optional, Any, Tuple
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
        # Load real per-game player stats (replaces fake data)
        self.player_game_df = self._load_data("data/player_stats/wnba_player_stats.parquet")
        
        # Lazy import holder for Sportradar fetcher
        self._sportradar_fetcher = None
        
        # Lazy import holder for TheOddsAPI client
        self._odds_client = None
        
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
                
                # Find not-started games for next 3 days (strict future)
                target_dates = [today, tomorrow, day_after_tomorrow]
                target_dates_str = [d.strftime('%Y-%m-%d') for d in target_dates]
                for game in games:
                    status = (game.get('status') or '').lower()
                    if status not in ['scheduled', 'not_started', 'created']:
                        continue
                    scheduled_str = game.get('scheduled', '')
                    try:
                        scheduled_dt = datetime.fromisoformat(scheduled_str.replace('Z', '+00:00'))
                        scheduled_date_str = scheduled_dt.strftime('%Y-%m-%d')
                        # accept only if within next 3 days and strictly in the future vs now
                        if scheduled_date_str in target_dates_str and scheduled_dt > datetime.now(scheduled_dt.tzinfo):
                            upcoming_matches.append({
                                'date': scheduled_date_str,
                                'home_team': game['home']['name'],
                                'away_team': game['away']['name'],
                                'venue': game.get('venue', {}).get('name', 'Unknown Venue'),
                                'time': scheduled_dt.isoformat(),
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
                # Check if we have the minimum required fields
                required = ['team1', 'team2']
                if any(k not in h2h for k in required):
                    logger.warning(f"H2H data missing required fields: {required}")
                    h2h = None
                elif 'games_count' not in h2h or h2h.get('games_count', 0) == 0:
                    logger.warning("H2H data missing games_count, will recompute from matches")
                    h2h = None
                elif 'team1_wins' not in h2h or 'team2_wins' not in h2h:
                    logger.warning("H2H data missing win counts, will recompute from matches")
                    h2h = None
                
                # If we have valid H2H data, use it
                if h2h is not None:
                    try:
                        games_count = int(h2h.get('games_count', 0))
                        t1_wins = int(h2h.get('team1_wins', 0))
                        t2_wins = int(h2h.get('team2_wins', 0))
                        t1_rate = float(h2h.get('team1_win_rate', t1_wins / games_count if games_count else 0.0))
                        t2_rate = float(h2h.get('team2_win_rate', t2_wins / games_count if games_count else 0.0))

                        if h2h['team1'] == home_team:
                            home_wins = t1_wins
                            away_wins = t2_wins
                            home_win_rate = t1_rate
                            away_win_rate = t2_rate
                        else:
                            home_wins = t2_wins
                            away_wins = t1_wins
                            home_win_rate = t2_rate
                            away_win_rate = t1_rate

                        return {
                            'games_count': games_count,
                            'home_wins': home_wins,
                            'away_wins': away_wins,
                            'home_win_rate': home_win_rate,
                            'away_win_rate': away_win_rate,
                            'avg_total_points': float(h2h.get('avg_total_points', 0.0)),
                            'last_meeting': h2h.get('last_meeting', ''),
                            'last_winner': h2h.get('last_meeting_winner', '')
                        }
                    except Exception as e:
                        logger.warning(f"Error processing H2H data: {e}, falling back to matches_df")
                        h2h = None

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
        
        # Check if required fields exist, fallback to matches_df if not
        required_fields = ['games_count', 'wins', 'losses', 'win_rate']
        if any(field not in team for field in required_fields):
            logger.warning(f"Last10 data missing required fields for {team_name}, will recompute from matches")
            return self._compute_last10_from_matches(team_name)
        
        try:
            return {
                'games_count': int(team['games_count']),
                'wins': int(team['wins']),
                'losses': int(team['losses']),
                'win_rate': float(team['win_rate']),
                'avg_points_for': float(team.get('avg_points_for', 0.0)),
                'avg_points_against': float(team.get('avg_points_against', 0.0)),
                'avg_margin': float(team.get('avg_margin', 0.0)),
                'last_game_date': team.get('last_game_date', '')
            }
        except Exception as e:
            logger.warning(f"Error processing last10 data for {team_name}: {e}, falling back to matches_df")
            return self._compute_last10_from_matches(team_name)
    
    def _compute_last10_from_matches(self, team_name: str) -> Dict:
        """Compute last 10 games data from matches_df"""
        if self.matches_df.empty:
            return {}
        
        team_matches = self.matches_df[
            (self.matches_df['home_team_name'] == team_name) |
            (self.matches_df['away_team_name'] == team_name)
        ].copy()
        
        if team_matches.empty:
            return {}
        
        # Sort by date and take last 10
        try:
            team_matches['date'] = pd.to_datetime(team_matches['date'])
            team_matches = team_matches.sort_values('date', ascending=False).head(10)
        except Exception:
            team_matches = team_matches.head(10)
        
        games_count = len(team_matches)
        if games_count == 0:
            return {}
        
        wins = 0
        total_points_for = 0
        total_points_against = 0
        
        for _, match in team_matches.iterrows():
            if match['home_team_name'] == team_name:
                team_points = match['home_points']
                opponent_points = match['away_points']
                if match['home_win']:
                    wins += 1
            else:
                team_points = match['away_points']
                opponent_points = match['home_points']
                if match['away_win']:
                    wins += 1
            
            total_points_for += team_points if pd.notna(team_points) else 0
            total_points_against += opponent_points if pd.notna(opponent_points) else 0
        
        losses = games_count - wins
        win_rate = wins / games_count if games_count else 0.0
        avg_points_for = total_points_for / games_count if games_count else 0.0
        avg_points_against = total_points_against / games_count if games_count else 0.0
        avg_margin = avg_points_for - avg_points_against
        
        # Get last game date
        last_game_date = team_matches.iloc[0]['date'].strftime('%Y-%m-%d') if hasattr(team_matches.iloc[0]['date'], 'strftime') else str(team_matches.iloc[0]['date'])
        
        return {
            'games_count': games_count,
            'wins': wins,
            'losses': losses,
            'win_rate': win_rate,
            'avg_points_for': avg_points_for,
            'avg_points_against': avg_points_against,
            'avg_margin': avg_margin,
            'last_game_date': last_game_date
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
    
    def _expand_team_name(self, team_name: str) -> str:
        """Expand team abbreviation to full name using canonical system mapping first."""
        try:
            from src.utils import canonical_team_name  # local import to avoid heavy imports on module load
            canon = canonical_team_name(team_name)
            if canon:
                return canon
        except Exception:
            pass
        # Fallback to local map if canonical not available
        abbreviation_to_full = {
            'Sun': 'Connecticut Sun',
            'Mercury': 'Phoenix Mercury',
            'Liberty': 'New York Liberty',
            'Sky': 'Chicago Sky',
            'Dream': 'Atlanta Dream',
            'Fever': 'Indiana Fever',
            'Mystics': 'Washington Mystics',
            'Sparks': 'Los Angeles Sparks',
            'Aces': 'Las Vegas Aces',
            'Storm': 'Seattle Storm',
            'Lynx': 'Minnesota Lynx',
            'Wings': 'Dallas Wings',
            'Valkyries': 'Golden State Valkyries'
        }
        return abbreviation_to_full.get(team_name, team_name)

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
        # Prefer reading pre-generated CSV if available to avoid API calls (prevents 429)
        try:
            folder_name = self.create_match_folder_name({'home_team': aliases['full'], 'away_team': aliases['full'], 'date': ''})
        except Exception:
            folder_name = None
        # Try both possible current report folder (if set during create_match_report) and generic by team
        per_game_df = pd.DataFrame()
        have_csv = False
        per_player_df = pd.DataFrame()
        try:
            # Look for any existing CSV in reports/upcoming/* matching team
            import glob
            pattern = str(self.reports_dir / f"**/players_last10_{aliases['full'].replace(' ', '_')}_games.csv")
            matches = glob.glob(pattern, recursive=True)
            if matches:
                per_game_df = pd.read_csv(matches[-1])
                have_csv = not per_game_df.empty
        except Exception:
            pass
        if have_csv:
            # Build per-player aggregate from CSV
            df = per_game_df.copy()
        else:
            game_ids = self._get_last10_game_ids_for_team(team_name)
            if not game_ids:
                return { 'per_game': pd.DataFrame(), 'per_player': pd.DataFrame() }
            # Ensure player rows exist for these games (may hit API)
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
        if have_csv:
            per_game = df[mask_team].copy()
        else:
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
        """Return per-game player rows for ALL games between team_name and opponent_name.

        Implementation note: we include all player rows for the identified H2H game_ids
        without additional team-name token filtering to avoid accidental drops.
        """
        if self.matches_df.empty:
            return pd.DataFrame()
        # Prefer existing CSV to avoid API calls
        try:
            import glob
            pattern = str(self.reports_dir / f"**/players_h2h_{team_name.replace(' ', '_')}.csv")
            matches = glob.glob(pattern, recursive=True)
            if matches:
                pre_df = pd.read_csv(matches[-1])
                if not pre_df.empty:
                    return pre_df
        except Exception:
            pass
        h2h_matches = self.matches_df[
            ((self.matches_df['home_team_name'] == team_name) & (self.matches_df['away_team_name'] == opponent_name)) |
            ((self.matches_df['home_team_name'] == opponent_name) & (self.matches_df['away_team_name'] == team_name))
        ].copy()
        if h2h_matches.empty or 'game_id' not in h2h_matches.columns:
            return pd.DataFrame()
        game_ids = h2h_matches['game_id'].astype(str).tolist()
        self._ensure_player_game_rows(game_ids)
        if self.player_game_df.empty or 'game_id' not in self.player_game_df.columns:
            return pd.DataFrame()
        df = self.player_game_df.copy()
        df['game_id'] = df['game_id'].astype(str)
        matchup_df = df[df['game_id'].isin(game_ids)].copy()
        if 'scheduled' in matchup_df.columns:
            try:
                matchup_df['scheduled'] = pd.to_datetime(matchup_df['scheduled'])
            except Exception:
                pass
        sort_cols = ['scheduled'] if 'scheduled' in matchup_df.columns else (['game_id'])
        matchup_df = matchup_df.sort_values(sort_cols, ascending=True)
        return matchup_df

    def _build_players_h2h_from_cached(self, team_name: str, opponent_name: str) -> pd.DataFrame:
        """Same as _build_players_h2h_games but DOES NOT fetch; uses only cached self.player_game_df."""
        if self.matches_df.empty or self.player_game_df.empty:
            return pd.DataFrame()
        h2h_matches = self.matches_df[
            ((self.matches_df['home_team_name'] == team_name) & (self.matches_df['away_team_name'] == opponent_name)) |
            ((self.matches_df['home_team_name'] == opponent_name) & (self.matches_df['away_team_name'] == team_name))
        ].copy()
        if h2h_matches.empty or 'game_id' not in h2h_matches.columns:
            return pd.DataFrame()
        game_ids = set(h2h_matches['game_id'].astype(str).tolist())
        df = self.player_game_df.copy()
        if 'game_id' not in df.columns:
            return pd.DataFrame()
        df['game_id'] = df['game_id'].astype(str)
        matchup_df = df[df['game_id'].isin(game_ids)].copy()
        if 'scheduled' in matchup_df.columns:
            try:
                matchup_df['scheduled'] = pd.to_datetime(matchup_df['scheduled'])
            except Exception:
                pass
        sort_cols = ['scheduled'] if 'scheduled' in matchup_df.columns else (['game_id'])
        matchup_df = matchup_df.sort_values(sort_cols, ascending=True)
        return matchup_df

    def _ensure_player_game_rows(self, game_ids: List[str], bypass_cache: bool = False) -> None:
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
                # Try fetch by provided game_id; on 404 it may resolve real id via schedule
                # Provide fallback date and team names when available for resolution
                fallback_date = None
                fallback_home = None
                fallback_away = None
                try:
                    # Attempt to infer date and teams from matches_df
                    if not self.matches_df.empty and 'game_id' in self.matches_df.columns:
                        row = self.matches_df[self.matches_df['game_id'].astype(str) == str(gid)].head(1)
                        if not row.empty:
                            if 'scheduled' in row.columns:
                                try:
                                    dt = pd.to_datetime(row.iloc[0].get('scheduled'))
                                    fallback_date = dt.strftime('%Y-%m-%d')
                                except Exception:
                                    pass
                            fallback_home = row.iloc[0].get('home_team_name') or None
                            fallback_away = row.iloc[0].get('away_team_name') or None
                except Exception:
                    pass

                data = self._sportradar_fetcher.fetch_game_boxscore(
                    gid,
                    bypass_cache=bypass_cache,
                    fallback_date=fallback_date,
                    fallback_home_team=fallback_home,
                    fallback_away_team=fallback_away
                )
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
        
        # Check if required fields exist
        required_fields = ['total_games', 'wins', 'losses', 'win_rate']
        if any(field not in team for field in required_fields):
            logger.warning(f"Team performance data missing required fields for {team_name}")
            return {}
        
        try:
            return {
                'total_games': int(team['total_games']),
                'wins': int(team['wins']),
                'losses': int(team['losses']),
                'win_rate': float(team['win_rate']),
                'avg_points_for': float(team.get('avg_points_for', 0.0)),
                'avg_points_against': float(team.get('avg_points_against', 0.0)),
                'avg_margin': float(team.get('avg_margin', 0.0))
            }
        except Exception as e:
            logger.warning(f"Error processing team performance data for {team_name}: {e}")
            return {}
    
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
        
        # Check if required fields exist
        required_fields = ['predicted_winner', 'confidence', 'home_win_probability', 'away_win_probability']
        if any(field not in pred for field in required_fields):
            logger.warning(f"Prediction data missing required fields for {home_team} vs {away_team}")
            return {}
        
        try:
            return {
                'predicted_winner': str(pred['predicted_winner']),
                'confidence': float(pred['confidence']),
                'home_win_probability': float(pred['home_win_probability']),
                'away_win_probability': float(pred['away_win_probability']),
                'predicted_total_points': float(pred.get('predicted_total_points', 0.0))
            }
        except Exception as e:
            logger.warning(f"Error processing prediction data for {home_team} vs {away_team}: {e}")
            return {}
    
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
                            prediction_data: Dict, odds_data: Dict = None) -> str:
        """Create comprehensive all_stat file with ALL FULL DATA"""
        home_team = match['home_team']
        away_team = match['away_team']
        date = match['date']
        venue = match['venue']
        time = match['time']
        
        # MINIMAL HEADER + merge other report files into all_stat
        minimal_all_stat = f"# ALL STAT\n\n"
        minimal_all_stat += f"Match: {home_team} vs {away_team}\n"
        minimal_all_stat += f"Date: {date}\n"
        minimal_all_stat += f"Venue: {venue}\n"
        minimal_all_stat += f"Time: {time}\n"
        if odds_data and odds_data.get('bookmakers'):
            # Show lowest decimal odds per side from live API (no cache for upcoming)
            lowest_home_val = None
            lowest_home_bm = None
            highest_home_val = None
            highest_home_bm = None
            lowest_away_val = None
            lowest_away_bm = None
            highest_away_val = None
            highest_away_bm = None
            for bm in odds_data.get('bookmakers', []) or []:
                ml = bm.get('moneyline') or {}
                # Home
                try:
                    hv = float(ml.get('home')) if ml.get('home') is not None else None
                except Exception:
                    hv = None
                if hv is not None:
                    if lowest_home_val is None or hv < lowest_home_val:
                        lowest_home_val = hv
                        lowest_home_bm = bm.get('bookmaker')
                    if highest_home_val is None or hv > highest_home_val:
                        highest_home_val = hv
                        highest_home_bm = bm.get('bookmaker')
                # Away
                try:
                    av = float(ml.get('away')) if ml.get('away') is not None else None
                except Exception:
                    av = None
                if av is not None:
                    if lowest_away_val is None or av < lowest_away_val:
                        lowest_away_val = av
                        lowest_away_bm = bm.get('bookmaker')
                    if highest_away_val is None or av > highest_away_val:
                        highest_away_val = av
                        highest_away_bm = bm.get('bookmaker')
            if lowest_home_val is not None:
                minimal_all_stat += f"\nLowest {home_team} Moneyline (live): {lowest_home_val} ({lowest_home_bm})\n"
            if lowest_away_val is not None:
                minimal_all_stat += f"Lowest {away_team} Moneyline (live): {lowest_away_val} ({lowest_away_bm})\n"
            # Diagnostic lines (not required for users but help verify range integrity); keep compact
            if highest_home_val is not None:
                minimal_all_stat += f"Home moneyline range: {lowest_home_val}–{highest_home_val}\n"
            if highest_away_val is not None:
                minimal_all_stat += f"Away moneyline range: {lowest_away_val}–{highest_away_val}\n"

        # Aggregate existing files into the all_stat content
        from pathlib import Path as _Path
        match_dir = self.reports_dir / f"{home_team.replace(' ', '_')}_vs_{away_team.replace(' ', '_')}_{date}"
        content_parts: List[str] = [minimal_all_stat, "\n---\n"]

        # Append H2H report
        h2h_path = match_dir / "h2h_report.md"
        if h2h_path.exists():
            try:
                content_parts.append("## H2H REPORT\n\n")
                content_parts.append(h2h_path.read_text(encoding='utf-8'))
                content_parts.append("\n")
            except Exception:
                pass

        # Append last10 reports
        for name, title in [("last10_home.md", "LAST 10 - HOME"), ("last10_away.md", "LAST 10 - AWAY")]:
            p = match_dir / name
            if p.exists():
                try:
                    content_parts.append(f"## {title}\n\n")
                    content_parts.append(p.read_text(encoding='utf-8'))
                    content_parts.append("\n")
                except Exception:
                    pass

        # Append roster check if present
        roster_path = match_dir / "roster_check.md"
        if roster_path.exists():
            try:
                content_parts.append("## LIVE ROSTERS & AVAILABILITY (ESPN)\n\n")
                content_parts.append(roster_path.read_text(encoding='utf-8'))
                content_parts.append("\n")
            except Exception:
                pass

        # Helper to append CSV as markdown table
        def _csv_to_md(path: _Path, section_title: str) -> Optional[str]:
            try:
                import pandas as _pd
                df = _pd.read_csv(path)
                if df.empty:
                    return None
                # If this is a players_* CSV, project to the compact field set
                if 'players_' in str(path.name).lower():
                    # Mapping from available column names to desired output header
                    # Updated for real per-game data structure
                    column_preferences: List[Tuple[List[str], str]] = [
                        (['player_name', 'name', 'full_name'], 'Player'),
                        (['minutes', 'min'], 'MIN'),
                        (['points', 'pts'], 'PTS'),
                        (['rebounds', 'reb', 'total_rebounds'], 'REB'),
                        (['assists', 'ast'], 'AST'),
                        (['steals', 'stl'], 'STL'),
                        (['blocks', 'blk'], 'BLK'),
                        (['turnovers', 'tov', 'to'], 'TO'),
                        (['field_goal_percentage', 'field_goals_pct', 'fg_pct', 'fg%'], 'FG%'),
                        (['three_point_percentage', 'three_pointers_pct', '3p_pct', '3p%'], '3P%'),
                        (['free_throw_percentage', 'free_throws_pct', 'ft_pct', 'ft%'], 'FT%'),
                    ]
                    selected_cols: List[str] = []
                    headers: List[str] = []
                    lower_cols = {c.lower(): c for c in df.columns}
                    for aliases, header in column_preferences:
                        found = None
                        for alias in aliases:
                            if alias.lower() in lower_cols:
                                found = lower_cols[alias.lower()]
                                break
                        if found is not None:
                            selected_cols.append(found)
                            headers.append(header)
                    if selected_cols:
                        df = df[selected_cols]
                        # Helper to detect non-empty activity rows
                        def _has_activity(row) -> bool:
                            for i, c in enumerate(df.columns):
                                h = headers[i]
                                if h == 'Player':
                                    continue
                                v = row[c]
                                # Minutes field special case
                                if h == 'MIN':
                                    if isinstance(v, str) and v.strip() not in ('', '0:00', '00:00', '0'):
                                        return True
                                    try:
                                        if float(v) != 0.0:
                                            return True
                                    except Exception:
                                        pass
                                    continue
                                # Numeric metrics
                                try:
                                    if isinstance(v, str) and v.strip() == '':
                                        continue
                                    if float(v) != 0.0:
                                        return True
                                except Exception:
                                    # Non-numeric and not minutes
                                    if str(v).strip() not in ('', '0', '0.0'):
                                        return True
                            return False
                        md = [f"## {section_title}", ""]
                        md.append("| " + " | ".join(headers) + " |")
                        md.append("|" + "|".join(["---"] * len(headers)) + "|")
                        # format percentages and numbers nicely
                        def _fmt(v, col_name: str) -> str:
                            try:
                                if any(h in ['FG%', '3P%', 'FT%'] for h in [col_name]):
                                    f = float(v)
                                    return f"{f:.1%}" if f <= 1.0 else f"{f:.1f}%"
                                if isinstance(v, str):
                                    return v
                                f = float(v)
                                # minutes keep as-is if string like '28:35'
                                return f"{f:.1f}" if not col_name in ['Player', 'MIN'] else str(v)
                            except Exception:
                                return str(v)
                        for _, row in df.iterrows():
                            if not _has_activity(row):
                                continue
                            md.append("| " + " | ".join(_fmt(row[c], headers[i]) for i, c in enumerate(df.columns)) + " |")
                        md.append("")
                        return "\n".join(md)
                # Default: dump full CSV as table
                md = [f"## {section_title}", ""]
                md.append("| " + " | ".join(map(str, df.columns)) + " |")
                md.append("|" + "|".join(["---"] * len(df.columns)) + "|")
                for _, row in df.iterrows():
                    md.append("| " + " | ".join(map(lambda v: str(v), row.values)) + " |")
                md.append("")
                return "\n".join(md)
            except Exception:
                return None

        # Render per-game player CSV: group by game and print game header (date, opponent, score), then compact player table
        def _render_players_games_csv(path: _Path, section_title: str, team_name: str) -> Optional[str]:
            try:
                import pandas as _pd
                df = _pd.read_csv(path)
                if df.empty:
                    return None
                # Normalize columns
                cols = {c.lower(): c for c in df.columns}
                get = lambda *names: next((cols[n] for n in names if n in cols), None)
                col_game = get('game_id')
                col_sched = get('scheduled', 'date')
                col_home = get('home_team')
                col_away = get('away_team')
                col_home_pts = get('home_points', 'home_score')
                col_away_pts = get('away_points', 'away_score')
                col_team = get('team')
                # Prepare header
                out: List[str] = [f"## {section_title}", ""]
                if not col_game or not col_home or not col_away:
                    # Fallback to flat table
                    out.append(_csv_to_md(path, section_title) or '')
                    return "\n".join(out)
                # Iterate by game
                for gid, gdf in df.groupby(col_game):
                    # Determine date
                    date_str = ''
                    if col_sched and not gdf[col_sched].isna().all():
                        try:
                            import pandas as _pd
                            date_str = _pd.to_datetime(gdf[col_sched].iloc[0]).strftime('%Y-%m-%d')
                        except Exception:
                            date_str = str(gdf[col_sched].iloc[0])
                    home = str(gdf[col_home].iloc[0]) if col_home else ''
                    away = str(gdf[col_away].iloc[0]) if col_away else ''
                    # Opponent - use robust team name matching
                    aliases = self._team_aliases(team_name)
                    team_full = aliases['full'].lower()
                    team_short = aliases['short'].lower()
                    team_acr = aliases['acronym'].lower()
                    
                    # Check if home team matches our team (using aliases)
                    home_matches = (
                        home.lower() == team_full or
                        home.lower() == team_short or
                        home.lower() == team_acr or
                        home.lower() == team_name.lower()
                    )
                    
                    # Opponent is the other team
                    opponent = away if home_matches else home
                    
                    # Expand team abbreviations to full names for display
                    opponent = self._expand_team_name(opponent)
                    # Score
                    score = ''
                    if col_home_pts and col_away_pts:
                        try:
                            hp = int(gdf[col_home_pts].iloc[0])
                            ap = int(gdf[col_away_pts].iloc[0])
                            # Use the same home_matches logic for score calculation
                            score = f"{hp}-{ap}" if home_matches else f"{ap}-{hp}"
                        except Exception:
                            score = ''
                    out.append(f"### Game {date_str} vs {opponent}{' | Score: ' + score if score else ''}")
                    out.append("")
                    # Compact player columns selection (reuse projection from _csv_to_md)
                    # Build projected dataframe
                    proj_prefs: List[Tuple[List[str], str]] = [
                        (['player_name', 'name', 'full_name'], 'Player'),
                        (['minutes', 'min'], 'MIN'),
                        (['field_goals_made', 'fgm'], 'FGM'),
                        (['field_goals_att', 'field_goals_attempted', 'fga'], 'FGA'),
                        (['field_goals_pct', 'fg_pct', 'fg%'], 'FG%'),
                        (['three_points_made', '3pm', 'three_pts_made'], '3PM'),
                        (['free_throws_made', 'ftm'], 'FTM'),
                        (['rebounds', 'reb', 'total_rebounds'], 'REB'),
                        (['assists', 'ast'], 'AST'),
                        (['turnovers', 'tov', 'to'], 'TO'),
                        (['points', 'pts'], 'PTS'),
                    ]
                    lower_cols = {c.lower(): c for c in gdf.columns}
                    sel_cols: List[str] = []
                    headers: List[str] = []
                    for aliases, header in proj_prefs:
                        found = next((lower_cols[a] for a in aliases if a in lower_cols), None)
                        if found:
                            sel_cols.append(found)
                            headers.append(header)
                    if sel_cols:
                        tdf = gdf[sel_cols].copy()
                        # Drop rows without any activity across numeric fields and minutes
                        def _has_activity(row) -> bool:
                            for i, c in enumerate(tdf.columns):
                                h = headers[i]
                                if h == 'Player':
                                    continue
                                v = row[c]
                                if h == 'MIN':
                                    if isinstance(v, str) and v.strip() not in ('', '0:00', '00:00', '0'):
                                        return True
                                    try:
                                        if float(v) != 0.0:
                                            return True
                                    except Exception:
                                        pass
                                    continue
                                try:
                                    if isinstance(v, str) and v.strip() == '':
                                        continue
                                    if float(v) != 0.0:
                                        return True
                                except Exception:
                                    if str(v).strip() not in ('', '0', '0.0'):
                                        return True
                            return False
                        out.append("| " + " | ".join(headers) + " |")
                        out.append("|" + "|".join(['---'] * len(headers)) + "|")
                        def _fmt_cell(v, h: str) -> str:
                            try:
                                if h == 'FG%':
                                    f = float(v)
                                    return f"{f:.1%}" if f <= 1.0 else f"{f:.1f}%"
                                if isinstance(v, str):
                                    return v
                                f = float(v)
                                return f"{f:.1f}" if h not in ['Player', 'MIN'] else str(v)
                            except Exception:
                                return str(v)
                        for _, row in tdf.iterrows():
                            if not _has_activity(row):
                                continue
                            out.append("| " + " | ".join(_fmt_cell(row[c], headers[i]) for i, c in enumerate(tdf.columns)) + " |")
                        out.append("")
                return "\n".join(out)
            except Exception:
                return None

        # Append players_last10 CSVs (per_player and per_game) for both teams
        home_safe = home_team.replace(' ', '_')
        away_safe = away_team.replace(' ', '_')
        # Per-player aggregates as compact table
        for team_name, safe in [(home_team, home_safe), (away_team, away_safe)]:
            pp = match_dir / f"players_last10_{safe}.csv"
            if pp.exists():
                md = _csv_to_md(pp, f"PLAYERS LAST 10 (Per-Player) - {team_name}")
                if md:
                    content_parts.append(md)
            pg = match_dir / f"players_last10_{safe}_games.csv"
            if pg.exists():
                md = _render_players_games_csv(pg, f"PLAYERS LAST 10 (Per-Game) - {team_name}", team_name)
                if md:
                    content_parts.append(md)

        # Append players_h2h CSVs if present
        for team_name in [home_team, away_team]:
            p = match_dir / f"players_h2h_{team_name.replace(' ', '_')}.csv"
            if p.exists():
                # Prefer per-game rendering with game headers if the CSV is per-game
                md = _render_players_games_csv(p, f"PLAYERS H2H - {team_name}", team_name)
                if not md:
                    md = _csv_to_md(p, f"PLAYERS H2H - {team_name}")
                if md:
                    content_parts.append(md)

        # Append prediction file at the end
        pred_path = match_dir / "prediction.md"
        if pred_path.exists():
            try:
                content_parts.append("\n---\n## PREDICTION\n\n")
                content_parts.append(pred_path.read_text(encoding='utf-8'))
                content_parts.append("\n")
            except Exception:
                pass

        return "".join(content_parts)
        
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
        
        # Betting Odds - minimal summary only (best odds), keep report compact
        if odds_data:
            all_stat += "## BETTING ODDS\n\n"
            all_stat += f"**Last Updated**: {odds_data.get('last_updated', 'N/A')}\n\n"
            if 'summary' in odds_data:
                summary = odds_data['summary']
                if summary.get('best_moneyline', {}).get('home'):
                    home_ml = summary['best_moneyline']['home']
                    all_stat += f"- Best {home_team} Moneyline: {home_ml['odds']} ({home_ml['bookmaker']})\n"
                if summary.get('best_moneyline', {}).get('away'):
                    away_ml = summary['best_moneyline']['away']
                    all_stat += f"- Best {away_team} Moneyline: {away_ml['odds']} ({away_ml['bookmaker']})\n"
                if summary.get('best_spread', {}).get('home'):
                    home_spread = summary['best_spread']['home']
                    all_stat += f"- Best {home_team} Spread: {home_spread['odds']} ({home_spread['bookmaker']})\n"
                if summary.get('best_spread', {}).get('away'):
                    away_spread = summary['best_spread']['away']
                    all_stat += f"- Best {away_team} Spread: {away_spread['odds']} ({away_spread['bookmaker']})\n"
                if summary.get('best_totals', {}).get('over'):
                    over_totals = summary['best_totals']['over']
                    all_stat += f"- Best Over Totals: {over_totals['odds']} ({over_totals['bookmaker']})\n"
                if summary.get('best_totals', {}).get('under'):
                    under_totals = summary['best_totals']['under']
                    all_stat += f"- Best Under Totals: {under_totals['odds']} ({under_totals['bookmaker']})\n"
                all_stat += "\n"
        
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

        # Detailed player boxscores for Last 10 games per team - use internal builder with parquet/CSV fallback
        all_stat += "### PLAYER BOXSCORES - LAST 10 GAMES\n\n"
        for team in [(home_team, "Home"), (away_team, "Away")]:
            tname, label = team
            last10 = self._build_players_last10(tname)
            per_game_df = last10.get('per_game', pd.DataFrame())
            if per_game_df.empty:
                continue
            all_stat += f"#### {tname} ({label})\n\n"
            df = per_game_df.copy()
            if 'scheduled' in df.columns:
                try:
                    df = df.sort_values('scheduled')
                except Exception:
                    pass
            for gid, gdf in df.groupby('game_id'):
                game_date = ''
                if 'scheduled' in gdf.columns and not gdf['scheduled'].isna().all():
                    try:
                        game_date = pd.to_datetime(gdf['scheduled'].iloc[0]).strftime('%Y-%m-%d')
                    except Exception:
                        game_date = str(gdf['scheduled'].iloc[0])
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

        # Detailed player boxscores for H2H games between the two teams - READ FROM CSV FILES (robust)
        all_stat += "### PLAYER BOXSCORES - H2H MATCHES\n\n"
        match_dir = self.reports_dir / f"{home_team.replace(' ', '_')}_vs_{away_team.replace(' ', '_')}_{date}"
        for tname, opp in [(home_team, away_team), (away_team, home_team)]:
            all_stat += f"#### {tname} vs {opp}\n\n"
            csv_file = f"players_h2h_{tname.replace(' ', '_')}.csv"
            csv_path = match_dir / csv_file
            # If specific file not found, fallback: use any players_h2h_*.csv in match folder and filter by team
            candidates = []
            if csv_path.exists():
                candidates = [csv_path]
            else:
                try:
                    import glob
                    candidates = [Path(p) for p in glob.glob(str(match_dir / "players_h2h_*.csv"))]
                except Exception:
                    candidates = []
            loaded = False
            for path in candidates:
                try:
                    h2h_df = pd.read_csv(path)
                    if h2h_df.empty:
                        continue
                    # Filter rows by team name to ensure correct side
                    h2h_df = self._filter_df_by_team(h2h_df, tname)
                    if h2h_df.empty:
                        continue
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
                        for _, row in gdf.iterrows():
                            all_stat += (
                                f"| {row.get('player_name','')} | {row.get('minutes','')} | {fmt2(row.get('points',0))} | {fmt2(row.get('rebounds',0))} | "
                                f"{fmt2(row.get('assists',0))} | {fmt2(row.get('steals',0))} | {fmt2(row.get('blocks',0))} | {fmt2(row.get('turnovers',0))} | "
                                f"{fmt2(row.get('field_goal_percentage',0))} | {fmt2(row.get('three_point_percentage',0))} | {fmt2(row.get('free_throw_percentage',0))} |\n"
                            )
                        all_stat += "\n"
                    loaded = True
                    break
                except Exception as e:
                    continue
            if not loaded:
                # As a last resort, use cached parquet-based player stats (strictly historical, no API)
                cached_h2h = self._build_players_h2h_from_cached(tname, opp)
                if not cached_h2h.empty:
                    for gid, gdf in cached_h2h.groupby('game_id'):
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
                        gdf_team = self._filter_df_by_team(gdf, tname)
                        for _, row in gdf_team.iterrows():
                            all_stat += (
                                f"| {row.get('player_name','')} | {row.get('minutes','')} | {fmt2(row.get('points',0))} | {fmt2(row.get('rebounds',0))} | "
                                f"{fmt2(row.get('assists',0))} | {fmt2(row.get('steals',0))} | {fmt2(row.get('blocks',0))} | {fmt2(row.get('turnovers',0))} | "
                                f"{fmt2(row.get('field_goal_percentage',0))} | {fmt2(row.get('three_point_percentage',0))} | {fmt2(row.get('free_throw_percentage',0))} |\n"
                            )
                        all_stat += "\n"
                else:
                    all_stat += f"No H2H CSV file found: {csv_file}\n\n"
        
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
        
        # Get betting odds
        odds_data = self.get_betting_odds(match['home_team'], match['away_team'])
        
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
        # Force fresh pull for H2H player boxscores: bypass cache when fetching missing games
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
        else:
            # If no rows found, try to fetch fresh (no disk cache read/write) for the H2H game ids
            h2h_matches = self.matches_df[
                ((self.matches_df['home_team_name'] == match['home_team']) & (self.matches_df['away_team_name'] == match['away_team'])) |
                ((self.matches_df['home_team_name'] == match['away_team']) & (self.matches_df['away_team_name'] == match['home_team']))
            ].copy()
            if not h2h_matches.empty and 'game_id' in h2h_matches.columns:
                ids = h2h_matches['game_id'].astype(str).tolist()
                self._ensure_player_game_rows(ids, bypass_cache=True)
                h2h_fresh = self._build_players_h2h_games(match['home_team'], match['away_team'])
                if not h2h_fresh.empty:
                    home_rows = self._filter_df_by_team(h2h_fresh, match['home_team'])
                    away_rows = self._filter_df_by_team(h2h_fresh, match['away_team'])
                    if not home_rows.empty:
                        home_rows.to_csv(match_dir / f'players_h2h_{home_safe}.csv', index=False)
                    if not away_rows.empty:
                        away_rows.to_csv(match_dir / f'players_h2h_{away_safe}.csv', index=False)
                    logger.info(f"Created H2H players CSVs (fresh) in: {match_dir}")
        
        # Create comprehensive prediction file
        prediction_content = self.create_comprehensive_prediction(
            match, h2h_data, home_last10, away_last10,
            home_players, away_players, odds_data
        )
        prediction_file = match_dir / "prediction.md"
        with open(prediction_file, 'w', encoding='utf-8') as f:
            f.write(prediction_content)
        logger.info(f"Created prediction file: {prediction_file}")
        
        # Create all_stat file
        all_stat_content = self.create_all_stat_file(
            match, h2h_data, home_last10, away_last10, 
            home_players, away_players, prediction_data, odds_data
        )
        all_stat_file = match_dir / "all_stat.md"
        with open(all_stat_file, 'w', encoding='utf-8') as f:
            f.write(all_stat_content)
        logger.info(f"Created all_stat file: {all_stat_file}")
        
        logger.info(f"Created complete report in {match_dir}")
        return match_dir
    
    def get_betting_odds(self, home_team: str, away_team: str) -> Dict:
        """Get betting odds for a match from TheOddsAPI"""
        try:
            if self._odds_client is None:
                from src.providers.theoddsapi_client import TheOddsApiClient
                self._odds_client = TheOddsApiClient()

            # Resolve event ID first via live events (no cache)
            def _norm(name: str) -> str:
                try:
                    return str(name or '').lower().strip()
                except Exception:
                    return str(name)

            events = self._odds_client.get_events("basketball_wnba", use_cache=False)
            target_event = None
            # First pass: strict normalized equality
            for ev in events or []:
                ev_home = ev.get('home_team', '')
                ev_away = ev.get('away_team', '')
                if _norm(home_team) == _norm(ev_home) and _norm(away_team) == _norm(ev_away):
                    target_event = ev
                    break
                if _norm(home_team) == _norm(ev_away) and _norm(away_team) == _norm(ev_home):
                    target_event = ev
                    break
            # Second pass: fuzzy, only if strict failed
            if not target_event:
                for ev in events or []:
                    ev_home = ev.get('home_team', '')
                    ev_away = ev.get('away_team', '')
                    if self._match_team_names(home_team, ev_home) and self._match_team_names(away_team, ev_away):
                        target_event = ev
                        break
                    if self._match_team_names(home_team, ev_away) and self._match_team_names(away_team, ev_home):
                        target_event = ev
                        break

            if target_event and target_event.get('id'):
                ev_home = target_event.get('home_team', '')
                ev_away = target_event.get('away_team', '')
                ev_id = target_event['id']
                ev_odds = self._odds_client.get_event_odds("basketball_wnba", ev_id, use_cache=False)
                bookmakers = ev_odds.get('bookmakers') if isinstance(ev_odds, dict) else ev_odds
            else:
                # Fallback: full odds list (still live, uncached)
                full_odds = self._odds_client.get_odds("basketball_wnba", use_cache=False)
                bookmakers = []
                ev_home = ev_away = ''
                for ev in full_odds or []:
                    h = ev.get('home_team', '')
                    a = ev.get('away_team', '')
                    if self._match_team_names(home_team, h) and self._match_team_names(away_team, a):
                        bookmakers = ev.get('bookmakers', [])
                        ev_home, ev_away = h, a
                        break

            if not bookmakers:
                # Provide reference note only
                return {"bookmakers": [], "reference": "No live odds available; refer to OddsPortal historical if needed"}

            # Extract odds from ALL bookmakers using API event team names
            all_odds = {
                'last_updated': target_event.get('commence_time') if target_event else 'N/A',
                'bookmakers': [],
                'source': 'theoddsapi_event' if target_event else 'theoddsapi_list',
                'event_id': target_event.get('id') if target_event else None,
                'event_home': ev_home,
                'event_away': ev_away,
            }

            for bookmaker in bookmakers:
                bookmaker_name = bookmaker.get('title', 'Unknown')
                markets = bookmaker.get('markets', [])

                bookmaker_odds = {
                    'bookmaker': bookmaker_name,
                    'last_update': bookmaker.get('last_update', 'N/A')
                }
                for market in markets:
                    market_key = market.get('key', '')
                    if market_key == 'h2h':
                        outcomes = market.get('outcomes', [])
                        moneyline = {}
                        for outcome in outcomes:
                            nm = outcome.get('name')
                            if nm == ev_home:
                                moneyline['home'] = outcome.get('price', 'N/A')
                            elif nm == ev_away:
                                moneyline['away'] = outcome.get('price', 'N/A')
                        bookmaker_odds['moneyline'] = moneyline
                    elif market_key == 'spreads':
                        outcomes = market.get('outcomes', [])
                        spread = {}
                        for outcome in outcomes:
                            nm = outcome.get('name')
                            if nm == ev_home:
                                spread['home_line'] = outcome.get('point', 'N/A')
                                spread['home_odds'] = outcome.get('price', 'N/A')
                            elif nm == ev_away:
                                spread['away_line'] = outcome.get('point', 'N/A')
                                spread['away_odds'] = outcome.get('price', 'N/A')
                        bookmaker_odds['spread'] = spread
                    elif market_key == 'totals':
                        outcomes = market.get('outcomes', [])
                        totals = {}
                        for outcome in outcomes:
                            if outcome.get('name') == 'Over':
                                totals['line'] = outcome.get('point', 'N/A')
                                totals['over_odds'] = outcome.get('price', 'N/A')
                            elif outcome.get('name') == 'Under':
                                totals['under_odds'] = outcome.get('price', 'N/A')
                        bookmaker_odds['totals'] = totals
                all_odds['bookmakers'].append(bookmaker_odds)

            # Compute summary (best = highest). Lowest per team will be shown in ALL STAT section.
            summary_odds = self._create_odds_summary(all_odds['bookmakers'])
            all_odds['summary'] = summary_odds

            return all_odds
            
        except Exception as e:
            logger.warning(f"Failed to fetch odds for {home_team} vs {away_team}: {e}")
            return {}
    
    def _create_odds_summary(self, bookmakers_odds: List[Dict]) -> Dict:
        """Create summary with best odds from all bookmakers"""
        summary = {
            'best_moneyline': {'home': None, 'away': None},
            'best_spread': {'home': None, 'away': None},
            'best_totals': {'over': None, 'under': None},
            'bookmaker_count': len(bookmakers_odds)
        }
        
        # Find best moneyline odds
        home_ml_odds = []
        away_ml_odds = []
        
        # Find best spread odds
        home_spread_odds = []
        away_spread_odds = []
        
        # Find best totals odds
        over_odds = []
        under_odds = []
        
        for bookmaker in bookmakers_odds:
            # Moneyline
            if 'moneyline' in bookmaker:
                ml = bookmaker['moneyline']
                if 'home' in ml and ml['home'] != 'N/A':
                    try:
                        home_ml_odds.append((float(ml['home']), bookmaker['bookmaker']))
                    except (ValueError, TypeError):
                        pass
                if 'away' in ml and ml['away'] != 'N/A':
                    try:
                        away_ml_odds.append((float(ml['away']), bookmaker['bookmaker']))
                    except (ValueError, TypeError):
                        pass
            
            # Spread
            if 'spread' in bookmaker:
                spread = bookmaker['spread']
                if 'home_odds' in spread and spread['home_odds'] != 'N/A':
                    try:
                        home_spread_odds.append((float(spread['home_odds']), bookmaker['bookmaker']))
                    except (ValueError, TypeError):
                        pass
                if 'away_odds' in spread and spread['away_odds'] != 'N/A':
                    try:
                        away_spread_odds.append((float(spread['away_odds']), bookmaker['bookmaker']))
                    except (ValueError, TypeError):
                        pass
            
            # Totals
            if 'totals' in bookmaker:
                totals = bookmaker['totals']
                if 'over_odds' in totals and totals['over_odds'] != 'N/A':
                    try:
                        over_odds.append((float(totals['over_odds']), bookmaker['bookmaker']))
                    except (ValueError, TypeError):
                        pass
                if 'under_odds' in totals and totals['under_odds'] != 'N/A':
                    try:
                        under_odds.append((float(totals['under_odds']), bookmaker['bookmaker']))
                    except (ValueError, TypeError):
                        pass
        
        # Get best odds (highest values)
        if home_ml_odds:
            best_home_ml = max(home_ml_odds, key=lambda x: x[0])
            summary['best_moneyline']['home'] = {'odds': best_home_ml[0], 'bookmaker': best_home_ml[1]}
        
        if away_ml_odds:
            best_away_ml = max(away_ml_odds, key=lambda x: x[0])
            summary['best_moneyline']['away'] = {'odds': best_away_ml[0], 'bookmaker': best_away_ml[1]}
        
        if home_spread_odds:
            best_home_spread = max(home_spread_odds, key=lambda x: x[0])
            summary['best_spread']['home'] = {'odds': best_home_spread[0], 'bookmaker': best_home_spread[1]}
        
        if away_spread_odds:
            best_away_spread = max(away_spread_odds, key=lambda x: x[0])
            summary['best_spread']['away'] = {'odds': best_away_spread[0], 'bookmaker': best_away_spread[1]}
        
        if over_odds:
            best_over = max(over_odds, key=lambda x: x[0])
            summary['best_totals']['over'] = {'odds': best_over[0], 'bookmaker': best_over[1]}
        
        if under_odds:
            best_under = max(under_odds, key=lambda x: x[0])
            summary['best_totals']['under'] = {'odds': best_under[0], 'bookmaker': best_under[1]}
        
        return summary
    
    def _match_team_names(self, team1: str, team2: str) -> bool:
        """Match team names with fuzzy logic"""
        t1 = team1.lower().replace(' ', '')
        t2 = team2.lower().replace(' ', '')
        
        # Direct match
        if t1 == t2:
            return True
        
        # Common variations
        variations = {
            'phoenixmercury': ['phoenix', 'mercury'],
            'indianafever': ['indiana', 'fever'],
            'connecticutsun': ['connecticut', 'sun'],
            'chicagosky': ['chicago', 'sky'],
            'washingtonmystics': ['washington', 'mystics'],
            'atlantadream': ['atlanta', 'dream'],
            'losangelessparks': ['los angeles', 'sparks'],
            'goldenstatevalkyries': ['golden state', 'valkyries'],
            'newyorkliberty': ['new york', 'liberty'],
            'minnesotalynx': ['minnesota', 'lynx'],
            'dallaswings': ['dallas', 'wings'],
            'lasvegasaces': ['las vegas', 'aces'],
            'seattlestorm': ['seattle', 'storm']
        }
        
        for full_name, parts in variations.items():
            if t1 == full_name or t2 == full_name:
                for part in parts:
                    if part in t1 or part in t2:
                        return True
        
        return False
    
    def create_comprehensive_prediction(self, match: Dict, h2h_data: Dict, 
                                      home_last10: Dict, away_last10: Dict,
                                      home_players: List[Dict], away_players: List[Dict],
                                      odds_data: Dict = None) -> str:
        """Create comprehensive prediction analysis"""
        home_team = match['home_team']
        away_team = match['away_team']
        date = match['date']
        
        prediction = f"# COMPREHENSIVE MATCH PREDICTION\n\n"
        prediction += f"**Match**: {home_team} vs {away_team}\n"
        prediction += f"**Date**: {date}\n"
        prediction += f"**Analysis Date**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        
        # Team Strength Analysis
        prediction += "## TEAM STRENGTH ANALYSIS\n\n"
        
        # Home team analysis
        if home_last10:
            prediction += f"### {home_team} (Home)\n"
            prediction += f"**Recent Form**: {home_last10['wins']}-{home_last10['losses']} ({home_last10['win_rate']:.1%})\n"
            prediction += f"**Offensive Rating**: {home_last10['avg_points_for']:.1f} PPG\n"
            prediction += f"**Defensive Rating**: {home_last10['avg_points_against']:.1f} PPG\n"
        prediction += f"**Net Rating**: {home_last10['avg_margin']:+.1f}\n\n"
        
        # Away team analysis
        if away_last10:
            prediction += f"### {away_team} (Away)\n"
            prediction += f"**Recent Form**: {away_last10['wins']}-{away_last10['losses']} ({away_last10['win_rate']:.1%})\n"
            prediction += f"**Offensive Rating**: {away_last10['avg_points_for']:.1f} PPG\n"
            prediction += f"**Defensive Rating**: {away_last10['avg_points_against']:.1f} PPG\n"
            prediction += f"**Net Rating**: {away_last10['avg_margin']:+.1f}\n\n"
        
        # Head-to-Head Analysis
        if h2h_data:
            prediction += "## HEAD-TO-HEAD ANALYSIS\n\n"
            prediction += f"**Total Meetings**: {h2h_data['games_count']}\n"
            prediction += f"**{home_team} Record**: {h2h_data['home_wins']}-{h2h_data['away_wins']} ({h2h_data['home_win_rate']:.1%})\n"
            prediction += f"**Average Total Points**: {h2h_data['avg_total_points']:.1f}\n"
            prediction += f"**Last Meeting**: {h2h_data['last_meeting']} - {h2h_data['last_winner']} won\n\n"
        
        # Key Player Analysis
        prediction += "## KEY PLAYER ANALYSIS\n\n"
        
        if home_players:
            prediction += f"### {home_team} Key Players\n"
            for i, player in enumerate(home_players[:5], 1):
                prediction += f"{i}. **{player['name']}** ({player['position']}): {player['points']:.1f} PPG, {player['rebounds']:.1f} RPG, {player['assists']:.1f} APG\n"
            prediction += "\n"
        
        if away_players:
            prediction += f"### {away_team} Key Players\n"
            for i, player in enumerate(away_players[:5], 1):
                prediction += f"{i}. **{player['name']}** ({player['position']}): {player['points']:.1f} PPG, {player['rebounds']:.1f} RPG, {player['assists']:.1f} APG\n"
            prediction += "\n"
        
        # Advanced Analytics
        prediction += "## ADVANCED ANALYTICS\n\n"
        
        # Calculate advanced metrics
        home_off_eff = home_last10.get('avg_points_for', 0) if home_last10 else 0
        home_def_eff = home_last10.get('avg_points_against', 0) if home_last10 else 0
        away_off_eff = away_last10.get('avg_points_for', 0) if away_last10 else 0
        away_def_eff = away_last10.get('avg_points_against', 0) if away_last10 else 0
        
        prediction += f"**Pace Factor**: {((home_off_eff + home_def_eff + away_off_eff + away_def_eff) / 4):.1f}\n"
        prediction += f"**Offensive Efficiency Differential**: {home_off_eff - away_off_eff:+.1f}\n"
        prediction += f"**Defensive Efficiency Differential**: {away_def_eff - home_def_eff:+.1f}\n"
        prediction += f"**Net Efficiency Differential**: {(home_off_eff - home_def_eff) - (away_off_eff - away_def_eff):+.1f}\n\n"
        
        # Betting Analysis
        if odds_data:
            prediction += "## BETTING ANALYSIS\n\n"
            
            if odds_data.get('moneyline'):
                home_ml = odds_data['moneyline'].get('home', 0)
                away_ml = odds_data['moneyline'].get('away', 0)
                if home_ml and away_ml:
                    home_implied_prob = 1 / (1 + abs(home_ml) / 100) if home_ml < 0 else 100 / (100 + home_ml)
                    away_implied_prob = 1 / (1 + abs(away_ml) / 100) if away_ml < 0 else 100 / (100 + away_ml)
                    prediction += f"**Implied Probabilities**:\n"
                    prediction += f"- {home_team}: {home_implied_prob:.1%}\n"
                    prediction += f"- {away_team}: {away_implied_prob:.1%}\n\n"
            
            if odds_data.get('spread'):
                prediction += f"**Point Spread**: {odds_data['spread'].get('home_line', 'N/A')}\n"
                prediction += f"**Spread Odds**: {odds_data['spread'].get('home_odds', 'N/A')}\n\n"
            
            if odds_data.get('totals'):
                prediction += f"**Total Points Line**: {odds_data['totals'].get('line', 'N/A')}\n"
                prediction += f"**Over/Under Odds**: {odds_data['totals'].get('over_odds', 'N/A')} / {odds_data['totals'].get('under_odds', 'N/A')}\n\n"
        
        # Prediction Factors
        prediction += "## PREDICTION FACTORS\n\n"
        
        factors = []
        
        # Recent form factor
        if home_last10 and away_last10:
            form_diff = home_last10['win_rate'] - away_last10['win_rate']
            if form_diff > 0.1:
                factors.append(f"✅ {home_team} has significantly better recent form (+{form_diff:.1%})")
            elif form_diff < -0.1:
                factors.append(f"✅ {away_team} has significantly better recent form ({form_diff:+.1%})")
            else:
                factors.append("⚖️ Teams have similar recent form")
        
        # H2H factor
        if h2h_data and h2h_data['games_count'] > 0:
            h2h_diff = h2h_data['home_win_rate'] - 0.5
            if h2h_diff > 0.2:
                factors.append(f"✅ {home_team} dominates H2H matchups (+{h2h_diff:.1%})")
            elif h2h_diff < -0.2:
                factors.append(f"✅ {away_team} dominates H2H matchups ({h2h_diff:+.1%})")
            else:
                factors.append("⚖️ H2H matchups are relatively even")
        
        # Home court advantage
        factors.append("🏠 Home court advantage typically provides 3-5 point boost")
        
        # Offensive/Defensive efficiency
        if home_off_eff > away_off_eff + 5:
            factors.append(f"🔥 {home_team} has superior offensive efficiency")
        elif away_off_eff > home_off_eff + 5:
            factors.append(f"🔥 {away_team} has superior offensive efficiency")
        
        if home_def_eff < away_def_eff - 5:
            factors.append(f"🛡️ {home_team} has superior defensive efficiency")
        elif away_def_eff < home_def_eff - 5:
            factors.append(f"🛡️ {away_team} has superior defensive efficiency")
        
        for factor in factors:
            prediction += f"- {factor}\n"
        
        prediction += "\n"
        
        # Final Prediction
        prediction += "## FINAL PREDICTION\n\n"
        
        # Calculate prediction score
        home_score = 0
        away_score = 0
        
        # Base form score
        if home_last10 and away_last10:
            home_score += home_last10['win_rate'] * 30
            away_score += away_last10['win_rate'] * 30
        
        # H2H score
        if h2h_data and h2h_data['games_count'] > 0:
            home_score += h2h_data['home_win_rate'] * 25
            away_score += (1 - h2h_data['home_win_rate']) * 25
        
        # Home court advantage
        home_score += 15
        
        # Efficiency differential
        if home_off_eff > away_off_eff:
            home_score += 15
        else:
            away_score += 15
        
        if home_def_eff < away_def_eff:
            home_score += 15
        else:
            away_score += 15
        
        # Normalize to percentages
        total_score = home_score + away_score
        home_prob = home_score / total_score
        away_prob = away_score / total_score
        
        prediction += f"**Predicted Winner**: {'**' + home_team + '**' if home_prob > away_prob else '**' + away_team + '**'}\n"
        prediction += f"**Confidence**: {max(home_prob, away_prob):.1%}\n"
        prediction += f"**Home Win Probability**: {home_prob:.1%}\n"
        prediction += f"**Away Win Probability**: {away_prob:.1%}\n"
        prediction += f"**Predicted Total Points**: {h2h_data.get('avg_total_points', 160) if h2h_data else 160:.0f}\n\n"
        
        # Betting Recommendations
        if odds_data:
            prediction += "## BETTING RECOMMENDATIONS\n\n"
            
            # Value bet analysis
            if odds_data.get('moneyline'):
                home_ml = odds_data['moneyline'].get('home', 0)
                away_ml = odds_data['moneyline'].get('away', 0)
                if home_ml and away_ml:
                    home_implied_prob = 1 / (1 + abs(home_ml) / 100) if home_ml < 0 else 100 / (100 + home_ml)
                    away_implied_prob = 1 / (1 + abs(away_ml) / 100) if away_ml < 0 else 100 / (100 + away_ml)
                    
                    if home_prob > home_implied_prob + 0.05:
                        prediction += f"💰 **VALUE BET**: {home_team} ML (Model: {home_prob:.1%}, Odds: {home_implied_prob:.1%})\n"
                    elif away_prob > away_implied_prob + 0.05:
                        prediction += f"💰 **VALUE BET**: {away_team} ML (Model: {away_prob:.1%}, Odds: {away_implied_prob:.1%})\n"
                    else:
                        prediction += "⚠️ No clear value bets identified\n"
            
            prediction += "\n"
        
        prediction += "---\n"
        prediction += "*This prediction is based on comprehensive analysis of team performance, head-to-head history, and advanced metrics. Always bet responsibly.*\n"
        
        return prediction
    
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
        print("  - prediction.md (Comprehensive prediction with odds)")
        print("  - all_stat.md (Comprehensive summary with odds)")
        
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
