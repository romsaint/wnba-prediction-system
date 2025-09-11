"""WNBA-v4 forecasting system.

Modules:
- etl: data ingestion and transformations (raw -> clean)
- features: time-aware feature definitions and retrieval
- models: training pipelines and model definitions
- sim: betting simulator and decision logic
- deploy: FastAPI app and serving utilities
- monitoring: metrics and drift monitoring docs/tools
- validators: schema and data quality validation
"""

__all__ = [
    "etl",
    "features",
    "models",
    "sim",
    "deploy",
    "monitoring",
    "validators",
]


