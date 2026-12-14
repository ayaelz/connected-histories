"""The inset map of Mandatory Palestine, the West Bank and the Gaza Strip, from 1946 to today.

Run: python analysis/palestine.py -> data/palestine.json
Inputs: data/cshapes.json (borders by date), raw/ne_palestine_50m.geojson (the West Bank and Gaza outline),
raw/opt/ (scripts/fetch_palestine.py). Each layer carries the dates it applies to; the viewer draws what is in
force in the chosen year. Labels state status as the sources do; the counts are what the sources record.
"""
import csv, json, pathlib
import shapefile
from pyproj import Geod, Transformer
from shapely.geometry import shape, mapping, Polygon, MultiPolygon, LineString, MultiLineString
from shapely.geometry.polygon import orient
from shapely.ops import transform, unary_union

ROOT = pathlib.Path(__file__).resolve().parent.parent
OPT = ROOT / "raw" / "opt"
geod = Geod(ellps="WGS84")
utm = Transformer.from_crs("EPSG:32636", "EPSG:4326", always_xy=True).transform

def clockwise(g):
    if isinstance(g, Polygon): return orient(g, sign=-1.0)
    if isinstance(g, MultiPolygon): return MultiPolygon([orient(p, sign=-1.0) for p in g.geoms])
    return g

def gj(g, tol=0.002):
    g = g.simplify(tol, preserve_topology=True)
    g = clockwise(g)
    def r(c): return [r(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], 4), round(c[1], 4)]
    m = mapping(g); return {"type": m["type"], "coordinates": r(m["coordinates"])}

def km2(g):
    import pyproj
    geod = pyproj.Geod(ellps="WGS84")
    return abs(geod.geometry_area_perimeter(g)[0]) / 1e6

CS = json.loads((ROOT / "data" / "cshapes.json").read_text())["features"]
def cs_unit(name, at):
    for f in CS:
        if f["n"] == name and f["s"] <= at < f["e"]:
            return shape(f["g"])
    raise KeyError((name, at))

layers = []
def add(id, label, start, end, geom, kind, source, note=""):
    layers.append({"id": id, "label": label, "start": start, "end": end, "kind": kind, "source": source, "note": note, "g": gj(geom), "km2": round(km2(geom))})

CSRC = "CShapes 2.0 (ETH Zurich, CC BY-NC-SA 4.0)"
add("mandate", "British Mandate of Palestine", 1923.7, 1948.37, cs_unit("Palestine", 1940), "mandate", CSRC, "Under British administration until 14 May 1948.")
israel_49 = cs_unit("Israel", 1960)
add("israel_1949", "Israel", 1948.37, 2100, israel_49, "israel", CSRC, "Within the 1949 armistice lines.")
add("west_bank_jordan", "West Bank, held by Jordan", 1948.37, 1967.44, cs_unit("West Bank", 1960), "held", CSRC)
add("gaza_egypt", "Gaza Strip, held by Egypt", 1948.37, 1967.44, cs_unit("Gaza", 1960), "held", CSRC)
golan = cs_unit("Golan Heights", 2000)  # cut out of CShapes Israel by scripts/build_cshapes.py
add("golan_occupied", "Golan Heights, Syrian territory occupied by Israel since 1967", 1967.44, 2100, golan, "occupied", CSRC,
    "Israel extended its law there in 1981; UN Security Council Resolution 497 declared this null and void.")
opt = shape(json.loads((ROOT / "raw" / "ne_palestine_50m.geojson").read_text())["features"][0]["geometry"])
parts = sorted(opt.geoms, key=lambda g: -g.area)
add("west_bank_occupied", "West Bank, occupied by Israel since 1967", 1967.44, 1995.75, parts[0], "occupied", "Natural Earth (public domain)")
add("gaza_occupied", "Gaza Strip, occupied by Israel since 1967", 1967.44, 2100, parts[1], "occupied", "Natural Earth (public domain)",
    "Israel withdrew its settlements and army from inside the Strip in 2005; the UN still regards Gaza as occupied.")

# Oslo II (September 1995): the source has two records classed A; they are areas A and B, which OCHA maps as one class
r = shapefile.Reader(str(OPT / "oslo" / "OsloAgreement.shp"))
by = {}
for x in r.shapeRecords():
    by.setdefault(x.record["CLASS"], []).append(shape(x.shape.__geo_interface__).buffer(0))
