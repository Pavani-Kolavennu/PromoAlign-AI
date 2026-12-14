"""Shared CSV loading and JSON-safe value conversion for the AI engine."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


DATASET_NAMES = (
    "customers",
    "products",
    "transactions",
    "daily_sales",
    "inventory_daily",
    "promotions",
    "campaign_responses",
)


def _default_data_dir() -> Path:
    project_root = Path(__file__).resolve().parents[1]
    return project_root / "data" / "retail_ai_hackathon_dataset"


def load_datasets(data_dir: str | Path | None = None) -> dict[str, pd.DataFrame]:
    """Load available CSVs by canonical name; missing files become empty frames."""
    root = Path(data_dir).expanduser() if data_dir is not None else _default_data_dir()
    if not root.exists():
        return {name: pd.DataFrame() for name in DATASET_NAMES}
    datasets: dict[str, pd.DataFrame] = {}
    for name in DATASET_NAMES:
        direct = root / f"{name}.csv"
        candidates = [direct] if direct.is_file() else sorted(root.rglob(f"{name}.csv"))
        datasets[name] = pd.read_csv(candidates[0]) if candidates else pd.DataFrame()
    return datasets


def json_value(value: Any) -> Any:
    """Recursively convert NumPy/Pandas values and non-finite floats to JSON values."""
    if isinstance(value, dict):
        return {str(key): json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_value(item) for item in value]
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        numeric = float(value)
        return numeric if math.isfinite(numeric) else None
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    if pd.isna(value):
        return None
    return value


def is_json_serializable(value: Any) -> bool:
    """Convenience predicate used by tests and downstream callers."""
    try:
        json.dumps(json_value(value), allow_nan=False)
        return True
    except (TypeError, ValueError):
        return False
