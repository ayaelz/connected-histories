"""Detail for the West Bank and Gaza Strip over time, for the inset map (analysis/palestine.py).

Downloads (raw/opt/):
- Oslo II areas, Palestinian Authority Ministry of Planning, 2004, via HDX (OCHA oPt), terms: HDX legacy HR.info;
- Separation barrier route, OCHA oPt, January 2018, via HDX, CC BY;
- Settlement built-up areas, Peace Now and OCHA oPt, 2018, via HDX, CC BY-IGO;
and from Wikidata (CC0) every Israeli settlement (Q582706) with its founding (P571) and end (P576) dates and coordinates.
"""
import csv, json, pathlib, time, urllib.parse, urllib.request, zipfile, io

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "raw" / "opt"
UA = {"User-Agent": "connected-histories/0.1 (portfolio project)"}
FILES = {
    "oslo": "https://data.humdata.org/dataset/d3a843df-a640-4e9d-b867-8ca974c2aa74/resource/86f2707a-dc64-46af-bd41-b31e95611b45/download/osloagreement.zip",
    "barrier": "https://data.humdata.org/dataset/e782d4c9-d0ce-412c-ad1e-6771be2969b0/resource/95470fef-0d9d-4967-bbd6-cf247b80d578/download/barrier_jan2018.zip",
    "settlements": "https://data.humdata.org/dataset/0d6d3717-afc1-4f6b-a003-c7e458298928/resource/05d6421b-e796-4940-ae9e-a55858e96664/download/settlements_peacenow.zip",
}
SETTLEMENTS = """SELECT ?s ?sLabel ?inc ?end ?xy WHERE { ?s wdt:P31 wd:Q582706 . OPTIONAL { ?s wdt:P571 ?inc . }
  OPTIONAL { ?s wdt:P576 ?end . } OPTIONAL { ?s wdt:P625 ?xy . } SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }"""


def year(s):
    if not s or "T" not in s:
        return ""
    y = int(s.lstrip("+-").split("-")[0]); y = -y if s.startswith("-") else y
    return str(y - 1 if y <= 0 else y)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
        zipfile.ZipFile(io.BytesIO(data)).extractall(OUT / name)
        print(name, len(data), "bytes")
    url = "https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(SETTLEMENTS)
    rows = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180))["results"]["bindings"]
    seen = {}
    for b in rows:
        sid = b["s"]["value"].rsplit("/", 1)[1]
        r = seen.setdefault(sid, {"id": sid, "name": b["sLabel"]["value"], "founded": "", "ended": "", "lon": "", "lat": ""})
        # an item can carry several founding or end dates (an earlier village, a refounding); keep them all, ';'-joined
        for k, v in (("founded", "inc"), ("ended", "end")):
            if v in b and year(b[v]["value"]) != "":
                ys = {int(x) for x in r[k].split(";") if x} | {int(year(b[v]["value"]))}
                r[k] = ";".join(str(x) for x in sorted(ys))
        if not r["lon"] and "xy" in b and b["xy"]["value"].startswith("Point("):
            lon, lat = b["xy"]["value"][6:-1].split(); r["lon"], r["lat"] = f"{float(lon):.4f}", f"{float(lat):.4f}"
    with (OUT / "wd_settlements.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "name", "founded", "ended", "lon", "lat"]); w.writeheader(); w.writerows(sorted(seen.values(), key=lambda r: r["id"]))
    (OUT / "source.json").write_text(json.dumps({"retrieved": time.strftime("%Y-%m-%d"), "files": FILES, "wikidata_settlements": len(seen)}, indent=1))
    print(len(seen), "settlements from Wikidata")


if __name__ == "__main__":
    main()
