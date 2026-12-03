"""Step 4: compute the summary metrics for RQ1-RQ8 and write tables to outputs/tables/.

Conventions (also stated in the Methods section)
  * Trend series use the retrospective cohort built from EIA-860 2025 Final (see cleaning log section 5).
  * 2026 values come from EIA-860M (October 2026, preliminary) and are kept in separate tables.
  * Duration bins: <1 h, 1-<2 h, 2-<3.75 h, '~4 h' = [3.75, 4.25), >=4.25 h ('>4 h').
  * 'Site cohort' = plant_id grouped by the commissioning year of its first battery unit; site size is the
    plant's total battery MW/MWh across all units (phases) ever built.
  * HHI = sum of squared percentage shares (0-10,000).
"""
import json

import numpy as np
import pandas as pd
import pymannkendall as mk
from scipy import stats

from common import DOCS, PROCESSED, ROOT, map_iso, map_iso_plant

T = ROOT / "outputs" / "tables"
T.mkdir(parents=True, exist_ok=True)
YEARS = range(2010, 2026)
R = {}  # headline numbers -> docs/metrics_headline.json

U = pd.read_csv(PROCESSED / "bess_units.csv", dtype={"plant_id": str, "gen_id": str, "owner_id": str,
                                                      "utility_id": str})
U["year"] = U.operating_year.astype(int)
U["has_mwh"] = U.energy_mwh.notna() & (U.energy_mwh > 0) & (U.nameplate_mw > 0)


def dur_bin(h):
    return pd.cut(h, [0, 1, 2, 3.75, 4.25, np.inf], right=False,
                  labels=["<1 h", "1-2 h", "2-<3.75 h", "~4 h", ">4 h"])


U["dur_bin"] = dur_bin(U.duration_h)


def alive(y):
    return U[(U.year <= y) & (U.exit_year.isna() | (U.exit_year > y))]


def wq(x, w, q):
    """Weighted quantile."""
    i = np.argsort(x.values)
    x, w = x.values[i], w.values[i]
    c = np.cumsum(w) / w.sum()
    return float(np.interp(q, c, x))


def hhi(shares):
    s = shares / shares.sum() * 100
    return float((s ** 2).sum())


# ---------------------------------------------------------------- RQ1 additions & stock, national
rows = []
for y in YEARS:
    a, s = U[U.year == y], alive(y)
    rows.append({"year": y, "add_units": len(a), "add_mw": a.nameplate_mw.sum(),
                 "add_mwh": a.energy_mwh.sum(), "stock_units": len(s), "stock_mw": s.nameplate_mw.sum(),
                 "stock_mwh": s.energy_mwh.sum(), "retired_mw_in_year": U[U.exit_year == y].nameplate_mw.sum()})
nat = pd.DataFrame(rows).round(1)
pre = U[U.year < 2010]
R["pre2010_units_mw"] = [int(len(pre)), round(pre.nameplate_mw.sum(), 1)]
nat.to_csv(T / "T01_national_additions_stock.csv", index=False)

# by ISO and state (additions by year; stock 2025)
add_iso = U.pivot_table(index="year", columns="iso", values="nameplate_mw", aggfunc="sum", fill_value=0)
add_iso = add_iso.reindex(YEARS, fill_value=0).round(1)
add_iso.to_csv(T / "T02_additions_mw_by_iso_year.csv")
U.pivot_table(index="year", columns="iso", values="energy_mwh", aggfunc="sum", fill_value=0) \
    .reindex(YEARS, fill_value=0).round(1).to_csv(T / "T02b_additions_mwh_by_iso_year.csv")
s25 = alive(2025)
iso25 = s25.groupby("iso").agg(units=("gen_id", "size"), sites=("plant_id", "nunique"),
                               mw=("nameplate_mw", "sum"), mwh=("energy_mwh", "sum"))
iso25["share_mw_pct"] = 100 * iso25.mw / iso25.mw.sum()
iso25["mwh_per_mw"] = iso25.mwh / iso25.mw
iso25.sort_values("mw", ascending=False).round(2).to_csv(T / "T03_stock2025_by_iso.csv")

st = s25.groupby("state").agg(units=("gen_id", "size"), sites=("plant_id", "nunique"),
                              mw=("nameplate_mw", "sum"), mwh=("energy_mwh", "sum"),
                              first_year=("year", "min")).sort_values("mw", ascending=False)
