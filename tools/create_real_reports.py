#!/usr/bin/env python3
"""
Real WNBA Report System
Creates comprehensive match reports with real data and real odds
"""

import pandas as pd
import numpy as np
from pathlib import Path
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import sys
sys.path.append('src')

from espn_manager import ESPNManager
from providers.theoddsapi_client import TheOddsApiClient

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class RealWNBAReportGenerator:
    """Real WNBA report generator using real data and odds"""
    
    def __init__(self):
        self.base_dir = Path(".")
        self.data_dir = self.base_dir / "data"
        self.analysis_dir = self.data_dir / "analysis"
        self.reports_dir = self.base_dir / "reports/upcoming"
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        
        # Load analysis data
        self.h2h_df = self._load_analysis_data("h2h_analysis.parquet")
        self.last10_df = self._load_analysis_data("last10_analysis.parquet")
        self.team_df = self._load_analysis_data("team_analysis.parquet")
        self.matches_df = self._load_real_matches()
        
        # Initialize APIs
        self.espn_manager = ESPNManager()
        self.odds_client = TheOddsApiClient()
        
        logger.info("Real WNBA Report Generator initialized")
    
    def _load_analysis_data(self, filename: str) -> pd.DataFrame:
        """Load analysis data from parquet file"""
        file_path = self.analysis_dir / filename
        if file_path.exists():
            df = pd.read_parquet(file_path)
            logger.info(f"Loaded {len(df)} records from {filename}")
            return df
        else:
            logger.warning(f"File not found: {filename}")
            return pd.DataFrame()
    
    def _load_real_matches(self) -> pd.DataFrame:
        """Load real match data"""
        parquet_file = self.data_dir / "parquet/matches/wnba_real_matches.parquet"
        if parquet_file.exists():
            df = pd.read_parquet(parquet_file)
            df['date'] = pd.to_datetime(df['date'])
            return df
        else:
            return pd.DataFrame()
    
    def _standardize_team_names(self, team_name: str) -> str:
        """Standardize team names"""
        team_mapping = {
            'Sparks': 'Los Angeles Sparks',
            'Mystics': 'Washington Mystics',
            'Valkyries': 'Golden State Valkyries',
            'Fever': 'Indiana Fever',
            'Sun': 'Connecticut Sun',
            'Dream': 'Atlanta Dream',
            'Storm': 'Seattle Storm',
            'Liberty': 'New York Liberty',
            'Mercury': 'Phoenix Mercury',
            'Wings': 'Dallas Wings',
            'Lynx': 'Minnesota Lynx',
            'Aces': 'Las Vegas Aces',
            'Sky': 'Chicago Sky'
        }
        return team_mapping.get(team_name, team_name)
    
    def get_upcoming_matches(self) -> List[Dict]:
        """Get upcoming matches from ESPN API"""
        try:
            schedule = self.espn_manager.get_3_day_schedule()
            if schedule.empty:
                logger.warning("No upcoming matches found")
                return []
            
            matches = []
            for _, row in schedule.iterrows():
                home_team = self._standardize_team_names(row['home_team'])
                away_team = self._standardize_team_names(row['away_team'])
                
                matches.append({
                    'date': row['date'],
                    'home_team': home_team,
                    'away_team': away_team,
                    'time': row.get('time', 'TBD')
                })
            
            logger.info(f"Found {len(matches)} upcoming matches")
            return matches
            
        except Exception as e:
            logger.error(f"Failed to get upcoming matches: {e}")
            return []
    
    def get_real_odds(self, home_team: str, away_team: str) -> Dict:
        """Get real odds from TheOddsAPI with better team matching"""
        try:
            odds_data = self.odds_client.get_odds("basketball_wnba")
            
            # Find the specific match with better matching
            for event in odds_data:
                home_team_api = event.get('home_team', '')
                away_team_api = event.get('away_team', '')
                
                # Try to match team names with more flexible logic
                if self._match_teams_flexible(home_team, home_team_api) and self._match_teams_flexible(away_team, away_team_api):
                    logger.info(f"Found odds for {home_team} vs {away_team} (API: {home_team_api} vs {away_team_api})")
                    
                    # Extract odds from bookmakers
                    bookmakers = event.get('bookmakers', [])
                    if bookmakers:
                        # Use the first bookmaker
                        bookmaker = bookmakers[0]
                        markets = bookmaker.get('markets', [])
                        
                        odds = {
                            'bookmaker': bookmaker.get('title', 'Unknown'),
                            'last_updated': event.get('last_update', 'N/A')
                        }
                        
                        for market in markets:
                            market_key = market.get('key', '')
                            
                            if market_key == 'h2h':  # Moneyline
                                outcomes = market.get('outcomes', [])
                                moneyline = {}
                                for outcome in outcomes:
                                    if outcome.get('name') == home_team_api:
                                        moneyline['home'] = outcome.get('price', 'N/A')
                                    elif outcome.get('name') == away_team_api:
                                        moneyline['away'] = outcome.get('price', 'N/A')
                                odds['moneyline'] = moneyline
                            
                            elif market_key == 'spreads':  # Point spread
                                outcomes = market.get('outcomes', [])
                                spread = {}
                                for outcome in outcomes:
                                    if outcome.get('name') == home_team_api:
                                        spread['home_line'] = outcome.get('point', 'N/A')
                                        spread['home_odds'] = outcome.get('price', 'N/A')
                                    elif outcome.get('name') == away_team_api:
                                        spread['away_line'] = outcome.get('point', 'N/A')
                                        spread['away_odds'] = outcome.get('price', 'N/A')
                                odds['spread'] = spread
                            
                            elif market_key == 'totals':  # Total points
                                outcomes = market.get('outcomes', [])
                                totals = {}
                                for outcome in outcomes:
                                    if outcome.get('name') == 'Over':
                                        totals['line'] = outcome.get('point', 'N/A')
                                        totals['over_odds'] = outcome.get('price', 'N/A')
                                    elif outcome.get('name') == 'Under':
                                        totals['under_odds'] = outcome.get('price', 'N/A')
                                odds['totals'] = totals
                        
                        return odds
            
            logger.warning(f"No odds found for {home_team} vs {away_team}")
            return {}
            
        except Exception as e:
            logger.warning(f"Failed to fetch odds for {home_team} vs {away_team}: {e}")
            return {}
    
    def _match_teams_flexible(self, team1: str, team2: str) -> bool:
        """More flexible team name matching"""
        t1 = team1.lower().replace(' ', '').replace('-', '')
        t2 = team2.lower().replace(' ', '').replace('-', '')
        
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
        
        # Check if any word matches
        t1_words = t1.split()
        t2_words = t2.split()
        for word1 in t1_words:
            for word2 in t2_words:
                if word1 == word2 and len(word1) > 2:
                    return True
        
        return False
    
    def get_h2h_matches(self, team1: str, team2: str) -> pd.DataFrame:
        """Get H2H matches between two teams"""
        h2h_matches = self.matches_df[
            ((self.matches_df['home_team_name'] == team1) & (self.matches_df['away_team_name'] == team2)) |
            ((self.matches_df['home_team_name'] == team2) & (self.matches_df['away_team_name'] == team1))
        ].sort_values('date', ascending=False)
        
        return h2h_matches
    
    def get_last10_matches(self, team: str) -> pd.DataFrame:
        """Get last 10 matches for a team"""
        team_matches = self.matches_df[
            (self.matches_df['home_team_name'] == team) |
            (self.matches_df['away_team_name'] == team)
        ].sort_values('date', ascending=False).head(10)
        
        return team_matches
    
    def get_team_stats(self, team_name: str) -> Dict:
        """Get team statistics"""
        # Get last 10 stats
        last10_stats = self.last10_df[self.last10_df['team'] == team_name]
        if not last10_stats.empty:
            last10 = last10_stats.iloc[0].to_dict()
        else:
            last10 = {}
        
        # Get overall team stats
        team_stats = self.team_df[self.team_df['team'] == team_name]
        if not team_stats.empty:
            team = team_stats.iloc[0].to_dict()
        else:
            team = {}
        
        return {
            'last10': last10,
            'overall': team
        }
    
    def calculate_prediction(self, home_team: str, away_team: str, odds_data: Dict) -> Dict:
        """Calculate prediction based on real data"""
        # Get team statistics
        home_stats = self.get_team_stats(home_team)
        away_stats = self.get_team_stats(away_team)
        
        # Get H2H stats
        h2h_matches = self.get_h2h_matches(home_team, away_team)
        h2h_stats = {}
        if not h2h_matches.empty:
            total_games = len(h2h_matches)
            home_wins = 0
            total_points = 0
            
            for _, match in h2h_matches.iterrows():
                if match['home_team_name'] == home_team:
                    if match['home_points'] > match['away_points']:
                        home_wins += 1
                else:
                    if match['away_points'] > match['home_points']:
                        home_wins += 1
                total_points += match['total_points']
            
            h2h_stats = {
                'total_games': total_games,
                'home_wins': home_wins,
                'home_win_rate': home_wins / total_games,
                'avg_total_points': total_points / total_games
            }
        
        # Calculate prediction factors
        home_score = 0
        away_score = 0
        
        # Factor 1: Recent form (30% weight)
        if home_stats.get('last10'):
            home_score += home_stats['last10']['win_rate'] * 30
        if away_stats.get('last10'):
            away_score += away_stats['last10']['win_rate'] * 30
        
        # Factor 2: H2H history (25% weight)
        if h2h_stats:
            home_score += h2h_stats['home_win_rate'] * 25
            away_score += (1 - h2h_stats['home_win_rate']) * 25
        
        # Factor 3: Home court advantage (15% weight)
        home_score += 15
        
        # Factor 4: Offensive efficiency (15% weight)
        if home_stats.get('last10') and away_stats.get('last10'):
            home_off_eff = home_stats['last10']['avg_points_for']
            away_off_eff = away_stats['last10']['avg_points_for']
            if home_off_eff > away_off_eff:
                home_score += 15
            else:
                away_score += 15
        
        # Factor 5: Defensive efficiency (15% weight)
        if home_stats.get('last10') and away_stats.get('last10'):
            home_def_eff = home_stats['last10']['avg_points_against']
            away_def_eff = away_stats['last10']['avg_points_against']
            if home_def_eff < away_def_eff:
                home_score += 15
            else:
                away_score += 15
        
        # Normalize to probabilities
        total_score = home_score + away_score
        home_prob = home_score / total_score
        away_prob = away_score / total_score
        
        # Determine winner and confidence
        if home_prob > away_prob:
            predicted_winner = home_team
            confidence = home_prob - away_prob
        else:
            predicted_winner = away_team
            confidence = away_prob - home_prob
        
        # Calculate predicted total points
        predicted_total = 160  # Default
        if h2h_stats:
            predicted_total = h2h_stats['avg_total_points']
        elif home_stats.get('last10') and away_stats.get('last10'):
            home_avg = home_stats['last10']['avg_points_for'] + home_stats['last10']['avg_points_against']
            away_avg = away_stats['last10']['avg_points_for'] + away_stats['last10']['avg_points_against']
            predicted_total = (home_avg + away_avg) / 2
        
        return {
            'home_team': home_team,
            'away_team': away_team,
            'predicted_winner': predicted_winner,
            'home_win_probability': home_prob,
            'away_win_probability': away_prob,
            'confidence': confidence,
            'predicted_total_points': predicted_total,
            'odds_data': odds_data,
            'home_stats': home_stats,
            'away_stats': away_stats,
            'h2h_stats': h2h_stats
        }
    
    def create_match_report(self, match: Dict) -> str:
        """Create a comprehensive match report"""
        home_team = match['home_team']
        away_team = match['away_team']
        date = match['date']
        
        # Get real odds
        odds_data = self.get_real_odds(home_team, away_team)
        
        # Calculate prediction
        prediction = self.calculate_prediction(home_team, away_team, odds_data)
        
        # Get H2H matches
        h2h_matches = self.get_h2h_matches(home_team, away_team)
        
        # Get last 10 matches for both teams
        home_last10 = self.get_last10_matches(home_team)
        away_last10 = self.get_last10_matches(away_team)
        
        # Create report content
        report_content = f"""# COMPREHENSIVE MATCH PREDICTION

**Match**: {home_team} vs {away_team}
**Date**: {date}
**Analysis Date**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## TEAM STRENGTH ANALYSIS

### {home_team} (Home)
"""
        
        if prediction['home_stats'].get('last10'):
            home_last10_stats = prediction['home_stats']['last10']
            report_content += f"""**Recent Form**: {home_last10_stats.get('wins', 0)}-{home_last10_stats.get('losses', 0)} ({home_last10_stats.get('win_rate', 0):.1%})
**Offensive Rating**: {home_last10_stats.get('avg_points_for', 0):.1f} PPG
**Defensive Rating**: {home_last10_stats.get('avg_points_against', 0):.1f} PPG
**Net Rating**: {home_last10_stats.get('avg_margin', 0):+.1f}
"""
        else:
            report_content += "**Recent Form**: No data available\n"
        
        report_content += f"""
### {away_team} (Away)
"""
        
        if prediction['away_stats'].get('last10'):
            away_last10_stats = prediction['away_stats']['last10']
            report_content += f"""**Recent Form**: {away_last10_stats.get('wins', 0)}-{away_last10_stats.get('losses', 0)} ({away_last10_stats.get('win_rate', 0):.1%})
**Offensive Rating**: {away_last10_stats.get('avg_points_for', 0):.1f} PPG
**Defensive Rating**: {away_last10_stats.get('avg_points_against', 0):.1f} PPG
**Net Rating**: {away_last10_stats.get('avg_margin', 0):+.1f}
"""
        else:
            report_content += "**Recent Form**: No data available\n"
        
        # H2H Analysis
        report_content += f"""
## HEAD-TO-HEAD ANALYSIS

"""
        
        if prediction['h2h_stats']:
            h2h = prediction['h2h_stats']
            report_content += f"""**Total Meetings**: {h2h['total_games']}
**{home_team} Record**: {h2h['home_wins']}-{h2h['total_games'] - h2h['home_wins']} ({h2h['home_win_rate']:.1%})
**Average Total Points**: {h2h['avg_total_points']:.1f}
"""
        else:
            report_content += "**No H2H data available**\n"
        
        # Betting Analysis
        report_content += f"""
## BETTING ANALYSIS

"""
        
        if odds_data:
            report_content += f"**Bookmaker**: {odds_data.get('bookmaker', 'N/A')}\n"
            if odds_data.get('moneyline'):
                ml = odds_data['moneyline']
                report_content += f"**Moneyline**: {home_team} {ml.get('home', 'N/A')}, {away_team} {ml.get('away', 'N/A')}\n"
            if odds_data.get('spread'):
                spread = odds_data['spread']
                report_content += f"**Point Spread**: {home_team} {spread.get('home_line', 'N/A')} ({spread.get('home_odds', 'N/A')}), {away_team} {spread.get('away_line', 'N/A')} ({spread.get('away_odds', 'N/A')})\n"
            if odds_data.get('totals'):
                totals = odds_data['totals']
                report_content += f"**Total Points**: {totals.get('line', 'N/A')} (Over: {totals.get('over_odds', 'N/A')}, Under: {totals.get('under_odds', 'N/A')})\n"
        else:
            report_content += "**No odds data available**\n"
        
        # Final Prediction
        report_content += f"""
## FINAL PREDICTION

**Predicted Winner**: **{prediction['predicted_winner']}**
**Confidence**: {prediction['confidence']:.1%}
**Home Win Probability**: {prediction['home_win_probability']:.1%}
**Away Win Probability**: {prediction['away_win_probability']:.1%}
**Predicted Total Points**: {prediction['predicted_total_points']:.0f}

## H2H MATCHES

"""
        
        if not h2h_matches.empty:
            report_content += "| Date | Home | Away | Home Score | Away Score | Winner |\n"
            report_content += "|------|------|------|------------|------------|--------|\n"
            for _, match in h2h_matches.head(10).iterrows():
                home_score = match['home_points']
                away_score = match['away_points']
                winner = match['home_team_name'] if home_score > away_score else match['away_team_name']
                report_content += f"| {match['date'].strftime('%Y-%m-%d')} | {match['home_team_name']} | {match['away_team_name']} | {home_score} | {away_score} | {winner} |\n"
        else:
            report_content += "No H2H matches found.\n"
        
        # Last 10 Games
        report_content += f"""
## {home_team} LAST 10 GAMES

"""
        
        if not home_last10.empty:
            report_content += "| Date | Opponent | Result | Score |\n"
            report_content += "|------|----------|--------|-------|\n"
            for _, match in home_last10.iterrows():
                if match['home_team_name'] == home_team:
                    opponent = match['away_team_name']
                    team_score = match['home_points']
                    opp_score = match['away_points']
                    result = "W" if team_score > opp_score else "L"
                else:
                    opponent = match['home_team_name']
                    team_score = match['away_points']
                    opp_score = match['home_points']
                    result = "W" if team_score > opp_score else "L"
                
                report_content += f"| {match['date'].strftime('%Y-%m-%d')} | {opponent} | {result} | {team_score}-{opp_score} |\n"
        else:
            report_content += "No recent games found.\n"
        
        report_content += f"""
## {away_team} LAST 10 GAMES

"""
        
        if not away_last10.empty:
            report_content += "| Date | Opponent | Result | Score |\n"
            report_content += "|------|----------|--------|-------|\n"
            for _, match in away_last10.iterrows():
                if match['home_team_name'] == away_team:
                    opponent = match['away_team_name']
                    team_score = match['home_points']
                    opp_score = match['away_points']
                    result = "W" if team_score > opp_score else "L"
                else:
                    opponent = match['home_team_name']
                    team_score = match['away_points']
                    opp_score = match['home_points']
                    result = "W" if team_score > opp_score else "L"
                
                report_content += f"| {match['date'].strftime('%Y-%m-%d')} | {opponent} | {result} | {team_score}-{opp_score} |\n"
        else:
            report_content += "No recent games found.\n"
        
        return report_content
    
    def create_all_reports(self):
        """Create reports for all upcoming matches"""
        upcoming_matches = self.get_upcoming_matches()
        
        if not upcoming_matches:
            logger.warning("No upcoming matches found")
            return
        
        logger.info(f"Creating reports for {len(upcoming_matches)} matches")
        
        for match in upcoming_matches:
            home_team = match['home_team']
            away_team = match['away_team']
            date = match['date']
            
            # Create directory for this match
            match_dir_name = f"{home_team.replace(' ', '_')}_vs_{away_team.replace(' ', '_')}_{date}"
            match_dir = self.reports_dir / match_dir_name
            match_dir.mkdir(parents=True, exist_ok=True)
            
            logger.info(f"Creating report for {home_team} vs {away_team}")
            
            # Create prediction report
            prediction_content = self.create_match_report(match)
            prediction_file = match_dir / "prediction.md"
            with open(prediction_file, 'w', encoding='utf-8') as f:
                f.write(prediction_content)
            
            logger.info(f"Created prediction file: {prediction_file}")
        
        logger.info(f"Successfully created {len(upcoming_matches)} match reports")

def main():
    """Main execution function"""
    print("[REPORTS] Real WNBA Report System")
    print("=" * 50)
    
    generator = RealWNBAReportGenerator()
    
    print("[START] Creating comprehensive match reports...")
    generator.create_all_reports()
    
    print(f"\n[SUCCESS] All reports created successfully!")
    print(f"[SAVE] Reports saved to: {generator.reports_dir}")

if __name__ == "__main__":
    main()

