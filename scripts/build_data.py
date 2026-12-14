"""Build the project data from raw Wikidata exports and the historical-basemaps snapshots.

Run: python scripts/build_data.py
Inputs : raw/wd_*.csv            (scripts/fetch_wikidata.py)
         raw/hb/world_*.geojson  (scripts/fetch_borders.sh, historical-basemaps, GPL-3.0)
Outputs: data/places.json        World Heritage properties and intangible heritage elements
         data/borders.json       simplified border snapshots for the viewer
         data/places_report.txt  counts
"""
import json, re, pathlib
import pandas as pd
from shapely.geometry import Point, shape
from shapely.strtree import STRtree

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "raw", ROOT / "data"
CULTURAL = {"(i)", "(ii)", "(iii)", "(iv)", "(v)", "(vi)"}
NATURAL = {"(vii)", "(viii)", "(ix)", "(x)"}
ICH_LISTS = {"RL": "Representative List", "USL": "Urgent Safeguarding List", "BSP": "Register of Good Safeguarding Practices"}
SIMPLIFY_DEG = 0.15  # viewer borders only; place lookups use full-detail polygons


def qid(url): return url.rsplit("/", 1)[-1]


def year(ts):
    """Wikidata timestamps: '+0801-01-01T..', '-0500-..'. Returns int year or None."""
    if not isinstance(ts, str): return None
    m = re.match(r"^([+-]?)(\d{1,11})-", ts.strip())
    if not m: return None
    # Wikidata's query service writes BCE years in astronomical numbering (year 0 = 1 BCE, -0479 = 480 BCE): subtract one for years at or below zero.
    y = -int(m.group(2)) if m.group(1) == "-" else int(m.group(2)); return y - 1 if y <= 0 else y


def clean(v): return None if v is None or (isinstance(v, float) and pd.isna(v)) else v


# ---------------- border snapshots ----------------
def snapshot_year(fn):
    m = re.match(r"world_(bc)?(\d+)\.geojson", fn)
    return -int(m.group(2)) if m.group(1) else int(m.group(2))

# Known labelling errors in the source maps, fixed here and listed in DATA_NOTES.md.
# (snapshot year, label in the source, minimum area in square degrees to match, corrected label, reason)
CORRECTIONS = [
    (1930, "White Russia", 1000, "USSR",
     "the whole USSR polygon is labelled White Russia (Belarus) in the 1930 map; 1920 and 1938 label it USSR"),
]

# Territories the source draws inside another state. The 1994 and 2000 maps draw the West Bank and the Gaza Strip
# inside Israel; they are cut out here as their own territory, from the Natural Earth outline
# (raw/ne_palestine_50m.geojson, scripts/extract_palestine.mjs). (snapshot years, state drawn around them, new name)
PAL_NAME = "Palestinian territories"
SPLITS = [((1994, 2000), "Israel", PAL_NAME, RAW / "ne_palestine_50m.geojson")]
# The 1960 map also draws them inside Israel; from 1949 to 1967 the West Bank was held by Jordan and the Gaza Strip
# by Egypt, so on that map each part is moved to the state that held it. (snapshot year, from, larger part to, smaller part to)
REASSIGN = [(1960, "Israel", "Jordan", "Egypt", RAW / "ne_palestine_50m.geojson")]