st["share_mw_pct"] = 100 * st.mw / st.mw.sum()
st["cum_share_pct"] = st.share_mw_pct.cumsum()
st["mwh_per_mw"] = st.mwh / st.mw
for y0, y1 in [(2020, 2025)]:
    m0 = alive(y0).groupby("state").nameplate_mw.sum()
    st[f"mw_{y0}"] = m0.reindex(st.index).fillna(0)
st.round(2).head(15).to_csv(T / "T04_top15_states_2025.csv")
st.round(2).to_csv(T / "T04b_all_states_2025.csv")
R["states_with_bess_2025"] = int(len(st))

# by balancing authority (stock 2025)
s25.groupby(["ba_code", "ba_name"]).agg(units=("gen_id", "size"), mw=("nameplate_mw", "sum"),
                                       mwh=("energy_mwh", "sum")).sort_values("mw", ascending=False) \
    .round(1).to_csv(T / "T05_stock2025_by_ba.csv")

# ---------------------------------------------------------------- RQ2 duration
D = U[U.has_mwh]
rows = []
for y in YEARS:
    d = D[D.year == y]
    if d.empty:
        continue
    r = {"year": y, "n": len(d), "median_h": d.duration_h.median(),
         "mw_wtd_mean_h": d.energy_mwh.sum() / d.nameplate_mw.sum(),
         "p10_h": d.duration_h.quantile(.1), "p90_h": d.duration_h.quantile(.9)}
    for b in d.dur_bin.cat.categories:
        r[f"share_units_{b}"] = 100 * (d.dur_bin == b).mean()
        r[f"share_mw_{b}"] = 100 * d.loc[d.dur_bin == b, "nameplate_mw"].sum() / d.nameplate_mw.sum()
    rows.append(r)
dur = pd.DataFrame(rows).round(2)
dur.to_csv(T / "T06_duration_by_cohort.csv", index=False)
dur_iso = D[D.year >= 2018].groupby(["iso"]).apply(
    lambda d: pd.Series({"n": len(d), "median_h": d.duration_h.median(),
                         "mw_wtd_h": d.energy_mwh.sum() / d.nameplate_mw.sum(),
                         "share_mw_4h_or_more": 100 * d.loc[d.duration_h >= 3.75, "nameplate_mw"].sum()
                         / d.nameplate_mw.sum()}), include_groups=False).round(2)
dur_iso.to_csv(T / "T07_duration_by_iso_2018_2025.csv")
dur_iso_yr = D.groupby(["year", "iso"]).apply(
    lambda d: d.energy_mwh.sum() / d.nameplate_mw.sum(), include_groups=False).unstack().round(2)
dur_iso_yr.to_csv(T / "T07b_mw_wtd_duration_by_iso_year.csv")
# Year from which >=3.75 h systems are the majority of MW added in EVERY subsequent year that adds
# >= 20 MW (years adding < 20 MW are ignored as too small to be informative).
first4 = {}
for iso, g in list(D.groupby("iso")) + [("US", D)]:
    by = g.groupby("year").apply(lambda d: pd.Series({
        "mw": d.nameplate_mw.sum(),
        "share4": d.loc[d.duration_h >= 3.75, "nameplate_mw"].sum() / d.nameplate_mw.sum()}),
        include_groups=False)
    by = by[by.mw >= 20]
    ok = by.share4 > 0.5
    start = None
    for y in by.index[::-1]:
        if ok[y]:
            start = int(y)
        else:
            break
    first4[iso] = start
R["first_year_4h_sustained_majority_mw_by_iso"] = first4
long = D[D.duration_h >= 4.25]
R["gt4h_units_total"] = int(len(long))
R["gt4h_mw_total"] = round(long.nameplate_mw.sum(), 1)
long.groupby("year").agg(units=("gen_id", "size"), mw=("nameplate_mw", "sum"), max_h=("duration_h", "max"),
                         chem=("chemistry", lambda s: ",".join(sorted(set(s))))) \
    .round(2).to_csv(T / "T08_gt4h_by_year.csv")

