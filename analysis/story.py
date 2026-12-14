"""The five chapters of the map's story mode: their years, layers, labels on the map, and the fact sheet the agent writes from.

Run: python analysis/story.py  ->  data/story.json
Inputs: data/flows.json (analysis/flows.py), data/polities.json (scripts/build_data.py),
        raw/wd_map_states.csv and raw/wd_map_peoples.csv (scripts/fetch_map_states.py).

Which territories count as states (chapter 1 labels and the largest_state check): the border maps draw cultural zones
the same way as states, and nothing in them tells the two apart. A territory is left out when none of its names is a
Wikidata state and either one of its names is a Wikidata ethnic group, people or archaeological culture, or a name says
what it is (DESCRIPTOR below: hunter-gatherers, nomads, peoples, culture, tribes, farmers, pastoralists...). All other
territories are kept, including names Wikidata does not know. Before 500 BCE the largest territories kept by this rule
are still mostly cultural and language zones (Andronovo, Dravidians, Sinic), so chapter 1 starts at 500 BCE.

Every label and fact is computed from those files; nothing is written by hand except chapter titles, year ranges and
the Wikipedia articles each chapter's context sentences may cite. Territory names are as the border maps give them.
"""
import csv, json, pathlib, re
from collections import Counter, defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
F = json.loads((DATA / "flows.json").read_text())
POL = json.loads((DATA / "polities.json").read_text())
MAP_YEARS = sorted({y for q in POL for y, _ in q["series"]})
TOP = 3
CH1_START = -500
DESCRIPTOR = re.compile(r"hunter|gatherer|nomad|\bpeoples?\b|cultures?\b|\btribes?\b|farmers|pastoral|herders|horticultur|fishers|foragers", re.I)
_read = lambda f: {r["name"] for r in csv.DictReader(open(ROOT / "raw" / f, encoding="utf-8"))}
WD_STATES, WD_PEOPLES = _read("wd_map_states.csv"), _read("wd_map_peoples.csv")
def classify(q):
    ns = q["names"]
    if any(n in WD_STATES for n in ns): return "state (Wikidata)"
    if any(n in WD_PEOPLES for n in ns): return "people or culture (Wikidata)"
    if any(DESCRIPTOR.search(n) for n in ns): return "people or culture (map label)"
    return "kept (not identified)"
CLASS = {q["key"]: classify(q) for q in POL}
STATES = sorted(k for k, c in CLASS.items() if not c.startswith("people"))

def area_on(year):
    """States on the map in force for `year` (see the rule above), largest first: (name, km2, centroid)."""
    snap = max(y for y in MAP_YEARS if y <= year)
    rows = []
    for q in POL:
        if CLASS[q["key"]].startswith("people"):
            continue
        a = dict((y, v) for y, v in q["series"]).get(snap)
        if a:
            c = q["centroids"].get(str(snap))
            rows.append((q["key"], a, c))
    return snap, sorted(rows, key=lambda r: -r[1])

# ---------------- 1. Empires rise and fall ----------------
ch1_years = [y for y in MAP_YEARS if CH1_START <= y <= 1500]
ch1_ann, ch1_facts = {}, []
for y in ch1_years:
    snap, rows = area_on(y)
    top = rows[:TOP]
    ch1_ann[y] = [{"type": "territory", "name": n, "lon": c[0], "lat": c[1], "text": n, "sub": f"{a / 1e6:.1f} million km²"}
                  for n, a, c in top if c]
    ch1_facts.append({"map_year": y, "largest": [{"territory": n, "area_km2": round(a)} for n, a, _ in top]})
largest_ever = max(((f["map_year"], f["largest"][0]) for f in ch1_facts), key=lambda t: t[1]["area_km2"])

