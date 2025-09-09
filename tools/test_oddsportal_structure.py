#!/usr/bin/env python3
"""
ТЕСТ СТРУКТУРЫ ODDS PORTAL
Проверяем структуру страницы для правильного парсинга
"""

import sys
import os
import time
from pathlib import Path

# Selenium imports
try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import TimeoutException
except ImportError:
    print("❌ Selenium not installed. Run: pip install selenium")
    sys.exit(1)

# BeautifulSoup for parsing
try:
    from bs4 import BeautifulSoup
except ImportError:
    print("❌ BeautifulSoup not installed. Run: pip install beautifulsoup4")
    sys.exit(1)

def test_oddsportal_structure():
    """Тестировать структуру OddsPortal"""
    print("🔍 Testing OddsPortal structure...")
    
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
        
        # Тестируем разные URL
        test_urls = [
            "https://www.oddsportal.com/basketball/usa/wnba-2024/results/",
            "https://www.oddsportal.com/basketball/usa/wnba-2024/results/#/page/1/",
            "https://www.oddsportal.com/basketball/usa/wnba-2023/results/",
            "https://www.oddsportal.com/basketball/usa/wnba/results/"
        ]
        
        for url in test_urls:
            print(f"\n📄 Testing URL: {url}")
            
            try:
                driver.get(url)
                time.sleep(3)
                
                # Получаем HTML
                html = driver.page_source
                soup = BeautifulSoup(html, 'html.parser')
                
                # Сохраняем HTML для анализа
                debug_dir = Path("data/historical_odds")
                debug_dir.mkdir(parents=True, exist_ok=True)
                
                filename = f"debug_{url.split('/')[-2] if url.split('/')[-2] else 'main'}.html"
                debug_file = debug_dir / filename
                
                with open(debug_file, 'w', encoding='utf-8') as f:
                    f.write(html)
                
                print(f"✅ HTML saved to: {debug_file}")
                
                # Анализируем структуру
                print("🔍 Analyzing page structure...")
                
                # Ищем все таблицы
                tables = soup.find_all('table')
                print(f"   Found {len(tables)} tables")
                
                for i, table in enumerate(tables):
                    classes = table.get('class', [])
                    table_id = table.get('id', '')
                    print(f"   Table {i+1}: class={classes}, id='{table_id}'")
                
                # Ищем div с результатами
                results_divs = soup.find_all('div', class_=lambda x: x and 'result' in x.lower())
                print(f"   Found {len(results_divs)} result divs")
                
                # Ищем элементы с данными игр
                game_elements = soup.find_all(['a', 'span', 'div'], string=lambda x: x and ' - ' in x)
                print(f"   Found {len(game_elements)} potential game elements")
                
                if game_elements:
                    print("   Sample game elements:")
                    for elem in game_elements[:3]:
                        print(f"     {elem.name}: {elem.get_text(strip=True)[:50]}...")
                
                # Ищем коэффициенты
                odds_elements = soup.find_all(['span', 'div'], class_=lambda x: x and 'odd' in x.lower())
                print(f"   Found {len(odds_elements)} potential odds elements")
                
                if odds_elements:
                    print("   Sample odds elements:")
                    for elem in odds_elements[:3]:
                        print(f"     {elem.name}: {elem.get_text(strip=True)}")
                
                # Проверяем заголовок страницы
                title = soup.find('title')
                if title:
                    print(f"   Page title: {title.get_text(strip=True)}")
                
                # Проверяем наличие ошибок
                error_elements = soup.find_all(string=lambda x: x and 'error' in x.lower())
                if error_elements:
                    print(f"   Found {len(error_elements)} error messages")
                
                print(f"✅ Analysis completed for {url}")
                
            except Exception as e:
                print(f"❌ Error testing {url}: {e}")
                continue
        
        print("\n🎯 Structure analysis completed!")
        print("📁 Check data/historical_odds/ for debug HTML files")
        
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        if driver:
            driver.quit()

if __name__ == "__main__":
    test_oddsportal_structure()
