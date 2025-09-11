import pandas as pd
from pathlib import Path

from src.wnba_v4.etl.catalog import DataCatalog
from src.wnba_v4.validators.data_schema_validator import DEFAULT_RULES, validate_table


def test_catalog_load_latest_empty(tmp_path, monkeypatch):
    cat = DataCatalog()
    # Point catalog to temp dir
    monkeypatch.setattr(cat, "cfg", type("Cfg", (), {"raw_root": tmp_path/"raw", "clean_root": tmp_path/"clean"})())
    (cat.cfg.clean_root).mkdir(parents=True, exist_ok=True)
    latest = cat.load_latest()
    assert set(latest.keys()) == {"games", "boxscores", "pbp", "odds"}
    assert all(isinstance(v, pd.DataFrame) for v in latest.values())


def test_validator_required_cols():
    rule = DEFAULT_RULES["games"]
    df = pd.DataFrame({"game_id": [], "final_score_home": [], "final_score_away": [], "margin": [], "total_pts": []})
    issues = validate_table(df, rule)
    assert issues["missing_cols"] == 0
    assert issues["missing_values"] == 0

