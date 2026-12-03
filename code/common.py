"""Shared loaders and column-harmonisation helpers for EIA-860 / 860M / 923 files.

Every loader returns a DataFrame with *canonical* snake_case column names so that
downstream scripts never touch raw EIA headers. Raw -> canonical mappings that were
actually applied are recorded in MAPPING_LOG and written to docs/column_mapping_log.csv.
"""
from __future__ import annotations

import glob
import pathlib
import re

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
DOCS = ROOT / "docs"

FIRST_860_YEAR, LAST_860_YEAR = 2010, 2025  # EIA-860 annual vintages used

MAPPING_LOG: list[dict] = []  # rows: file, sheet, raw_column, canonical_column


def norm(col) -> str:
    """Normalise a raw header: upper case, underscores/newlines -> space, single spaces."""
    s = str(col).replace("\n", " ").replace("_", " ").upper().strip()
    return re.sub(r"\s+", " ", s)


# Canonical name -> list of normalised raw headers that mean the same thing.
ALIASES = {
    "utility_id": ["UTILITY ID", "UTILITY CODE", "UTILCODE", "ENTITY ID", "OPERATOR ID"],
    "utility_name": ["UTILITY NAME", "UTILNAME", "ENTITY NAME", "OPERATOR NAME"],
    "plant_id": ["PLANT CODE", "PLANT ID", "PLNTCODE", "PLANTCODE"],
    "plant_name": ["PLANT NAME", "PLNTNAME", "PLANTNAME"],
    "gen_id": ["GENERATOR ID", "GENCODE", "GENERATOR CODE", "GEN ID"],
    "state": ["STATE", "PLANT STATE", "PLNTSTATE"],
    "county": ["COUNTY"],
    "latitude": ["LATITUDE"],
    "longitude": ["LONGITUDE"],
    "nerc_region": ["NERC REGION", "NERC"],
    "ba_code": ["BALANCING AUTHORITY CODE", "BALANCING AUTHORITY CODE"],
    "ba_name": ["BALANCING AUTHORITY NAME"],
    "prime_mover": ["PRIME MOVER", "PRIME MOVER CODE", "REPORTED PRIME MOVER"],
    "technology": ["TECHNOLOGY"],
    "energy_source_1": ["ENERGY SOURCE 1", "ENERGY SOURCE CODE", "ENERGY SOURCE1"],
    "nameplate_mw": ["NAMEPLATE CAPACITY (MW)", "NAMEPLATE", "NAMEPLATE CAPACITY"],
    "summer_mw": ["SUMMER CAPACITY (MW)", "NET SUMMER CAPACITY (MW)", "SUMMER CAPABILITY"],
    "energy_mwh": ["NAMEPLATE ENERGY CAPACITY (MWH)"],
    "max_charge_mw": ["MAXIMUM CHARGE RATE (MW)"],
    "max_discharge_mw": ["MAXIMUM DISCHARGE RATE (MW)"],
    "status": ["STATUS"],
    "operating_year": ["OPERATING YEAR"],
    "operating_month": ["OPERATING MONTH"],
    "retirement_year": ["RETIREMENT YEAR"],
    "retirement_month": ["RETIREMENT MONTH"],
    "planned_year": ["PLANNED OPERATION YEAR", "CURRENT YEAR"],
    "planned_month": ["PLANNED OPERATION MONTH", "CURRENT MONTH"],
    "ownership": ["OWNERSHIP"],
    "sector_name": ["SECTOR NAME"],
    "storage_tech_1": ["STORAGE TECHNOLOGY 1"],
    "storage_tech_2": ["STORAGE TECHNOLOGY 2"],
    "enclosure": ["STORAGE ENCLOSURE TYPE"],
    # use-case flags (Schedule 3_4)
    "uc_arbitrage": ["ARBITRAGE"],
    "uc_backup": ["BACKUP POWER"],
    "uc_renewable_firming": ["CO-LOCATED RENEWABLE FIRMING"],
    "uc_excess_wind_solar": ["EXCESS WIND AND SOLAR GENERATION"],
    "uc_freq_reg": ["FREQUENCY REGULATION"],
    "uc_load_following": ["LOAD FOLLOWING"],
    "uc_load_mgmt": ["LOAD MANAGEMENT"],
    "uc_ramping_spin": ["RAMPING / SPINNING RESERVE"],
    "uc_peak_shaving": ["SYSTEM PEAK SHAVING"],
    "uc_td_deferral": ["TRANSMISSION AND DISTRIBUTION DEFERRAL"],
    "uc_voltage": ["VOLTAGE OR REACTIVE POWER SUPPORT"],
    # coupling / direct support (Schedule 3_4, 2023+)
    "cpl_ac": ["AC COUPLED"],
    "cpl_dc": ["DC COUPLED"],
    "cpl_dc_tight": ["DC TIGHTLY COUPLED"],
    "cpl_independent": ["INDEPENDENT"],
    "direct_support": ["DIRECT SUPPORT OF ANOTHER UNIT"],
    "ds_plant_1": ["DIRECT SUPPORT PLANT ID 1"],
    "ds_gen_1": ["DIRECT SUPPORT GEN ID 1"],
    "ds_plant_2": ["DIRECT SUPPORT PLANT ID 2"],
    "ds_gen_2": ["DIRECT SUPPORT GEN ID 2"],
    "ds_plant_3": ["DIRECT SUPPORT PLANT ID 3"],
    "ds_gen_3": ["DIRECT SUPPORT GEN ID 3"],
    "support_td": ["SUPPORT T&D ASSET"],
    # owner schedule
    "owner_id": ["OWNERSHIP ID", "OWNER ID", "OWNERID"],
    "owner_name": ["OWNER NAME", "OWNERNAME"],
    "pct_owned": ["PERCENT OWNED", "PERCENT OWNERSHIP", "OWNERSHIP PERCENT"],
}
_LOOKUP = {raw: canon for canon, raws in ALIASES.items() for raw in raws}

