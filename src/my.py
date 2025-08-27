import requests
import os
from dotenv import load_dotenv
load_dotenv(override=True)  # Подгружает переменные из .env Override=True

API_KEY = os.getenv('THEODDS_API_KEY')
BASE_URL = "https://api.the-odds-api.com/v4"
print(API_KEY)
# # 1. Список видов спорта
# resp_sports = requests.get(f"{BASE_URL}/sports", params={"apiKey": API_KEY})
# print("Sports:", resp_sports.json())

# 2. Коэффициенты WNBA
# resp_odds = requests.get(f"{BASE_URL}/sports/basketball_wnba/odds?apiKey={API_KEY}&regions=us&markets=h2h")
# print("\nOdds:", resp_odds.json())

# 3. События WNBA
# resp_events = requests.get(f"{BASE_URL}/sports/basketball_wnba/events", 
#                            params={"apiKey": API_KEY})
# print("\nEvents:", resp_events.json())