# ---------------- 2. Europe's colonial reach ----------------
links, rulers = F["colonial"]["links"], F["colonial"]["rulers"]
ch2_years = [1500, 1550, 1600, 1650, 1700, 1750, 1800, 1850, 1878, 1900, 1914, 1938, 1950, 1960, 1975]
active = lambda y: [l for l in links if l["start"] <= y <= l["end"]]
ch2_ann, ch2_facts = {}, []
for y in ch2_years:
    c = Counter(l["ruler"] for l in active(y))
    ch2_ann[y] = [{"type": "capital", "ruler": k, "lon": rulers[k]["lon"], "lat": rulers[k]["lat"],
                   "text": f"{rulers[k]['name']}", "sub": f"{n} colon{'y' if n == 1 else 'ies'}"} for k, n in c.most_common()]
    ch2_facts.append({"year": y, "countries_ruled": dict(c), "total": sum(c.values())})
peak = {k: max(((f["year"], f["countries_ruled"].get(k, 0)) for f in ch2_facts), key=lambda t: t[1]) for k in rulers}

# ---------------- 3. The transatlantic slave trade ----------------
st = F["slave_trade"]; R = st["regions"]
decades = sorted({f["decade"] for f in st["flows"]})
ch3_ann, ch3_facts = {}, []
for d in decades:
    fl = sorted((f for f in st["flows"] if f["decade"] == d and f["from"] != f["to"]), key=lambda f: -f["arrived"])[:TOP]
    ch3_ann[d] = [{"type": "flow", "from": f["from"], "to": f["to"], "lon": R[f["to"]]["lon"], "lat": R[f["to"]]["lat"],
                   "text": f"{R[f['from']]['name']} → {R[f['to']]['name']}", "sub": f"{f['arrived']:,} people"} for f in fl]
    ch3_facts.append({"decade": d, "documented_arrivals": st["decade_totals"].get(str(d), 0),
                      "largest_flows": [{"from": R[f["from"]]["name"], "to": R[f["to"]]["name"], "arrived": f["arrived"]} for f in fl]})
pairs = defaultdict(int); dest = defaultdict(int); orig = defaultdict(int)
for f in st["flows"]:
    pairs[(f["from"], f["to"])] += f["arrived"]; dest[f["to"]] += f["arrived"]; orig[f["from"]] += f["arrived"]
ch3_summary = {"coverage": st["coverage"],
               "largest_flows_all_decades": [{"from": R[a]["name"], "to": R[b]["name"], "arrived": v} for (a, b), v in sorted(pairs.items(), key=lambda t: -t[1])[:5]],
               "largest_arrival_regions": [{"region": R[k]["name"], "arrived": v} for k, v in sorted(dest.items(), key=lambda t: -t[1])[:5]],
               "largest_embarkation_regions": [{"region": R[k]["name"], "arrived": v} for k, v in sorted(orig.items(), key=lambda t: -t[1])[:5]],
               "peak_decade": max(st["decade_totals"].items(), key=lambda t: t[1])}

# ---------------- 2. Colonial rule and the transatlantic slave trade (one chapter) ----------------
# The two overlap for three and a half centuries, so they share one run of steps: every decade while the slave trade
# records arrivals, then the years where colonial rule changed most. Each step shows the colonial powers' reach and,
# while it lasted, the decade's slave-trade flows.
col_years = sorted(set(range(1500, max(decades) + 1, 10)) | {1880, 1900, 1914, 1938, 1960, 1975})
col_ann, col_facts = {}, []
for y in col_years:
    c = Counter(l["ruler"] for l in active(y))
    caps = [{"type": "capital", "ruler": k, "lon": rulers[k]["lon"], "lat": rulers[k]["lat"],
             "text": f"{rulers[k]['name']}", "sub": f"{n} colon{'y' if n == 1 else 'ies'}"} for k, n in c.most_common(4)]
    col_ann[y] = caps + ch3_ann.get(y, [])[:2]
for y in ch2_years:
    c = Counter(l["ruler"] for l in active(y))
    col_facts.append({"year": y, "countries_ruled": dict(c), "total": sum(c.values())})

# ---------------- 4. Independence and new states ----------------
ch4_years = list(range(1945, 2001, 5))
ch4_ann, ch4_facts = {}, []
prev = 1940
for y in ch4_years:
    ended = [l for l in links if prev < l["end"] <= y]
    ch4_ann[y] = [{"type": "independence", "lon": l["lon"], "lat": l["lat"], "text": l["country"],
                   "sub": f"from {rulers[l['ruler']]['name']}, {l['end']}"} for l in sorted(ended, key=lambda l: l["end"])]
    ch4_facts.append({"years": [prev + 1, y], "colonial_rule_ended": len(ended),
                      "by_ruler": dict(Counter(l["ruler"] for l in ended))})
    prev = y
