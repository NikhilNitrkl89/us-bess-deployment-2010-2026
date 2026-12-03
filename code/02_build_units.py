"""Step 2: build the clean battery unit (generator) table and site (plant) table.

Unit of analysis
  unit = (plant_id, gen_id) with prime mover 'BA' (battery) in any EIA-860 vintage 2010-2025.
  site = plant_id (all battery units at one EIA plant aggregated).

Inputs : data/interim/{storage_long,gen_long,plant_long,owner_long}.pkl  (from 01_parse_eia860.py)
Outputs: data/processed/bess_units.csv, bess_sites.csv
         data/processed/asreported_by_report_year.csv  (snapshot totals for reconciliation)
         docs/cleaning_counts.json                      (every count quoted in the cleaning log)
"""
import json

import numpy as np
import pandas as pd

from common import DOCS, INTERIM, PROCESSED, map_iso_plant

PROCESSED.mkdir(parents=True, exist_ok=True)
LAST = 2025
KEY = ["plant_id", "gen_id"]
C = {}  # counts for the cleaning log

S = pd.read_pickle(INTERIM / "storage_long.pkl")
G = pd.read_pickle(INTERIM / "gen_long.pkl")
P = pd.read_pickle(INTERIM / "plant_long.pkl")
O = pd.read_pickle(INTERIM / "owner_long.pkl")

# ------------------------------------------------------------------ 0. exclusions (non-battery storage)
s_last = S[(S.report_year == LAST) & (S.sheet_kind == "operable")]
C["excluded_nonbattery_2025_schedule3_4"] = (
    s_last[s_last.prime_mover != "BA"].groupby("prime_mover")
    .agg(units=("gen_id", "size"), mw=("nameplate_mw", "sum")).round(1).to_dict("index"))
g_last = G[(G.report_year == LAST) & (G.sheet_kind == "operable")]
ps = g_last[g_last.prime_mover == "PS"]
C["excluded_pumped_storage_2025"] = {"units": int(len(ps)), "mw": round(float(ps.nameplate_mw.sum()), 1)}

# ------------------------------------------------------------------ 1. battery universe
SB = S[S.prime_mover == "BA"].copy()
GB = G[G.prime_mover == "BA"].copy()
op_keys = pd.concat([SB[SB.sheet_kind == "operable"][KEY], GB[GB.sheet_kind == "operable"][KEY]])
ret_S = SB[(SB.sheet_kind == "retired_canceled") & (SB.status == "RE")]
ret_G = GB[(GB.sheet_kind == "retired_canceled") & (GB.status == "RE")]
universe = pd.concat([op_keys, ret_S[KEY], ret_G[KEY]]).drop_duplicates().reset_index(drop=True)
C["universe_units_ever_operable_or_retired"] = int(len(universe))

# Units that only ever appear as canceled / postponed are not in the universe (never operated).
cn = pd.concat([SB[SB.status.isin(["CN", "IP"])][KEY], GB[GB.status.isin(["CN", "IP"])][KEY]]).drop_duplicates()
C["canceled_or_postponed_never_operated"] = int(len(cn.merge(universe, how="left", indicator=True)
                                                    .query("_merge=='left_only'")))

# ------------------------------------------------------------------ 2. latest record per unit
# Precedence: latest report year; within a year operable > retired. 3_4 (storage) preferred over 3_1.
def latest(df, rank_col="sheet_kind"):
    order = {"operable": 0, "retired_canceled": 1, "proposed": 2}
    d = df.assign(_r=df[rank_col].map(order)).sort_values(["report_year", "_r"], ascending=[False, True])
    return d.drop_duplicates(KEY).drop(columns="_r")

s_lat = latest(SB[SB.sheet_kind != "proposed"])
g_lat = latest(GB[GB.sheet_kind != "proposed"])
U = universe.merge(s_lat.add_prefix("s_").rename(columns={"s_plant_id": "plant_id", "s_gen_id": "gen_id"}),
                   on=KEY, how="left")
U = U.merge(g_lat.add_prefix("g_").rename(columns={"g_plant_id": "plant_id", "g_gen_id": "gen_id"}),
            on=KEY, how="left")

def pick(a, b):  # prefer storage schedule, fall back to generator schedule
    return U[a].combine_first(U[b])

for f in ["utility_id", "utility_name", "plant_name", "state", "county", "nameplate_mw", "summer_mw",
          "operating_year", "operating_month", "sector_name", "technology"]:
    U[f] = pick(f"s_{f}", f"g_{f}")
