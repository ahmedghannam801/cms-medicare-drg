"""
01 - Download the CMS "Medicare Inpatient Hospitals - by Provider and Service"
     files, one per discharge year, from data.cms.gov.

Source : https://data.cms.gov/ (dataset "Medicare Inpatient Hospitals - by
         Provider and Service"; the per-year CSV download URLs are recorded in
         src/sources.csv, taken from the CMS data.json catalogue on 2026-12-30)
Grain  : one row per provider (CCN) per DRG, with discharges, average submitted
         covered charge, average total payment and average Medicare payment.
Output : data/raw/drg_DY{year}.csv
Usage  : python src/01_download.py 2018 2019 2020 2021 2022 2023 2024
"""
import pathlib, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)
SOURCES = {}
for line in (ROOT / "src" / "sources.csv").read_text().strip().split("\n"):
    modified, title, url = line.split("|")
    year = title.rsplit(":", 1)[-1].strip()[:4]
    SOURCES[year] = url


def fetch(year: str) -> None:
    out = RAW / f"drg_DY{year}.csv"
    if out.exists() and out.stat().st_size > 1_000_000:
        print(f"  DY{year}: cached ({out.stat().st_size/1e6:.1f} MB)")
        return
    url = SOURCES[year]
    print(f"  DY{year}: downloading {url.rsplit('/',1)[-1]} ...", flush=True)
    with urllib.request.urlopen(url, timeout=300) as r, open(out, "wb") as f:
        f.write(r.read())
    print(f"  DY{year}: {out.stat().st_size/1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    for y in sys.argv[1:]:
        fetch(y)
