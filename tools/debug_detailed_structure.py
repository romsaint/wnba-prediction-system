#!/usr/bin/env python3
"""
ДЕТАЛЬНАЯ ОТЛАДКА СТРУКТУРЫ
Точный анализ структуры команд на OddsPortal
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

class DetailedStructureDebugger:
    """Детальный отладчик структуры"""
    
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
    
    def debug_detailed_structure(self, url: str):
        """Детальная отладка структуры"""
        try:
            logger.info(f"Debugging detailed structure from: {url}")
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
            logger.info("=== DETAILED ANALYSIS OF FIRST GAME ===")
            
            # Ищем event-participants
            participants_div = first_game.find('div', {'data-testid': 'event-participants'})
            if participants_div:
                logger.info("=== EVENT PARTICIPANTS ANALYSIS ===")
                
                # Анализируем все элементы с текстом
                all_elements = participants_div.find_all(['div', 'a', 'p', 'span'])
                logger.info(f"Found {len(all_elements)} elements with potential text")
                
                for i, elem in enumerate(all_elements):
                    text = elem.get_text().strip()
                    if text and len(text) > 1:
                        logger.info(f"Element {i+1}: '{text}'")
                        logger.info(f"  Tag: {elem.name}")
                        logger.info(f"  Classes: {elem.get('class', [])}")
                        logger.info(f"  Data-testid: {elem.get('data-testid', 'no-testid')}")
                        logger.info(f"  Parent classes: {elem.parent.get('class', []) if elem.parent else 'no-parent'}")
                        logger.info("  ---")
                
                # Ищем элементы с конкретными классами
                logger.info("=== SEARCHING FOR SPECIFIC CLASSES ===")
                
                # Ищем элементы с 'font-bold'
                font_bold_elements = participants_div.find_all(class_=lambda x: x and 'font-bold' in x)
                logger.info(f"Found {len(font_bold_elements)} elements with 'font-bold' class")
                for i, elem in enumerate(font_bold_elements):
                    text = elem.get_text().strip()
                    logger.info(f"Font-bold element {i+1}: '{text}'")
                    logger.info(f"  Classes: {elem.get('class', [])}")
                
                # Ищем элементы с 'whitespace-nowrap'
                whitespace_elements = participants_div.find_all(class_=lambda x: x and 'whitespace-nowrap' in x)
                logger.info(f"Found {len(whitespace_elements)} elements with 'whitespace-nowrap' class")
                for i, elem in enumerate(whitespace_elements):
                    text = elem.get_text().strip()
                    logger.info(f"Whitespace-nowrap element {i+1}: '{text}'")
                    logger.info(f"  Classes: {elem.get('class', [])}")
                
                # Ищем элементы с 'participant-name'
                participant_elements = participants_div.find_all(class_=lambda x: x and 'participant-name' in x)
                logger.info(f"Found {len(participant_elements)} elements with 'participant-name' class")
                for i, elem in enumerate(participant_elements):
                    text = elem.get_text().strip()
                    logger.info(f"Participant-name element {i+1}: '{text}'")
                    logger.info(f"  Classes: {elem.get('class', [])}")
                
                # Ищем все p элементы
                p_elements = participants_div.find_all('p')
                logger.info(f"Found {len(p_elements)} p elements")
                for i, elem in enumerate(p_elements):
                    text = elem.get_text().strip()
                    logger.info(f"P element {i+1}: '{text}'")
                    logger.info(f"  Classes: {elem.get('class', [])}")
                
            else:
                logger.error("No event-participants found")
            
            # Сохраняем HTML для детального анализа
            with open('data/historical_odds/debug_detailed_structure.html', 'w', encoding='utf-8') as f:
                f.write(html)
            
            logger.info("HTML saved to debug_detailed_structure.html")
            
        except Exception as e:
            logger.error(f"Error debugging detailed structure: {e}")
    
    def close(self):
        """Закрыть WebDriver"""
        if self.driver:
            self.driver.quit()
            logger.info("WebDriver closed")

def main():
    """Основная функция"""
    print("🔍 DETAILED STRUCTURE DEBUGGER")
    print("=" * 50)
    
    debugger = DetailedStructureDebugger()
    
    try:
        # Отлаживаем детальную структуру
        url = "https://www.oddsportal.com/basketball/usa/wnba-2024/results/"
        debugger.debug_detailed_structure(url)
        
        print("\n✅ Detailed debug completed!")
        print("Check debug_detailed_structure.html for detailed HTML structure")
        
    except Exception as e:
        logger.error(f"Debug failed: {e}")
        return 1
    finally:
        debugger.close()
    
    return 0

if __name__ == "__main__":
    exit(main())