ID_COLS = {"plant_id", "gen_id", "utility_id", "owner_id", "ds_plant_1", "ds_plant_2",
           "ds_plant_3", "ds_gen_1", "ds_gen_2", "ds_gen_3"}
NUM_COLS = {"nameplate_mw", "summer_mw", "energy_mwh", "max_charge_mw", "max_discharge_mw",
            "operating_year", "operating_month", "retirement_year", "retirement_month",
            "planned_year", "planned_month", "latitude", "longitude", "pct_owned"}


def _find_header_row(path, sheet, probe=("PLANT", "UTILITY", "ENTITY")) -> int:
    raw = pd.read_excel(path, sheet_name=sheet, header=None, nrows=8, dtype=str)
    for i in range(len(raw)):
        vals = [norm(v) for v in raw.iloc[i].tolist()]
        if any(v.startswith(p) for v in vals for p in probe) and sum(v != "NAN" for v in vals) > 3:
            return i
    raise ValueError(f"No header row found in {path}:{sheet}")


def clean_id(s: pd.Series) -> pd.Series:
    """IDs as stripped strings; Excel floats like '123.0' -> '123'."""
    s = s.astype("string").str.strip()
    return s.str.replace(r"^(\d+)\.0$", r"\1", regex=True)


def read_sheet(path, sheet, keep_unmapped=False) -> pd.DataFrame:
    """Read one sheet, rename to canonical names, coerce types, drop footnote rows."""
    hdr = _find_header_row(path, sheet)
    # keep_default_na=False so literal IDs such as "NA" (e.g. plant 62844) are not turned into NaN;
    # empty cells are still treated as missing.
    df = pd.read_excel(path, sheet_name=sheet, header=hdr, dtype=object, keep_default_na=False, na_values=[""])
    rename = {}
    for c in df.columns:
        canon = _LOOKUP.get(norm(c))
        if canon and canon not in rename.values():
            rename[c] = canon
            MAPPING_LOG.append({"file": pathlib.Path(path).name, "sheet": sheet,
                                "raw_column": str(c).replace("\n", " "), "canonical": canon})
    df = df.rename(columns=rename)
    if not keep_unmapped:
        df = df[[c for c in df.columns if c in ALIASES]]
    for c in df.columns:
        if c in ID_COLS:
            df[c] = clean_id(df[c])
        elif c in NUM_COLS:
            df[c] = pd.to_numeric(df[c].replace({" ": None, ".": None}), errors="coerce")
        elif df[c].dtype == object:
            df[c] = df[c].astype("string").str.strip()
    # EIA appends footnote rows (e.g. "NOTE: 'PR' designates ...") whose plant_id is non-numeric
    if "plant_id" in df:
        df = df[df["plant_id"].str.fullmatch(r"\d+", na=False)].copy()
    return df


