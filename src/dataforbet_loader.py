import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import logging
from datetime import datetime
import re

logger = logging.getLogger(__name__)

class DataForBetLoader:
    """Loader for dataforbet historical WNBA data files"""
    
    def __init__(self, data_dir: str = "dataforbet"):
        self.data_dir = Path(data_dir)
        self.team_name_mapping = {
            'Atlanta Dream': 'Atlanta Dream',
            'Chicago Sky': 'Chicago Sky', 
            'Connecticut Sun': 'Connecticut Sun',
            'Dallas Wings': 'Dallas Wings',
            'Indiana Fever': 'Indiana Fever',
            'Las Vegas Aces': 'Las Vegas Aces',
            'Los Angeles Sparks': 'Los Angeles Sparks',
            'Minnesota Lynx': 'Minnesota Lynx',
            'New York Liberty': 'New York Liberty',
            'Phoenix Mercury': 'Phoenix Mercury',
            'Seattle Storm': 'Seattle Storm',
            'Washington Mystics': 'Washington Mystics',
            'Golden State Valkyries': 'Golden State Valkyries'
        }
        
    def load_all_data(self) -> Dict[str, pd.DataFrame]:
        """Load all dataforbet files and return structured DataFrames"""
        try:
            data = {}
            
            # Load standings data
            data['standings'] = self._load_standings()
            
            # Load player per-game stats
            data['player_stats'] = self._load_player_stats()
            
            # Load advanced player stats
            data['advanced_stats'] = self._load_advanced_stats()
            
            # Load match results
            matches_df = self._load_matches()
            # Optionally augment with ESPN JSON archive
            try:
                import os
                espn_dir = os.getenv('ESPN_JSON_DIR') or 'd:/acode/wnba-betting/datawnba2'
                espn_aug = self._load_espn_json_matches(espn_dir)
                if not espn_aug.empty:
                    # Normalize column names to match existing
                    espn_aug = espn_aug[[
                        'year','date','away_team','home_team','away_score','home_score','total_points','winner','away_win'
                    ]]
                    combined = pd.concat([matches_df, espn_aug], ignore_index=True)
                    # Dedupe by (date, home, away)
                    combined = combined.drop_duplicates(subset=['date','home_team','away_team'], keep='first')
                    matches_df = combined
            except Exception as e:
                logger.warning(f"ESPN JSON augmentation skipped: {e}")
            data['matches'] = matches_df
            
            logger.info(f"Loaded dataforbet data: {len(data['standings'])} standings records, "
                       f"{len(data['player_stats'])} player stats, "
                       f"{len(data['matches'])} matches")
            
            return data
            
        except Exception as e:
            logger.error(f"Error loading dataforbet data: {e}")
            return {}
    
    def _extract_year_from_name(self, path: Path) -> Optional[int]:
        m = re.search(r"(20\d{2})", path.name)
        if m:
            try:
                return int(m.group(1))
            except Exception:
                return None
        return None
    
    def _load_standings(self) -> pd.DataFrame:
        """Load and parse standings files (auto-discovery)"""
        standings_data = []
        
        for file_path in sorted(self.data_dir.glob("*standings*.txt")):
            year = self._extract_year_from_name(file_path) or 0
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                lines = content.strip().split('\n')
                for line in lines:
                    if line.strip() and not line.startswith('Поле') and not line.startswith('Rk,Team'):
                        parts = line.split(',')
                        if len(parts) >= 3:
                            try:
                                if parts[0] == 'Rk' or not parts[0].strip().isdigit():
                                    continue
                                
                                rank = int(parts[0])
                                team = parts[1]
                                overall = parts[2]
                                
                                if '-' in overall:
                                    wins, losses = overall.split('-')
                                    wins = int(wins)
                                    losses = int(losses)
                                    win_pct = wins / (wins + losses) if (wins + losses) > 0 else 0.0
                                else:
                                    wins, losses, win_pct = 0, 0, 0.0
                                
                                standings_data.append({
                                    'year': year,
                                    'rank': rank,
                                    'team': team,
                                    'wins': wins,
                                    'losses': losses,
                                    'win_pct': win_pct,
                                    'overall': overall
                                })
                            except (ValueError, IndexError) as e:
                                logger.warning(f"Error parsing line '{line}' in {file_path.name}: {e}")
                                continue
            except Exception as e:
                logger.error(f"Error parsing {file_path}: {e}")
        
        return pd.DataFrame(standings_data)
    
    def _load_player_stats(self) -> pd.DataFrame:
        """Load and parse player per-game stats (auto-discovery)"""
        player_data = []
        
        for file_path in sorted(self.data_dir.glob("*player*per*game*.txt")):
            year = self._extract_year_from_name(file_path) or 0
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                lines = content.strip().split('\n')
                headers = lines[0].split('\t') if lines else []
                
                for line in lines[1:]:
                    if line.strip():
                        parts = line.split('\t')
                        if len(parts) >= len(headers):
                            row = {'year': year}
                            for i, header in enumerate(headers):
                                if i < len(parts):
                                    value = parts[i].strip()
                                    if header in ['G', 'MP', 'FG', 'FGA', 'FG%', '3P', '3PA', '3P%', 
                                                 'FT', 'FTA', 'FT%', 'ORB', 'DRB', 'TRB', 'AST', 
                                                 'STL', 'BLK', 'TOV', 'PF', 'PTS']:
                                        try:
                                            row[header] = float(value) if value else 0.0
                                        except:
                                            row[header] = 0.0
                                    else:
                                        row[header] = value
                            player_data.append(row)
            except Exception as e:
                logger.error(f"Error parsing {file_path}: {e}")
        
        return pd.DataFrame(player_data)
    
    def _load_advanced_stats(self) -> pd.DataFrame:
        """Load and parse advanced player stats (auto-discovery)"""
        advanced_data = []
        
        files = list(self.data_dir.glob("*players-advanced*.txt")) + list(self.data_dir.glob("*players-adnvanced*.txt"))
        for file_path in sorted(set(files)):
            year = self._extract_year_from_name(file_path) or 0
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                lines = content.strip().split('\n')
                headers = lines[0].split('\t') if lines else []
                
                for line in lines[1:]:
                    if line.strip():
                        parts = line.split('\t')
                        if len(parts) >= len(headers):
                            row = {'year': year}
                            for i, header in enumerate(headers):
                                if i < len(parts):
                                    value = parts[i].strip()
                                    if header in ['G', 'MP', 'PER', 'TS%', '3PAr', 'FTr', 'ORB%', 
                                                 'DRB%', 'TRB%', 'AST%', 'STL%', 'BLK%', 'TOV%', 
                                                 'USG%', 'OWS', 'DWS', 'WS', 'WS/48', 'OBPM', 
                                                 'DBPM', 'BPM', 'VORP']:
                                        try:
                                            row[header] = float(value) if value else 0.0
                                        except:
                                            row[header] = 0.0
                                    else:
                                        row[header] = value
                            advanced_data.append(row)
            except Exception as e:
                logger.error(f"Error parsing {file_path}: {e}")
        
        return pd.DataFrame(advanced_data)
    
    def _load_matches(self) -> pd.DataFrame:
        """Load and parse match result files (auto-discovery)"""
        matches_data: List[Dict[str, Any]] = []
        
        for file_path in sorted(self.data_dir.glob("*.txt")):
            name_lower = file_path.name.lower()
            # Skip non-match files clearly identified
            if any(tag in name_lower for tag in ["standings", "player", "advanced", "adnvanced"]):
                continue
            total_lines = parsed = skipped = 0
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                lines = content.strip().split('\n')
                for raw_line in lines:
                    line = raw_line.strip()
                    if not line or line.startswith('Поле') or line.startswith('Date,Visitor'):
                        continue
                    total_lines += 1
                    # Try comma, then semicolon, then tab
                    parts = line.split(',')
                    if len(parts) < 5:
                        parts = line.split(';')
                    if len(parts) < 5:
                        parts = line.split('\t')
                    if len(parts) < 5:
                        skipped += 1
                        continue
                    try:
                        date_str = parts[0].strip()
                        visitor = parts[1].strip()
                        home = parts[3].strip()
                        v_pts_str = parts[2].strip()
                        h_pts_str = parts[4].strip()
                        if not v_pts_str or not h_pts_str:
                            skipped += 1
                            continue
                        visitor_pts = int(v_pts_str)
                        home_pts = int(h_pts_str)
                        # Normalize date, attempt to extract year from date string if present
                        date_match = re.search(r'(\w+ \w+ \d+ \d+)', date_str)
                        if date_match:
                            date_str = date_match.group(1)
                        year_from_name = self._extract_year_from_name(file_path)
                        year_from_date = None
                        y = re.search(r'(19|20)\d{2}', date_str)
                        if y:
                            try:
                                year_from_date = int(y.group(0))
                            except Exception:
                                year_from_date = None
                        year = year_from_name or year_from_date or 0
                        matches_data.append({
                            'year': year,
                            'date': date_str,
                            'away_team': visitor,
                            'home_team': home,
                            'away_score': visitor_pts,
                            'home_score': home_pts,
                            'total_points': visitor_pts + home_pts,
                            'winner': visitor if visitor_pts > home_pts else home,
                            'away_win': visitor_pts > home_pts
                        })
                        parsed += 1
                    except (ValueError, IndexError) as e:
                        skipped += 1
                        logger.warning(f"Error parsing match line in {file_path.name}: {e} | line='{line}'")
                        continue
                logger.info(f"Parsed matches from {file_path.name}: parsed={parsed}, skipped={skipped}, total_lines={total_lines}")
            except Exception as e:
                logger.error(f"Error parsing {file_path}: {e}")
        
        return pd.DataFrame(matches_data)

    def _load_espn_json_matches(self, input_dir: str) -> pd.DataFrame:
        """Parse ESPN JSON play-by-play files into a matches table."""
        src = Path(input_dir)
        if not src.exists() or not src.is_dir():
            return pd.DataFrame()
        rows: List[Dict[str, Any]] = []
        for fp in sorted(src.glob("*.json")):
            try:
                import json as _json
                with fp.open('r', encoding='utf-8') as f:
                    data = _json.load(f)
            except Exception:
                continue
            try:
                season = data.get('season')
                header = data.get('header') or {}
                competitions = (header.get('competitions') or [None])[0] or {}
                competitors = competitions.get('competitors') or []
                home = None
                away = None
                for comp in competitors:
                    team = (comp or {}).get('team') or {}
                    name = team.get('displayName') or team.get('name') or team.get('abbreviation')
                    if (comp or {}).get('homeAway') == 'home':
                        home = name
                    elif (comp or {}).get('homeAway') == 'away':
                        away = name
                date = header.get('competitions', [{}])[0].get('date') or header.get('date')
                plays = data.get('plays') or []
                home_score = None
                away_score = None
                for p in reversed(plays):
                    hs = p.get('homeScore')
                    as_ = p.get('awayScore')
                    if hs is not None and as_ is not None:
                        home_score = int(hs)
                        away_score = int(as_)
                        break
                if home is None or away is None or home_score is None or away_score is None:
                    continue
                # year inference
                year = None
                if isinstance(season, int):
                    year = season
                else:
                    import re as _re
                    m = _re.search(r'(19|20)\d{2}', fp.name)
                    if m:
                        year = int(m.group(0))
                rows.append({
                    'year': year or 0,
                    'date': str(date) if date else str(year or ''),
                    'away_team': away,
                    'home_team': home,
                    'away_score': away_score,
                    'home_score': home_score,
                    'total_points': away_score + home_score,
                    'winner': home if home_score > away_score else away,
                    'away_win': away_score > home_score,
                })
            except Exception:
                continue
        df = pd.DataFrame(rows)
        if not df.empty:
            logger.info(f"Augmented ESPN JSON matches: {len(df)} rows from {input_dir}")
        return df
    
    
    def _normalize_team_name(self, team_name: str) -> Optional[str]:
        """Normalize team name to standard format"""
        team_name = team_name.strip()
        
        # Direct mapping
        if team_name in self.team_name_mapping:
            return self.team_name_mapping[team_name]
        
        # Try partial matches
        for standard_name, variants in self.team_name_mapping.items():
            if team_name.lower() in standard_name.lower() or standard_name.lower() in team_name.lower():
                return standard_name
        
        logger.warning(f"Unknown team name: {team_name}")
        return None
    
    def compute_team_metrics(self) -> pd.DataFrame:
        """Compute team-level metrics from loaded data"""
        data = self.load_all_data()
        
        if not data:
            return pd.DataFrame()
        
        team_metrics = []
        
        # Group by team and year
        if 'matches' in data and not data['matches'].empty:
            matches = data['matches']
            
            for (team, year), group in matches.groupby(['away_team', 'year']):
                # Away games
                away_games = group
                home_games = matches[(matches['home_team'] == team) & (matches['year'] == year)]
                
                all_games = pd.concat([away_games, home_games])
                
                if len(all_games) > 0:
                    metrics = {
                        'team': team,
                        'year': year,
                        'total_games': len(all_games),
                        'wins': len(all_games[all_games['winner'] == team]),
                        'losses': len(all_games[all_games['winner'] != team]),
                        'win_pct': len(all_games[all_games['winner'] == team]) / len(all_games),
                        'points_for': all_games['away_score'].sum() + all_games['home_score'].sum(),
                        'points_against': all_games['away_score'].sum() + all_games['home_score'].sum(),
                        'avg_points_for': (all_games['away_score'].sum() + all_games['home_score'].sum()) / len(all_games),
                        'avg_points_against': (all_games['away_score'].sum() + all_games['home_score'].sum()) / len(all_games),
                        'avg_total_points': all_games['total_points'].mean(),
                        'home_games': len(home_games),
                        'away_games': len(away_games),
                        'home_wins': len(home_games[home_games['winner'] == team]),
                        'away_wins': len(away_games[away_games['winner'] == team])
                    }
                    
                    team_metrics.append(metrics)
        
        return pd.DataFrame(team_metrics)
    
    def get_team_stats_for_prediction(self, team: str, year: int = 2025) -> Dict:
        """Get team statistics for prediction"""
        metrics_df = self.compute_team_metrics()
        
        if metrics_df.empty:
            return {}
        
        team_stats = metrics_df[(metrics_df['team'] == team) & (metrics_df['year'] == year)]
        
        if team_stats.empty:
            # Try previous year
            team_stats = metrics_df[(metrics_df['team'] == team) & (metrics_df['year'] == year - 1)]
        
        if not team_stats.empty:
            stats = team_stats.iloc[0].to_dict()
            return {
                'win_pct': stats.get('win_pct', 0.5),
                'avg_points_for': stats.get('avg_points_for', 80.0),
                'avg_points_against': stats.get('avg_points_against', 80.0),
                'avg_total_points': stats.get('avg_total_points', 160.0),
                'total_games': stats.get('total_games', 0),
                'home_win_pct': stats.get('home_wins', 0) / max(stats.get('home_games', 1), 1),
                'away_win_pct': stats.get('away_wins', 0) / max(stats.get('away_games', 1), 1)
            }
        
        return {}
    
if __name__ == "__main__":
    # Test the loader
    loader = DataForBetLoader()
    data = loader.load_all_data()
    metrics = loader.compute_team_metrics()
    
    print(f"Loaded {len(data)} data types")
    print(f"Computed {len(metrics)} team metrics")
    
    if not metrics.empty:
        print("\nSample team metrics:")
        print(metrics.head())