snapshots, applied = [], []
for f in sorted((RAW / "hb").glob("world_*.geojson"), key=lambda f: snapshot_year(f.name)):
    feats = []
    for ft in json.loads(f.read_text())["features"]:
        pr, g = ft["properties"], ft.get("geometry")
        if not g or not pr.get("NAME"): continue
        geom = shape(g)
        if not geom.is_valid: geom = geom.buffer(0)
        name, subjecto = pr["NAME"], pr.get("SUBJECTO") or pr["NAME"]
        for cy, wrong, min_area, right, _ in CORRECTIONS:
            if snapshot_year(f.name) == cy and name == wrong and geom.area >= min_area:
                applied.append((cy, wrong, right)); name = subjecto = right
        feats.append({"name": name, "subjecto": subjecto, "precision": pr.get("BORDERPRECISION"), "geom": geom})
    for years, host, new, src in SPLITS:
        if snapshot_year(f.name) in years:
            cut = shape(json.loads(src.read_text())["features"][0]["geometry"])
            for x in feats:
                if x["name"] == host:
                    x["geom"] = x["geom"].difference(cut)
            feats.append({"name": new, "subjecto": new, "precision": 2, "geom": cut})
            applied.append((snapshot_year(f.name), f"{new} cut out of {host}", new))
    for cy, host, big_to, small_to, src in REASSIGN:
        if snapshot_year(f.name) == cy:
            parts = sorted(shape(json.loads(src.read_text())["features"][0]["geometry"]).geoms, key=lambda g: -g.area)
            for x in feats:
                if x["name"] == host:
                    for part in parts:
                        x["geom"] = x["geom"].difference(part)
                if x["name"] == big_to:
                    x["geom"] = x["geom"].union(parts[0])
                if x["name"] == small_to:
                    x["geom"] = x["geom"].union(parts[1])
            applied.append((cy, f"West Bank moved from {host} to {big_to}, Gaza Strip to {small_to}", big_to))
    snapshots.append({"year": snapshot_year(f.name), "features": feats, "tree": STRtree([x["geom"] for x in feats])})


COAST_SNAP_DEG = 0.3  # about 30 km: coastal sites (Istanbul, Carthage) can sit just outside coarse map coastlines

def polities_at(lat, lon):
    """Which polity contained this point in each snapshot. Kept only where it changes, to stay small.
    A point just off a coarse coastline takes the nearest polity within COAST_SNAP_DEG."""
    pt, runs = Point(lon, lat), []
    for s in snapshots:
        hit = next((s["features"][i] for i in s["tree"].query(pt, predicate="within")), None)
        if hit is None:
            near = s["tree"].query_nearest(pt, max_distance=COAST_SNAP_DEG)
            hit = s["features"][near[0]] if len(near) else None
        entry = None if hit is None else [hit["name"], hit["subjecto"], hit["precision"]]
        if not runs or runs[-1][1:] != ([None, None, None] if entry is None else entry):
            runs.append([s["year"]] + ([None, None, None] if entry is None else entry))
    return runs


# ---------------- World Heritage properties ----------------
base = pd.read_csv(RAW / "wd_base.csv")
# Wikidata items that still carry a World Heritage id but are no longer a property of their own.
# With these removed the count matches the 1,273 properties on https://whc.unesco.org/en/list/.
NOT_ON_LIST = {
    "Q2015257": "Arabian Oryx Sanctuary, delisted 2007",
    "Q663836": "Dresden Elbe Valley, delisted 2009",
    "Q2021552": "Liverpool Maritime Mercantile City, delisted 2021",
    "Q205367": "Chateau de Chambord, part of the Loire Valley (933) since 2000",
    "Q852085": "Burgess Shale, part of the Canadian Rocky Mountain Parks (304) since 1984",
    "Q133575": "Cave of Altamira, part of the extended property 310 since 2008",
}
base = base[~base["item"].str.rsplit("/", n=1).str[-1].isin(NOT_ON_LIST)]
ca = pd.read_csv(RAW / "wd_country_all.csv")
country_now = ca[ca.dissolved.isna()].groupby("item")["countryLabel"].agg(lambda s: sorted(set(s)))
country_then = ca[ca.dissolved.notna()].groupby("item")["countryLabel"].agg(lambda s: sorted(set(s)))
incep = pd.read_csv(RAW / "wd_inception.csv").assign(y=lambda d: d.inception.map(year)).groupby("item")["y"].min()
inscr = pd.read_csv(RAW / "wd_inscribed.csv").assign(y=lambda d: d.inscribed.map(year)).groupby("item")["y"].min()
crit = pd.read_csv(RAW / "wd_criteria.csv").groupby("item")["critLabel"].agg(lambda s: sorted(set(s)))
art = pd.read_csv(RAW / "wd_article.csv").groupby("item")["article"].first()