# ---------------------------------------------------------------- file locators
def f860(year: int, kind: str) -> pathlib.Path:
    """kind in {'plant','generator','storage','owner'}; handles pre-2013 file names."""
    d = RAW / "eia860" / f"eia860{year}"
    pats = {
        "plant": ["2___Plant*", "Plant*"],
        "generator": ["3_1_Generator*", "Generator*"],
        "storage": ["3_4_Energy_Storage*"],
        "owner": ["4___Owner*", "Owner*"],
    }[kind]
    for p in pats:
        hits = sorted(glob.glob(str(d / p)))
        if hits:
            return pathlib.Path(hits[0])
    raise FileNotFoundError(f"{kind} file for {year} not found in {d}")


def sheet_kind(sheet: str) -> str:
    s = sheet.lower()
    if s.startswith(("exist", "operable")):
        return "operable"
    if s.startswith("prop"):
        return "proposed"
    if s.startswith(("ret", "retired")):
        return "retired_canceled"
    return "other"


def write_mapping_log():
    pd.DataFrame(MAPPING_LOG).drop_duplicates().to_csv(DOCS / "column_mapping_log.csv", index=False)


# ---------------------------------------------------------------- ISO / RTO mapping
# Balancing-authority code -> ISO/RTO. Non-ISO BAs are grouped by NERC region / state below.
BA_TO_ISO = {
    "CISO": "CAISO", "ERCO": "ERCOT", "PJM": "PJM", "MISO": "MISO", "SWPP": "SPP",
    "NYIS": "NYISO", "ISNE": "ISO-NE",
}
WEST_STATES = {"AZ", "CA", "CO", "ID", "MT", "NV", "NM", "OR", "UT", "WA", "WY"}
SOUTHEAST_STATES = {"AL", "FL", "GA", "MS", "NC", "SC", "TN", "KY", "VA", "AR", "LA"}


# Western non-ISO BAs whose plants can sit in non-WECC NERC regions (e.g. WACM plants in Nebraska, MRO)
WESTERN_NONISO_BA = {"WACM", "WAUW", "PSCO", "PACE", "PACW", "NWMT", "IPCO", "AZPS", "SRP", "TEPC",
                     "PNM", "EPE", "NEVP", "BPAT"}
# Manual overrides where the reported BA code contradicts the plant's state and NERC region.
ISO_OVERRIDES = {
    "67241": ("ISO-NE", "MA plant, NERC NPCC, but BA code reported as SOCO (Southern Co.)"),
    "68906": ("ERCOT", "TX plant, NERC TRE, but BA code reported as DOPD (Douglas Co. PUD, WA)"),
}


def map_iso_plant(plant_id, ba_code, nerc, state) -> str:
    if str(plant_id) in ISO_OVERRIDES:
        return ISO_OVERRIDES[str(plant_id)][0]
    return map_iso(ba_code, nerc, state)


def map_iso(ba_code, nerc, state) -> str:
    """Rule (documented in cleaning log):
    1. BA code in the seven ISO/RTO BAs -> that ISO.
    2. AK, HI -> 'Non-ISO AK/HI'.
    3. NERC WECC, or western state with missing NERC -> 'Non-ISO West'.
    4. NERC SERC/FRCC, or southeastern state with missing NERC -> 'Non-ISO Southeast'.
    5. Anything else -> 'Non-ISO Other' (listed in log for manual review).
    """
    ba = (str(ba_code).strip().upper() if pd.notna(ba_code) else "")
    if ba in BA_TO_ISO:
        return BA_TO_ISO[ba]
    st = str(state).strip().upper() if pd.notna(state) else ""
    if st in {"AK", "HI"}:
        return "Non-ISO AK/HI"
    n = str(nerc).strip().upper() if pd.notna(nerc) else ""
    if n == "TRE":  # Texas RE footprint = ERCOT interconnection
        return "ERCOT"
    if ba in WESTERN_NONISO_BA or n == "WECC" or (not n and st in WEST_STATES):
        return "Non-ISO West"
    if n in {"SERC", "FRCC"} or (not n and st in SOUTHEAST_STATES):
        return "Non-ISO Southeast"
    return "Non-ISO Other"
