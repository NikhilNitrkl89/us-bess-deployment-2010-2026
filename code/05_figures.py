"""Step 5: publication figures (Figs 1-9) as vector PDF + 300-dpi PNG in outputs/figures/.

Style: Elsevier double-column width 190 mm; 8 pt sans; recessive grid; one y-scale per panel
(no dual axes); categorical colours in a fixed, validated order (dataviz reference palette,
light mode; validator: all checks pass, contrast relief = legends + direct labels + data tables).
Regions are folded to 7 groups so stacked charts never exceed the validated slots.
"""
import warnings

import geopandas as gpd
import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

from common import PROCESSED, RAW, ROOT, map_iso_plant

warnings.filterwarnings("ignore")
F = ROOT / "outputs" / "figures"
F.mkdir(parents=True, exist_ok=True)
T = ROOT / "outputs" / "tables"

# ------------------------------------------------------------------ style
CAT = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
SEQ = ["#86b6ef", "#3987e5", "#256abf", "#184f95", "#0d366b"]   # ordinal blue ramp (steps 250,400,500,600,700)
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#ffffff"
MM = 1 / 25.4
W2, W1 = 190 * MM, 90 * MM
mpl.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 8, "axes.titlesize": 8.5, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.labelsize": 8, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "legend.fontsize": 7.5,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.5,
    "axes.axisbelow": True, "legend.frameon": False, "lines.linewidth": 1.6, "lines.markersize": 4,
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 300, "figure.dpi": 150})
GAP = dict(edgecolor=SURF, linewidth=0.6)          # surface gap between stacked fills
HATCH = "////"
PRELIM_ALPHA = 0.5   # lighter tint = preliminary EIA-860M operating data; hatching = planned

REG_ORDER = ["CAISO", "ERCOT", "Non-ISO West", "Non-ISO Southeast", "MISO & SPP",
             "PJM, NYISO & ISO-NE", "AK/HI & other"]
REG_COL = dict(zip(REG_ORDER, CAT))


def region(iso):
    return {"MISO": "MISO & SPP", "SPP": "MISO & SPP", "PJM": "PJM, NYISO & ISO-NE",
            "NYISO": "PJM, NYISO & ISO-NE", "ISO-NE": "PJM, NYISO & ISO-NE",
            "Non-ISO AK/HI": "AK/HI & other", "Non-ISO Other": "AK/HI & other"}.get(iso, iso)


