"""
03 - Build the Medicare DRG warehouse (star schema) from the cleaned table.
Input : data/medicare.duckdb (clean_drg), sql/01_schema.sql
"""
import pathlib
import duckdb

ROOT = pathlib.Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "medicare.duckdb"


def main() -> None:
    con = duckdb.connect(str(DB), config={"memory_limit": "900MB", "threads": 1})
    con.execute("SET preserve_insertion_order=false")
    con.execute((ROOT / "sql" / "01_schema.sql").read_text())
    for t in ["dim_provider", "dim_drg", "dim_year", "fact_drg_payment"]:
        print(f"  {t:18s} {con.execute(f'SELECT count(*) FROM warehouse.{t}').fetchone()[0]:>10,}")
    con.close()


if __name__ == "__main__":
    main()
