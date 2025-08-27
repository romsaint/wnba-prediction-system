## WNBA Betting Prediction System — Comprehensive Analysis and Historical Data Blueprint Alignment

### 1) What the project does (high-level)
The repository implements a WNBA prediction platform that ingests historical and live data, engineers team- and matchup-level features, trains ensemble ML models, and generates calibrated, odds-aware predictions for upcoming games. It includes utilities for odds caching, ESPN schedule parsing, Sportradar integration, and dataset building from multiple historical sources.

### 2) Architecture overview (modules and interactions)
- Data acquisition and unification
  - src/dataforbet_loader.py loads and normalizes historical WNBA data from DataForBet text files; it can optionally augment with an ESPN JSON archive directory (datawnba2) when present.
  - 	ools/build_unified_wnba_dataset.py builds a unified ML-ready dataset by combining  advanced-data JSON (player/game stats at high granularity) with DataForBet files, normalizing schemas and exporting dataset_final.csv, eatures.csv, labels.csv.
  - src/espn_manager.py fetches and caches ESPN schedules (with DST/timezone handling) and provides the next-days slate for prediction.
  - src/external_apis.py fetches TheOddsAPI odds (with team name normalization) and Sportradar standings.

- Feature engineering and modeling
  - wnba_betting_v3.py encapsulates feature creation (team statistics, head-to-head, momentum, rest/travel, season trends), training an ensemble (XGBoost, LightGBM, RandomForest), isotonic probability calibration, and odds blending for final confidence.
  - src/features.py, src/model_trainer.py, src/ai_predictor.py provide additional pipelines/utilities for feature creation and training.

- Orchestration and tooling
  - 	ools/run_all.py orchestrates end-to-end execution: validate odds API, fetch batch odds, load/train, run predictions for the next N days, and aggregate external predictions.
  - src/odds_cache.py, src/odds_manager.py, and 	ools/fetch_batch_odds.py implement odds caching/fetching strategies.

Data flows from historical sources → unified/normalized tabular frames → feature engineering → model training/calibration → prediction generation with odds → persisted reports.

### 3) How historical sources are used (critical detail)
This repository uses three historical source categories. The most important implementation details follow.

#### 3.1 DataForBet files (dataforbet/)
- What it contains: season standings, per-game player stats, advanced player stats, and match results (home/away, scores, winner) across multiple seasons.
- How it is used:
  - src/dataforbet_loader.py
    - Auto-discovers and parses *standings*.txt, *player*per*game*.txt, *players-advanced*.txt (and the common misspelling variant), and general match .txt files.
    - Normalizes delimiters (comma, semicolon, tab), coerces numerics, infers year from filenames/content, and logs per-file parse metrics.
    - Produces a consolidated matches table with columns such as year, date, home/away teams and scores, winner, total points, and away_win.
    - Computes team-level metrics (win_pct, points for/against, averages, home/away splits) for use as priors/features.
  - wnba_betting_v3.py
    - Loads matches as primary historical dataset for feature creation (win percentages, recent form, head-to-head, season trends) and labels (home win).

Outcome: DataForBet serves as the backbone of match-level historical data used for features and labels in v3 training/prediction.