def save(fig, name):
    fig.savefig(F / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(F / f"{name}.png", bbox_inches="tight")
    plt.close(fig)
    print("saved", name)


def panel(ax, letter):
    ax.set_title(f"({letter})", loc="left", pad=4)


# ------------------------------------------------------------------ data
U = pd.read_csv(PROCESSED / "bess_units.csv", dtype={"plant_id": str, "gen_id": str})
U["year"] = U.operating_year.astype(int)
U["region"] = U.iso.map(region)
YEARS = list(range(2010, 2026))
nat = pd.read_csv(T / "T01_national_additions_stock.csv").set_index("year")
snap = pd.read_csv(PROCESSED / "asreported_by_report_year.csv", index_col=0)
M = pd.read_csv(PROCESSED / "eia860m_oct2026_bess.csv", dtype={"Plant ID": str})
iso_by_plant = U.drop_duplicates("plant_id").set_index("plant_id").iso
M["iso"] = M["Plant ID"].map(iso_by_plant)
M["iso"] = M.iso.fillna(pd.Series([map_iso_plant(p, b, None, s) for p, b, s in zip(
    M["Plant ID"], M["Balancing Authority Code"], M["Plant State"])], index=M.index))
M["region"] = M.iso.map(region)
M_op = M[M.sheet == "Operating"]
oct26_mw = M_op["Nameplate Capacity (MW)"].sum()
oct26_mwh = M_op["Nameplate Energy Capacity (MWh)"].sum()

# ================================================================== Fig 1 cumulative MW & MWh
fig, axes = plt.subplots(1, 2, figsize=(W2, 62 * MM))
for ax, col, snapcol, unit, oct_v, letter in [
        (axes[0], "stock_mw", "mw_3_1", "GW", oct26_mw, "a"),
        (axes[1], "stock_mwh", "mwh_3_4", "GWh", oct26_mwh, "b")]:
    s = nat[col] / 1000
    ax.plot(s.index, s.values, color=CAT[0], marker="o", ms=3.5, label="Retrospective cohort (860 Final 2025)")
    a = snap[snapcol].dropna() / 1000
    ax.plot(a.index, a.values, color=INK2, ls="--", lw=1.0, marker="o", ms=2.5, mfc=SURF,
            label="As reported in each 860 vintage")
    ax.plot([2025 + 10 / 12], [oct_v / 1000], marker="D", ms=5, color=CAT[0], mfc=SURF, mew=1.4, ls="none",
            label="Oct 2026 (860M, preliminary)")
    ax.annotate(f"{s.loc[2025]:,.1f} {unit}", (2025, s.loc[2025]), xytext=(-7, 0), textcoords="offset points",
                ha="right", va="center", color=INK, fontsize=7.5)
    ax.annotate(f"{oct_v/1000:,.1f} {unit}\n(Oct 2026)", (2025 + 10 / 12, oct_v / 1000), xytext=(0, 7), textcoords="offset points",
                ha="center", color=INK, fontsize=7.5)
    ax.set_xlim(2009.5, 2026.6)
    ax.set_xticks(range(2010, 2027, 2))
    ax.set_ylabel(f"Operating battery capacity ({unit})" if col == "stock_mw" else f"Operating battery energy ({unit})")
    panel(ax, letter)
axes[0].legend(loc="upper left", bbox_to_anchor=(0.0, 0.62), fontsize=7)
save(fig, "Fig01_cumulative_capacity")

# ================================================================== Fig 2 annual additions by region
yrs = list(range(2015, 2026))
add = U[U.year.isin(yrs)].pivot_table(index="year", columns="region", values="nameplate_mw", aggfunc="sum",
                                      fill_value=0).reindex(yrs, fill_value=0).reindex(columns=REG_ORDER, fill_value=0) / 1000
m26 = M_op[M_op["Operating Year"] == 2026].groupby("region")["Nameplate Capacity (MW)"].sum() \
    .reindex(REG_ORDER, fill_value=0) / 1000
fig, ax = plt.subplots(figsize=(W2, 70 * MM))
x = np.arange(len(yrs) + 1)
bottom = np.zeros(len(x))
for r in REG_ORDER:
    vals = np.append(add[r].values, m26[r])
    ax.bar(x[:-1], vals[:-1], bottom=bottom[:-1], width=0.72, color=REG_COL[r], label=r, **GAP)
    ax.bar(x[-1], vals[-1], bottom=bottom[-1], width=0.72, color=REG_COL[r], alpha=PRELIM_ALPHA, **GAP)
    bottom += vals
for xi, v in zip(x, bottom):
    if v >= 1:
        ax.text(xi, v + 0.25, f"{v:.1f}", ha="center", va="bottom", fontsize=7, color=INK)
ax.set_xticks(x, [str(y) for y in yrs] + ["2026\nJan–Oct\n(prelim.)"])
ax.set_ylabel("Battery capacity added (GW)")
ax.legend(ncol=4, loc="upper left", bbox_to_anchor=(0, 1.0))
ax.set_ylim(0, bottom.max() * 1.22)
save(fig, "Fig02_annual_additions_by_region")

# ================================================================== Fig 3 duration
dur = pd.read_csv(T / "T06_duration_by_cohort.csv").set_index("year")
sens = pd.read_csv(T / "T29_duration_sensitivity_mwh_eq_mw.csv").set_index("year")
iso_d = pd.read_csv(T / "T07b_mw_wtd_duration_by_iso_year.csv").set_index("year")
yrs = list(range(2015, 2026))
fig, axes = plt.subplots(1, 3, figsize=(W2, 64 * MM), gridspec_kw=dict(width_ratios=[1.15, 1.15, 1]))
ax = axes[0]
bins = ["<1 h", "1-2 h", "2-<3.75 h", "~4 h", ">4 h"]
labels = ["<1 h", "1–2 h", "2–3.75 h", "≈4 h (3.75–4.25)", ">4.25 h"]
bottom = np.zeros(len(yrs))
for b, lab, c in zip(bins, labels, SEQ):
    v = dur.loc[yrs, f"share_mw_{b}"].values
    ax.bar(yrs, v, bottom=bottom, color=c, width=0.75, label=lab, **GAP)
    bottom += v
ax.set_ylim(0, 100)
ax.set_ylabel("Share of MW added (%)")
ax.set_xticks(yrs[::2])
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3, fontsize=6.8, handlelength=1.2,
          columnspacing=0.8)
