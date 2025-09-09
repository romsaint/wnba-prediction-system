#!/usr/bin/env python3
"""
АНАЛИЗ СТРУКТУРЫ ODDS PORTAL
Детальный анализ HTML структуры для правильного парсинга
"""

import sys
import os
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from bs4 import BeautifulSoup
import time
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class OddsPortalStructureAnalyzer:
    """Анализатор структуры OddsPortal"""
    
    def __init__(self):
        self.driver = None
        self.setup_driver()
    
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
    
    def analyze_page_structure(self, url: str):
        """Анализировать структуру страницы"""
        try:
            logger.info(f"Analyzing page: {url}")
            self.driver.get(url)
            
            # Ждем загрузки страницы
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            
            # Дополнительное время для загрузки JavaScript
            time.sleep(3)
            
            # Получаем HTML
            html = self.driver.page_source
            soup = BeautifulSoup(html, 'html.parser')
            
            # Анализируем структуру
            self._analyze_pagination(soup)
            self._analyze_game_rows(soup)
            self._analyze_team_elements(soup)
            self._analyze_score_elements(soup)
            self._analyze_odds_elements(soup)
            self._analyze_date_elements(soup)
            
            # Сохраняем HTML для детального анализа
            with open('data/historical_odds/debug_structure_analysis.html', 'w', encoding='utf-8') as f:
                f.write(html)
            
            logger.info("Structure analysis completed. HTML saved to debug_structure_analysis.html")
            
        except Exception as e:
            logger.error(f"Error analyzing page structure: {e}")
    
    def _analyze_pagination(self, soup: BeautifulSoup):
        """Анализировать структуру пагинации"""
        logger.info("=== PAGINATION ANALYSIS ===")
        
        # Ищем различные варианты пагинации
        pagination_selectors = [
            'div[class*="pagination"]',
            'nav[class*="pagination"]',
            'div[class*="page"]',
            'ul[class*="pagination"]',
            'div[data-testid*="pagination"]',
            'div[data-testid*="page"]'
        ]
        
        for selector in pagination_selectors:
            elements = soup.select(selector)
            if elements:
                logger.info(f"Found pagination with selector '{selector}': {len(elements)} elements")
                for i, elem in enumerate(elements[:3]):  # Показываем первые 3
                    logger.info(f"  Element {i+1}: {elem.get('class', [])} - {elem.get('data-testid', 'no-testid')}")
                    logger.info(f"    Text: {elem.get_text()[:100]}...")
        
        # Ищем кнопки "Next" или номера страниц
        next_buttons = soup.find_all(['a', 'button'], string=lambda text: text and 'next' in text.lower())
        if next_buttons:
            logger.info(f"Found {len(next_buttons)} 'next' buttons")
            for btn in next_buttons:
                logger.info(f"  Next button: {btn.name} - {btn.get('class', [])} - {btn.get('href', 'no-href')}")
        
        # Ищем ссылки с номерами страниц
        page_links = soup.find_all('a', href=lambda href: href and 'page' in href)
        if page_links:
            logger.info(f"Found {len(page_links)} page links")
            for link in page_links[:5]:  # Показываем первые 5
                logger.info(f"  Page link: {link.get('href')} - Text: {link.get_text()}")
    
    def _analyze_game_rows(self, soup: BeautifulSoup):
        """Анализировать структуру строк с играми"""
        logger.info("=== GAME ROWS ANALYSIS ===")
        
        # Ищем различные варианты строк с играми
        row_selectors = [
            'tr[class*="game"]',
            'div[class*="game"]',
            'div[data-testid*="game"]',
            'div[data-testid*="event"]',
            'tr[data-testid*="game"]',
            'tr[data-testid*="event"]',
            'div[class*="match"]',
            'div[class*="event"]'
        ]
        
        for selector in row_selectors:
            elements = soup.select(selector)
            if elements:
                logger.info(f"Found game rows with selector '{selector}': {len(elements)} elements")
                
                # Анализируем первую строку детально
                if elements:
                    first_row = elements[0]
                    logger.info(f"  First row classes: {first_row.get('class', [])}")
                    logger.info(f"  First row data-testid: {first_row.get('data-testid', 'no-testid')}")
                    logger.info(f"  First row HTML preview: {str(first_row)[:200]}...")
                    
                    # Ищем дочерние элементы
                    children = first_row.find_all(['div', 'span', 'td', 'a'])
                    logger.info(f"  Found {len(children)} child elements")
                    for i, child in enumerate(children[:10]):  # Показываем первые 10
                        logger.info(f"    Child {i+1}: {child.name} - {child.get('class', [])} - {child.get('data-testid', 'no-testid')}")
    
    def _analyze_team_elements(self, soup: BeautifulSoup):
        """Анализировать элементы с названиями команд"""
        logger.info("=== TEAM ELEMENTS ANALYSIS ===")
        
        team_selectors = [
            'a[class*="participant"]',
            'div[class*="participant"]',
            'span[class*="participant"]',
            'div[data-testid*="participant"]',
            'a[data-testid*="participant"]',
            'div[class*="team"]',
            'a[class*="team"]'
        ]
        
        for selector in team_selectors:
            elements = soup.select(selector)
            if elements:
                logger.info(f"Found team elements with selector '{selector}': {len(elements)} elements")
                for i, elem in enumerate(elements[:5]):  # Показываем первые 5
                    logger.info(f"  Team element {i+1}: {elem.get_text().strip()}")
                    logger.info(f"    Classes: {elem.get('class', [])}")
                    logger.info(f"    Data-testid: {elem.get('data-testid', 'no-testid')}")
    
    def _analyze_score_elements(self, soup: BeautifulSoup):
        """Анализировать элементы со счетами"""
        logger.info("=== SCORE ELEMENTS ANALYSIS ===")
        
        score_selectors = [
            'div[class*="score"]',
            'span[class*="score"]',
            'div[data-testid*="score"]',
            'span[data-testid*="score"]',
            'div[class*="result"]',
            'span[class*="result"]'
        ]
        
        for selector in score_selectors:
            elements = soup.select(selector)
            if elements:
                logger.info(f"Found score elements with selector '{selector}': {len(elements)} elements")
                for i, elem in enumerate(elements[:5]):  # Показываем первые 5
                    text = elem.get_text().strip()
                    if text and any(char.isdigit() for char in text):
                        logger.info(f"  Score element {i+1}: '{text}'")
                        logger.info(f"    Classes: {elem.get('class', [])}")
                        logger.info(f"    Data-testid: {elem.get('data-testid', 'no-testid')}")
    
    def _analyze_odds_elements(self, soup: BeautifulSoup):
        """Анализировать элементы с коэффициентами"""
        logger.info("=== ODDS ELEMENTS ANALYSIS ===")
        
        odds_selectors = [
            'div[class*="odd"]',
            'span[class*="odd"]',
            'div[data-testid*="odd"]',
            'span[data-testid*="odd"]',
            'div[class*="coefficient"]',
            'span[class*="coefficient"]'
        ]
        
        for selector in odds_selectors:
            elements = soup.select(selector)
            if elements:
                logger.info(f"Found odds elements with selector '{selector}': {len(elements)} elements")
                for i, elem in enumerate(elements[:5]):  # Показываем первые 5
                    text = elem.get_text().strip()
                    if text and any(char.isdigit() or char == '.' for char in text):
                        logger.info(f"  Odds element {i+1}: '{text}'")
                        logger.info(f"    Classes: {elem.get('class', [])}")
                        logger.info(f"    Data-testid: {elem.get('data-testid', 'no-testid')}")
    
    def _analyze_date_elements(self, soup: BeautifulSoup):
        """Анализировать элементы с датами"""
        logger.info("=== DATE ELEMENTS ANALYSIS ===")
        
        date_selectors = [
            'div[class*="date"]',
            'span[class*="date"]',
            'div[class*="time"]',
            'span[class*="time"]',
            'div[data-testid*="date"]',
            'div[data-testid*="time"]'
        ]
        
        for selector in date_selectors:
            elements = soup.select(selector)
            if elements:
                logger.info(f"Found date/time elements with selector '{selector}': {len(elements)} elements")
                for i, elem in enumerate(elements[:5]):  # Показываем первые 5
                    text = elem.get_text().strip()
                    if text:
                        logger.info(f"  Date/time element {i+1}: '{text}'")
                        logger.info(f"    Classes: {elem.get('class', [])}")
                        logger.info(f"    Data-testid: {elem.get('data-testid', 'no-testid')}")
    
    def close(self):
        """Закрыть WebDriver"""
        if self.driver:
            self.driver.quit()
            logger.info("WebDriver closed")

def main():
    """Основная функция"""
    print("🔍 ODDS PORTAL STRUCTURE ANALYZER")
    print("=" * 50)
    
    analyzer = OddsPortalStructureAnalyzer()
    
    try:
        # Анализируем страницу результатов WNBA 2024
        url = "https://www.oddsportal.com/basketball/usa/wnba-2024/results/"
        analyzer.analyze_page_structure(url)
        
        print("\n✅ Analysis completed!")
        print("Check debug_structure_analysis.html for detailed HTML structure")
        
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        return 1
    finally:
        analyzer.close()
    
    return 0

if __name__ == "__main__":
    exit(main())


