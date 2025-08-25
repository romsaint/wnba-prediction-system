#!/usr/bin/env python3
"""
Получение реальных прогнозов WNBA на следующие 6 дней
"""

import sys
import logging
from pathlib import Path
from datetime import datetime, timedelta
import pandas as pd

# Добавляем src в путь
sys.path.append(str(Path(__file__).parent / "src"))

from espn_manager import ESPNManager
from features import WNBAFeatureEngineer
from predict import WNBAPredictor
from totals_predictor import TotalsPredictor

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def get_wnba_predictions():
    """Получение прогнозов WNBA на следующие 6 дней"""
    
    print("🏀 Получение реальных прогнозов WNBA на следующие 6 дней")
    print("=" * 60)
    
    try:
        # 1. Получаем расписание матчей
        print("\n1. Получение расписания WNBA...")
        espn_manager = ESPNManager()
        schedule = espn_manager.get_7_day_schedule()
        
        if schedule.empty:
            print("❌ Не удалось получить расписание матчей")
            return
        
        print(f"✅ Получено {len(schedule)} матчей")
        
        # Фильтруем только будущие матчи (исключаем сегодняшние)
        today = datetime.now().date()
        future_games = schedule[pd.to_datetime(schedule['date']).dt.date > today].copy()
        
        if future_games.empty:
            print("❌ Нет будущих матчей для прогнозирования")
            return
        
        print(f"📅 Будущих матчей: {len(future_games)}")
        print("\nРасписание будущих матчей:")
        for _, game in future_games.iterrows():
            print(f"  {game['date']} {game['time']}: {game['home_team']} vs {game['away_team']}")
        
        # 2. Создаем признаки для матчей
        print("\n2. Создание признаков для матчей...")
        feature_engineer = WNBAFeatureEngineer()
        
        # Получаем признаки для каждого матча
        all_features = []
        for _, game in future_games.iterrows():
            try:
                features = feature_engineer.create_features_for_match(
                    home_team=game['home_team'],
                    away_team=game['away_team'],
                    game_date=pd.to_datetime(game['date'])
                )
                features['game_id'] = f"{game['home_team']}_{game['away_team']}_{game['date']}"
                features['home_team'] = game['home_team']
                features['away_team'] = game['away_team']
                features['game_date'] = game['date']
                features['game_time'] = game['time']
                all_features.append(features)
                
            except Exception as e:
                logger.error(f"Ошибка создания признаков для {game['home_team']} vs {game['away_team']}: {e}")
                continue
        
        if not all_features:
            print("❌ Не удалось создать признаки для матчей")
            return
        
        features_df = pd.DataFrame(all_features)
        print(f"✅ Создано признаков для {len(features_df)} матчей")
        
        # 3. Загружаем модели и делаем прогнозы
        print("\n3. Загрузка моделей и прогнозирование...")
        predictor = WNBAPredictor()
        totals_predictor = TotalsPredictor()
        
        # Прогнозы на победу
        winner_predictions = predictor.predict_games(features_df)
        
        # Прогнозы на тотал
        totals_predictions = totals_predictor.predict_games(features_df)
        
        # 4. Объединяем результаты
        print("\n4. Объединение результатов...")
        
        # Создаем финальный датафрейм с прогнозами
        results = []
        for _, game in future_games.iterrows():
            game_id = f"{game['home_team']}_{game['away_team']}_{game['date']}"
            
            # Находим соответствующие признаки и прогнозы
            game_features = features_df[features_df['game_id'] == game_id]
            if game_features.empty:
                continue
                
            game_winner_pred = winner_predictions[winner_predictions.index == game_features.index[0]]
            game_totals_pred = totals_predictions[totals_predictions.index == game_features.index[0]]
            
            if not game_winner_pred.empty and not game_totals_pred.empty:
                # Получаем прогнозы
                home_win_prob = game_winner_pred.iloc[0].get('ensemble_prob', 0.5)
                away_win_prob = 1 - home_win_prob
                
                # Определяем победителя
                predicted_winner = game['home_team'] if home_win_prob > 0.5 else game['away_team']
                winner_probability = max(home_win_prob, away_win_prob)
                
                # Прогноз тотала
                predicted_total = game_totals_pred.iloc[0].get('predicted_total', 161.5)
                over_probability = game_totals_pred.iloc[0].get('over_probability', 0.5)
                under_probability = 1 - over_probability
                
                # Определяем прогноз по тоталу
                if over_probability > 0.5:
                    totals_prediction = "Over"
                    totals_confidence = over_probability
                else:
                    totals_prediction = "Under"
                    totals_confidence = under_probability
                
                result = {
                    'Дата': game['date'],
                    'Время': game['time'],
                    'Домашняя команда': game['home_team'],
                    'Выездная команда': game['away_team'],
                    'Прогноз победителя': predicted_winner,
                    'Вероятность победы': f"{winner_probability:.1%}",
                    'Вероятность домашней': f"{home_win_prob:.1%}",
                    'Вероятность выездной': f"{away_win_prob:.1%}",
                    'Прогноз тотала': totals_prediction,
                    'Ожидаемый тотал': f"{predicted_total:.1f}",
                    'Вероятность Over': f"{over_probability:.1%}",
                    'Вероятность Under': f"{under_probability:.1%}",
                    'Уверенность тотала': f"{totals_confidence:.1%}"
                }
                results.append(result)
        
        if not results:
            print("❌ Не удалось получить прогнозы")
            return
        
        # 5. Выводим результаты
        print(f"\n🎯 РЕАЛЬНЫЕ ПРОГНОЗЫ WNBA на следующие {len(results)} дней:")
        print("=" * 80)
        
        results_df = pd.DataFrame(results)
        
        for _, result in results_df.iterrows():
            print(f"\n📅 {result['Дата']} {result['Время']}")
            print(f"🏠 {result['Домашняя команда']} vs 🚌 {result['Выездная команда']}")
            print(f"👑 Победитель: {result['Прогноз победителя']} (Вероятность: {result['Вероятность победы']})")
            print(f"📊 Тотал: {result['Прогноз тотала']} {result['Ожидаемый тотал']} (Уверенность: {result['Уверенность тотала']})")
            print(f"   Вероятности: Over {result['Вероятность Over']} | Under {result['Вероятность Under']}")
            print("-" * 60)
        
        # 6. Сохраняем результаты
        print("\n6. Сохранение результатов...")
        
        # Сохраняем в CSV
        csv_filename = f"wnba_predictions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        results_df.to_csv(csv_filename, index=False, encoding='utf-8-sig')
        print(f"✅ Результаты сохранены в {csv_filename}")
        
        # Сохраняем в JSON
        json_filename = f"wnba_predictions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        results_dict = {
            "generated_at": datetime.now().isoformat(),
            "total_games": len(results),
            "predictions": results
        }
        
        import json
        with open(json_filename, 'w', encoding='utf-8') as f:
            json.dump(results_dict, f, indent=2, ensure_ascii=False)
        print(f"✅ Результаты сохранены в {json_filename}")
        
        # 7. Статистика
        print("\n📊 Статистика прогнозов:")
        
        # По победителям
        home_wins = len([r for r in results if r['Прогноз победителя'] == r['Домашняя команда']])
        away_wins = len([r for r in results if r['Прогноз победителя'] == r['Выездная команда']])
        print(f"   🏠 Домашние победы: {home_wins} ({home_wins/len(results)*100:.1f}%)")
        print(f"   🚌 Выездные победы: {away_wins} ({away_wins/len(results)*100:.1f}%)")
        
        # По тоталу
        over_predictions = len([r for r in results if r['Прогноз тотала'] == 'Over'])
        under_predictions = len([r for r in results if r['Прогноз тотала'] == 'Under'])
        print(f"   📈 Over: {over_predictions} ({over_predictions/len(results)*100:.1f}%)")
        print(f"   📉 Under: {under_predictions} ({under_predictions/len(results)*100:.1f}%)")
        
        print(f"\n🎉 Прогнозы WNBA успешно получены для {len(results)} матчей!")
        
    except Exception as e:
        logger.error(f"Ошибка получения прогнозов: {e}")
        print(f"❌ Ошибка: {e}")
        return False
    
    return True

if __name__ == "__main__":
    success = get_wnba_predictions()
    sys.exit(0 if success else 1)
