"""Raw inputs for analysis/rights.py: Natural Earth's breakaway and disputed areas (1:50m) and the Wikidata items that are
an instance of genocide (Q41397) or a subclass of it, with at least 8 Wikipedia editions, with their dates and places.
-> raw/ne_disputed/ne_50m_disputed.geojson, raw/wd_genocides_raw.json"""
import json, pathlib, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
UA = {"User-Agent": "connected-histories/0.1 (portfolio project)"}
NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_breakaway_disputed_areas.geojson"
Q = """SELECT ?g ?gLabel ?sl ?start ?end ?pit ?xy ?locLabel ?locxy ?ctyLabel ?ctyxy ?article WHERE {
 ?g wdt:P31/wdt:P279* wd:Q41397; wikibase:sitelinks ?sl . FILTER(?sl >= 8)
 OPTIONAL { ?g wdt:P580 ?start } OPTIONAL { ?g wdt:P582 ?end } OPTIONAL { ?g wdt:P585 ?pit } OPTIONAL { ?g wdt:P625 ?xy }
 OPTIONAL { ?g wdt:P276 ?loc . ?loc wdt:P625 ?locxy } OPTIONAL { ?g wdt:P17 ?cty . ?cty wdt:P625 ?ctyxy }
 OPTIONAL { ?article schema:about ?g; schema:isPartOf <https://en.wikipedia.org/> }
 SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }"""

if __name__ == "__main__":
    out = ROOT / "raw" / "ne_disputed"; out.mkdir(parents=True, exist_ok=True)
    (out / "ne_50m_disputed.geojson").write_bytes(urllib.request.urlopen(urllib.request.Request(NE, headers=UA), timeout=120).read())
    data = urllib.parse.urlencode({"query": Q, "format": "json"}).encode()
    req = urllib.request.Request("https://query.wikidata.org/sparql", data=data, headers={**UA, "Content-Type": "application/x-www-form-urlencoded"})
    rows = json.load(urllib.request.urlopen(req, timeout=180))["results"]["bindings"]
    (ROOT / "raw" / "wd_genocides_raw.json").write_text(json.dumps(rows), encoding="utf-8")
    print(len(rows), "genocide rows")
