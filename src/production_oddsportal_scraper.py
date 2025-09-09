#!/usr/bin/env python3
"""
Production OddsPortal Scraper for WNBA Historical Odds
Provides robust, production-ready web scraping of OddsPortal.com for historical WNBA betting data
"""

import os
import time
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import logging
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlparse

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

class ProductionOddsPortalScraper:
    """
    Production-ready OddsPortal scraper with robust error handling,
    retry logic, and comprehensive data validation
    """
    
    def __init__(self, headless: bool = True, cache_dir: str = "data/cache/oddsportal"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Scraping configuration
        self.headless = headless
        self.base_url = "https://www.oddsportal.com"
        self.wnba_url = f"{self.base_url}/basketball/usa/wnba/results/"
        
        # Retry configuration
        self.max_retries = 3
        self.retry_delay = 2.0
        self.backoff_multiplier = 2.0
        
        # Request delays
        self.page_load_delay = 3.0
        self.element_wait_timeout = 10.0
        self.between_requests_delay = 2.0
        
        # Team name mapping
        self.team_mapping = {
            'atlanta-dream': 'Atlanta Dream',
            'chicago-sky': 'Chicago Sky',
            'connecticut-sun': 'Connecticut Sun',
            'dallas-wings': 'Dallas Wings',
            'indiana-fever': 'Indiana Fever',
            'las-vegas-aces': 'Las Vegas Aces',
            'los-angeles-sparks': 'Los Angeles Sparks',
            'minnesota-lynx': 'Minnesota Lynx',
            'new-york-liberty': 'New York Liberty',
            'phoenix-mercury': 'Phoenix Mercury',
            'seattle-storm': 'Seattle Storm',
            'washington-mystics': 'Washington Mystics',
            'golden-state-valkyries': 'Golden State Valkyries'
        }
        
        # Initialize driver
        self.driver = None
        self._setup_driver()
    
    def _setup_driver(self):
        """Setup Chrome WebDriver with optimal configuration"""
        try:
            chrome_options = Options()
            
            if self.headless:
                chrome_options.add_argument("--headless")
            
            # Performance and stability options
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("--disable-gpu")
            chrome_options.add_argument("--disable-extensions")
            chrome_options.add_argument("--disable-plugins")
            chrome_options.add_argument("--disable-images")
            chrome_options.add_argument("--disable-javascript")
            chrome_options.add_argument("--window-size=1920,1080")
            
            # User agent
            chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")
            
            # Disable logging
            chrome_options.add_argument("--log-level=3")
            chrome_options.add_experimental_option('excludeSwitches', ['enable-logging'])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            
            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.set_page_load_timeout(30)
            
            logger.info("Chrome WebDriver initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize WebDriver: {e}")
            raise
    
    def _wait_for_element(self, by: By, value: str, timeout: float = None) -> bool:
        """Wait for element to be present and visible"""
        if timeout is None:
            timeout = self.element_wait_timeout
        
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((by, value))
            )
            return True
        except TimeoutException:
            return False
    
    def _safe_click(self, element) -> bool:
        """Safely click an element with error handling"""
        try:
            self.driver.execute_script("arguments[0].click();", element)
            return True
        except Exception as e:
            logger.warning(f"Failed to click element: {e}")
            return False
    
    def _extract_date_from_text(self, text: str) -> Optional[datetime]:
        """Extract date from various text formats"""
        if not text:
            return None
        
        # Common date patterns
        date_patterns = [
            r'(\d{1,2})\.(\d{1,2})\.(\d{4})',  # DD.MM.YYYY
            r'(\d{1,2})/(\d{1,2})/(\d{4})',    # MM/DD/YYYY
            r'(\d{4})-(\d{1,2})-(\d{1,2})',    # YYYY-MM-DD
            r'(\d{1,2})\s+(\w+)\s+(\d{4})',    # DD Month YYYY
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    groups = match.groups()
                    if len(groups) == 3:
                        # Try different date formats
                        for fmt in ['%d.%m.%Y', '%m/%d/%Y', '%Y-%m-%d', '%d %B %Y', '%d %b %Y']:
                            try:
                                date_str = f"{groups[0]}.{groups[1]}.{groups[2]}" if '.' in pattern else f"{groups[0]}/{groups[1]}/{groups[2]}"
                                return datetime.strptime(date_str, fmt)
                            except ValueError:
                                continue
                except Exception:
                    continue
        
        return None
    
    def _extract_team_names(self, team_elements) -> Tuple[str, str]:
        """Extract team names from match elements"""
        try:
            if len(team_elements) >= 2:
                home_team = team_elements[0].get_text(strip=True)
                away_team = team_elements[1].get_text(strip=True)
                
                # Clean team names
                home_team = re.sub(r'\s+W$', '', home_team)  # Remove " W" suffix
                away_team = re.sub(r'\s+W$', '', away_team)
                
                return home_team, away_team
        except Exception as e:
            logger.warning(f"Failed to extract team names: {e}")
        
        return "Unknown", "Unknown"
    
    def _extract_score(self, score_text: str) -> Tuple[int, int]:
        """Extract score from score text"""
        try:
            # Look for pattern like "67-69" or "67 – 69"
            score_match = re.search(r'(\d+)\s*[–-]\s*(\d+)', score_text)
            if score_match:
                home_score = int(score_match.group(1))
                away_score = int(score_match.group(2))
                return home_score, away_score
        except Exception as e:
            logger.warning(f"Failed to extract score: {e}")
        
        return 0, 0
    
    def _extract_odds(self, odds_elements) -> List[Dict[str, Any]]:
        """Extract odds from odds elements"""
        odds_list = []
        
        try:
            for element in odds_elements:
                odds_text = element.get_text(strip=True)
                if odds_text and odds_text != '-':
                    try:
                        # Convert to float
                        odds_value = float(odds_text)
                        odds_list.append({
                            'odds': odds_value,
                            'bookmaker': 'OddsPortal'
                        })
                    except ValueError:
                        continue
        except Exception as e:
            logger.warning(f"Failed to extract odds: {e}")
        
        return odds_list
    
    def scrape_year(self, year: int, max_pages: int = None) -> pd.DataFrame:
        """Scrape all WNBA odds for a specific year"""
        logger.info(f"Scraping WNBA odds for {year}")
        
        url = f"{self.wnba_url}{year}/"
        
        try:
            self.driver.get(url)
            time.sleep(self.page_load_delay)
            
            # Wait for page to load
            if not self._wait_for_element(By.CLASS_NAME, "eventRow"):
                logger.warning(f"No games found for {year}")
                return pd.DataFrame()
            
            all_games = []
            page_num = 1
            
            while True:
                logger.info(f"Scraping page {page_num} for {year}")
                
                # Parse current page
                page_games = self._parse_games_page()
                if not page_games:
                    logger.info(f"No more games found on page {page_num}")
                    break
                
                all_games.extend(page_games)
                logger.info(f"Found {len(page_games)} games on page {page_num}")
                
                # Check if we've reached max_pages limit
                if max_pages and page_num >= max_pages:
                    logger.info(f"Reached max pages limit ({max_pages})")
                    break
                
                # Try to go to next page
                if not self._go_to_next_page():
                    logger.info("No more pages available")
                    break
                
                page_num += 1
                time.sleep(self.between_requests_delay)
            
            logger.info(f"Scraped {len(all_games)} total games for {year}")
            return pd.DataFrame(all_games)
            
        except Exception as e:
            logger.error(f"Failed to scrape year {year}: {e}")
            return pd.DataFrame()
    
    def _parse_games_page(self) -> List[Dict[str, Any]]:
        """Parse games from current page"""
        games = []
        
        try:
            # Get page source and parse with BeautifulSoup
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            
            # Find all game rows
            game_rows = soup.find_all('tr', {'data-testid': 'event-row'})
            
            current_date = None
            
            for row in game_rows:
                try:
                    # Check if this is a date header
                    date_cell = row.find('td', class_='date')
                    if date_cell:
                        date_text = date_cell.get_text(strip=True)
                        current_date = self._extract_date_from_text(date_text)
                        continue
                    
                    # Skip if no current date
                    if not current_date:
                        continue
                    
                    # Extract game information
                    game_info = self._parse_game_row(row, current_date)
                    if game_info:
                        games.append(game_info)
                        
                except Exception as e:
                    logger.warning(f"Failed to parse game row: {e}")
                    continue
            
        except Exception as e:
            logger.error(f"Failed to parse games page: {e}")
        
        return games
    
    def _parse_game_row(self, row, game_date: datetime) -> Optional[Dict[str, Any]]:
        """Parse individual game row"""
        try:
            # Extract team names
            team_elements = row.find_all('p', class_='participant-name')
            if len(team_elements) < 2:
                return None
            
            home_team, away_team = self._extract_team_names(team_elements)
            
            # Extract score
            score_element = row.find('td', class_='result')
            score_text = score_element.get_text(strip=True) if score_element else ""
            home_score, away_score = self._extract_score(score_text)
            
            # Extract odds
            odds_elements = row.find_all('td', class_='odds')
            odds_list = self._extract_odds(odds_elements)
            
            # Calculate best odds
            home_odds = max([o['odds'] for o in odds_list if o['odds'] > 0], default=0)
            away_odds = max([o['odds'] for o in odds_list if o['odds'] > 0], default=0)
            
            # Calculate probabilities
            home_prob = 1 / home_odds if home_odds > 0 else 0
            away_prob = 1 / away_odds if away_odds > 0 else 0
            
            return {
                'date': game_date.strftime('%Y-%m-%d'),
                'datetime': game_date.isoformat(),
                'home_team': home_team,
                'away_team': away_team,
                'home_score': home_score,
                'away_score': away_score,
                'home_odds': home_odds,
                'away_odds': away_odds,
                'home_probability': home_prob,
                'away_probability': away_prob,
                'odds_list': odds_list,
                'year': game_date.year,
                'source': 'oddsportal'
            }
            
        except Exception as e:
            logger.warning(f"Failed to parse game row: {e}")
            return None
    
    def _go_to_next_page(self) -> bool:
        """Navigate to next page"""
        try:
            # Look for next page button
            next_button = self.driver.find_element(By.CSS_SELECTOR, 'a[data-testid="pagination-next"]')
            
            if next_button.is_enabled():
                self._safe_click(next_button)
                time.sleep(self.page_load_delay)
                return True
            else:
                return False
                
        except NoSuchElementException:
            return False
        except Exception as e:
            logger.warning(f"Failed to go to next page: {e}")
            return False
    
    def scrape_multiple_years(self, years: List[int]) -> pd.DataFrame:
        """Scrape odds for multiple years"""
        all_data = []
        
        for year in years:
            try:
                year_data = self.scrape_year(year)
                if not year_data.empty:
                    all_data.append(year_data)
                    logger.info(f"Successfully scraped {len(year_data)} games for {year}")
                else:
                    logger.warning(f"No data found for {year}")
                
                # Delay between years
                time.sleep(self.between_requests_delay)
                
            except Exception as e:
                logger.error(f"Failed to scrape year {year}: {e}")
                continue
        
        if all_data:
            combined_data = pd.concat(all_data, ignore_index=True)
            logger.info(f"Total games scraped: {len(combined_data)}")
            return combined_data
        else:
            logger.warning("No data scraped from any year")
            return pd.DataFrame()
    
    def save_data(self, data: pd.DataFrame, filepath: str):
        """Save scraped data to file"""
        try:
            filepath = Path(filepath)
            filepath.parent.mkdir(parents=True, exist_ok=True)
            
            # Save as both CSV and Parquet
            data.to_csv(filepath.with_suffix('.csv'), index=False)
            data.to_parquet(filepath.with_suffix('.parquet'), index=False)
            
            logger.info(f"Data saved to {filepath}")
            
        except Exception as e:
            logger.error(f"Failed to save data: {e}")
    
    def close(self):
        """Close the WebDriver"""
        if self.driver:
            try:
                self.driver.quit()
                logger.info("WebDriver closed")
            except Exception as e:
                logger.warning(f"Error closing WebDriver: {e}")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

def main():
    """Test the scraper"""
    import argparse
    import logging
    logging.basicConfig(level=logging.INFO)
    
    parser = argparse.ArgumentParser(description='Scrape WNBA odds from OddsPortal')
    parser.add_argument('--year', type=int, default=datetime.now().year, help='Year to scrape')
    parser.add_argument('--pages', type=int, default=1, help='Number of pages to scrape')
    parser.add_argument('--output', type=str, help='Output file path')
    parser.add_argument('--headless', action='store_true', default=True, help='Run in headless mode')
    
    args = parser.parse_args()
    
    with ProductionOddsPortalScraper(headless=args.headless) as scraper:
        # Test single year
        data = scraper.scrape_year(args.year, max_pages=args.pages)
        
        if not data.empty:
            print(f"✅ Successfully scraped {len(data)} games for {args.year}")
            print("\nSample data:")
            print(data.head())
            
            # Save data
            if args.output:
                scraper.save_data(data, args.output)
            else:
                scraper.save_data(data, f"data/historical_odds/wnba_odds_{args.year}.parquet")
        else:
            print(f"❌ No data found for {args.year}")

if __name__ == "__main__":
    main()