# ---------------------------------------------------------------- RQ3 site size
S = pd.read_csv(PROCESSED / "bess_sites.csv", dtype={"plant_id": str})
S["year"] = S.first_op_year.astype(int)
rows = []
for y in YEARS:
    u, s = U[U.year == y], S[S.year == y]
    if u.empty:
        continue
    sm = s[s.mwh_total.notna()]
    rows.append({"year": y, "units": len(u), "unit_median_mw": u.nameplate_mw.median(),
                 "unit_p90_mw": u.nameplate_mw.quantile(.9), "unit_max_mw": u.nameplate_mw.max(),
                 "sites": len(s), "site_median_mw": s.mw_total.median(), "site_p90_mw": s.mw_total.quantile(.9),
                 "site_max_mw": s.mw_total.max(), "site_median_mwh": sm.mwh_total.median(),
                 "site_p90_mwh": sm.mwh_total.quantile(.9), "site_max_mwh": sm.mwh_total.max(),
                 "sites_ge100mw": int((s.mw_total >= 100).sum()),
                 "share_sites_ge100mw_pct": 100 * (s.mw_total >= 100).mean(),
                 "sites_ge1gwh": int((s.mwh_total >= 1000).sum()),
                 "share_mw_at_sites_ge100mw_pct": 100 * s.loc[s.mw_total >= 100, "mw_total"].sum() / s.mw_total.sum(),
                 "mw_wtd_median_site_mw": wq(s.mw_total, s.mw_total, .5)})
size = pd.DataFrame(rows).round(2)
size.to_csv(T / "T09_site_size_by_cohort.csv", index=False)
# Top 20 by battery MWh in operation at end-2025; total-ever columns kept for context (e.g. Moss Landing)
op_site = s25.groupby("plant_id").agg(mw_operating_2025=("nameplate_mw", "sum"),
                                      mwh_operating_2025=("energy_mwh", "sum"))
top20 = S.merge(op_site, on="plant_id").sort_values("mwh_operating_2025", ascending=False).head(20)
top20["duration_h_operating"] = top20.mwh_operating_2025 / top20.mw_operating_2025
top20 = top20[["plant_id", "plant_name", "state", "iso", "first_op_year", "last_op_year", "n_units",
               "n_operating_units", "mw_operating_2025", "mwh_operating_2025", "duration_h_operating",
               "mw_total", "mwh_total", "hybrid_class", "owner_name"]].round(2)
top20.to_csv(T / "T10_top20_sites_by_mwh.csv", index=False)
# largest-site timeline (record holder by cumulative site MWh at end of each year)
rec, best = [], None
for y in YEARS:
    a = U[(U.year <= y) & (U.exit_year.isna() | (U.exit_year > y))]
    g = a.groupby(["plant_id", "plant_name", "state"]).agg(mw=("nameplate_mw", "sum"), mwh=("energy_mwh", "sum"))
    if g.empty:
        continue
    top = g.sort_values("mwh", ascending=False).iloc[0]
    rec.append({"year": y, "plant_id": top.name[0], "plant_name": top.name[1], "state": top.name[2],
                "mw": top.mw, "mwh": top.mwh})
pd.DataFrame(rec).round(1).to_csv(T / "T11_largest_site_timeline.csv", index=False)

# ---------------------------------------------------------------- RQ4 hybrid / coupling
hyb = U.pivot_table(index="year", columns="hybrid_class", values="nameplate_mw", aggfunc="sum", fill_value=0)
hyb = hyb.reindex(YEARS, fill_value=0)
hyb_share = (100 * hyb.div(hyb.sum(axis=1), axis=0)).round(2)
hyb_share.to_csv(T / "T12_hybrid_share_mw_by_cohort.csv")
hyb_n = U.pivot_table(index="year", columns="hybrid_class", values="gen_id", aggfunc="count", fill_value=0)
hyb_n.reindex(YEARS, fill_value=0).to_csv(T / "T12b_hybrid_units_by_cohort.csv")
hyb_iso = s25.pivot_table(index="iso", columns="hybrid_class", values="nameplate_mw", aggfunc="sum", fill_value=0)
(100 * hyb_iso.div(hyb_iso.sum(axis=1), axis=0)).round(2).to_csv(T / "T13_hybrid_share_mw_by_iso_2025.csv")
# sensitivity: count cross-plant direct-support units as co-located VRE
U["colocated_vre_sens"] = U.colocated_vre | U.direct_support_other_plant
sens = U.groupby("year").apply(lambda d: pd.Series({
    "base_pct_mw": 100 * d.loc[d.colocated_vre, "nameplate_mw"].sum() / d.nameplate_mw.sum(),
    "sens_pct_mw": 100 * d.loc[d.colocated_vre_sens, "nameplate_mw"].sum() / d.nameplate_mw.sum()}),
    include_groups=False).round(2)
