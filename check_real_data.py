#!/usr/bin/env python3
import pandas as pd

# Читаем реальные данные
df = pd.read_parquet('data/parquet/matches/wnba_real_matches.parquet')

print('Shape:', df.shape)
print('Columns:', list(df.columns))
print('\nSample data:')
print(df[['date', 'home_team_name', 'away_team_name', 'home_points', 'away_points', 'game_id']].head(3))

print('\nDate range:')
print(f'Min: {df["date"].min()}')
print(f'Max: {df["date"].max()}')

print('\nSeasons:')
print(df['season'].value_counts().sort_index())

print('\nSample game IDs:')
print(df['game_id'].head(5).tolist())

print('\nTeams:')
teams = sorted(df['home_team_name'].unique())
for team in teams:
    print(f'  - {team}')