# "bis"/"ter" ids are extensions of one property and "rev" ids are revised nominations; UNESCO lists all of them under the base id.
base["base_id"] = base.whsid.astype(str).str.replace(r"(bis|ter|rev)$", "", regex=True)
places, whs_all, n = [], [], {"no_coordinates": 0, "p571_dropped_natural": 0}
for whsid, g in base.groupby("base_id"):
    g = g.assign(score=g.item.map(lambda i: (i in inscr.index) + (i in crit.index))).sort_values("score", ascending=False)
    row = g.dropna(subset=["lat"]).head(1)
    if row.empty:
        # no coordinates: left off the map, but kept for the statistics (data/whs_all.json)
        n["no_coordinates"] += 1
        item = g.iloc[0]["item"]; cr = crit.get(item, [])
        whs_all.append({"id": f"whs-{whsid}", "name": g.iloc[0]["itemLabel"], "countries": country_now.get(item, []),
                        "inscribed_year": None if pd.isna(inscr.get(item)) else int(inscr.get(item)), "criteria": cr,
                        "category": ("mixed" if set(cr) & CULTURAL and set(cr) & NATURAL else "cultural" if set(cr) & CULTURAL
                                     else "natural" if set(cr) & NATURAL else None), "on_map": False})
        continue
    r = row.iloc[0]; item = r["item"]
    cr = crit.get(item, [])
    cat = ("mixed" if set(cr) & CULTURAL and set(cr) & NATURAL else "cultural" if set(cr) & CULTURAL
           else "natural" if set(cr) & NATURAL else None)
    sy = clean(incep.get(item))
    if sy is not None and cat in ("natural", "mixed"):
        # P571 on natural and mixed properties usually dates the park or sanctuary, not the place's history
        sy = None; n["p571_dropped_natural"] += 1
    lat, lon = round(float(r["lat"]), 5), round(float(r["lon"]), 5)
    places.append({
        "id": f"whs-{whsid}", "kind": "world_heritage", "name": r["itemLabel"],
        "countries": country_now.get(item, []),
        "former_states": country_then.get(item, []),  # dissolved states Wikidata also lists, e.g. Soviet Union
        "lat": lat, "lon": lon,
        "inscribed_year": clean(inscr.get(item)) and int(inscr.get(item)),
        "criteria": cr, "category": cat,
        "start_year": None if sy is None else int(sy),
        "start_year_source": None if sy is None else "wikidata:P571",
        "polities": polities_at(lat, lon),
        "wikidata": qid(item), "unesco_url": f"https://whc.unesco.org/en/list/{whsid}",
        # the article may hang on another item of the same property (e.g. the original before an extension)
        "wikipedia": clean(art.get(item)) or next((art[i] for i in g.item if i in art.index), None),
    })

whs_all += [{k: p[k] for k in ("id", "name", "countries", "inscribed_year", "criteria", "category")} | {"on_map": True} for p in places]
(OUT / "whs_all.json").write_text(json.dumps(whs_all, ensure_ascii=False, separators=(",", ":")))

# ---------------- intangible heritage elements ----------------
# They belong to communities and countries, not to a point: no coordinates, shown by country on the map.
ich = pd.read_csv(RAW / "wd_ich.csv")
ich_c = pd.read_csv(RAW / "wd_ich_country.csv")
ich_countries = ich_c.groupby("item")["countryLabel"].agg(lambda s: sorted(set(s)))
ich_iso = ich_c.dropna(subset=["iso"]).groupby("item")["iso"].agg(lambda s: sorted({f"{int(x):03d}" for x in s}))
ich_year = ich.assign(y=ich.inscribed.map(year)).groupby("ichid")["y"].min()
seen = set()
for _, r in ich.sort_values("ichid").iterrows():
    if r["ichid"] in seen: continue
    seen.add(r["ichid"])
    if "/" not in r["ichid"]:  # malformed id in Wikidata (no list prefix); skipped and counted
        n["ich_bad_id"] = n.get("ich_bad_id", 0) + 1; continue
    prefix = r["ichid"].split("/")[0]
    item = r["item"]
    places.append({
        # Wikidata falls back to the item id when there is no English label; show the UNESCO id instead
        "id": f"ich-{r['ichid'].replace('/', '-')}", "kind": "intangible",
        "name": r["itemLabel"] if not re.fullmatch(r"Q\d+", str(r["itemLabel"])) else f"UNESCO element {r['ichid']} (no English name in Wikidata)",
        "countries": ich_countries.get(item, []), "country_iso": ich_iso.get(item, []), "former_states": [],
        "lat": None, "lon": None,
        "inscribed_year": None if pd.isna(ich_year.get(r["ichid"])) else int(ich_year.get(r["ichid"])),
        "criteria": [], "category": None, "list": ICH_LISTS.get(prefix, prefix),
        "start_year": None, "start_year_source": None, "polities": [],
        "wikidata": qid(item), "unesco_url": f"https://ich.unesco.org/en/{r['ichid']}",  # Wikidata's formatter URL for P10221
        "wikipedia": clean(r.get("article")),
    })

