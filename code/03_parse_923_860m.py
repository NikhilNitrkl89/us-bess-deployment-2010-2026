"""Step 3: parse EIA-923 'Page 1 Energy Storage' (2014-2026) and EIA-860M (October 2026).

EIA-923 energy-storage rows are plant x prime mover x energy source. For batteries (prime mover BA):
  Total Fuel Consumption Quantity  = energy used for charging (MWh)
  Gross Generation                 = energy discharged (MWh)
  Net Generation                   = gross discharge - charging energy (negative for storage)
Outputs:
  data/processed/eia923_bess_plant_year.csv   one row per plant x year (BA rows only)
  data/processed/eia860m_oct2026_bess.csv     battery units in operating / planned / retired sheets
"""
import glob
import warnings

import pandas as pd

from common import PROCESSED, RAW, clean_id, norm

warnings.filterwarnings("ignore")
MONTHS = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER",
          "OCTOBER", "NOVEMBER", "DECEMBER"]

rows = []
for y in range(2014, 2027):
    f = glob.glob(str(RAW / f"eia923/f923_{y}/*Schedules_2_3_4_5*"))[0]
    raw = pd.read_excel(f, sheet_name="Page 1 Energy Storage", header=None, nrows=8, dtype=str)
    hdr = next(i for i in range(8) if any(norm(v) == "PLANT ID" for v in raw.iloc[i]))
    d = pd.read_excel(f, sheet_name="Page 1 Energy Storage", header=hdr, dtype=object)
    d.columns = [norm(c) for c in d.columns]
    d = d[d["REPORTED PRIME MOVER"].astype(str).str.strip() == "BA"].copy()
    num = lambda c: pd.to_numeric(d[c], errors="coerce")
    months_reported = 12
    if y == 2026:  # year-to-date file: keep only months with data in any row
        months_reported = sum(pd.to_numeric(d[f"GROSSGEN {m}"], errors="coerce").notna().any() for m in MONTHS)
    out = pd.DataFrame({
        "plant_id": clean_id(d["PLANT ID"]), "year": y, "state": d["PLANT STATE"],
        "ba_code_923": d.get("BALANCING AUTHORITY CODE"),
        "respondent_frequency": d.get("RESPONDENT FREQUENCY"),
        "charge_mwh": num("TOTAL FUEL CONSUMPTION QUANTITY"),
        "gross_discharge_mwh": num("GROSS GENERATION (MEGAWATTHOURS)"),
        "net_gen_mwh": num("NET GENERATION (MEGAWATTHOURS)"),
        "months_in_file": months_reported, "source_file": f.split("/")[-1]})
    rows.append(out)
    print(y, f"hdr_row={hdr}", "BA rows", len(out), "months", months_reported)

E = pd.concat(rows, ignore_index=True)
# A plant can have >1 BA row (several energy-source codes); sum to plant-year.
E = E.groupby(["plant_id", "year"], as_index=False).agg(
    state=("state", "first"), ba_code_923=("ba_code_923", "first"),
    respondent_frequency=("respondent_frequency", "first"), charge_mwh=("charge_mwh", "sum"),
    gross_discharge_mwh=("gross_discharge_mwh", "sum"), net_gen_mwh=("net_gen_mwh", "sum"),
    months_in_file=("months_in_file", "first"), source_file=("source_file", "first"))
E.to_csv(PROCESSED / "eia923_bess_plant_year.csv", index=False)
print(E.groupby("year")[["charge_mwh", "gross_discharge_mwh", "net_gen_mwh"]].sum().round(0).assign(
    plants=E.groupby("year").size(),
    fleet_rte=lambda t: (t.gross_discharge_mwh / t.charge_mwh).round(3)).to_string())

# ---------------------------------------------------------------- EIA-860M October 2026
f = RAW / "eia860m/october_generator2026.xlsx"
frames = []
for sh in ["Operating", "Planned", "Retired", "Canceled or Postponed"]:
    d = pd.read_excel(f, sheet_name=sh, header=2, dtype=object)
    d = d[d["Prime Mover Code"].astype(str).str.strip() == "BA"].copy()
    d["sheet"] = sh
    frames.append(d)
M = pd.concat(frames, ignore_index=True)
M.columns = [c.strip() for c in M.columns]
for c in ["Plant ID", "Generator ID", "Entity ID"]:
    M[c] = clean_id(M[c])
for c in ["Nameplate Capacity (MW)", "Nameplate Energy Capacity (MWh)", "Operating Year", "Operating Month",
          "Planned Operation Year", "Planned Operation Month", "Latitude", "Longitude"]:
    if c in M:
        M[c] = pd.to_numeric(M[c], errors="coerce")
M = M.drop(columns=[c for c in ["Google Map", "Bing Map"] if c in M])
M.to_csv(PROCESSED / "eia860m_oct2026_bess.csv", index=False)
print(M.groupby("sheet").agg(units=("Generator ID", "size"), mw=("Nameplate Capacity (MW)", "sum"),
                             mwh=("Nameplate Energy Capacity (MWh)", "sum")).round(1))
op = M[M.sheet == "Operating"]
print("860M operating with op year 2026:", (op["Operating Year"] == 2026).sum(),
      round(op.loc[op["Operating Year"] == 2026, "Nameplate Capacity (MW)"].sum(), 1), "MW")
print("860M operating MWh missing:", op["Nameplate Energy Capacity (MWh)"].isna().sum())
