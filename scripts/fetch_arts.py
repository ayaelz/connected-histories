"""Art movements and music genres from Wikidata (CC0): name, Wikipedia editions, when they began, where, and what they grew
out of. -> raw/wd_arts.json

- Items: instance of art movement (Q968159) or music genre (Q188451) with at least MIN_SITELINKS Wikipedia editions.
- When: inception (P571), else start time (P580).
- Where: location of formation (P740), location (P276), country of origin (P495) or country (P17), each with its
  coordinates (P625), in that order of preference.
- Grew out of: influenced by (P737) and, for genres, subclass of (P279), kept when the other item is also in the set.
- Art movements whose item has no date or place: the movement's artists (P135) with an English Wikipedia article, their
  birth year (P569) and birthplace country (P19/P17), so analysis/arts.py can place the movement where most of its artists
  were born and date it from when the first of them turned 25.
"""
import json, pathlib, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
UA = {"User-Agent": "connected-histories/0.1 (portfolio project)"}
MIN_SITELINKS = 20
CLASSES = {"art": "Q968159", "music": "Q188451"}


def run(q):
    url = "https://query.wikidata.org/sparql"
    data = urllib.parse.urlencode({"query": q, "format": "json"}).encode()
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, data=data, headers={**UA, "Content-Type": "application/x-www-form-urlencoded"})
            return json.load(urllib.request.urlopen(req, timeout=240))["results"]["bindings"]
        except Exception as e:
            print("retry", attempt, e)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("query failed")


def val(b, k):
    return b[k]["value"] if k in b else None


def qid(u):
    return u.rsplit("/", 1)[1] if u else None


def main():
    items = {}
    for kind, cls in CLASSES.items():
        rows = run(f"""SELECT ?g ?gLabel ?sl ?article WHERE {{ ?g wdt:P31 wd:{cls}; wikibase:sitelinks ?sl . FILTER(?sl >= {MIN_SITELINKS})
          OPTIONAL {{ ?article schema:about ?g; schema:isPartOf <https://en.wikipedia.org/> }}
          SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }} }}""")
        for b in rows:
            i = qid(val(b, "g"))
            items.setdefault(i, {"id": i, "name": val(b, "gLabel"), "kind": kind, "links": int(val(b, "sl")), "wikipedia": val(b, "article"),
                                 "dates": [], "places": [], "influenced_by": [], "subclass_of": []})
        time.sleep(1)
    ids = " ".join("wd:" + i for i in items)
    for b in run(f"""SELECT ?g ?d ?p WHERE {{ VALUES ?g {{ {ids} }} {{ ?g wdt:P571 ?d BIND("inception" AS ?p) }} UNION {{ ?g wdt:P580 ?d BIND("start time" AS ?p) }} }}"""):
        items[qid(val(b, "g"))]["dates"].append([val(b, "p"), val(b, "d")])
    for b in run(f"""SELECT ?g ?prop ?pl ?plLabel ?xy WHERE {{ VALUES ?g {{ {ids} }}
          VALUES (?prop ?pp) {{ ("location of formation" wdt:P740) ("location" wdt:P276) ("country of origin" wdt:P495) ("country" wdt:P17) }}
          ?g ?pp ?pl . ?pl wdt:P625 ?xy . SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }} }}"""):
        xy = val(b, "xy")
        if xy and xy.startswith("Point("):
            lon, lat = xy[6:-1].split()
            items[qid(val(b, "g"))]["places"].append([val(b, "prop"), val(b, "plLabel"), round(float(lon), 3), round(float(lat), 3)])
    for b in run(f"""SELECT ?g ?o ?r WHERE {{ VALUES ?g {{ {ids} }} {{ ?g wdt:P737 ?o BIND("influenced_by" AS ?r) }} UNION {{ ?g wdt:P279 ?o BIND("subclass_of" AS ?r) }} }}"""):
        o = qid(val(b, "o"))
        if o in items and o != qid(val(b, "g")):
            items[qid(val(b, "g"))][val(b, "r")].append(o)
    need = [i for i, it in items.items() if it["kind"] == "art" and (not it["dates"] or not it["places"])]
    for k in range(0, len(need), 30):
        vs = " ".join("wd:" + i for i in need[k:k + 30])
        for b in run(f"""SELECT ?m ?a ?born ?cLabel ?xy WHERE {{ VALUES ?m {{ {vs} }} ?a wdt:P135 ?m; wdt:P569 ?born .
              ?article schema:about ?a; schema:isPartOf <https://en.wikipedia.org/> .
              OPTIONAL {{ ?a wdt:P19/wdt:P17 ?c . ?c wdt:P625 ?xy . }}
              SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }} }}"""):
            it = items[qid(val(b, "m"))]
            it.setdefault("artists", []).append([qid(val(b, "a")), val(b, "born"), val(b, "cLabel"), val(b, "xy")])
        time.sleep(1)
    (ROOT / "raw" / "wd_arts.json").write_text(json.dumps({"min_sitelinks": MIN_SITELINKS, "items": list(items.values())}, ensure_ascii=False), encoding="utf-8")
    print(len(items), "items;", sum(1 for x in items.values() if x["kind"] == "art"), "art movements;", len(need), "to place or date from their artists")


if __name__ == "__main__":
    main()
