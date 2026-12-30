-- =====================================================================
-- Star schema for the Medicare inpatient DRG warehouse (DuckDB).
-- Grain of the fact: one provider (CCN) x one DRG x one discharge year.
-- =====================================================================
CREATE SCHEMA IF NOT EXISTS warehouse;
SET schema 'warehouse';

-- Providers are described by their most recent year's attributes, so a
-- hospital that changed name or address does not split into two rows.
CREATE OR REPLACE TABLE dim_provider AS
WITH latest AS (
    SELECT provider_ccn, provider_name, city, state, state_fips, zip5, ruca, urban_rural,
           row_number() OVER (PARTITION BY provider_ccn ORDER BY discharge_year DESC) AS rn
    FROM clean_drg
)
SELECT row_number() OVER (ORDER BY provider_ccn) AS provider_key,
       provider_ccn, provider_name, city, state, state_fips, zip5, ruca, urban_rural,
       CASE
           WHEN state IN ('CT','ME','MA','NH','RI','VT','NJ','NY','PA') THEN 'Northeast'
           WHEN state IN ('IL','IN','MI','OH','WI','IA','KS','MN','MO','NE','ND','SD') THEN 'Midwest'
           WHEN state IN ('DE','FL','GA','MD','NC','SC','VA','DC','WV','AL','KY','MS','TN','AR','LA','OK','TX') THEN 'South'
           WHEN state IN ('AZ','CO','ID','MT','NV','NM','UT','WY','AK','CA','HI','OR','WA') THEN 'West'
           ELSE 'Other/territory' END AS region
FROM latest WHERE rn = 1;

-- DRG descriptions can change between years; the most recent wording wins.
CREATE OR REPLACE TABLE dim_drg AS
WITH latest AS (
    SELECT drg_code, drg_desc, severity,
           row_number() OVER (PARTITION BY drg_code ORDER BY discharge_year DESC) AS rn
    FROM clean_drg
)
SELECT row_number() OVER (ORDER BY drg_code) AS drg_key, drg_code, drg_desc, severity
FROM latest WHERE rn = 1;

CREATE OR REPLACE TABLE dim_year AS
SELECT DISTINCT discharge_year AS year_key, discharge_year AS year
FROM clean_drg;

CREATE OR REPLACE TABLE fact_drg_payment AS
SELECT
    p.provider_key, d.drg_key, y.year_key,
    f.discharges,
    f.avg_charge, f.avg_total_payment, f.avg_medicare_payment,
    f.total_charge, f.total_payment, f.total_medicare_payment,
    f.charge_to_medicare_ratio
FROM clean_drg f
JOIN dim_provider p ON p.provider_ccn = f.provider_ccn
JOIN dim_drg d      ON d.drg_code = f.drg_code
JOIN dim_year y     ON y.year_key = f.discharge_year;

CREATE OR REPLACE VIEW v_drg AS
SELECT f.*, p.provider_ccn, p.provider_name, p.city, p.state, p.region, p.urban_rural,
       d.drg_code, d.drg_desc, d.severity, y.year
FROM fact_drg_payment f
JOIN dim_provider p ON p.provider_key = f.provider_key
JOIN dim_drg d      ON d.drg_key = f.drg_key
JOIN dim_year y     ON y.year_key = f.year_key;
