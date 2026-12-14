"""Border changes through time: where a territory split, merged or became another, and the wars, treaties and revolutions
recorded nearby in the same years. -> data/changes.json

Two sources, one per period:
- up to 1886, the historical-basemaps maps (data/polities.json): a territory that ends on one map and the territories that
  take its land on the next map (the `after` shares, at least 10% of its area). The change happened between the two maps.
- from 1886, CShapes 2.0 (raw/cshapes/CShapes-2.0.geojson): units that end on a date and the units that start the next day
  and overlap them. The change has a date.
A change whose territories carry the same names before and after (a border moved between the same states) is left out.

Events are not causes. An event is attached when it is a war, world war, treaty, revolution or rebellion from data/events.json
whose years overlap the change's years (from five years before) and whose point lies within 5 degrees of the territories (10 degrees when the event's
place is the centroid of its location or country, scripts/fetch_event_places.py),
or a world war in those years. The viewer says "in the same years, nearby".
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

from shapely.geometry import shape
from shapely.ops import unary_union
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[1]
SHARE = 0.10          # a successor must take at least this share of a territory's area
CS_START = 1886.0     # CShapes begins; earlier changes come from the basemaps
MIN_KM2 = 20_000      # smaller changes on the basemaps are left out
MIN_KM2_CS = 5_000    # CShapes is more detailed; the West Bank and Gaza Strip (about 6,000 km2) stay in
EVENT_TYPES = {"war", "world war", "treaty", "revolution", "rebellion"}
LATER = {"battle", "siege", "offensive", "naval battle"}  # listed only after the wars and treaties
# CShapes codes territory by who controls it. Where this map draws a change differently, the change carries a note.
NOTES = {("Israel", 1967): "CShapes codes territory by control: from June 1967 it records the West Bank, Gaza Strip, Golan Heights "
                           "and Sinai under Israel. This map draws them as occupied territory (Sinai until 1982)."}


def year_of(y, m, d):
    return round(y + (m - 1) / 12 + (d - 1) / 365, 3)


def km2(g):
    """Approximate area: square degrees scaled by latitude (enough to rank changes)."""
    if g.is_empty:
        return 0.0
    return g.area * 111.32 ** 2 * math.cos(math.radians(g.centroid.y))


def components(edges, left, right):
    """Connected groups of a bipartite graph given as (left, right) pairs."""
    adj = defaultdict(set)
    for a, b in edges:
        adj[("L", a)].add(("R", b)); adj[("R", b)].add(("L", a))
    seen, out = set(), []
    for n in [("L", x) for x in left] + [("R", x) for x in right]:
        if n in seen or n not in adj:
            continue
        stack, comp = [n], set()
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x); comp.add(x); stack.extend(adj[x])
        out.append(([v for k, v in comp if k == "L"], [v for k, v in comp if k == "R"]))
    return out


def kind_of(froms, tos):
    if len(froms) == 1 and len(tos) == 1:
        return "became"
    if len(froms) == 1:
        return "split"
    if len(tos) == 1:
        return "merged"
    return "redrawn"


def from_basemaps():
    pol = json.loads((ROOT / "data" / "polities.json").read_text(encoding="utf-8"))
    by_key = {p["key"]: p for p in pol}
    years = sorted({int(y) for p in pol for y in p["centroids"]})
    nxt = {a: b for a, b in zip(years, years[1:])}
    out = []
    for y0, y1 in nxt.items():
        if y1 > CS_START:
            continue
        ending = [p for p in pol if p["last"] == y0]
        edges = [(p["key"], a["key"]) for p in ending for a in p["after"] if a["share"] >= SHARE]
        for f, t in components(edges, [p["key"] for p in ending], []):
            f = [k for k in f if k != "?"]; t = [k for k in t if k != "?"]  # "?" marks an unnamed territory on the maps
            if not f or not t or set(f) == set(t):
                continue
            area = sum(dict(by_key[k]["series"]).get(y0, 0) for k in f)
            if area < MIN_KM2:
                continue
            pts = [(by_key[k]["centroids"].get(str(y1)), dict(by_key[k]["series"]).get(y1, 1)) for k in t if k in by_key]
            pts = [(c, w) for c, w in pts if c]
            if not pts:
                pts = [(by_key[k]["centroids"][str(y0)], 1) for k in f]
            w = sum(x[1] for x in pts)
            at = [round(sum(c[0] * x for c, x in pts) / w, 2), round(sum(c[1] * x for c, x in pts) / w, 2)]
            # names as the maps label them, largest first
            f = sorted(f, key=lambda k: -dict(by_key[k]["series"]).get(y0, 0))
            t = sorted(t, key=lambda k: -dict(by_key[k]["series"]).get(y1, 0) if k in by_key else 0)
            spread = [by_key[k]["centroids"].get(str(y1)) or by_key[k]["centroids"].get(str(y0)) for k in f + t if k in by_key]
            spread = [c for c in spread if c]
            out.append({"y0": y0, "y1": y1, "dated": False, "kind": kind_of(f, t), "from": f, "to": t, "at": at,
                        "km2": round(area), "pts": spread, "source": "historical-basemaps"})
    return out


def from_cshapes():
    feats = json.loads((ROOT / "raw" / "cshapes" / "CShapes-2.0.geojson").read_text(encoding="utf-8"))["features"]
    units = []
    for f in feats:
        p = f["properties"]
        g = shape(f["geometry"]).simplify(0.05, preserve_topology=True)
        g = g if g.is_valid else g.buffer(0)
        units.append({"n": " ".join(p["cntry_name"].split()), "s": year_of(p["gwsyear"], p["gwsmonth"], p["gwsday"]),
                      "e": year_of(p["gweyear"], p["gwemonth"], p["gweday"]), "g": g})
    last = max(u["e"] for u in units)
    tree = STRtree([u["g"] for u in units])
    edges = []
    for i, u in enumerate(units):
        if u["e"] >= last - 0.01:
            continue
        for j in tree.query(u["g"]):
            v = units[j]
            if j == i or not (u["e"] < v["s"] <= u["e"] + 0.01):
                continue
            inter = u["g"].intersection(v["g"]).area
            if inter > 0.1 * min(u["g"].area, v["g"].area) or inter > 0.1 * u["g"].area:
                edges.append((i, j))
    out = []
    for f, t in components(edges, range(len(units)), range(len(units))):
        fn = sorted({units[i]["n"] for i in f}); tn = sorted({units[j]["n"] for j in t})
        if fn == tn:
            continue
        # a unit that only lost a little land to a new neighbour stays in both lists; keep the names that changed
        # and the one they came from
        date = min(units[j]["s"] for j in t)
        new = [units[j]["g"] for j in t if units[j]["n"] not in fn]       # land of new names (a split)
        gone = [units[i]["g"] for i in f if units[i]["n"] not in tn]      # land of names that ended (a merger)
        changed = unary_union(new or gone or [units[j]["g"] for j in t])
        if km2(changed) < MIN_KM2_CS:
            continue
        c = changed.representative_point()
        fs = sorted(fn, key=lambda n: -max(units[i]["g"].area for i in f if units[i]["n"] == n))
        ts = sorted(tn, key=lambda n: -max(units[j]["g"].area for j in t if units[j]["n"] == n))
        pts = [[round(units[k]["g"].representative_point().x, 2), round(units[k]["g"].representative_point().y, 2)] for k in list(f) + list(t)]
        out.append({"y0": date, "y1": date, "dated": True, "kind": kind_of(fs, ts), "from": fs, "to": ts,
                    "at": [round(c.x, 2), round(c.y, 2)], "km2": round(km2(changed)), "pts": pts, "source": "CShapes 2.0"})
        note = next((v for (n, y), v in NOTES.items() if n in fn + tn and int(date) == y), None)
        if note:
            out[-1]["note"] = note
    return out


def from_coldat():
    """End of colonial rule (COLDAT, joined to CShapes units in data/cshapes.json): one change per country and year."""
    cs = json.loads((ROOT / "data" / "cshapes.json").read_text(encoding="utf-8"))["features"]
    seen, out = set(), []
    for f in sorted(cs, key=lambda f: -f["e"]):
        for ruler, start, end in f["rule"]:
            if end >= 2019 or end < CS_START or (f["n"], end) in seen or not (f["s"] - 1 <= end + 1 and end <= f["e"] + 1):
                continue
            seen.add((f["n"], end))
            g = shape(f["g"]); c = g.representative_point()
            out.append({"y0": end, "y1": end, "dated": False, "kind": "independence", "from": [f"{f['n']}, ruled by {ruler.title()}"], "to": [f["n"]],
                        "ruler": ruler.title(), "at": [round(c.x, 2), round(c.y, 2)], "km2": round(km2(g)), "pts": [[round(c.x, 2), round(c.y, 2)]],
                        "source": "COLDAT (Becker 2019)"})
    return out


def attach_events(changes):
    ev = [e for e in json.loads((ROOT / "data" / "events.json").read_text(encoding="utf-8")) if e["kind"] == "event" and e["type"] in EVENT_TYPES | LATER]
    places = defaultdict(list)  # events without their own point: location and country coordinates (scripts/fetch_event_places.py)
    with (ROOT / "raw" / "wd_event_places.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            places[r["id"]].append((float(r["lon"]), float(r["lat"])))
    for e in ev:
        # an event's own point is precise; a location or country point is a centroid, so it gets a wider radius
        e["pts"], e["r"] = ([(e["lon"], e["lat"])], 5) if e.get("lon") is not None else (places.get(e["id"], []), 10)
    for c in changes:
        lo, hi = math.floor(c["y0"]) - 5, math.floor(c["y1"])
        pts = c["pts"] or [c["at"]]
        found = []
        for e in ev:
            end = e["to"] if e["to"] is not None else e["from"]
            if end < lo or e["from"] > hi:
                continue
            near = any(abs(ex - x) <= e["r"] and abs(ey - y) <= e["r"] for ex, ey in e["pts"] for x, y in pts)
            if e["type"] == "world war" and end >= math.floor(c["y0"]) - 1:
                found.append((1, e))
            elif near:
                found.append((2 if e["type"] in LATER else 0, e))
        found = [e for _, e in sorted(found, key=lambda x: (x[0], -x[1]["links"]))]
        c["events"] = [{"name": e["name"], "type": e["type"], "from": e["from"], "to": e["to"], "wikipedia": e.get("wikipedia")} for e in found[:3]]
        del c["pts"]


def main():
    changes = from_basemaps() + from_cshapes() + from_coldat()
    attach_events(changes)
    changes.sort(key=lambda c: (c["y1"], -c["km2"]))
    for i, c in enumerate(changes):
        c["id"] = f"c{i}"
    doc = {"min_km2": MIN_KM2, "share": SHARE,
           "sources": {"before_1886": "historical-basemaps (aourednik, GPL-3.0), successors between consecutive maps",
                       "from_1886": "CShapes 2.0 (ETH Zurich, CC BY-NC-SA 4.0), units that end and the overlapping units that start the next day",
                       "independence": "COLDAT (Becker 2019): the year colonial rule ended, by present-day country",
                       "events": "Wikidata wars, treaties, revolutions and rebellions in the same years within 5 degrees (10 for a location or country centroid); not causes"},
           "changes": changes}
    (ROOT / "data" / "changes.json").write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    by = defaultdict(int)
    for c in changes:
        by[c["source"]] += 1
    print(len(changes), "changes", dict(by), "with events", sum(1 for c in changes if c["events"]))


if __name__ == "__main__":
    main()
