"""Thinkers on the map: where and when each philosopher worked, and who Wikidata records as influencing whom.

Run: python analysis/ideas.py  ->  data/ideas.json      Input: raw/wd_thinkers.csv, raw/wd_influences.csv
(scripts/fetch_ideas.py).

Rules, all stated in the output so the viewer and the checker use the same ones:
- place: birthplace (Wikidata P19), recorded for nearly every thinker; work locations (P937) are listed, not mapped;
- active years: from age 20 to death; with no death date, to age 70; with no birth date, the 50 years before death;
- a century step holds every thinker whose active years overlap it, and every influence link whose influenced
  thinker is active then (the influencer may be centuries earlier: that is the point of the chapter);
- coverage: thinkers by continent of birthplace, so the map's gaps can be read as gaps in the record;
- between countries: influence links counted by the present-day country of each birthplace (Wikidata P17), drawn as
  one line per pair of countries; a country's point is the average position of the thinkers born there.
"""
import csv, json, math, pathlib
from collections import Counter, defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
P = list(csv.DictReader(open(ROOT / "raw" / "wd_thinkers.csv", encoding="utf-8")))
L = list(csv.DictReader(open(ROOT / "raw" / "wd_influences.csv", encoding="utf-8")))
SRC = json.loads((ROOT / "raw" / "wd_ideas_source.json").read_text())
START, END = -600, 1900

# Ideas: the MAX_IDEAS most widely documented religions, ideologies and movements (Wikipedia editions; candidates
# from scripts/fetch_ideas.py), minus NOT_IDEAS, items Wikidata files under an idea class that are not ideas. A
# thinker carries an idea when tagged with it, or with a narrower item under it, as movement (P135), political
# ideology (P1142) or religion (P140); religion counts only for people who died before 1950, so the map does not
# label living people by religion. An idea's spread on the map is where and when its thinkers lived; for ideas with
# few such thinkers, the agent adds origin and spread from Wikipedia (connected_histories ideas).
MAX_IDEAS = 40
NOT_IDEAS = {"Taliban": "an organization", "humor": "a genre", "satire": "a genre", "rapping": "a genre", "epic poem": "a genre",
             "dialectic": "a method of argument", "patriotism": "an attitude"}
RELIGION_BEFORE = 1950
IDEA_ROWS = [r for r in csv.DictReader(open(ROOT / "raw" / "wd_ideas.csv", encoding="utf-8")) if r["name"] not in NOT_IDEAS]
IDEA_ROWS = sorted(IDEA_ROWS, key=lambda r: -int(r["sitelinks"]))[:MAX_IDEAS]
UNDER = defaultdict(set)
for r in csv.DictReader(open(ROOT / "raw" / "wd_tag_under_idea.csv", encoding="utf-8")):
    UNDER[r["tag"]].add(r["idea"])
TAGS = list(csv.DictReader(open(ROOT / "raw" / "wd_thinker_tags.csv", encoding="utf-8")))

def active(born, died):
    if born is not None:
        return born + 20, died if died is not None else born + 70
    return died - 50, died

# Work locations (P937) are recorded for under a third of the set, often several per person and some of them odd
# (Göttingen for Voltaire), so every thinker is placed at their birthplace, the one place recorded once for nearly all;
# the work locations are kept and listed in the panel.
WORK = {p["id"]: [w.split("|")[0] for w in p["workplaces"].split(";") if w] for p in P}

thinkers = {}
for p in P:
    lon, lat, kind, place = p["birth_lon"], p["birth_lat"], "born", p["birthplace"]
    born = int(p["born"]) if p["born"] else None
    died = int(p["died"]) if p["died"] else None
    if not lon or (born is None and died is None):
        continue
    a0, a1 = active(born, died)
    name = p["name"] if not (p["name"].startswith("Q") and p["name"][1:].isdigit()) else f"(no English name, {p['id']})"
    thinkers[p["id"]] = {"id": p["id"], "name": name, "born": born, "died": died, "from": a0, "to": a1,
                         "lon": float(lon), "lat": float(lat), "place": place, "place_kind": kind,
                         "worked": WORK[p["id"]][:4], "country": p["birth_country"] or None, "continent": p["birth_continent"] or "unknown", "sitelinks": int(p["sitelinks"]), "wikipedia": p["wikipedia"]}
keep = {r["id"] for r in IDEA_ROWS}
by_idea = defaultdict(set)
for g in TAGS:
    t = thinkers.get(g["thinker"])
    if not t:
        continue
    if g["property"] == "P140" and not (t["died"] is not None and t["died"] < RELIGION_BEFORE):
        continue
    for i in UNDER.get(g["tag"], ()):
        if i in keep:
            by_idea[i].add(t["id"])
ideas = []
for r in IDEA_ROWS:
    ts = sorted(by_idea[r["id"]], key=lambda t: thinkers[t]["from"])
    ideas.append({"id": r["id"], "name": r["name"], "wikipedia": r["wikipedia"], "sitelinks": int(r["sitelinks"]),
                  "classes": r["classes"].split(";"), "thinkers": ts,
                  "first": min((thinkers[t]["from"] for t in ts), default=None), "last": max((thinkers[t]["to"] for t in ts), default=None),
                  "countries": dict(Counter(thinkers[t]["country"] for t in ts if thinkers[t]["country"]).most_common())})
for t in thinkers.values():
    t["ideas"] = [x["id"] for x in ideas if t["id"] in x["thinkers"]]

links = sorted({(l["thinker"], l["influenced_by"]) for l in L if l["thinker"] in thinkers and l["influenced_by"] in thinkers and l["thinker"] != l["influenced_by"]})

