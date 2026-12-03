"""Step 8: robustness checks requested in the internal mock review.
R1 site size by *phase* (plant x commissioning year) instead of whole-site-at-first-year.
R2 standalone share of MW added within each ISO by year (composition vs within-market change).
R3 operations metrics excluding plants with any battery unit reporting MWh == MW.
Outputs: outputs/tables/T32-T34.
"""
import numpy as np
import pandas as pd
import pymannkendall as mk

from common import PROCESSED, ROOT

T = ROOT / "outputs" / "tables"
U = pd.read_csv(PROCESSED / "bess_units.csv", dtype={"plant_id": str})
U["year"] = U.operating_year.astype(int)

# R1 phase-level size
ph = U.groupby(["plant_id", "year"]).agg(mw=("nameplate_mw", "sum")).reset_index()
rows = []
for y, g in ph.groupby("year"):
    if y < 2012:
        continue
    rows.append({"year": y, "phases": len(g), "phase_median_mw": g.mw.median(), "phase_p90_mw": g.mw.quantile(.9),
                 "phase_max_mw": g.mw.max(), "share_phases_ge100mw_pct": 100 * (g.mw >= 100).mean(),
                 "share_mw_in_phases_ge100mw_pct": 100 * g.loc[g.mw >= 100, "mw"].sum() / g.mw.sum()})
R1 = pd.DataFrame(rows).round(2)
R1.to_csv(T / "T32_phase_size_by_year.csv", index=False)
s = R1[R1.phases >= 5].set_index("year")
t = mk.original_test(np.log10(s.phase_median_mw).values)
print(R1.tail(6).to_string()); print("MK log10 median phase MW: tau=%.3f p=%.5f" % (t.Tau, t.p))

# R2 standalone share by ISO
a = U[U.year.between(2019, 2025)]
R2 = a.groupby(["iso", "year"]).apply(lambda d: pd.Series({
    "mw": d.nameplate_mw.sum(),
    "standalone_pct": 100 * d.loc[d.hybrid_class == "Standalone", "nameplate_mw"].sum() / d.nameplate_mw.sum()}),
    include_groups=False).reset_index()
R2p = R2.pivot(index="iso", columns="year", values="standalone_pct").round(1)
R2p.to_csv(T / "T33_standalone_share_by_iso_year.csv")
print(R2p.loc[["CAISO", "ERCOT", "Non-ISO West", "Non-ISO Southeast"]].to_string())
# shift-share: national standalone share change 2023->2025 decomposed into within-ISO and mix effects
def nat(y): return a[a.year == y]
w = {}
for y in [2023, 2025]:
    d = nat(y); g = d.groupby("iso")
    w[y] = pd.DataFrame({"share_mw": g.nameplate_mw.sum() / d.nameplate_mw.sum(),
                         "sa": g.apply(lambda x: x.loc[x.hybrid_class == "Standalone", "nameplate_mw"].sum()
                                       / x.nameplate_mw.sum(), include_groups=False)})
j = w[2023].add_suffix("_23").join(w[2025].add_suffix("_25"), how="outer").fillna(0)
W0, W1, P0, P1 = j.share_mw_23, j.share_mw_25, j.sa_23, j.sa_25
tot = 100 * ((W1 * P1).sum() - (W0 * P0).sum())
# Exact identity: S1 - S0 = sum(W0 dP) + sum(dW P0) + sum(dW dP)   (base-year 3-term)
within_base, mix_base, inter = 100 * (W0 * (P1 - P0)).sum(), 100 * ((W1 - W0) * P0).sum(), 100 * ((W1 - W0) * (P1 - P0)).sum()
# Symmetric (Shapley) 2-term split: interaction shared equally
within_sh, mix_sh = 100 * (((W0 + W1) / 2) * (P1 - P0)).sum(), 100 * ((W1 - W0) * ((P0 + P1) / 2)).sum()
assert abs(within_base + mix_base + inter - tot) < 1e-9 and abs(within_sh + mix_sh - tot) < 1e-9
print(f"standalone share change 2023->2025: total {tot:.2f} pp; Shapley within {within_sh:.2f} + mix {mix_sh:.2f}; "
      f"base-year within {within_base:.2f} + mix {mix_base:.2f} + interaction {inter:.2f}")
pd.DataFrame([{"total_pp": tot, "shapley_within_pp": within_sh, "shapley_mix_pp": mix_sh,
               "base_within_pp": within_base, "base_mix_pp": mix_base, "base_interaction_pp": inter,
               "shapley_within_share_pct": 100 * within_sh / tot}]).round(2) \
    .to_csv(T / "T33b_standalone_shift_share_2023_2025.csv", index=False)

