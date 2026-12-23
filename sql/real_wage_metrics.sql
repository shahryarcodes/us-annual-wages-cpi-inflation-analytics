
-- 1. ENVIRONMENT SETUP
USE ROLE accountadmin;
CREATE WAREHOUSE IF NOT EXISTS compute_wh;
USE WAREHOUSE compute_wh;
CREATE OR REPLACE DATABASE wages_cpi;
CREATE OR REPLACE SCHEMA data;
USE DATABASE wages_cpi;
USE SCHEMA data;

--2. INGEST & TRANSFORM RAW MARKETPLACE DATA INTO BASE TABLES
-- Table 1: Average US Annual Wages and CPI, between 2012 and 2022
 CREATE OR REPLACE TABLE annual_wages_cpi_usa AS
SELECT
  DATE_TRUNC('year', oecd_timeseries.date) AS year,
  ROUND(
    AVG(
      CASE 
        WHEN oecd_attributes.variable_name ILIKE '%annual wages%' THEN oecd_timeseries.value
        ELSE NULL 
      END
    )
  ) AS avg_annual_wages,
  ROUND(
    AVG(
      CASE 
        WHEN bureau_of_labor_statistics_price_attributes.variable_name ILIKE '%CPI%' THEN bureau_of_labor_statistics_price_timeseries.value
        ELSE NULL 
      END
    )
  ) AS cpi
FROM
  SNOWFLAKE_CURATED_DATA_FREE.PUBLIC_DATA_FREE.OECD_TIMESERIES oecd_timeseries
JOIN 
  SNOWFLAKE_CURATED_DATA_FREE.PUBLIC_DATA_FREE.OECD_ATTRIBUTES oecd_attributes
  ON oecd_timeseries.variable = oecd_attributes.variable
LEFT JOIN 
  SNOWFLAKE_CURATED_DATA_FREE.PUBLIC_DATA_FREE.BUREAU_OF_LABOR_STATISTICS_PRICE_TIMESERIES bureau_of_labor_statistics_price_timeseries
  ON DATE_TRUNC('year', oecd_timeseries.date) = DATE_TRUNC('year', bureau_of_labor_statistics_price_timeseries.date)
  AND bureau_of_labor_statistics_price_timeseries.geo_id = 'country/USA'
LEFT JOIN 
  SNOWFLAKE_CURATED_DATA_FREE.PUBLIC_DATA_FREE.BUREAU_OF_LABOR_STATISTICS_PRICE_ATTRIBUTES bureau_of_labor_statistics_price_attributes
  ON bureau_of_labor_statistics_price_timeseries.variable = bureau_of_labor_statistics_price_attributes.variable
WHERE
  (oecd_attributes.variable_name ILIKE '%annual wages%' 
  OR bureau_of_labor_statistics_price_attributes.variable_name ILIKE '%CPI%')
  AND oecd_timeseries.geo_id = 'country/USA'
  AND DATE_TRUNC('year', oecd_timeseries.date) BETWEEN '2012-01-01' AND '2022-12-31'
GROUP BY
  year
ORDER BY
  year; 

  
-- Table 2: Monthly US CPI over the last 3 years
 CREATE OR REPLACE TABLE monthly_cpi_usa AS
SELECT
  DATE_TRUNC('month', bureau_of_labor_statistics_price_timeseries.date) AS month,
  ROUND(
    AVG(
      CASE 
        WHEN bureau_of_labor_statistics_price_attributes.variable_name ILIKE '%CPI%' THEN bureau_of_labor_statistics_price_timeseries.value
        ELSE NULL 
      END
    ), 1
  ) AS avg_cpi
FROM
  SNOWFLAKE_CURATED_DATA_FREE.PUBLIC_DATA_FREE.BUREAU_OF_LABOR_STATISTICS_PRICE_TIMESERIES bureau_of_labor_statistics_price_timeseries
JOIN 
  SNOWFLAKE_CURATED_DATA_FREE.PUBLIC_DATA_FREE.BUREAU_OF_LABOR_STATISTICS_PRICE_ATTRIBUTES bureau_of_labor_statistics_price_attributes 
  ON bureau_of_labor_statistics_price_timeseries.variable = bureau_of_labor_statistics_price_attributes.variable
WHERE
  bureau_of_labor_statistics_price_attributes.variable_name ILIKE '%CPI%'
  AND bureau_of_labor_statistics_price_timeseries.geo_id = 'country/USA'
  AND DATE_TRUNC('month', bureau_of_labor_statistics_price_timeseries.date) BETWEEN DATEADD(year, -3, CURRENT_DATE) AND CURRENT_DATE
GROUP BY
  month
ORDER BY
  month;
  
-- 3. ANALYTICAL VIEW: REAL PURCHASING POWER & YOY METRICS
CREATE OR REPLACE VIEW Real_WAGES_CPI_ANALYSIS AS
WITH base_annual AS (
    SELECT
        year,
        avg_annual_wages AS nominal_annual_wage,
        cpi,
        FIRST_VALUE(cpi) OVER (ORDER BY year ASC) AS base_cpi_2012,
        LAG(avg_annual_wages, 1) OVER (ORDER BY year ASC) AS prev_year_wage,
        LAG(cpi, 1) OVER (ORDER BY year ASC) AS prev_year_cpi
    FROM annual_wages_cpi_usa
    WHERE year IS NOT NULL
)
SELECT
    year,
    nominal_annual_wage,
    cpi,
    ROUND(nominal_annual_wage * (base_cpi_2012 / NULLIF(cpi, 0)), 2) AS real_wage_2012_usd,
    ROUND(((nominal_annual_wage - prev_year_wage) / NULLIF(prev_year_wage, 0)) * 100, 2) AS yoy_nominal_wage_pct,
    ROUND(((cpi - prev_year_cpi) / NULLIF(prev_year_cpi, 0)) * 100, 2) AS yoy_cpi_inflation_pct,
    ROUND(
        (((nominal_annual_wage - prev_year_wage) / NULLIF(prev_year_wage, 0)) -
         ((cpi - prev_year_cpi) / NULLIF(prev_year_cpi, 0))) * 100, 2
    ) AS net_purchasing_power_growth_pct
FROM base_annual
ORDER BY year;

