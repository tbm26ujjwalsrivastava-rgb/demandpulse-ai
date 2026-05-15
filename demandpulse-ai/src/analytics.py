"""
DemandPulse AI — Analytics
==========================
Demand intelligence and surge inefficiency calculations.

Headline function:  detect_surge_waste(df, assumed_incentive_inr=30)
"""

from __future__ import annotations

import pandas as pd
import numpy as np


# ---------------------------------------------------------------------------
# Demand patterns
# ---------------------------------------------------------------------------

def hourly_demand(df: pd.DataFrame) -> pd.DataFrame:
    """Total orders aggregated by hour-of-day."""
    out = (
        df.groupby("hour")
          .size()
          .rename("orders")
          .reset_index()
    )
    return out


def city_hourly_demand(df: pd.DataFrame) -> pd.DataFrame:
    """City x hour matrix for heatmaps."""
    return (
        df.groupby(["city", "hour"])
          .size()
          .rename("orders")
          .reset_index()
    )


def weekday_hour_heatmap(df: pd.DataFrame) -> pd.DataFrame:
    """Weekday x hour matrix (rows = weekday, cols = hour)."""
    pivot = (
        df.groupby(["weekday_name", "hour"])
          .size()
          .unstack(fill_value=0)
    )
    order = ["Monday", "Tuesday", "Wednesday", "Thursday",
             "Friday", "Saturday", "Sunday"]
    return pivot.reindex(order)


def cuisine_analysis(df: pd.DataFrame) -> pd.DataFrame:
    """Per-cuisine order volume, AOV, and avg delivery time."""
    grp = df.groupby("cuisine").agg(
        orders=("order_id", "count"),
        avg_order_value=("order_value", "mean"),
        avg_delivery_time=("delivery_time_min", "mean"),
        surge_rate=("surge_applied", "mean"),
    ).reset_index()
    grp["surge_rate"] = grp["surge_rate"] * 100
    return grp.sort_values("orders", ascending=False)


def meal_slot_analysis(df: pd.DataFrame) -> pd.DataFrame:
    """Demand and stress by operational meal slot."""
    grp = df.groupby("meal_slot").agg(
        orders=("order_id", "count"),
        avg_delivery_time=("delivery_time_min", "mean"),
        surge_rate=("surge_applied", "mean"),
    ).reset_index()
    grp["surge_rate"] = grp["surge_rate"] * 100

    slot_order = ["Breakfast", "Lunch", "Evening", "Dinner", "Late Night"]
    grp["meal_slot"] = pd.Categorical(grp["meal_slot"], categories=slot_order, ordered=True)
    return grp.sort_values("meal_slot")


def city_volatility(df: pd.DataFrame) -> pd.DataFrame:
    """Coefficient of variation in daily orders per city — proxy for
    demand volatility. Higher = harder to staff."""
    daily = df.groupby(["city", "date"]).size().rename("orders").reset_index()
    vol = daily.groupby("city")["orders"].agg(["mean", "std"]).reset_index()
    vol["cv_pct"] = (vol["std"] / vol["mean"]) * 100
    return vol.sort_values("cv_pct", ascending=False)


def delivery_stress(df: pd.DataFrame) -> pd.DataFrame:
    """Delivery time by hour — flags windows under operational stress."""
    return (
        df.groupby("hour")
          .agg(avg_delivery=("delivery_time_min", "mean"),
               p90_delivery=("delivery_time_min", lambda s: s.quantile(0.90)))
          .reset_index()
    )


# ---------------------------------------------------------------------------
# Surge inefficiency — the headline insight
# ---------------------------------------------------------------------------