panel(ax, "a")
ax = axes[1]
D = U[(U.duration_h > 0) & U.year.isin(yrs)]
data = [D.loc[D.year == y, "duration_h"].values for y in yrs]
bp = ax.boxplot(data, positions=yrs, widths=0.55, showfliers=False, patch_artist=True,
                medianprops=dict(color=INK, lw=1.2), whiskerprops=dict(color=INK2, lw=0.7),
                capprops=dict(color=INK2, lw=0.7), boxprops=dict(facecolor="#cde2fb", edgecolor=INK2, lw=0.6))
ax.plot(yrs, dur.loc[yrs, "mw_wtd_mean_h"], color=CAT[0], marker="o", ms=3, label="MW-weighted mean")
ax.fill_between(yrs, sens.loc[yrs, "mw_wtd_h_all"], sens.loc[yrs, "mw_wtd_h_excl"], color=CAT[0],
                alpha=0.18, lw=0, label="Range excl. MWh = MW units")
ax.set_ylim(0, 8.5)
ax.set_ylabel("Unit duration (h)")
ax.set_xticks(yrs[::2], [str(y) for y in yrs[::2]])
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), fontsize=6.8)
panel(ax, "b")
ax = axes[2]
for iso, c in [("CAISO", CAT[0]), ("ERCOT", CAT[1]), ("Non-ISO West", CAT[2])]:
    s = iso_d.loc[2018:2025, iso]
    ax.plot(s.index, s.values, color=c, marker="o", ms=3, label=iso)
    ax.annotate(iso, (2025, s.loc[2025]), xytext=(4, 0), textcoords="offset points", va="center", fontsize=7,
                color=INK)
ax.axhline(4, color=INK2, lw=0.6, ls=":")
ax.set_ylim(0, 6)
ax.set_xlim(2017.6, 2027.6)
ax.set_xticks(range(2018, 2026, 2))
ax.set_ylabel("MW-weighted duration of additions (h)")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3, fontsize=6.8, handlelength=1.2,
          columnspacing=0.8)
panel(ax, "c")
fig.tight_layout(w_pad=1.2)
save(fig, "Fig03_duration")

# ================================================================== Fig 4 site size
S = pd.read_csv(PROCESSED / "bess_sites.csv", dtype={"plant_id": str})
S["year"] = S.first_op_year.astype(int)
size = pd.read_csv(T / "T09_site_size_by_cohort.csv").set_index("year")
yrs = list(range(2015, 2026))
fig, axes = plt.subplots(1, 2, figsize=(W2, 66 * MM), gridspec_kw=dict(width_ratios=[1.5, 1]))
ax = axes[0]
data = [S.loc[(S.year == y) & (S.mw_total > 0), "mw_total"].values for y in yrs]
ax.boxplot(data, positions=yrs, widths=0.55, showfliers=False, patch_artist=True, whis=(10, 90),
           medianprops=dict(color=INK, lw=1.2), whiskerprops=dict(color=INK2, lw=0.7),
           capprops=dict(color=INK2, lw=0.7), boxprops=dict(facecolor="#cde2fb", edgecolor=INK2, lw=0.6))