OSRC = "Palestinian Authority Ministry of Planning, 2004, via HDX (OCHA oPt)"
ab = unary_union(by["A"] + by["H1"] + by.get("Nature Reserve", []))
c = unary_union(by["C"] + by["H2"])
add("areas_ab", "Areas A and B: Palestinian civil control", 1995.75, 2100, ab, "ab", OSRC,
    "Oslo II (1995): Area A, Palestinian civil and security control; Area B, Palestinian civil and Israeli security control. Boundaries as of 2004; they changed between 1995 and 2000.")
add("area_c", "Area C: Israeli civil and security control", 1995.75, 2100, c, "c", OSRC, "Oslo II (1995). Includes Hebron's H2 area.")
add("east_jerusalem", "East Jerusalem, annexed by Israel", 1980.58, 2100, unary_union(by["Israeli Declared East Jerusalem"]), "annexed", OSRC,
    "Annexed by Israel in 1967 and by the Jerusalem Law of 1980; the annexation is not recognized by the UN.")
add("no_mans_land", "No man's land (1949 armistice)", 1995.75, 2100, unary_union(by["No Man's Land"]), "nml", OSRC)
wb_total = sum(l["km2"] for l in layers if l["id"] in ("areas_ab", "area_c", "east_jerusalem", "no_mans_land"))

# settlement built-up areas (2018) and the barrier route (January 2018)
srec = shapefile.Reader(str(OPT / "settlements" / "Settlements_Buildup_PeaceNow.shp"))
built = unary_union([transform(utm, shape(x.shape.__geo_interface__)).buffer(0) for x in srec.shapeRecords()])
add("settlements_2018", "Settlement built-up areas, 2018", 2018.0, 2100, built, "built", "Peace Now and OCHA oPt, 2018, via HDX (CC BY-IGO)")
brec = shapefile.Reader(str(OPT / "barrier" / "Barrier_Jan2018.shp"))
barrier = {}
for x in brec.shapeRecords():
    st = {"Constructed": "built", "Under Construction": "building", "Projected": "planned"}.get(x.record["Status"], "built")
    barrier.setdefault(st, []).append(transform(utm, shape(x.shape.__geo_interface__)))
lines = []
for st, gs in barrier.items():
    km = sum(geod.geometry_length(l) for l in gs) / 1000  # geodesic length of the unsimplified route
    lines.append({"status": st, "start": 2018.0, "end": 2100, "g": mapping(unary_union(gs).simplify(0.001)), "km": round(km)})

# settlements by founding year (Wikidata)
pts = []
for row in csv.DictReader(open(OPT / "wd_settlements.csv", encoding="utf-8")):
    if not row["lon"] or not row["founded"]:
        continue
    # Israeli settlement in the territories occupied in 1967 starts in 1967. An earlier founding year belongs to an earlier
    # village on the site (Kfar Etzion, 1927); the point is drawn from the first founding year from 1967, or from 1967.
    found = sorted(int(x) for x in row["founded"].split(";"))
    after = [y for y in found if y >= 1967]
    f0 = after[0] if after else 1967
    ends = [int(x) for x in row["ended"].split(";") if x and int(x) > f0]
    pts.append({"id": row["id"], "name": row["name"], "founded": f0, "ended": max(ends) if ends else None,
                "lon": float(row["lon"]), "lat": float(row["lat"]), **({"earlier": found[0]} if found[0] < 1967 else {})})

doc = {"bbox": [34.2, 29.45, 35.95, 33.35], "layers": layers, "barrier": lines, "settlements": pts,
       "west_bank_km2": wb_total,
       "sources": {"cshapes": CSRC, "natural_earth": "Natural Earth 1:50m (public domain)", "oslo": OSRC,
                   "settlements_2018": "Peace Now and OCHA oPt, 2018, via HDX (CC BY-IGO)",
                   "barrier": "OCHA oPt, January 2018, via HDX (CC BY)", "settlement_dates": "Wikidata (CC0), Israeli settlement (Q582706), founding P571 and end P576"}}
(ROOT / "data" / "palestine.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
print({l["id"]: l["km2"] for l in layers}, "west bank km2", wb_total)
print("area C share of the West Bank:", round(100 * next(l["km2"] for l in layers if l["id"] == "area_c") / wb_total, 1), "%")
print("barrier km", {l["status"]: l["km"] for l in lines}, "settlements with dates", len(pts), "ended", sum(1 for p in pts if p["ended"]))
