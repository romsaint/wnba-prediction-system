#!/usr/bin/env python3
"""
Create All Stat Files for Match Reports
Generates comprehensive all_stat files that consolidate information from:
- last10* files
- players* files  
- h2h_report.md
- TheOddsAPI coefficients
"""

import pandas as pd
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
import sys
import os

# Add src to path for imports
sys.path.append('src')

from providers.theoddsapi_client import TheOddsApiClient

class AllStatFileGenerator:
    """Generates comprehensive all_stat files for each match report"""
    
    def __init__(self):
        # Setup paths
        project_root = Path(__file__).parent.parent
        self.reports_dir = project_root / "reports/upcoming"
        self.logger = logging.getLogger(__name__)
        
        # Setup logging
        logging.basicConfig(level=logging.INFO)
        
        # Initialize TheOddsAPI client
        self.odds_client = TheOddsApiClient()
        
        # WNBA sport key for TheOddsAPI
        self.wnba_sport_key = "basketball_wnba"
    
    def get_match_folders(self) -> List[Path]:
        """Get all match report folders"""
        if not self.reports_dir.exists():
            self.logger.error(f"Reports directory not found: {self.reports_dir}")
            return []
        
        match_folders = [f for f in self.reports_dir.iterdir() if f.is_dir() and f.name != "__pycache__"]
        self.logger.info(f"Found {len(match_folders)} match folders")
        return match_folders
    
    def parse_match_info_from_folder_name(self, folder_name: str) -> Dict[str, str]:
        """Parse match information from folder name"""
        # Example: "Connecticut_Sun_vs_Atlanta_Dream_2025-09-01"
        try:
            # Split by "_vs_" to get teams
            if "_vs_" in folder_name:
                teams_part, date_part = folder_name.split("_vs_", 1)
                home_team = teams_part.replace("_", " ")
                away_team, date = date_part.rsplit("_", 1)
                away_team = away_team.replace("_", " ")
                
                return {
                    "home_team": home_team,
                    "away_team": away_team,
                    "date": date,
                    "match_title": f"{home_team} vs {away_team}"
                }
            else:
                # Fallback parsing
                parts = folder_name.split("_")
                if len(parts) >= 4:
                    date = parts[-1]
                    away_team = parts[-2].replace("_", " ")
                    home_team = "_".join(parts[:-2]).replace("_", " ")
                    
                    return {
                        "home_team": home_team,
                        "away_team": away_team,
                        "date": date,
                        "match_title": f"{home_team} vs {away_team}"
                    }
        except Exception as e:
            self.logger.warning(f"Could not parse folder name '{folder_name}': {e}")
            return {}
        
        return {}
    
    def get_odds_for_match(self, home_team: str, away_team: str) -> Dict[str, Any]:
        """Get odds from TheOddsAPI for a specific match"""
        try:
            # Get WNBA events
            events = self.odds_client.get_events(self.wnba_sport_key)
            
            # Find matching event by comparing home_team and away_team fields
            target_match = None
            for event in events:
                event_home = event.get('home_team', '').lower()
                event_away = event.get('away_team', '').lower()
                home_lower = home_team.lower()
                away_lower = away_team.lower()
                
                # Check if team names match (either order)
                if ((event_home == home_lower and event_away == away_lower) or 
                    (event_home == away_lower and event_away == home_lower)):
                    target_match = event
                    break
            
            if target_match:
                event_id = target_match.get('id')
                if event_id:
                    # Get odds for this specific event
                    odds = self.odds_client.get_event_odds(self.wnba_sport_key, event_id)
                    return {
                        'event_id': event_id,
                        'odds': odds,
                        'event_info': target_match
                    }
            
            return {}
            
        except Exception as e:
            self.logger.warning(f"Could not fetch odds for {home_team} vs {away_team}: {e}")
            return {}
    
    def read_report_file(self, file_path: Path) -> str:
        """Read content from a report file"""
        try:
            if file_path.suffix == '.csv':
                # For CSV files, read and format nicely
                df = pd.read_csv(file_path)
                return f"CSV Data ({len(df)} rows):\n{df.to_string(index=False)}"
            elif file_path.suffix == '.md':
                # For markdown files, read as text
                with open(file_path, 'r', encoding='utf-8') as f:
                    return f.read()
            else:
                # For other files, try to read as text
                with open(file_path, 'r', encoding='utf-8') as f:
                    return f.read()
        except Exception as e:
            self.logger.warning(f"Could not read file {file_path}: {e}")
            return f"Error reading file: {e}"
    
    def create_all_stat_file(self, match_folder: Path) -> bool:
        """Create all_stat file for a specific match"""
        try:
            # Parse match information from folder name
            match_info = self.parse_match_info_from_folder_name(match_folder.name)
            if not match_info:
                self.logger.warning(f"Could not parse match info from folder: {match_folder.name}")
                return False
            
            # Get odds for this match
            odds_data = self.get_odds_for_match(match_info['home_team'], match_info['away_team'])
            
            # Find all report files in the folder
            report_files = list(match_folder.glob('*'))
            
            # Create the all_stat content
            all_stat_content = self._generate_all_stat_content(
                match_info, odds_data, report_files, match_folder
            )
            
            # Write the all_stat file
            all_stat_path = match_folder / "all_stat.md"
            with open(all_stat_path, 'w', encoding='utf-8') as f:
                f.write(all_stat_content)
            
            self.logger.info(f"Created all_stat file: {all_stat_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error creating all_stat file for {match_folder}: {e}")
            return False
    
    def _generate_all_stat_content(self, match_info: Dict[str, str], odds_data: Dict[str, Any], 
                                 report_files: List[Path], match_folder: Path) -> str:
        """Generate the content for the all_stat file"""
        
        content = f"""# ALL STAT REPORT - {match_info['match_title']}

**Match Date:** {match_info['date']}  
**Home Team:** {match_info['home_team']}  
**Away Team:** {match_info['away_team']}  

---

## 📊 MATCH OVERVIEW

This comprehensive report consolidates all available data for the upcoming match between {match_info['home_team']} and {match_info['away_team']} on {match_info['date']}.

---

## 🎯 BETTING ODDS

"""
        
        # Add odds information
        if odds_data and 'odds' in odds_data:
            content += "### TheOddsAPI Coefficients\n\n"
            try:
                odds = odds_data['odds']
                if isinstance(odds, dict) and 'bookmakers' in odds:
                    bookmakers = odds['bookmakers']
                    if isinstance(bookmakers, list) and len(bookmakers) > 0:
                        for bookmaker in bookmakers:
                            if isinstance(bookmaker, dict):
                                bookmaker_name = bookmaker.get('title', 'Unknown')
                                content += f"**{bookmaker_name}**\n"
                                
                                markets = bookmaker.get('markets', [])
                                for market in markets:
                                    if isinstance(market, dict):
                                        market_key = market.get('key', 'Unknown')
                                        content += f"  - {market_key}:\n"
                                        
                                        outcomes = market.get('outcomes', [])
                                        for outcome in outcomes:
                                            if isinstance(outcome, dict):
                                                name = outcome.get('name', 'Unknown')
                                                price = outcome.get('price', 'N/A')
                                                point = outcome.get('point', '')
                                                point_str = f" ({point})" if point else ""
                                                content += f"    * {name}: {price}{point_str}\n"
                                content += "\n"
                    else:
                        content += f"Raw odds data: {json.dumps(odds, indent=2)}\n\n"
                else:
                    content += f"Raw odds data: {json.dumps(odds, indent=2)}\n\n"
            except Exception as e:
                content += f"Error parsing odds: {e}\n\n"
        else:
            content += "No odds data available from TheOddsAPI\n\n"
        
        content += "---\n\n## 📁 REPORT FILES SUMMARY\n\n"
        
        # Add summary of all files in the folder
        for file_path in sorted(report_files):
            if file_path.name != "all_stat.md":  # Don't include the all_stat file itself
                file_size = file_path.stat().st_size if file_path.exists() else 0
                content += f"### 📄 {file_path.name}\n"
                content += f"**File Size:** {file_size} bytes\n\n"
                
                # Read and include COMPLETE file content (no truncation)
                file_content = self.read_report_file(file_path)
                content += f"**Complete Content:**\n```\n{file_content}\n```\n\n"
                
                content += "---\n\n"
        
        content += f"""
## 📋 GENERATION INFO

**Generated on:** {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}  
**Source Folder:** {match_folder.name}  
**Total Files:** {len(report_files)}  

---

*This report was automatically generated by the WNBA Betting Analysis System*
"""
        
        return content
    
    def generate_all_stat_files(self) -> bool:
        """Generate all_stat files for all match reports"""
        try:
            match_folders = self.get_match_folders()
            if not match_folders:
                self.logger.error("No match folders found")
                return False
            
            success_count = 0
            for match_folder in match_folders:
                if self.create_all_stat_file(match_folder):
                    success_count += 1
            
            self.logger.info(f"Successfully created {success_count}/{len(match_folders)} all_stat files")
            return success_count == len(match_folders)
            
        except Exception as e:
            self.logger.error(f"Error generating all_stat files: {e}")
            return False

def main():
    """Main function"""
    generator = AllStatFileGenerator()
    
    print("Starting All Stat File Generation...")
    print("=" * 50)
    
    success = generator.generate_all_stat_files()
    
    if success:
        print("\n✅ All stat files generated successfully!")
    else:
        print("\n⚠️ Some stat files could not be generated. Check logs for details.")
    
    print("\nAll Stat File Generation completed!")

if __name__ == "__main__":
    main()