rng = np.random.default_rng(1)
for y, d in zip(yrs, data):
    ax.scatter(y + rng.uniform(-0.22, 0.22, len(d)), d, s=4, color=CAT[0], alpha=0.35, lw=0, zorder=3)
ax.plot(yrs, size.loc[yrs, "site_max_mw"], color=CAT[1], marker="^", ms=3.5, lw=1.0, label="Largest new site")
ax.set_yscale("log")
ax.set_ylim(0.3, 1500)
ax.yaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
ax.set_ylabel("Site battery capacity (MW, log scale)")
ax.set_xticks(yrs)
ax.set_xticklabels([str(y) if i % 2 == 0 else "" for i, y in enumerate(yrs)])
ax.legend(loc="upper left")
panel(ax, "a")
ax = axes[1]
ax.plot(yrs, size.loc[yrs, "share_sites_ge100mw_pct"], color=CAT[0], marker="o", ms=3,
        label="Share of new sites ≥100 MW")
ax.plot(yrs, size.loc[yrs, "share_mw_at_sites_ge100mw_pct"], color=CAT[1], marker="s", ms=3,
        label="Share of new MW at sites ≥100 MW")
for col, c in [("share_sites_ge100mw_pct", CAT[0]), ("share_mw_at_sites_ge100mw_pct", CAT[1])]:
    ax.annotate(f"{size.loc[2025, col]:.0f}%", (2025, size.loc[2025, col]), xytext=(4, 0),
                textcoords="offset points", va="center", fontsize=7, color=INK)
ax.set_ylim(0, 100)
ax.set_xlim(2014.5, 2026.3)
ax.set_ylabel("Share (%)")
ax.set_xticks(yrs[::2])
ax.legend(loc="upper left")
panel(ax, "b")
fig.tight_layout(w_pad=1.5)
save(fig, "Fig04_site_size")

# ================================================================== Fig 5 map
st = gpd.read_file(f"zip://{RAW / 'census/cb_2024_us_state_20m.zip'}")
op_units = U[U.status_2025 == "operating"]
sites = op_units.groupby("plant_id").agg(lat=("latitude", "first"), lon=("longitude", "first"),
                                         mwh=("energy_mwh", "sum"), first=("year", "min"),
                                         state=("state", "first")).reset_index()
sites["cohort"] = pd.cut(sites["first"], [0, 2017, 2020, 2022, 2024, 2025],
                         labels=["≤2017", "2018–2020", "2021–2022", "2023–2024", "2025"])
sites = gpd.GeoDataFrame(sites, geometry=gpd.points_from_xy(sites.lon, sites.lat), crs="EPSG:4326")
size_fn = lambda mwh: 2 + 140 * np.sqrt(np.clip(mwh, 0, None) / 2720)   # area-proportional, 2,720 MWh max
fig = plt.figure(figsize=(W2, 118 * MM))
ax = fig.add_axes([0, 0.1, 1, 0.9])
lower = st[~st.STUSPS.isin(["AK", "HI", "PR"])].to_crs("EPSG:5070")
lower.plot(ax=ax, color="#f3f2ef", edgecolor="#c9c8c2", lw=0.4)
pts = sites[~sites.state.isin(["AK", "HI", "PR"])].to_crs("EPSG:5070").sort_values("mwh", ascending=False)
for lab, c in zip(sites.cohort.cat.categories, SEQ):
    p = pts[pts.cohort == lab]
    ax.scatter(p.geometry.x, p.geometry.y, s=size_fn(p.mwh), color=c, edgecolor=SURF, lw=0.4, alpha=0.9,
               zorder=3)