#### 3.2 ESPN JSON archive (datawnba2/)
- What it contains: per-game JSON with header metadata (season, date, competitors) and a play list (time-ordered events containing scores), effectively play-by-play for each match.
- How it is used:
  - src/dataforbet_loader.py::_load_espn_json_matches()
    - Iterates over datawnba2/*.json, extracts home/away teams and final score by scanning plays backward to the last valid score snapshot, infers season/year, and emits normalized match rows compatible with DataForBet’s matches schema.
    - Augmentation logic merges ESPN-derived matches into the DataForBet matches, then de-duplicates by (date, home_team, away_team) so there is one record per pairing/date.
  - Additional role: ESPN schedule/time-of-day is used live by src/espn_manager.py for upcoming slates and correct local times; the archive specifically enriches the historical match corpus when DataForBet lacks coverage or consistent scoring.

Outcome: datawnba2 complements DataForBet by backfilling/augmenting matches with reliable final scores and dates derived from play-by-play files, improving coverage and accuracy of the historical record used for training.

#### 3.3 Advanced-data JSON (dvanced-data/)
- What it contains: high-resolution player and game statistics (per-player/per-game rows with rich metrics such as minutes, PTS/REB/AST, EFGP, TSP, USGP, VORP, attendance, arena, season phase, etc.).
- How it is used:
  - 	ools/build_unified_wnba_dataset.py (class WNBAUnifiedDatasetBuilder)
    - Ingests advanced JSON data and DataForBet tables, defines a canonical schema (snake_case, canonical IDs/types), cleans and normalizes fields (percentages, timestamps, IDs), and reconciles team identities.
    - Aggregates player-level rows into team/match-level features (sums, minutes-weighted averages, rates, and advanced derived metrics), and joins with DataForBet match results.
    - Outputs:
      - dataset_final.csv: unified match-level dataset with normalized columns from both sources.
      - eatures.csv: ML input features.
      - labels.csv: target labels (home win) aligned row-wise with eatures.csv.

Outcome: The advanced-data source enables richer match-level features via player aggregation and advanced metrics, exported in ML-ready form for model training.

### 4) Modeling approach implemented
- Ensemble classification for winner prediction with XGBoost + LightGBM + RandomForest; probabilities calibrated via Isotonic Regression.
- Features include: overall and recent team performance, head-to-head summaries, rest/travel, seasonal trends, and differential indicators.
- Odds integration: blends model probability with bookmaker implied probability for final confidence; applies sanity checks for divergence.
- Backtesting: time-aware split over historical matches with accuracy reporting; hooks exist for deeper ROI simulation.

### 5) Comparison with the provided Historical Data Blueprint (gap analysis and improvements)
1. Objectives & metrics: add ROI backtests, Brier/log loss, calibration plots and acceptance thresholds.
2. Governance: add a lightweight data catalog with schemas/versions/provenance and licensing notes.
3. Storage/processing: emit Parquet partitioned by year/team; consider DVC + DuckDB/Polars.
4. Normalization: codify schema contracts and error tables; explicit null normalization.
5. Aggregation depth: minutes-weighted efficiencies, per-100 rates, composition and dispersion stats.
6. Features: pace/possession, usage, richer rolling stats, arena/attendance, target encodings.
7. Validation: rolling forward-chaining across seasons; nested CV; leakage checks.
8. Models: add CatBoost/monotonic constraints; try stacking; optionally sequence models.
9. Experiments: wire MLflow/W&B; log versions, hashes, feature lists, CV metrics, artifacts.
10. Calibration: store Brier/log loss, reliability curves, calibration error per season.
11. Economic backtests: simulate strategies with historical odds, costs, ROI, drawdown, Sharpe.
12. Serving: containerize (FastAPI/BentoML), deterministic preprocessing, simple feature store.
13. Monitoring: drift and calibration monitoring with alerting; retrain triggers.
14. Explainability: SHAP analyses and stability tests; analyst review workflow.
15. Policy: add POLICY.md for ToS/licensing, responsible gambling, PII handling.
16. Infra/cost: Parquet + partitioning + DVC; estimate and optimize compute/storage.
17. Reproducibility: schema contracts, parser tests, requirements lock, model card/runbook.

### 6) Summary of conclusions
- Strengths: robust multi-source ingestion (DataForBet + ESPN augmentation), solid feature set with calibration and odds blending, practical orchestration and caching.
- Gaps: missing Parquet/DVC governance, deeper player→team aggregation, economic backtesting/monitoring, experiment tracking/serving formalization.
- Next steps: (1) Parquet+DVC; (2) expand advanced-data aggregation and temporal integrity; (3) forward-chaining + ROI simulator; (4) MLflow + calibration diagnostics; (5) containerized serving + drift monitoring.

## Priority Plan (Order of Execution with Justification)

1) Parquet + Data Versioning (Critical)
- What to do: Convert all original JSON and DataForBet to Parquet, partitioned by season and team_id; connect DVC (or Delta/BigQuery time travel) for dataset versions.
- Why it helps: Faster IO and consistent experiments; easy reproducibility; fewer desync errors.
- How to estimate: Reduced read/preprocessing time; ability to rerun experiments on fixed versions.

2) Fixed Schema Contracts + Validators (Very important)
- What to do: Define canonical schema (names, types, ranges). Validate: percentages in [0,1], minutes bounds, team_minutes≈200, IDs/timestamps types. Collect an error table with examples.
- Why it helps: Prevents garbage rows and hidden leakage; stabilizes models between runs.
- How to estimate: Fewer anomalies/NaNs; more stable season-by-season metrics.

3) Time Validation — Forward-chaining + Nested CV (Fundamental)
- What to do: No random splits. Train≤T, validate T+1 rolling. Use nested CV for hyperparameters with temporal folds.
- Why it helps: Removes leakage; yields realistic temporal performance; exposes overfit.
- How to estimate: AUC/log loss/Brier degrade less on holdout; seasonal stability improves.

4) Correct Aggregation (Players→Team, Minutes-weighted, Per-100) (Great influence)
- What to do: Build per-match team matrices: sums, minutes-weighted means, per-100 possessions, top-N contribution, dispersion (std/skew). Compute opponent features and differentials (team−opponent).
- Why it helps: Decisions are team-level; better aggregated features → stronger signal.
- How to estimate: Better AUC/log loss on validation; SHAP shows aggregates among top drivers.

5) Temporal Features (Rolling Windows, Form) (Key)
- What to do: Rolling means/std for last 3/5/10; EWMA; rest_days, back_to_back; head_to_head windows.
- Why it helps: Captures recent form; season averages miss dynamics.
- How to estimate: Improved validation on temporal splits; better next-game predictions.

6) Odds Blending + Economic Backtest (Business value)
- What to do: Include implied_prob when available; simulate EV= model_prob − implied_prob and ROI with bet sizing (fractional Kelly). Track drawdown/Sharpe.
- Why it helps: Converts statistical accuracy into monetary value.
- How to estimate: Positive/stable ROI on holdout; beats market-implied baseline.

7) Probability Calibration (Brier, Log Loss) (Eliminates  everywhere 70%)
- What to do: Train for probability; calibrate (isotonic/platt) on validation; track Brier/log loss and reliability diagrams by season.
- Why it helps: Realistic probabilities are essential for betting.
- How to estimate: Lower Brier/log loss; reliability closer to diagonal; observed≈expected.

8) Experiment Tracking + Reproducibility (Almost mandatory)
- What to do: Track DVC hashes, feature lists, preprocessing, hyperparams, CV metrics, and artifacts in MLflow/W&B.
- Why it helps: Rollback, compare, and diagnose regressions quickly.
- How to estimate: Fewer manual mistakes; fast recovery and replication.

9) Model Family Improvements (CatBoost/Monotonic + Stacking)
- What to do: Add CatBoost/LightGBM with monotonic constraints; try stacking with a meta-learner.
- Why it helps: Improves stability; captures complementary signals.
- How to estimate: Better AUC/log loss; smoother seasonal generalization.

10) Monitoring: Data Drift + Calibration Drift (Operational)
- What to do: Track feature distributions, calibration drift (pred vs actual), and feature-importance drift; set alerts and retrain triggers.
- Why it helps: Detects league changes/injuries/roster impacts early.
- How to estimate: Actionable alerts and retrains that restore performance.

### Specific remedies for everywhere 70%
- Calibration (isotonic/platt), strict temporal validation, include implied odds, leakage audit and feature pruning, stronger regularization/monotonic constraints.

### MVP Steps (Quick wins)
- Export raw JSON→Parquet (partitioned by season).
- Implement schema validator and run over the full dataset (produce error log).
- Build basic team aggregation (sums, minutes-weighted means, per-100) to team_match_stats.parquet.
- Implement forward-chaining split; train LightGBM baseline on aggregated features (no leakage).
- Evaluate AUC, log loss, Brier by season; plot reliability.
- Calibrate (Platt/isotonic) and re-evaluate.
- If odds available: run EV/ROI backtest vs market baseline.
- Install MLflow; log data version and runs.

### Success metrics
- Lower log loss and Brier on validation/holdout.
- Improved calibration curves.
- Positive, stable ROI with controlled drawdown.
- Seasonal stability and a sensible probability distribution (no compression near 0.7).

### Tools (recommended)
- Storage: Parquet; Versioning: DVC/Delta; Processing: DuckDB/Polars/Dask (Spark if needed).
- Models: LightGBM, CatBoost; Sequences: PyTorch/Transformers.
- Calibration: sklearn (isotonic/sigmoid).
- Experiments: MLflow/W&B.
- Serving: FastAPI/BentoML + Feast for realtime features.
- Monitoring: Prometheus/Grafana + custom drift/calibration checks.

### Common pitfalls
- Random splits (time leakage), only-AUC thinking, ignoring implied odds, careless scaling, missing versioning.

### Effort estimates
- Parquet + validator: 1–3 days; Team aggregation: 3–7 days; Forward-chaining+baseline+calibration: 3–5 days; Odds backtester: 3–7 days; MLflow+monitoring: 2–4 days; Advanced modeling: 1–2 weeks; Serving+feature-store: 1–3 weeks.

### Checklist
- Export to Parquet; schema mapping+validator; aggregated team tables; forward-chaining+LightGBM baseline; evaluate (AUC/log loss/Brier) + reliability; calibrate; economic benchmark; MLflow + versioning; drift+calibration monitoring; iterate with rolling/per-100 and CatBoost/stacking.

### Final note
A clean, versioned data/feature pipeline, temporal validation, proper calibration, and economic backtesting are the foundations for useful, realistic probabilities. Only after these are in place should stacking/NNs and production serving be prioritized.

