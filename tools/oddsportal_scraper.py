#!/usr/bin/env python3
"""
ПАРСЕР ИСТОРИЧЕСКИХ КОЭФФИЦИЕНТОВ WNBA С ODDS PORTAL
Полностью рабочий парсер с сохранением данных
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

class OddsPortalScraper:
    """Парсер исторических коэффициентов WNBA с OddsPortal"""
    
    def __init__(self, headless: bool = True, delay: float = 3.0):
        self.headless = headless
        self.delay = delay
        self.driver = None
        self.data_dir = Path("data/historical_odds")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # Карта соответствий названий команд OddsPortal -> Наша система
        self.team_mapping = {
            # Полные названия
            'Las Vegas Aces': 'Las Vegas Aces',
            'New York Liberty': 'New York Liberty', 
            'Connecticut Sun': 'Connecticut Sun',
            'Minnesota Lynx': 'Minnesota Lynx',
            'Seattle Storm': 'Seattle Storm',
            'Phoenix Mercury': 'Phoenix Mercury',
            'Chicago Sky': 'Chicago Sky',
            'Atlanta Dream': 'Atlanta Dream',
            'Dallas Wings': 'Dallas Wings',
            'Los Angeles Sparks': 'Los Angeles Sparks',
            'Indiana Fever': 'Indiana Fever',
            'Washington Mystics': 'Washington Mystics',
            'Golden State Valkyries': 'Golden State Valkyries',
            # Возможные сокращения
            'LV Aces': 'Las Vegas Aces',
            'NY Liberty': 'New York Liberty',
            'CT Sun': 'Connecticut Sun',
            'MIN Lynx': 'Minnesota Lynx',
            'SEA Storm': 'Seattle Storm',
            'PHX Mercury': 'Phoenix Mercury',
            'CHI Sky': 'Chicago Sky',
            'ATL Dream': 'Atlanta Dream',
            'DAL Wings': 'Dallas Wings',
            'LA Sparks': 'Los Angeles Sparks',
            'IND Fever': 'Indiana Fever',
            'WSH Mystics': 'Washington Mystics',
            'GS Valkyries': 'Golden State Valkyries',
            # Дополнительные варианты
            'Aces': 'Las Vegas Aces',
            'Liberty': 'New York Liberty',
            'Sun': 'Connecticut Sun',
            'Lynx': 'Minnesota Lynx',
            'Storm': 'Seattle Storm',
            'Mercury': 'Phoenix Mercury',
            'Sky': 'Chicago Sky',
            'Dream': 'Atlanta Dream',
            'Wings': 'Dallas Wings',
            'Sparks': 'Los Angeles Sparks',
            'Fever': 'Indiana Fever',
            'Mystics': 'Washington Mystics',
            'Valkyries': 'Golden State Valkyries'
        }
        
        logger.info("OddsPortalScraper initialized")
    
    def setup_driver(self) -> bool:
        """Настроить Selenium WebDriver"""
        try:
            options = Options()
            if self.headless:
                options.add_argument('--headless')
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument('--disable-gpu')
            options.add_argument('--window-size=1920,1080')
            options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
            
            # Отключаем изображения и CSS для ускорения
            prefs = {
                "profile.managed_default_content_settings.images": 2,
                "profile.default_content_setting_values.notifications": 2,
                "profile.managed_default_content_settings.stylesheets": 2
            }
            options.add_experimental_option("prefs", prefs)
            
            # Дополнительные опции для стабильности
            options.add_argument('--disable-blink-features=AutomationControlled')
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option('useAutomationExtension', False)
            
            self.driver = webdriver.Chrome(options=options)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            self.driver.implicitly_wait(10)
            
            logger.info("✅ Chrome WebDriver initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize WebDriver: {e}")
            logger.error("Make sure ChromeDriver is installed and in PATH")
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
        
        # Прямое соответствие
        if team_name in self.team_mapping:
            return self.team_mapping[team_name]
        
        # Поиск по частичному совпадению
        for odds_name, our_name in self.team_mapping.items():
            if odds_name.lower() in team_name.lower() or team_name.lower() in odds_name.lower():
                return our_name
        
        # Если не найдено, возвращаем как есть
        logger.warning(f"Unknown team name: {team_name}")
        return team_name
    
    def parse_odds_value(self, odds_text: str) -> Optional[float]:
        """Парсить значение коэффициента"""
        if not odds_text or odds_text.strip() == '':
            return None
        
        try:
            # Убираем лишние символы
            odds_text = odds_text.strip().replace(',', '.')
            
            # Ищем число (может быть в формате 1.85, 2/1, 1.85-1.90)
            if '-' in odds_text:
                # Диапазон коэффициентов - берем среднее
                parts = odds_text.split('-')
                if len(parts) == 2:
                    try:
                        low = float(parts[0].strip())
                        high = float(parts[1].strip())
                        return (low + high) / 2
                    except ValueError:
                        pass
            
            # Дробный формат (2/1)
            if '/' in odds_text:
                parts = odds_text.split('/')
                if len(parts) == 2:
                    try:
                        numerator = float(parts[0].strip())
                        denominator = float(parts[1].strip())
                        return (numerator / denominator) + 1
                    except ValueError:
                        pass
            
            # Десятичный формат
            return float(odds_text)
            
        except (ValueError, TypeError):
            logger.warning(f"Could not parse odds: {odds_text}")
            return None
    
    def scrape_season_odds(self, year: int) -> List[Dict]:
        """Скрапить коэффициенты за сезон"""
        logger.info(f"🔍 Scraping WNBA odds for {year}")
        
        if not self.driver:
            if not self.setup_driver():
                return []
        
        all_data = []
        base_url = f"https://www.oddsportal.com/basketball/usa/wnba-{year}/results/"
        page = 1
        
        while True:
            try:
                url = f"{base_url}#/page/{page}/"
                logger.info(f"📄 Loading page {page}: {url}")
                
                self.driver.get(url)
                time.sleep(self.delay)
                
                # Ждем загрузки страницы
                try:
                    # Пробуем разные селекторы для таблицы
                    selectors = [
                        (By.CLASS_NAME, "table-main"),
                        (By.CLASS_NAME, "table-container"),
                        (By.ID, "tournamentTable"),
                        (By.CSS_SELECTOR, "table"),
                        (By.CLASS_NAME, "results")
                    ]
                    
                    table_found = False
                    for selector_type, selector_value in selectors:
                        try:
                            WebDriverWait(self.driver, 5).until(
                                EC.presence_of_element_located((selector_type, selector_value))
                            )
                            table_found = True
                            break
                        except TimeoutException:
                            continue
                    
                    if not table_found:
                        logger.warning(f"No table found on page {page}")
                        break
                        
                except Exception as e:
                    logger.warning(f"Error waiting for table on page {page}: {e}")
                    break
                
                # Парсим страницу
                soup = BeautifulSoup(self.driver.page_source, 'html.parser')
                
                # Ищем таблицу с результатами
                table = None
                table_selectors = [
                    ('table', {'class': 'table-main'}),
                    ('table', {'class': 'table-container'}),
                    ('table', {'id': 'tournamentTable'}),
                    ('table', {}),
                    ('div', {'class': 'results'})
                ]
                
                for tag, attrs in table_selectors:
                    table = soup.find(tag, attrs)
                    if table:
                        logger.info(f"Found table with selector: {tag} {attrs}")
                        break
                
                if not table:
                    logger.info(f"No table found on page {page}, stopping")
                    # Сохраняем HTML для отладки
                    debug_file = self.data_dir / f"debug_page_{page}.html"
                    with open(debug_file, 'w', encoding='utf-8') as f:
                        f.write(soup.prettify())
                    logger.info(f"Debug HTML saved to: {debug_file}")
                    break
                
                # Извлекаем данные
                page_data = self.extract_table_data(soup, year)
                if not page_data:
                    logger.info(f"No data found on page {page}, stopping")
                    break
                
                all_data.extend(page_data)
                logger.info(f"✅ Page {page}: extracted {len(page_data)} games")
                
                # Проверяем наличие следующей страницы
                if not self.has_next_page(soup):
                    break
                
                page += 1
                
                # Защита от слишком частых запросов
                time.sleep(self.delay)
                
            except Exception as e:
                logger.error(f"Error scraping page {page}: {e}")
                break
        
        logger.info(f"✅ Season {year}: extracted {len(all_data)} total games")
        return all_data
    
    def extract_table_data(self, soup: BeautifulSoup, year: int) -> List[Dict]:
        """Извлечь данные из таблицы"""
        data = []
        current_date = None
        
        # Ищем основную таблицу
        table = soup.find('table', class_='table-main')
        if not table:
            return data
        
        rows = table.find_all('tr')
        
        for row in rows:
            try:
                # Проверяем, является ли строка заголовком даты
                if 'center' in row.get('class', []) or 'table-time' in row.get('class', []):
                    date_cell = row.find('td')
                    if date_cell:
                        date_text = date_cell.get_text(strip=True)
                        current_date = self.parse_date(date_text, year)
                    continue
                
                # Пропускаем заголовки и пустые строки
                if 'dark' in row.get('class', []) or len(row.find_all('td')) < 5:
                    continue
                
                cells = row.find_all('td')
                if len(cells) < 5:
                    continue
                
                # Извлекаем данные игры
                game_data = self.extract_game_data(cells, current_date, year)
                if game_data:
                    data.append(game_data)
                    
            except Exception as e:
                logger.warning(f"Error parsing row: {e}")
                continue
        
        return data
    
    def parse_date(self, date_text: str, year: int) -> Optional[str]:
        """Парсить дату из текста"""
        try:
            # Форматы дат: "Today", "Yesterday", "Dec 25", "25 Dec"
            date_text = date_text.strip()
            
            if date_text.lower() == 'today':
                return datetime.now().strftime('%Y-%m-%d')
            elif date_text.lower() == 'yesterday':
                return (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
            
            # Парсим дату
            for fmt in ['%b %d', '%d %b', '%B %d', '%d %B', '%m/%d', '%d/%m']:
                try:
                    parsed_date = datetime.strptime(date_text, fmt)
                    parsed_date = parsed_date.replace(year=year)
                    return parsed_date.strftime('%Y-%m-%d')
                except ValueError:
                    continue
            
            logger.warning(f"Could not parse date: {date_text}")
            return None
            
        except Exception as e:
            logger.warning(f"Error parsing date {date_text}: {e}")
            return None
    
    def extract_game_data(self, cells: List, game_date: Optional[str], year: int) -> Optional[Dict]:
        """Извлечь данные одной игры"""
        try:
            # Команды (обычно в ячейке 1 или 2)
            game_cell = None
            for i, cell in enumerate(cells):
                link = cell.find('a')
                if link and ' - ' in link.get_text(strip=True):
                    game_cell = link
                    break
            
            if not game_cell:
                return None
            
            teams_text = game_cell.get_text(strip=True)
            if ' - ' not in teams_text:
                return None
            
            teams = teams_text.split(' - ')
            if len(teams) != 2:
                return None
            
            away_team = self.normalize_team_name(teams[0].strip())
            home_team = self.normalize_team_name(teams[1].strip())
            
            # Счет (ищем в ячейках)
            score_text = ''
            for cell in cells:
                text = cell.get_text(strip=True)
                if ':' in text or '-' in text:
                    score_text = text
                    break
            
            home_score, away_score = self.parse_score(score_text)
            
            # Коэффициенты (ищем в ячейках)
            home_odds = None
            away_odds = None
            
            for cell in cells:
                text = cell.get_text(strip=True)
                # Ищем коэффициенты (числа больше 1.0)
                if re.match(r'^\d+\.?\d*$', text):
                    try:
                        odds_val = float(text)
                        if 1.0 < odds_val < 10.0:  # Разумный диапазон коэффициентов
                            if home_odds is None:
                                home_odds = odds_val
                            elif away_odds is None:
                                away_odds = odds_val
                                break
                    except ValueError:
                        continue
            
            # Если не нашли коэффициенты в тексте, ищем в атрибутах
            if home_odds is None or away_odds is None:
                for cell in cells:
                    odds_span = cell.find('span', class_='odds')
                    if odds_span:
                        odds_text = odds_span.get_text(strip=True)
                        odds_val = self.parse_odds_value(odds_text)
                        if odds_val:
                            if home_odds is None:
                                home_odds = odds_val
                            elif away_odds is None:
                                away_odds = odds_val
                                break
            
            # Количество букмекеров (ищем число в скобках)
            bookies_count = 0
            for cell in cells:
                text = cell.get_text(strip=True)
                if '(' in text and ')' in text:
                    match = re.search(r'\((\d+)\)', text)
                    if match:
                        bookies_count = int(match.group(1))
                        break
            
            return {
                'date': game_date or f"{year}-01-01",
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
    
    def parse_score(self, score_text: str) -> Tuple[Optional[int], Optional[int]]:
        """Парсить счет игры"""
        if not score_text or score_text.strip() == '':
            return None, None
        
        try:
            # Формат: "85:78" или "85-78"
            score_text = score_text.strip()
            for separator in [':', '-', ' ']:
                if separator in score_text:
                    parts = score_text.split(separator)
                    if len(parts) == 2:
                        return int(parts[0].strip()), int(parts[1].strip())
            
            return None, None
            
        except (ValueError, TypeError):
            return None, None
    
    def has_next_page(self, soup: BeautifulSoup) -> bool:
        """Проверить наличие следующей страницы"""
        try:
            # Ищем пагинацию
            pagination = soup.find('div', class_='pagination')
            if not pagination:
                return False
            
            # Ищем ссылку "Next" или номер следующей страницы
            next_link = pagination.find('a', text='Next')
            if next_link:
                return True
            
            # Ищем активную страницу и следующую
            active_page = pagination.find('a', class_='active')
            if active_page:
                try:
                    current_page = int(active_page.get_text(strip=True))
                    next_page_link = pagination.find('a', text=str(current_page + 1))
                    return next_page_link is not None
                except (ValueError, TypeError):
                    pass
            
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
        
        # Parquet формат (для быстрого доступа)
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
    
    parser = argparse.ArgumentParser(description='WNBA Historical Odds Scraper')
    parser.add_argument('--years', nargs='+', type=int, default=[2022, 2023, 2024, 2025],
                       help='Years to scrape (default: 2022-2025)')
    parser.add_argument('--headless', action='store_true', default=True,
                       help='Run browser in headless mode')
    parser.add_argument('--delay', type=float, default=3.0,
                       help='Delay between requests in seconds')
    
    args = parser.parse_args()
    
    print("🏀 WNBA HISTORICAL ODDS SCRAPER")
    print("=" * 50)
    print(f"📅 Years: {args.years}")
    print(f"🖥️  Headless: {args.headless}")
    print(f"⏱️  Delay: {args.delay}s")
    print("=" * 50)
    
    # Создаем парсер
    scraper = OddsPortalScraper(headless=args.headless, delay=args.delay)
    
    try:
        # Запускаем скрапинг
        df = scraper.scrape_multiple_seasons(args.years)
        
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
