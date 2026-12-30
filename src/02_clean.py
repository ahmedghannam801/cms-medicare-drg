"""
02 - Clean the CMS inpatient DRG files into one typed table.

Source : data.cms.gov "Medicare Inpatient Hospitals - by Provider and Service",
         one CSV per discharge year 2013-2024 (12 files, 2,131,132 rows,
         79.4m discharges, 527 MB of CSV).
Decisions:
  * five of the twelve files contain a handful of bytes that are not valid
    UTF-8 (an accented provider name); they are transcoded once, with the
    invalid bytes replaced, rather than dropping the row
  * money columns are averages per discharge, so totals are derived as
    average x discharges and are never summed across providers directly
  * RUCA 1-3 = urban, 4-10 = rural (the CMS convention)
  * severity is parsed from the DRG description: WITH MCC / WITH CC /
    WITHOUT CC/MCC
Output : data/clean/drg.parquet
"""
import pathlib
import duckdb

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
CLEAN.mkdir(parents=True, exist_ok=True)

SQL = """
CREATE OR REPLACE TABLE drg AS
SELECT
    CAST(substr(Rndrng_Prvdr_CCN, 1, 6) AS VARCHAR)              AS provider_ccn,
    trim(Rndrng_Prvdr_Org_Name)                                   AS provider_name,
    trim(Rndrng_Prvdr_City)                                       AS city,
    upper(trim(Rndrng_Prvdr_State_Abrvtn))                        AS state,
    Rndrng_Prvdr_State_FIPS                                       AS state_fips,
    Rndrng_Prvdr_Zip5                                             AS zip5,
    CAST(Rndrng_Prvdr_RUCA AS DECIMAL(4,1))                       AS ruca,
    CASE WHEN CAST(Rndrng_Prvdr_RUCA AS DECIMAL(4,1)) <= 3.0 THEN 'Urban' ELSE 'Rural' END AS urban_rural,
    lpad(CAST(DRG_Cd AS VARCHAR), 3, '0')                         AS drg_code,
    trim(DRG_Desc)                                                AS drg_desc,
    CASE
        WHEN DRG_Desc ILIKE '%WITH MCC%'     THEN 'With MCC'
        WHEN DRG_Desc ILIKE '%WITH CC%'      THEN 'With CC'
        WHEN DRG_Desc ILIKE '%WITHOUT CC%'   THEN 'Without CC/MCC'
        ELSE 'Not classified' END                                 AS severity,
    CAST(Tot_Dschrgs AS INTEGER)                                  AS discharges,
    CAST(Avg_Submtd_Cvrd_Chrg AS DECIMAL(14,2))                   AS avg_charge,
    CAST(Avg_Tot_Pymt_Amt AS DECIMAL(14,2))                       AS avg_total_payment,
    CAST(Avg_Mdcr_Pymt_Amt AS DECIMAL(14,2))                      AS avg_medicare_payment,
    CAST(Tot_Dschrgs AS BIGINT) * CAST(Avg_Submtd_Cvrd_Chrg AS DECIMAL(14,2)) AS total_charge,
    CAST(Tot_Dschrgs AS BIGINT) * CAST(Avg_Tot_Pymt_Amt AS DECIMAL(14,2))     AS total_payment,
    CAST(Tot_Dschrgs AS BIGINT) * CAST(Avg_Mdcr_Pymt_Amt AS DECIMAL(14,2))    AS total_medicare_payment,
    CAST(Avg_Submtd_Cvrd_Chrg AS DECIMAL(14,2)) / NULLIF(CAST(Avg_Mdcr_Pymt_Amt AS DECIMAL(14,2)), 0) AS charge_to_medicare_ratio,
    discharge_year
FROM (
    SELECT *, CAST(regexp_extract(filename, 'DY(\\d{4})', 1) AS INTEGER) AS discharge_year
    FROM read_csv('data/raw/drg_DY*.csv', header=true, filename=true, union_by_name=true)
)
WHERE Tot_Dschrgs IS NOT NULL AND Tot_Dschrgs > 0
"""


def main() -> None:
    con = duckdb.connect(config={"memory_limit": "900MB", "threads": 1})
    con.execute("SET preserve_insertion_order=false")
    con.execute(SQL)
    con.execute(f"COPY drg TO '{CLEAN/'drg.parquet'}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    print(con.execute("""
        SELECT discharge_year AS year, count(*) AS rows, count(DISTINCT provider_ccn) AS providers,
               count(DISTINCT drg_code) AS drgs, sum(discharges) AS discharges,
               round(sum(total_medicare_payment)/1e9, 1) AS medicare_bn
        FROM drg GROUP BY 1 ORDER BY 1""").df().to_string(index=False))
    print(con.execute("""
        SELECT count(*) AS rows, count(DISTINCT provider_ccn) AS providers,
               round(sum(discharges)/1e6, 1) AS discharges_m,
               round(sum(total_medicare_payment)/1e9, 1) AS medicare_bn,
               round(avg(charge_to_medicare_ratio), 2) AS avg_markup
        FROM drg""").df().to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
