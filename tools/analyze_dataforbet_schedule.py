#!/usr/bin/env python3
"""
Analyze DataForBet WNBA Schedule
Find games that are not yet completed
"""

import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DataForBetScheduleAnalyzer:
    """Analyzes DataForBet WNBA schedule to find upcoming games"""
    
    def __init__(self):
        self.schedule_file = Path("dataforbet/schedules/2025-schedule.json")
        self.schedule_data = None
    
    def load_schedule(self) -> bool:
        """Load schedule data from JSON file"""
        try:
            if not self.schedule_file.exists():
                logger.error(f"Schedule file not found: {self.schedule_file}")
                return False
            
            with open(self.schedule_file, 'r', encoding='utf-8') as f:
                self.schedule_data = json.load(f)
            
            logger.info(f"Loaded schedule with {len(self.schedule_data.get('games', []))} games")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load schedule: {e}")
            return False
    
    def analyze_games(self) -> Dict:
        """Analyze all games and categorize them"""
        if not self.schedule_data:
            logger.error("No schedule data loaded")
            return {}
        
        games = self.schedule_data.get('games', [])
        
        analysis = {
            'total_games': len(games),
            'completed_games': 0,
            'upcoming_games': 0,
            'other_status_games': 0,
            'status_breakdown': {},
            'upcoming_games_list': [],
            'recent_completed': []
        }
        
        today = datetime.now().date()
        
        for game in games:
            status = game.get('status', 'unknown')
            scheduled_str = game.get('scheduled', '')
            
            # Count by status
            analysis['status_breakdown'][status] = analysis['status_breakdown'].get(status, 0) + 1
            
            if status == 'closed':
                analysis['completed_games'] += 1
                
                # Check if recently completed (last 7 days)
                try:
                    scheduled_date = datetime.fromisoformat(scheduled_str.replace('Z', '+00:00')).date()
                    if today - scheduled_date <= timedelta(days=7):
                        analysis['recent_completed'].append({
                            'date': scheduled_date.strftime('%Y-%m-%d'),
                            'home_team': game['home']['name'],
                            'away_team': game['away']['name'],
                            'home_score': game.get('home_points', 0),
                            'away_score': game.get('away_points', 0),
                            'venue': game.get('venue', {}).get('name', 'Unknown')
                        })
                except:
                    pass
                    
            elif status in ['scheduled', 'live', 'halftime', 'delayed']:
                analysis['upcoming_games'] += 1
                
                # Get upcoming game details
                try:
                    scheduled_date = datetime.fromisoformat(scheduled_str.replace('Z', '+00:00')).date()
                    
                    upcoming_game = {
                        'date': scheduled_date.strftime('%Y-%m-%d'),
                        'home_team': game['home']['name'],
                        'away_team': game['away']['name'],
                        'status': status,
                        'venue': game.get('venue', {}).get('name', 'Unknown'),
                        'game_id': game.get('id', ''),
                        'scheduled_time': scheduled_str
                    }
                    
                    analysis['upcoming_games_list'].append(upcoming_game)
                    
                except Exception as e:
                    logger.warning(f"Failed to parse date for game: {e}")
                    
            else:
                analysis['other_status_games'] += 1
        
        # Sort upcoming games by date
        analysis['upcoming_games_list'].sort(key=lambda x: x['date'])
        
        # Sort recent completed by date (most recent first)
        analysis['recent_completed'].sort(key=lambda x: x['date'], reverse=True)
        
        return analysis
    
    def find_next_3_days_games(self) -> List[Dict]:
        """Find games scheduled for next 3 days"""
        if not self.schedule_data:
            return []
        
        today = datetime.now().date()
        tomorrow = today + timedelta(days=1)
        day_after_tomorrow = today + timedelta(days=2)
        
        target_dates = [today, tomorrow, day_after_tomorrow]
        target_dates_str = [d.strftime('%Y-%m-%d') for d in target_dates]
        
        logger.info(f"Looking for games on: {target_dates_str}")
        
        next_3_days_games = []
        
        for game in self.schedule_data.get('games', []):
            if game.get('status') == 'closed':
                continue
                
            scheduled_str = game.get('scheduled', '')
            try:
                scheduled_date = datetime.fromisoformat(scheduled_str.replace('Z', '+00:00')).date()
                scheduled_date_str = scheduled_date.strftime('%Y-%m-%d')
                
                if scheduled_date_str in target_dates_str:
                    next_3_days_games.append({
                        'date': scheduled_date_str,
                        'home_team': game['home']['name'],
                        'away_team': game['away']['name'],
                        'status': game.get('status', 'unknown'),
                        'venue': game.get('venue', {}).get('name', 'Unknown'),
                        'game_id': game.get('id', ''),
                        'scheduled_time': scheduled_str
                    })
                    
            except Exception as e:
                logger.warning(f"Failed to parse date for game: {e}")
        
        # Sort by date
        next_3_days_games.sort(key=lambda x: x['date'])
        
        return next_3_days_games
    
    def print_analysis(self, analysis: Dict):
        """Print analysis results"""
        print("\n" + "="*80)
        print("DATAFORBET WNBA SCHEDULE ANALYSIS")
        print("="*80)
        
        print(f"\n📊 OVERVIEW:")
        print(f"  Total Games: {analysis['total_games']}")
        print(f"  Completed Games: {analysis['completed_games']}")
        print(f"  Upcoming Games: {analysis['upcoming_games']}")
        print(f"  Other Status: {analysis['other_status_games']}")
        
        print(f"\n📋 STATUS BREAKDOWN:")
        for status, count in analysis['status_breakdown'].items():
            print(f"  {status}: {count}")
        
        if analysis['upcoming_games_list']:
            print(f"\n🔮 UPCOMING GAMES:")
            for game in analysis['upcoming_games_list']:
                print(f"  {game['date']}: {game['away_team']} @ {game['home_team']} ({game['venue']}) - {game['status']}")
        else:
            print(f"\n❌ NO UPCOMING GAMES FOUND")
        
        if analysis['recent_completed']:
            print(f"\n✅ RECENTLY COMPLETED (Last 7 days):")
            for game in analysis['recent_completed'][:5]:  # Show last 5
                print(f"  {game['date']}: {game['away_team']} @ {game['home_team']} ({game['home_score']}-{game['away_score']})")
        
        # Check next 3 days specifically
        next_3_days = self.find_next_3_days_games()
        if next_3_days:
            print(f"\n📅 GAMES IN NEXT 3 DAYS:")
            for game in next_3_days:
                print(f"  {game['date']}: {game['away_team']} @ {game['home_team']} ({game['venue']}) - {game['status']}")
        else:
            print(f"\n❌ NO GAMES SCHEDULED FOR NEXT 3 DAYS")

def main():
    """Main execution function"""
    print("[ANALYSIS] Analyzing DataForBet WNBA Schedule")
    print("=" * 60)
    
    analyzer = DataForBetScheduleAnalyzer()
    
    try:
        # Load schedule
        if not analyzer.load_schedule():
            print("[ERROR] Failed to load schedule")
            return False
        
        # Analyze games
        analysis = analyzer.analyze_games()
        
        # Print results
        analyzer.print_analysis(analysis)
        
        return True
        
    except Exception as e:
        print(f"[ERROR] Analysis failed: {e}")
        return False

if __name__ == "__main__":
    success = main()
    if success:
        print("\n[SUCCESS] Schedule analysis completed!")
    else:
        print("\n[ERROR] Schedule analysis failed!")


