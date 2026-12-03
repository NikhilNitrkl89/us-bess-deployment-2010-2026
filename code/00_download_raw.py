"""Download the public raw inputs into data/raw/ and unzip them.

Sources: U.S. EIA (Forms 860, 860M, 923), LBNL 'Queued Up' data file, U.S. Census cartographic boundaries.
EIA periodically moves the newest files into an archive folder, so each file is tried at its current
and archive URL. Verify downloads against docs/raw_file_checksums.csv (SHA-256).
"""
import hashlib
import pathlib
import zipfile

import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
EIA = "https://www.eia.gov/electricity/data"
UA = {"User-Agent": "Mozilla/5.0 (research data download)"}

FILES = []
for y in range(2010, 2026):
    FILES.append((f"eia860/eia860{y}.zip", [f"{EIA}/eia860/xls/eia860{y}.zip", f"{EIA}/eia860/archive/xls/eia860{y}.zip"]))
for y in range(2010, 2027):
    FILES.append((f"eia923/f923_{y}.zip", [f"{EIA}/eia923/xls/f923_{y}.zip", f"{EIA}/eia923/archive/xls/f923_{y}.zip"]))
for m in ["october_generator2026", "january_generator2025", "january_generator2026", "july_generator2026"]:
    FILES.append((f"eia860m/{m}.xlsx", [f"{EIA}/eia860m/xls/{m}.xlsx", f"{EIA}/eia860m/archive/xls/{m}.xlsx"]))
FILES.append(("lbnl/lbnl_ix_queue_data_file_thru2025.xlsx",
              ["https://eta-publications.lbl.gov/sites/default/files/2026-05/lbnl_ix_queue_data_file_thru2025.xlsx"]))
FILES.append(("census/cb_2024_us_state_20m.zip",
              ["https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_us_state_20m.zip"]))

expected = {}
ck = ROOT / "docs" / "raw_file_checksums.csv"
if ck.exists():
    for line in ck.read_text().splitlines()[1:]:
        f, _, h = line.split(",")
        expected[f] = h

for rel, urls in FILES:
    out = RAW / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists():
        for u in urls:
            r = requests.get(u, headers=UA, timeout=300)
            if r.status_code == 200 and len(r.content) > 1000:
                out.write_bytes(r.content)
                break
        else:
            print(f"FAILED {rel}")
            continue
    h = hashlib.sha256(out.read_bytes()).hexdigest()
    status = "ok" if expected.get(rel) == h else ("not in checksum list" if rel not in expected else "CHECKSUM DIFFERS (file revised?)")
    print(f"{rel}: {status}")
    if out.suffix == ".zip" and not rel.startswith("census/"):
        d = out.with_suffix("")
        if not d.exists():
            zipfile.ZipFile(out).extractall(d)
