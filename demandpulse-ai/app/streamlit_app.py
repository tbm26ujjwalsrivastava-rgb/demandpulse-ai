"""
DemandPulse AI — Streamlit Dashboard
====================================
Three operational pages:
    1. Executive Command Center
    2. Demand Intelligence
    3. Forecast & Recommendations

Run:    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Make `src` importable when run via `streamlit run app/streamlit_app.py`
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

from src.preprocess import load_and_prepare, quick_summary
from src.analytics import (
    hourly_demand, city_hourly_demand, weekday_hour_heatmap,
    cuisine_analysis, meal_slot_analysis, city_volatility,
    delivery_stress, detect_surge_waste, surge_waste_by_city,
    top_peak_window,
)
from src.recommendations import generate_recommendations, _format_inr
from src.forecasting import forecast_city_demand, PROPHET_AVAILABLE


# ---------------------------------------------------------------------------
# Page config & styles
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="DemandPulse AI",
    page_icon="◆",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS — clean, business-y, not over-stylised
st.markdown("""
<style>
    .block-container {padding-top: 1.5rem; padding-bottom: 2rem; max-width: 1400px;}
    h1, h2, h3 {letter-spacing: -0.01em;}
    /* KPI card */
    .kpi-card {
        background: linear-gradient(135deg, #1c2541 0%, #2a3a6b 100%);
        padding: 1.1rem 1.3rem;
        border-radius: 10px;
        color: #fff;
        box-shadow: 0 1px 3px rgba(0,0,0,0.08);
        height: 100%;
    }
    .kpi-card .label {
        font-size: 0.78rem; opacity: 0.75;
        text-transform: uppercase; letter-spacing: 0.06em;
    }
    .kpi-card .value {
        font-size: 1.95rem; font-weight: 700;
        margin-top: 0.25rem; line-height: 1.1;
    }
    .kpi-card .sub {font-size: 0.78rem; opacity: 0.7; margin-top: 0.2rem;}
    .insight-box {
        background: #f5f7fb;
        border-left: 4px solid #3a5fcd;
        padding: 0.9rem 1.1rem;
        border-radius: 6px;
        margin: 0.6rem 0 1rem 0;
        color: #1a1a2e;
    }
    .rec-card {
        background: #ffffff;
        border: 1px solid #e3e6ee;
        border-radius: 10px;
        padding: 1.2rem 1.4rem;
        margin-bottom: 1rem;
    }
    .rec-card .rank {
        display: inline-block;
        background: #1c2541; color: white;
        width: 28px; height: 28px;
        text-align: center; line-height: 28px;
        border-radius: 50%; font-weight: 700; font-size: 0.85rem;
        margin-right: 0.6rem;
    }
    .pill {
        display: inline-block;
        padding: 0.18rem 0.6rem;
        font-size: 0.72rem;
        border-radius: 12px;
        margin-right: 0.4rem;
        font-weight: 600;
    }
    .pill-low {background: #e3f4e6; color: #1e6b32;}
    .pill-med {background: #fff4d9; color: #8a6100;}
    .pill-high {background: #ffe1e1; color: #a72020;}
    section[data-testid="stSidebar"] {background: #f7f8fb;}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

DATA_PATH = ROOT / "data" / "case3_food_delivery_orders.csv"


@st.cache_data(show_spinner=False)
def get_data() -> pd.DataFrame:
    return load_and_prepare(DATA_PATH)


@st.cache_data(show_spinner=False)
def get_waste(df: pd.DataFrame, incentive: float) -> dict:
    return detect_surge_waste(df, assumed_incentive_inr=incentive)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def kpi_card(label: str, value: str, sub: str = "") -> str:
    return f"""
    <div class='kpi-card'>
        <div class='label'>{label}</div>
        <div class='value'>{value}</div>
        <div class='sub'>{sub}</div>
    </div>
    """


def insight(text: str) -> None:
    st.markdown(f"<div class='insight-box'>💡 {text}</div>", unsafe_allow_html=True)


def apply_filters(
    df: pd.DataFrame,
    cities: list[str],
    cuisines: list[str],
    day_type: str,
) -> pd.DataFrame:
    out = df
    if cities:
        out = out[out["city"].isin(cities)]
    if cuisines:
        out = out[out["cuisine"].isin(cuisines)]
    if day_type == "Weekdays":
        out = out[out["is_weekend"] == 0]
    elif day_type == "Weekends":
        out = out[out["is_weekend"] == 1]
    return out


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

df_full = get_data()

st.sidebar.title("◆ DemandPulse AI")
st.sidebar.caption("Adaptive Rider Incentive Intelligence")
st.sidebar.markdown("---")

page = st.sidebar.radio(
    "Navigate",
    ["Executive Command Center", "Demand Intelligence", "Forecast & Recommendations"],
    label_visibility="collapsed",
)

st.sidebar.markdown("### Filters")
selected_cities = st.sidebar.multiselect(
    "City", sorted(df_full["city"].unique()),
    default=sorted(df_full["city"].unique()),
)
selected_cuisines = st.sidebar.multiselect(
    "Cuisine", sorted(df_full["cuisine"].unique()),
    default=sorted(df_full["cuisine"].unique()),
)
day_type = st.sidebar.radio(
    "Day type", ["All days", "Weekdays", "Weekends"], horizontal=False
)

st.sidebar.markdown("---")
st.sidebar.markdown("### Assumptions")
incentive_per_order = st.sidebar.number_input(
    "Avg incentive per surge order (₹)",
    min_value=5, max_value=200, value=30, step=5,
    help="Used to translate surge-waste counts into ₹ savings estimates.",
)

st.sidebar.markdown("---")
st.sidebar.caption(
    f"Data window: {df_full['timestamp'].min():%d %b %Y} → "
    f"{df_full['timestamp'].max():%d %b %Y}"
)
st.sidebar.caption(f"{len(df_full):,} orders · {df_full['city'].nunique()} cities")

df = apply_filters(df_full, selected_cities, selected_cuisines, day_type)
if df.empty:
    st.warning("No data matches the current filters. Loosen them on the left.")
    st.stop()

waste = get_waste(df, incentive_per_order)


# ===========================================================================
# PAGE 1 — EXECUTIVE COMMAND CENTER
# ===========================================================================

def page_executive():
    st.title("Executive Command Center")
    st.caption(
        "Operational pulse of the rider network. Filter, drill, decide."
    )

    summary = quick_summary(df)

    waste_period_str = _format_inr(waste["period_waste_inr"])
    annual_str       = _format_inr(waste["annualised_waste_inr"])

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.markdown(kpi_card(
        "Total Orders",
        f"{summary['total_orders']:,}",
        f"across {summary['n_cities']} cities",
    ), unsafe_allow_html=True)
    c2.markdown(kpi_card(
        "Avg Delivery Time",
        f"{summary['avg_delivery_time']:.1f} min",
        "p90 spikes during dinner",
    ), unsafe_allow_html=True)
    c3.markdown(kpi_card(
        "Surge Activation %",
        f"{summary['surge_pct']:.1f}%",
        f"{waste['total_surge_orders']:,} surge orders",
    ), unsafe_allow_html=True)
    c4.markdown(kpi_card(
        "Surge Waste %",
        f"{waste['waste_pct_of_surge']:.1f}%",
        f"≈ {waste['total_waste_orders']:,} unjustified",
    ), unsafe_allow_html=True)
    c5.markdown(kpi_card(
        "Top Peak Window",
        top_peak_window(df).split(" ")[0],
        "Dinner — universal across cities",
    ), unsafe_allow_html=True)

    st.markdown("###")
    insight(
        f"Roughly <b>{waste['waste_pct_of_surge']:.1f}% of surge activations "
        f"({waste['total_waste_orders']:,} orders)</b> happened in city-hours where "
        f"demand sat below the city's own Q3 threshold. "
        f"At ₹{incentive_per_order}/surge order, that's about "
        f"<b>{waste_period_str}</b> in this window — projecting to "
        f"<b>{annual_str}/year</b>."
    )

    # --- Charts row 1 ---
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Hourly demand pattern")
        h = hourly_demand(df)
        fig = px.area(
            h, x="hour", y="orders",
            template="simple_white",
            color_discrete_sequence=["#3a5fcd"],
        )
        fig.update_layout(
            height=320, margin=dict(l=20, r=20, t=20, b=20),
            xaxis_title="Hour of day", yaxis_title="Orders",
            xaxis=dict(tickmode="linear", dtick=2),
        )
        fig.update_traces(fillcolor="rgba(58,95,205,0.15)", line=dict(width=2.4))
        st.plotly_chart(fig, width="stretch")

    with col2:
        st.subheader("City demand comparison")
        city_orders = df.groupby("city").size().rename("orders").reset_index() \
                        .sort_values("orders", ascending=True)
        fig = px.bar(
            city_orders, y="city", x="orders", orientation="h",
            template="simple_white",
            color="orders", color_continuous_scale="Blues",
        )
        fig.update_layout(
            height=320, margin=dict(l=20, r=20, t=20, b=20),
            coloraxis_showscale=False,
            xaxis_title="Orders", yaxis_title="",
        )
        st.plotly_chart(fig, width="stretch")

    # --- Charts row 2 ---
    col3, col4 = st.columns(2)

    with col3:
        st.subheader("Surge rate vs demand by hour")
        h = hourly_demand(df)
        surge_h = df.groupby("hour")["surge_applied"].mean().reset_index()
        surge_h["surge_pct"] = surge_h["surge_applied"] * 100
        merged = h.merge(surge_h[["hour", "surge_pct"]], on="hour")

        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=merged["hour"], y=merged["orders"],
            name="Demand (orders)",
            marker_color="rgba(58,95,205,0.55)",
        ))
        fig.add_trace(go.Scatter(
            x=merged["hour"], y=merged["surge_pct"],
            name="Surge rate (%)",
            yaxis="y2",
            line=dict(color="#e76f51", width=3),
            mode="lines+markers", marker=dict(size=7),
        ))
        fig.update_layout(
            template="simple_white",
            height=320, margin=dict(l=20, r=20, t=20, b=20),
            xaxis=dict(title="Hour of day", tickmode="linear", dtick=2),
            yaxis=dict(title="Orders"),
            yaxis2=dict(title="Surge %", overlaying="y", side="right", showgrid=False),
            legend=dict(orientation="h", y=1.12, x=0),
        )
        st.plotly_chart(fig, width="stretch")

    with col4:
        st.subheader("Top cuisines by volume")
        cu = cuisine_analysis(df)
        fig = px.bar(
            cu.sort_values("orders", ascending=True),
            y="cuisine", x="orders", orientation="h",
            template="simple_white",
            color="orders", color_continuous_scale="Teal",
        )
        fig.update_layout(
            height=320, margin=dict(l=20, r=20, t=20, b=20),
            coloraxis_showscale=False,
            xaxis_title="Orders", yaxis_title="",
        )
        st.plotly_chart(fig, width="stretch")

    # Insight callouts
    st.markdown("###")
    peak_hour = h.sort_values("orders", ascending=False).iloc[0]["hour"]
    top_city = city_orders.iloc[-1]["city"]
    insight(
        f"Dinner demand peaks at <b>{int(peak_hour):02d}:00</b> across every city. "
        f"<b>{top_city}</b> leads volume — strong candidate for first rollout of "
        "demand-triggered incentives."
    )


# ===========================================================================
# PAGE 2 — DEMAND INTELLIGENCE
# ===========================================================================

def page_demand():
    st.title("Demand Intelligence")
    st.caption("Where demand really sits — by hour, day, slot, cuisine, and city.")

    # ----- weekday x hour heatmap -----
    st.subheader("When does demand actually happen?")
    heat = weekday_hour_heatmap(df)
    fig = px.imshow(
        heat,
        labels=dict(x="Hour of day", y="Weekday", color="Orders"),
        color_continuous_scale="Blues",
        aspect="auto",
        template="simple_white",
    )
    fig.update_layout(height=340, margin=dict(l=20, r=20, t=20, b=20))
    st.plotly_chart(fig, width="stretch")

    weekend_demand = df[df.is_weekend == 1].groupby("date").size().mean()
    weekday_demand = df[df.is_weekend == 0].groupby("date").size().mean()
    delta_pct = ((weekend_demand - weekday_demand) / weekday_demand * 100) if weekday_demand else 0
    insight(
        f"Daily order volume is essentially flat across the week — weekend vs weekday "
        f"differs by only <b>{delta_pct:+.1f}%</b>. This is unusual for food delivery and "
        "warrants validation with marketing/campaign calendars."
    )

    # ----- city x hour heatmap -----
    st.subheader("City × hour demand map")
    ch = city_hourly_demand(df)
    ch_pivot = ch.pivot(index="city", columns="hour", values="orders").fillna(0)
    fig2 = px.imshow(
        ch_pivot,
        labels=dict(x="Hour of day", y="City", color="Orders"),
        color_continuous_scale="Plasma",
        aspect="auto",
        template="simple_white",
    )
    fig2.update_layout(height=340, margin=dict(l=20, r=20, t=20, b=20))
    st.plotly_chart(fig2, width="stretch")

    # ----- cuisine + meal slot -----
    colA, colB = st.columns(2)

    with colA:
        st.subheader("Cuisine performance")
        cu = cuisine_analysis(df)
        cu_display = cu.copy()
        cu_display["avg_order_value"] = cu_display["avg_order_value"].round(0)
        cu_display["avg_delivery_time"] = cu_display["avg_delivery_time"].round(1)
        cu_display["surge_rate"] = cu_display["surge_rate"].round(1)
        cu_display = cu_display.rename(columns={
            "cuisine": "Cuisine", "orders": "Orders",
            "avg_order_value": "AOV (₹)",
            "avg_delivery_time": "Delivery (min)",
            "surge_rate": "Surge %",
        })
        st.dataframe(cu_display, hide_index=True, width="stretch")

    with colB:
        st.subheader("Meal-slot demand & stress")
        ms = meal_slot_analysis(df)
        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=ms["meal_slot"].astype(str), y=ms["orders"],
            name="Orders", marker_color="#3a5fcd",
        ))
        fig.add_trace(go.Scatter(
            x=ms["meal_slot"].astype(str), y=ms["avg_delivery_time"],
            name="Avg delivery (min)", yaxis="y2",
            mode="lines+markers", line=dict(color="#e76f51", width=3),
            marker=dict(size=8),
        ))
        fig.update_layout(
            template="simple_white",
            height=360, margin=dict(l=20, r=20, t=20, b=20),
            yaxis=dict(title="Orders"),
            yaxis2=dict(title="Avg delivery (min)", overlaying="y", side="right", showgrid=False),
            legend=dict(orientation="h", y=1.1, x=0),
        )
        st.plotly_chart(fig, width="stretch")

    # ----- volatility -----
    st.subheader("City demand volatility")
    vol = city_volatility(df)
    fig = px.bar(
        vol, x="city", y="cv_pct",
        template="simple_white",
        color="cv_pct", color_continuous_scale="OrRd",
        labels={"cv_pct": "Volatility (CV %)", "city": "City"},
    )
    fig.update_layout(
        height=300, margin=dict(l=20, r=20, t=20, b=20),
        coloraxis_showscale=False,
    )
    st.plotly_chart(fig, width="stretch")

    if not vol.empty:
        top_vol = vol.iloc[0]
        insight(
            f"<b>{top_vol['city']}</b> shows the highest daily-demand volatility "
            f"({top_vol['cv_pct']:.1f}% CV). Rider staffing here is most exposed to "
            "supply-demand mismatch — top candidate for forecast-driven planning."
        )

    # ----- delivery stress -----
    st.subheader("Delivery-time stress curve")
    ds = delivery_stress(df)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=ds["hour"], y=ds["avg_delivery"], name="Avg",
        line=dict(color="#3a5fcd", width=2.5), mode="lines+markers",
    ))
    fig.add_trace(go.Scatter(
        x=ds["hour"], y=ds["p90_delivery"], name="p90",
        line=dict(color="#e76f51", width=2.5, dash="dot"), mode="lines+markers",
    ))
    fig.update_layout(
        template="simple_white",
        height=300, margin=dict(l=20, r=20, t=20, b=20),
        xaxis=dict(title="Hour of day", tickmode="linear", dtick=2),
        yaxis=dict(title="Delivery time (min)"),
        legend=dict(orientation="h", y=1.12, x=0),
    )
    st.plotly_chart(fig, width="stretch")