# R3 ops excluding suspect plants
O = pd.read_csv(PROCESSED / "ops_plant_year_filtered.csv", dtype={"plant_id": str})
sus = set(U.loc[np.isclose(U.energy_mwh, U.nameplate_mw), "plant_id"])
rows = []
for excl in [False, True]:
    o = O[~O.plant_id.isin(sus)] if excl else O
    for y, g in o.groupby("year"):
        rows.append({"excl_mwh_eq_mw": excl, "year": y, "plants": len(g),
                     "cap_wtd_cycles": g.gross_discharge_mwh.sum() / g.mwh.sum(),
                     "median_cycles": g.cycles.median(),
                     "energy_wtd_rte": g.gross_discharge_mwh.sum() / g.charge_mwh.sum()})
R3 = pd.DataFrame(rows).round(3)
R3.to_csv(T / "T34_ops_sensitivity_excl_suspect.csv", index=False)
print(R3[R3.year.isin([2021, 2023, 2025])].to_string())

# Q2.1 planned duration by ISO from EIA-860 2025 Proposed sheet (has MWh)
from common import INTERIM, map_iso_plant
S = pd.read_pickle(INTERIM / "storage_long.pkl")
P = pd.read_pickle(INTERIM / "plant_long.pkl")
pp = S[(S.prime_mover == "BA") & (S.report_year == 2025) & (S.sheet_kind == "proposed")].copy()
pl = P[P.report_year == 2025].drop_duplicates("plant_id").set_index("plant_id")
pp["iso"] = [map_iso_plant(p, pl.ba_code.get(p), pl.nerc_region.get(p), st) for p, st in zip(pp.plant_id, pp.state)]
q = pp.groupby("iso").agg(units=("gen_id", "size"), mw=("nameplate_mw", "sum"), mwh=("energy_mwh", "sum"))
q["mw_wtd_h"] = q.mwh / q.mw
q.sort_values("mw", ascending=False).round(2).to_csv(T / "T36_proposed_duration_by_iso_2025.csv")
print(q.sort_values("mw", ascending=False).round(2).to_string())


# T35 trend tests robust to serial correlation (original, Hamed-Rao, Yue-Wang modified Mann-Kendall)
d6 = pd.read_csv(T / "T06_duration_by_cohort.csv").set_index("year")
d6 = d6[(d6.n >= 5) & (d6.index >= 2012)]
s9 = pd.read_csv(T / "T09_site_size_by_cohort.csv").set_index("year")
s9 = s9[(s9.units >= 5) & (s9.index >= 2012)]
rows = []
for lab, x in [("MW-weighted duration", d6.mw_wtd_mean_h), ("Median unit duration", d6.median_h),
               ("log10 median site MW", np.log10(s9.site_median_mw)),
               ("Share of new sites >=100 MW", s9.share_sites_ge100mw_pct)]:
    o, h, yw = mk.original_test(x.values), mk.hamed_rao_modification_test(x.values), mk.yue_wang_modification_test(x.values)
    rows.append({"series": lab, "n": len(x), "mk_p": round(o.p, 5), "hamed_rao_p": round(h.p, 5),
                 "yue_wang_p": round(yw.p, 5), "sen": round(o.slope, 4)})
pd.DataFrame(rows).to_csv(T / "T35_trend_tests_autocorr_robust.csv", index=False)
print(pd.DataFrame(rows).to_string())

# T41 ownership concentration within each ISO/region (end-2025 stock), reported-owner and parent level.
# Storage services are procured regionally, so regional HHI is the more relevant market-structure measure.
xw = pd.read_csv(PROCESSED / "owner_parent_crosswalk.csv", dtype={"owner_id": str})
Uo = pd.read_csv(PROCESSED / "bess_units.csv", dtype={"plant_id": str, "owner_id": str})
Uo = Uo[Uo.status_2025 == "operating"].merge(xw[["owner_id", "parent_company"]], on="owner_id", how="left")
Uo["parent_company"] = Uo.parent_company.fillna(Uo.owner_name)
def hhi(s):
    s = 100 * s / s.sum(); return float((s ** 2).sum())
rows = []
for iso, g in Uo.groupby("iso"):
    par = g.groupby("parent_company").nameplate_mw.sum().sort_values(ascending=False)
    rows.append({"iso": iso, "mw": g.nameplate_mw.sum(), "owners_reported": g.owner_name.nunique(),
                 "parents": len(par), "hhi_reported_owner": hhi(g.groupby("owner_name").nameplate_mw.sum()),
                 "hhi_parent": hhi(par), "top_parent": par.index[0], "top_parent_share_pct": 100 * par.iloc[0] / par.sum(),
                 "top3_parent_share_pct": 100 * par.iloc[:3].sum() / par.sum()})
t41 = pd.DataFrame(rows).sort_values("mw", ascending=False).round(1)
t41.to_csv(T / "T41_ownership_hhi_by_iso_2025.csv", index=False)
print(t41.to_string())
