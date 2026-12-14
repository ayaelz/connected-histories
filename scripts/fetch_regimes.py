"""Inputs for the political regime layer.

1. raw/owid_political_regime.csv: Our World in Data, "Political regime" (V-Dem Regimes of the World, Lührmann et al.),
   one row per country and year, 1789 onwards. Downloaded from
   https://ourworldindata.org/grapher/political-regime.csv (CC BY 4.0). Already in raw/; this script fetches it again
   only with --owid.
2. raw/wd_regime_events.json: Wikidata coups d'état (Q45382), revolutions (Q10931) and civil wars (Q8465), including
   subclasses, with the countries they took place in (P17), each country's ISO 3166-1 alpha-3 code (P298) where it has
   one, the start (P580) or point in time (P585), and the number of Wikipedia editions. Used to list what happened in a
   country in the same years as a change of regime category.
"""
import json, pathlib, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
UA = {"User-Agent": "connected-histories/0.1 (portfolio project)", "Content-Type": "application/x-www-form-urlencoded"}
KINDS = {"coup": "Q45382", "revolution": "Q10931", "civil war": "Q8465"}
Q = """SELECT ?e ?eLabel ?c ?cLabel ?iso ?start ?pit ?sl WHERE {
  ?e wdt:P31/wdt:P279* wd:%s ; wdt:P17 ?c ; wikibase:sitelinks ?sl .
  FILTER(?sl >= 3)
  OPTIONAL { ?c wdt:P298 ?iso }
  OPTIONAL { ?e wdt:P580 ?start } OPTIONAL { ?e wdt:P585 ?pit }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }"""


def sparql(q):
    body = urllib.parse.urlencode({"query": q, "format": "json"}).encode()
    req = urllib.request.Request("https://query.wikidata.org/sparql", data=body, headers=UA)
    return json.load(urllib.request.urlopen(req, timeout=300))["results"]["bindings"]


def main():
    if "--owid" in sys.argv:
        req = urllib.request.Request("https://ourworldindata.org/grapher/political-regime.csv?v=1&csvType=full&useColumnShortNames=true",
                                     headers={"User-Agent": UA["User-Agent"]})
        (ROOT / "raw" / "owid_political_regime.csv").write_bytes(urllib.request.urlopen(req, timeout=120).read())
    out = []
    for kind, qid in KINDS.items():
        rows = sparql(Q % qid)
        for b in rows:
            out.append({"kind": kind, **{k: v["value"] for k, v in b.items()}})
        print(kind, len(rows), "rows")
        time.sleep(2)
    (ROOT / "raw" / "wd_regime_events.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
