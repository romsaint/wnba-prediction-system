#!/usr/bin/env python3
"""
Enhanced Pipeline Integrity Check
Comprehensive file validation and audit
"""

import os
import json
import hashlib
import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any

def get_file_info(file_path: str) -> Dict[str, Any]:
    """Get comprehensive file information"""
    try:
        if not os.path.exists(file_path):
            return {
                'exists': False, 
                'size': 0, 
                'sha256': None, 
                'rows': 0, 
                'schema_ok': False, 
                'nulls_critical': False,
                'notes': 'File not found'
            }
        
        size = os.path.getsize(file_path)
        sha256 = hashlib.sha256(open(file_path, 'rb').read()).hexdigest()
        
        # Try to read as parquet
        try:
            df = pd.read_parquet(file_path)
            rows = len(df)
            schema_ok = True
            nulls_critical = df.isnull().any().any()
            notes = f'Parquet file with {rows} rows'
        except:
            try:
                df = pd.read_csv(file_path)
                rows = len(df)
                schema_ok = True
                nulls_critical = df.isnull().any().any()
                notes = f'CSV file with {rows} rows'
            except:
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    rows = len(content.split('\n'))
                    schema_ok = True
                    nulls_critical = False
                    notes = f'Text file with {rows} lines'
                except:
                    rows = 0
                    schema_ok = False
                    nulls_critical = False
                    notes = 'Unreadable file'
        
        return {
            'exists': True,
            'size': size,
            'sha256': sha256,
            'rows': rows,
            'schema_ok': schema_ok,
            'nulls_critical': nulls_critical,
            'notes': notes
        }
    except Exception as e:
        return {
            'exists': False, 
            'size': 0, 
            'sha256': None, 
            'rows': 0, 
            'schema_ok': False, 
            'nulls_critical': False, 
            'error': str(e),
            'notes': f'Error: {str(e)}'
        }

def check_upcoming_reports() -> List[Dict[str, Any]]:
    """Check all upcoming match reports"""
    reports_dir = Path("reports/upcoming")
    if not reports_dir.exists():
        return []
    
    results = []
    for match_dir in reports_dir.iterdir():
        if match_dir.is_dir():
            match_info = {
                'match_dir': str(match_dir),
                'files': {}
            }
            
            # Check each expected file
            expected_files = [
                'h2h_report.md',
                'last10_home.md', 
                'last10_away.md',
                'players_home.md',
                'players_away.md',
                'prediction.md',
                'all_stat.md'
            ]
            
            for file_name in expected_files:
                file_path = match_dir / file_name
                match_info['files'][file_name] = get_file_info(str(file_path))
            
            results.append(match_info)
    
    return results

def check_data_files() -> Dict[str, Any]:
    """Check core data files"""
    data_files = {
        'matches': 'data/parquet/matches/wnba_real_matches.parquet',
        'player_stats': 'data/player_stats/wnba_player_stats.parquet',
        'predictions': 'data/predictions/wnba_match_predictions.parquet',
        'historical_odds': 'data/historical_odds/wnba_historical_odds_full.parquet'
    }
    
    results = {}
    for name, path in data_files.items():
        results[name] = get_file_info(path)
    
    return results

def check_logs() -> Dict[str, Any]:
    """Check log files for errors"""
    log_files = [
        'logs/pipeline_run.log',
        'logs/boxscore_failed.log'
    ]
    
    results = {}
    error_count = 0
    warning_count = 0
    
    for log_file in log_files:
        if os.path.exists(log_file):
            try:
                with open(log_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                errors = [line for line in content.split('\n') if 'ERROR' in line or 'EXCEPTION' in line]
                warnings = [line for line in content.split('\n') if 'WARNING' in line]
                
                error_count += len(errors)
                warning_count += len(warnings)
                
                results[log_file] = {
                    'exists': True,
                    'size': len(content),
                    'errors': len(errors),
                    'warnings': len(warnings),
                    'error_lines': errors[:10]  # First 10 error lines
                }
            except Exception as e:
                results[log_file] = {
                    'exists': True,
                    'error': str(e)
                }
        else:
            results[log_file] = {'exists': False}
    
    return {
        'files': results,
        'total_errors': error_count,
        'total_warnings': warning_count
    }

def main():
    """Run comprehensive integrity check"""
    print("Enhanced Pipeline Integrity Check")
    print("=" * 50)
    
    # Check data files
    print("\n1. Data Files Check:")
    data_results = check_data_files()
    for name, info in data_results.items():
        print(f"  {name}: {'✓' if info['exists'] and info['schema_ok'] else '✗'} {info['notes']}")
    
    # Check upcoming reports
    print("\n2. Upcoming Reports Check:")
    report_results = check_upcoming_reports()
    print(f"  Found {len(report_results)} match reports")
    
    for match in report_results:
        match_name = Path(match['match_dir']).name
        file_count = sum(1 for f in match['files'].values() if f['exists'])
        total_files = len(match['files'])
        print(f"  {match_name}: {file_count}/{total_files} files present")
    
    # Check logs
    print("\n3. Log Files Check:")
    log_results = check_logs()
    print(f"  Total errors: {log_results['total_errors']}")
    print(f"  Total warnings: {log_results['total_warnings']}")
    
    # Generate summary
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    
    summary = {
        'run_timestamp': datetime.now().isoformat(),
        'data_files': data_results,
        'upcoming_reports': report_results,
        'log_analysis': log_results,
        'status': 'PASS' if log_results['total_errors'] == 0 else 'FAIL'
    }
    
    # Save JSON summary
    summary_file = f"reports/validation/enhanced_run_summary_{timestamp}.json"
    os.makedirs(os.path.dirname(summary_file), exist_ok=True)
    
    with open(summary_file, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False, default=str)
    
    print(f"\n4. Summary saved to: {summary_file}")
    print(f"   Status: {summary['status']}")
    
    return summary

if __name__ == "__main__":
    main()