by_decade = Counter((l["end"] // 10) * 10 for l in links if 1940 <= l["end"] <= 2000)

# ---------------- 5. Migration today ----------------
mg = F["migration"]
ch5_ann, ch5_facts = {}, []
for y in mg["years"]:
    cs = sorted((c for c in mg["corridors"] if c["year"] == y), key=lambda c: -c["stock"])[:5]
    ch5_ann[y] = [{"type": "corridor", "lon": c["to_lon"], "lat": c["to_lat"], "text": f"{c['from_name']} → {c['to_name']}",
                   "sub": f"{c['stock'] / 1e6:.1f} million"} for c in cs]
    ch5_facts.append({"year": y, "world_migrants": mg["world_total"][str(y)] if str(y) in mg["world_total"] else mg["world_total"][y],
                      "largest_corridors": [{"from": c["from_name"], "to": c["to_name"], "people": c["stock"]} for c in cs]})

chapters = [
    {"id": "empires", "title": "Empires rise and fall", "years": ch1_years, "layers": ["rulers", "changes"],
     "intro": "The three largest states on each border map, 500 BCE to 1500, with names as the maps give them. Earlier maps show mostly cultural zones, so the chapter starts at 500 BCE.",
     "annotations": ch1_ann, "facts": {"by_map": ch1_facts, "largest_on_any_map": {"map_year": largest_ever[0], **largest_ever[1]}},
     "articles": ["Empire", "List of largest empires"], "sources": ["historical-basemaps (A. Ourednik)"]},
    {"id": "colonial", "title": "Colonial rule and the slave trade", "years": col_years, "layers": ["rulers", "colonial", "slavetrade", "changes"],
     "intro": "Colonial rule by 8 European powers, from each capital to the present-day countries it ruled, and, in the same years, enslaved Africans forced across the Atlantic: people recorded as arriving on documented voyages, by decade.",
     "annotations": col_ann,
     "facts": {"colonial_by_year": col_facts, "colonial_peak_per_ruler": {k: {"year": y, "countries": n} for k, (y, n) in peak.items()},
               "rulers": {k: v["name"] for k, v in rulers.items()},
               "slave_trade_by_decade": [{"decade": f["decade"], "documented_arrivals": f["documented_arrivals"], "largest_flows": f["largest_flows"][:2]} for f in ch3_facts],
               "slave_trade_summary": ch3_summary},
     "articles": ["Colonialism", "Atlantic slave trade", "Scramble for Africa"],
     "sources": [F["colonial"]["source"], st["source"], "historical-basemaps (A. Ourednik)"]},
    {"id": "independence", "title": "Independence and new states", "years": ch4_years, "layers": ["independence", "changes"], "borders": "cshapes",
     "intro": "Present-day countries in the year colonial rule ended, as COLDAT dates it.",
     "annotations": ch4_ann, "facts": {"by_period": ch4_facts, "by_decade": {str(k): v for k, v in sorted(by_decade.items())}},
     "articles": ["Decolonization", "Decolonisation of Africa"], "sources": [F["colonial"]["source"], "CShapes 2.0 borders (ETH Zurich ICR, CC BY-NC-SA 4.0)"]},
    {"id": "migration", "title": "Migration today", "years": mg["years"], "layers": ["migration", "changes"], "borders": "cshapes",
     "intro": "People living outside their country of birth: the largest corridors between countries.",
     "annotations": ch5_ann, "facts": {"by_year": ch5_facts}, "articles": ["International migration", "Human migration"],
     "sources": [mg["source"], "CShapes 2.0 borders (ETH Zurich ICR, CC BY-NC-SA 4.0)"]},
]
# ---------------- Meanwhile elsewhere ----------------
# For every step: what the other datasets show in the same years, away from the step's focus. Rules:
# - window: from the step's year to the next step's (at most 100 years; the last step reuses the previous span);
# - focus: the centre of the step's labelled points; "elsewhere" = at least ELSEWHERE_KM from it;
# - up to 2 of each, skipping the chapter's own thread: the largest states on the map in force for the step's year;
#   the events with the most Wikipedia editions that began in the window.
import math
EV = [e for e in json.loads((DATA / "events.json").read_text()) if e["kind"] == "event" and e["lat"] is not None]
ELSEWHERE_KM, PER_KIND = 3000, 2
def km(a, b):
    p1, p2, dl = math.radians(a[1]), math.radians(b[1]), math.radians(b[0] - a[0])
    return 6371 * math.acos(max(-1.0, min(1.0, math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl))))
def focus_of(anns):
    pts = [(a["lon"], a["lat"]) for a in anns if a.get("lon") is not None]
    if not pts: return None
    x = sum(math.cos(math.radians(la)) * math.cos(math.radians(lo)) for lo, la in pts)
    y = sum(math.cos(math.radians(la)) * math.sin(math.radians(lo)) for lo, la in pts)
    z = sum(math.sin(math.radians(la)) for lo, la in pts)
    return (math.degrees(math.atan2(y, x)), math.degrees(math.atan2(z, math.hypot(x, y))))
def far(f, lon, lat):
    return f is None or km(f, (lon, lat)) >= ELSEWHERE_KM
yr = lambda y: f"{-y} BCE" if y < 0 else str(y)
def meanwhile(ch):
    out, ys = {}, ch["years"]
    for i, y in enumerate(ys):
        span = min(100, (ys[i + 1] - y) if i + 1 < len(ys) else (y - ys[i - 1] if i else 100))
        w0, w1 = y, y + span - 1
        f = focus_of(ch["annotations"].get(y, []))
        items, gaps = [], []
        if ch["id"] != "empires" and y <= MAP_YEARS[-1] + 50:
            snap, rows = area_on(y)
            st = [(n, a, c) for n, a, c in rows if c and far(f, c[0], c[1])][:PER_KIND]
            items += [{"kind": "state", "name": n, "lon": c[0], "lat": c[1], "sub": f"{a / 1e6:.1f} million km² on the {yr(snap)} map", "year": snap} for n, a, c in st]
            if not st: gaps.append("states")
        ev = sorted((e for e in EV if w0 <= e["from"] <= w1 and far(f, e["lon"], e["lat"])), key=lambda e: -e["links"])[:PER_KIND]
        items += [{"kind": "event", "name": e["name"], "lon": e["lon"], "lat": e["lat"], "sub": f"{e['type']}, {yr(e['from'])}", "year": e["from"], "id": e["id"]} for e in ev]
        if not ev: gaps.append("events")
        out[y] = {"window": [w0, w1], "items": items, "none_recorded": gaps}
    return out
for ch in chapters:
    ch["meanwhile"] = meanwhile(ch)
    # the agent sees at most 6 evenly spaced steps, so the facts stay within a small local model's context
    ys = list(ch["meanwhile"]); pick = ys if len(ys) <= 6 else [ys[round(i * (len(ys) - 1) / 5)] for i in range(6)]
    ch["facts"]["meanwhile_elsewhere"] = {str(y): [{"kind": m["kind"], "name": m["name"], "detail": m["sub"]} for m in ch["meanwhile"][y]["items"]] for y in pick}

(DATA / "story.json").write_text(json.dumps({"chapters": chapters, "map_years": MAP_YEARS, "state_territories": STATES,
                                            "territory_classes": dict(Counter(CLASS.values()))},
                                           ensure_ascii=False, separators=(",", ":")))
print("territory classes:", dict(Counter(CLASS.values())))
for c in chapters:
    mw = c["meanwhile"]; print(c["id"], "meanwhile items per step:", round(sum(len(v["items"]) for v in mw.values()) / len(mw), 1))
for c in chapters:
    print(c["id"], len(c["years"]), "steps,", sum(len(v) for v in c["annotations"].values()), "labels")
print("largest on any map:", largest_ever)
print("colonial peaks:", peak)
print("slave trade peak decade:", ch3_summary["peak_decade"], ch3_summary["largest_flows_all_decades"][:2])
print("independence by decade:", dict(sorted(by_decade.items())))
