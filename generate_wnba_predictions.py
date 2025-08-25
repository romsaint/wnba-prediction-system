#!/usr/bin/env python3
"""
Генерация WNBA прогнозов на основе исторических данных
"""

import os
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict

@dataclass
class WNBAPrediction:
    timestamp: str
    date: str
    home_team: str
    away_team: str
    predicted_winner: str
    winner_probability: float
    over_under_161_5: str
    over_probability: float
    under_probability: float
    expected_total: float
    bookmaker_odds: dict
    game_id: str
    confidence_level: str

def load_historical_data():
    """Загрузка исторических данных"""
    print("📊 Загрузка исторических данных...")
    
    all_data = []
    
    # Загружаем 2024.txt
    if os.path.exists('2024.txt'):
        data_2024 = pd.read_csv('2024.txt')
        data_2024['season'] = '2024'
        all_data.append(data_2024)
        print(f"✅ 2024.txt: {len(data_2024)} матчей")
    
    # Загружаем 2025.txt
    if os.path.exists('2025.txt'):
        data_2025 = pd.read_csv('2025.txt')
        data_2025['season'] = '2025'
        all_data.append(data_2025)
        print(f"✅ 2025.txt: {len(data_2025)} матчей")
    
    if not all_data:
        raise ValueError("Не найдены файлы с данными")
    
    # Объединяем данные
    combined_data = pd.concat(all_data, ignore_index=True)
    
    # Обрабатываем данные
    combined_data = combined_data.rename(columns={
        'PTS': 'away_points',
        'PTS.1': 'home_points',
        'Visitor/Neutral': 'away_team',
        'Home/Neutral': 'home_team'
    })
    
    # Конвертируем очки
    combined_data['away_points'] = pd.to_numeric(combined_data['away_points'], errors='coerce')
    combined_data['home_points'] = pd.to_numeric(combined_data['home_points'], errors='coerce')
    
    # Убираем строки с невалидными данными
    combined_data = combined_data.dropna(subset=['away_points', 'home_points'])
    
    # Добавляем вычисляемые поля
    combined_data['total_points'] = combined_data['away_points'] + combined_data['home_points']
    combined_data['point_differential'] = combined_data['home_points'] - combined_data['away_points']
    combined_data['winner'] = np.where(combined_data['point_differential'] > 0, 'home', 'away')
    combined_data['over_161_5'] = combined_data['total_points'] > 161.5
    
    print(f"✅ Всего загружено: {len(combined_data)} матчей")
    return combined_data

def calculate_team_stats(data):
    """Вычисление статистики команд"""
    print("⚙️ Вычисление статистики команд...")
    
    team_stats = {}
    all_teams = set(data['home_team'].unique()) | set(data['away_team'].unique())
    
    for team in all_teams:
        # Матчи команды
        home_games = data[data['home_team'] == team]
        away_games = data[data['away_team'] == team]
        
        # Объединяем все матчи
        team_games = pd.concat([
            home_games[['home_points', 'away_points', 'total_points']].rename(columns={
                'home_points': 'team_points', 'away_points': 'opponent_points'
            }),
            away_games[['home_points', 'away_points', 'total_points']].rename(columns={
                'away_points': 'team_points', 'home_points': 'opponent_points'
            })
        ])
        
        if len(team_games) == 0:
            continue
        
        # Базовая статистика
        team_stats[team] = {
            'total_games': len(team_games),
            'avg_points_scored': team_games['team_points'].mean(),
            'avg_points_allowed': team_games['opponent_points'].mean(),
            'avg_total_points': team_games['total_points'].mean(),
            'std_points': team_games['team_points'].std(),
            'std_total': team_games['total_points'].std()
        }
        
        # W/L статистика
        home_wins = (home_games['point_differential'] > 0).sum()
        away_wins = (away_games['point_differential'] < 0).sum()
        total_wins = home_wins + away_wins
        
        team_stats[team]['wins'] = total_wins
        team_stats[team]['losses'] = len(team_games) - total_wins
        team_stats[team]['win_rate'] = total_wins / len(team_games)
        
        # Домашние/выездные
        if len(home_games) > 0:
            team_stats[team]['home_avg_points'] = home_games['home_points'].mean()
            team_stats[team]['home_win_rate'] = home_wins / len(home_games)
        else:
            team_stats[team]['home_avg_points'] = team_stats[team]['avg_points_scored']
            team_stats[team]['home_win_rate'] = 0.5
            
        if len(away_games) > 0:
            team_stats[team]['away_avg_points'] = away_games['away_points'].mean()
            team_stats[team]['away_win_rate'] = away_wins / len(away_games)
        else:
            team_stats[team]['away_avg_points'] = team_stats[team]['avg_points_scored']
            team_stats[team]['away_win_rate'] = 0.5
    
    print(f"✅ Статистика вычислена для {len(team_stats)} команд")
    return team_stats

