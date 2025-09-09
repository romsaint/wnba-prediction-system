#!/usr/bin/env python3
"""
ОТЛАДКА ИЗВЛЕЧЕНИЯ ДАННЫХ
Показываем, что именно происходит при извлечении данных
"""

import sys
import time
from pathlib import Path

# Selenium imports
try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
except ImportError:
    print("❌ Selenium not installed. Run: pip install selenium")
    sys.exit(1)

# BeautifulSoup for parsing
try:
    from bs4 import BeautifulSoup
except ImportError:
    print("❌ BeautifulSoup not installed. Run: pip install beautifulsoup4")
    sys.exit(1)

def debug_extraction():
    """Отладка извлечения данных"""
    print("🔍 Debug Extraction")
    
    # Настройка WebDriver
    options = Options()
    options.add_argument('--headless')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-gpu')
    options.add_argument('--window-size=1920,1080')
    options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
    
    driver = None
    try:
        driver = webdriver.Chrome(options=options)
        driver.implicitly_wait(10)
        
        # Загружаем страницу
        url = "https://www.oddsportal.com/basketball/usa/wnba-2024/results/"
        print(f"📄 Loading: {url}")
        
        driver.get(url)
        time.sleep(5)
        
        # Ждем загрузки
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "[data-testid='game-row']"))
        )
        
        # Парсим страницу
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        
        # Ищем все строки с играми
        game_rows = soup.find_all('div', {'data-testid': 'game-row'})
        print(f"Found {len(game_rows)} game rows")
        
        # Анализируем первые 3 строки
        for i, row in enumerate(game_rows[:3]):
            print(f"\n--- Game Row {i+1} ---")
            
            # Проверяем, является ли строка заголовком даты
            date_header = row.find('div', {'data-testid': 'date-header'})
            if date_header:
                date_text = date_header.get_text(strip=True)
                print(f"Date header: {date_text}")
                continue
            
            # Ищем участников игры
            participants = row.find('div', {'data-testid': 'event-participants'})
            if participants:
                print("✅ Found event-participants")
                
                # Извлекаем команды из title атрибутов
                team_links = participants.find_all('a')
                print(f"Found {len(team_links)} team links")
                
                for j, link in enumerate(team_links):
                    title = link.get('title', '')
                    text = link.get_text(strip=True)
                    print(f"  Team {j+1}: title='{title}', text='{text}'")
                
                if len(team_links) >= 2:
                    away_team = team_links[0].get('title', '')
                    home_team = team_links[1].get('title', '')
                    print(f"  Away: {away_team}")
                    print(f"  Home: {home_team}")
                    
                    # Извлекаем счет
                    all_text = participants.get_text()
                    print(f"  Participants text: {all_text}")
                    
                    import re
                    numbers = re.findall(r'\b(\d+)\b', all_text)
                    print(f"  Numbers found: {numbers}")
                    
                    if len(numbers) >= 2:
                        away_score = int(numbers[-2])
                        home_score = int(numbers[-1])
                        print(f"  Scores: Away={away_score}, Home={home_score}")
                
            else:
                print("❌ No event-participants found")
            
            # Ищем коэффициенты
            odds_containers = row.find_all('div', {'data-testid': lambda x: x and 'odd-container' in x})
            print(f"Found {len(odds_containers)} odds containers")
            
            for j, container in enumerate(odds_containers):
                odds_text_elem = container.find('p')
                if odds_text_elem:
                    odds_text = odds_text_elem.get_text(strip=True)
                    print(f"  Odds {j+1}: {odds_text}")
            
            # Ищем количество букмекеров
            bookies_elem = row.find('div', {'data-testid': 'bookies-amount-item'})
            if bookies_elem:
                bookies_text = bookies_elem.get_text(strip=True)
                print(f"Bookies count: {bookies_text}")
            
            # Ищем время игры
            time_elem = row.find('div', {'data-testid': 'time-item'})
            if time_elem:
                time_text = time_elem.get_text(strip=True)
                print(f"Game time: {time_text}")
        
        print(f"\n✅ Debug completed!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        if driver:
            driver.quit()

if __name__ == "__main__":
    debug_extraction()
