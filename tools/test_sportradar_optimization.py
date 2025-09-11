#!/usr/bin/env python3
"""
Test Sportradar API optimization
Compare old vs new approach and verify 80%+ reduction in daily_schedule calls
"""

import sys
import os
import logging
from datetime import datetime, date, timedelta
from pathlib import Path

# Add src to path
sys.path.append('src')
sys.path.append('.')

from src.providers.optimized_sportradar_client import OptimizedSportradarClient
from src.providers.boxscore_client import BoxscoreClient

logger = logging.getLogger(__name__)

class SportradarOptimizationTest:
    """Test suite for Sportradar API optimization"""
    
    def __init__(self):
        self.optimized_client = OptimizedSportradarClient()
        self.boxscore_client = BoxscoreClient()
        self.test_results = []
        
    def test_schedule_optimization(self, start_date: date, end_date: date) -> dict:
        """
        Test schedule fetching optimization
        Compare old approach (daily_schedule for each day) vs new approach (league_schedule + cache)
        """
        logger.info(f"Testing schedule optimization for {start_date} to {end_date}")
        
        # Reset stats
        self.optimized_client.reset_stats()
        
        # Calculate what old approach would use
        old_daily_calls = (end_date - start_date).days + 1
        
        # Test new approach
        games = self.optimized_client.get_games_for_date_range(start_date, end_date)
        
        # Get stats
        stats = self.optimized_client.get_stats()
        
        # Calculate savings
        reduction_percent = ((old_daily_calls - stats.total_calls) / old_daily_calls * 100) if old_daily_calls > 0 else 0
        
        result = {
            'test_type': 'schedule_optimization',
            'date_range': f"{start_date} to {end_date}",
            'old_daily_calls': old_daily_calls,
            'new_daily_calls': stats.daily_schedule_calls,
            'new_league_calls': stats.league_schedule_calls,
            'new_total_calls': stats.total_calls,
            'reduction_percent': reduction_percent,
            'games_found': len(games),
            'cache_hit_rate': stats.cache_hits / (stats.cache_hits + stats.cache_misses) * 100 if (stats.cache_hits + stats.cache_misses) > 0 else 0
        }
        
        self.test_results.append(result)
        
        logger.info(f"Schedule optimization test: {reduction_percent:.1f}% reduction")
        return result
    
    def test_team_schedule_optimization(self, team_id: str, start_date: date, end_date: date) -> dict:
        """
        Test team schedule fetching optimization
        """
        logger.info(f"Testing team schedule optimization for team {team_id}")
        
        # Reset stats
        self.optimized_client.reset_stats()
        
        # Calculate what old approach would use
        old_daily_calls = (end_date - start_date).days + 1
        
        # Test new approach
        team_games = self.optimized_client.get_games_for_team(team_id, start_date, end_date)
        
        # Get stats
        stats = self.optimized_client.get_stats()
        
        # Calculate savings
        reduction_percent = ((old_daily_calls - stats.total_calls) / old_daily_calls * 100) if old_daily_calls > 0 else 0
        
        result = {
            'test_type': 'team_schedule_optimization',
            'team_id': team_id,
            'date_range': f"{start_date} to {end_date}",
            'old_daily_calls': old_daily_calls,
            'new_daily_calls': stats.daily_schedule_calls,
            'new_league_calls': stats.league_schedule_calls,
            'new_total_calls': stats.total_calls,
            'reduction_percent': reduction_percent,
            'team_games_found': len(team_games),
            'cache_hit_rate': stats.cache_hits / (stats.cache_hits + stats.cache_misses) * 100 if (stats.cache_hits + stats.cache_misses) > 0 else 0
        }
        
        self.test_results.append(result)
        
        logger.info(f"Team schedule optimization test: {reduction_percent:.1f}% reduction")
        return result
    
    def test_boxscore_optimization(self, game_ids: list) -> dict:
        """
        Test boxscore fetching optimization
        """
        logger.info(f"Testing boxscore optimization for {len(game_ids)} games")
        
        # Reset stats
        self.optimized_client.reset_stats()
        
        # Test boxscore fetching
        boxscores = []
        for game_id in game_ids:
            boxscore = self.optimized_client.get_boxscore(game_id)
            if boxscore:
                boxscores.append(boxscore)
        
        # Get stats
        stats = self.optimized_client.get_stats()
        
        result = {
            'test_type': 'boxscore_optimization',
            'game_ids_tested': len(game_ids),
            'boxscores_found': len(boxscores),
            'boxscore_calls': stats.boxscore_calls,
            'cache_hits': stats.cache_hits,
            'cache_misses': stats.cache_misses,
            'cache_hit_rate': stats.cache_hits / (stats.cache_hits + stats.cache_misses) * 100 if (stats.cache_hits + stats.cache_misses) > 0 else 0
        }
        
        self.test_results.append(result)
        
        logger.info(f"Boxscore optimization test: {len(boxscores)}/{len(game_ids)} found")
        return result
    
    def test_comprehensive_optimization(self) -> dict:
        """
        Run comprehensive optimization test
        """
        logger.info("Running comprehensive optimization test")
        
        # Test different scenarios
        today = date.today()
        test_scenarios = [
            {
                'name': 'Last Week',
                'start_date': today - timedelta(days=7),
                'end_date': today
            },
            {
                'name': 'Last Month',
                'start_date': today - timedelta(days=30),
                'end_date': today
            },
            {
                'name': 'Next Week',
                'start_date': today,
                'end_date': today + timedelta(days=7)
            }
        ]
        
        all_reductions = []
        
        for scenario in test_scenarios:
            logger.info(f"Testing scenario: {scenario['name']}")
            result = self.test_schedule_optimization(
                scenario['start_date'], 
                scenario['end_date']
            )
            all_reductions.append(result['reduction_percent'])
        
        # Calculate overall metrics
        avg_reduction = sum(all_reductions) / len(all_reductions) if all_reductions else 0
        min_reduction = min(all_reductions) if all_reductions else 0
        max_reduction = max(all_reductions) if all_reductions else 0
        
        # Test boxscore optimization with some sample game IDs
        sample_game_ids = [
            "sr:match:46601521",  # Example from 2024
            "sr:match:46601522",
            "sr:match:46601523"
        ]
        
        boxscore_result = self.test_boxscore_optimization(sample_game_ids)
        
        comprehensive_result = {
            'test_type': 'comprehensive_optimization',
            'scenarios_tested': len(test_scenarios),
            'average_reduction_percent': avg_reduction,
            'min_reduction_percent': min_reduction,
            'max_reduction_percent': max_reduction,
            'boxscore_test': boxscore_result,
            'all_scenario_results': all_reductions
        }
        
        self.test_results.append(comprehensive_result)
        
        logger.info(f"Comprehensive test complete: {avg_reduction:.1f}% average reduction")
        return comprehensive_result
    
    def print_test_report(self) -> None:
        """Print comprehensive test report"""
        print("\n" + "="*70)
        print("SPORTRADAR API OPTIMIZATION TEST REPORT")
        print("="*70)
        
        # Print individual test results
        for i, result in enumerate(self.test_results, 1):
            print(f"\nTest {i}: {result['test_type'].upper()}")
            print("-" * 50)
            
            if 'date_range' in result:
                print(f"Date Range: {result['date_range']}")
            
            if 'old_daily_calls' in result:
                print(f"Old Daily Calls: {result['old_daily_calls']}")
                print(f"New Total Calls: {result['new_total_calls']}")
                print(f"Reduction: {result['reduction_percent']:.1f}%")
            
            if 'games_found' in result:
                print(f"Games Found: {result['games_found']}")
            
            if 'team_games_found' in result:
                print(f"Team Games Found: {result['team_games_found']}")
            
            if 'boxscores_found' in result:
                print(f"Boxscores Found: {result['boxscores_found']}/{result['game_ids_tested']}")
            
            if 'cache_hit_rate' in result:
                print(f"Cache Hit Rate: {result['cache_hit_rate']:.1f}%")
        
        # Print summary
        print("\n" + "="*70)
        print("SUMMARY")
        print("="*70)
        
        # Calculate overall metrics
        schedule_tests = [r for r in self.test_results if 'reduction_percent' in r and r['test_type'] != 'comprehensive_optimization']
        if schedule_tests:
            avg_reduction = sum(r['reduction_percent'] for r in schedule_tests) / len(schedule_tests)
            print(f"Average API Call Reduction: {avg_reduction:.1f}%")
            
            # Check if we achieved 80%+ reduction
            if avg_reduction >= 80:
                print("✅ SUCCESS: Achieved 80%+ reduction in API calls")
            else:
                print(f"⚠️  PARTIAL: Achieved {avg_reduction:.1f}% reduction (target: 80%+)")
        
        # Print current API stats
        print("\nCurrent API Call Statistics:")
        self.optimized_client.print_stats()
        
        print("="*70)
    
    def save_test_results(self) -> str:
        """Save test results to file"""
        results_file = Path(f"logs/sportradar_optimization_test_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        results_file.parent.mkdir(exist_ok=True)
        
        import json
        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump(self.test_results, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"Test results saved to: {results_file}")
        return str(results_file)


def main():
    """Main test function"""
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Create test instance
    test = SportradarOptimizationTest()
    
    # Run comprehensive test
    print("Starting Sportradar API optimization test...")
    comprehensive_result = test.test_comprehensive_optimization()
    
    # Print report
    test.print_test_report()
    
    # Save results
    results_file = test.save_test_results()
    
    # Final assessment
    avg_reduction = comprehensive_result.get('average_reduction_percent', 0)
    if avg_reduction >= 80:
        print(f"\n🎉 OPTIMIZATION SUCCESS: {avg_reduction:.1f}% average reduction achieved!")
        print("The optimized Sportradar client is ready for production use.")
    else:
        print(f"\n⚠️  OPTIMIZATION PARTIAL: {avg_reduction:.1f}% average reduction achieved.")
        print("Consider additional optimizations to reach 80%+ target.")
    
    print(f"\nDetailed results saved to: {results_file}")


if __name__ == "__main__":
    main()

