# DemandPulse AI

**Adaptive Rider Incentive Intelligence for Food Delivery Operations**

DemandPulse AI is an operational-intelligence MVP that finds, quantifies, and forecasts away inefficiency in rider surge spend. It turns 50,000 order records into a leadership-ready story: *where demand actually happens, where surge is currently being wasted, and how much it costs.*

---

## Problem Statement

Food delivery platforms spend a meaningful share of their unit-economics envelope on rider incentives. In most systems, surge logic fires on simple time-of-day rules — but demand is not uniformly distributed across cities, cuisines, and hours. The result: surge incentives fire during periods where they aren't actually needed, and the company pays for it.

DemandPulse AI was built to answer three operational questions in one place:

1. **Where and when does demand actually concentrate?**
2. **How much of our current surge spend is going to periods that don't warrant it?**
3. **What does demand look like for the next 7 days, with enough confidence to plan rider shifts against?**

---

## Business Goal

Reduce avoidable rider-incentive spend by **~20%** of current surge activations — without degrading delivery performance.

This MVP frames the savings in the order of **₹2.9 L/year at current scale** under a ₹30/surge-order incentive assumption — a number that scales linearly with both order volume and the actual per-surge incentive cost in production.

---

## Features

- **Streamlit dashboard** with three operational pages:
  1. *Executive Command Center* — KPI strip, headline waste finding, surge-vs-demand chart
  2. *Demand Intelligence* — hourly, weekday × hour, city, cuisine, and meal-slot views
  3. *Forecast & Recommendations* — 7-day Prophet forecast with holdout MAPE, plus three data-grounded recommendations
- **Surge waste detector** using city-relative thresholds (median + Q3) to classify every surge order as *justified*, *potential waste*, or *clear waste*
- **Prophet-based 7-day demand forecast** per city with hold-out MAPE evaluation (6–10% across all 7 cities)
- **Dynamic recommendation engine** that builds three ranked, evidence-backed recommendations directly from the dataset — so they update if the data refreshes
- **Pre-built executive deliverables** — single-page executive summary PDF and a 5-slide ops-head deck (PPTX + PDF)
- **End-to-end Jupyter notebook** that walks the full analytical investigation, from raw orders to recommendations

---

## Dashboard Overview

The dashboard is the day-to-day operational surface. Each page is designed to answer a different question for a different audience:

| Page | Audience | Question it answers |
|---|---|---|
| Executive Command Center | Ops leadership | *Is the system working? Where's the headline issue?* |
| Demand Intelligence | Ops analysts, city managers | *Where, when, and how does demand actually concentrate?* |
| Forecast & Recommendations | Ops + Pricing + DS | *What's next week going to look like, and what should we do about it?* |

Sidebar filters (city, cuisine, day-type, assumed ₹/surge order) propagate through every chart and KPI. Charts are interactive (Plotly), responsive, and styled for executive-room presentation.

---

## Forecasting Approach

- **Model.** Facebook Prophet with weekly seasonality enabled, 80% prediction interval.
- **Granularity.** Daily orders per city. Sufficient for shift planning and surge threshold setting; intentionally not hourly in the MVP (see "Future Roadmap").
- **Evaluation.** 14-day hold-out per city → compute MAPE → refit on full history → forecast 7 days ahead.
- **Result.** **6.1% MAPE (Mumbai)** to **10.3% MAPE (Kolkata)** — single-digit across the board.
- **Why Prophet.** Interpretable trend + seasonality decomposition Ops can read, lightweight enough to run nightly per city, and robust to short panels. We trade off some peak-of-peak accuracy for explainability and stability.

---

## Key Insights

The investigation surfaced one headline finding and four supporting insights:

1. **🟠 Headline finding.** ~20% of all surge activations (2,386 of 11,937) happened during city-hours where demand was below that city's own Q3 threshold. At ₹30/surge order, this is **₹2.9 L/year** of avoidable spend.
2. **Surge is rule-based, not demand-based.** Surge rate plateaus at ~52% across 19:00–21:00 *every day* regardless of actual volume, then collapses to ~5% outside that window. This is the mechanism behind the headline waste.
3. **Universal dinner peak.** All 7 cities peak at the same hour (19:00). Dinner (19–22h) is ~32% of all daily orders.
4. **Forecast is trustworthy.** Hold-out MAPE 6–10% across all cities — usable for weekly planning today.
5. **Where to pilot first.** Bangalore + Mumbai = ~41% of volume and the lowest daily demand volatility (CV%) — cleanest baseline for an A/B test. Kolkata and Pune have higher *waste percentages* but lower absolute rupees.

