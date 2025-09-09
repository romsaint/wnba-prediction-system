#!/usr/bin/env python3
"""
ФИНАЛЬНЫЙ РАБОЧИЙ ПАРСЕР ODDS PORTAL
Исправлены все проблемы с извлечением данных
Обновлен для обработки всех страниц и SSL ошибок
"""

import sys
import os
import time
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import logging
import re
from collections import defaultdict
import random

# Selenium imports
try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
except ImportError:
    print("❌ Selenium not installed. Run: pip install selenium")
    sys.exit(1)

# BeautifulSoup for parsing
try:
    from bs4 import BeautifulSoup
except ImportError:
    print("❌ BeautifulSoup not installed. Run: pip install beautifulsoup4")
    sys.exit(1)

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class OddsPortalFinalWorking:
    """Финальный рабочий парсер исторических коэффициентов WNBA с OddsPortal"""
    
    def __init__(self, headless: bool = True, delay: float = 3.0):
        self.headless = headless
        self.delay = delay
        self.driver = None
        self.data_dir = Path("data/historical_odds")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.max_retries = 3
        self.ssl_error_count = 0
        self.max_ssl_errors = 10
        
        # Карта соответствий названий команд
        self.team_mapping = {
            'Las Vegas Aces W': 'Las Vegas Aces',
            'New York Liberty W': 'New York Liberty', 
            'Connecticut Sun W': 'Connecticut Sun',
            'Minnesota Lynx W': 'Minnesota Lynx',
            'Seattle Storm W': 'Seattle Storm',
            'Phoenix Mercury W': 'Phoenix Mercury',
            'Chicago Sky W': 'Chicago Sky',
            'Atlanta Dream W': 'Atlanta Dream',
            'Dallas Wings W': 'Dallas Wings',
            'Los Angeles Sparks W': 'Los Angeles Sparks',
            'Indiana Fever W': 'Indiana Fever',
            'Washington Mystics W': 'Washington Mystics',
            'Golden State Valkyries W': 'Golden State Valkyries',
        }
        
        logger.info("OddsPortalFinalWorking initialized")
    
    def setup_driver(self) -> bool:
        """Настроить Selenium WebDriver с улучшенной обработкой SSL"""
        try:
            options = Options()
            if self.headless:
                options.add_argument('--headless')
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument('--disable-gpu')
            options.add_argument('--window-size=1920,1080')
            options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
            
            # SSL и сетевые настройки
            options.add_argument('--ignore-ssl-errors')
            options.add_argument('--ignore-certificate-errors')
            options.add_argument('--ignore-certificate-errors-spki-list')
            options.add_argument('--ignore-certificate-errors-spki-list')
            options.add_argument('--disable-web-security')
            options.add_argument('--allow-running-insecure-content')
            options.add_argument('--disable-features=VizDisplayCompositor')
            
            # Настройки для стабильности
            options.add_argument('--disable-extensions')
            options.add_argument('--disable-plugins')
            options.add_argument('--disable-images')
            options.add_argument('--disable-javascript')
            options.add_experimental_option('useAutomationExtension', False)
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            
            self.driver = webdriver.Chrome(options=options)
            self.driver.implicitly_wait(10)
            
            # Отключаем логи SSL ошибок
            self.driver.execute_cdp_cmd('Network.setUserAgentOverride', {
                "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            })
            
            logger.info("✅ Chrome WebDriver initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize WebDriver: {e}")
            return False
    
    def cleanup_driver(self):
        """Закрыть WebDriver"""
        if self.driver:
            try:
                self.driver.quit()
                logger.info("WebDriver closed")
            except Exception as e:
                logger.warning(f"Error closing WebDriver: {e}")
    
    def normalize_team_name(self, team_name: str) -> str:
        """Нормализовать название команды"""
        if not team_name:
            return "Unknown"
        
        team_name = team_name.strip()
        
        if team_name in self.team_mapping:
            return self.team_mapping[team_name]
        
        return team_name
    
    def load_page_with_retry(self, url: str, max_retries: int = 3) -> bool:
        """Загрузить страницу с повторными попытками при SSL ошибках"""
        for attempt in range(max_retries):
            try:
                logger.info(f"📄 Loading page (attempt {attempt + 1}/{max_retries}): {url}")
                self.driver.get(url)
                
                # Ждем загрузки страницы с улучшенными условиями
                try:
                    # Сначала ждем появления хотя бы одного элемента игры
                    WebDriverWait(self.driver, 20).until(
                        EC.any_of(
                            EC.presence_of_element_located((By.CSS_SELECTOR, "[data-testid='game-row']")),
                            EC.presence_of_element_located((By.CSS_SELECTOR, "[data-testid='date-header']")),
                            EC.presence_of_element_located((By.CSS_SELECTOR, ".eventRow"))
                        )
                    )
                    
                    # Дополнительная пауза для полной загрузки динамического контента
                    time.sleep(self.delay + random.uniform(0.5, 1.5))
                    
                    return True
                    
                except TimeoutException:
                    logger.warning(f"Timeout waiting for page content (attempt {attempt + 1})")
                    if attempt < max_retries - 1:
                        time.sleep(2)
                        continue
                    return False
                    
            except WebDriverException as e:
                error_msg = str(e).lower()
                if 'ssl' in error_msg or 'handshake' in error_msg or 'certificate' in error_msg:
                    self.ssl_error_count += 1
                    logger.warning(f"SSL error (attempt {attempt + 1}): {e}")
                    
                    if self.ssl_error_count >= self.max_ssl_errors:
                        logger.error(f"Too many SSL errors ({self.ssl_error_count}), stopping")
                        return False
                    
                    # Увеличиваем задержку при SSL ошибках
                    time.sleep(self.delay * 2 + random.uniform(1, 3))
                    continue
                else:
                    logger.error(f"WebDriver error (attempt {attempt + 1}): {e}")
                    if attempt < max_retries - 1:
                        time.sleep(2)
                        continue
                    return False
            except Exception as e:
                logger.error(f"Unexpected error (attempt {attempt + 1}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
                return False
        
        return False
    
    def scrape_season_odds(self, year: int) -> List[Dict]:
        """Скрапить коэффициенты за сезон со всеми страницами"""
        logger.info(f"🔍 Scraping WNBA odds for {year}")
        
        if not self.driver:
            if not self.setup_driver():
                return []
        
        all_data = []
        base_url = f"https://www.oddsportal.com/basketball/usa/wnba-{year}/results/"
        page = 1
        consecutive_empty_pages = 0
        max_empty_pages = 3
        
        while True:
            try:
                url = f"{base_url}#/page/{page}/"
                
                # Загружаем страницу с повторными попытками
                if not self.load_page_with_retry(url):
                    logger.warning(f"Failed to load page {page} after retries")
                    consecutive_empty_pages += 1
                    if consecutive_empty_pages >= max_empty_pages:
                        logger.info(f"Too many consecutive empty pages, stopping at page {page}")
                        break
                    page += 1
                    continue
                
                # Парсим страницу
                soup = BeautifulSoup(self.driver.page_source, 'html.parser')
                
                # Извлекаем данные
                page_data = self.extract_page_data(soup, year)
                
                if not page_data:
                    logger.info(f"No data found on page {page}")
                    consecutive_empty_pages += 1
                    if consecutive_empty_pages >= max_empty_pages:
                        logger.info(f"Too many consecutive empty pages, stopping at page {page}")
                        break
                else:
                    consecutive_empty_pages = 0
                    all_data.extend(page_data)
                    logger.info(f"✅ Page {page}: extracted {len(page_data)} games")
                
                # Проверяем наличие следующей страницы
                if not self.has_next_page(soup, page):
                    logger.info(f"No more pages found after page {page}")
                    break
                
                page += 1
                
                # Случайная задержка между страницами
                delay = self.delay + random.uniform(0.5, 2.0)
                time.sleep(delay)
                
            except Exception as e:
                logger.error(f"Error scraping page {page}: {e}")
                consecutive_empty_pages += 1
                if consecutive_empty_pages >= max_empty_pages:
                    logger.error(f"Too many consecutive errors, stopping at page {page}")
                    break
                page += 1
                time.sleep(self.delay * 2)
        
        logger.info(f"✅ Season {year}: extracted {len(all_data)} total games from {page} pages")
        return all_data
    
    def extract_page_data(self, soup: BeautifulSoup, year: int) -> List[Dict]:
        """Извлечь данные со страницы"""
        data = []
        current_date = None
        
        # Ищем все строки с играми
        game_rows = soup.find_all('div', {'data-testid': 'game-row'})
        logger.info(f"Found {len(game_rows)} game rows")
        
        for row in game_rows:
            try:
                # Проверяем, является ли строка заголовком даты
                date_header = row.find('div', {'data-testid': 'date-header'})
                if date_header:
                    date_text = date_header.get_text(strip=True)
                    current_date = self.parse_date(date_text, year)
                    continue
                
                # Извлекаем данные игры
                game_data = self.extract_game_data(row, current_date, year)
                if game_data:
                    data.append(game_data)
                    
            except Exception as e:
                logger.warning(f"Error parsing row: {e}")
                continue
        
        return data
    
    def parse_date(self, date_text: str, year: int) -> Optional[str]:
        """Парсить дату из текста"""
        try:
            date_text = date_text.strip()
            
            if date_text.lower() == 'today':
                return datetime.now().strftime('%Y-%m-%d')
            elif date_text.lower() == 'yesterday':
                return (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
            
            # Парсим дату
            for fmt in ['%b %d', '%d %b', '%B %d', '%d %B', '%d %b %Y', '%b %d %Y']:
                try:
                    parsed_date = datetime.strptime(date_text, fmt)
                    if parsed_date.year == 1900:  # Если год не указан
                        parsed_date = parsed_date.replace(year=year)
                    return parsed_date.strftime('%Y-%m-%d')
                except ValueError:
                    continue
            
            return None
            
        except Exception as e:
            logger.warning(f"Error parsing date {date_text}: {e}")
            return None
    
    def extract_game_data(self, row, game_date: Optional[str], year: int) -> Optional[Dict]:
        """Извлечь данные одной игры"""
        try:
            # Ищем участников игры
            participants = row.find('div', {'data-testid': 'event-participants'})
            if not participants:
                return None
            
            # Извлекаем команды из title атрибутов
            team_links = participants.find_all('a')
            if len(team_links) < 3:
                return None
            
            # Первая и третья ссылки - команды, вторая - разделитель
            away_team = self.normalize_team_name(team_links[0].get('title', ''))
            home_team = self.normalize_team_name(team_links[2].get('title', ''))
            
            if away_team == "Unknown" or home_team == "Unknown":
                return None
            
            # Извлекаем счет
            home_score, away_score = self.extract_scores(participants)
            
            # Извлекаем коэффициенты
            home_odds, away_odds = self.extract_odds(row)
            
            # Извлекаем количество букмекеров
            bookies_count = self.extract_bookies_count(row)
            
            # Извлекаем время игры
            game_time = self.extract_game_time(row)
            
            return {
                'date': game_date or f"{year}-01-01",
                'time': game_time,
                'year': year,
                'home_team': home_team,
                'away_team': away_team,
                'home_score': home_score,
                'away_score': away_score,
                'home_odds': home_odds,
                'away_odds': away_odds,
                'bookies_count': bookies_count,
                'source': 'OddsPortal',
                'scraped_at': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.warning(f"Error extracting game data: {e}")
            return None
    
    def extract_scores(self, participants) -> Tuple[Optional[int], Optional[int]]:
        """Извлечь счет игры"""
        try:
            # Ищем все числа в тексте
            all_text = participants.get_text()
            
            # Ищем числа в тексте
            numbers = re.findall(r'\b(\d+)\b', all_text)
            
            if len(numbers) >= 2:
                # Берем последние два числа как счет
                away_score = int(numbers[-2])
                home_score = int(numbers[-1])
                return home_score, away_score
            
            return None, None
            
        except Exception as e:
            logger.warning(f"Error extracting scores: {e}")
            return None, None
    
    def extract_odds(self, row) -> Tuple[Optional[float], Optional[float]]:
        """Извлечь коэффициенты"""
        try:
            # Ищем контейнеры с коэффициентами
            odds_containers = row.find_all('div', {'data-testid': lambda x: x and 'odd-container' in x})
            
            home_odds = None
            away_odds = None
            
            for container in odds_containers:
                # Ищем текст коэффициента
                odds_text_elem = container.find('p')
                if odds_text_elem:
                    odds_text = odds_text_elem.get_text(strip=True)
                    try:
                        odds_value = float(odds_text)
                        if home_odds is None:
                            home_odds = odds_value
                        elif away_odds is None:
                            away_odds = odds_value
                            break
                    except ValueError:
                        continue
            
            return home_odds, away_odds
            
        except Exception as e:
            logger.warning(f"Error extracting odds: {e}")
            return None, None
    
    def extract_bookies_count(self, row) -> int:
        """Извлечь количество букмекеров"""
        try:
            bookies_elem = row.find('div', {'data-testid': 'bookies-amount-item'})
            if bookies_elem:
                text = bookies_elem.get_text(strip=True)
                if text.isdigit():
                    return int(text)
            return 0
            
        except Exception as e:
            logger.warning(f"Error extracting bookies count: {e}")
            return 0
    
    def extract_game_time(self, row) -> Optional[str]:
        """Извлечь время игры"""
        try:
            time_elem = row.find('div', {'data-testid': 'time-item'})
            if time_elem:
                time_text = time_elem.get_text(strip=True)
                return time_text
            return None
            
        except Exception as e:
            logger.warning(f"Error extracting game time: {e}")
            return None
    
    def has_next_page(self, soup: BeautifulSoup, current_page: int) -> bool:
        """Проверить наличие следующей страницы"""
        try:
            # Ищем пагинацию
            pagination = soup.find('div', {'data-testid': lambda x: x and 'pagination' in x})
            if not pagination:
                return False
            
            # Ищем ссылку "Next" или номер следующей страницы
            next_link = pagination.find('a', string='Next')
            if next_link:
                return True
            
            # Ищем ссылку с номером следующей страницы
            next_page_link = pagination.find('a', string=str(current_page + 1))
            if next_page_link:
                return True
            
            # Ищем любую ссылку с номером больше текущего
            page_links = pagination.find_all('a')
            for link in page_links:
                try:
                    page_num = int(link.get_text(strip=True))
                    if page_num > current_page:
                        return True
                except ValueError:
                    continue
            
            return False
            
        except Exception as e:
            logger.warning(f"Error checking next page: {e}")
            return False
    
    def scrape_multiple_seasons(self, years: List[int]) -> pd.DataFrame:
        """Скрапить несколько сезонов"""
        logger.info(f"🚀 Starting multi-season scrape for years: {years}")
        
        all_data = []
        
        try:
            for year in years:
                logger.info(f"📅 Processing season {year}")
                season_data = self.scrape_season_odds(year)
                all_data.extend(season_data)
                
                # Сохраняем промежуточные результаты
                if season_data:
                    self.save_season_data(season_data, year)
                
                # Пауза между сезонами
                time.sleep(self.delay * 2)
        
        finally:
            self.cleanup_driver()
        
        # Создаем DataFrame
        df = pd.DataFrame(all_data)
        
        if not df.empty:
            # Очистка и валидация данных
            df = self.clean_data(df)
            
            # Сохраняем полный датасет
            self.save_full_dataset(df)
            
            logger.info(f"✅ Multi-season scrape completed: {len(df)} games")
        
        return df
    
    def clean_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Очистить и валидировать данные"""
        logger.info("🧹 Cleaning and validating data")
        
        # Удаляем дубликаты
        initial_count = len(df)
        df = df.drop_duplicates(subset=['date', 'home_team', 'away_team'])
        logger.info(f"Removed {initial_count - len(df)} duplicates")
        
        # Валидация команд
        valid_teams = set(self.team_mapping.values())
        invalid_teams = df[~df['home_team'].isin(valid_teams) | ~df['away_team'].isin(valid_teams)]
        if not invalid_teams.empty:
            logger.warning(f"Found {len(invalid_teams)} games with invalid team names")
        
        # Валидация коэффициентов
        df = df.dropna(subset=['home_odds', 'away_odds'])
        df = df[(df['home_odds'] > 1.0) & (df['away_odds'] > 1.0)]
        
        # Сортировка по дате
        df = df.sort_values('date').reset_index(drop=True)
        
        logger.info(f"✅ Data cleaning completed: {len(df)} valid games")
        return df
    
    def save_season_data(self, data: List[Dict], year: int):
        """Сохранить данные сезона"""
        if not data:
            return
        
        filename = self.data_dir / f"wnba_odds_{year}.json"
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"💾 Season {year} data saved: {filename}")
    
    def save_full_dataset(self, df: pd.DataFrame):
        """Сохранить полный датасет"""
        # JSON формат
        json_file = self.data_dir / "wnba_historical_odds_full.json"
        df.to_json(json_file, orient='records', indent=2, date_format='iso')
        
        # CSV формат
        csv_file = self.data_dir / "wnba_historical_odds_full.csv"
        df.to_csv(csv_file, index=False)
        
        # Parquet формат
        parquet_file = self.data_dir / "wnba_historical_odds_full.parquet"
        df.to_parquet(parquet_file, index=False)
        
        logger.info(f"💾 Full dataset saved:")
        logger.info(f"   JSON: {json_file}")
        logger.info(f"   CSV: {csv_file}")
        logger.info(f"   Parquet: {parquet_file}")
        
        # Статистика
        self.print_dataset_stats(df)
    
    def print_dataset_stats(self, df: pd.DataFrame):
        """Вывести статистику датасета"""
        if df.empty:
            logger.warning("Dataset is empty")
            return
        
        logger.info("📊 DATASET STATISTICS:")
        logger.info(f"   Total games: {len(df)}")
        logger.info(f"   Date range: {df['date'].min()} to {df['date'].max()}")
        logger.info(f"   Years: {sorted(df['year'].unique())}")
        logger.info(f"   Teams: {len(df['home_team'].unique())}")
        logger.info(f"   Games with odds: {len(df.dropna(subset=['home_odds', 'away_odds']))}")
        logger.info(f"   Average bookies per game: {df['bookies_count'].mean():.1f}")
        
        # Топ команд по количеству игр
        team_games = pd.concat([df['home_team'], df['away_team']]).value_counts()
        logger.info("   Top teams by games:")
        for team, count in team_games.head(5).items():
            logger.info(f"     {team}: {count} games")

def main():
    """Основная функция"""
    import argparse
    
    parser = argparse.ArgumentParser(description='WNBA Historical Odds Parser Final Working')
    parser.add_argument('--years', nargs='+', type=int, default=[2024, 2025],
                       help='Years to scrape (default: 2024-2025)')
    parser.add_argument('--headless', action='store_true', default=True,
                       help='Run browser in headless mode')
    parser.add_argument('--delay', type=float, default=3.0,
                       help='Delay between requests in seconds')
    
    args = parser.parse_args()
    
    print("🏀 WNBA HISTORICAL ODDS PARSER FINAL WORKING")
    print("=" * 50)
    print(f"📅 Years: {args.years}")
    print(f"🖥️  Headless: {args.headless}")
    print(f"⏱️  Delay: {args.delay}s")
    print("=" * 50)
    
    # Создаем парсер
    parser = OddsPortalFinalWorking(headless=args.headless, delay=args.delay)
    
    try:
        # Запускаем скрапинг
        df = parser.scrape_multiple_seasons(args.years)
        
        if not df.empty:
            print(f"\n✅ SUCCESS!")
            print(f"📊 Scraped {len(df)} games")
            print(f"📁 Data saved to: data/historical_odds/")
            return 0
        else:
            print(f"\n❌ FAILED!")
            print("No data was scraped")
            return 1
            
    except KeyboardInterrupt:
        print(f"\n⚠️ Interrupted by user")
        return 1
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        return 1

if __name__ == "__main__":
    exit(main())