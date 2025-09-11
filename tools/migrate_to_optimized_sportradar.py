#!/usr/bin/env python3
"""
Migration script to replace old Sportradar clients with optimized version
"""

import sys
import os
import logging
from pathlib import Path
from datetime import datetime, date, timedelta

# Add src to path
sys.path.append('src')
sys.path.append('.')

from src.providers.optimized_sportradar_client import OptimizedSportradarClient

logger = logging.getLogger(__name__)

class SportradarMigration:
    """Migrate existing Sportradar usage to optimized client"""
    
    def __init__(self):
        self.optimized_client = OptimizedSportradarClient()
        self.migration_log = []
        
    def migrate_schedule_usage(self, start_date: date, end_date: date) -> dict:
        """
        Migrate schedule fetching to use optimized approach
        Returns comparison of old vs new API call counts
        """
        logger.info(f"Migrating schedule usage for {start_date} to {end_date}")
        
        # Reset stats
        self.optimized_client.reset_stats()
        
        # Get games using optimized method
        games = self.optimized_client.get_games_for_date_range(start_date, end_date)
        
        # Calculate what the old approach would have used
        old_daily_calls = (end_date - start_date).days + 1
        
        # Get current stats
        stats = self.optimized_client.get_stats()
        
        # Calculate savings
        savings = {
            'old_daily_calls': old_daily_calls,
            'new_daily_calls': stats.daily_schedule_calls,
            'league_calls': stats.league_schedule_calls,
            'total_new_calls': stats.total_calls,
            'reduction_percent': ((old_daily_calls - stats.total_calls) / old_daily_calls * 100) if old_daily_calls > 0 else 0,
            'games_found': len(games)
        }
        
        self.migration_log.append({
            'type': 'schedule_migration',
            'date_range': f"{start_date} to {end_date}",
            'savings': savings
        })
        
        logger.info(f"Schedule migration complete: {savings['reduction_percent']:.1f}% reduction")
        return savings
    
    def migrate_team_schedule_usage(self, team_id: str, start_date: date, end_date: date) -> dict:
        """
        Migrate team schedule fetching to use optimized approach
        """
        logger.info(f"Migrating team schedule usage for team {team_id}")
        
        # Reset stats
        self.optimized_client.reset_stats()
        
        # Get team games using optimized method
        team_games = self.optimized_client.get_games_for_team(team_id, start_date, end_date)
        
        # Calculate what the old approach would have used
        old_daily_calls = (end_date - start_date).days + 1
        
        # Get current stats
        stats = self.optimized_client.get_stats()
        
        # Calculate savings
        savings = {
            'team_id': team_id,
            'old_daily_calls': old_daily_calls,
            'new_daily_calls': stats.daily_schedule_calls,
            'league_calls': stats.league_schedule_calls,
            'total_new_calls': stats.total_calls,
            'reduction_percent': ((old_daily_calls - stats.total_calls) / old_daily_calls * 100) if old_daily_calls > 0 else 0,
            'team_games_found': len(team_games)
        }
        
        self.migration_log.append({
            'type': 'team_schedule_migration',
            'team_id': team_id,
            'date_range': f"{start_date} to {end_date}",
            'savings': savings
        })
        
        logger.info(f"Team schedule migration complete: {savings['reduction_percent']:.1f}% reduction")
        return savings
    
    def test_boxscore_optimization(self, game_ids: list) -> dict:
        """
        Test boxscore fetching optimization
        """
        logger.info(f"Testing boxscore optimization for {len(game_ids)} games")
        
        # Reset stats
        self.optimized_client.reset_stats()
        
        # Fetch boxscores
        boxscores = []
        for game_id in game_ids:
            boxscore = self.optimized_client.get_boxscore(game_id)
            if boxscore:
                boxscores.append(boxscore)
        
        # Get stats
        stats = self.optimized_client.get_stats()
        
        results = {
            'game_ids_tested': len(game_ids),
            'boxscores_found': len(boxscores),
            'boxscore_calls': stats.boxscore_calls,
            'cache_hits': stats.cache_hits,
            'cache_misses': stats.cache_misses
        }
        
        self.migration_log.append({
            'type': 'boxscore_optimization',
            'results': results
        })
        
        logger.info(f"Boxscore optimization test complete: {len(boxscores)}/{len(game_ids)} found")
        return results
    
    def run_full_migration_test(self) -> dict:
        """
        Run a comprehensive migration test
        """
        logger.info("Running full migration test")
        
        # Test date ranges
        today = date.today()
        test_ranges = [
            (today - timedelta(days=7), today),  # Last week
            (today - timedelta(days=30), today),  # Last month
            (today, today + timedelta(days=7)),   # Next week
        ]
        
        all_savings = []
        
        for start_date, end_date in test_ranges:
            savings = self.migrate_schedule_usage(start_date, end_date)
            all_savings.append(savings)
        
        # Calculate overall savings
        total_old_calls = sum(s['old_daily_calls'] for s in all_savings)
        total_new_calls = sum(s['total_new_calls'] for s in all_savings)
        overall_reduction = ((total_old_calls - total_new_calls) / total_old_calls * 100) if total_old_calls > 0 else 0
        
        # Print comprehensive report
        self.print_migration_report()
        
        return {
            'total_old_calls': total_old_calls,
            'total_new_calls': total_new_calls,
            'overall_reduction_percent': overall_reduction,
            'test_ranges': len(test_ranges),
            'migration_log': self.migration_log
        }
    
    def print_migration_report(self) -> None:
        """Print comprehensive migration report"""
        print("\n" + "="*60)
        print("SPORTRADAR API OPTIMIZATION MIGRATION REPORT")
        print("="*60)
        
        # Print current stats
        self.optimized_client.print_stats()
        
        # Print migration log
        print("\nMIGRATION LOG:")
        for entry in self.migration_log:
            print(f"\n{entry['type'].upper()}:")
            if 'savings' in entry:
                savings = entry['savings']
                print(f"  Date Range: {entry.get('date_range', 'N/A')}")
                print(f"  Old Daily Calls: {savings.get('old_daily_calls', 0)}")
                print(f"  New Total Calls: {savings.get('total_new_calls', 0)}")
                print(f"  Reduction: {savings.get('reduction_percent', 0):.1f}%")
                print(f"  Games Found: {savings.get('games_found', 0)}")
            elif 'results' in entry:
                results = entry['results']
                print(f"  Games Tested: {results.get('game_ids_tested', 0)}")
                print(f"  Boxscores Found: {results.get('boxscores_found', 0)}")
                print(f"  Cache Hit Rate: {results.get('cache_hits', 0)}/{results.get('cache_hits', 0) + results.get('cache_misses', 0)}")
        
        print("="*60)
    
    def clear_all_caches(self) -> None:
        """Clear all caches to start fresh"""
        self.optimized_client.clear_cache()
        logger.info("All caches cleared")


def main():
    """Main migration function"""
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Create migration instance
    migration = SportradarMigration()
    
    # Run full migration test
    results = migration.run_full_migration_test()
    
    # Print final results
    print(f"\nFINAL RESULTS:")
    print(f"Overall API call reduction: {results['overall_reduction_percent']:.1f}%")
    print(f"Old approach would use: {results['total_old_calls']} calls")
    print(f"New approach uses: {results['total_new_calls']} calls")
    print(f"Total savings: {results['total_old_calls'] - results['total_new_calls']} calls")
    
    # Save results
    results_file = Path(f"logs/sportradar_migration_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    results_file.parent.mkdir(exist_ok=True)
    
    import json
    with open(results_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False, default=str)
    
    print(f"\nDetailed results saved to: {results_file}")


if __name__ == "__main__":
    main()