sens.to_csv(T / "T14_colocated_vre_sensitivity.csv")
cp = U[(U.year >= 2012) & U.hybrid_class.str.startswith("Co-located") & U.coupling.isin(
    ["AC coupled", "DC coupled", "DC tightly coupled", "Independent"])]
cpl = cp.pivot_table(index="year", columns="coupling", values="nameplate_mw", aggfunc="sum", fill_value=0)
(100 * cpl.div(cpl.sum(axis=1), axis=0)).round(2).join(cp.groupby("year").size().rename("n_units")) \
    .to_csv(T / "T15_coupling_share_mw_colocated_by_cohort.csv")

# ---------------------------------------------------------------- RQ5 use cases
UC = [c for c in U.columns if c.startswith("first_uc_")]
UU = U[U.in_schedule_3_4 & (U.year >= 2012)]
rows = []
for y, d in UU.groupby("year"):
    r = {"year": y, "n": len(d), "mw": d.nameplate_mw.sum()}
    for c in UC:
        k = c.replace("first_uc_", "")
        r[f"any_{k}"] = 100 * d.loc[d[c] != "no", "nameplate_mw"].sum() / d.nameplate_mw.sum()
        r[f"primary_{k}"] = 100 * d.loc[d[c] == "primary", "nameplate_mw"].sum() / d.nameplate_mw.sum()
    rows.append(r)
uc = pd.DataFrame(rows).round(2)
uc.to_csv(T / "T16_use_cases_share_mw_by_cohort.csv", index=False)
# fleet snapshot by report year (as reported each year, latest use flags in that vintage)
SL = pd.read_pickle(ROOT / "data/interim/storage_long.pkl")
SL = SL[(SL.prime_mover == "BA") & (SL.sheet_kind == "operable")]
rows = []
for y, d in SL.groupby("report_year"):
    r = {"report_year": y, "n": len(d), "mw": d.nameplate_mw.sum()}
    for c in [c for c in SL.columns if c.startswith("uc_")]:
        f = d[c].fillna("").str.upper()
        r[f"any_{c[3:]}"] = 100 * d.loc[f.isin(["Y", "PR"]), "nameplate_mw"].sum() / d.nameplate_mw.sum()
        r[f"primary_{c[3:]}"] = 100 * d.loc[f == "PR", "nameplate_mw"].sum() / d.nameplate_mw.sum()
    rows.append(r)
pd.DataFrame(rows).round(2).to_csv(T / "T17_use_cases_fleet_snapshot_by_report_year.csv", index=False)
R["primary_flag_coverage_by_report_year"] = SL.assign(
    has_pr=SL[[c for c in SL.columns if c.startswith("uc_")]].apply(
        lambda r: (r.fillna("").str.upper() == "PR").any(), axis=1)).groupby("report_year").has_pr.mean() \
    .round(3).to_dict()

# ---------------------------------------------------------------- RQ6 concentration
xw_path = ROOT / "data/processed/owner_parent_crosswalk.csv"
if xw_path.exists():
    xw = pd.read_csv(xw_path, dtype={"owner_id": str})
    U = U.merge(xw[["owner_id", "parent_company"]], on="owner_id", how="left")
    U["parent_company"] = U.parent_company.fillna(U.owner_name)
else:
    U["parent_company"] = U.owner_name
rows = []
for y in YEARS:
    s, a = alive(y), U[U.year == y]
    if len(s) < 5:
        continue
    rows.append({"year": y, "stock_mw": s.nameplate_mw.sum(),
                 "hhi_state_stock": hhi(s.groupby("state").nameplate_mw.sum()),
                 "hhi_iso_stock": hhi(s.groupby("iso").nameplate_mw.sum()),
                 "hhi_owner_reported_stock": hhi(s.groupby("owner_name").nameplate_mw.sum()),
                 "hhi_owner_parent_stock": hhi(s.groupby("parent_company").nameplate_mw.sum()),
                 "top1_state": s.groupby("state").nameplate_mw.sum().idxmax(),
                 "top1_state_share": 100 * s.groupby("state").nameplate_mw.sum().max() / s.nameplate_mw.sum(),
                 "top2_states_share": 100 * s.groupby("state").nameplate_mw.sum().nlargest(2).sum()
                 / s.nameplate_mw.sum(),
                 "top5_parents_share": 100 * s.groupby("parent_company").nameplate_mw.sum().nlargest(5).sum()
                 / s.nameplate_mw.sum(),
                 "hhi_state_additions": hhi(a.groupby("state").nameplate_mw.sum()) if len(a) else np.nan,
                 "n_states": s.state.nunique(), "n_parents": s.parent_company.nunique()})
