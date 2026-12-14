"""Yearly state borders since 1886 from CShapes 2.0 (ETH Zurich, CC BY-NC-SA 4.0), for the story chapters on
independence and migration, joined to COLDAT so each unit carries the European rule recorded over it.

CShapes splits a unit into periods wherever its border or its political status changes, and keeps one country code
(Gleditsch and Ward) across them, so Senegal is 433 as a French colony and as a state. COLDAT is keyed by present-day
country name; the join goes through that code. Output: data/cshapes.json.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from shapely.ops import unary_union
from shapely.geometry import MultiPolygon, Polygon, mapping, shape
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "raw" / "cshapes" / "CShapes-2.0.geojson"
TOLERANCE = 0.08  # degrees; close to the border maps' 0.15 and enough for a world view

# COLDAT names that CShapes writes differently (CShapes name on the right)
ALIASES = {
    "democratic republic of the congo": "Congo, Democratic Republic of (Zaire)", "republic of the congo": "Congo",
    "the bahamas": "Bahamas", "the gambia": "Gambia", "eswatini": "Swaziland (Eswatini)", "myanmar": "Myanmar (Burma)",
    "sri lanka": "Sri Lanka (Ceylon)", "tanzania": "Tanzania (Tanganyika)", "united states": "United States of America",
    "yemen": "Yemen (Arab Republic of Yemen)", "zimbabwe": "Zimbabwe (Rhodesia)", "burkina faso": "Burkina Faso (Upper Volta)",
    "cambodia": "Cambodia (Kampuchea)", "ivory coast": "Cote D'Ivoire", "madagascar": "Madagascar (Malagasy)",
    "vietnam": "Vietnam (Annam/Cochin China/Tonkin)", "suriname": "Surinam", "timor-leste": "East Timor",
}


# After the 1967 war CShapes draws the West Bank and the Gaza Strip inside Israel (it codes territory by control);
# before it, it has them as separate units. From 1967 they are cut out of Israel and drawn as one unit, from the
# Natural Earth outline (raw/ne_palestine_50m.geojson, scripts/extract_palestine.mjs).
PAL = {"n": "Palestinian territories", "note": "West Bank and Gaza Strip, held by Israel since the 1967 war; the UN refers to them as the Occupied Palestinian Territory. Palestine has been a UN non-member observer state since 2012.",
       "start": 1967.441}


# CShapes also draws the Golan Heights (from 1967) and Sinai (1967 to April 1982) inside Israel. Sinai is cut out with
# the Natural Earth outline of Egypt. Natural Earth draws the Golan inside Israel too, so the Golan is the part of a
# post-1967 Israel unit that lies outside the 1949-1967 Israel unit, north of 32.5N. Both are drawn as occupied territory.
OCCUPIED = [
    {"n": "Golan Heights", "from": None, "start": 1967.441, "end": None,
     "note": "Syrian territory held by Israel since the 1967 war; Israel extended its law there in 1981, which the UN Security Council declared null and void (Resolution 497)."},
    {"n": "Sinai Peninsula", "from": "Egypt", "start": 1967.441, "end": 1982.315,
     "note": "Egyptian territory held by Israel from the 1967 war until April 1982, returned under the 1979 Egypt-Israel peace treaty."},
]


def year_of(y: int, m: int, d: int) -> float:
    return round(y + (m - 1) / 12 + (d - 1) / 365, 3)


def clockwise(g):
    """d3-geo reads rings on the sphere: an exterior ring must run clockwise, or it fills the rest of the globe."""
    if isinstance(g, Polygon):
        return orient(g, sign=-1.0)
    if isinstance(g, MultiPolygon):
        return MultiPolygon([orient(p, sign=-1.0) for p in g.geoms])
    return g


MIN_PART = 0.0005  # square degrees; slivers smaller than this can flip direction when rounded


def rounded(geom):
    """Round to 0.01 degrees, then drop parts that rounding has collapsed and set every ring's direction again,
    since rounding a sliver can reverse it (a 4-point island off Norway then covered the whole globe)."""
    parts = list(geom.geoms) if isinstance(geom, MultiPolygon) else [geom]
    out, smallest = [], []
    for p in parts:
        ext = [(round(x, 2), round(y, 2)) for x, y in p.exterior.coords]
        holes = [[(round(x, 2), round(y, 2)) for x, y in r.coords] for r in p.interiors]
        q = Polygon(ext, [h for h in holes if len(h) >= 4 and Polygon(h).area >= MIN_PART]) if len(ext) >= 4 else Polygon()
        if not q.is_valid:
            q = q.buffer(0)  # rounding can make a ring touch itself; this repairs it without moving the border
        for r in (q.geoms if isinstance(q, MultiPolygon) else [q]):
            if isinstance(r, Polygon) and not r.is_empty:
                (out if r.area >= MIN_PART else smallest).append(orient(r, sign=-1.0))
    if not out and smallest:  # a unit made only of small islands (Maldives) keeps its largest one
        out = [max(smallest, key=lambda r: r.area)]
    if not out:
        return None
    m = mapping(out[0] if len(out) == 1 else MultiPolygon(out))
    return {"type": m["type"], "coordinates": [[list(map(list, r)) for r in poly] for poly in m["coordinates"]] if m["type"] == "MultiPolygon" else [list(map(list, r)) for r in m["coordinates"]]}


def main() -> None:
    feats = json.loads(SRC.read_text(encoding="utf-8"))["features"]
    gw_of = {f["properties"]["cntry_name"].casefold(): f["properties"]["gwcode"] for f in feats}
    coldat = json.loads((ROOT / "data" / "colonial_rule.json").read_text(encoding="utf-8"))["countries"]
    rule_by_gw: dict[int, list] = {}
    unmatched = []
    for key, periods in coldat.items():
        gw = gw_of.get(ALIASES.get(key, key).casefold())
        if gw is None:
            unmatched.append(periods[0]["country"]); continue
        rule_by_gw.setdefault(gw, []).extend([p["ruler"], p["start"], p["end"]] for p in periods)
    out = []
    pal = shape(json.loads((ROOT / "raw" / "ne_palestine_50m.geojson").read_text())["features"][0]["geometry"])
    ne = {f["properties"]["name"]: shape(f["geometry"]) for f in json.loads((ROOT / "raw" / "ne_syria_egypt_50m.geojson").read_text())["features"]}
    occ_parts = {o["n"]: [] for o in OCCUPIED}
    israel_1949 = next(shape(f["geometry"]) for f in feats if f["properties"]["cntry_name"] == "Israel"
                       and f["properties"]["gwsyear"] < 1967).buffer(0.01)
    for f in feats:
        p = f["properties"]
        raw = shape(f["geometry"])
        simple = raw.simplify(TOLERANCE, preserve_topology=True)
        if p["cntry_name"] == "Israel" and year_of(p["gwsyear"], p["gwsmonth"], p["gwsday"]) >= PAL["start"]:
            # cut after simplifying, so simplification cannot spread Israel back over the narrow Gaza Strip
            simple = (simple if simple.is_valid else simple.buffer(0)).difference(pal)
            for o in OCCUPIED:  # the part of this Israel unit outside the 1949 lines
                if o["from"]:
                    part = simple.intersection(ne[o["from"]])
                else:
                    rest = simple.difference(israel_1949)
                    parts = getattr(rest, "geoms", [rest])
                    part = unary_union([g for g in parts if g.representative_point().y > 32.5 and g.area > 0.005])
                if part.area > 0.01:
                    s0 = year_of(p["gwsyear"], p["gwsmonth"], p["gwsday"])
                    occ_parts[o["n"]].append((s0, year_of(p["gweyear"], p["gwemonth"], p["gweday"]), part))
                    simple = simple.difference(part.buffer(0.001))
        g = clockwise(simple)
        if g.is_empty:
            continue
        geo = rounded(g)
        if geo is None:
            continue
        out.append({"n": re.sub(r"\s+", " ", p["cntry_name"]), "gw": p["gwcode"],
                    "s": year_of(p["gwsyear"], p["gwsmonth"], p["gwsday"]), "e": year_of(p["gweyear"], p["gwemonth"], p["gweday"]),
                    "rule": rule_by_gw.get(p["gwcode"], []), "g": geo})
    end = max(x["e"] for x in out)
    for o in OCCUPIED:  # one unit per Israel period it was cut from, so its dates follow CShapes
        for s0, e0, part in occ_parts[o["n"]]:
            e1 = min(e0, o["end"]) if o["end"] else e0
            if e1 > s0:
                out.append({"n": o["n"], "gw": None, "s": max(s0, o["start"]), "e": e1, "rule": [], "note": o["note"], "g": rounded(clockwise(part))})
    out.append({"n": PAL["n"], "gw": None, "s": PAL["start"], "e": end, "rule": [], "note": PAL["note"],
                "g": rounded(clockwise(pal.simplify(TOLERANCE / 4, preserve_topology=True)))})
    doc = {"source": "CShapes 2.0, Schvitz et al. 2022, ETH Zurich ICR, https://icr.ethz.ch/data/cshapes/, CC BY-NC-SA 4.0",
           "rule_source": "COLDAT (Becker 2019), joined by Gleditsch-Ward country code",
           "last_year": max(x["e"] for x in out), "unmatched_coldat": sorted(unmatched), "features": out}
    (ROOT / "data" / "cshapes.json").write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
    print(len(out), "units;", "COLDAT countries not matched:", unmatched or "none")


if __name__ == "__main__":
    main()
