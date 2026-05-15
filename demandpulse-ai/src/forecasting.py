"""
DemandPulse AI — Forecasting
============================
Lightweight Prophet pipeline for short-horizon (7-day) demand forecasts.

Operations framing, not academic:
    * goal is to support rider pre-positioning and incentive sizing
    * we forecast daily order volume per city
    * we report MAPE on a held-out tail to anchor business trust
"""

from __future__ import annotations

import pandas as pd
import numpy as np
from pathlib import Path

try:
    from prophet import Prophet
    PROPHET_AVAILABLE = True
except ImportError:  # pragma: no cover
    PROPHET_AVAILABLE = False


def _to_prophet_frame(df: pd.DataFrame, city: str) -> pd.DataFrame:
    """Aggregate per-city daily order count → Prophet schema (ds, y)."""
    sub = df[df["city"] == city]
    series = (
        sub.groupby(sub["timestamp"].dt.date)
           .size()
           .rename("y")
           .reset_index()
           .rename(columns={"timestamp": "ds"})
    )
    series["ds"] = pd.to_datetime(series["ds"])
    return series


def forecast_city_demand(
    df: pd.DataFrame,
    city: str,
    horizon_days: int = 7,
    test_days: int = 14,
) -> dict:
    """
    Fit Prophet on daily order volume for `city`, hold out last `test_days`
    for evaluation, then refit on all data and predict next `horizon_days`.

    Returns dict with forecast_df, history_df, mape, model.
    """
    if not PROPHET_AVAILABLE:
        raise RuntimeError(
            "Prophet not installed. `pip install prophet` and retry."
        )

    series = _to_prophet_frame(df, city)
    if len(series) < test_days + 14:
        raise ValueError(
            f"Need at least {test_days + 14} days of history for {city}."
        )

    # ---- holdout evaluation ----
    train = series.iloc[:-test_days].copy()
    test  = series.iloc[-test_days:].copy()

    eval_model = Prophet(
        weekly_seasonality=True,
        daily_seasonality=False,
        yearly_seasonality=False,
        interval_width=0.80,
    )
    eval_model.fit(train)
    future_eval = eval_model.make_future_dataframe(periods=test_days)
    pred_eval = eval_model.predict(future_eval).tail(test_days)
    mape = float(
        (np.abs(test["y"].values - pred_eval["yhat"].values) / test["y"].values).mean() * 100
    )

    # ---- refit on full history and forecast forward ----
    full_model = Prophet(
        weekly_seasonality=True,
        daily_seasonality=False,
        yearly_seasonality=False,
        interval_width=0.80,
    )
    full_model.fit(series)
    future = full_model.make_future_dataframe(periods=horizon_days)
    forecast = full_model.predict(future)

    out_cols = ["ds", "yhat", "yhat_lower", "yhat_upper"]
    forecast_tail = forecast[out_cols].tail(horizon_days).copy()
    forecast_tail["city"] = city

    return {
        "city": city,
        "history": series,
        "forecast": forecast_tail.reset_index(drop=True),
        "full_forecast_df": forecast[out_cols],
        "mape": mape,
        "horizon_days": horizon_days,
        "model": full_model,
    }


def forecast_all_cities(
    df: pd.DataFrame,
    horizon_days: int = 7,
    test_days: int = 14,
) -> pd.DataFrame:
    """Run forecast across every city and concatenate results."""
    frames = []
    for city in sorted(df["city"].unique()):
        try:
            res = forecast_city_demand(df, city, horizon_days, test_days)
            f = res["forecast"].copy()
            f["mape"] = res["mape"]
            frames.append(f)
        except Exception as e:  # pragma: no cover
            print(f"[forecast] skipped {city}: {e}")
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def write_forecast_csv(forecast_df: pd.DataFrame, path: str | Path) -> Path:
    """Persist forecast for downstream tools (Sheets, BI, ops planning)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    forecast_df.to_csv(path, index=False)
    return path
