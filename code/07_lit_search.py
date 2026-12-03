"""Literature search (PaperOrchestra-style): query Semantic Scholar's public API with topic keywords only,
keep peer-reviewed journal/conference items from 2017 onward, de-duplicate, and save candidates for
Crossref verification and manual screening. No manuscript text is sent."""
import json, time, sys, requests
from common import INTERIM
OUT = INTERIM / "litsearch"
QUERIES = [
    "utility-scale battery energy storage deployment United States",
    "grid-scale battery storage duration capacity value resource adequacy",
    "battery storage energy arbitrage revenue ERCOT",
    "battery storage California CAISO capacity market",
    "solar plus storage hybrid power plants United States",
    "battery energy storage operation round-trip efficiency empirical data",
    "EIA-860 battery storage",
    "electricity storage market participation FERC Order 841",
    "lithium-ion battery energy storage system fire safety incidents",
    "battery storage interconnection queue completion",
    "battery degradation cycling grid-scale storage operation",
    "energy storage deployment policy mandates states",
]
FIELDS = "title,year,venue,journal,externalIds,citationCount,abstract,publicationTypes,authors"
allp = {}
for q in QUERIES:
    for attempt in range(5):
        r = requests.get("https://api.semanticscholar.org/graph/v1/paper/search",
                         params={"query": q, "limit": 40, "fields": FIELDS, "year": "2017-2026"},
                         headers={"User-Agent": "research-client"}, timeout=30)
        if r.status_code == 200:
            break
        time.sleep(4 * (attempt + 1))
    if r.status_code != 200:
        print("FAILED", q, r.status_code); continue
    data = r.json().get("data", [])
    kept = 0
    for p in data:
        doi = (p.get("externalIds") or {}).get("DOI")
        types = p.get("publicationTypes") or []
        if not doi or not ({"JournalArticle", "Conference", "Review"} & set(types)):
            continue
        rec = allp.setdefault(doi.lower(), {**p, "queries": []})
        rec["queries"].append(q); kept += 1
    print(f"{q[:60]:60s} hits={len(data):3d} kept={kept}")
    time.sleep(3)
(OUT / "s2_candidates.json").write_text(json.dumps(list(allp.values()), indent=1))
print("unique candidates with DOI:", len(allp))
