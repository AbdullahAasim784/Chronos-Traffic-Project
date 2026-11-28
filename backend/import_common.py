"""Helpers shared by the two import scripts (import_victoria.py and import_karachi.py)."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "Data"            # the CSV files (not in GitHub, too large)


def clean(value):
    """Convert Pandas missing values to SQLite NULL, and numpy numbers to plain Python numbers."""
    if value is None or pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def timestamp(value):
    """Normalize timestamps to YYYY-MM-DD HH:MM:SS (the format every table stores)."""
    if pd.isna(value):
        return None
    return pd.Timestamp(value).strftime("%Y-%m-%d %H:%M:%S")
