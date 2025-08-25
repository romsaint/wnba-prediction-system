#!/usr/bin/env python3
"""
NBA Feature Engineering Module
Creates advanced statistical features for NBA prediction models
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
import json

logger = logging.getLogger(__name__)

class NBAFeatureEngineer:
    """
    Advanced feature engineering for NBA prediction models
    Creates team-level, player-level, and matchup-specific features
    """
    
    def __init__(self, data_fetcher=None):
        self.data_fetcher = data_fetcher
        self.feature_cache = {}
        self.cache_dir = Path("data/cache/features")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info("NBA Feature Engineer initialized")
    
    def create_match_features(self, 
                             home_team: str, 
                             away_team: str, 
                             game_date: datetime,
                             season: int = None) -> Dict[str, float]:
        """
        Create comprehensive features for a specific match
        
        Args:
            home_team: Home team name
            away_team: Away team name  
            game_date: Date of the game
            season: NBA season year
            
        Returns:
            Dictionary of feature names and values
        """
        try:
            # Get team IDs
            teams_df = self.data_fetcher.get_teams()
            home_team_id = self._get_team_id(teams_df, home_team)
            away_team_id = self._get_team_id(teams_df, away_team)
            
            if home_team_id is None or away_team_id is None:
                logger.warning(f"Could not find team IDs for {home_team} or {away_team}")
                return self._create_default_features()
            
            # Use current season if not specified
            if season is None:
                season = datetime.now().year
            
            # Create comprehensive feature set
            features = {}
            
            # Team performance features
            features.update(self._create_team_performance_features(home_team_id, away_team_id, season))
            
            # Recent form features
            features.update(self._create_recent_form_features(home_team_id, away_team_id, season))
            
            # Head-to-head features
            features.update(self._create_h2h_features(home_team_id, away_team_id, season))
            
            # Venue and travel features
            features.update(self._create_venue_features(home_team_id, away_team_id, season))
            
            # Player availability and performance features
            features.update(self._create_player_features(home_team_id, away_team_id, season))
            
            # Advanced statistical features
            features.update(self._create_advanced_stats_features(home_team_id, away_team_id, season))
            
            # Time-based features
            features.update(self._create_time_features(game_date, season))
            
            # Ensure all features are numeric
            features = {k: float(v) if v is not None else 0.0 for k, v in features.items()}
            
            logger.info(f"Created {len(features)} features for {home_team} vs {away_team}")
            return features
            
        except Exception as e:
            logger.error(f"Failed to create match features: {e}")
            return self._create_default_features()
    
    def _get_team_id(self, teams_df: pd.DataFrame, team_name: str) -> Optional[int]:
        """Get team ID from team name"""
        try:
            # Try exact match first
            match = teams_df[teams_df['full_name'].str.contains(team_name, case=False, na=False)]
            if not match.empty:
                return match.iloc[0]['team_id']
            
            # Try abbreviation match
            match = teams_df[teams_df['abbreviation'].str.contains(team_name.upper(), na=False)]
            if not match.empty:
                return match.iloc[0]['team_id']
            
            # Try partial name match
            match = teams_df[teams_df['full_name'].str.contains(team_name.split()[-1], case=False, na=False)]
            if not match.empty:
                return match.iloc[0]['team_id']
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to get team ID for {team_name}: {e}")
            return None
    
    def _create_team_performance_features(self, home_team_id: int, away_team_id: int, season: int) -> Dict[str, float]:
        """Create team performance features"""
        features = {}
        
        try:
            # Get team performance summaries
            home_perf = self.data_fetcher.get_team_performance_summary(home_team_id, season)
            away_perf = self.data_fetcher.get_team_performance_summary(away_team_id, season)
            
            if home_perf and away_perf:
                # Overall performance
                features['home_win_rate'] = home_perf.get('win_rate', 0.5)
                features['away_win_rate'] = away_perf.get('win_rate', 0.5)
                features['win_rate_diff'] = features['home_win_rate'] - features['away_win_rate']
                
                # Scoring performance
                features['home_avg_points_for'] = home_perf.get('avg_points_for', 100.0)
                features['away_avg_points_for'] = away_perf.get('avg_points_for', 100.0)
                features['home_avg_points_against'] = home_perf.get('avg_points_against', 100.0)
                features['away_avg_points_against'] = away_perf.get('avg_points_against', 100.0)
                
                # Home/Away specific performance
                features['home_home_win_rate'] = home_perf.get('home_win_rate', 0.5)
                features['away_away_win_rate'] = away_perf.get('away_win_rate', 0.5)
                features['home_home_advantage'] = features['home_home_win_rate'] - features['home_win_rate']
                features['away_away_disadvantage'] = features['away_away_win_rate'] - features['away_win_rate']
                
                # Scoring efficiency
                features['home_scoring_efficiency'] = features['home_avg_points_for'] - features['home_avg_points_against']
                features['away_scoring_efficiency'] = features['away_avg_points_for'] - features['away_avg_points_against']
                features['scoring_efficiency_diff'] = features['home_scoring_efficiency'] - features['away_scoring_efficiency']
            
        except Exception as e:
            logger.error(f"Failed to create team performance features: {e}")
        
        return features
    
    def _create_recent_form_features(self, home_team_id: int, away_team_id: int, season: int) -> Dict[str, float]:
        """Create recent form features (last 5, 10 games)"""
        features = {}
        
        try:
            # Get recent games for both teams
            home_games = self.data_fetcher.get_games(season=season, team_ids=[home_team_id])
            away_games = self.data_fetcher.get_games(season=season, team_ids=[away_team_id])
            
            if not home_games.empty:
                home_games = home_games.sort_values('date', ascending=False)
                features.update(self._calculate_recent_form(home_games, home_team_id, 'home'))
            
            if not away_games.empty:
                away_games = away_games.sort_values('date', ascending=False)
                features.update(self._calculate_recent_form(away_games, away_team_id, 'away'))
            
        except Exception as e:
            logger.error(f"Failed to create recent form features: {e}")
        
        return features
    
    def _calculate_recent_form(self, games: pd.DataFrame, team_id: int, prefix: str) -> Dict[str, float]:
        """Calculate recent form metrics for a team"""
        features = {}
        
        try:
            # Last 5 games
            last_5 = games.head(5)
            if not last_5.empty:
                wins_5 = len(last_5[last_5['winner'] == team_id])
                features[f'{prefix}_last_5_win_rate'] = wins_5 / len(last_5)
                features[f'{prefix}_last_5_avg_points'] = last_5['total_points'].mean()
                features[f'{prefix}_last_5_avg_margin'] = last_5['margin'].mean()
            
            # Last 10 games
            last_10 = games.head(10)
            if not last_10.empty:
                wins_10 = len(last_10[last_10['winner'] == team_id])
                features[f'{prefix}_last_10_win_rate'] = wins_10 / len(last_10)
                features[f'{prefix}_last_10_avg_points'] = last_10['total_points'].mean()
                features[f'{prefix}_last_10_avg_margin'] = last_10['margin'].mean()
            
            # Momentum (trend in last 5 vs last 10)
            if f'{prefix}_last_5_win_rate' in features and f'{prefix}_last_10_win_rate' in features:
                features[f'{prefix}_momentum'] = features[f'{prefix}_last_5_win_rate'] - features[f'{prefix}_last_10_win_rate']
            
        except Exception as e:
            logger.error(f"Failed to calculate recent form for {prefix}: {e}")
        
        return features
    
    def _create_h2h_features(self, home_team_id: int, away_team_id: int, season: int) -> Dict[str, float]:
        """Create head-to-head features"""
        features = {}
        
        try:
            h2h_stats = self.data_fetcher.get_head_to_head_stats(home_team_id, away_team_id, season)
            
            if h2h_stats:
                features['h2h_total_games'] = h2h_stats.get('total_games', 0)
                features['h2h_home_win_rate'] = h2h_stats.get('team1_win_rate', 0.5)
                features['h2h_away_win_rate'] = h2h_stats.get('team2_win_rate', 0.5)
                features['h2h_home_advantage'] = features['h2h_home_win_rate'] - features['h2h_away_win_rate']
                features['h2h_avg_total_points'] = h2h_stats.get('avg_total_points', 200.0)
                features['h2h_home_avg_score'] = h2h_stats.get('team1_avg_score', 100.0)
                features['h2h_away_avg_score'] = h2h_stats.get('team2_avg_score', 100.0)
                
                # H2H scoring differential
                features['h2h_scoring_diff'] = features['h2h_home_avg_score'] - features['h2h_away_avg_score']
            
        except Exception as e:
            logger.error(f"Failed to create H2H features: {e}")
        
        return features
    
    def _create_venue_features(self, home_team_id: int, away_team_id: int, season: int) -> Dict[str, float]:
        """Create venue and travel-related features"""
        features = {}
        
        try:
            # Get team performance summaries for venue analysis
            home_perf = self.data_fetcher.get_team_performance_summary(home_team_id, season)
            away_perf = self.data_fetcher.get_team_performance_summary(away_team_id, season)
            
            if home_perf and away_perf:
                # Home court advantage
                features['home_court_advantage'] = home_perf.get('home_win_rate', 0.5) - home_perf.get('win_rate', 0.5)
                
                # Away court disadvantage
                features['away_court_disadvantage'] = away_perf.get('away_win_rate', 0.5) - away_perf.get('win_rate', 0.5)
                
                # Combined venue effect
                features['venue_advantage'] = features['home_court_advantage'] - features['away_court_disadvantage']
                
                # Home scoring advantage
                home_games = self.data_fetcher.get_games(season=season, team_ids=[home_team_id])
                if not home_games.empty:
                    home_home_games = home_games[home_games['home_team'] == home_team_id]
                    if not home_home_games.empty:
                        features['home_home_avg_points'] = home_home_games['total_points'].mean()
                        features['home_home_avg_margin'] = home_home_games['margin'].mean()
                
                # Away scoring disadvantage
                away_games = self.data_fetcher.get_games(season=season, team_ids=[away_team_id])
                if not away_games.empty:
                    away_away_games = away_games[away_games['visitor_team'] == away_team_id]
                    if not away_away_games.empty:
                        features['away_away_avg_points'] = away_away_games['total_points'].mean()
                        features['away_away_avg_margin'] = away_away_games['margin'].mean()
            
        except Exception as e:
            logger.error(f"Failed to create venue features: {e}")
        
        return features
    
    def _create_player_features(self, home_team_id: int, away_team_id: int, season: int) -> Dict[str, float]:
        """Create player-level features"""
        features = {}
        
        try:
            # Get player stats for both teams
            home_players = self.data_fetcher.get_players(team_ids=[home_team_id], season=season)
            away_players = self.data_fetcher.get_players(team_ids=[away_team_id], season=season)
            
            if not home_players.empty:
                features.update(self._calculate_team_player_stats(home_players, 'home'))
            
            if not away_players.empty:
                features.update(self._calculate_team_player_stats(away_players, 'away'))
            
            # Player availability (roster size)
            features['home_roster_size'] = len(home_players) if not home_players.empty else 15
            features['away_roster_size'] = len(away_players) if not away_players.empty else 15
            features['roster_size_diff'] = features['home_roster_size'] - features['away_roster_size']
            
        except Exception as e:
            logger.error(f"Failed to create player features: {e}")
        
        return features
    
    def _calculate_team_player_stats(self, players_df: pd.DataFrame, prefix: str) -> Dict[str, float]:
        """Calculate aggregated player statistics for a team"""
        features = {}
        
        try:
            # Basic stats averages
            if 'pts' in players_df.columns:
                features[f'{prefix}_avg_player_pts'] = players_df['pts'].mean()
                features[f'{prefix}_max_player_pts'] = players_df['pts'].max()
                features[f'{prefix}_min_player_pts'] = players_df['pts'].min()
            
            if 'reb' in players_df.columns:
                features[f'{prefix}_avg_player_reb'] = players_df['reb'].mean()
                features[f'{prefix}_max_player_reb'] = players_df['reb'].max()
            
            if 'ast' in players_df.columns:
                features[f'{prefix}_avg_player_ast'] = players_df['ast'].mean()
                features[f'{prefix}_max_player_ast'] = players_df['ast'].max()
            
            if 'fg_pct' in players_df.columns:
                features[f'{prefix}_avg_fg_pct'] = players_df['fg_pct'].mean()
                features[f'{prefix}_max_fg_pct'] = players_df['fg_pct'].max()
            
            if 'fg3_pct' in players_df.columns:
                features[f'{prefix}_avg_fg3_pct'] = players_df['fg3_pct'].mean()
                features[f'{prefix}_max_fg3_pct'] = players_df['fg3_pct'].max()
            
            if 'ft_pct' in players_df.columns:
                features[f'{prefix}_avg_ft_pct'] = players_df['ft_pct'].mean()
                features[f'{prefix}_max_ft_pct'] = players_df['ft_pct'].max()
            
            # Position distribution
            if 'position' in players_df.columns:
                pos_counts = players_df['position'].value_counts()
                features[f'{prefix}_pg_count'] = pos_counts.get('Point Guard', 0)
                features[f'{prefix}_sg_count'] = pos_counts.get('Shooting Guard', 0)
                features[f'{prefix}_sf_count'] = pos_counts.get('Small Forward', 0)
                features[f'{prefix}_pf_count'] = pos_counts.get('Power Forward', 0)
                features[f'{prefix}_c_count'] = pos_counts.get('Center', 0)
            
        except Exception as e:
            logger.error(f"Failed to calculate team player stats for {prefix}: {e}")
        
        return features
    
    def _create_advanced_stats_features(self, home_team_id: int, away_team_id: int, season: int) -> Dict[str, float]:
        """Create advanced statistical features"""
        features = {}
        
        try:
            # Get comprehensive stats for both teams
            home_stats = self.data_fetcher.get_stats(season=season, team_ids=[home_team_id])
            away_stats = self.data_fetcher.get_stats(season=season, team_ids=[away_team_id])
            
            if not home_stats.empty:
                features.update(self._calculate_advanced_stats(home_stats, 'home'))
            
            if not away_stats.empty:
                features.update(self._calculate_advanced_stats(away_stats, 'away'))
            
            # Calculate differentials
            for stat in ['avg_pts', 'avg_reb', 'avg_ast', 'avg_stl', 'avg_blk', 'avg_turnover', 'avg_pf']:
                home_key = f'home_{stat}'
                away_key = f'away_{stat}'
                if home_key in features and away_key in features:
                    features[f'{stat}_diff'] = features[home_key] - features[away_key]
            
        except Exception as e:
            logger.error(f"Failed to create advanced stats features: {e}")
        
        return features
    
    def _calculate_advanced_stats(self, stats_df: pd.DataFrame, prefix: str) -> Dict[str, float]:
        """Calculate advanced statistics from raw stats"""
        features = {}
        
        try:
            # Basic averages
            for col in ['pts', 'reb', 'ast', 'stl', 'blk', 'turnover', 'pf']:
                if col in stats_df.columns:
                    features[f'{prefix}_avg_{col}'] = stats_df[col].mean()
                    features[f'{prefix}_max_{col}'] = stats_df[col].max()
                    features[f'{prefix}_min_{col}'] = stats_df[col].min()
            
            # Shooting percentages
            if 'fg_pct' in stats_df.columns:
                features[f'{prefix}_avg_fg_pct'] = stats_df['fg_pct'].mean()
                features[f'{prefix}_max_fg_pct'] = stats_df['fg_pct'].max()
            
            if 'fg3_pct' in stats_df.columns:
                features[f'{prefix}_avg_fg3_pct'] = stats_df['fg3_pct'].mean()
                features[f'{prefix}_max_fg3_pct'] = stats_df['fg3_pct'].max()
            
            if 'ft_pct' in stats_df.columns:
                features[f'{prefix}_avg_ft_pct'] = stats_df['ft_pct'].mean()
                features[f'{prefix}_max_ft_pct'] = stats_df['ft_pct'].max()
            
            # Efficiency metrics
            if 'pts' in stats_df.columns and 'fga' in stats_df.columns:
                features[f'{prefix}_points_per_shot'] = stats_df['pts'].sum() / stats_df['fga'].sum() if stats_df['fga'].sum() > 0 else 0
            
            # Pace metrics (estimated)
            if 'fga' in stats_df.columns and 'fta' in stats_df.columns:
                features[f'{prefix}_estimated_pace'] = stats_df['fga'].sum() + stats_df['fta'].sum() * 0.44
            
        except Exception as e:
            logger.error(f"Failed to calculate advanced stats for {prefix}: {e}")
        
        return features
    
    def _create_time_features(self, game_date: datetime, season: int) -> Dict[str, float]:
        """Create time-based features"""
        features = {}
        
        try:
            # Season progress
            season_start = datetime(season, 10, 1)  # Approximate NBA season start
            days_into_season = (game_date - season_start).days
            features['days_into_season'] = max(0, days_into_season)
            features['season_progress'] = min(1.0, days_into_season / 200)  # Normalize to 0-1
            
            # Day of week
            features['day_of_week'] = game_date.weekday()
            features['is_weekend'] = 1.0 if game_date.weekday() >= 5 else 0.0
            
            # Month of season
            features['month_of_season'] = game_date.month
            
            # Days since last game (if available)
            features['days_since_last_game'] = 3.0  # Default assumption
            
            # Rest advantage (placeholder - would need actual schedule data)
            features['rest_advantage'] = 0.0
            
        except Exception as e:
            logger.error(f"Failed to create time features: {e}")
        
        return features
    
    def _create_default_features(self) -> Dict[str, float]:
        """Create default features when data is unavailable"""
        default_features = {}
        
        # Create 100 default features with reasonable values
        for i in range(100):
            default_features[f'feature_{i}'] = 0.0
        
        # Set some key features to reasonable defaults
        default_features.update({
            'home_win_rate': 0.5,
            'away_win_rate': 0.5,
            'win_rate_diff': 0.0,
            'home_avg_points_for': 100.0,
            'away_avg_points_for': 100.0,
            'home_avg_points_against': 100.0,
            'away_avg_points_against': 100.0,
            'h2h_total_games': 0,
            'venue_advantage': 0.0,
            'roster_size_diff': 0.0
        })
        
        return default_features
    
    def get_feature_names(self) -> List[str]:
        """Get list of all feature names"""
        # Create a sample feature set to get feature names
        sample_features = self.create_match_features("Lakers", "Celtics", datetime.now())
        return list(sample_features.keys())
    
    def save_features_to_cache(self, features: Dict[str, float], cache_key: str):
        """Save features to cache for reuse"""
        try:
            cache_file = self.cache_dir / f"{cache_key}.json"
            with open(cache_file, 'w') as f:
                json.dump(features, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save features to cache: {e}")
    
    def load_features_from_cache(self, cache_key: str) -> Optional[Dict[str, float]]:
        """Load features from cache"""
        try:
            cache_file = self.cache_dir / f"{cache_key}.json"
            if cache_file.exists():
                with open(cache_file, 'r') as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load features from cache: {e}")
        return None

if __name__ == "__main__":
    # Test the feature engineer
    from nba_data_fetcher import EnhancedNBADataFetcher
    
    print("Testing NBA Feature Engineer...")
    
    # Initialize components
    fetcher = EnhancedNBADataFetcher()
    engineer = NBAFeatureEngineer(fetcher)
    
    # Test feature creation
    features = engineer.create_match_features("Lakers", "Celtics", datetime.now())
    print(f"Created {len(features)} features")
    print("Sample features:")
    for i, (key, value) in enumerate(features.items()):
        if i < 10:  # Show first 10 features
            print(f"  {key}: {value}")
        else:
            break
    
    # Get feature names
    feature_names = engineer.get_feature_names()
    print(f"\nTotal feature names: {len(feature_names)}")