U["last_report_year"] = np.fmax(U.s_report_year, U.g_report_year)
U["in_schedule_3_4"] = U.s_report_year.notna()

# ------------------------------------------------------------------ 3. status & retirement
in_last_op = set(map(tuple, SB[(SB.report_year == LAST) & (SB.sheet_kind == "operable")][KEY].values)) | \
             set(map(tuple, GB[(GB.report_year == LAST) & (GB.sheet_kind == "operable")][KEY].values))
ret_all = pd.concat([ret_S, ret_G]).sort_values("report_year", ascending=False).drop_duplicates(KEY)
U = U.merge(ret_all[KEY + ["retirement_year", "retirement_month"]], on=KEY, how="left")
U["status_2025"] = np.where([tuple(k) in in_last_op for k in U[KEY].values], "operating",
                            np.where(U.retirement_year.notna(), "retired", "dropped_from_reporting"))
# Retirement rule for 'dropped' units: assumed out of service after their last report year (flagged).
U["exit_year"] = U.retirement_year
m = U.status_2025 == "dropped_from_reporting"
U.loc[m, "exit_year"] = U.loc[m, "last_report_year"] + 1
U["exit_year_imputed"] = m
C["status_2025"] = U.status_2025.value_counts().to_dict()
C["dropped_units_detail"] = U.loc[m, KEY + ["plant_name", "state", "nameplate_mw", "operating_year",
                                          "last_report_year"]].astype(str).to_dict("records")
C["operating_units_retired_flag_conflict"] = int(((U.status_2025 == "operating") & U.retirement_year.notna()).sum())

# ------------------------------------------------------------------ 4. energy capacity (MWh)
mwh = SB[SB.energy_mwh.notna() & (SB.sheet_kind != "proposed")].sort_values("report_year")
first = mwh.drop_duplicates(KEY, keep="first")[KEY + ["report_year", "energy_mwh", "nameplate_mw"]]
last = mwh.drop_duplicates(KEY, keep="last")[KEY + ["report_year", "energy_mwh", "nameplate_mw"]]
U = U.merge(first.rename(columns={"report_year": "mwh_first_year", "energy_mwh": "mwh_first",
                                  "nameplate_mw": "mw_at_mwh_first"}), on=KEY, how="left")
U = U.merge(last.rename(columns={"report_year": "mwh_last_year", "energy_mwh": "mwh_last",
                                 "nameplate_mw": "mw_at_mwh_last"}), on=KEY, how="left")
U["energy_mwh"] = U.s_energy_mwh
U["mwh_source"] = np.where(U.s_energy_mwh.notna(), "latest_record", None)
fill = U.energy_mwh.isna() & U.mwh_last.notna()
U.loc[fill, "energy_mwh"] = U.loc[fill, "mwh_last"]
U.loc[fill, "mwh_source"] = "most_recent_nonmissing_year"
U["mwh_source"] = U.mwh_source.fillna("missing")
C["mwh_source"] = U.mwh_source.value_counts().to_dict()
# Valid duration requires MW>0 and MWh>0
U["mw_valid"] = U.nameplate_mw > 0
U["duration_h"] = np.where(U.mw_valid & (U.energy_mwh > 0), U.energy_mwh / U.nameplate_mw, np.nan)
U["mwh_change_pct"] = np.where(U.mwh_first > 0, 100 * (U.mwh_last / U.mwh_first - 1), np.nan)
C["units_mw_nonpositive"] = U.loc[~U.mw_valid, KEY + ["plant_name", "nameplate_mw"]].astype(str).to_dict("records")
C["units_mwh_changed_gt5pct_across_vintages"] = int((U.mwh_change_pct.abs() > 5).sum())

# ------------------------------------------------------------------ 5. plant attributes, ISO
def plant_latest(field):
    d = P[P[field].notna()].sort_values("report_year").drop_duplicates("plant_id", keep="last")
    return d.set_index("plant_id")[field]

for f in ["latitude", "longitude", "nerc_region", "ba_code", "ba_name"]:
    U[f] = U.plant_id.map(plant_latest(f))
U["iso"] = [map_iso_plant(p, b, n, s) for p, b, n, s in zip(U.plant_id, U.ba_code, U.nerc_region, U.state)]
C["iso_nonISO_other_units"] = U.loc[U.iso == "Non-ISO Other", ["plant_id", "state", "ba_code", "nerc_region"]] \
    .drop_duplicates().astype(str).to_dict("records")