def create_match_features(home_team, away_team, team_stats):
    """Создание признаков для матча"""
    features = {}
    
    # Базовая статистика команд
    for team in [home_team, away_team]:
        if team in team_stats:
            stats = team_stats[team]
            features[f'{team}_avg_points'] = stats.get('avg_points_scored', 80.0)
            features[f'{team}_avg_allowed'] = stats.get('avg_points_allowed', 80.0)
            features[f'{team}_win_rate'] = stats.get('win_rate', 0.5)
            features[f'{team}_total_games'] = stats.get('total_games', 0)
            
            if team == home_team:
                features[f'{team}_home_avg_points'] = stats.get('home_avg_points', stats.get('avg_points_scored', 80.0))
                features[f'{team}_home_win_rate'] = stats.get('home_win_rate', 0.5)
            else:
                features[f'{team}_away_avg_points'] = stats.get('away_avg_points', stats.get('avg_points_scored', 80.0))
                features[f'{team}_away_win_rate'] = stats.get('away_win_rate', 0.5)
        else:
            # Значения по умолчанию для новых команд
            features.update({
                f'{team}_avg_points': 80.0,
                f'{team}_avg_allowed': 80.0,
                f'{team}_win_rate': 0.5,
                f'{team}_total_games': 0
            })
    
    # Различия между командами
    features['points_diff'] = features.get(f'{home_team}_avg_points', 0) - features.get(f'{away_team}_avg_points', 0)
    features['defense_diff'] = features.get(f'{away_team}_avg_allowed', 0) - features.get(f'{home_team}_avg_allowed', 0)
    features['win_rate_diff'] = features.get(f'{home_team}_win_rate', 0) - features.get(f'{away_team}_win_rate', 0)
    
    # Ожидаемый тотал
    features['expected_total'] = features.get(f'{home_team}_avg_points', 0) + features.get(f'{away_team}_avg_points', 0)
    
    # Уверенность в прогнозе
    total_games = features.get(f'{home_team}_total_games', 0) + features.get(f'{away_team}_total_games', 0)
    features['confidence'] = min(1.0, total_games / 20)
    
    return features

def predict_winner(features, home_team, away_team):
    """Прогнозирование победителя"""
    home_win_rate = features.get(f'{home_team}_win_rate', 0.5)
    away_win_rate = features.get(f'{away_team}_win_rate', 0.5)
    
    # Домашнее преимущество
    home_advantage = 0.05
    
    # Вычисляем вероятности
    home_prob = (home_win_rate + home_advantage) / (home_win_rate + away_win_rate + home_advantage)
    away_prob = 1 - home_prob
    
    # Определяем победителя
    winner = home_team if home_prob > away_prob else away_team
    
    return winner, home_prob, away_prob

def predict_totals(features):
    """Прогнозирование Over/Under"""
    expected_total = features.get('expected_total', 161.5)
    
    # Вероятность Over/Under на основе ожидаемого тотала
    over_prob = 1 / (1 + np.exp(-(expected_total - 161.5) / 8))
    under_prob = 1 - over_prob
    
    # Определяем прогноз
    prediction = 'Over' if over_prob > under_prob else 'Under'
    
    return prediction, over_prob, under_prob, expected_total

def generate_demo_odds():
    """Генерация демо коэффициентов"""
    return {
        'home_moneyline': round(1.5 + np.random.random() * 1.0, 2),
        'away_moneyline': round(1.5 + np.random.random() * 1.0, 2),
        'over_161_5': round(1.8 + np.random.random() * 0.4, 2),
        'under_161_5': round(1.8 + np.random.random() * 0.4, 2),
        'spread': round(-5 + np.random.random() * 10, 1),
        'spread_odds': round(1.8 + np.random.random() * 0.4, 2)
    }

