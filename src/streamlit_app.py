import os
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from scipy.stats import pearsonr
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from snowflake.snowpark import Session

# 1. Page Configuration
st.set_page_config(
    page_title="Are U.S. Wages Keeping Up With Inflation?",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.title("Are U.S. Wages Keeping Up With Inflation? (2012–2022)")
st.markdown(
    "An empirical comparison of **nominal average annual wages** against the **Consumer Price Index (CPI)** "
    "to measure real changes in worker purchasing power."
)

# 2. Load Data (Live Snowflake Warehouse or Local CSV Snapshot)
@st.cache_data
def load_data():
    try:
        connection_params = {
            "account": os.environ["SNOWFLAKE_ACCOUNT"],
            "user": os.environ["SNOWFLAKE_USER"],
            "password": os.environ["SNOWFLAKE_PASSWORD"],
            "role": "ACCOUNTADMIN",
            "warehouse": "COMPUTE_WH",
            "database": "WAGES_CPI",
            "schema": "DATA"
        }
        session = Session.builder.configs(connection_params).create()
        annual = session.sql("SELECT * FROM REAL_WAGES_CPI_ANALYSIS ORDER BY YEAR").to_pandas()
        monthly = session.sql("SELECT * FROM MONTHLY_CPI_USA ORDER BY MONTH").to_pandas()
        return annual, monthly
    except Exception:
        annual = pd.read_csv("data/real_wages_cpi.csv")
        monthly = pd.read_csv("data/monthly_cpi.csv")
        return annual, monthly

annual_df, monthly_df = load_data()
annual_df["YEAR_NUM"] = pd.to_datetime(annual_df["YEAR"]).dt.year
monthly_df["MONTH"] = pd.to_datetime(monthly_df["MONTH"])

# 3. Clean Interactive Period Filter
min_yr, max_yr = int(annual_df["YEAR_NUM"].min()), int(annual_df["YEAR_NUM"].max())
selected_years = st.slider(
    "Select Analysis Period",
    min_value=min_yr,
    max_value=max_yr,
    value=(min_yr, max_yr)
)

filtered_df = annual_df[
    (annual_df["YEAR_NUM"] >= selected_years[0]) &
    (annual_df["YEAR_NUM"] <= selected_years[1])
].copy()

# 4. Executive Tabs
tab1, tab2 = st.tabs([
    "Purchasing Power Overview",
    "Wage Adjustment Delay & 12-Month Outlook"
])

# --- TAB 1: PURCHASING POWER OVERVIEW ---
with tab1:
    start_row = filtered_df.iloc[0]
    end_row = filtered_df.iloc[-1]
    end_yr = int(end_row["YEAR_NUM"])

    # Automatic Plain-English Key Takeaway
    real_diff = end_row["REAL_WAGE_2012_USD"] - start_row["REAL_WAGE_2012_USD"]
    direction = "gained" if real_diff >= 0 else "lost"
    verdict = "Yes — cumulative wage growth outpaced inflation." if real_diff >= 0 else "No — inflation outpaced cumulative wage growth."
    st.info(f"**Bottom Line ({selected_years[0]}–{end_yr}): {verdict}** Real buying power changed by **${real_diff:+,.0f}** in constant 2012 dollars.")

    c1, c2, c3, c4 = st.columns(4)
    
    
    c1.metric(
        label=f"Average Annual Salary ({end_yr})",
        value=f"${end_row['NOMINAL_ANNUAL_WAGE']:,.0f}",
        delta=f"{end_row['YOY_NOMINAL_WAGE_PCT']:+.2f}% vs prior year" if pd.notna(end_row['YOY_NOMINAL_WAGE_PCT']) else None
    )
    c2.metric(
        label=f"Real Buying Power ({end_yr} in 2012 Dollars)",
        value=f"${end_row['REAL_WAGE_2012_USD']:,.0f}",
        delta=f"{end_row['NET_PURCHASING_POWER_GROWTH_PCT']:+.2f}% after inflation" if pd.notna(end_row['NET_PURCHASING_POWER_GROWTH_PCT']) else None
    )
    c3.metric(
        label=f"Consumer Price Index ({end_yr})",
        value=f"{end_row['CPI']:.1f}",
        delta=f"{end_row['YOY_CPI_INFLATION_PCT']:+.2f}% annual price change" if pd.notna(end_row['YOY_CPI_INFLATION_PCT']) else None,
        delta_color="inverse"
    )
    
    beats = int((filtered_df["NET_PURCHASING_POWER_GROWTH_PCT"] > 0).sum())
    total_yrs = int(filtered_df["NET_PURCHASING_POWER_GROWTH_PCT"].notna().sum())
    c4.metric("Years Wages Beat Inflation", f"{beats} of {total_yrs} yrs" if total_yrs > 0 else "—")

    st.subheader("Paycheck on Paper vs. Real Buying Power")
    fig_wages = go.Figure()
    fig_wages.add_trace(go.Scatter(
        x=filtered_df["YEAR_NUM"],
        y=filtered_df["NOMINAL_ANNUAL_WAGE"],
        mode="lines+markers",
        name="Paycheck on Paper (Nominal USD)",
        line=dict(width=3, color="#1D4ED8"),
        marker=dict(size=7)
    ))
    fig_wages.add_trace(go.Scatter(
        x=filtered_df["YEAR_NUM"],
        y=filtered_df["REAL_WAGE_2012_USD"],
        mode="lines+markers",
        name="Real Buying Power (Constant 2012 USD)",
        line=dict(width=3, color="#059669"),
        marker=dict(size=7)
    ))
    fig_wages.update_layout(
        xaxis=dict(title="Year", tickmode="linear", dtick=1),
        yaxis=dict(title="Annual Salary (USD)", tickprefix="$", separatethousands=True),
        hovermode="x unified",
        margin=dict(t=30, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    st.plotly_chart(fig_wages, use_container_width=True)

    st.subheader("Annual Real Wage Growth Gap (Percentage Points)")
    gap_df = filtered_df.dropna(subset=["NET_PURCHASING_POWER_GROWTH_PCT"]).copy()
    colors = np.where(gap_df["NET_PURCHASING_POWER_GROWTH_PCT"] >= 0, "#059669", "#DC2626")
    fig_gap = go.Figure(go.Bar(x=gap_df["YEAR_NUM"], y=gap_df["NET_PURCHASING_POWER_GROWTH_PCT"], marker_color=colors))
    fig_gap.add_hline(y=0, line_color="#64748B")
    st.plotly_chart(fig_gap, use_container_width=True)

    st.subheader("Year-over-Year Rate Race: Wage Growth vs. Inflation (%)")
    yoy_df = filtered_df.dropna(subset=["YOY_NOMINAL_WAGE_PCT", "YOY_CPI_INFLATION_PCT"])
    fig_yoy = px.line(yoy_df, x="YEAR_NUM", y=["YOY_NOMINAL_WAGE_PCT", "YOY_CPI_INFLATION_PCT"], markers=True)
    st.plotly_chart(fig_yoy, use_container_width=True)


    st.subheader("Annual Wage & Inflation Summary Table")
    table_df = filtered_df[[
        "YEAR_NUM",
        "NOMINAL_ANNUAL_WAGE",
        "REAL_WAGE_2012_USD",
        "CPI",
        "YOY_NOMINAL_WAGE_PCT",
        "YOY_CPI_INFLATION_PCT",
        "NET_PURCHASING_POWER_GROWTH_PCT"
    ]].rename(columns={
        "YEAR_NUM": "Year",
        "NOMINAL_ANNUAL_WAGE": "Nominal Salary",
        "REAL_WAGE_2012_USD": "Real Buying Power (2012 $)",
        "CPI": "Price Index (CPI)",
        "YOY_NOMINAL_WAGE_PCT": "Salary Growth",
        "YOY_CPI_INFLATION_PCT": "Inflation Rate",
        "NET_PURCHASING_POWER_GROWTH_PCT": "Net Real Gain / Loss"
    })

    st.dataframe(
        table_df.style.format({
            "Nominal Salary": "${:,.0f}",
            "Real Buying Power (2012 $)": "${:,.0f}",
            "Price Index (CPI)": "{:.1f}",
            "Salary Growth": "{:+.2f}%",
            "Inflation Rate": "{:+.2f}%",
            "Net Real Gain / Loss": "{:+.2f}%"
        }, na_rep="—"),
        use_container_width=True,
        hide_index=True
    )

# --- TAB 2: WAGE ADJUSTMENT DELAY & 12-MONTH OUTLOOK ---
with tab2:
    st.subheader("How Quickly Do Salaries Respond to Rising Prices?")
    st.markdown("Measures how strongly annual price inflation aligns with salary increases in the same year, 1 year later, or 2 years later.")

    valid = annual_df.dropna(subset=["YOY_CPI_INFLATION_PCT", "YOY_NOMINAL_WAGE_PCT"]).copy()
    lag_rows = []

    for lag in range(3):
        pair = pd.DataFrame({
            "cpi": valid["YOY_CPI_INFLATION_PCT"],
            "wage": valid["YOY_NOMINAL_WAGE_PCT"].shift(-lag)
        }).dropna()

        if len(pair) >= 4:
            r, p = pearsonr(pair["cpi"], pair["wage"])
            strength = "Strong" if abs(r) >= 0.7 else ("Moderate" if abs(r) >= 0.4 else "Weak")
            lag_rows.append({
                "Adjustment Window": "Same Year" if lag == 0 else f"{lag} Year{'s' if lag > 1 else ''} Later",
                "Pearson Correlation (r)": round(float(r), 2),
                "Relationship Strength": strength,
                "Statistically Reliable": "Yes" if p < 0.05 else "No"
            })

    lag_df = pd.DataFrame(lag_rows)
    col_tbl, col_bar = st.columns([1.15, 1])
    with col_tbl:
        st.dataframe(lag_df, use_container_width=True, hide_index=True)
    with col_bar:
        fig_lag = px.bar(
            lag_df,
            x="Adjustment Window",
            y="Pearson Correlation (r)",
            text="Pearson Correlation (r)",
            color="Pearson Correlation (r)",
            color_continuous_scale="Blues"
        )
        fig_lag.update_traces(textposition="outside")
        fig_lag.update_layout(
            coloraxis_showscale=False,
            yaxis=dict(range=[0, 1.15]),
            margin=dict(t=20, b=20)
        )
        st.plotly_chart(fig_lag, use_container_width=True)

    st.subheader("12-Month Consumer Price Index (CPI) Outlook")
    st.markdown("Projected monthly cost-of-living index over the next 12 months based on historical trend momentum, including a 95% expected range.")

    cpi_series = monthly_df.set_index("MONTH")["AVG_CPI"].asfreq("MS").interpolate()
    model = ExponentialSmoothing(cpi_series, trend="add", seasonal=None).fit(optimized=True)
    forecast = model.forecast(12)
    std_err = float(np.std(model.resid))

    recent_cpi = cpi_series.iloc[-48:]
    fig_fc = go.Figure()
    fig_fc.add_trace(go.Scatter(
        x=recent_cpi.index,
        y=recent_cpi.values,
        mode="lines",
        name="Historical Price Index",
        line=dict(width=2.5, color="#0F172A")
    ))
    fig_fc.add_trace(go.Scatter(
        x=forecast.index,
        y=forecast.values,
        mode="lines+markers",
        name="12-Month Forecast",
        line=dict(width=3, dash="dash", color="#DC2626")
    ))
    fig_fc.add_trace(go.Scatter(
        x=list(forecast.index) + list(forecast.index[::-1]),
        y=list(forecast + 1.96 * std_err) + list((forecast - 1.96 * std_err)[::-1]),
        fill="toself",
        fillcolor="rgba(220, 38, 38, 0.14)",
        line=dict(color="rgba(255,255,255,0)"),
        name="95% Expected Range"
    ))
    fig_fc.update_layout(
        xaxis_title="Month",
        yaxis_title="Consumer Price Index (CPI)",
        hovermode="x unified",
        margin=dict(t=30, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    st.plotly_chart(fig_fc, use_container_width=True)

    st.divider()
    st.caption("**Data Sources:** OECD Average Annual Wages; U.S. Bureau of Labor Statistics (BLS) Consumer Price Index (CPI-U).")
    with st.expander("Methodology & Statistical Notes"):
        st.markdown(
        "* **Real Wage Deflation:** Converts nominal salaries to constant 2012 USD using `Nominal * (CPI_2012 / CPI_t)`.\n"
        "* **Net Real Gap:** Computed as `YoY Wage Growth (%) - YoY CPI Inflation (%)`.\n"
        "* **Forecasting:** Uses Holt's additive linear trend exponential smoothing with a 95% prediction interval (`± 1.96 * residual std`)."
        )