C["missing_latlon_units"] = int(U.latitude.isna().sum())
C["missing_ba_units"] = int(U.ba_code.isna().sum())

# ------------------------------------------------------------------ 6. hybrid / co-location
# Rule: in the unit's last report year, the same plant_id has an operable (or, for retired units,
# operable/retired) generator with energy source SUN (or prime mover PV) -> solar; WND (or WT/WS) -> wind;
# any other non-battery generator -> 'other generation' (mostly thermal).
SOLAR = lambda d: (d.energy_source_1 == "SUN") | d.prime_mover.isin(["PV"])
WIND = lambda d: (d.energy_source_1 == "WND") | d.prime_mover.isin(["WT", "WS"])
nb = G[(G.prime_mover != "BA") & (G.sheet_kind != "proposed")].copy()
nb["is_solar"], nb["is_wind"] = SOLAR(nb), WIND(nb)
nb["is_other"] = ~(nb.is_solar | nb.is_wind)
pf = nb.groupby(["plant_id", "report_year"])[["is_solar", "is_wind", "is_other"]].any().reset_index()
# for operating units only count generators that are operable in that year
nb_op = nb[nb.sheet_kind == "operable"].groupby(["plant_id", "report_year"])[["is_solar", "is_wind", "is_other"]] \
    .any().reset_index()
U["ref_year"] = U.last_report_year
U = U.merge(nb_op.rename(columns={"report_year": "ref_year"}), on=["plant_id", "ref_year"], how="left")
for c in ["is_solar", "is_wind", "is_other"]:
    U[c] = U[c].fillna(False).astype(bool)
U["hybrid_class"] = np.select(
    [U.is_solar & U.is_wind, U.is_solar, U.is_wind, U.is_other],
    ["Co-located solar+wind", "Co-located solar", "Co-located wind", "Co-located other generation"],
    default="Standalone")
U["colocated_vre"] = U.hybrid_class.isin(["Co-located solar+wind", "Co-located solar", "Co-located wind"])
C["hybrid_class_units"] = U.hybrid_class.value_counts().to_dict()

# Direct-support links (2023+ schedule): storage supporting a generator at a *different* plant
ds = U[[c for c in U.columns if c.startswith("s_ds_plant")]].replace("", pd.NA)
other = pd.concat([(ds[c].notna() & (ds[c] != U.plant_id)) for c in ds.columns], axis=1).any(axis=1)
U["direct_support_other_plant"] = U.s_direct_support.fillna("").str.upper().eq("Y") & other
C["direct_support_to_other_plant_units"] = int(U.direct_support_other_plant.sum())

# ------------------------------------------------------------------ 7. coupling (reported 2023+ only)
def yn(col):
    return U[col].fillna("").str.upper().eq("Y")

U["coupling"] = np.select([yn("s_cpl_dc_tight"), yn("s_cpl_dc"), yn("s_cpl_ac"), yn("s_cpl_independent")],
                          ["DC tightly coupled", "DC coupled", "AC coupled", "Independent"], default=None)
U.loc[U.s_report_year < 2023, "coupling"] = "Not reported (pre-2023 form)"
# EIA asks the coupling question of storage tied to another generator; blanks at standalone sites are
# therefore 'not applicable', blanks at co-located sites are genuinely unreported.
blank = U.coupling.isna()
U.loc[blank & (U.hybrid_class == "Standalone"), "coupling"] = "Blank (standalone)"
U["coupling"] = U.coupling.fillna("Blank (co-located)")
C["coupling_units"] = U.coupling.value_counts().to_dict()

# ------------------------------------------------------------------ 8. use cases (latest + first record)
UC = [c for c in S.columns if c.startswith("uc_")]
firstS = SB[SB.sheet_kind != "proposed"].sort_values("report_year").drop_duplicates(KEY, keep="first")
U = U.merge(firstS[KEY + UC + ["report_year"]].rename(columns={**{c: f"first_{c}" for c in UC},
                                                               "report_year": "uc_first_year"}),
            on=KEY, how="left")
for c in UC:
    U[c] = U[f"s_{c}"].fillna("").str.upper().map({"PR": "primary", "Y": "yes"}).fillna("no")
    U.loc[~U.in_schedule_3_4, c] = None
    U[f"first_{c}"] = U[f"first_{c}"].fillna("").str.upper().map({"PR": "primary", "Y": "yes"}).fillna("no")