ax.set_axis_off()
for code, box, crs, clipbox in [("AK", [0.01, 0.11, 0.17, 0.17], "EPSG:3338", (-170, 51, -129, 72)),
                                 ("HI", [0.18, 0.11, 0.11, 0.11], "ESRI:102007", (-161, 18.5, -154, 22.5))]:
    ia = fig.add_axes(box)
    s_ = st[st.STUSPS == code].clip(clipbox).to_crs(crs)
    s_.plot(ax=ia, color="#f3f2ef", edgecolor="#c9c8c2", lw=0.4)
    p = sites[sites.state == code].to_crs(crs)
    ia.scatter(p.geometry.x, p.geometry.y, s=size_fn(p.mwh), c=[SEQ[list(sites.cohort.cat.categories).index(k)]
                                                                 for k in p.cohort], edgecolor=SURF, lw=0.4,
               zorder=3)
    ia.set_axis_off()
h1 = [plt.scatter([], [], s=40, color=c, label=l) for l, c in zip(sites.cohort.cat.categories, SEQ)]
fig.legend(handles=h1, title="First battery online at site", loc="lower left", bbox_to_anchor=(0.04, 0.0),
           ncol=5, title_fontsize=7.5, handletextpad=0.2, columnspacing=0.9)
h2 = [plt.scatter([], [], s=size_fn(v), color="#cfcdc6", edgecolor=INK2, lw=0.4, label=f"{v:,} MWh")
      for v in [50, 500, 2000]]
fig.legend(handles=h2, title="Site battery energy, end-2025", loc="lower right", bbox_to_anchor=(0.97, 0.0),
           ncol=3, title_fontsize=7.5, columnspacing=1.6, handletextpad=0.6)
save(fig, "Fig05_site_map")

# ================================================================== Fig 6 hybrid / coupling
hyb = pd.read_csv(T / "T12_hybrid_share_mw_by_cohort.csv").set_index("year")
hyb["Co-located wind (incl. solar+wind)"] = hyb["Co-located wind"] + hyb["Co-located solar+wind"]
HCLS = ["Standalone", "Co-located solar", "Co-located wind (incl. solar+wind)", "Co-located other generation"]
HCOL = dict(zip(HCLS, CAT[:4]))
hiso = pd.read_csv(T / "T13_hybrid_share_mw_by_iso_2025.csv").set_index("iso")
hiso["Co-located wind (incl. solar+wind)"] = hiso["Co-located wind"] + hiso["Co-located solar+wind"]
cpl = pd.read_csv(T / "T15_coupling_share_mw_colocated_by_cohort.csv").set_index("year")
yrs = list(range(2015, 2026))
fig, axes = plt.subplots(1, 3, figsize=(W2, 66 * MM), gridspec_kw=dict(width_ratios=[1.2, 1.1, 1]))
ax = axes[0]
bottom = np.zeros(len(yrs))
for c in HCLS:
    v = hyb.loc[yrs, c].values
    ax.bar(yrs, v, bottom=bottom, color=HCOL[c], width=0.75, label=c, **GAP)
    bottom += v
ax.set_ylim(0, 100)
ax.set_ylabel("Share of MW added (%)")
ax.set_xticks(yrs[::2])
panel(ax, "a")
ax = axes[1]
order = ["ERCOT", "CAISO", "Non-ISO West", "Non-ISO Southeast", "ISO-NE", "MISO", "Non-ISO AK/HI", "PJM", "SPP", "NYISO"]
left = np.zeros(len(order))
for c in HCLS:
    v = hiso.loc[order, c].values
    ax.barh(range(len(order)), v, left=left, color=HCOL[c], height=0.7, **GAP)
    left += v
ax.set_yticks(range(len(order)), order)
ax.invert_yaxis()
ax.set_xlim(0, 100)
ax.grid(axis="x", color=GRID, lw=0.5)
ax.grid(axis="y", visible=False)
ax.set_xlabel("Share of operating MW, end-2025 (%)")
panel(ax, "b")
ax = axes[2]
cyrs = [y for y in range(2018, 2026) if y in cpl.index]
CPL = ["AC coupled", "DC coupled", "DC tightly coupled"]
bottom = np.zeros(len(cyrs))
for c, col in zip(CPL, [CAT[4], CAT[5], CAT[6]]):
    v = cpl.loc[cyrs, c].values
    ax.bar(cyrs, v, bottom=bottom, color=col, width=0.75, label=c, **GAP)
    bottom += v
