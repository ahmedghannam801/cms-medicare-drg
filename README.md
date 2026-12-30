<!-- header -->
<p align="center">
  <a href="https://cms-medicare-drg.surge.sh"><img alt="Live report" src="https://img.shields.io/badge/live%20report-cms-medicare-drg.surge.sh-2ea44f?style=flat-square"></a>
  <img alt="Python 3" src="https://img.shields.io/badge/Python%203-3776AB?style=flat-square&logo=python&logoColor=white"> <img alt="SQL · DuckDB" src="https://img.shields.io/badge/SQL%20·%20DuckDB-FFF000?style=flat-square&logo=duckdb&logoColor=black"> <img alt="Power BI" src="https://img.shields.io/badge/Power%20BI-F2C811?style=flat-square&logo=powerbi&logoColor=white"> <img alt="2,131,132 rows" src="https://img.shields.io/badge/2%2C131%2C132%20rows-4B8BBE?style=flat-square">
</p>

<p align="center">
  <a href="https://cms-medicare-drg.surge.sh"><img src="report/page1_spend.png" width="49%" alt="Page 1: national spend"></a>
  <a href="https://cms-medicare-drg.surge.sh"><img src="report/page2_billing.png" width="49%" alt="Page 2: billing vs payment"></a>
</p>

<p align="center"><b><a href="https://cms-medicare-drg.surge.sh">Read the live report →</a></b> &nbsp;·&nbsp; <a href="powerbi/medicare-inpatient-drg.pbit">Power BI template</a> · <a href="report/cms_report.pdf">PDF report</a></p>

# Medicare inpatient billing, 2013-2024

A full analytics pipeline over **2,131,132 real hospital-DRG records** from CMS:
79.4 million discharges and **$942bn of Medicare inpatient payments** across
3,507 hospitals and twelve discharge years.

The question: **hospitals now bill more than six dollars for every dollar Medicare
pays. Which hospitals, which DRGs, and does the money follow the case mix?**

## 1. The data

| | |
|---|---|
| Source | CMS "Medicare Inpatient Hospitals - by Provider and Service", published on data.cms.gov |
| Where | https://data.cms.gov/ (the twelve per-year CSV URLs are in `src/sources.csv`, taken from the CMS catalogue on 2026-12-30) |
| Volume | 12 CSVs, 527 MB, 2,131,132 rows, 2013-2024 discharge years |
| Grain | one hospital (CCN) x one DRG x one discharge year |
| Fields | discharges, average submitted covered charge, average total payment, average Medicare payment |
| Licence | US government open data (public domain) |
| Scope | **fee-for-service Medicare only** - Medicare Advantage patients are not in this file |

## 2. Pipeline

```
data/raw/drg_DY*.csv ─► 02_clean.py ─► data/clean/drg.parquet
                                 │
                                 ▼
                     03_build_warehouse.py ─► warehouse (1 fact, 3 dimensions)
                                 │
                     ┌───────────┴────────────┐
                     ▼                        ▼
            04_run_analysis.py         05_dashboard.py
            sql/results/*.csv          report/*.pdf, *.png
                                 │
                                 ▼
                     06_build_pbit.py ─► powerbi/medicare-inpatient-drg.pbit
```

```bash
python src/01_download.py 2013 2014 2015 2016 2017 2018 2019 2020 2021 2022 2023 2024
python src/02_clean.py && python src/03_build_warehouse.py
python src/04_run_analysis.py && python src/05_dashboard.py && python src/06_build_pbit.py
```

## 3. Cleaning decisions

| Issue | Decision |
|---|---|
| five of the twelve files contain bytes that are not valid UTF-8 (accented hospital names) | transcoded once, invalid bytes replaced, no row dropped |
| DRG codes lose their leading zeros in some years ("3" vs "003") | padded to three characters |
| DRG descriptions change wording between years | the most recent wording wins in the dimension |
| provider name, city and address change over twelve years | the most recent year's attributes describe the provider, so a hospital stays one row |
| money columns are averages per discharge | totals are derived as average x discharges; they are never summed across rows that overlap |
| severity only exists inside the DRG description | parsed to With MCC / With CC / Without CC/MCC |
| rows with no discharges or zero discharges | dropped (they carry no volume) |

## 4. The warehouse

| Table | Rows | Contents |
|---|---|---|
| `fact_drg_payment` | 2,131,132 | provider x DRG x year: discharges, average charge, average payments, derived totals, charge-to-payment ratio |
| `dim_provider` | 3,507 | CCN, name, city, state, region, RUCA, urban/rural |
| `dim_drg` | 702 | DRG code, description, severity |
| `dim_year` | 12 | discharge years 2013-2024 |

## 5. What the numbers say

**The markup is the story.** Hospitals billed **6.09 times** what Medicare paid in 2024,
up from **4.55 times** in 2013. Average submitted charges per discharge rose from
$46,655 to $92,408 (+98%) while the average Medicare payment per discharge rose from
$10,245 to $15,166 (+48%). Billing inflated roughly twice as fast as payment.