pd.DataFrame(rows).round(1).to_csv(T / "T18_concentration_hhi.csv", index=False)
op25 = alive(2025)
op25.groupby("parent_company").agg(units=("gen_id", "size"), sites=("plant_id", "nunique"),
                                   mw=("nameplate_mw", "sum"), mwh=("energy_mwh", "sum")) \
    .sort_values("mw", ascending=False).assign(share_mw_pct=lambda d: 100 * d.mw / d.mw.sum()) \
    .head(25).round(2).to_csv(T / "T19_top_parents_2025.csv")

# ---------------------------------------------------------------- RQ7 operations (EIA-923)
E = pd.read_csv(PROCESSED / "eia923_bess_plant_year.csv", dtype={"plant_id": str})
E = E[(E.year >= 2017) & (E.year <= 2025)]
ops, filt = [], {}
for y in range(2017, 2026):
    a = alive(y)
    a_full = a[(a.year < y)]  # every battery unit at the plant online before 1 Jan
    pl = a.groupby("plant_id").agg(n=("gen_id", "size"), mwh=("energy_mwh", lambda x: x.sum(min_count=1)),
                                   mw=("nameplate_mw", "sum"), iso=("iso", "first"),
                                   first_year=("year", "min"), hybrid=("hybrid_class", "first"))
    pl["n_full"] = a_full.groupby("plant_id").size().reindex(pl.index).fillna(0)
    e = E[E.year == y].merge(pl.reset_index(), on="plant_id", how="left")
    f = {"plants_923": len(e)}
    e = e[e.n.notna()];                          f["matched_to_860"] = len(e)
    e = e[e.n_full == e.n];                      f["full_year_only"] = len(e)
    e = e[(e.mwh > 0) & (e.charge_mwh > 0) & (e.gross_discharge_mwh > 0)]; f["positive_flows"] = len(e)
    e["rte"] = e.gross_discharge_mwh / e.charge_mwh
    e["cycles"] = e.gross_discharge_mwh / e.mwh
    e = e[(e.rte >= 0.5) & (e.rte <= 1.0)];      f["rte_0.5_1.0"] = len(e)
    f["of_which_cycles_1000_2000"] = int(((e.cycles > 1000) & (e.cycles <= 2000)).sum())
    e = e[e.cycles <= 2000];                     f["cycles_le_2000"] = len(e)
    filt[y] = f
    ops.append(e)
O = pd.concat(ops, ignore_index=True)
O.to_csv(PROCESSED / "ops_plant_year_filtered.csv", index=False)
pd.DataFrame(filt).T.to_csv(T / "T20_ops_filter_counts.csv")
def opsum(g):
    return pd.Series({"plants": len(g), "mwh_cap": g.mwh.sum(),
                      "median_cycles": g.cycles.median(), "cap_wtd_cycles": g.gross_discharge_mwh.sum() / g.mwh.sum(),
                      "median_rte": g.rte.median(), "energy_wtd_rte": g.gross_discharge_mwh.sum() / g.charge_mwh.sum()})
O.groupby("year").apply(opsum, include_groups=False).round(3).to_csv(T / "T21_ops_by_year.csv")
O[O.year == 2025].groupby("iso").apply(opsum, include_groups=False).round(3).to_csv(T / "T22_ops_by_iso_2025.csv")
O.groupby(["year", "iso"]).apply(opsum, include_groups=False).round(3).to_csv(T / "T22b_ops_by_iso_year.csv")
O["vintage"] = pd.cut(O.first_year, [0, 2017, 2020, 2022, 2024], labels=["<=2017", "2018-20", "2021-22", "2023-24"])
O[O.year == 2025].groupby("vintage", observed=True).apply(opsum, include_groups=False).round(3) \
    .to_csv(T / "T23_ops_by_vintage_2025.csv")
O[O.year == 2025].groupby("hybrid").apply(opsum, include_groups=False).round(3) \
    .to_csv(T / "T23b_ops_by_hybrid_2025.csv")

