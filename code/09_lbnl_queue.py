"""Step 9: battery storage in U.S. interconnection queues (LBNL 'Queued Up', data through end-2025).

Source: data/raw/lbnl/lbnl_ix_queue_data_file_thru2025.xlsx, sheet '03. Complete Queue Data'
(project-level, 38,201 requests). Battery MW per request = sum of mw_k where type_k == 'Battery'.
Per the LBNL codebook, storage MW imputed by LBNL for hybrids with missing mw_2/mw_3 is NOT in this
file, so hybrid battery MW is a lower bound; we report the number of battery-containing requests
with missing battery MW.

Outputs (outputs/tables/): T37 active battery queue by region and configuration; T38 annual battery
requests by request year; T39 completion/withdrawal rates of battery-containing requests by request
cohort (status at end-2025) and by region; T40 median battery request size by request year.
"""
import json

import numpy as np
import pandas as pd

from common import DOCS, RAW, ROOT

T = ROOT / "outputs" / "tables"
f = RAW / "lbnl" / "lbnl_ix_queue_data_file_thru2025.xlsx"
q = pd.read_excel(f, sheet_name="03. Complete Queue Data", header=1)
q = q[q.q_id.astype(str) != "RETURN TO CONTENTS"].copy()
for k in (1, 2, 3):
    q[f"mw_{k}"] = pd.to_numeric(q[f"mw_{k}"], errors="coerce")
    q[f"is_bat_{k}"] = q[f"type_{k}"].astype(str).str.strip().eq("Battery")
q["has_battery"] = q[[f"is_bat_{k}" for k in (1, 2, 3)]].any(axis=1)
q["bat_mw"] = sum(np.where(q[f"is_bat_{k}"], q[f"mw_{k}"].fillna(0), 0) for k in (1, 2, 3))
q["bat_mw_missing"] = q.has_battery & (sum(np.where(q[f"is_bat_{k}"], q[f"mw_{k}"].isna(), False)
                                             for k in (1, 2, 3)) > 0)
q["config"] = np.where(q.type_clean.astype(str).eq("Battery"), "Standalone",
                       np.where(q.has_battery, "Hybrid", "No battery"))
q["q_year"] = pd.to_numeric(q.q_year, errors="coerce")
B = q[q.has_battery].copy()
R = {"requests_total": int(len(q)), "battery_requests": int(len(B)),
     "battery_requests_missing_mw": int(B.bat_mw_missing.sum()),
     "battery_requests_missing_mw_by_config": B[B.bat_mw_missing].config.value_counts().to_dict()}

# T37 active queue (status active at end-2025)
act = B[B.q_status == "active"]
t37 = act.pivot_table(index="region", columns="config", values="bat_mw", aggfunc="sum", fill_value=0) / 1000
t37["Total"] = t37.sum(axis=1)
t37 = t37.sort_values("Total", ascending=False)
t37.loc["U.S. total"] = t37.sum()
t37.round(1).to_csv(T / "T37_lbnl_active_battery_gw_by_region.csv")
R["active_battery_gw"] = round(float(t37.loc["U.S. total", "Total"]), 1)
R["active_battery_requests"] = int(len(act))
R["active_hybrid_share_pct"] = round(100 * float(t37.loc["U.S. total", "Hybrid"] / t37.loc["U.S. total", "Total"]), 1)
R["active_battery_ia_executed_gw"] = round(act.loc[act.IA_phase_clean == "IA Executed", "bat_mw"].sum() / 1000, 1)

# T38 annual requests
t38 = B[B.q_year.between(2010, 2025)].groupby(["q_year", "config"]).agg(
    n=("q_id", "size"), gw=("bat_mw", lambda x: x.sum() / 1000)).unstack(fill_value=0)
t38.columns = [f"{a}_{b}" for a, b in t38.columns]
t38.round(1).to_csv(T / "T38_lbnl_battery_requests_by_year.csv")

# T39 completion / withdrawal by cohort (capacity-weighted and by count), status as of end-2025
def rates(g):
    tot = g.bat_mw.sum()
    out = {"n": len(g), "gw": tot / 1000}
    for s in ["operational", "withdrawn", "active", "suspended"]:
        out[f"{s}_pct_mw"] = 100 * g.loc[g.q_status == s, "bat_mw"].sum() / tot if tot else np.nan
        out[f"{s}_pct_n"] = 100 * (g.q_status == s).mean()
    return pd.Series(out)

Bc = B[B.bat_mw > 0]
coh = pd.cut(Bc.q_year, [2009, 2015, 2017, 2019, 2021, 2023, 2025],
             labels=["2010-15", "2016-17", "2018-19", "2020-21", "2022-23", "2024-25"])
t39a = Bc.groupby(coh, observed=True).apply(rates, include_groups=False)
t39a.round(1).to_csv(T / "T39a_lbnl_battery_completion_by_cohort.csv")
old = Bc[Bc.q_year.between(2010, 2020)]
t39b = old.groupby("region").apply(rates, include_groups=False).sort_values("operational_pct_mw", ascending=False)
t39b.loc["U.S. total"] = rates(old)
t39b.round(1).to_csv(T / "T39b_lbnl_battery_completion_by_region_2010_2020.csv")
t39c = old.groupby("config").apply(rates, include_groups=False)
t39c.round(1).to_csv(T / "T39c_lbnl_battery_completion_by_config_2010_2020.csv")
R["completion_2010_2020_pct_mw"] = round(float(t39b.loc["U.S. total", "operational_pct_mw"]), 1)
R["withdrawn_2010_2020_pct_mw"] = round(float(t39b.loc["U.S. total", "withdrawn_pct_mw"]), 1)
R["completion_2010_2020_pct_n"] = round(float(t39b.loc["U.S. total", "operational_pct_n"]), 1)

# T40 request size
sa = Bc[Bc.config == "Standalone"]
t40 = sa[sa.q_year.between(2012, 2025)].groupby("q_year").bat_mw.agg(["size", "median", lambda x: x.quantile(.9)])
t40.columns = ["n_standalone", "median_mw", "p90_mw"]
t40.round(1).to_csv(T / "T40_lbnl_standalone_battery_request_size.csv")

# cross-check: operational battery capacity in queue data vs EIA
opn = B[B.q_status == "operational"].copy()
opn["on_year"] = pd.to_datetime(opn.on_date, errors="coerce").dt.year
R["operational_battery_gw_in_queue_data"] = round(opn.bat_mw.sum() / 1000, 1)

(DOCS / "lbnl_headline.json").write_text(json.dumps(R, indent=2, default=str))
print(json.dumps(R, indent=1, default=str))
print(t37.round(1).to_string())
print(t38.round(1).tail(8).to_string())
print(t39a.round(1)[["n", "gw", "operational_pct_mw", "withdrawn_pct_mw", "active_pct_mw", "operational_pct_n"]].to_string())
print(t39b.round(1)[["n", "gw", "operational_pct_mw", "withdrawn_pct_mw", "active_pct_mw"]].to_string())
print(t39c.round(1)[["n", "gw", "operational_pct_mw", "withdrawn_pct_mw"]].to_string())
print(t40.tail(8).to_string())
