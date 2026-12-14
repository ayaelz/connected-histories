"""Rule by powers outside COLDAT's 8 (the Ottoman Empire, Russia and the Soviet Union, Japan, the United States and
others), 1886 to 2019, with ICOW's record of earlier rule. -> data/imperial.json

Two kinds of span, both from the CShapes yearly borders (years >= 1886):
- dependency: a CShapes unit whose status is colony, protectorate or mandate and whose owner is not one of COLDAT's 8
  powers; an occupation counts only where ICOW names the occupier as the country's ruler (the CShapes R package records status and owner per unit; scripts/fetch_imperial.py). Korea under
  Japan 1910 to 1945 and the Philippines under the United States 1898 to 1946 are of this kind. Years = the unit's own.
- within: a country that ICOW's Colonial History data (Hensel, v1.1) names as ruled by, or independent from, the
  Ottoman Empire, Russia/USSR, Japan or the United States, in the years its present-day point lies inside that power's
  own CShapes unit (Syria inside the Ottoman Empire to 1920, Ukraine inside Russia and the Soviet Union). The point is
  that of the country's first unit of its own, its shape at independence. Years = the run of yearly checks, 1 July of
  each year. Saudi Arabia and North Yemen get no span: their points fall outside the Ottoman unit.
Before 1886: ICOW's ruler and independence date, for the country's panel only. ICOW gives no start year, so nothing
before 1886 is drawn.
"""
import csv, json, pathlib
from collections import defaultdict
from shapely.geometry import shape, Point
from shapely.prepared import prep

ROOT = pathlib.Path(__file__).resolve().parents[1]
COLDAT_POWERS = {200, 220, 230, 235, 210, 211, 255, 325}   # Britain, France, Spain, Portugal, Netherlands, Belgium, Germany, Italy
ICOW_RULERS = {640: "Ottoman Empire", 365: "Russia and the Soviet Union", 740: "Japan", 2: "United States"}
DEPENDENT = {"colony", "protectorate", "mandate", "occupied"}
# ICOW (COW) state codes whose CShapes (Gleditsch and Ward) code differs
COW_TO_GW = {345: 340, 678: 678, 255: 260}


def frac(date):
    y, m, d = (int(x) for x in date[:10].split("-"))
    import datetime
    return y + (datetime.date(y, m, d).timetuple().tm_yday - 1) / 365


def main():
    cs = json.loads((ROOT / "data" / "cshapes.json").read_text(encoding="utf-8"))["features"]
    st = json.loads((ROOT / "raw" / "cshapes" / "cshapes_2_gw_status.json").read_text(encoding="utf-8"))
    # status and owner onto data/cshapes.json units by code and start date
    by_gw = defaultdict(list)
    for p in st:
        by_gw[int(p["gwcode"])].append(p)
    for f in cs:
        best = min(by_gw.get(f["gw"], []), key=lambda p: abs(frac(p["start"]) - f["s"]), default=None)
        if best and abs(frac(best["start"]) - f["s"]) < 0.02:
            f["status"], f["owner"] = best["status"], int(best["owner"])
    names = {}
    for f in sorted(cs, key=lambda f: f["s"]):
        if f.get("status") == "independent" and f.get("owner") == f["gw"]:
            names[f["gw"]] = f["n"].split(" (")[0]
    names.update({640: "Ottoman Empire", 365: "Russia and the Soviet Union", 2: "United States", 1: "United Nations"})
    spans = []
    rows = list(csv.DictReader(open(ROOT / "raw" / "icow" / "coldata110.csv", encoding="utf-8-sig")))
    icow_pairs = {(COW_TO_GW.get(int(r["State"]), int(r["State"])), int(x)) for r in rows for x in (r["ColRuler"], r["IndFrom"])}
    # 1. dependencies owned by powers outside COLDAT; a wartime-style occupation counts only where ICOW names the
    #    occupier as the country's ruler (the United States in Cuba, 1898 to 1902)
    for f in cs:
        o = f.get("owner")
        if f.get("status") == "occupied" and (f["gw"], o) not in icow_pairs:
            continue
        if f.get("status") in DEPENDENT and o and o not in COLDAT_POWERS and o != f["gw"]:
            spans.append({"kind": "dependency", "country": f["n"], "gw": f["gw"], "ruler": o, "ruler_name": names.get(o, str(o)),
                          "status": f["status"], "start": round(f["s"], 3), "end": round(f["e"], 3), "unit_start": f["s"],
                          "source": "CShapes 2.0 status and owner"})
    # 2. countries inside an ICOW ruler's own unit
    first = {}   # the country's first unit of its own: its shape at independence
    for f in cs:
        if f["gw"] not in first or f["s"] < first[f["gw"]]["s"]:
            first[f["gw"]] = f
    units_of = defaultdict(list)
    for f in cs:
        units_of[f["gw"]].append(f)
    record = []
    for r in rows:
        cow, col, ind = int(r["State"]), int(r["ColRuler"]), int(r["IndFrom"])
        rulers = [x for x in (col, ind) if x in ICOW_RULERS]
        if not rulers:
            continue
        gw = COW_TO_GW.get(cow, cow)
        end = int(r["IndDate"][:4]) if ind in ICOW_RULERS and r["IndDate"] not in ("-9", "") else None
        for ru in sorted(set(rulers)):
            record.append({"country": r["Name"], "gw": gw, "ruler": ru, "ruler_name": ICOW_RULERS[ru],
                           "independence": end if ind == ru else None, "colonial_ruler": col == ru, "notes": r["Notes"] if r["Notes"] != "-9" else ""})
            home = first.get(gw)
            if not home:
                continue
            pt = shape(home["g"]).representative_point()
            ruler_units = [(f, prep(shape(f["g"]))) for f in units_of[ru]]
            years = []
            for y in range(1886, 2020):
                t = y + 0.5
                own = [f for f in units_of[gw] if f["s"] <= t < f["e"]]
                if own and any(f.get("status") == "independent" for f in own):
                    continue   # the country is a state of its own that year
                if own and any(f.get("owner") == ru for f in own):
                    continue   # counted as a dependency above
                if any(f["s"] <= t < f["e"] and pf.contains(pt) for f, pf in ruler_units):
                    years.append(y)
            run = []
            for y in years + [None]:
                if run and (y is None or y != run[-1] + 1):
                    spans.append({"kind": "within", "country": r["Name"], "gw": gw, "ruler": ru, "ruler_name": ICOW_RULERS[ru],
                                  "status": "inside the ruler's borders", "start": run[0], "end": run[-1] + 1,
                                  "source": "ICOW Colonial History 1.1; years from the CShapes yearly borders"})
                    run = []
                if y is not None:
                    run.append(y)
    for s in spans:
        s.pop("unit_start", None)
    spans.sort(key=lambda s: (s["start"], s["country"]))
    doc = {"rulers": {str(k): v for k, v in names.items() if any(s["ruler"] == k for s in spans)} | {str(k): v for k, v in ICOW_RULERS.items()},
           "spans": spans, "icow": record,
           "sources": {"icow": "ICOW Colonial History Data Set 1.1, Paul R. Hensel, https://www.paulhensel.org/icowcol.html",
                       "cshapes": "CShapes 2.0 (ETH Zurich), unit status and owner from the CShapes R package, https://cran.r-project.org/package=cshapes"}}
    (ROOT / "data" / "imperial.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    by = defaultdict(int)
    for s in spans:
        by[(s["kind"], s["ruler_name"])] += 1
    print(len(spans), "spans;", dict(by)); print(len(record), "ICOW relations")


if __name__ == "__main__":
    main()