def detect_surge_waste(
    df: pd.DataFrame,
    assumed_incentive_inr: float = 30.0,
) -> dict:
    """
    Estimate unnecessary surge activations.

    Method (city-relative, more honest than a global cutoff):
      For each city, compute its own demand distribution by hour.
      Classify a surge-applied order as:
        - 'clear_waste'      if  hourly demand <  city median
        - 'potential_waste'  if  hourly demand <  city Q3  (excludes clear waste)
        - 'justified'        otherwise

    Returns dict with counts, percentages, sample frame, and ₹ estimates.
    """
    if df.empty:
        return _empty_waste_payload()

    # Demand per (city, hour-of-day)
    city_hour_demand = (
        df.groupby(["city", "date_hour"])
          .size()
          .rename("hour_demand")
          .reset_index()
    )

    enriched = df.merge(city_hour_demand, on=["city", "date_hour"], how="left")

    # City-relative thresholds
    thresholds = (
        city_hour_demand.groupby("city")["hour_demand"]
        .agg(median="median", q3=lambda s: s.quantile(0.75))
        .reset_index()
    )
    enriched = enriched.merge(thresholds, on="city", how="left")

    surge_mask = enriched["surge_applied"] == 1
    below_median = enriched["hour_demand"] < enriched["median"]
    below_q3 = enriched["hour_demand"] < enriched["q3"]

    enriched["waste_category"] = "no_surge"
    enriched.loc[surge_mask & ~below_q3, "waste_category"] = "justified"
    enriched.loc[surge_mask & below_q3 & ~below_median, "waste_category"] = "potential_waste"
    enriched.loc[surge_mask & below_median, "waste_category"] = "clear_waste"

    total_surge   = int(surge_mask.sum())
    clear         = int((enriched["waste_category"] == "clear_waste").sum())
    potential     = int((enriched["waste_category"] == "potential_waste").sum())
    justified     = int((enriched["waste_category"] == "justified").sum())

    # Annualisation factor based on actual data window
    days = (df["timestamp"].max() - df["timestamp"].min()).days + 1
    annual_factor = 365.0 / max(days, 1)

    # Total estimated waste = clear + potential (potential is more conservative)
    total_waste = clear + potential

    return {
        "total_surge_orders":        total_surge,
        "clear_waste_orders":        clear,
        "potential_waste_orders":    potential,
        "justified_surge_orders":    justified,
        "total_waste_orders":        total_waste,
        "waste_pct_of_surge":        (total_waste / total_surge * 100) if total_surge else 0,
        "clear_waste_pct_of_surge":  (clear / total_surge * 100) if total_surge else 0,
        "assumed_incentive_inr":     assumed_incentive_inr,
        "period_waste_inr":          total_waste * assumed_incentive_inr,
        "period_clear_waste_inr":    clear * assumed_incentive_inr,
        "annualised_waste_inr":      total_waste * assumed_incentive_inr * annual_factor,
        "annualised_clear_waste_inr": clear * assumed_incentive_inr * annual_factor,
        "enriched_df":               enriched,
        "city_thresholds":           thresholds,
    }


def surge_waste_by_city(waste_payload: dict) -> pd.DataFrame:
    """Break down surge waste by city — useful for prioritising rollout."""
    df = waste_payload["enriched_df"]
    breakdown = (
        df[df["surge_applied"] == 1]
        .groupby(["city", "waste_category"])
        .size()
        .unstack(fill_value=0)
        .reset_index()
    )
    for col in ["clear_waste", "potential_waste", "justified"]:
        if col not in breakdown.columns:
            breakdown[col] = 0
    breakdown["total_surge"] = breakdown["clear_waste"] + breakdown["potential_waste"] + breakdown["justified"]
    breakdown["waste_pct"] = (
        (breakdown["clear_waste"] + breakdown["potential_waste"])
        / breakdown["total_surge"].replace(0, np.nan) * 100
    ).fillna(0)
    return breakdown.sort_values("waste_pct", ascending=False)


def top_peak_window(df: pd.DataFrame) -> str:
    """Returns a human string like '19:00–22:00 (Dinner)' for the
    best contiguous 3-hour window of demand."""
    h = hourly_demand(df).sort_values("hour")
    if h.empty:
        return "—"
    # Find the contiguous 3-hour window with the highest summed orders.
    orders = h.set_index("hour")["orders"]
    best_start, best_sum = 0, -1
    for start in range(0, 22):  # 3-hour windows fit up to 21-23
        window_sum = orders.reindex(range(start, start + 3), fill_value=0).sum()
        if window_sum > best_sum:
            best_sum = window_sum
            best_start = start
    end = best_start + 3
    slot = _slot_label_for_hour(best_start)
    return f"{best_start:02d}:00–{end:02d}:00 ({slot})"


def _slot_label_for_hour(hour: int) -> str:
    if 7 <= hour < 11:
        return "Breakfast"
    if 11 <= hour < 15:
        return "Lunch"
    if 15 <= hour < 19:
        return "Evening"
    if 19 <= hour < 23:
        return "Dinner"
    return "Late Night"


def _empty_waste_payload() -> dict:
    return {
        "total_surge_orders": 0, "clear_waste_orders": 0,
        "potential_waste_orders": 0, "justified_surge_orders": 0,
        "total_waste_orders": 0, "waste_pct_of_surge": 0,
        "clear_waste_pct_of_surge": 0, "assumed_incentive_inr": 0,
        "period_waste_inr": 0, "period_clear_waste_inr": 0,
        "annualised_waste_inr": 0, "annualised_clear_waste_inr": 0,
        "enriched_df": pd.DataFrame(), "city_thresholds": pd.DataFrame(),
    }
