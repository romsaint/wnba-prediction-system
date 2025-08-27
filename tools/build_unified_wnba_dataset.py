#!/usr/bin/env python3
"""
WNBA Unified Dataset Builder for Machine Learning

This script combines two data sources:
1. JSON files with detailed player/match statistics (1M+ records)
2. DataForBet files with match results and player stats (~800 matches)

Outputs:
- dataset_final.csv: Complete unified dataset
- features.csv: Input features for ML models
- labels.csv: Target variables for ML models
"""

import os
import sys
import json
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import logging
from datetime import datetime
import re

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class WNBAUnifiedDatasetBuilder:
    """Builds unified WNBA dataset from multiple sources"""
    
    def __init__(self, 
                 json_data_dir: str = "advanced-data",
                 dataforbet_dir: str = "dataforbet",
                 output_dir: str = "data",
                 test_mode: bool = False):
        
        self.json_data_dir = Path(json_data_dir)
        self.dataforbet_dir = Path(dataforbet_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.test_mode = test_mode
        
        # Team name mapping for consistency
        self.team_name_mapping = {
            'LVA': 'Las Vegas Aces',
            'CHI': 'Chicago Sky',
            'CON': 'Connecticut Sun',
            'DAL': 'Dallas Wings',
            'IND': 'Indiana Fever',
            'LAS': 'Los Angeles Sparks',
            'MIN': 'Minnesota Lynx',
            'NYL': 'New York Liberty',
            'PHO': 'Phoenix Mercury',
            'SEA': 'Seattle Storm',
            'WAS': 'Washington Mystics',
            'ATL': 'Atlanta Dream',
            'GSV': 'Golden State Valkyries'
        }
        
        # Reverse mapping
        self.team_id_mapping = {}
        
        # Data storage
        self.json_matches = []
        self.dataforbet_matches = []
        self.final_dataset = None
        
    def create_sample_data(self) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Create sample data for testing when no real data is available"""
        logger.info("Creating sample data for testing...")
        
        # Sample JSON data
        sample_json_data = [
            {
                'game_id': 7237,
                'season': 2022,
                'start_timestamp': '2022-09-18',
                'home_team_id': 227,
                'away_team_id': 223,
                'home_score': 71,
                'away_score': 78,
                'total_points': 149,
                'winner': 223,
                'game_type': 'Finals',
                'arena': 'Mohegan Sun Arena',
                'attendance': 9652,
                'pts': 12,
                'reb': 8,
                'ast': 2,
                'stl': 1,
                'blk': 0,
                'efgp': 0.409,
                'tsp': 0.487,
                'usgp': 18.7,
                'vorp': 0.423,
                'minutes': 35.6,
                'fgp': 0.364,
                'threep': 0.333,
                'ftp': 1.0
            },
            {
                'game_id': 7238,
                'season': 2022,
                'start_timestamp': '2022-09-20',
                'home_team_id': 223,
                'away_team_id': 227,
                'home_score': 82,
                'away_score': 75,
                'total_points': 157,
                'winner': 223,
                'game_type': 'Finals',
                'arena': 'Michelob Ultra Arena',
                'attendance': 12300,
                'pts': 18,
                'reb': 6,
                'ast': 4,
                'stl': 2,
                'blk': 1,
                'efgp': 0.521,
                'tsp': 0.589,
                'usgp': 22.1,
                'vorp': 0.567,
                'minutes': 38.2,
                'fgp': 0.478,
                'threep': 0.400,
                'ftp': 0.857
            }
        ]
        
        # Sample DataForBet data
        sample_dataforbet_data = [
            {
                'game_id': 'dfb_2021_2021-07-12_LVA_CHI',
                'season': 2021,
                'start_timestamp': '2021-07-12',
                'home_team': 'Las Vegas Aces',
                'away_team': 'Chicago Sky',
                'home_score': 90,
                'away_score': 78,
                'total_points': 168,
                'winner': 'Las Vegas Aces',
                'game_type': 'Regular Season',
                'arena': '',
                'attendance': 0,
                'pts': 24,
                'reb': 12,
                'ast': 8,
                'stl': 3,
                'blk': 2,
                'efgp': 0.556,
                'tsp': 0.612,
                'usgp': 25.3,
                'vorp': 0.789,
                'minutes': 40.0,
                'fgp': 0.500,
                'threep': 0.375,
                'ftp': 0.833
            },
            {
                'game_id': 'dfb_2021_2021-07-15_CON_LVA',
                'season': 2021,
                'start_timestamp': '2021-07-15',
                'home_team': 'Connecticut Sun',
                'away_team': 'Las Vegas Aces',
                'home_score': 85,
                'away_score': 79,
                'total_points': 164,
                'winner': 'Connecticut Sun',
                'game_type': 'Regular Season',
                'arena': '',
                'attendance': 0,
                'pts': 19,
                'reb': 9,
                'ast': 6,
                'stl': 2,
                'blk': 1,
                'efgp': 0.478,
                'tsp': 0.534,
                'usgp': 21.8,
                'vorp': 0.634,
                'minutes': 36.5,
                'fgp': 0.435,
                'threep': 0.333,
                'ftp': 0.800
            }
        ]
        
        json_df = pd.DataFrame(sample_json_data)
        dataforbet_df = pd.DataFrame(sample_dataforbet_data)
        
        logger.info(f"Created sample data: {len(json_df)} JSON records, {len(dataforbet_df)} DataForBet records")
        
        return json_df, dataforbet_df
        
    def load_json_data(self) -> pd.DataFrame:
        """Load and process JSON files with player/match statistics"""
        logger.info("Loading JSON data...")
        
        if not self.json_data_dir.exists():
            logger.warning(f"JSON data directory {self.json_data_dir} not found")
            if self.test_mode:
                logger.info("Test mode: will create sample data")
                return pd.DataFrame()
            return pd.DataFrame()
        
        json_files = list(self.json_data_dir.glob("*.json"))
        if not json_files:
            logger.warning(f"No JSON files found in {self.json_data_dir}")
            if self.test_mode:
                logger.info("Test mode: will create sample data")
                return pd.DataFrame()
            return pd.DataFrame()
        
        logger.info(f"Found {len(json_files)} JSON files")
        
        all_records = []
        
        for json_file in json_files:
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # Handle both single records and lists
                if isinstance(data, list):
                    records = data
                else:
                    records = [data]
                
                for record in records:
                    if self._is_valid_match_record(record):
                        processed_record = self._process_json_record(record)
                        if processed_record:
                            all_records.append(processed_record)
                            
            except Exception as e:
                logger.error(f"Error processing {json_file}: {e}")
                continue
        
        if all_records:
            df = pd.DataFrame(all_records)
            logger.info(f"Loaded {len(df)} JSON records")
            return df
        else:
            logger.warning("No valid JSON records found")
            return pd.DataFrame()
    
    def _is_valid_match_record(self, record: Dict) -> bool:
        """Check if record contains valid match data"""
        required_fields = ['Game ID', 'Home Team Id', 'Away Team Id', 'Home Team Score', 'Away Team Score']
        return all(field in record for field in required_fields)
    
    def _process_json_record(self, record: Dict) -> Optional[Dict]:
        """Process individual JSON record into standardized format"""
        try:
            # Extract basic match info
            processed = {
                'game_id': record.get('Game ID'),
                'season': record.get('Season'),
                'start_timestamp': self._normalize_timestamp(record.get('Start Timestamp')),
                'home_team_id': record.get('Home Team Id'),
                'away_team_id': record.get('Away Team Id'),
                'home_score': record.get('Home Team Score'),
                'away_score': record.get('Away Team Score'),
                'total_points': (record.get('Home Team Score', 0) + record.get('Away Team Score', 0)),
                'winner': record.get('Winning Team ID'),
                'game_type': record.get('Game Type', 'Regular Season'),
                'arena': record.get('Arena', ''),
                'attendance': record.get('Attendance', 0)
            }
            
            # Extract player statistics (aggregate if multiple players)
            player_stats = self._extract_player_stats(record)
            processed.update(player_stats)
            
            return processed
            
        except Exception as e:
            logger.warning(f"Error processing record: {e}")
            return None
    
    def _normalize_timestamp(self, timestamp: Any) -> str:
        """Normalize timestamp to YYYY-MM-DD format"""
        if not timestamp:
            return None
        
        try:
            if isinstance(timestamp, str):
                # Parse various timestamp formats
                if 'T' in timestamp:
                    dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                else:
                    dt = datetime.strptime(timestamp, '%Y-%m-%d')
                return dt.strftime('%Y-%m-%d')
            else:
                return str(timestamp)
        except Exception:
            return None
    
    def _extract_player_stats(self, record: Dict) -> Dict:
        """Extract and aggregate player statistics"""
        stats = {
            'pts': record.get('PTS', 0),
            'reb': record.get('REB', 0),
            'ast': record.get('AST', 0),
            'stl': record.get('STL', 0),
            'blk': record.get('BLK', 0),
            'efgp': self._safe_float(record.get('EFGP', 0)),
            'tsp': self._safe_float(record.get('TSP', 0)),
            'usgp': self._safe_float(record.get('USGP', 0)),
            'vorp': self._safe_float(record.get('VORP', 0)),
            'minutes': record.get('Minutes', 0),
            'fgp': self._safe_float(record.get('FGP', 0)),
            'threep': self._safe_float(record.get('THREEPP', 0)),
            'ftp': self._safe_float(record.get('FTP', 0))
        }
        
        return stats
    
    def _safe_float(self, value: Any) -> float:
        """Safely convert value to float"""
        try:
            if isinstance(value, str):
                return float(value)
            elif isinstance(value, (int, float)):
                return float(value)
            else:
                return 0.0
        except (ValueError, TypeError):
            return 0.0
    
    def load_dataforbet_data(self) -> pd.DataFrame:
        """Load DataForBet match and player statistics"""
        logger.info("Loading DataForBet data...")
        
        if not self.dataforbet_dir.exists():
            logger.warning(f"DataForBet directory {self.dataforbet_dir} not found")
            if self.test_mode:
                logger.info("Test mode: will create sample data")
                return pd.DataFrame()
            return pd.DataFrame()
        
        # Load matches
        matches_file = self.dataforbet_dir / "matches.txt"
        if not matches_file.exists():
            logger.warning("matches.txt not found")
            if self.test_mode:
                logger.info("Test mode: will create sample data")
                return pd.DataFrame()
            return pd.DataFrame()
        
        try:
            # Try different delimiters
            for delimiter in ['\t', ',', ';']:
                try:
                    matches_df = pd.read_csv(matches_file, delimiter=delimiter)
                    if len(matches_df.columns) > 3:  # Valid delimiter
                        break
                except:
                    continue
            else:
                # Fallback to space-separated
                matches_df = pd.read_csv(matches_file, delim_whitespace=True)
            
            logger.info(f"Loaded {len(matches_df)} DataForBet matches")
            
            # Normalize column names
            matches_df.columns = matches_df.columns.str.lower().str.replace(' ', '_')
            
            # Standardize structure
            processed_matches = []
            for _, row in matches_df.iterrows():
                try:
                    processed_match = {
                        'game_id': f"dfb_{row.get('year', 0)}_{row.get('date', '')}_{row.get('home_team', '')}_{row.get('away_team', '')}",
                        'season': row.get('year', 0),
                        'start_timestamp': row.get('date', ''),
                        'home_team': self._normalize_team_name(row.get('home_team', '')),
                        'away_team': self._normalize_team_name(row.get('away_team', '')),
                        'home_score': row.get('home_score', 0),
                        'away_score': row.get('away_score', 0),
                        'total_points': row.get('total_points', 0),
                        'winner': self._normalize_team_name(row.get('winner', '')),
                        'game_type': 'Regular Season',
                        'arena': '',
                        'attendance': 0
                    }
                    
                    # Add player stats (will be filled from other files)
                    player_stats = {
                        'pts': np.nan, 'reb': np.nan, 'ast': np.nan, 'stl': np.nan, 'blk': np.nan,
                        'efgp': np.nan, 'tsp': np.nan, 'usgp': np.nan, 'vorp': np.nan,
                        'minutes': np.nan, 'fgp': np.nan, 'threep': np.nan, 'ftp': np.nan
                    }
                    processed_match.update(player_stats)
                    
                    processed_matches.append(processed_match)
                    
                except Exception as e:
                    logger.warning(f"Error processing DataForBet match: {e}")
                    continue
            
            return pd.DataFrame(processed_matches)
            
        except Exception as e:
            logger.error(f"Error loading DataForBet data: {e}")
            return pd.DataFrame()
    
    def _normalize_team_name(self, team_name: str) -> str:
        """Normalize team name to standard format"""
        if not team_name:
            return team_name
        
        # Check mapping
        if team_name in self.team_name_mapping:
            return self.team_name_mapping[team_name]
        
        # Try partial matches
        for short_name, full_name in self.team_name_mapping.items():
            if short_name.lower() in team_name.lower() or team_name.lower() in short_name.lower():
                return full_name
        
        return team_name
    
    def merge_datasets(self) -> pd.DataFrame:
        """Merge JSON and DataForBet datasets"""
        logger.info("Merging datasets...")
        
        json_df = self.load_json_data()
        dataforbet_df = self.load_dataforbet_data()
        
        # If no data loaded and in test mode, create sample data
        if json_df.empty and dataforbet_df.empty and self.test_mode:
            logger.info("No real data found, creating sample data...")
            json_df, dataforbet_df = self.create_sample_data()
        
        if json_df.empty and dataforbet_df.empty:
            raise ValueError("No data loaded from either source")
        
        # Combine datasets
        combined_dfs = []
        
        if not json_df.empty:
            combined_dfs.append(json_df)
            logger.info(f"Added {len(json_df)} JSON records")
        
        if not dataforbet_df.empty:
            combined_dfs.append(dataforbet_df)
            logger.info(f"Added {len(dataforbet_df)} DataForBet records")
        
        # Concatenate
        if len(combined_dfs) > 1:
            combined_df = pd.concat(combined_dfs, ignore_index=True)
        else:
            combined_df = combined_dfs[0]
        
        # Remove duplicates
        initial_count = len(combined_df)
        combined_df = combined_df.drop_duplicates(
            subset=['season', 'start_timestamp', 'home_team_id', 'away_team_id'],
            keep='first'
        )
        final_count = len(combined_df)
        
        logger.info(f"Removed {initial_count - final_count} duplicate records")
        logger.info(f"Final dataset: {final_count} records")
        
        return combined_df
    
    def clean_and_prepare_dataset(self, df: pd.DataFrame) -> pd.DataFrame:
        """Clean and prepare final dataset"""
        logger.info("Cleaning and preparing dataset...")
        
        # Convert column names to snake_case
        df.columns = df.columns.str.lower().str.replace(' ', '_')
        
        # Ensure numeric columns are numeric
        numeric_columns = ['home_score', 'away_score', 'total_points', 'attendance', 
                          'pts', 'reb', 'ast', 'stl', 'blk', 'efgp', 'tsp', 'usgp', 'vorp', 
                          'minutes', 'fgp', 'threep', 'ftp']
        
        for col in numeric_columns:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        # Fill missing values
        df = df.fillna({
            'pts': 0, 'reb': 0, 'ast': 0, 'stl': 0, 'blk': 0,
            'efgp': 0, 'tsp': 0, 'usgp': 0, 'vorp': 0,
            'minutes': 0, 'fgp': 0, 'threep': 0, 'ftp': 0,
            'attendance': 0
        })
        
        # Ensure required columns exist
        required_columns = ['game_id', 'season', 'start_timestamp', 'home_team_id', 'away_team_id',
                           'home_score', 'away_score', 'total_points', 'winner']
        
        for col in required_columns:
            if col not in df.columns:
                logger.warning(f"Required column {col} missing, creating with default values")
                if col == 'winner':
                    df[col] = df['home_team_id']  # Default to home team
                else:
                    df[col] = 0
        
        # Sort by season and date
        df = df.sort_values(['season', 'start_timestamp']).reset_index(drop=True)
        
        return df
    
    def prepare_ml_datasets(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series]:
        """Prepare features and labels for machine learning"""
        logger.info("Preparing ML datasets...")
        
        # Select feature columns (exclude target and metadata)
        feature_columns = [col for col in df.columns if col not in [
            'game_id', 'winner', 'start_timestamp', 'arena', 'game_type'
        ]]
        
        # Create features DataFrame
        features_df = df[feature_columns].copy()
        
        # Handle categorical variables
        categorical_columns = ['home_team_id', 'away_team_id']
        for col in categorical_columns:
            if col in features_df.columns:
                features_df[col] = pd.Categorical(features_df[col]).codes
        
        # Create labels Series
        # Convert winner to binary: 1 if home team wins, 0 if away team wins
        labels = (df['winner'] == df['home_team_id']).astype(int)
        
        logger.info(f"Features shape: {features_df.shape}")
        logger.info(f"Labels shape: {labels.shape}")
        
        return features_df, labels
    
    def build_dataset(self) -> None:
        """Main method to build unified dataset"""
        logger.info("Building unified WNBA dataset...")
        
        try:
            # Merge datasets
            merged_df = self.merge_datasets()
            
            # Clean and prepare
            cleaned_df = self.clean_and_prepare_dataset(merged_df)
            
            # Save final dataset
            final_path = self.output_dir / "dataset_final.csv"
            cleaned_df.to_csv(final_path, index=False, encoding='utf-8')
            logger.info(f"Saved final dataset to {final_path}")
            
            # Prepare ML datasets
            features_df, labels = self.prepare_ml_datasets(cleaned_df)
            
            # Save ML datasets
            features_path = self.output_dir / "features.csv"
            labels_path = self.output_dir / "labels.csv"
            
            features_df.to_csv(features_path, index=False, encoding='utf-8')
            labels.to_csv(labels_path, index=False, encoding='utf-8')
            
            logger.info(f"Saved features to {features_path}")
            logger.info(f"Saved labels to {labels_path}")
            
            # Print summary
            self._print_dataset_summary(cleaned_df, features_df, labels)
            
            self.final_dataset = cleaned_df
            
        except Exception as e:
            logger.error(f"Error building dataset: {e}")
            raise
    
    def _print_dataset_summary(self, final_df: pd.DataFrame, features_df: pd.DataFrame, labels: pd.Series):
        """Print dataset summary"""
        print("\n" + "="*60)
        print("WNBA UNIFIED DATASET SUMMARY")
        print("="*60)
        
        print(f"\nFinal Dataset Shape: {final_df.shape}")
        print(f"Features Shape: {features_df.shape}")
        print(f"Labels Shape: {labels.shape}")
        
        print(f"\nColumns in Final Dataset:")
        for col in final_df.columns:
            print(f"  - {col}")
        
        print(f"\nSample Rows:")
        print(final_df.head(3).to_string())
        
        print(f"\nDataset saved to:")
        print(f"  - Final: {self.output_dir}/dataset_final.csv")
        print(f"  - Features: {self.output_dir}/features.csv")
        print(f"  - Labels: {self.output_dir}/labels.csv")
        
        print("="*60)


def main():
    """Main entry point"""
    try:
        # Check if we should run in test mode
        test_mode = len(sys.argv) > 1 and sys.argv[1] == '--test'
        
        # Create builder
        builder = WNBAUnifiedDatasetBuilder(test_mode=test_mode)
        
        # Build dataset
        builder.build_dataset()
        
        logger.info("Dataset build completed successfully!")
        
    except Exception as e:
        logger.error(f"Dataset build failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
