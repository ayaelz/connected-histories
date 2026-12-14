"""Places for the Wikidata events that data/events.json has without coordinates: the coordinates (P625) of each event's
location (P276) and of each country it took place in (P17). -> raw/wd_event_places.csv (event id, lon, lat, via).
Used by analysis/changes.py to find the wars and treaties recorded near a border change."""
import csv, json, pathlib, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
UA = {"User-Agent": "connected-histories/0.1 (portfolio project)"}
Q = """SELECT ?e ?via ?xy WHERE { VALUES ?e { %s }
  { ?e wdt:P276 ?p . ?p wdt:P625 ?xy . BIND("location" AS ?via) } UNION
  { ?e wdt:P17 ?p . ?p wdt:P625 ?xy . BIND("country" AS ?via) } }"""


def main():
    ev = json.loads((ROOT / "data" / "events.json").read_text(encoding="utf-8"))
    ids = [e["id"] for e in ev if e["kind"] == "event" and e.get("lon") is None]
    rows = []
    for i in range(0, len(ids), 150):
        q = Q % " ".join("wd:" + x for x in ids[i:i + 150])
        url = "https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(q)
        res = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180))["results"]["bindings"]
        for b in res:
            xy = b["xy"]["value"]
            if not xy.startswith("Point("):
                continue
            lon, lat = xy[6:-1].split()
            rows.append((b["e"]["value"].rsplit("/", 1)[1], round(float(lon), 3), round(float(lat), 3), b["via"]["value"]))
        time.sleep(1)
    rows = sorted(set(rows))
    with (ROOT / "raw" / "wd_event_places.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["id", "lon", "lat", "via"]); w.writerows(rows)
    print(len(ids), "events without coordinates;", len({r[0] for r in rows}), "placed;", len(rows), "points")


if __name__ == "__main__":
    main()