**Volume is falling, but read it carefully.** Discharges fell from 7.49m (2013) to 4.95m
(2024), with the sharp drop in 2020 (5.61m). Medicare Advantage enrolment roughly doubled
over the same period, and MA patients are not in this fee-for-service file, so most of the
decline is patients moving out of the dataset, not hospitals emptying.

**Where the money goes, 2024:**

| DRG | Description | Discharges | Medicare | Share of spend |
|---|---|---|---|---|
| 871 | Septicemia or severe sepsis with MCC | 577,119 | $8.96bn | **11.9%** |
| 853 | Infectious diseases with O.R. procedures with MCC | 79,560 | $3.23bn | 4.3% |
| 291 | Heart failure and shock with MCC | 304,694 | $3.05bn | 4.1% |
| 177 | Respiratory infections with MCC | 141,351 | $1.79bn | 2.4% |

One DRG - sepsis - is one dollar in eight of all Medicare inpatient spending.

**Billing posture varies more than payment does.**

* By state: Florida 8.51x, Texas 8.17x, California 7.33x, against **Maryland 1.21x**
  (Maryland runs an all-payer rate-setting system, so its charges are near its payments)
  and Massachusetts 3.15x.
* By hospital: Capital Health Medical Center, NJ bills **29.1x** what Medicare pays;
  Capital Health Regional 26.0x, Centennial Hills NV 19.7x. These are hospitals over
  1,000 discharges, not rounding errors.
* By DRG: transient ischemia 9.37x, percutaneous cardiovascular procedures 8.84x,
  cardiac arrhythmia 8.45x - the highest markups sit on the cheapest, most routine stays.
* Urban hospitals bill 6.20x against rural 4.52x, and are paid more per discharge
  ($15,484 vs $11,549).

**Concentration.** The top 1% of hospitals take 13.2% of Medicare inpatient spend, the top
5% take 34.3%, the top 10% take 49.9%.

**Severity pays, but not proportionally to markup.** With MCC $16,740 per discharge (5.92x);
With CC $11,116 (6.47x); Without CC/MCC $11,164 (6.90x). The least severe cases carry the
highest markup ratio, because the charge side is padded on routine work while the DRG
payment is fixed.

## 6. Recommendations

1. **Treat markup as a commercial strategy, not a revenue measure.** Medicare pays a fixed
   DRG rate, so a 29x markup collects nothing extra from Medicare; it matters for
   commercial negotiation and self-pay. Any dashboard that treats charges as revenue is
   wrong, and this one does not.
2. **Target sepsis operationally.** One DRG at 11.9% of spend is the single largest lever in
   the book; earlier identification and shorter stays move more money than any coding change.
3. **Watch the rural payment gap.** Rural hospitals are paid 25% less per discharge and bill
   27% less per dollar paid. That is a sustainability question, not an efficiency one.
4. **Use Maryland as the natural experiment.** All-payer rate setting produces a 1.21x
   markup against 8.51x in Florida with similar case mix - evidence that the markup is a
   pricing convention, not a cost.
5. **Never compare years on FFS volume alone.** MA growth removes patients from the file;
   pair any volume chart with MA penetration before drawing a conclusion.

## 7. Limitations

* **Fee-for-service only.** Medicare Advantage, Medicaid and commercial patients are absent,
  so this is not total hospital activity.
* **Charges are not revenue.** Average submitted covered charges are what hospitals ask for;
  almost nobody pays them.
* **No case-mix index.** DRG weights are not in this file, so a hospital's payment per
  discharge reflects its case mix as well as its prices; comparisons across hospitals are
  descriptive, not risk-adjusted.
* **Suppression.** CMS suppresses DRGs with very low volume, so small hospitals have fewer
  rows and their totals are slightly understated.
* **Twelve years, nominal dollars.** No inflation adjustment; the $942bn total mixes 2013
  and 2024 dollars.

## 8. Power BI

`powerbi/medicare-inpatient-drg.pbit` is a real Power BI template: four tables
(`FactDrgPayment`, `DimProvider`, `DimDrg`, `DimYear`), three relationships, fifteen DAX
measures across volume, money, mix, time intelligence and presentation, and two report pages
with the visuals already placed and bound. The queries read the twelve CSVs straight from
data.cms.gov, so it refreshes on any machine with no local files.

`report/cms_report.pdf` is the rendered equivalent of both pages.

## 9. Files

```
src/01_download.py         download the twelve CMS files
src/02_clean.py            typing, DRG padding, severity, totals
src/03_build_warehouse.py  star schema build
src/04_run_analysis.py     run every query, export CSV
src/05_dashboard.py        render the two report pages
src/06_build_pbit.py       generate the .pbit
sql/01_schema.sql, sql/02_analysis.sql, sql/results/*.csv
report/cms_report.pdf, report/page*.png
powerbi/medicare-inpatient-drg.pbit
```
