# Literature search log (PaperOrchestra-style, adapted)

**Approach** (adapted from PaperOrchestra's literature agent):
1. Search candidates by topic keyword.
2. Keep only peer-reviewed items with a DOI published from 2017 or 2018 onward.
3. Verify each against a bibliographic database.
4. Screen the abstract before citing; cite only what the abstract or title supports.

**What was sent externally:** topic keywords only (no manuscript text, no personal data), to the Semantic Scholar Graph API (public, no key) and the Crossref REST API. Scripts: `code/07_lit_search.py`, `code/07b_lit_search_crossref.py`. Raw results: `data/interim/litsearch/`.

| Pass | Source | Queries | Unique candidates | Notes |
|---|---|---|---|---|
| 1 | Semantic Scholar keyword search | 12 | 93 (with DOI, journal/conference) | Noisy: mostly battery materials and fire engineering; yielded the safety reviews and the PVSC efficiency study |
| 2 | Crossref bibliographic search (journal articles, 2018+) | 10 | 184 | Yielded the market-rule, peaking-capacity, arbitrage and degradation papers |

**Screened in (cited in v2; metadata verified via Crossref; abstracts read where available):**

| Key | Paper | Used for | Abstract read? |
|---|---|---|---|
| R26 | Sakti, Botterud, O'Sullivan 2018, *Energy Policy* | Market-rule landscape (§2) | Yes |
| R27 | Denholm et al. 2020, *Renewable Energy* | 4-h rules in several regions; ~28 GW peaking limit (§2, §6.1) | Yes |
| R28 | Frazier et al. 2020, *Applied Energy* | Minimum-duration requirements after Order 841 (§2, §6.1) | Yes |
| R29 | Cole et al. 2023, *J. Energy Storage* | Long-duration peaking potential (§2, §6.1) | Title only (no abstract via API) |
| R30 | Lamp & Samano 2022, *Energy Economics* | Empirical market outcomes and arbitrage (§2, §6.2) | Title only |
| R31 | ZareAfifi et al. 2022, IEEE PVSC | Prior EIA-based efficiency vs cycling; **novelty claim for RQ7 softened** (§1, §2, §6.2) | Yes |
| R32 | Gräf et al. 2022, *J. Energy Storage* | Degradation depends on operating strategy and temperature (§2, §6.2) | Title only |
| R33 | Lystianingrum et al. 2023, *Process Saf. Prog.* | Incident lessons (§6.1) | Yes |
| R34 | Jia et al. 2025, *eTransportation* | Fire-safety review (§6.1) | Title only |
| R24, R25 | Hamed & Rao 1998; Yue & Wang 2004 | Autocorrelation-corrected MK (§3.7) | Methods references |

**Author action:**
- Read the full text of R29, R30, R32 and R34 (no abstract was available through the API) to confirm that each citation fits.
- Run the Scopus/Web of Science query in D4 §10. Free APIs are not exhaustive, and the novelty claim still rests on their coverage.

**Screened out (examples):** materials-chemistry papers; non-U.S. market case studies (Nordic, Colombia, Ireland, Australia); behind-the-meter optimization; non-peer-reviewed arXiv items.