# ---------------------------------------------------------------- RQ8 pipeline (EIA only)
M = pd.read_csv(PROCESSED / "eia860m_oct2026_bess.csv", dtype={"Plant ID": str, "Generator ID": str})
U_iso = U.drop_duplicates("plant_id").set_index("plant_id").iso
M["iso"] = M["Plant ID"].map(U_iso)
M["iso"] = M.iso.fillna(pd.Series([map_iso_plant(p, b, None, s) for p, b, s in zip(M["Plant ID"],
                                   M["Balancing Authority Code"], M["Plant State"])], index=M.index))
m26 = M[(M.sheet == "Operating") & (M["Operating Year"] == 2026)]
R["2026_ytd_860m"] = {"units": int(len(m26)), "mw": round(m26["Nameplate Capacity (MW)"].sum(), 1),
                      "mwh": round(m26["Nameplate Energy Capacity (MWh)"].sum(), 1),
                      "latest_month": int(m26["Operating Month"].max())}
m26.groupby("iso")["Nameplate Capacity (MW)"].sum().round(1).sort_values(ascending=False) \
    .to_csv(T / "T24_2026ytd_additions_by_iso.csv")
pl = M[M.sheet == "Planned"].copy()
pl["plan_year"] = pl["Planned Operation Year"].clip(upper=2031)
pp = pl.pivot_table(index="iso", columns="plan_year", values="Nameplate Capacity (MW)", aggfunc="sum",
                    fill_value=0).round(1)
pp.columns = [("2031+" if c == 2031 else int(c)) for c in pp.columns]
pp["total"] = pp.sum(axis=1)
pp.sort_values("total", ascending=False).to_csv(T / "T25_planned_860m_mw_by_iso_year.csv")
pl.groupby(["plan_year", "Status"])["Nameplate Capacity (MW)"].sum().unstack(fill_value=0).round(1) \
    .to_csv(T / "T26_planned_860m_mw_by_status_year.csv")
# historical realisation: units proposed in vintage V for operation by V+1 -> operable by 2025?
G = pd.read_pickle(ROOT / "data/interim/gen_long.pkl")
GB = G[G.prime_mover == "BA"]
ever_op = set(map(tuple, GB[GB.sheet_kind == "operable"][["plant_id", "gen_id"]].values))
rr = []
for v in range(2016, 2024):
    p = GB[(GB.report_year == v) & (GB.sheet_kind == "proposed") & (GB.planned_year <= v + 1)]
    if p.empty:
        continue
    done = [tuple(k) in ever_op for k in p[["plant_id", "gen_id"]].values]
    rr.append({"vintage": v, "units": len(p), "mw": p.nameplate_mw.sum(),
               "realised_units_pct": 100 * np.mean(done),
               "realised_mw_pct": 100 * p.loc[done, "nameplate_mw"].sum() / p.nameplate_mw.sum()})
pd.DataFrame(rr).round(1).to_csv(T / "T27_proposed_realisation_rate.csv", index=False)
# 860 2025 proposed (has MWh)
SP = SL_all = pd.read_pickle(ROOT / "data/interim/storage_long.pkl")
SP = SP[(SP.prime_mover == "BA") & (SP.report_year == 2025) & (SP.sheet_kind == "proposed")]
R["860_2025_proposed"] = {"units": int(len(SP)), "mw": round(SP.nameplate_mw.sum(), 1),
                          "mwh": round(SP.energy_mwh.sum(), 1),
                          "mw_wtd_duration_h": round(SP.energy_mwh.sum() / SP.nameplate_mw.sum(), 2)}

# ---------------------------------------------------------------- trend tests
def trend(series, label):
    s = series.dropna()
    t = mk.original_test(s.values)
    lr = stats.linregress(s.index.values.astype(float), s.values)
    ci = stats.t.ppf(.975, len(s) - 2) * lr.stderr
    return {"series": label, "years": f"{s.index.min()}-{s.index.max()}", "n_years": len(s),
            "mk_trend": t.trend, "mk_tau": round(t.Tau, 3), "mk_p": round(t.p, 5),
            "sen_slope_per_yr": round(t.slope, 4), "ols_slope": round(lr.slope, 4),
            "ols_95ci": f"[{lr.slope - ci:.4f}, {lr.slope + ci:.4f}]", "ols_r2": round(lr.rvalue ** 2, 3),
            "ols_p": round(lr.pvalue, 6)}

