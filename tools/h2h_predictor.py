#!/usr/bin/env python3
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import numpy as np


@dataclass
class H2HStats:
    total_games: int
    home_wins: int
    away_wins: int
    avg_home_pts: float
    avg_away_pts: float
    avg_margin_home: float
    matches: pd.DataFrame


def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def load_clean_matches(path: Path) -> pd.DataFrame:
    df = pd.read_parquet(path)
    # Normalize date
    df['date'] = pd.to_datetime(df['date'], errors='coerce')
    # Normalize basic columns just in case
    for c in ['home_team', 'away_team', 'winner']:
        if c in df.columns:
            df[c] = df[c].astype(str).str.strip()
    # Scores
    if 'home_score' not in df.columns and 'home_pts' in df.columns:
        df = df.rename(columns={'home_pts': 'home_score'})
    if 'away_score' not in df.columns and 'away_pts' in df.columns:
        df = df.rename(columns={'away_pts': 'away_score'})
    return df.sort_values('date').reset_index(drop=True)


def compute_h2h(df: pd.DataFrame, home: str, away: str, as_of_date: pd.Timestamp, since: pd.Timestamp) -> H2HStats:
    mask_pair = (
        ((df['home_team'] == home) & (df['away_team'] == away)) |
        ((df['home_team'] == away) & (df['away_team'] == home))
    )
    h2h = df[mask_pair & (df['date'] < as_of_date) & (df['date'] >= since)].copy()
    total = len(h2h)
    if total == 0:
        return H2HStats(0, 0, 0, np.nan, np.nan, np.nan, h2h)
    # Outcomes from perspective of home team of the current match
    home_wins = ((h2h['home_team'] == home) & (h2h['home_score'] > h2h['away_score'])).sum() + \
                ((h2h['away_team'] == home) & (h2h['away_score'] > h2h['home_score'])).sum()
    away_wins = total - home_wins
    # Average points per team relative to current roles
    home_pts_series = pd.concat([
        h2h.loc[h2h['home_team'] == home, 'home_score'],
        h2h.loc[h2h['away_team'] == home, 'away_score']
    ], ignore_index=True)
    away_pts_series = pd.concat([
        h2h.loc[h2h['home_team'] == away, 'home_score'],
        h2h.loc[h2h['away_team'] == away, 'away_score']
    ], ignore_index=True)
    avg_home_pts = float(home_pts_series.mean()) if not home_pts_series.empty else np.nan
    avg_away_pts = float(away_pts_series.mean()) if not away_pts_series.empty else np.nan
    # Average margin for home (current) team
    margins = []
    for _, r in h2h.iterrows():
        if r['home_team'] == home:
            margins.append(float(r['home_score']) - float(r['away_score']))
        elif r['away_team'] == home:
            margins.append(float(r['away_score']) - float(r['home_score']))
    avg_margin_home = float(np.mean(margins)) if len(margins) else np.nan
    return H2HStats(total, int(home_wins), int(away_wins), avg_home_pts, avg_away_pts, avg_margin_home, h2h)


def compute_form_prob(df: pd.DataFrame, team: str, as_of_date: pd.Timestamp, lookback: int = 10) -> float:
    hist = df[((df['home_team'] == team) | (df['away_team'] == team)) & (df['date'] < as_of_date)].copy()
    hist = hist.tail(lookback)
    if hist.empty:
        return 0.5
    wins = 0
    for _, r in hist.iterrows():
        if r['home_team'] == team:
            wins += int(r['home_score'] > r['away_score'])
        else:
            wins += int(r['away_score'] > r['home_score'])
    return wins / max(len(hist), 1)


def blend_prob(p_h2h: float, p_form_home: float, h2h_n: int) -> Tuple[float, Dict[str, float]]:
    # H2H is the main factor: weight >= 0.25, adapt up to 0.7 if sample is strong
    if np.isnan(p_h2h):
        p_h2h = 0.5
    if np.isnan(p_form_home):
        p_form_home = 0.5
    w_h2h = 0.25
    if h2h_n >= 10:
        w_h2h = 0.5
    if h2h_n >= 20:
        w_h2h = 0.7
    w_form = 1.0 - w_h2h
    p_final = w_h2h * p_h2h + w_form * p_form_home
    return p_final, {"w_h2h": w_h2h, "w_form": w_form}


