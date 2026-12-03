"""Step 10: validation tables.

T30 Reconciliation with EIA published battery totals. 'This study' values come from the pipeline
    tables; 'reproduced' values are recomputed here from the archived EIA-860M inventories that EIA's
    Today in Energy articles were based on. EIA's published figures are quoted from the articles (URLs).
T31 Site spot-checks. Public values (owner/developer/regulator records) are curated by hand in
    data/manual/site_spot_checks_public.csv; EIA values are computed here from bess_units.csv
    (all units ever reported at the listed plant IDs, including retired phases).
"""
import pandas as pd

from common import PROCESSED, RAW, ROOT

T = ROOT / "outputs" / "tables"
MAN = ROOT / "data" / "manual"


def m860(fname):
    d = pd.read_excel(RAW / "eia860m" / fname, sheet_name="Operating", header=2)
    return d[d["Prime Mover Code"].astype(str).str.strip() == "BA"]


# ---------------- T30
U = pd.read_csv(PROCESSED / "bess_units.csv")
nat = pd.read_csv(T / "T01_national_additions_stock.csv").set_index("year")
oct26 = pd.read_csv(PROCESSED / "eia860m_oct2026_bess.csv")
op = oct26[oct26.sheet == "Operating"]
j25, j26, jul26 = m860("january_generator2025.xlsx"), m860("january_generator2026.xlsx"), m860("july_generator2026.xlsx")
mw = "Nameplate Capacity (MW)"
h1 = lambda d: d.loc[(d["Operating Year"] == 2026) & (d["Operating Month"] <= 6), mw].sum()
TIE = {"64705": "https://www.eia.gov/todayinenergy/detail.php?id=64705 (12 Mar 2025)",
       "67205": "https://www.eia.gov/todayinenergy/detail.php?id=67205 (20 Feb 2026)",
       "67925": "https://www.eia.gov/todayinenergy/detail.php?id=67925 (7 Aug 2026)"}
rows = [
    ("End-2024 operating battery MW", nat.loc[2024, "stock_mw"], 26000, ">26 GW", TIE["64705"], j25[mw].sum(), "860M Jan 2025, all operating BA"),
    ("2024 battery additions MW", nat.loc[2024, "add_mw"], 10400, "10.4 GW", TIE["64705"], j25.loc[j25["Operating Year"] == 2024, mw].sum(), "860M Jan 2025, operating year 2024"),
    ("End-2025 operating battery MW", nat.loc[2025, "stock_mw"], 43600, "43.6 GW", TIE["67925"], None, ""),
    ("2025 battery additions MW", nat.loc[2025, "add_mw"], 15000, "record 15 GW", TIE["67205"], j26.loc[j26["Operating Year"] == 2025, mw].sum(), "860M Jan 2026, operating year 2025"),
    ("Jan-Jun 2026 battery additions MW", h1(op), 8300, "8.3 GW", TIE["67925"], h1(jul26), "860M Jul 2026, operating year 2026 months 1-6"),
    ("Mid-2026 operating battery MW", jul26[mw].sum(), 52000, "nearly 52 GW", TIE["67925"], None, "This-study value from 860M Jul 2026"),
]
t30 = pd.DataFrame(rows, columns=["metric", "this_study_mw", "eia_published_mw", "eia_published_text", "eia_source",
                                  "reproduced_from_eia_file_mw", "reproduced_basis"])
t30["diff_vs_published_pct"] = 100 * (t30.this_study_mw / t30.eia_published_mw - 1)
t30["diff_vs_reproduced_pct"] = 100 * (t30.this_study_mw / t30.reproduced_from_eia_file_mw - 1)
t30.round(1).to_csv(T / "T30_reconciliation_vs_eia_published.csv", index=False)
print(t30.round(1).drop(columns=["eia_source"]).to_string())

# ---------------- T31
pub = pd.read_csv(MAN / "site_spot_checks_public.csv", dtype={"eia_plant_id": str})
U["plant_id"] = U.plant_id.astype(str)
def eia(ids):
    d = U[U.plant_id.isin(ids.split("+"))]
    return pd.Series({"eia_mw": d.nameplate_mw.sum(), "eia_mwh": d.energy_mwh.sum(min_count=1)})
t31 = pd.concat([pub[["site", "eia_plant_id"]], pub.eia_plant_id.apply(eia), pub.drop(columns=["site", "eia_plant_id"])], axis=1)
t31.round(1).to_csv(T / "T31_site_spot_checks.csv", index=False)
print(t31[["site", "eia_mw", "eia_mwh", "public_mw", "public_mwh", "mwh_match"]].to_string())