ax.set_ylim(0, 100)
ax.set_ylabel("Share of co-located MW (%)")
ax.set_xticks(cyrs[::2])
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2, fontsize=6.8)
panel(ax, "c")
fig.tight_layout(w_pad=1.2, rect=(0, 0.06, 1, 1))
fig.legend(handles=[Patch(color=HCOL[c], label=c) for c in HCLS], loc="lower left",
           bbox_to_anchor=(0.04, 0.0), ncol=4)
save(fig, "Fig06_hybridisation")

# ================================================================== Fig 7 use cases
uc = pd.read_csv(T / "T16_use_cases_share_mw_by_cohort.csv").set_index("year")
fl = pd.read_csv(T / "T17_use_cases_fleet_snapshot_by_report_year.csv").set_index("report_year")
USES = [("arbitrage", "Arbitrage"), ("freq_reg", "Frequency regulation"), ("ramping_spin", "Ramping / spinning reserve"),
        ("peak_shaving", "System peak shaving"), ("voltage", "Voltage / reactive support"),
        ("excess_wind_solar", "Excess wind & solar shifting")]
yrs = list(range(2016, 2026))
fig = plt.figure(figsize=(W2, 88 * MM))
outer = fig.add_gridspec(1, 2, width_ratios=[2.0, 1.25], wspace=0.95)
gs = outer[0].subgridspec(2, 3, wspace=0.18, hspace=0.6)
SHORT = {"freq_reg": "Freq. regulation", "ramping_spin": "Ramping / spin. reserve", "peak_shaving": "Peak shaving",
         "voltage": "Voltage support", "excess_wind_solar": "Excess VRE shifting", "arbitrage": "Arbitrage"}
