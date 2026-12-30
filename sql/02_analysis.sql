-- =====================================================================
-- Analysis queries. Each block: @query (export name) and @question.
-- =====================================================================
SET schema 'warehouse';

-- @query: q01_national_trend
-- @question: How have Medicare inpatient volume and payment moved over twelve years?
SELECT year,
       count(DISTINCT provider_ccn)                                    AS hospitals,
       sum(discharges)                                                 AS discharges,
       round(sum(total_medicare_payment) / 1e9, 1)                     AS medicare_payment_bn,
       round(sum(total_medicare_payment) / sum(discharges), 0)         AS payment_per_discharge,
       round(sum(total_charge) / sum(discharges), 0)                   AS charge_per_discharge,
       round(sum(total_charge) / sum(total_medicare_payment), 2)       AS charge_to_payment
FROM v_drg GROUP BY 1 ORDER BY 1;

-- @query: q02_top_drgs
-- @question: Which DRGs carry the most Medicare inpatient spend in the latest year?
SELECT drg_code, drg_desc, severity,
       sum(discharges)                                                 AS discharges,
       round(sum(total_medicare_payment) / 1e9, 2)                     AS medicare_bn,
       round(sum(total_medicare_payment) * 100.0
             / (SELECT sum(total_medicare_payment) FROM v_drg WHERE year = 2024), 1) AS share_pct,
       round(sum(total_medicare_payment) / sum(discharges), 0)         AS payment_per_discharge,
       round(sum(total_charge) / sum(total_medicare_payment), 2)       AS charge_to_payment
FROM v_drg WHERE year = 2024
GROUP BY 1, 2, 3 ORDER BY medicare_bn DESC LIMIT 15;

-- @query: q03_drg_markup
-- @question: Which DRGs are billed furthest above what Medicare pays?
SELECT drg_code, drg_desc, sum(discharges) AS discharges,
       round(sum(total_charge) / sum(total_medicare_payment), 2)       AS charge_to_payment,
       round(sum(total_charge) / sum(discharges), 0)                   AS charge_per_discharge,
       round(sum(total_medicare_payment) / sum(discharges), 0)         AS medicare_per_discharge
FROM v_drg WHERE year = 2024
GROUP BY 1, 2 HAVING sum(discharges) >= 10000
ORDER BY charge_to_payment DESC LIMIT 15;

-- @query: q04_state_comparison
-- @question: How do states compare on volume, payment per discharge and billing markup?
SELECT state, region,
       count(DISTINCT provider_ccn)                                    AS hospitals,
       sum(discharges)                                                 AS discharges,
       round(sum(total_medicare_payment) / sum(discharges), 0)         AS payment_per_discharge,
       round(sum(total_charge) / sum(total_medicare_payment), 2)       AS charge_to_payment
FROM v_drg WHERE year = 2024
GROUP BY 1, 2 ORDER BY discharges DESC LIMIT 15;

-- @query: q05_urban_rural
-- @question: Do rural hospitals get paid differently for the same book of DRGs?
SELECT urban_rural,
       count(DISTINCT provider_ccn)                                    AS hospitals,
       sum(discharges)                                                 AS discharges,
       round(sum(total_medicare_payment) / sum(discharges), 0)         AS payment_per_discharge,
       round(sum(total_charge) / sum(total_medicare_payment), 2)       AS charge_to_payment,
       round(avg(charge_to_medicare_ratio), 2)                         AS avg_provider_markup
FROM v_drg WHERE year = 2024 GROUP BY 1;

-- @query: q06_provider_concentration
-- @question: How concentrated is Medicare inpatient spend across hospitals?
WITH p AS (
    SELECT provider_ccn, sum(total_medicare_payment) AS pay
    FROM v_drg WHERE year = 2024 GROUP BY 1
), ranked AS (
    SELECT pay, ntile(100) OVER (ORDER BY pay DESC) AS pct_bucket FROM p
)
SELECT 'top 1% of hospitals'  AS segment, round(sum(CASE WHEN pct_bucket = 1 THEN pay END) / sum(pay) * 100, 1) AS share_pct FROM ranked
UNION ALL
SELECT 'top 5% of hospitals',  round(sum(CASE WHEN pct_bucket <= 5 THEN pay END) / sum(pay) * 100, 1) FROM ranked
UNION ALL
SELECT 'top 10% of hospitals', round(sum(CASE WHEN pct_bucket <= 10 THEN pay END) / sum(pay) * 100, 1) FROM ranked;