# ===========================================================================
# PAGE 3 — FORECAST & RECOMMENDATIONS
# ===========================================================================

def page_forecast():
    st.title("Forecast & Recommendations")
    st.caption("Next 7 days of demand, plus the operational moves that follow.")

    # ----- forecast -----
    st.subheader("7-day demand forecast")
    forecast_city = st.selectbox(
        "City",
        sorted(df_full["city"].unique()),
        index=sorted(df_full["city"].unique()).index("Bangalore")
            if "Bangalore" in df_full["city"].unique() else 0,
    )

    if not PROPHET_AVAILABLE:
        st.error(
            "Prophet is not installed in this environment. Install it with "
            "`pip install prophet` and rerun the dashboard."
        )
    else:
        try:
            with st.spinner(f"Fitting Prophet on {forecast_city}…"):
                # Use df_full (no filter) for forecasting — we need full history
                res = forecast_city_demand(df_full, forecast_city, horizon_days=7)

            hist = res["history"]
            fc = res["forecast"]

            mape_col, peak_col, h_col = st.columns(3)
            mape_col.markdown(kpi_card(
                "Holdout MAPE",
                f"{res['mape']:.1f}%",
                "14-day holdout",
            ), unsafe_allow_html=True)
            peak_col.markdown(kpi_card(
                "Forecast peak day",
                fc.loc[fc["yhat"].idxmax(), "ds"].strftime("%a %d %b"),
                f"~{fc['yhat'].max():.0f} orders",
            ), unsafe_allow_html=True)
            h_col.markdown(kpi_card(
                "Forecast horizon",
                "7 days",
                "daily granularity",
            ), unsafe_allow_html=True)

            st.markdown("###")

            fig = go.Figure()
            # history
            fig.add_trace(go.Scatter(
                x=hist["ds"], y=hist["y"],
                mode="lines", name="History",
                line=dict(color="#1c2541", width=1.8),
            ))
            # confidence band
            fig.add_trace(go.Scatter(
                x=list(fc["ds"]) + list(fc["ds"])[::-1],
                y=list(fc["yhat_upper"]) + list(fc["yhat_lower"])[::-1],
                fill="toself", fillcolor="rgba(231,111,81,0.18)",
                line=dict(width=0), name="80% interval", hoverinfo="skip",
            ))
            # forecast line
            fig.add_trace(go.Scatter(
                x=fc["ds"], y=fc["yhat"],
                mode="lines+markers", name="Forecast",
                line=dict(color="#e76f51", width=2.5),
                marker=dict(size=7),
            ))
            fig.update_layout(
                template="simple_white",
                height=420, margin=dict(l=20, r=20, t=30, b=20),
                xaxis_title="Date", yaxis_title="Orders/day",
                legend=dict(orientation="h", y=1.08, x=0),
            )
            st.plotly_chart(fig, width="stretch")

            insight(
                f"Model captures recurring weekly patterns with holdout MAPE of "
                f"<b>{res['mape']:.1f}%</b>. Use the forecast to set rider shift "
                "quotas Sunday-evening for the upcoming week, and to right-size "
                "surge thresholds dynamically."
            )

            # show table
            with st.expander("Forecast values"):
                disp = fc[["ds", "yhat", "yhat_lower", "yhat_upper"]].copy()
                disp.columns = ["Date", "Forecast", "Lower (80%)", "Upper (80%)"]
                disp[["Forecast", "Lower (80%)", "Upper (80%)"]] = \
                    disp[["Forecast", "Lower (80%)", "Upper (80%)"]].round(0)
                st.dataframe(disp, hide_index=True, width="stretch")

        except Exception as e:
            st.error(f"Forecast failed: {e}")

    # ----- recommendations -----
    st.markdown("---")
    st.subheader("Top 3 operational recommendations")

    cu = cuisine_analysis(df)
    vol = city_volatility(df)
    recs = generate_recommendations(df, waste, vol, cu)

    for rec in recs:
        complexity_class = {
            "Low": "pill-low", "Medium": "pill-med", "High": "pill-high"
        }.get(rec.complexity, "pill-low")

        st.markdown(f"""
        <div class='rec-card'>
            <h4 style='margin-top:0;'>
                <span class='rank'>{rec.rank}</span>{rec.title}
            </h4>
            <p style='margin-bottom:0.6rem;'>
                <span class='pill {complexity_class}'>Complexity: {rec.complexity}</span>
                <span class='pill pill-low'>TTV: {rec.time_to_value}</span>
                <span class='pill pill-low'>Owner: {rec.owner_hint}</span>
            </p>
            <p><b>Problem.</b> {rec.problem}</p>
            <p><b>Evidence.</b> {rec.evidence}</p>
            <p><b>Recommendation.</b> {rec.recommendation}</p>
            <p style='margin-bottom:0;'><b>Expected impact.</b> {rec.expected_impact}</p>
        </div>
        """, unsafe_allow_html=True)

    # surge waste detail
    st.markdown("---")
    st.subheader("Surge waste — by city")
    waste_by_city = surge_waste_by_city(waste)
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=waste_by_city["city"], y=waste_by_city["justified"],
        name="Justified surge", marker_color="#2e8b57",
    ))
    fig.add_trace(go.Bar(
        x=waste_by_city["city"], y=waste_by_city["potential_waste"],
        name="Potential waste", marker_color="#f4a261",
    ))
    fig.add_trace(go.Bar(
        x=waste_by_city["city"], y=waste_by_city["clear_waste"],
        name="Clear waste", marker_color="#e76f51",
    ))
    fig.update_layout(
        barmode="stack", template="simple_white",
        height=340, margin=dict(l=20, r=20, t=20, b=20),
        xaxis_title="", yaxis_title="Surge orders",
        legend=dict(orientation="h", y=1.1, x=0),
    )
    st.plotly_chart(fig, width="stretch")


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------

if page == "Executive Command Center":
    page_executive()
elif page == "Demand Intelligence":
    page_demand()
else:
    page_forecast()

st.markdown("---")
st.caption(
    "DemandPulse AI · MVP build · Adaptive Rider Incentive Intelligence · "
    f"Showing {len(df):,} of {len(df_full):,} orders after filters."
)
