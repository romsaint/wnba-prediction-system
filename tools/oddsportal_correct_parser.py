#!/usr/bin/env python3
"""
ПРАВИЛЬНЫЙ ПАРСЕР ODDS PORTAL
Исправленный парсер на основе анализа реальной структуры сайта
"""

import sys
import os
import argparse
import time
import re
import json
import csv
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional, Any
import logging

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from bs4 import BeautifulSoup

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class CorrectOddsPortalParser:
    """Правильный парсер OddsPortal на основе анализа структуры"""
    
    def __init__(self, delay: float = 2.0):
        self.delay = delay
        self.driver = None
        self.data_dir = Path("data/historical_odds")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # Маппинг названий команд OddsPortal -> наши названия
        self.team_mapping = {
            'Las Vegas Aces': 'Las Vegas Aces',
            'Dallas Wings': 'Dallas Wings', 
            'Minnesota Lynx': 'Minnesota Lynx',
            'Atlanta Dream': 'Atlanta Dream',
            'Indiana Fever': 'Indiana Fever',
            'New York Liberty': 'New York Liberty',
            'Phoenix Mercury': 'Phoenix Mercury',
            'Chicago Sky': 'Chicago Sky',
            'Connecticut Sun': 'Connecticut Sun',
            'Seattle Storm': 'Seattle Storm',
            'Washington Mystics': 'Washington Mystics',
            'Los Angeles Sparks': 'Los Angeles Sparks'
        }
        
        logger.info("CorrectOddsPortalParser initialized")
    
    def setup_driver(self):
        """Настройка WebDriver"""
        options = Options()
        options.add_argument('--headless')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        options.add_argument('--window-size=1920,1080')
        options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36')
        
        try:
            self.driver = webdriver.Chrome(options=options)
            logger.info("WebDriver initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize WebDriver: {e}")
            raise
    
    def scrape_year(self, year: int) -> List[Dict[str, Any]]:
        """Скрапить данные за год"""
        logger.info(f"Scraping WNBA data for year {year}")
        
        if not self.driver:
            self.setup_driver()
        
        all_games = []
        page = 1
        current_date = None
        
        while True:
            try:
                # URL для страницы результатов
                if page == 1:
                    url = f"https://www.oddsportal.com/basketball/usa/wnba-{year}/results/"
                else:
                    url = f"https://www.oddsportal.com/basketball/usa/wnba-{year}/results/#/page/{page}/"
                
                logger.info(f"Scraping page {page}: {url}")
                
                self.driver.get(url)
                
                # Ждем загрузки страницы
                WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.TAG_NAME, "body"))
                )
                
                # Дополнительное время для загрузки JavaScript
                time.sleep(self.delay)
                
                # Парсим страницу
                soup = BeautifulSoup(self.driver.page_source, 'html.parser')
                
                # Извлекаем игры с этой страницы
                page_games, current_date = self._extract_games_from_page(soup, year, current_date)
                
                if not page_games:
                    logger.info(f"No games found on page {page}, stopping")
                    break
                
                all_games.extend(page_games)
                logger.info(f"Extracted {len(page_games)} games from page {page}")
                
                # Проверяем, есть ли следующая страница
                if not self._has_next_page(soup, page):
                    logger.info(f"No next page found, stopping at page {page}")
                    break
                
                page += 1
                
                # Защита от бесконечного цикла
                if page > 50:  # Максимум 50 страниц
                    logger.warning("Reached maximum page limit (50), stopping")
                    break
                
            except Exception as e:
                logger.error(f"Error scraping page {page}: {e}")
                break
        
        logger.info(f"Total games scraped for {year}: {len(all_games)}")
        return all_games
    
    def _extract_games_from_page(self, soup: BeautifulSoup, year: int, current_date: str = None) -> tuple:
        """Извлечь игры со страницы"""
        games = []
        
        # Сначала извлекаем все заголовки дат на странице
        date_headers = soup.find_all('div', {'data-testid': 'date-header'})
        date_map = {}
        
        for date_header in date_headers:
            date_text = date_header.get_text().strip()
            date_match = re.search(r'(\d{1,2})\s+(\w{3})\s+(\d{4})', date_text)
            if date_match:
                day, month, year_str = date_match.groups()
                month_map = {
                    'Jan': '01', 'Feb': '02', 'Mar': '03', 'Apr': '04',
                    'May': '05', 'Jun': '06', 'Jul': '07', 'Aug': '08',
                    'Sep': '09', 'Oct': '10', 'Nov': '11', 'Dec': '12'
                }
                month_num = month_map.get(month, '01')
                formatted_date = f"{year_str}-{month_num}-{day.zfill(2)}"
                date_map[date_header] = formatted_date
        
        # Ищем строки с играми по правильному селектору
        game_rows = soup.find_all('div', {'data-testid': 'game-row'})
        
        if not game_rows:
            logger.warning("No game rows found on page")
            return games, current_date
        
        logger.info(f"Found {len(game_rows)} game rows on page")
        
        for game_row in game_rows:
            try:
                # Ищем ближайший заголовок даты для этой игры
                game_date = self._find_nearest_date_header(game_row, date_map)
                if game_date:
                    current_date = game_date
                
                # Извлекаем данные игры
                game_data = self._extract_game_data_correct(game_row, year, current_date)
                
                if game_data:
                    games.append(game_data)
                    
            except Exception as e:
                logger.error(f"Error extracting game data: {e}")
                continue
        
        return games, current_date
    
    def _find_nearest_date_header(self, game_row, date_map: Dict) -> Optional[str]:
        """Найти ближайший заголовок даты для игры"""
        try:
            # Ищем заголовок даты перед текущей строкой
            current_element = game_row
            while current_element:
                # Проверяем предыдущие элементы
                prev_sibling = current_element.find_previous_sibling()
                while prev_sibling:
                    if prev_sibling in date_map:
                        return date_map[prev_sibling]
                    prev_sibling = prev_sibling.find_previous_sibling()
                
                # Переходим к родительскому элементу
                current_element = current_element.parent
                if current_element and current_element in date_map:
                    return date_map[current_element]
            
            return None
        except Exception as e:
            logger.debug(f"Error finding nearest date header: {e}")
            return None
    
    def _extract_date_from_row(self, game_row) -> Optional[str]:
        """Извлечь дату из строки игры"""
        try:
            # Ищем заголовок даты в родительском элементе
            parent = game_row.parent
            if parent:
                # Ищем заголовок даты перед текущей строкой
                date_header = parent.find_previous_sibling('div', {'data-testid': 'date-header'})
                if date_header:
                    date_text = date_header.get_text().strip()
                    # Парсим дату в формате "21 Oct 2024"
                    date_match = re.search(r'(\d{1,2})\s+(\w{3})\s+(\d{4})', date_text)
                    if date_match:
                        day, month, year = date_match.groups()
                        # Конвертируем месяц
                        month_map = {
                            'Jan': '01', 'Feb': '02', 'Mar': '03', 'Apr': '04',
                            'May': '05', 'Jun': '06', 'Jul': '07', 'Aug': '08',
                            'Sep': '09', 'Oct': '10', 'Nov': '11', 'Dec': '12'
                        }
                        month_num = month_map.get(month, '01')
                        return f"{year}-{month_num}-{day.zfill(2)}"
                
                # Альтернативный поиск - ищем в том же контейнере
                date_headers = parent.find_all('div', {'data-testid': 'date-header'})
                if date_headers:
                    # Берем последний заголовок даты
                    last_date_header = date_headers[-1]
                    date_text = last_date_header.get_text().strip()
                    date_match = re.search(r'(\d{1,2})\s+(\w{3})\s+(\d{4})', date_text)
                    if date_match:
                        day, month, year = date_match.groups()
                        month_map = {
                            'Jan': '01', 'Feb': '02', 'Mar': '03', 'Apr': '04',
                            'May': '05', 'Jun': '06', 'Jul': '07', 'Aug': '08',
                            'Sep': '09', 'Oct': '10', 'Nov': '11', 'Dec': '12'
                        }
                        month_num = month_map.get(month, '01')
                        return f"{year}-{month_num}-{day.zfill(2)}"
        except Exception as e:
            logger.debug(f"Error extracting date: {e}")
        
        return None
    
    def _extract_game_data_correct(self, game_row, year: int, current_date: str = None) -> Optional[Dict[str, Any]]:
        """Правильно извлечь данные игры"""
        try:
            game_data = {}
            
            # Дата
            if current_date:
                game_data['date'] = current_date
            else:
                game_data['date'] = f"{year}-01-01"  # Fallback
            
            # Время
            time_elem = game_row.find('div', {'data-testid': 'time-item'})
            if time_elem:
                time_text = time_elem.get_text().strip()
                # Извлекаем время в формате HH:MM
                time_match = re.search(r'(\d{2}):(\d{2})', time_text)
                if time_match:
                    game_data['time'] = f"{time_match.group(1)}:{time_match.group(2)}"
                else:
                    game_data['time'] = 'N/A'
            else:
                game_data['time'] = 'N/A'
            
            # Команды и счет
            participants_div = game_row.find('div', {'data-testid': 'event-participants'})
            if not participants_div:
                logger.warning("No event-participants found")
                return None
            
            # Извлекаем команды и счет из правильной структуры
            team_data = self._extract_teams_and_scores_correct(participants_div)
            if not team_data:
                return None
            
            game_data.update(team_data)
            
            # Коэффициенты
            odds_data = self._extract_odds_correct(game_row)
            game_data.update(odds_data)
            
            # Количество букмекеров
            bookies_elem = game_row.find('div', {'data-testid': 'bookies-amount-item'})
            if bookies_elem:
                bookies_text = bookies_elem.get_text().strip()
                game_data['bookies_count'] = bookies_text
            else:
                game_data['bookies_count'] = 'N/A'
            
            # Метаданные
            game_data['year'] = year
            game_data['source'] = 'OddsPortal'
            game_data['scraped_at'] = datetime.now().isoformat()
            
            return game_data
            
        except Exception as e:
            logger.error(f"Error extracting game data: {e}")
            return None
    
    def _extract_teams_and_scores_correct(self, participants_div) -> Optional[Dict[str, Any]]:
        """Правильно извлечь команды и счет"""
        try:
            # Ищем p элементы с классом participant-name (на основе отладки)
            team_elements = participants_div.find_all('p', class_='participant-name')
            
            if len(team_elements) < 2:
                logger.warning("Not enough team elements found")
                return None
            
            # Извлекаем названия команд
            home_team_name = team_elements[0].get_text().strip()
            away_team_name = team_elements[1].get_text().strip()
            
            # Нормализуем названия команд
            home_team = self._normalize_team_name(home_team_name)
            away_team = self._normalize_team_name(away_team_name)
            
            # Ищем счет в тексте (формат "67–62")
            score_text = participants_div.get_text()
            score_match = re.search(r'(\d+)–(\d+)', score_text)
            home_score = 'N/A'
            away_score = 'N/A'
            
            if score_match:
                home_score = score_match.group(1)
                away_score = score_match.group(2)
            else:
                # Ищем счет в отдельных div элементах с классом font-bold
                score_divs = participants_div.find_all('div', class_=lambda x: x and 'font-bold' in x and 'flex' in x)
                if len(score_divs) >= 2:
                    # Берем текст из div элементов со счетом
                    home_score_text = score_divs[0].get_text().strip()
                    away_score_text = score_divs[1].get_text().strip()
                    
                    # Извлекаем числа из текста
                    home_numbers = re.findall(r'\d+', home_score_text)
                    away_numbers = re.findall(r'\d+', away_score_text)
                    
                    if home_numbers and away_numbers:
                        home_score = home_numbers[0]
                        away_score = away_numbers[0]
            
            return {
                'home_team': home_team,
                'away_team': away_team,
                'home_score': home_score,
                'away_score': away_score
            }
            
        except Exception as e:
            logger.error(f"Error extracting teams and scores: {e}")
            return None
    
    def _extract_team_name_and_score(self, team_link) -> Optional[Dict[str, str]]:
        """Извлечь название команды и счет из ссылки"""
        try:
            # Получаем весь текст ссылки
            full_text = team_link.get_text().strip()
            
            # Ищем счет в конце текста (формат: "Team Name W85" или "Team Name 85")
            score_match = re.search(r'([A-Za-z\s]+?)\s*W?(\d+)$', full_text)
            
            if score_match:
                team_name = score_match.group(1).strip()
                score = score_match.group(2)
                
                # Нормализуем название команды
                normalized_team = self._normalize_team_name(team_name)
                
                return {
                    'team': normalized_team,
                    'score': score
                }
            else:
                # Если счет не найден, возвращаем только название команды
                team_name = full_text.strip()
                normalized_team = self._normalize_team_name(team_name)
                
                return {
                    'team': normalized_team,
                    'score': 'N/A'
                }
                
        except Exception as e:
            logger.error(f"Error extracting team name and score: {e}")
            return None
    
    def _extract_odds_correct(self, game_row) -> Dict[str, str]:
        """Правильно извлечь коэффициенты"""
        odds_data = {'home_odds': 'N/A', 'away_odds': 'N/A'}
        
        try:
            # Ищем контейнеры с коэффициентами
            home_odds_elem = game_row.find('div', {'data-testid': 'odd-container-winning'})
            away_odds_elem = game_row.find('div', {'data-testid': 'odd-container-default'})
            
            if home_odds_elem:
                home_odds_text = home_odds_elem.get_text().strip()
                if home_odds_text and home_odds_text != '-':
                    odds_data['home_odds'] = home_odds_text
            
            if away_odds_elem:
                away_odds_text = away_odds_elem.get_text().strip()
                if away_odds_text and away_odds_text != '-':
                    odds_data['away_odds'] = away_odds_text
                    
        except Exception as e:
            logger.error(f"Error extracting odds: {e}")
        
        return odds_data
    
    def _normalize_team_name(self, team_name: str) -> str:
        """Нормализовать название команды"""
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
    
    def _has_next_page(self, soup: BeautifulSoup, current_page: int) -> bool:
        """Проверить, есть ли следующая страница"""
        try:
            # Ищем пагинацию
            pagination = soup.find('div', class_='pagination')
            if not pagination:
                return False
            
            # Ищем ссылку на следующую страницу
            next_page = current_page + 1
            next_link = pagination.find('a', string=str(next_page))
            
            return next_link is not None
            
        except Exception as e:
            logger.error(f"Error checking next page: {e}")
            return False
    
    def save_data(self, all_games: List[Dict[str, Any]], years: List[int]):
        """Сохранить данные в файлы"""
        if not all_games:
            logger.warning("No games to save")
            return
        
        # Удаляем дубликаты
        unique_games = self._remove_duplicates(all_games)
        logger.info(f"Removed duplicates: {len(all_games)} -> {len(unique_games)}")
        
        # Создаем DataFrame
        df = pd.DataFrame(unique_games)
        
        # Конвертируем типы данных
        df = self._convert_data_types(df)
        
        # Генерируем имена файлов
        years_str = "_".join(map(str, years))
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Сохраняем в разные форматы
        json_file = self.data_dir / f"wnba_odds_correct_{years_str}_{timestamp}.json"
        csv_file = self.data_dir / f"wnba_odds_correct_{years_str}_{timestamp}.csv"
        parquet_file = self.data_dir / f"wnba_odds_correct_{years_str}_{timestamp}.parquet"
        
        # JSON
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(unique_games, f, indent=2, ensure_ascii=False)
        
        # CSV
        df.to_csv(csv_file, index=False, encoding='utf-8')
        
        # Parquet
        df.to_parquet(parquet_file, index=False)
        
        logger.info(f"Data saved to:")
        logger.info(f"  JSON: {json_file}")
        logger.info(f"  CSV: {csv_file}")
        logger.info(f"  Parquet: {parquet_file}")
        
        # Статистика
        logger.info(f"Total games: {len(unique_games)}")
        logger.info(f"Games with scores: {len(df[df['home_score'] != 'N/A'])}")
        logger.info(f"Games with odds: {len(df[df['home_odds'] != 'N/A'])}")
    
    def _remove_duplicates(self, games: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Удалить дубликаты игр"""
        seen = set()
        unique_games = []
        
        for game in games:
            # Создаем ключ для проверки дубликатов
            key = (game.get('date'), game.get('home_team'), game.get('away_team'))
            
            if key not in seen:
                seen.add(key)
                unique_games.append(game)
        
        return unique_games
    
    def _convert_data_types(self, df: pd.DataFrame) -> pd.DataFrame:
        """Конвертировать типы данных"""
        try:
            # Конвертируем даты
            df['date'] = pd.to_datetime(df['date'], errors='coerce')
            
            # Конвертируем счета в числа
            df['home_score'] = pd.to_numeric(df['home_score'], errors='coerce')
            df['away_score'] = pd.to_numeric(df['away_score'], errors='coerce')
            
            # Конвертируем коэффициенты в числа
            df['home_odds'] = pd.to_numeric(df['home_odds'], errors='coerce')
            df['away_odds'] = pd.to_numeric(df['away_odds'], errors='coerce')
            
            # Конвертируем год в число
            df['year'] = pd.to_numeric(df['year'], errors='coerce')
            
        except Exception as e:
            logger.error(f"Error converting data types: {e}")
        
        return df
    
    def close(self):
        """Закрыть WebDriver"""
        if self.driver:
            self.driver.quit()
            logger.info("WebDriver closed")

def main():
    """Основная функция"""
    parser = argparse.ArgumentParser(description='Correct OddsPortal Parser for WNBA')
    parser.add_argument('--years', nargs='+', type=int, default=[2024], 
                       help='Years to scrape (default: 2024)')
    parser.add_argument('--delay', type=float, default=2.0,
                       help='Delay between requests in seconds (default: 2.0)')
    
    args = parser.parse_args()
    
    print("🏀 CORRECT ODDS PORTAL PARSER")
    print("=" * 50)
    print(f"Years: {args.years}")
    print(f"Delay: {args.delay}s")
    print("=" * 50)
    
    parser_instance = CorrectOddsPortalParser(delay=args.delay)
    
    try:
        all_games = []
        
        for year in args.years:
            logger.info(f"Starting scraping for year {year}")
            year_games = parser_instance.scrape_year(year)
            all_games.extend(year_games)
            logger.info(f"Completed scraping for year {year}: {len(year_games)} games")
        
        # Сохраняем все данные
        parser_instance.save_data(all_games, args.years)
        
        print(f"\n✅ SUCCESS!")
        print(f"📊 Total games scraped: {len(all_games)}")
        print(f"📅 Years: {args.years}")
        
    except Exception as e:
        logger.error(f"Scraping failed: {e}")
        return 1
    finally:
        parser_instance.close()
    
    return 0

if __name__ == "__main__":
    exit(main())
