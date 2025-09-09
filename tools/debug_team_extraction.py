#!/usr/bin/env python3
"""
ОТЛАДКА ИЗВЛЕЧЕНИЯ КОМАНД
Детальный анализ структуры команд на OddsPortal
"""

import sys
import os
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup
import time
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class TeamExtractionDebugger:
    """Отладчик извлечения команд"""
    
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
    
    def debug_team_extraction(self, url: str):
        """Отладить извлечение команд"""
        try:
            logger.info(f"Debugging team extraction from: {url}")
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
            
            # Находим первую игру
            game_rows = soup.find_all('div', {'data-testid': 'game-row'})
            
            if not game_rows:
                logger.error("No game rows found")
                return
            
            logger.info(f"Found {len(game_rows)} game rows")
            
            # Анализируем первую игру детально
            first_game = game_rows[0]
            logger.info("=== ANALYZING FIRST GAME ===")
            logger.info(f"Game row HTML: {str(first_game)[:500]}...")
            
            # Ищем event-participants
            participants_div = first_game.find('div', {'data-testid': 'event-participants'})
            if participants_div:
                logger.info("=== EVENT PARTICIPANTS FOUND ===")
                logger.info(f"Participants HTML: {str(participants_div)[:1000]}...")
                
                # Ищем все ссылки
                all_links = participants_div.find_all('a')
                logger.info(f"Found {len(all_links)} links in participants")
                
                for i, link in enumerate(all_links):
                    logger.info(f"Link {i+1}: {link.get_text().strip()}")
                    logger.info(f"  Classes: {link.get('class', [])}")
                    logger.info(f"  Href: {link.get('href', 'no-href')}")
                
                # Ищем все div элементы
                all_divs = participants_div.find_all('div')
                logger.info(f"Found {len(all_divs)} divs in participants")
                
                for i, div in enumerate(all_divs[:10]):  # Показываем первые 10
                    text = div.get_text().strip()
                    if text:
                        logger.info(f"Div {i+1}: '{text}'")
                        logger.info(f"  Classes: {div.get('class', [])}")
                        logger.info(f"  Data-testid: {div.get('data-testid', 'no-testid')}")
                
                # Ищем элементы с названиями команд
                team_elements = participants_div.find_all(['a', 'div'], string=lambda text: text and len(text.strip()) > 3)
                logger.info(f"Found {len(team_elements)} potential team elements")
                
                for i, elem in enumerate(team_elements):
                    text = elem.get_text().strip()
                    if text and not text.isdigit() and len(text) > 3:
                        logger.info(f"Team element {i+1}: '{text}'")
                        logger.info(f"  Tag: {elem.name}")
                        logger.info(f"  Classes: {elem.get('class', [])}")
                        logger.info(f"  Data-testid: {elem.get('data-testid', 'no-testid')}")
            else:
                logger.error("No event-participants found")
            
            # Сохраняем HTML для детального анализа
            with open('data/historical_odds/debug_team_extraction.html', 'w', encoding='utf-8') as f:
                f.write(html)
            
            logger.info("HTML saved to debug_team_extraction.html")
            
        except Exception as e:
            logger.error(f"Error debugging team extraction: {e}")
    
    def close(self):
        """Закрыть WebDriver"""
        if self.driver:
            self.driver.quit()
            logger.info("WebDriver closed")

def main():
    """Основная функция"""
    print("🔍 TEAM EXTRACTION DEBUGGER")
    print("=" * 50)
    
    debugger = TeamExtractionDebugger()
    
    try:
        # Отлаживаем извлечение команд
        url = "https://www.oddsportal.com/basketball/usa/wnba-2024/results/"
        debugger.debug_team_extraction(url)
        
        print("\n✅ Debug completed!")
        print("Check debug_team_extraction.html for detailed HTML structure")
        
    except Exception as e:
        logger.error(f"Debug failed: {e}")
        return 1
    finally:
        debugger.close()
    
    return 0

if __name__ == "__main__":
    exit(main())