for i, (k, lab) in enumerate(USES):
    ax = fig.add_subplot(gs[i // 3, i % 3])
    s = uc.loc[yrs, f"any_{k}"]
    ax.bar(yrs, s.values, color=CAT[0], width=0.72, **GAP)
    ax.set_ylim(0, 100)
    ax.set_yticks([0, 50, 100])
    ax.set_xticks([2016, 2025], ["2016", "2025"], fontsize=6.8)
    ax.set_title(SHORT[k], fontsize=7.2, fontweight="normal", loc="left", pad=3)
    if i % 3:
        ax.set_yticklabels([])
    ax.annotate(f"{s.loc[2025]:.0f}%", (2025, s.loc[2025]), xytext=(0, 2), textcoords="offset points",
                ha="center", va="bottom", fontsize=6.6, color=INK)
    if i % 3 == 0:
        ax.set_ylabel("% of MW added", fontsize=7)
    if i == 0:
        ax.text(-0.42, 1.22, "(a)", transform=ax.transAxes, fontweight="bold", fontsize=8.5)
ax = fig.add_subplot(outer[1])
PU = USES + [("renewable_firming", "Co-located renewable firming"), ("load_mgmt", "Load management")]
vals23 = [fl.loc[2023, f"primary_{k}"] for k, _ in PU]
vals25 = [fl.loc[2025, f"primary_{k}"] for k, _ in PU]
o = np.argsort(vals25)[::-1]
yy = np.arange(len(PU))
ax.barh(yy - 0.19, np.array(vals23)[o], height=0.36, color="#9ec5f4", label="2023 fleet", **GAP)
ax.barh(yy + 0.19, np.array(vals25)[o], height=0.36, color=CAT[0], label="2025 fleet", **GAP)
for y_, v in zip(yy, np.array(vals25)[o]):
    ax.text(v + 0.8, y_ + 0.19, f"{v:.0f}%", va="center", fontsize=6.8, color=INK)
ax.set_yticks(yy, [PU[i][1] for i in o], fontsize=7)
ax.invert_yaxis()
ax.grid(axis="x", color=GRID, lw=0.5)
ax.grid(axis="y", visible=False)
ax.set_xlabel("Share of operating MW, primary use (%)")
ax.legend(loc="lower right")
panel(ax, "b")
save(fig, "Fig07_use_cases")

# ================================================================== Fig 8 operations
oy = pd.read_csv(T / "T21_ops_by_year.csv").set_index("year")
oi = pd.read_csv(T / "T22_ops_by_iso_2025.csv").set_index("iso")
oi = oi[oi.plants >= 10].sort_values("cap_wtd_cycles", ascending=False)
fig, axes = plt.subplots(2, 2, figsize=(W2, 100 * MM))
ax = axes[0, 0]
ax.plot(oy.index, oy.cap_wtd_cycles, color=CAT[0], marker="o", ms=3, label="Capacity-weighted")
ax.plot(oy.index, oy.median_cycles, color=CAT[1], marker="s", ms=3, label="Median plant")
ax.set_ylim(0, 700)
ax.set_ylabel("Equivalent full cycles per year")
ax.legend(loc="upper right")
panel(ax, "a")
ax = axes[0, 1]
ax.plot(oy.index, 100 * oy.energy_wtd_rte, color=CAT[0], marker="o", ms=3, label="Energy-weighted")
ax.plot(oy.index, 100 * oy.median_rte, color=CAT[1], marker="s", ms=3, label="Median plant")
ax.set_ylim(60, 100)
ax.set_ylabel("Round-trip efficiency (%)")
ax.legend(loc="lower right")
for y in [2017, 2025]:
    ax.annotate(f"n={int(oy.loc[y, 'plants'])}", (y, 62), ha="center", fontsize=6.8, color=INK2)
panel(ax, "b")
ax = axes[1, 0]
yy = np.arange(len(oi))
ax.barh(yy, oi.cap_wtd_cycles, color=CAT[0], height=0.65, **GAP)
ax.scatter(oi.median_cycles, yy, color=INK, s=12, zorder=3, label="Median plant")
ax.set_yticks(yy, [f"{i} (n={int(n)})" for i, n in zip(oi.index, oi.plants)])
ax.invert_yaxis()
ax.grid(axis="x", color=GRID, lw=0.5)
ax.grid(axis="y", visible=False)
ax.set_xlabel("Equivalent full cycles, 2025 (bar = capacity-weighted)")
ax.legend(loc="lower right")
panel(ax, "c")
ax = axes[1, 1]
ax.hlines(yy, 60, 100, color=GRID, lw=0.6, zorder=1)
ax.scatter(100 * oi.energy_wtd_rte, yy, color=CAT[0], s=34, zorder=3, label="Energy-weighted")
ax.scatter(100 * oi.median_rte, yy, facecolor=SURF, edgecolor=INK, s=22, lw=1.0, zorder=4, label="Median plant")
ax.legend(loc="upper left", fontsize=6.8)
ax.set_yticks(yy, [])
ax.invert_yaxis()
ax.set_xlim(60, 100)
ax.grid(axis="x", color=GRID, lw=0.5)
ax.grid(axis="y", visible=False)
ax.set_xlabel("Round-trip efficiency, 2025 (%)")
panel(ax, "d")
fig.tight_layout(h_pad=1.5, w_pad=1.5)
save(fig, "Fig08_operations")

# ================================================================== Fig 9 pipeline
hist = U[U.year.between(2020, 2025)].pivot_table(index="year", columns="region", values="nameplate_mw",
                                                 aggfunc="sum", fill_value=0).reindex(columns=REG_ORDER, fill_value=0)
pl = M[M.sheet == "Planned"].copy()
pl["py"] = pl["Planned Operation Year"].clip(upper=2030)
plan = pl.pivot_table(index="py", columns="region", values="Nameplate Capacity (MW)", aggfunc="sum",
                      fill_value=0).reindex(columns=REG_ORDER, fill_value=0)
cols = [str(y) for y in range(2020, 2026)] + ["2026", "2027", "2028", "2029", "2030+"]
fig, (ax, axq) = plt.subplots(1, 2, figsize=(W2, 78 * MM), gridspec_kw=dict(width_ratios=[2.1, 1]))
x = np.arange(len(cols)).astype(float)
x[6:] += 0.4
tops = []
for i, cname in enumerate(cols):
    b = 0
    if i < 6:
        parts = [(hist.loc[int(cname)], "")]
    elif cname == "2026":
        parts = [(m26 * 1000, "prelim"), (plan.loc[2026], HATCH)]
    else:
        parts = [(plan.loc[2030 if cname == "2030+" else int(cname)], HATCH)]
    for vals, h in parts:
        for r in REG_ORDER:
            v = vals[r] / 1000
            ax.bar(x[i], v, bottom=b, width=0.72, color=REG_COL[r], hatch=(None if h == "prelim" else h),
                   alpha=(PRELIM_ALPHA if h == "prelim" else 1.0), **GAP)
            b += v
    tops.append(b)
    ax.text(x[i], b + 0.4, f"{b:.1f}", ha="center", fontsize=7, color=INK)
ax.axvline((x[5] + x[6]) / 2, color=INK2, lw=0.6, ls=":")
ax.text(x[2.5 if False else 2], max(tops) * 1.08, "Operating (EIA-860 Final)", ha="center", fontsize=7.5, color=INK2)
ax.text(x[8], max(tops) * 1.08, "EIA-860M, Oct 2026", ha="center", fontsize=7.5, color=INK2)
ax.set_xticks(x, cols, fontsize=6.8)
ax.set_ylabel("Battery capacity (GW)")
ax.set_ylim(0, max(tops) * 1.18)
h = [Patch(color=REG_COL[r], label=r) for r in REG_ORDER] + \
    [Patch(facecolor="#9aa0a6", alpha=PRELIM_ALPHA, label="Operating, preliminary (860M)"),
     Patch(facecolor=SURF, edgecolor=INK2, hatch=HATCH, label="Planned (not yet operating)")]
ax.legend(handles=h, ncol=3, loc="upper left", bbox_to_anchor=(0, -0.1), fontsize=6.8)
panel(ax, "a")
# (b) fate of battery capacity in interconnection queues by request cohort (LBNL, status at end-2025)
qc = pd.read_csv(T / "T39a_lbnl_battery_completion_by_cohort.csv").set_index("q_year")
ST = [("operational", "Operational", CAT[0]), ("active", "Still active", "#9ec5f4"),
      ("suspended", "Suspended", CAT[3]), ("withdrawn", "Withdrawn", "#c9c8c2")]
yy = np.arange(len(qc))
left = np.zeros(len(qc))
for k, lab, c in ST:
    v = qc[f"{k}_pct_mw"].fillna(0).values
    axq.barh(yy, v, left=left, color=c, height=0.68, label=lab, **GAP)
    left += v
for y_, v, n in zip(yy, qc["operational_pct_mw"], qc["gw"]):
    axq.text(101, y_, f"{v:.1f}% online\n({n:.0f} GW req.)", va="center", fontsize=6.3, color=INK)
axq.set_yticks(yy, qc.index)
axq.invert_yaxis()
axq.set_xlim(0, 100)
axq.grid(axis="x", color=GRID, lw=0.5)
axq.grid(axis="y", visible=False)
axq.set_xlabel("Share of requested battery MW (%)")
axq.set_ylabel("Interconnection request year")
axq.legend(ncol=2, loc="upper left", bbox_to_anchor=(0, -0.16), fontsize=6.8)
panel(axq, "b")
fig.tight_layout(w_pad=4.5)
save(fig, "Fig09_pipeline")
print("all figures done")
