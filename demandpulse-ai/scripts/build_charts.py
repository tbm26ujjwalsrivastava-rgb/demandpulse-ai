"""Build all charts under outputs/charts/."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib as mpl

from src.preprocess import load_and_prepare
from src.analytics import (
    hourly_demand, weekday_hour_heatmap, cuisine_analysis,
    surge_waste_by_city, detect_surge_waste, city_volatility,
    meal_slot_analysis,
)
from src.forecasting import forecast_city_demand

mpl.rcParams.update({
    "figure.facecolor": "white", "axes.facecolor": "white",
    "axes.edgecolor": "#cccccc", "axes.labelcolor": "#1c2541",
    "axes.titlesize": 13, "axes.titleweight": "semibold",
    "axes.titlecolor": "#1c2541",
    "xtick.color": "#555", "ytick.color": "#555",
    "font.family": "DejaVu Sans",
    "axes.spines.top": False, "axes.spines.right": False,
})

PRIMARY, ACCENT, DARK, TEAL = "#3a5fcd", "#e76f51", "#1c2541", "#1c7293"

CHARTS = ROOT / "outputs" / "charts"
CHARTS.mkdir(parents=True, exist_ok=True)

def save(fig, name):
    p = CHARTS / name
    fig.savefig(p, dpi=160, bbox_inches="tight")
    plt.close(fig)
    print(f"  · {p.relative_to(ROOT)}")
    return p

df = load_and_prepare(ROOT / "data" / "case3_food_delivery_orders.csv")
waste = detect_surge_waste(df, 30)

print("Building charts...")

# 1. Hourly demand
h = hourly_demand(df)
fig, ax = plt.subplots(figsize=(10, 4.2))
ax.fill_between(h["hour"], h["orders"], color=PRIMARY, alpha=0.18)
ax.plot(h["hour"], h["orders"], color=PRIMARY, linewidth=2.4)
ax.set_title("Hourly demand — orders by hour of day")
ax.set_xlabel("Hour of day"); ax.set_ylabel("Orders")
ax.set_xticks(range(0, 24, 2))
ax.grid(axis="y", linestyle="--", alpha=0.4)
save(fig, "hourly_demand.png")

# 2. Surge vs demand
surge_h = df.groupby("hour")["surge_applied"].mean().reset_index()
surge_h["surge_pct"] = surge_h["surge_applied"] * 100
fig, ax1 = plt.subplots(figsize=(10, 4.2))
ax1.bar(h["hour"], h["orders"], color=PRIMARY, alpha=0.55, label="Demand")
ax1.set_ylabel("Orders", color=PRIMARY)
ax1.tick_params(axis="y", labelcolor=PRIMARY)
ax2 = ax1.twinx()
ax2.plot(surge_h["hour"], surge_h["surge_pct"], color=ACCENT,
         linewidth=2.6, marker="o", markersize=5)
ax2.set_ylabel("Surge rate (%)", color=ACCENT)
ax2.tick_params(axis="y", labelcolor=ACCENT)
ax2.spines["top"].set_visible(False)
ax1.set_title("Surge fires by time-of-day, not by demand")
ax1.set_xticks(range(0, 24, 2)); ax1.set_xlabel("Hour of day")
ax1.grid(axis="y", linestyle="--", alpha=0.4)
save(fig, "surge_vs_demand.png")

# 3. City demand
city_orders = df.groupby("city").size().sort_values()
fig, ax = plt.subplots(figsize=(9, 4))
ax.barh(city_orders.index, city_orders.values, color=PRIMARY)
for i, v in enumerate(city_orders.values):
    ax.text(v + 80, i, f"{v:,}", va="center", fontsize=9, color=DARK)
ax.set_title("Order volume by city")
ax.set_xlabel("Orders")
ax.grid(axis="x", linestyle="--", alpha=0.4)
save(fig, "city_demand.png")

# 4. Weekday x hour heatmap
heat = weekday_hour_heatmap(df)
fig, ax = plt.subplots(figsize=(11, 4))
im = ax.imshow(heat.values, cmap="Blues", aspect="auto")
ax.set_xticks(range(24)); ax.set_xticklabels(range(24))
ax.set_yticks(range(len(heat.index))); ax.set_yticklabels(heat.index)
ax.set_title("Weekday × hour demand")
ax.set_xlabel("Hour of day")
cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.02)
cb.outline.set_visible(False)
save(fig, "weekday_hour_heatmap.png")

# 5. Surge waste by city (stacked)
wbc = surge_waste_by_city(waste).sort_values("waste_pct", ascending=False)
fig, ax = plt.subplots(figsize=(10, 4.5))
x = np.arange(len(wbc))
ax.bar(x, wbc["justified"], color="#2e8b57", label="Justified surge")
ax.bar(x, wbc["potential_waste"], bottom=wbc["justified"],
       color="#f4a261", label="Potential waste")
ax.bar(x, wbc["clear_waste"],
       bottom=wbc["justified"] + wbc["potential_waste"],
       color="#e76f51", label="Clear waste")
ax.set_xticks(x); ax.set_xticklabels(wbc["city"])
for i, row in enumerate(wbc.itertuples()):
    ax.text(i, row.total_surge + 50, f"{row.waste_pct:.1f}% waste",
            ha="center", fontsize=9, color=DARK)
ax.set_title("Surge waste by city — where to focus first")
ax.set_ylabel("Surge orders")
ax.legend(loc="upper right", frameon=False, fontsize=9)
ax.grid(axis="y", linestyle="--", alpha=0.4)
save(fig, "surge_waste_by_city.png")

# 6. Forecast (Bangalore)
res = forecast_city_demand(df, "Bangalore", horizon_days=7)
hist, fc = res["history"], res["forecast"]
fig, ax = plt.subplots(figsize=(11, 4.2))
ax.plot(hist["ds"], hist["y"], color=DARK, linewidth=1.6, label="History")
ax.fill_between(fc["ds"], fc["yhat_lower"], fc["yhat_upper"],
                color=ACCENT, alpha=0.20, label="80% interval")
ax.plot(fc["ds"], fc["yhat"], color=ACCENT, linewidth=2.4,
        marker="o", markersize=6, label="Forecast")
ax.set_title(f"Bangalore — 7-day demand forecast (holdout MAPE {res['mape']:.1f}%)")
ax.set_ylabel("Orders / day")
ax.grid(axis="y", linestyle="--", alpha=0.4)
ax.legend(loc="upper left", frameon=False, fontsize=9)
fig.autofmt_xdate()
save(fig, "forecast_bangalore.png")

# 7. Cuisine volume
cu = cuisine_analysis(df).sort_values("orders")
fig, ax = plt.subplots(figsize=(9, 4.2))
ax.barh(cu["cuisine"], cu["orders"], color=TEAL)
for i, v in enumerate(cu["orders"].values):
    ax.text(v + 40, i, f"{v:,}", va="center", fontsize=9, color=DARK)
ax.set_title("Order volume by cuisine")
ax.set_xlabel("Orders")
ax.grid(axis="x", linestyle="--", alpha=0.4)
save(fig, "cuisine_volume.png")

# 8. Meal slot
ms = meal_slot_analysis(df)
fig, ax1 = plt.subplots(figsize=(10, 4.2))
ax1.bar(ms["meal_slot"].astype(str), ms["orders"], color=PRIMARY, alpha=0.8)
ax1.set_ylabel("Orders", color=PRIMARY)
ax1.tick_params(axis="y", labelcolor=PRIMARY)
ax2 = ax1.twinx()
ax2.plot(ms["meal_slot"].astype(str), ms["avg_delivery_time"],
         color=ACCENT, linewidth=2.6, marker="o", markersize=6)
ax2.set_ylabel("Avg delivery (min)", color=ACCENT)
ax2.tick_params(axis="y", labelcolor=ACCENT)
ax2.spines["top"].set_visible(False)
ax1.set_title("Meal-slot demand & stress")
ax1.grid(axis="y", linestyle="--", alpha=0.4)
save(fig, "meal_slot.png")

# 9. City volatility
vol = city_volatility(df)
fig, ax = plt.subplots(figsize=(9, 4))
colors = plt.cm.OrRd(np.linspace(0.4, 0.9, len(vol)))
ax.bar(vol["city"], vol["cv_pct"], color=colors)
for i, v in enumerate(vol["cv_pct"].values):
    ax.text(i, v + 0.2, f"{v:.1f}%", ha="center", fontsize=9, color=DARK)
ax.set_title("City demand volatility (daily CV %)")
ax.set_ylabel("Volatility (%)")
ax.grid(axis="y", linestyle="--", alpha=0.4)
save(fig, "city_volatility.png")

print(f"\nAll charts written to {CHARTS.relative_to(ROOT)}/")
