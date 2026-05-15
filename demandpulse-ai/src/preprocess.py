"""
DemandPulse AI — Preprocessing
==============================
Loads raw order data, validates schema, and engineers time-based features
used across analytics, forecasting, and the dashboard.
"""

from __future__ import annotations

import pandas as pd
import numpy as np
from pathlib import Path

# Meal slot definitions are operational, not academic — they map to how
# rider supply / kitchen capacity is actually planned.
MEAL_SLOT_BOUNDARIES = [
    (range(7, 11),  "Breakfast"),
    (range(11, 15), "Lunch"),
    (range(15, 19), "Evening"),
    (range(19, 23), "Dinner"),
]

EXPECTED_COLUMNS = {
    "order_id", "timestamp", "city", "restaurant_id",
    "cuisine", "order_value", "delivery_time_min", "surge_applied",
}


def _assign_meal_slot(hour: int) -> str:
    for window, label in MEAL_SLOT_BOUNDARIES:
        if hour in window:
            return label
    return "Late Night"


def load_orders(csv_path: str | Path) -> pd.DataFrame:
    """Load raw orders CSV and parse timestamp."""
    df = pd.read_csv(csv_path)
    missing = EXPECTED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Missing expected columns: {missing}")

    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add operational time features.

    Adds columns: hour, weekday, weekday_name, is_weekend, meal_slot,
                  date, date_hour.
    """
    out = df.copy()
    out["hour"] = out["timestamp"].dt.hour
    out["weekday"] = out["timestamp"].dt.dayofweek
    out["weekday_name"] = out["timestamp"].dt.day_name()
    out["is_weekend"] = out["weekday"].isin([5, 6]).astype(int)
    out["meal_slot"] = out["hour"].apply(_assign_meal_slot)
    out["date"] = out["timestamp"].dt.date
    out["date_hour"] = out["timestamp"].dt.floor("h")
    return out


def load_and_prepare(csv_path: str | Path) -> pd.DataFrame:
    """One-shot loader used by the dashboard and notebook."""
    return engineer_features(load_orders(csv_path))


def quick_summary(df: pd.DataFrame) -> dict:
    """Headline numbers for KPI cards."""
    return {
        "total_orders":         int(len(df)),
        "avg_delivery_time":    float(df["delivery_time_min"].mean()),
        "surge_pct":            float(df["surge_applied"].mean() * 100),
        "avg_order_value":      float(df["order_value"].mean()),
        "n_cities":             int(df["city"].nunique()),
        "n_cuisines":           int(df["cuisine"].nunique()),
        "date_min":             df["timestamp"].min(),
        "date_max":             df["timestamp"].max(),
    }