def km(a, b):
    p1, p2, dl = math.radians(a["lat"]), math.radians(b["lat"]), math.radians(b["lon"] - a["lon"])
    return 6371 * math.acos(max(-1, min(1, math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl))))

def yr(y):
    return f"{-y} BCE" if y < 0 else str(y)

def life(t):
    b, d = t["born"], t["died"]
    if b is not None and d is not None:
        return f"{yr(b)}–{yr(d)}" if (b < 0) == (d < 0) or b >= 0 else f"{-b} BCE–{d} CE"
    return f"born {yr(b)}" if b is not None else f"died {yr(d)}"

steps = list(range(START, END + 1, 100))
ann, facts, cover = {}, [], {}
for y in steps:
    on = [t for t in thinkers.values() if t["from"] <= y + 99 and t["to"] >= y]
    ids = {t["id"] for t in on}
    ls = [(a, b) for a, b in links if a in ids]
    cited = Counter(b for _, b in ls)
    far = sorted(ls, key=lambda l: -km(thinkers[l[0]], thinkers[l[1]]))[:3]
    # labels go to the best-known thinkers whose active years are centred in this century, so a thinker active
    # mostly in the next one (Einstein from 1899) is labelled there
    centred = [t for t in on if y <= (t["from"] + t["to"]) / 2 < y + 100]
    top = sorted(centred, key=lambda t: -t["sitelinks"])[:4]
    ann[y] = [{"type": "thinker", "lon": t["lon"], "lat": t["lat"], "text": t["name"],
               "sub": f"born in {t['place']} · {life(t)}"} for t in top]
    cover[y] = dict(Counter(t["continent"] for t in on))
    pairs = Counter((thinkers[b]["country"], thinkers[a]["country"]) for a, b in ls
                    if thinkers[a]["country"] and thinkers[b]["country"] and thinkers[a]["country"] != thinkers[b]["country"])
    act = []
    for x in ideas:
        here = [thinkers[t] for t in x["thinkers"] if t in ids]
        if here:
            act.append({"idea": x["name"], "thinkers_active": len(here), "countries": sorted({h["country"] for h in here if h["country"]}),
                        "links_within_idea": sum(1 for a, b in ls if a in x["thinkers"] and b in x["thinkers"])})
    act.sort(key=lambda r: -r["thinkers_active"])
    facts.append({"ideas_active": act[:6], "between_countries": [{"from": f, "to": t, "influences": n} for (f, t), n in pairs.most_common(5)], "century_start": y, "thinkers_on_map": len(on), "by_continent": cover[y], "influence_links": len(ls),
                  "named_as_influence_most_often": [{"thinker": thinkers[k]["name"], "times": n} for k, n in cited.most_common(3)],
                  "longest_links": [{"thinker": thinkers[a]["name"], "influenced_by": thinkers[b]["name"],
                                     "km": round(km(thinkers[a], thinkers[b]))} for a, b in far],
                  "best_known": [t["name"] for t in top]})

by_country = defaultdict(list)
for t in thinkers.values():
    if t["country"]:
        by_country[t["country"]].append(t)
country_points = {c: [round(sum(t["lon"] for t in ts) / len(ts), 2), round(sum(t["lat"] for t in ts) / len(ts), 2)] for c, ts in by_country.items()}

# Gazetteer for the places the agent names (scripts and checks match names exactly, ignoring case): present-day and
# historical states from CShapes (each name and the name in brackets, "Iran (Persia)"), then thinkers' birthplaces.
from shapely.geometry import shape
gazetteer = {}
for f in json.loads((ROOT / "data" / "cshapes.json").read_text())["features"]:
    c = shape(f["g"]).representative_point()
    for n in [f["n"].split(" (")[0]] + [x.rstrip(")") for x in f["n"].split(" (")[1:]]:
        gazetteer.setdefault(n.strip(), [round(c.x, 2), round(c.y, 2)])
for t in sorted(thinkers.values(), key=lambda t: -t["sitelinks"]):
    if t["place"]:
        gazetteer.setdefault(t["place"], [t["lon"], t["lat"]])

doc = {"source": f"Wikidata (CC0), philosophers with at least {SRC['min_sitelinks']} Wikipedia editions, retrieved {SRC['retrieved']}",
       "rules": {"place": "birthplace (P19); work locations (P937) listed, not mapped", "active": "age 20 to death; no death date: to age 70; no birth date: 50 years before death",
                 "step": "century; thinkers active in it, and links whose influenced thinker is active in it", "min_sitelinks": SRC["min_sitelinks"]},
       "steps": steps, "country_points": country_points, "ideas": ideas, "gazetteer": gazetteer,
       "idea_rules": {"selection": f"the {MAX_IDEAS} religions, ideologies and movements with the most Wikipedia editions (Wikidata)", "not_ideas": NOT_IDEAS,
                      "thinkers": f"tagged with the idea or a narrower item as movement (P135), political ideology (P1142), or religion (P140) for people who died before {RELIGION_BEFORE}"},
       "thinkers": sorted(thinkers.values(), key=lambda t: t["from"]), "influences": links,
       "coverage": {"all": dict(Counter(t["continent"] for t in thinkers.values())), "by_step": {str(k): v for k, v in cover.items()}},
       "annotations": {str(k): v for k, v in ann.items()}, "facts": facts}
(ROOT / "data" / "ideas.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
print(len(thinkers), "thinkers on the map,", len(links), "influence links,", len(ideas), "ideas")
print("ideas:", [(x["name"], len(x["thinkers"])) for x in ideas])
print("coverage:", doc["coverage"]["all"])
print("with a work location listed:", sum(bool(t["worked"]) for t in thinkers.values()))