# ---------------- polities: one entry per territory, followed across the border maps ----------------
# Names that the source maps use for one continuing state. Kept short and listed in DATA_NOTES.md.
POLITY_GROUPS = {
    "Rome": ["Rome", "Roman Republic", "Roman Empire", "Rome (Constantinus)", "Rome (Diocletianus)", "Rome (Galerius)",
             "Rome (Maximian)", "Western Roman Empire"],
    "Byzantine Empire": ["Eastern Roman Empire", "Byzantine Empire"],
    "Ottoman Empire": ["Ottoman Empire", "Ottoman Sultanate"],
    "Frankish realm": ["Franks", "Frankish Kingdom", "Carolingian Empire"],
    "France": ["France", "Kingdom of France"],
    "Carthage": ["Carthage", "Carthaginian Empire"],
    "Parthian Empire": ["Parthia", "Parthian Empire"],
    "Han Empire": ["Han", "Han Empire"],
    "Ming Empire": ["Ming Empire", "Ming Chinese Empire"],
    "Seljuk Empire": ["Seljuk Empire", "Seljuk Caliphate"],
    "Timurid Empire": ["Timurid Empire", "Timurid Emirates"],
    "Golden Horde": ["Golden Horde", "Khanate of the Golden Horde"],
    "Bukhara Khanate": ["Bokhara Khanate", "Bukara Khanate"],
    "Habsburg Austria": ["Austrian Empire", "Austria Hungary"],
    "Poland-Lithuania": ["Poland-Lithuania", "Polish–Lithuanian Commonwealth"],
    "United Kingdom": ["United Kingdom", "United Kingdom of Great Britain and Ireland"],
    "Castile": ["Castilla", "Castile", "Castille"],
}
GROUP_OF = {n: g for g, names in POLITY_GROUPS.items() for n in names}
polity_key = lambda name: GROUP_OF.get(name, name)

from shapely.ops import transform as shp_transform, unary_union
import math
def area_km2(geom):
    """Sinusoidal (equal-area) approximation; good to a few percent at map scale."""
    g = shp_transform(lambda x, y, z=None: (x * math.cos(math.radians(y)), y), geom)
    return g.area * 111.32 ** 2

pol = {}  # key -> {label, names, snaps: {year: geom}}
for s in snapshots:
    by_key = {}
    for f in s["features"]:
        k = polity_key(f["name"]); f["key"] = k
        by_key.setdefault(k, []).append(f["geom"])
    for k, geoms in by_key.items():
        e = pol.setdefault(k, {"names": set(), "snaps": {}})
        e["snaps"][s["year"]] = unary_union(geoms) if len(geoms) > 1 else geoms[0]
    for f in s["features"]:
        pol[f["key"]]["names"].add(f["name"])

years_all = [s["year"] for s in snapshots]
def neighbours(geom, year, k_self):
    """Polities in snapshot `year` that covered at least 10% of `geom`, largest share first."""
    s = next(x for x in snapshots if x["year"] == year)
    total = geom.area or 1
    hits = {}
    for i in s["tree"].query(geom):
        f = s["features"][i]
        if f["key"] == k_self: continue
        inter = f["geom"].intersection(geom).area
        if inter > 0: hits[f["key"]] = hits.get(f["key"], 0) + inter
    return [{"key": k, "share": round(v / total, 2)} for k, v in sorted(hits.items(), key=lambda x: -x[1]) if v / total >= 0.10][:4]

