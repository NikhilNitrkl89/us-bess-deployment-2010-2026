"""Second-pass literature search via Crossref bibliographic query (topic keywords only)."""
import json, time, requests
from common import INTERIM
Q = ["battery storage capacity credit duration resource adequacy",
     "battery energy storage revenue ERCOT ancillary services arbitrage",
     "energy storage participation wholesale electricity markets United States",
     "grid-scale battery storage deployment trends United States",
     "co-located solar storage hybrid plants value United States",
     "four-hour battery storage peaking capacity California",
     "battery storage cycling operation empirical wholesale market",
     "utility-scale battery storage cost projections",
     "energy storage policy state procurement targets United States",
     "battery energy storage interconnection queue attrition"]
out = {}
for q in Q:
    r = requests.get("https://api.crossref.org/works", params={
        "query.bibliographic": q, "filter": "type:journal-article,from-pub-date:2018-01-01", "rows": 20,
        "select": "DOI,title,container-title,issued,author,is-referenced-by-count"},
        headers={"User-Agent": "research-client"}, timeout=60)
    items = r.json()["message"]["items"] if r.status_code == 200 else []
    for it in items:
        d = it["DOI"].lower()
        rec = out.setdefault(d, {"doi": d, "title": (it.get("title") or [""])[0],
                                 "journal": (it.get("container-title") or [""])[0],
                                 "year": it["issued"]["date-parts"][0][0],
                                 "cites": it.get("is-referenced-by-count", 0),
                                 "authors": ", ".join(a.get("family", "") for a in it.get("author", [])[:4]),
                                 "queries": []})
        rec["queries"].append(q)
    print(f"{q[:60]:60s} {len(items)}", flush=True)
    time.sleep(1)
(INTERIM / "litsearch" / "crossref_candidates.json").write_text(json.dumps(list(out.values()), indent=1))
print("unique:", len(out))