---

## Recommendations

Three operational moves, ranked by impact and time-to-value:

1. **Move surge from fixed time-windows to demand-triggered activation.** Replace the 19:00–21:00 rule with a forecast-driven threshold per (city, hour). ~₹2.9 L/year savings. *Complexity: Medium · TTV: 4–6 weeks · Owner: Pricing & Incentives + Data Eng.*
2. **Forecast-driven rider pre-positioning for next-7-day demand.** Use the daily city-level forecast to set shift sizes ahead of time, reducing emergency surge top-ups. 5–8% p90 delivery time improvement during peak windows. *Complexity: Low · TTV: 2–3 weeks · Owner: Fleet Ops + Data Science.*
3. **Cuisine-aware incentive allocation.** Incrementally re-allocate incentives toward long-prep cuisines that consistently run hot on delivery time. 2–4% additional savings on top of Rec #1. *Complexity: Medium · TTV: 6–8 weeks · Owner: Pricing + Restaurant Ops.*

The decision the deck asks of leadership is **whether to approve Recommendation #1** — everything else compounds on top of that decision.

---

## Tech Stack

| Layer | Tool |
|---|---|
| Data wrangling | `pandas`, `numpy` |
| Forecasting | `prophet` |
| Dashboard | `streamlit`, `plotly` |
| Static charts | `matplotlib` |
| Executive PDF | `reportlab` |
| Ops-head deck | `python-pptx` (+ LibreOffice for PDF export) |
| Notebook | `jupyter`, `nbconvert` |

---

## Project Structure

```
demandpulse-ai/
├── app/
│   └── streamlit_app.py          # 3-page operational dashboard
├── data/
│   └── case3_food_delivery_orders.csv
├── notebooks/
│   └── demandpulse_analysis.ipynb   # End-to-end analytical investigation
├── outputs/
│   ├── charts/                    # 9 static PNG charts
│   ├── forecast.csv               # 7-day forecast, all cities
│   ├── executive_summary.pdf      # Single-page exec summary
│   ├── ops_head_deck.pptx         # 5-slide leadership deck
│   └── ops_head_deck.pdf
├── scripts/
│   ├── build_forecast.py
│   ├── build_charts.py
│   ├── build_executive_pdf.py
│   └── build_deck.py
├── src/
│   ├── preprocess.py              # Loading, cleaning, feature engineering
│   ├── analytics.py               # Demand + surge waste analytics
│   ├── forecasting.py             # Prophet pipeline
│   └── recommendations.py         # Dynamic recommendation generator
├── README.md
├── requirements.txt
└── run.sh                         # One-command launcher
```

---

## Setup Instructions

```bash
# 1. Create environment + install
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. (Optional) Regenerate all outputs from scratch
python scripts/build_forecast.py
python scripts/build_charts.py
python scripts/build_executive_pdf.py
python scripts/build_deck.py

# 3. Launch the dashboard
bash run.sh
# or directly:
streamlit run app/streamlit_app.py
```

The notebook runs end-to-end with:

```bash
jupyter notebook notebooks/demandpulse_analysis.ipynb
```

---

## Future Roadmap

Ordered by what we'd build first to graduate the MVP into a real operational system:

**Phase 1 — Make it live (weeks 1–4).** Move from CSV to a curated data mart (Airflow / dbt). Nightly Prophet retraining per city, forecasts persisted to a forecast table the dashboard reads from.

**Phase 2 — Close the loop on incentives (weeks 4–8).** Replace the fixed-time surge rule with a forecast-driven threshold per (city, hour). 4-week A/B test in Bangalore + Mumbai. Primary metric: surge spend per delivered order. Guardrail: p90 delivery time and rider acceptance rate.

**Phase 3 — Make the forecast smarter (weeks 8–16).** Add exogenous regressors (weather, public holidays, IPL match days, known festivals). Lightweight anomaly detector to guard against app-outage signal. Move from daily to hourly forecasts for surge threshold logic.

**Phase 4 — Connect the supply side (weeks 16+).** Integrate rider availability and zone-level acceptance data. Switch headline metric from "surge waste %" to "surge spend per fulfilled-on-SLA order". Build SLA-breach early-warning alerts.

**Operational hygiene throughout.** Weekly retraining cadence, drift monitoring on MAPE per city, and a small Ops-facing dashboard tracking yesterday's surge spend against forecast-expected.

---

*Built as an operational intelligence MVP. The analysis is grounded in real EDA over the supplied dataset; all numbers in the deck, PDF, and dashboard come from the same `src/` modules so the story stays consistent across surfaces.*