dd = dur[dur.n >= 5].set_index("year")
sz = size[size.units >= 5].set_index("year")
tests = [trend(dd.median_h, "Median unit duration (h)"),
         trend(dd.mw_wtd_mean_h, "MW-weighted duration (h)"),
         trend(np.log10(sz.unit_median_mw), "log10 median unit MW"),
         trend(np.log10(sz.site_median_mw), "log10 median site MW"),
         trend(sz.share_sites_ge100mw_pct, "Share of new sites >=100 MW (%)"),
         trend(hyb_share.loc[[y for y in hyb_share.index if hyb.loc[y].sum() > 0 and y in dd.index]]
               [[c for c in hyb_share.columns if c in ("Co-located solar", "Co-located solar+wind", "Co-located wind")]]
               .sum(axis=1), "Co-located VRE share of MW added (%)")]
# unit-level regression of log10(MW) and duration on commissioning year (2012-2025)
uu = U[(U.year >= 2012) & (U.nameplate_mw > 0)]
for col, lab in [(np.log10(uu.nameplate_mw), "unit-level log10 MW"), (uu.duration_h, "unit-level duration (h)")]:
    m = col.notna()
    lr = stats.linregress(uu.year[m], col[m])
    ci = stats.t.ppf(.975, m.sum() - 2) * lr.stderr
    tests.append({"series": lab, "years": "2012-2025", "n_years": int(m.sum()), "ols_slope": round(lr.slope, 4),
                  "ols_95ci": f"[{lr.slope - ci:.4f}, {lr.slope + ci:.4f}]", "ols_r2": round(lr.rvalue ** 2, 3),
                  "ols_p": round(lr.pvalue, 6)})
pd.DataFrame(tests).to_csv(T / "T28_trend_tests.csv", index=False)

# ---------------------------------------------------------------- key metrics by year (Table 4)
key = nat.set_index("year")[["add_units", "add_mw", "add_mwh", "stock_mw", "stock_mwh"]].join(
    dur.set_index("year")[["median_h", "mw_wtd_mean_h"]]).join(
    size.set_index("year")[["unit_median_mw", "site_median_mw", "site_max_mw", "sites_ge100mw"]]).join(
    hyb_share[[c for c in hyb_share.columns if c != "Standalone"]].sum(axis=1).rename("colocated_any_pct_mw"))
key.round(2).to_csv(T / "T00_key_metrics_by_year.csv")

(DOCS / "metrics_headline.json").write_text(json.dumps(R, indent=2, default=str))
print(key.round(1).to_string())
print(json.dumps(R, indent=1, default=str))

# ---------------------------------------------------------------- RQ2 sensitivity: MWh == MW flag
# Spot-checks found EIA MWh equal to MW at sites whose public specs are 2-4 h (e.g. Gemini, Guajillo).
# Sensitivity: drop every unit whose reported MWh equals its MW (1.0 h exactly).
D["mwh_eq_mw"] = np.isclose(D.energy_mwh, D.nameplate_mw)
rows = []
for y in YEARS:
    d = D[D.year == y]
    if d.empty:
        continue
    s = d[~d.mwh_eq_mw]
    rows.append({"year": y, "n_all": len(d), "n_flagged": int(d.mwh_eq_mw.sum()),
                 "flagged_mw_pct": 100 * d.loc[d.mwh_eq_mw, "nameplate_mw"].sum() / d.nameplate_mw.sum(),
                 "mw_wtd_h_all": d.energy_mwh.sum() / d.nameplate_mw.sum(),
                 "mw_wtd_h_excl": s.energy_mwh.sum() / s.nameplate_mw.sum() if len(s) else np.nan,
                 "median_h_all": d.duration_h.median(), "median_h_excl": s.duration_h.median(),
                 "share_mw_ge3.75h_all": 100 * d.loc[d.duration_h >= 3.75, "nameplate_mw"].sum() / d.nameplate_mw.sum(),
                 "share_mw_ge3.75h_excl": 100 * s.loc[s.duration_h >= 3.75, "nameplate_mw"].sum() / s.nameplate_mw.sum()
                 if len(s) else np.nan})
pd.DataFrame(rows).round(2).to_csv(T / "T29_duration_sensitivity_mwh_eq_mw.csv", index=False)
D[D.mwh_eq_mw & (D.year >= 2018)].groupby("iso").nameplate_mw.sum().round(1) \
    .to_csv(T / "T29b_mwh_eq_mw_mw_by_iso.csv")