U["primary_use"] = U[UC].apply(lambda r: next((c[3:] for c in UC if r[c] == "primary"), None), axis=1)

# ------------------------------------------------------------------ 9. chemistry, enclosure
U["chemistry"] = U.s_storage_tech_1.fillna("Not reported")
U["enclosure"] = U.s_enclosure

# ------------------------------------------------------------------ 10. ownership
own = O.sort_values("report_year").drop_duplicates(KEY + ["owner_id"], keep="last")
own = own[own.report_year == own.groupby(KEY).report_year.transform("max")]
prim = own.sort_values("pct_owned", ascending=False).drop_duplicates(KEY)
U = U.merge(prim[KEY + ["owner_id", "owner_name", "pct_owned"]], on=KEY, how="left")
U["owner_source"] = np.where(U.owner_id.notna(), "Schedule 4 (largest share)", "Operator (Schedule 3)")
U["owner_id"] = U.owner_id.fillna(U.utility_id)
U["owner_name"] = U.owner_name.fillna(U.utility_name)
U["ownership_type"] = U.g_ownership
C["owner_source"] = U.owner_source.value_counts().to_dict()

# ------------------------------------------------------------------ 11. tidy & write units
U["op_date"] = pd.to_datetime(dict(year=U.operating_year, month=U.operating_month.fillna(6), day=1),
                              errors="coerce")
keep = (KEY + ["plant_name", "utility_id", "utility_name", "owner_id", "owner_name", "owner_source",
               "ownership_type", "state", "county", "latitude", "longitude", "nerc_region", "ba_code",
               "ba_name", "iso", "sector_name", "operating_year", "operating_month", "op_date",
               "status_2025", "retirement_year", "exit_year", "exit_year_imputed", "last_report_year",
               "in_schedule_3_4", "nameplate_mw", "summer_mw", "energy_mwh", "mwh_source", "mw_valid",
               "duration_h", "mwh_first", "mwh_first_year", "mwh_last", "mwh_last_year", "mwh_change_pct",
               "chemistry", "enclosure", "hybrid_class", "colocated_vre", "is_solar", "is_wind", "is_other",
               "direct_support_other_plant", "coupling", "primary_use", "uc_first_year"]
        + UC + [f"first_{c}" for c in UC])
U = U[keep].sort_values(["operating_year", "plant_id", "gen_id"])
U.to_csv(PROCESSED / "bess_units.csv", index=False)
C["units_written"] = int(len(U))
C["operating_year_missing"] = int(U.operating_year.isna().sum())

# ------------------------------------------------------------------ 12. sites (plant-level)
site = U.groupby("plant_id").agg(
    plant_name=("plant_name", "first"), state=("state", "first"), iso=("iso", "first"),
    latitude=("latitude", "first"), longitude=("longitude", "first"),
    n_units=("gen_id", "size"), first_op_year=("operating_year", "min"), last_op_year=("operating_year", "max"),
    mw_total=("nameplate_mw", "sum"), mwh_total=("energy_mwh", lambda x: x.sum(min_count=1)),
    mwh_missing_units=("energy_mwh", lambda x: int(x.isna().sum())),
    hybrid_class=("hybrid_class", "first"), owner_name=("owner_name", "first"),
    n_operating_units=("status_2025", lambda x: int((x == "operating").sum()))).reset_index()
site["duration_h"] = site.mwh_total / site.mw_total.where(site.mw_total > 0)
site.to_csv(PROCESSED / "bess_sites.csv", index=False)
C["sites_written"] = int(len(site))

# ------------------------------------------------------------------ 13. as-reported snapshots
snap_g = GB[GB.sheet_kind == "operable"].groupby("report_year").agg(
    units_3_1=("gen_id", "size"), mw_3_1=("nameplate_mw", "sum"))
snap_s = SB[SB.sheet_kind == "operable"].groupby("report_year").agg(
    units_3_4=("gen_id", "size"), mw_3_4=("nameplate_mw", "sum"), mwh_3_4=("energy_mwh", "sum"))
snap = snap_g.join(snap_s, how="left").round(1)
snap.to_csv(PROCESSED / "asreported_by_report_year.csv")
print(snap.to_string())

(DOCS / "cleaning_counts.json").write_text(json.dumps(C, indent=2, default=str))
print(json.dumps({k: v for k, v in C.items() if "detail" not in k and "nonISO" not in k}, indent=1, default=str))