-- @query: q07_severity
-- @question: How much does case severity move payment and markup?
SELECT severity,
       sum(discharges)                                                 AS discharges,
       round(sum(total_medicare_payment) / sum(discharges), 0)         AS payment_per_discharge,
       round(sum(total_charge) / sum(total_medicare_payment), 2)       AS charge_to_payment
FROM v_drg WHERE year = 2024 GROUP BY 1 ORDER BY payment_per_discharge DESC;

-- @query: q08_drg_growth
-- @question: Which DRGs grew or shrank fastest between 2023 and 2024?
WITH y AS (
    SELECT drg_code, drg_desc,
           sum(CASE WHEN year = 2023 THEN discharges END) AS d23,
           sum(CASE WHEN year = 2024 THEN discharges END) AS d24
    FROM v_drg WHERE year IN (2023, 2024) GROUP BY 1, 2
)
SELECT drg_code, drg_desc, d23, d24,
       round((d24 - d23) * 100.0 / NULLIF(d23, 0), 1) AS change_pct
FROM y WHERE d23 >= 20000 AND d24 IS NOT NULL
ORDER BY change_pct DESC LIMIT 10;

-- @query: q09_extreme_markup
-- @question: Which hospitals bill the largest multiple of what Medicare pays?
SELECT provider_ccn, provider_name, state, urban_rural,
       sum(discharges)                                                 AS discharges,
       round(sum(total_charge) / sum(total_medicare_payment), 2)       AS charge_to_payment,
       round(sum(total_medicare_payment) / 1e6, 1)                     AS medicare_mm
FROM v_drg WHERE year = 2024
GROUP BY 1, 2, 3, 4 HAVING sum(discharges) >= 1000
ORDER BY charge_to_payment DESC LIMIT 15;

-- @query: q10_covid_recovery
-- @question: Which states have not recovered their 2019 inpatient volume?
WITH s AS (
    SELECT state,
           sum(CASE WHEN year = 2019 THEN discharges END) AS d19,
           sum(CASE WHEN year = 2020 THEN discharges END) AS d20,
           sum(CASE WHEN year = 2024 THEN discharges END) AS d24
    FROM v_drg WHERE year IN (2019, 2020, 2024) GROUP BY 1
)
SELECT state, d19, d20, d24,
       round((d24 - d19) * 100.0 / NULLIF(d19, 0), 1) AS change_vs_2019_pct
FROM s WHERE d19 > 100000 ORDER BY change_vs_2019_pct LIMIT 12;

-- @query: qc01_integrity
-- @question: Does the fact keep every source row, and are the keys unique?
SELECT (SELECT count(*) FROM clean_drg)                            AS source_rows,
       (SELECT count(*) FROM fact_drg_payment)                     AS fact_rows,
       (SELECT count(*) FROM fact_drg_payment) - (SELECT count(*) FROM clean_drg) AS difference,
       (SELECT count(DISTINCT provider_key) FROM dim_provider)     AS provider_keys,
       (SELECT count(DISTINCT drg_key) FROM dim_drg)               AS drg_keys,
       (SELECT count(DISTINCT year_key) FROM dim_year)             AS years;

-- @query: qc02_ranges
-- @question: Are there impossible values left?
SELECT count(*) FILTER (WHERE discharges <= 0)                     AS non_positive_discharges,
       count(*) FILTER (WHERE avg_charge <= 0)                     AS non_positive_charge,
       count(*) FILTER (WHERE avg_medicare_payment <= 0)           AS non_positive_payment,
       count(*) FILTER (WHERE charge_to_medicare_ratio < 1)        AS charge_below_payment,
       count(*) FILTER (WHERE drg_code IS NULL OR drg_code = '')   AS missing_drg
FROM v_drg;
