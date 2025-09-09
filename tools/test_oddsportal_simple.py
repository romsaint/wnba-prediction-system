#!/usr/bin/env python3
"""
ПРОСТОЙ ТЕСТ ПАРСЕРА ODDS PORTAL
Проверяем, что именно мы получаем с сайта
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

def test_oddsportal_simple():
    """Простой тест парсера"""
    print("🔍 Simple OddsPortal Test")
    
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
        
        # Тестируем URL
        url = "https://www.oddsportal.com/basketball/usa/wnba-2024/results/"
        print(f"📄 Loading: {url}")
        
        driver.get(url)
        time.sleep(5)  # Даем больше времени на загрузку
        
        # Получаем HTML
        html = driver.page_source
        soup = BeautifulSoup(html, 'html.parser')
        
        # Сохраняем HTML для анализа
        debug_dir = Path("data/historical_odds")
        debug_dir.mkdir(parents=True, exist_ok=True)
        
        debug_file = debug_dir / "debug_simple_test.html"
        with open(debug_file, 'w', encoding='utf-8') as f:
            f.write(html)
        
        print(f"✅ HTML saved to: {debug_file}")
        
        # Анализируем структуру
        print("🔍 Analyzing page structure...")
        
        # Ищем элементы с data-testid
        testid_elements = soup.find_all(attrs={'data-testid': True})
        print(f"   Found {len(testid_elements)} elements with data-testid")
        
        # Группируем по testid
        testid_groups = {}
        for elem in testid_elements:
            testid = elem.get('data-testid')
            if testid not in testid_groups:
                testid_groups[testid] = 0
            testid_groups[testid] += 1
        
        print("   data-testid elements:")
        for testid, count in sorted(testid_groups.items()):
            print(f"     {testid}: {count}")
        
        # Ищем конкретные элементы
        game_rows = soup.find_all('div', {'data-testid': 'game-row'})
        print(f"   Found {len(game_rows)} game-row elements")
        
        date_headers = soup.find_all('div', {'data-testid': 'date-header'})
        print(f"   Found {len(date_headers)} date-header elements")
        
        participants = soup.find_all('div', {'data-testid': 'event-participants'})
        print(f"   Found {len(participants)} event-participants elements")
        
        # Ищем текст с названиями команд
        team_texts = []
        for elem in soup.find_all(text=True):
            text = elem.strip()
            if any(team in text for team in ['Aces', 'Liberty', 'Sun', 'Lynx', 'Storm', 'Mercury', 'Sky', 'Dream', 'Wings', 'Sparks', 'Fever', 'Mystics', 'Valkyries']):
                team_texts.append(text)
        
        print(f"   Found {len(team_texts)} team-related texts")
        if team_texts:
            print("   Sample team texts:")
            for text in team_texts[:10]:
                print(f"     {text}")
        
        # Ищем коэффициенты
        odds_texts = []
        for elem in soup.find_all(text=True):
            text = elem.strip()
            try:
                if '.' in text and len(text) <= 5:
                    float(text)
                    odds_texts.append(text)
            except ValueError:
                pass
        
        print(f"   Found {len(odds_texts)} potential odds values")
        if odds_texts:
            print("   Sample odds:")
            for odds in odds_texts[:10]:
                print(f"     {odds}")
        
        print(f"✅ Analysis completed!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        if driver:
            driver.quit()

if __name__ == "__main__":
    test_oddsportal_simple()
