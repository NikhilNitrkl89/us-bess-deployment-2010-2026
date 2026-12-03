# Limitations log (running)

| # | Date | Limitation | Affects | Mitigation / disclosure |
|---|---|---|---|---|
| 1 | 2026-11-20 | Schedule 3_4 (with MWh) exists only from 2016; earlier batteries have MW only | RQ1–3 for 2010–2015 | MWh taken from later vintages; 4 early retirees have no MWh |
| 2 | 2026-11-20 | First-vintage MWh often equal to MW (×4 corrections later) | Duration trends if early vintages are used | Latest vintage used; first and latest values both kept |
| 3 | 2026-11-20 | Units reported retroactively inflate the reconstructed pre-2016 stock relative to as-reported totals | RQ1 | Report both series; state which one is used |
| 4 | 2026-11-20 | EIA-860 covers plants ≥ 1 MW only; behind-the-meter storage is excluded | Scope | State the scope in the Methods section |
| 5 | 2026-11-20 | Co-location inferred from shared plant ID | RQ4 | Direct-support cross-plant flag used as a sensitivity case |
| 6 | 2026-11-20 | Coupling reported only from the 2023 form | RQ4 | Cohort analysis using 2023–2025 answers |
| 7 | 2026-11-20 | Use cases are self-reported, overlap, and are not audited | RQ5 | Report primary and any-use shares separately |
| 8 | 2026-11-20 | Owners are reported as project LLCs | RQ6 | Parent-company crosswalk (data/processed/owner_parent_crosswalk.csv) |
| 9 | 2026-11-20 | 923 for 2016 implausible (discharge ÷ charge 0.455); 2015 has no BA rows; 2026 covers monthly respondents only | RQ7 | Operations from 2017; 2026 excluded from trends |
| 10 | 2026-11-20 | 860M is preliminary; the Planned sheet has no MWh | RQ8 | MWh from 860 2025 Proposed sheet |
| 11 | 2026-11-30 | LBNL queue data obtained. In the public file, storage MW is missing for 3,760 hybrid requests (LBNL's imputation is excluded), and recent cohorts are right-censored | RQ8 | Headline totals from LBNL summary; regional hybrid queue MW reported as a lower bound |
| 12 | 2026-11-20 | ISO mapping uses 2025 BA codes; 2026 SPP western RTO expansion not reflected | RQ1, RQ6 | Note in Methods |
| 13 | 2026-11-20 | EIA MWh errors persist in the latest vintage (6 of 18 spot-checked sites mismatch; 17.8% of operating MW reports MWh = MW) | RQ2, RQ7 | Exclusion sensitivity (T29); supplementary mismatch table (T31) |
| 14 | 2026-11-20 | First-release EIA annual additions understate final values by about 5–6% (reporting lag) | RQ1, comparison with the literature | Reconciliation table (T30) |
| 15 | 2026-11-20 | Primary-use (PR) flag only on 2023+ forms | RQ5 | Any-use for cohorts; primary use for 2023–2025 fleet only |
| 16 | 2026-11-20 | Parent crosswalk covers 57.4% of MW; 2025 ownership applied to all years | RQ6 | Parent HHI reported as a lower bound |
| 17 | 2026-11-20 | 860M lacks NERC region; 350 MW of planned SPA (OK) capacity left as Non-ISO Other | RQ8 | Footnote |
| 18 | 2026-11-20 | Realisation rate covers only units in EIA's next-year proposed list, not queue completion | RQ8 | Pending LBNL data |
