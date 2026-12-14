"""Which territory names on the border maps Wikidata records as states, and which as peoples or cultures.

Run: python scripts/fetch_map_states.py  ->  raw/wd_map_states.csv, raw/wd_map_peoples.csv
A name matches an item whose English label or alias is that name exactly.
  States: instance of (a subclass of) state Q7275, historical country Q3024240, empire Q48349, country Q6256, realm Q1250464.
  Peoples or cultures: ethnic group Q41710, archaeological culture Q465299, people Q2472587, human population Q33829.
analysis/story.py combines these with the words of the map labels; see its docstring.
"""
import json, pathlib, time
import pandas as pd
import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
H = {"User-Agent": "connected-histories/0.1 (portfolio project)"}
CLASSES = {"states": "wd:Q7275 wd:Q3024240 wd:Q48349 wd:Q6256 wd:Q1250464",
           "peoples": "wd:Q41710 wd:Q465299 wd:Q2472587 wd:Q33829"}
names = sorted({n for q in json.loads((ROOT / "data/polities.json").read_text()) for n in q["names"]})

def query(batch, classes):
    vals = " ".join('"%s"@en' % n.replace("\\", "").replace('"', '\\"') for n in batch)
    q = f"""SELECT DISTINCT ?name ?item WHERE {{ VALUES ?name {{ {vals} }}
      {{ ?item rdfs:label ?name }} UNION {{ ?item skos:altLabel ?name }}
      ?item wdt:P31/wdt:P279* ?cls . VALUES ?cls {{ {classes} }} }}"""
    for wait in (2, 5, 10, 20):
        try:
            r = requests.post("https://query.wikidata.org/sparql", data={"query": q, "format": "json"}, headers=H, timeout=120)
            if r.status_code == 200:
                return r.json()["results"]["bindings"]
        except requests.RequestException:
            pass
        time.sleep(wait)
    raise RuntimeError("Wikidata did not answer")

for label, classes in CLASSES.items():
    hits = {}
    for i in range(0, len(names), 150):
        for x in query(names[i:i + 150], classes):
            hits.setdefault(x["name"]["value"], x["item"]["value"].rsplit("/", 1)[1])
    pd.DataFrame(sorted(hits.items()), columns=["name", "wikidata"]).to_csv(ROOT / "raw" / f"wd_map_{label}.csv", index=False)
    print(label, len(hits), "of", len(names), "names")
