"""
06 - Build the Power BI template (.pbit) for the CMS project.

The queries read the twelve official CSVs straight from data.cms.gov, so the
file refreshes on any machine with an internet connection and needs no local
files. Model and report are generated with ../../_pbit/pbit_builder.py, whose
zip layout was checked against a Microsoft-published .pbit.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "_pbit"))
from pbit_builder import Model, page, visual, textbox, write

ROOT = pathlib.Path(__file__).resolve().parents[1]
URLS = [line.split("|")[2].strip() for line in (ROOT / "src" / "sources.csv").read_text().strip().split("\n")]
YEARS = [line.split("|")[1].rsplit(":", 1)[-1].strip()[:4] for line in (ROOT / "src" / "sources.csv").read_text().strip().split("\n")]

STG_M = [
    "let",
    "    Urls = {" + ", ".join(f'"{u}"' for u in URLS) + "},",
    "    Years = {" + ", ".join(YEARS) + "},",
    "    Fetched = List.Transform(List.Zip({Urls, Years}), each",
    "        let",
    "            raw = Csv.Document(Web.Contents(_{0}), [Delimiter = \",\", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),",
    "            promoted = Table.PromoteHeaders(raw, [PromoteAllScalars = true]),",
    "            withYear = Table.AddColumn(promoted, \"Year\", each Number.From(_{1}), Int64.Type)",
    "        in",
    "            withYear),",
    "    Combined = Table.Combine(Fetched),",
    "    Renamed = Table.RenameColumns(Combined, {",
    "        {\"Rndrng_Prvdr_CCN\", \"ProviderCCN\"}, {\"Rndrng_Prvdr_Org_Name\", \"ProviderName\"},",
    "        {\"Rndrng_Prvdr_City\", \"City\"}, {\"Rndrng_Prvdr_State_Abrvtn\", \"State\"},",
    "        {\"Rndrng_Prvdr_RUCA\", \"RUCA\"}, {\"DRG_Cd\", \"DRGCode\"}, {\"DRG_Desc\", \"DRGDescription\"},",
    "        {\"Tot_Dschrgs\", \"Discharges\"}, {\"Avg_Submtd_Cvrd_Chrg\", \"AvgCharge\"},",
    "        {\"Avg_Tot_Pymt_Amt\", \"AvgTotalPayment\"}, {\"Avg_Mdcr_Pymt_Amt\", \"AvgMedicarePayment\"}}),",
    "    Typed = Table.TransformColumnTypes(Renamed, {",
    "        {\"ProviderCCN\", type text}, {\"Discharges\", Int64.Type}, {\"AvgCharge\", type number},",
    "        {\"AvgTotalPayment\", type number}, {\"AvgMedicarePayment\", type number}, {\"Year\", Int64.Type}}),",
    "    Padded = Table.TransformColumns(Typed, {{\"DRGCode\", each Text.PadStart(Text.From(_), 3, \"0\"), type text}}),",
    "    Urban = Table.AddColumn(Padded, \"UrbanRural\", each",
    "        if _[RUCA] = null then \"Unknown\" else if Number.From(_[RUCA]) <= 3 then \"Urban\" else \"Rural\", type text),",
    "    Severity = Table.AddColumn(Urban, \"Severity\", each",
    "        if Text.Contains(_[DRGDescription], \"WITH MCC\") then \"With MCC\"",
    "        else if Text.Contains(_[DRGDescription], \"WITH CC\") then \"With CC\"",
    "        else if Text.Contains(_[DRGDescription], \"WITHOUT CC\") then \"Without CC/MCC\"",
    "        else \"Not classified\", type text),",
    "    Totals = Table.AddColumn(Severity, \"TotalMedicarePayment\", each _[Discharges] * _[AvgMedicarePayment], type number),",
    "    Totals2 = Table.AddColumn(Totals, \"TotalCharge\", each _[Discharges] * _[AvgCharge], type number),",
    "    Clean = Table.SelectRows(Totals2, each _[Discharges] <> null and _[Discharges] > 0)",
    "in",
    "    Clean",
]

FACT_M = ["let", "    Source = StgDrg,", "    Keep = Table.SelectColumns(Source,",
          "        {\"ProviderCCN\", \"DRGCode\", \"Year\", \"Discharges\", \"AvgCharge\",",
          "         \"AvgTotalPayment\", \"AvgMedicarePayment\", \"TotalMedicarePayment\", \"TotalCharge\"})", "in", "    Keep"]
DIM_PROVIDER_M = ["let", "    Source = StgDrg,", "    Keep = Table.SelectColumns(Source,",
                  "        {\"ProviderCCN\", \"ProviderName\", \"City\", \"State\", \"UrbanRural\"}),",
                  "    Distinct = Table.Distinct(Keep, {\"ProviderCCN\"})", "in", "    Distinct"]
DIM_DRG_M = ["let", "    Source = StgDrg,", "    Keep = Table.SelectColumns(Source, {\"DRGCode\", \"DRGDescription\", \"Severity\"}),",
             "    Distinct = Table.Distinct(Keep, {\"DRGCode\"})", "in", "    Distinct"]
DIM_YEAR_M = ["let", "    Source = StgDrg,", "    Keep = Table.Distinct(Table.SelectColumns(Source, {\"Year\"}))",
              "in", "    Keep"]


def build(out_path: pathlib.Path) -> pathlib.Path:
    m = Model(name="MedicareInpatientDRG")
    stg = m.table("StgDrg", STG_M, hidden=True)
    for c, t in [("ProviderCCN", "string"), ("ProviderName", "string"), ("City", "string"), ("State", "string"),
                 ("RUCA", "string"), ("DRGCode", "string"), ("DRGDescription", "string"), ("Discharges", "int64"),
                 ("AvgCharge", "double"), ("AvgTotalPayment", "double"), ("AvgMedicarePayment", "double"),
                 ("Year", "int64"), ("UrbanRural", "string"), ("Severity", "string"),
                 ("TotalMedicarePayment", "double"), ("TotalCharge", "double")]:
        stg.column(c, t)

    fact = m.table("FactDrgPayment", FACT_M)
    fact.column("ProviderCCN", "string", hidden=True)
    fact.column("DRGCode", "string", hidden=True)
    fact.column("Year", "int64", hidden=True)
    fact.column("Discharges", "int64", summarize="sum")
    fact.column("AvgCharge", "double", summarize="none")
    fact.column("AvgTotalPayment", "double", summarize="none")
    fact.column("AvgMedicarePayment", "double", summarize="none")
    fact.column("TotalMedicarePayment", "double", summarize="sum")
    fact.column("TotalCharge", "double", summarize="sum")

    prov = m.table("DimProvider", DIM_PROVIDER_M)
    prov.column("ProviderCCN", "string").column("ProviderName", "string").column("City", "string")
    prov.column("State", "string").column("UrbanRural", "string")

    drg = m.table("DimDrg", DIM_DRG_M)
    drg.column("DRGCode", "string").column("DRGDescription", "string").column("Severity", "string")

    yr = m.table("DimYear", DIM_YEAR_M)
    yr.column("Year", "int64")

    measures = m.table("_Measures")
    measures.column("Dummy", "string", hidden=True)  # required: a table needs a column
    measures.measure("Discharges", "SUM ( FactDrgPayment[Discharges] )", "#,0", "01 Volume")
    measures.measure("Hospitals", "DISTINCTCOUNT ( FactDrgPayment[ProviderCCN] )", "#,0", "01 Volume")
    measures.measure("DRGs", "DISTINCTCOUNT ( FactDrgPayment[DRGCode] )", "#,0", "01 Volume")
    measures.measure("Medicare Payment", "SUM ( FactDrgPayment[TotalMedicarePayment] )", "$#,0", "02 Money")
    measures.measure("Billed Charges", "SUM ( FactDrgPayment[TotalCharge] )", "$#,0", "02 Money")
    measures.measure("Charge to Payment", "DIVIDE ( [Billed Charges], [Medicare Payment] )", "0.00", "02 Money")
    measures.measure("Payment per Discharge", "DIVIDE ( [Medicare Payment], [Discharges] )", "$#,0", "02 Money")
    measures.measure("Charge per Discharge", "DIVIDE ( [Billed Charges], [Discharges] )", "$#,0", "02 Money")
    measures.measure("Share of Spend", "DIVIDE ( [Medicare Payment], CALCULATE ( [Medicare Payment], ALL ( DimDrg ) ) )", "0.0%", "03 Mix")
    measures.measure("Discharges Previous Year", "CALCULATE ( [Discharges], DATEADD ( DimYear[Year], -1, YEAR ) )", "#,0", "04 Time")
    measures.measure("Discharges YoY %", "DIVIDE ( [Discharges] - [Discharges Previous Year], [Discharges Previous Year] )", "0.0%", "04 Time")
    measures.measure("Payment per Discharge PY", "CALCULATE ( [Payment per Discharge], DATEADD ( DimYear[Year], -1, YEAR ) )", "$#,0", "04 Time")
    measures.measure("Payment per Discharge YoY %", "DIVIDE ( [Payment per Discharge] - [Payment per Discharge PY], [Payment per Discharge PY] )", "0.0%", "04 Time")
    measures.measure("Rural Share of Discharges", "DIVIDE ( CALCULATE ( [Discharges], DimProvider[UrbanRural] = \"Rural\" ), [Discharges] )", "0.0%", "05 Mix")
    measures.measure("KPI Charge to Payment", "FORMAT ( [Charge to Payment], \"0.00\" ) & \"x\"", None, "06 Presentation")

    m.relationship("FactDrgPayment", "ProviderCCN", "DimProvider", "ProviderCCN")
    m.relationship("FactDrgPayment", "DRGCode", "DimDrg", "DRGCode")
    m.relationship("FactDrgPayment", "Year", "DimYear", "Year")

    p1 = page("Medicare spend", [
        textbox("t1", 20, 16, 900, 50, "Medicare inpatient spend, 2013-2024", size="20pt", bold=True),
        textbox("t2", 20, 66, 900, 30,
                "Source: CMS Medicare Inpatient Hospitals by Provider and Service, data.cms.gov. Fee-for-service Medicare only.",
                size="9pt", color="#6B7280"),
        visual("card", "v1", 20, 110, 240, 110, "_Measures", values=[("Medicare Payment", True, None)], title="Medicare payment"),
        visual("card", "v2", 275, 110, 240, 110, "_Measures", values=[("Discharges", True, None)], title="Discharges"),
        visual("card", "v3", 530, 110, 240, 110, "_Measures", values=[("Charge to Payment", True, None)], title="Charge to payment"),
        visual("card", "v4", 785, 110, 240, 110, "_Measures", values=[("Hospitals", True, None)], title="Hospitals"),
        visual("clusteredColumnChart", "v5", 20, 240, 620, 220, "DimYear",
               category=[("Year", False, None)], values=[("Discharges", True, None)], title="Discharges by year"),
        visual("lineChart", "v6", 650, 240, 610, 220, "DimYear",
               category=[("Year", False, None)], values=[("Charge to Payment", True, None)], title="Charge to payment by year"),
        visual("clusteredColumnChart", "v7", 20, 470, 620, 220, "DimDrg",
               category=[("DRGDescription", False, None)], values=[("Medicare Payment", True, None)],
               title="Medicare payment by DRG (top by filter)"),
        visual("clusteredColumnChart", "v8", 650, 470, 610, 220, "DimProvider",
               category=[("State", False, None)], values=[("Charge to Payment", True, None)],
               title="Charge to payment by state"),
    ])
    p2 = page("Billing and mix", [
        textbox("t3", 20, 16, 900, 50, "Who bills what", size="20pt", bold=True),
        visual("clusteredBarChart", "v9", 20, 90, 620, 280, "DimProvider",
               category=[("ProviderName", False, None)], values=[("Charge to Payment", True, None)],
               title="Charge to payment by hospital"),
        visual("clusteredColumnChart", "v10", 650, 90, 610, 280, "DimDrg",
               category=[("Severity", False, None)], values=[("Payment per Discharge", True, None)],
               title="Payment per discharge by severity"),
        visual("clusteredColumnChart", "v11", 20, 390, 620, 280, "DimProvider",
               category=[("UrbanRural", False, None)], values=[("Payment per Discharge", True, None)],
               title="Payment per discharge: urban vs rural"),
        visual("tableEx", "v12", 650, 390, 610, 280, "DimDrg",
               category=[("DRGCode", False, None)],
               values=[("Discharges", True, None), ("Medicare Payment", True, None), ("Charge to Payment", True, None)],
               title="DRG detail"),
    ])
    return write(out_path, m, [p1, p2],
                 description="Medicare inpatient DRG analysis 2013-2024. Refresh reads the twelve CMS CSVs from data.cms.gov.")


if __name__ == "__main__":
    p = build(ROOT / "powerbi" / "medicare-inpatient-drg.pbit")
    print("written", p, p.stat().st_size, "bytes")
