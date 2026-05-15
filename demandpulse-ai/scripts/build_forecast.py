"""Generate outputs/forecast.csv (all cities, 7-day horizon)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.preprocess import load_and_prepare
from src.forecasting import forecast_all_cities

df = load_and_prepare(ROOT / "data" / "case3_food_delivery_orders.csv")
print(f"Loaded {len(df):,} orders. Forecasting 7-day horizon for all cities...")

forecast_df = forecast_all_cities(df, horizon_days=7, test_days=14)
forecast_df["yhat"]       = forecast_df["yhat"].round(1)
forecast_df["yhat_lower"] = forecast_df["yhat_lower"].round(1)
forecast_df["yhat_upper"] = forecast_df["yhat_upper"].round(1)
forecast_df["mape"]       = forecast_df["mape"].round(2)
forecast_df = forecast_df.rename(columns={
    "ds": "date", "yhat": "forecast_orders",
    "yhat_lower": "lower_80", "yhat_upper": "upper_80",
    "mape": "holdout_mape_pct",
})
forecast_df = forecast_df[
    ["city", "date", "forecast_orders", "lower_80", "upper_80", "holdout_mape_pct"]
]
out_path = ROOT / "outputs" / "forecast.csv"
out_path.parent.mkdir(parents=True, exist_ok=True)
forecast_df.to_csv(out_path, index=False)
print(f"Wrote {out_path.relative_to(ROOT)} ({len(forecast_df)} rows)")
print("\nSample:")
print(forecast_df.head(8).to_string(index=False))
print("\nMAPE by city:")
print(forecast_df.groupby("city")["holdout_mape_pct"].first().round(2).to_string())
