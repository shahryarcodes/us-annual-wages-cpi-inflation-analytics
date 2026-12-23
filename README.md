# Are U.S. Wages Keeping Up With Inflation? (2012–2022)

Rising salaries on paper often tell an incomplete story. Between 2012 and 2022, average annual wages in the United States climbed steadily in nominal terms, yet sharp post-pandemic price surges raised a fundamental economic question: **did American workers actually gain purchasing power, or did inflation quietly erode their paychecks?**

This application answers that question. By combining **Organisation for Economic Co-operation and Development (OECD)** annual wage data with **U.S. Bureau of Labor Statistics (BLS)** Consumer Price Index (`CPI-U`) records inside **Snowflake**, the system deflates raw salaries into constant 2012 dollars, measures annual real wage gaps, tests how many years wages lag behind inflation spikes, and projects 12-month consumer price trajectories.

---

## Interactive Walkthrough & Visuals

### Live Dashboard Demo
[demo_walkthrough.webm](https://github.com/user-attachments/assets/5b1a57b8-a0ab-42d0-b1dc-fa42fd267c27)

### Executive Summary & KPI Overview
![Executive Summary and KPI Strip](assets/dashboard.png)

### Nominal Growth vs. Real Buying Power
When nominal wages are stripped of inflation using a 2012 CPI baseline, the widening gap between paycheck growth and actual purchasing power becomes immediately visible—particularly during the 2021–2022 inflation surge, where living costs outpaced compensation growth.

| Nominal vs. Inflation-Adjusted Salary | Annual Real Wage Growth Gap |
| :---: | :---: |
| ![Nominal vs Real](assets/chart1_nominal_vs_real.png) | ![Growth Gap](assets/chart2_growth_gap.png) |

### The Rate Race & Historical Breakdown
Comparing year-over-year percentage changes side by side highlights the exact inflection points where consumer inflation crossed above annual wage increases, turning net real wage growth negative.

| Wage Growth vs. Inflation Rate Race | Annual Wage & Inflation Breakdown |
| :---: | :---: |
| ![Rate Race](assets/chart3_rate_race.png) | ![Summary Table](assets/wage_and_inflation_table.png) |

### Salary Adjustment Delay & 12-Month Inflation Outlook
To move beyond historical reporting, the analytical layer evaluates cross-correlations across `0`, `1`, and `2`-year offsets to measure how rapidly aggregate wages respond to price shocks, alongside an additive exponential trend forecast projecting monthly CPI 12 months ahead with a 95% prediction interval.

| Wage Adjustment Delay (Cross-Correlation) | 12-Month CPI Outlook (95% Interval) |
| :---: | :---: |
| ![Wage Delay](assets/tab2_wage_adjustment_delay.png) | ![12-Month CPI Forecast](assets/tab2_12m_cpi.png) |

---

## How the Pipeline Works

The architecture separates warehouse-level data transformations from statistical modeling and presentation:

1. **Warehouse Ingestion & Window Transformations (`sql/real_wage_metrics.sql`):** Raw OECD wage series and BLS monthly CPI tables are ingested from the Snowflake Marketplace into `WAGES_CPI.DATA`. An analytical view (`VW_REAL_WAGES_CPI_ANALYSIS`) uses `FIRST_VALUE()` to anchor 2012 base-year purchasing power and `LAG()` window functions to compute year-over-year percentage changes and net real growth deltas without self-joins.
2. **Econometric Engine & Interactive Interface (`src/streamlit_app.py`):** A dual-mode Streamlit and Plotly application connects directly to Snowflake via Snowpark (with automatic fallback to local CSV snapshots in `data/`). It executes Pearson correlation lag tests (`scipy.stats`) and fits Holt's additive linear trend exponential smoothing (`statsmodels`) to generate 12-month CPI projections with `±1.96σ` confidence bounds.

---

## Running the Project Locally

Clone the repository and install the required Python packages:

```bash
git clone https://github.com/shahryarcodes/us-annual-wages-cpi-inflation-analytics.git
cd us-annual-wages-cpi-inflation-analytics
pip install -r requirements.txt
```

To launch the dashboard using the included offline data snapshots (`data/annual_wages_cpi.csv` and `data/monthly_cpi.csv`), run:

```bash
streamlit run src/streamlit_app.py
```

To connect directly to your live Snowflake warehouse instead, set your environment variables before launching:

```powershell
$env:SNOWFLAKE_ACCOUNT="your_account_id"
$env:SNOWFLAKE_USER="your_username"
$env:SNOWFLAKE_PASSWORD="your_password"
streamlit run src/streamlit_app.py
```

---

## Data Sources & Attribution

* **Primary Datasets:** Organisation for Economic Co-operation and Development (OECD) Average Annual Wages; U.S. Bureau of Labor Statistics (BLS) Consumer Price Index for All Urban Consumers (`CPI-U`).
* **Attribution:** The initial Snowflake Marketplace ingestion workflow was inspired by the Snowflake Data Engineering curriculum and independently extended with SQL window-function analytical views, Pearson cross-correlation lag modeling, exponential smoothing forecasts, and an interactive Plotly executive dashboard.
