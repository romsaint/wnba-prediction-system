#!/usr/bin/env python3
"""
Debug script to see TheOddsAPI team names and fix matching logic
"""

import sys
import os
sys.path.append('src')

from providers.theoddsapi_client import TheOddsApiClient
from typing import Dict, Tuple, Optional, List


def _canonical_team_map() -> Dict[str, str]:
    """Canonical mapping across ESPN/TheOddsAPI/common aliases to a unified key.

    The key chosen here is the full team name used by ESPN schedules.
    """
    mapping_pairs: List[Tuple[str, str]] = [
        # Atlanta Dream
        ("atl", "Atlanta Dream"), ("atlanta dream", "Atlanta Dream"), ("dream", "Atlanta Dream"),
        # Chicago Sky
        ("chi", "Chicago Sky"), ("chicago sky", "Chicago Sky"), ("sky", "Chicago Sky"),
        # Connecticut Sun
        ("con", "Connecticut Sun"), ("connecticut sun", "Connecticut Sun"), ("sun", "Connecticut Sun"),
        # Dallas Wings
        ("dal", "Dallas Wings"), ("dallas wings", "Dallas Wings"), ("wings", "Dallas Wings"),
        # Indiana Fever
        ("ind", "Indiana Fever"), ("indiana fever", "Indiana Fever"), ("fever", "Indiana Fever"),
        # Las Vegas Aces
        ("lva", "Las Vegas Aces"), ("las vegas aces", "Las Vegas Aces"), ("aces", "Las Vegas Aces"),
        # Los Angeles Sparks
        ("las", "Los Angeles Sparks"), ("los angeles sparks", "Los Angeles Sparks"), ("sparks", "Los Angeles Sparks"),
        # Minnesota Lynx
        ("min", "Minnesota Lynx"), ("minnesota lynx", "Minnesota Lynx"), ("lynx", "Minnesota Lynx"),
        # New York Liberty
        ("nyl", "New York Liberty"), ("new york liberty", "New York Liberty"), ("liberty", "New York Liberty"),
        # Phoenix Mercury
        ("pho", "Phoenix Mercury"), ("phx", "Phoenix Mercury"), ("phoenix mercury", "Phoenix Mercury"), ("mercury", "Phoenix Mercury"),
        # Seattle Storm
        ("sea", "Seattle Storm"), ("seattle storm", "Seattle Storm"), ("storm", "Seattle Storm"),
        # Washington Mystics
        ("was", "Washington Mystics"), ("washington mystics", "Washington Mystics"), ("mystics", "Washington Mystics"),
        # 2025 expansion
        ("gsv", "Golden State Valkyries"), ("golden state valkyries", "Golden State Valkyries"), ("valkyries", "Golden State Valkyries"),
    ]
    return {k: v for k, v in mapping_pairs}


def _normalize_team(name: Optional[str]) -> Optional[str]:
    if not name:
        return None
    base = name.strip().lower()
    cmap = _canonical_team_map()
    # exact
    if base in cmap:
        return cmap[base]
    # token-based fallbacks
    tokens = base.replace(".", "").replace("-", " ").split()
    joined = " ".join(tokens)
    if joined in cmap:
        return cmap[joined]
    # single-token shortcuts
    for t in tokens:
        if t in cmap:
            return cmap[t]
    # no mapping; title-case the string as a last resort
    return name.strip()

def debug_odds_matching():
    """Debug TheOddsAPI team name matching"""
    print("Debugging TheOddsAPI team name matching...")
    
    # Check for API key
    api_key = os.getenv("THEODDS_API_KEY") or os.getenv("ODDS_API_KEY")
    if not api_key:
        print("❌ No API key found.")
        return
    
    try:
        # Initialize client
        client = TheOddsApiClient(api_key=api_key)
        
        # Get WNBA events
        events = client.get_events('basketball_wnba')
        print(f"✅ Found {len(events)} WNBA events")
        
        print("\n📋 All WNBA Events:")
        for i, event in enumerate(events):
            print(f"  {i+1}. ID: {event.get('id', 'Unknown')}")
            print(f"     Name: {event.get('name', 'Unknown')}")
            print(f"     Home: {event.get('home_team', 'Unknown')}")
            print(f"     Away: {event.get('away_team', 'Unknown')}")
            print(f"     Date: {event.get('commence_time', 'Unknown')}")
            print()
        
        # Test matching logic
        print("\n🔍 Testing team name matching...")
        test_teams = [
            ("Connecticut Sun", "Atlanta Dream"),
            ("Los Angeles Sparks", "Washington Mystics"),
            ("Golden State Valkyries", "Indiana Fever")
        ]
        
        # Build quick index by normalized home/away names
        indexed: Dict[Tuple[str, str], Dict] = {}
        for ev in events:
            ev_home = _normalize_team(ev.get('home_team'))
            ev_away = _normalize_team(ev.get('away_team'))
            if ev_home and ev_away:
                indexed[(ev_home, ev_away)] = ev

        for home_team, away_team in test_teams:
            print(f"\nTesting: {home_team} vs {away_team}")
            # Canonicalize
            home_c = _normalize_team(home_team)
            away_c = _normalize_team(away_team)
            # Try direct (home, away)
            target_match = indexed.get((home_c, away_c))
            # Also try swapped order just in case
            if not target_match:
                target_match = indexed.get((away_c, home_c))

            if target_match:
                print(f"  ✅ Found match: {target_match.get('name')}")
                event_id = target_match.get('id')
                if event_id:
                    try:
                        odds_payload = client.get_event_odds('basketball_wnba', event_id)
                        print(f"  ✅ Retrieved odds data")
                        # Enrich with bookmaker mapping (h2h market)
                        data = odds_payload.get('data') if isinstance(odds_payload, dict) else None
                        if isinstance(data, list):
                            print(f"     Bookmakers: {len(data)}")
                            shown = 0
                            for bm in data:
                                bm_key = bm.get('key') or bm.get('title')
                                markets = bm.get('markets') or []
                                for mk in markets:
                                    if (mk.get('key') or '').lower() == 'h2h':
                                        outcomes = mk.get('outcomes') or []
                                        prices = []
                                        for o in outcomes:
                                            tnorm = _normalize_team(o.get('name'))
                                            price = o.get('price')
                                            prices.append((tnorm, price))
                                        print(f"       {bm_key}: {prices}")
                                        shown += 1
                                if shown >= 3:
                                    break
                    except Exception as e:
                        print(f"  ❌ Error getting odds: {e}")
            else:
                print(f"  ❌ No match found")
                
                # Try to find partial matches
                for event in events:
                    eh = _normalize_team(event.get('home_team'))
                    ea = _normalize_team(event.get('away_team'))
                    print(f"     Candidate: {ea} @ {eh}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    success = debug_odds_matching()
    if success:
        print("\n✅ Debug completed successfully!")
    else:
        print("\n❌ Debug failed!")
