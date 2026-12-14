"""Art movements and music genres: when and where each began and what it grew out of (raw/wd_arts.json, Wikidata).
-> data/arts.json

- Year: the earliest inception or start time on the item. An art movement with neither is dated from its artists: the year
  the earliest-born artist recorded with the movement turned 25 ("first artists"). Items with no year are listed, not drawn.
- Place: location of formation, else location, else country of origin, else country, at that item's Wikidata coordinates
  (a country's coordinates are a point inside it, often near its capital). An art movement with none is placed in the
  country where most of its artists were born ("artists' birthplaces").
- Links: influenced by (P737) and subclass of (P279) between items of the set (Wikidata), and the stylistic origins,
  derivatives and influences in each article's Wikipedia infobox (raw/dbp_arts.json, via DBpedia), drawn from the older to
  the newer item. Stylistic origins outside the set (folk music, spirituals) are kept as text.
"""
import urllib.parse
import json, pathlib
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[1]
NOT_ARTS = {"humor", "satire", "epic poem", "poetry", "dialectic"}  # filed under art movement in Wikidata, but genres or methods
PLACE_ORDER = ["location of formation", "location", "country of origin", "country"]


def year_of(s):
    if not s or s.startswith("http"):  # an unknown value
        return None
    neg = s.startswith("-")
    y = int(s.lstrip("+-").split("-")[0])
    return -(y - 1) if neg else y    # astronomical year numbering: -0499 is 500 BCE


def main():
    src = json.loads((ROOT / "raw" / "wd_arts.json").read_text(encoding="utf-8"))
    out, skipped = [], 0
    for it in src["items"]:
        if it["name"].lower() in NOT_ARTS or it["name"].startswith("Q"):
            skipped += 1; continue
        years = [y for y in (year_of(d) for _, d in it["dates"]) if y is not None and y <= 2026]
        year, basis = (min(years), "Wikidata inception") if years else (None, None)
        place = None
        for prop in PLACE_ORDER:
            ps = [p for p in it["places"] if p[0] == prop]
            if ps:
                place = {"name": ps[0][1], "at": [ps[0][2], ps[0][3]], "basis": prop, "also": sorted({p[1] for p in ps[1:]})}
                break
        arts = it.get("artists", [])
        if year is None and arts:
            born = [year_of(a[1]) for a in arts if a[1]]
            born = [b for b in born if b is not None]
            if born:
                # births more than 150 years before the median are left out: a wrongly tagged artist (an ancient
                # painter filed under street art) would otherwise date the whole movement
                born.sort(); med = born[len(born) // 2]
                kept = [b for b in born if b >= med - 150]
                year, basis = min(kept) + 25, f"first artists ({len(set(a[0] for a in arts))} recorded)"
        if place is None and arts:
            c = Counter((a[2], a[3]) for a in arts if a[2] and a[3] and a[3].startswith("Point("))
            if c:
                (name, xy), n = c.most_common(1)[0]
                lon, lat = xy[6:-1].split()
                place = {"name": name, "at": [round(float(lon), 3), round(float(lat), 3)], "basis": f"artists' birthplaces ({n} of {sum(c.values())})", "also": []}
        out.append({"id": it["id"], "name": it["name"], "kind": it["kind"], "links": it["links"], "wikipedia": it["wikipedia"],
                    "year": year, "year_basis": basis, "place": place,
                    "from": sorted(set(it["influenced_by"]) | set(it["subclass_of"])),
                    "via": {o: ("influenced by" if o in it["influenced_by"] else "a form of") for o in set(it["influenced_by"]) | set(it["subclass_of"])}})
    # Wikipedia infobox links (DBpedia): article titles -> items
    dbp = json.loads((ROOT / "raw" / "dbp_arts.json").read_text(encoding="utf-8")) if (ROOT / "raw" / "dbp_arts.json").exists() else {}
    by_title = {}
    for x in out:
        if x["wikipedia"]:
            by_title[urllib.parse.unquote(x["wikipedia"].rsplit("/", 1)[1]).replace("_", " ").lower()] = x["id"]
        by_title.setdefault(x["name"].lower(), x["id"])
    byid = {x["id"]: x for x in out}
    for qid, d in dbp.items():
        if qid not in byid:
            continue
        x = byid[qid]
        for t in d.get("stylistic_origin", []) + d.get("influences", []):
            o = by_title.get(t.lower())
            if o and o != qid:
                x["from"].append(o); x["via"].setdefault(o, "stylistic origin (Wikipedia infobox)" if t in d.get("stylistic_origin", []) else "influenced by (Wikipedia infobox)")
            elif not o and t in d.get("stylistic_origin", []):
                x.setdefault("roots", []).append(t)
        for t in d.get("derivative", []) + d.get("influenced", []):
            o = by_title.get(t.lower())
            if o and o != qid and o in byid:
                byid[o]["from"].append(qid); byid[o]["via"].setdefault(qid, "derivative of (Wikipedia infobox)")
    ids = {x["id"] for x in out}
    for x in out:
        x["from"] = sorted(set(x["from"]))
        x["from"] = [o for o in x["from"] if o in ids]
        x["via"] = {o: v for o, v in x["via"].items() if o in ids}
    drawn = [x for x in out if x["year"] is not None and x["place"]]
    doc = {"source": "Wikidata (CC0): art movement (Q968159) and music genre (Q188451) items with at least "
                     f"{src['min_sitelinks']} Wikipedia editions; links also from Wikipedia infoboxes via DBpedia (CC BY-SA)", "items": sorted(out, key=lambda x: (x["year"] is None, x["year"] or 0)),
           "counts": {"items": len(out), "drawn": len(drawn), "art": sum(1 for x in drawn if x["kind"] == "art"),
                      "music": sum(1 for x in drawn if x["kind"] == "music"), "links": sum(len(x["from"]) for x in out), "skipped": skipped}}
    (ROOT / "data" / "arts.json").write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(doc["counts"])
    print("by century:", sorted(Counter((x["year"] // 100) * 100 for x in drawn).items()))
    print("places:", Counter(x["place"]["name"] for x in drawn).most_common(12))


if __name__ == "__main__":
    main()
