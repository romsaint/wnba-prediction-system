#!/usr/bin/env python3
"""
Generate All Upcoming WNBA Match Reports
Single command to create complete upcoming match statistics
"""

import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def main():
    """Generate all upcoming match reports with complete statistics"""
    print("🏀 WNBA UPCOMING MATCH REPORTS GENERATOR")
    print("=" * 60)
    
    try:
        # Import and run the report generator
        from tools.create_upcoming_match_reports import main as generate_reports
        
        print("📊 Generating complete upcoming match reports...")
        print("   - H2H analysis")
        print("   - Last 10 games statistics") 
        print("   - Player statistics (last 10 games)")
        print("   - Predictions with odds")
        print("   - Comprehensive summaries")
        print()
        
        # Run the generator with force-fresh to ensure latest data
        success = generate_reports()
        
        if success:
            print("\n✅ SUCCESS: All upcoming match reports generated!")
            print("\n📁 Reports saved to: reports/upcoming/")
            print("\n📋 Each match report contains:")
            print("   • h2h_report.md (Head-to-Head analysis)")
            print("   • last10_home.md (Home team last 10 games)")
            print("   • last10_away.md (Away team last 10 games)")
            print("   • players_last10_home.md (Home team players last 10 games)")
            print("   • players_last10_away.md (Away team players last 10 games)")
            print("   • prediction.md (Comprehensive prediction with odds)")
            print("   • all_stat.md (Complete summary with all data)")
            print("   • CSV files with detailed player statistics")
            
            # Show created reports
            upcoming_dir = Path("reports/upcoming")
            if upcoming_dir.exists():
                reports = list(upcoming_dir.glob("*"))
                if reports:
                    print(f"\n🎯 Created {len(reports)} match reports:")
                    for report in sorted(reports):
                        if report.is_dir():
                            print(f"   • {report.name}")
            
            return True
        else:
            print("\n❌ ERROR: Failed to generate reports")
            return False
            
    except ImportError as e:
        print(f"❌ ERROR: Cannot import report generator: {e}")
        print("Make sure you're running from the project root directory")
        return False
    except Exception as e:
        print(f"❌ ERROR: {e}")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
