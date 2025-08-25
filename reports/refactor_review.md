### WNBA V2 Refactor Review

Date: 2025-08-25

#### Key Edits
- Historical loader now ignores player files: only `YYYY.txt` match files are parsed.
- ESPN schedule param fixed to `dates=YYYYMMDD-YYYYMMDD` range.
- ML inference aligned with training:
  - Separate scalers for winner/totals.
  - Persisted training feature names and aligned prediction vectors.
- JSON persistence hardened:
  - Robust read with fallback reinitialization.
  - NumPy → native conversion on write.
- Performance: cached historical DataFrame reused during per-game feature builds.
- Logging: added `logs/overhaul.log` and `logs/errors.log` alongside main run log.

#### Observed Results
- End-to-end 7-day pipeline runs successfully.
- Predictions saved to `data/wnba_predictions_v2.json`.
- ESPN fetch returns games within requested range only.

#### Cleanup Actions
- Keep deleted demo/legacy helpers removed earlier (no restore).
- Centralize constants (totals threshold 161.5) in a single module in future iteration.
- Optional: move Odds API integration from stub to real key-based client when keys are provided.

#### Risks / Follow-ups
- ESPN response format may vary; monitor logs for schema changes.
- If additional seasons added, ensure new `YYYY.txt` follow same schema.