def predict_h2h_first(clean_df: pd.DataFrame, season_filter: Optional[int], since: pd.Timestamp, out_dir: Path) -> pd.DataFrame:
    ensure_dir(out_dir)
    rows: List[Dict] = []
    df = clean_df.copy()
    if season_filter is not None and 'season' in df.columns:
        df = df[df['season'] == season_filter]
    df = df.sort_values('date').reset_index(drop=True)

    # Preload player stats parquet if available (optional)
    player_stats_df: Optional[pd.DataFrame] = None
    try:
        cand_dirs = [Path('data') / 'parquet' / 'player_stats', Path('data') / 'parquet' / 'boxscores', Path('data') / 'parquet' / 'players']
        frames: List[pd.DataFrame] = []
        for d in cand_dirs:
            if d.exists():
                for fp in sorted(d.rglob('*.parquet')):
                    try:
                        frames.append(pd.read_parquet(fp))
                    except Exception:
                        continue
        if frames:
            player_stats_df = pd.concat(frames, ignore_index=True)
            # Normalize common columns if present
            for c in ['team', 'player', 'player_name', 'team_name']:
                if c in player_stats_df.columns:
                    player_stats_df[c] = player_stats_df[c].astype(str).str.strip()
            # Standardize date
            if 'date' in player_stats_df.columns:
                player_stats_df['date'] = pd.to_datetime(player_stats_df['date'], errors='coerce')
    except Exception:
        player_stats_df = None

    for idx, game in df.iterrows():
        date = pd.to_datetime(game['date'])
        home = str(game['home_team'])
        away = str(game['away_team'])
        # Compute H2H up to this match date
        h2h = compute_h2h(clean_df, home, away, date, since)
        p_h2h = 0.5 if h2h.total_games == 0 else h2h.home_wins / max(h2h.total_games, 1)
        # Simple form component
        p_form_home = compute_form_prob(clean_df, home, date, lookback=10)
        p_form_away = compute_form_prob(clean_df, away, date, lookback=10)
        # Normalize form to probability of home over away (symmetric adjustment)
        p_form = np.clip(0.5 + (p_form_home - p_form_away) * 0.5, 0.0, 1.0)
        p_final, weights = blend_prob(p_h2h, p_form, h2h.total_games)

        winner = None
        if {'home_score', 'away_score'}.issubset(game.index):
            if pd.notna(game['home_score']) and pd.notna(game['away_score']):
                winner = home if game['home_score'] > game['away_score'] else away

        rows.append({
            'date': date.date().isoformat(),
            'season': int(game['season']) if 'season' in game and pd.notna(game['season']) else None,
            'home_team': home,
            'away_team': away,
            'winner': winner,
            'h2h_total': h2h.total_games,
            'h2h_home_wins': h2h.home_wins,
            'h2h_away_wins': h2h.away_wins,
            'h2h_avg_home_pts': h2h.avg_home_pts,
            'h2h_avg_away_pts': h2h.avg_away_pts,
            'h2h_avg_margin_home': h2h.avg_margin_home,
            'p_h2h_home': p_h2h,
            'p_form_home_adj': float(p_form),
            'w_h2h': weights['w_h2h'],
            'w_form': weights['w_form'],
            'p_final_home': float(p_final),
        })

        # Create per-match folder and write markdown report
        rep_season_dir = out_dir / f"season={rows[-1]['season'] or 'NA'}"
        ensure_dir(rep_season_dir)
        safe_home = home.replace(' ', '_')
        safe_away = away.replace(' ', '_')
        match_folder = out_dir / 'matches' / f"{safe_home}_vs_{safe_away}_{rows[-1]['date']}"
        ensure_dir(match_folder)
        rep_path = rep_season_dir / f"{rows[-1]['date']}_{safe_home}_vs_{safe_away}.md"
        with rep_path.open('w', encoding='utf-8') as f:
            f.write(f"# {rows[-1]['date']}: {home} vs {away}\n\n")
            f.write("## H2H summary (since %s)\n" % since.date().isoformat())
            f.write(f"- total_games: {h2h.total_games}\n")
            f.write(f"- home_wins ({home}): {h2h.home_wins}\n")
            f.write(f"- away_wins ({away}): {h2h.away_wins}\n")
            f.write(f"- avg_home_pts: {h2h.avg_home_pts}\n")
            f.write(f"- avg_away_pts: {h2h.avg_away_pts}\n")
            f.write(f"- avg_margin_home: {h2h.avg_margin_home}\n")
            f.write("\n## Predictors\n")
            f.write(f"- p_h2h_home: {p_h2h:.3f}\n")
            f.write(f"- p_form_home_adj: {p_form:.3f}\n")
            f.write(f"- weights: w_h2h={weights['w_h2h']}, w_form={weights['w_form']}\n")
            f.write(f"- p_final_home: {p_final:.3f}\n")
            if winner:
                f.write(f"\nActual winner: {winner}\n")
            f.write("\n## H2H matches\n")
            if h2h.total_games > 0:
                for _, r in h2h.matches.sort_values('date').iterrows():
                    f.write(f"- {r['date'].date().isoformat()}: {r['home_team']} {int(r['home_score'])} - {int(r['away_score'])} {r['away_team']}\n")
            else:
                f.write("- none\n")

        # Duplicate H2H markdown into match folder as h2h_report.md
        try:
            (match_folder / 'h2h_report.md').write_text(rep_path.read_text(encoding='utf-8'), encoding='utf-8')
        except Exception:
            pass

        # Save last 10 matches for each team (as of current game date)
        def last_n_games(team: str, as_of: pd.Timestamp, n: int = 10) -> pd.DataFrame:
            hist = clean_df[((clean_df['home_team'] == team) | (clean_df['away_team'] == team)) & (clean_df['date'] < as_of)].copy()
            hist = hist.sort_values('date').tail(n)
            return hist
        last10_home = last_n_games(home, date, 10)
        last10_away = last_n_games(away, date, 10)
        try:
            last10_home.to_csv(match_folder / 'last10_home_team.csv', index=False)
            last10_away.to_csv(match_folder / 'last10_away_team.csv', index=False)
        except Exception:
            pass

        # Player stats aggregations (if player_stats_df available)
        def aggregate_player_stats(games: pd.DataFrame, team: str) -> pd.DataFrame:
            if player_stats_df is None or games.empty:
                return pd.DataFrame()
            # Expect a join key, try on date and team name
            stats = player_stats_df.copy()
            if 'team' in stats.columns:
                stats['team_norm'] = stats['team'].astype(str)
            elif 'team_name' in stats.columns:
                stats['team_norm'] = stats['team_name'].astype(str)
            else:
                return pd.DataFrame()
            if 'date' not in stats.columns:
                return pd.DataFrame()
            # Build set of game dates for speed
            dates = set(games['date'].dt.normalize().tolist())
            stats['date_norm'] = pd.to_datetime(stats['date'], errors='coerce').dt.normalize()
            sel = stats[(stats['team_norm'] == team) & (stats['date_norm'].isin(dates))].copy()
            if sel.empty:
                return pd.DataFrame()
            # Choose common columns if present
            value_cols = [c for c in ['MIN','MP','PTS','TRB','REB','AST','BLK','STL','TOV','FG%','3P%','FT%','+/-'] if c in sel.columns]
            id_cols = [c for c in ['player','player_name'] if c in sel.columns]
            if not id_cols or not value_cols:
                return pd.DataFrame()
            grp = sel.groupby(id_cols, dropna=False)[value_cols].mean().reset_index()
            grp = grp.rename(columns={'MP':'MIN'})
            return grp

        # Players H2H
        players_h2h_home = aggregate_player_stats(h2h.matches, home)
        players_h2h_away = aggregate_player_stats(h2h.matches, away)
        try:
            players_h2h_home.to_csv(match_folder / 'players_h2h_home.csv', index=False)
            players_h2h_away.to_csv(match_folder / 'players_h2h_away.csv', index=False)
        except Exception:
            pass

        # Players last 10
        players_last10_home = aggregate_player_stats(last10_home, home)
        players_last10_away = aggregate_player_stats(last10_away, away)
        try:
            players_last10_home.to_csv(match_folder / 'players_last10_home.csv', index=False)
            players_last10_away.to_csv(match_folder / 'players_last10_away.csv', index=False)
        except Exception:
            pass

    out_df = pd.DataFrame(rows)
    out_csv = out_dir / 'h2h_predictions.csv'
    out_df.to_csv(out_csv, index=False)
    return out_df


def main() -> None:
    parser = argparse.ArgumentParser(description='H2H-first WNBA predictor with detailed per-match reports')
    parser.add_argument('--clean-path', type=str, default=str(Path('data') / 'clean' / 'matches_clean.parquet'))
    parser.add_argument('--season', type=int, help='Predict only this season')
    parser.add_argument('--since', type=str, default='2022-01-01', help='Use H2H since this date (YYYY-MM-DD)')
    parser.add_argument('--out-dir', type=str, default=str(Path('reports') / 'h2h'))
    args = parser.parse_args()

    clean_path = Path(args.clean_path)
    if not clean_path.exists():
        print('missing_clean_matches')
        return
    clean_df = load_clean_matches(clean_path)
    since = pd.to_datetime(args.since).tz_localize(None)
    out_dir = Path(args.out_dir)

    preds = predict_h2h_first(clean_df, args.season, since, out_dir)
    print(str(out_dir / 'h2h_predictions.csv'))


if __name__ == '__main__':
    main()