polities = []
for k, e in pol.items():
    ys = sorted(e["snaps"])
    first, last = ys[0], ys[-1]
    # "after" is measured from the last map where it still held at least a quarter of its peak area, so a
    # remnant (the Western Roman Empire in Britain on the 500 map) does not stand in for the empire's end
    areas = {y: area_km2(e["snaps"][y]) for y in ys}
    peak = max(areas.values())
    last_major = max(y for y in ys if areas[y] >= 0.25 * peak)
    i0, i1 = years_all.index(first), years_all.index(last_major)
    before = neighbours(e["snaps"][first], years_all[i0 - 1], k) if i0 > 0 else []
    after = neighbours(e["snaps"][last_major], years_all[i1 + 1], k) if i1 + 1 < len(years_all) else []
    polities.append({"key": k, "names": sorted(e["names"]), "first": first, "last": last,
                     "series": [[y, round(areas[y])] for y in ys], "last_major": last_major,
                     "centroids": {str(y): [round(c, 2) for c in e["snaps"][y].representative_point().coords[0]] for y in ys},
                     "before": before, "after": after})
(OUT / "polities.json").write_text(json.dumps(polities, ensure_ascii=False, separators=(",", ":")))

# ---------------- borders for the viewer ----------------
def rings(geom):
    polys = getattr(geom, "geoms", [geom])
    out = []
    for p in polys:
        p = p.simplify(SIMPLIFY_DEG, preserve_topology=True)
        if p.is_empty or p.area < 0.02: continue
        # some source features carry a third (z) coordinate; keep lon and lat only
        out.append([round(c, 2) for xy in p.exterior.coords for c in xy[:2]])
        # guard: every simplified ring must stay inside the feature's own bounding box
        x0, y0, x1, y1 = geom.bounds
        xs, ys = out[-1][0::2], out[-1][1::2]
        assert min(xs) >= x0 - 0.5 and max(xs) <= x1 + 0.5 and min(ys) >= y0 - 0.5 and max(ys) <= y1 + 0.5, "ring outside its feature"
    return out

borders = [{"year": s["year"], "features": [
    {"name": f["name"], "key": f["key"], "subjecto": f["subjecto"], "precision": f["precision"], "rings": rs}
    for f in s["features"] if (rs := rings(f["geom"]))]} for s in snapshots]

OUT.mkdir(exist_ok=True)
(OUT / "places.json").write_text(json.dumps(places, ensure_ascii=False, separators=(",", ":")))
(OUT / "borders.json").write_text(json.dumps(borders, ensure_ascii=False, separators=(",", ":")))
whs = [p for p in places if p["kind"] == "world_heritage"]
ichs = [p for p in places if p["kind"] == "intangible"]
changed = [p for p in whs if len({r[1] for r in p["polities"] if r[1]}) > 1]
rep = [
    f"world heritage properties: {len(whs)} (dropped without coordinates: {n['no_coordinates']})",
    f"  with inscription year: {sum(p['inscribed_year'] is not None for p in whs)}",
    f"  with criteria: {sum(bool(p['criteria']) for p in whs)}",
    f"  with start year (Wikidata P571): {sum(p['start_year'] is not None for p in whs)} (P571 dropped on natural/mixed: {n['p571_dropped_natural']})",
    f"  with a former state in Wikidata: {sum(bool(p['former_states']) for p in whs)}",
    f"  categories: " + str(pd.Series([p['category'] for p in whs]).value_counts(dropna=False).to_dict()),
    f"  inside a mapped polity in at least one snapshot: {sum(any(r[1] for r in p['polities']) for p in whs)}",
    f"  under more than one polity across snapshots: {len(changed)} (coastline snap {COAST_SNAP_DEG} degrees)",
    f"intangible heritage elements: {len(ichs)} (malformed ids skipped: {n.get('ich_bad_id', 0)})  with country: {sum(bool(p['countries']) for p in ichs)}  with inscription year: {sum(p['inscribed_year'] is not None for p in ichs)}",
    "  by list: " + str(pd.Series([p['list'] for p in ichs]).value_counts().to_dict()),
    f"border label corrections applied: {applied}",
    f"polities: {len(polities)} (name groups: {len(POLITY_GROUPS)})",
    f"border snapshots: {len(borders)} ({borders[0]['year']} to {borders[-1]['year']}), {(OUT / 'borders.json').stat().st_size // 1024} KB",
]
(OUT / "places_report.txt").write_text("\n".join(rep) + "\n"); print("\n".join(rep))