def determine_confidence_level(confidence_score):
    """Определение уровня уверенности"""
    if confidence_score >= 0.8:
        return 'High'
    elif confidence_score >= 0.6:
        return 'Medium'
    else:
        return 'Low'

def generate_predictions_for_next_week():
    """Генерация прогнозов на следующую неделю"""
    print("🚀 Генерация прогнозов на следующую неделю...")
    
    # Загружаем данные
    data = load_historical_data()
    
    # Вычисляем статистику команд
    team_stats = calculate_team_stats(data)
    
    # Получаем список всех команд
    all_teams = list(team_stats.keys())
    
    # Генерируем прогнозы на следующие 7 дней
    predictions = []
    today = datetime.now()
    
    for day in range(7):
        game_date = today + timedelta(days=day)
        date_str = game_date.strftime('%Y-%m-%d')
        
        # Генерируем 2-3 матча в день
        num_games = np.random.randint(2, 4)
        
        for game in range(num_games):
            # Выбираем случайные команды
            home_team = np.random.choice(all_teams)
            away_team = np.random.choice([t for t in all_teams if t != home_team])
            
            # Создаем признаки
            features = create_match_features(home_team, away_team, team_stats)
            
            # Прогнозируем победителя
            winner, home_prob, away_prob = predict_winner(features, home_team, away_team)
            
            # Прогнозируем тоталы
            totals_pred, over_prob, under_prob, expected_total = predict_totals(features)
            
            # Генерируем коэффициенты
            odds = generate_demo_odds()
            
            # Определяем уверенность
            confidence = determine_confidence_level(features['confidence'])
            
            # Создаем прогноз
            prediction = WNBAPrediction(
                timestamp=datetime.now().isoformat(),
                date=date_str,
                home_team=home_team,
                away_team=away_team,
                predicted_winner=winner,
                winner_probability=max(home_prob, away_prob),
                over_under_161_5=totals_pred,
                over_probability=over_prob,
                under_probability=under_prob,
                expected_total=expected_total,
                bookmaker_odds=odds,
                game_id=f"demo_{day}_{game}",
                confidence_level=confidence
            )
            
            predictions.append(prediction)
    
    print(f"✅ Создано {len(predictions)} прогнозов")
    return predictions

def save_predictions(predictions):
    """Сохранение прогнозов"""
    print("💾 Сохранение прогнозов...")
    
    # Создаем директорию если нужно
    os.makedirs('data', exist_ok=True)
    
    # Читаем существующие данные
    predictions_file = 'data/wnba_predictions_v2.json'
    
    if os.path.exists(predictions_file):
        with open(predictions_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
    else:
        data = {
            'system_info': {
                'name': 'WNBA Prediction System V2',
                'version': '2.0.0',
                'created_at': datetime.now().isoformat()
            },
            'predictions': []
        }
    
    # Добавляем новые прогнозы
    for prediction in predictions:
        data['predictions'].append(asdict(prediction))
    
    # Обновляем метаданные
    data['last_updated'] = datetime.now().isoformat()
    data['total_predictions'] = len(data['predictions'])
    
    # Сохраняем
    with open(predictions_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    print(f"✅ Прогнозы сохранены в {predictions_file}")
    print(f"📊 Всего прогнозов: {len(data['predictions'])}")

def main():
    """Основная функция"""
    print("🏀 WNBA Prediction System V2 - Генерация прогнозов")
    print("=" * 60)
    
    try:
        # Генерируем прогнозы
        predictions = generate_predictions_for_next_week()
        
        # Сохраняем результаты
        save_predictions(predictions)
        
        # Показываем примеры
        print("\n📋 Примеры прогнозов:")
        for i, pred in enumerate(predictions[:3]):
            print(f"\n{i+1}. {pred.away_team} @ {pred.home_team} ({pred.date})")
            print(f"   Победитель: {pred.predicted_winner} ({pred.winner_probability:.1%})")
            print(f"   Тотал: {pred.over_under_161_5} (Over: {pred.over_probability:.1%}, Under: {pred.under_probability:.1%})")
            print(f"   Ожидаемый тотал: {pred.expected_total:.1f}")
            print(f"   Уверенность: {pred.confidence_level}")
        
        print(f"\n🎉 Готово! Создано {len(predictions)} прогнозов на следующую неделю")
        
    except Exception as e:
        print(f"❌ Ошибка: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
