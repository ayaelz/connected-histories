"""What each art movement and music genre grew out of, and where and when it began, as written in its Wikipedia infobox,
from DBpedia (CC BY-SA, extracted from Wikipedia infoboxes). -> raw/dbp_arts.json

For each item in raw/wd_arts.json with an English Wikipedia article:
- stylistic origins (dbo:stylisticOrigin), derivatives (dbo:derivative), fusion genres (dbo:musicFusionGenre),
  influences / influenced (dbp:influences, dbp:influenced) as linked articles;
- cultural origins (dbo:culturalOrigin, dbp:culturalOrigins) and years active (dbp:yearsActive) as text.
"""
import json, pathlib, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
UA = {"User-Agent": "connected-histories/0.1 (portfolio project)"}
LINKS = {"dbo:stylisticOrigin": "stylistic_origin", "dbo:derivative": "derivative", "dbo:musicFusionGenre": "fusion",
         "dbp:influences": "influences", "dbp:influenced": "influenced"}
TEXT = {"dbo:culturalOrigin": "cultural_origin", "dbp:culturalOrigins": "cultural_origin", "dbp:yearsActive": "years_active"}


def run(q):
    data = urllib.parse.urlencode({"query": q, "format": "json"}).encode()
    for attempt in range(4):
        try:
            req = urllib.request.Request("https://dbpedia.org/sparql", data=data, headers={**UA, "Content-Type": "application/x-www-form-urlencoded"})
            return json.load(urllib.request.urlopen(req, timeout=120))["results"]["bindings"]
        except Exception as e:
            print("retry", attempt, e); time.sleep(10 * (attempt + 1))
    raise RuntimeError("DBpedia query failed")


def main():
    items = json.loads((ROOT / "raw" / "wd_arts.json").read_text(encoding="utf-8"))["items"]
    res = {}
    for it in items:
        if it.get("wikipedia"):
            res["http://dbpedia.org/resource/" + it["wikipedia"].rsplit("/", 1)[1]] = it["id"]
    out = {q: {"resource": r} for r, q in res.items()}
    keys = list(res)
    props = " ".join(list(LINKS) + list(TEXT))
    for k in range(0, len(keys), 40):
        vals = " ".join(f"<{urllib.parse.quote(r, safe=':/()%,_-.~')}>" for r in keys[k:k + 40])
        q = f"""PREFIX dbo: <http://dbpedia.org/ontology/> PREFIX dbp: <http://dbpedia.org/property/>
            SELECT ?s ?p ?o WHERE {{ VALUES ?s {{ {vals} }} VALUES ?p {{ {props} }}
            {{ ?s ?p ?o }} UNION {{ ?r dbo:wikiPageRedirects ?s . ?r ?p ?o }} FILTER(isIRI(?o) || lang(?o) = "en" || lang(?o) = "") }}"""
        for b in run(q):
            s = urllib.parse.unquote(b["s"]["value"])
            qid = res.get(s) or res.get(b["s"]["value"])
            if not qid:
                continue
            p = b["p"]["value"].replace("http://dbpedia.org/ontology/", "dbo:").replace("http://dbpedia.org/property/", "dbp:")
            o = b["o"]["value"]
            if p in LINKS and b["o"]["type"] == "uri":
                out[qid].setdefault(LINKS[p], []).append(urllib.parse.unquote(o.rsplit("/", 1)[1]).replace("_", " "))
            elif p in TEXT and b["o"]["type"] != "uri":
                out[qid].setdefault(TEXT[p], []).append(o)
        time.sleep(1)
    (ROOT / "raw" / "dbp_arts.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(len(out), "items;", sum(1 for x in out.values() if "stylistic_origin" in x), "with stylistic origins;",
          sum(1 for x in out.values() if "cultural_origin" in x), "with cultural origins")


if __name__ == "__main__":
    main()
