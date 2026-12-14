"""Generate structured eval cases from data/places.json: true claims, plus planted errors.
These test the checker's logic and tolerances. They are drawn from the same records the checker reads,
so a perfect score here says the rules work, not that the records are right.
Run: python evals/make_structured_cases.py  -> evals/structured_cases.jsonl"""
import json, random, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
P = [p for p in json.loads((ROOT / "data/places.json").read_text()) if p["kind"] == "world_heritage"]
rng = random.Random(7)
countries = sorted({c for p in P for c in p["countries"]})
cases = []
def add(kind, place_ids, value, text, expected, note):
    cases.append({"id": f"s{len(cases)+1:03d}", "set": "structured", "reviewed": True, "expected": expected,
                  "note": note, "claim": {"text": text, "kind": kind, "place_ids": place_ids, "value": value}})
for p in rng.sample([p for p in P if p["inscribed_year"]], 8):
    add("inscribed_year", [p["id"]], p["inscribed_year"], f"{p['name']} was inscribed in {p['inscribed_year']}.", "supported", "true")
    y = p["inscribed_year"] + rng.choice([-3, -1, 2, 5])
    add("inscribed_year", [p["id"]], y, f"{p['name']} was inscribed in {y}.", "contradicted", "planted: year shifted")
for p in rng.sample([p for p in P if p["countries"]], 6):
    add("country", [p["id"]], p["countries"][0], f"{p['name']} is in {p['countries'][0]}.", "supported", "true")
    wrong = rng.choice([c for c in countries if c not in p["countries"]])
    add("country", [p["id"]], wrong, f"{p['name']} is in {wrong}.", "contradicted", "planted: wrong country")
for p in rng.sample([p for p in P if p["criteria"]], 6):
    c = p["criteria"][0].strip("()")
    add("criterion", [p["id"]], c, f"{p['name']} was inscribed under criterion ({c}).", "supported", "true")
    w = rng.choice([x for x in ["i","ii","iii","iv","v","vi","vii","viii","ix","x"] if f"({x})" not in p["criteria"]])
    add("criterion", [p["id"]], w, f"{p['name']} was inscribed under criterion ({w}).", "contradicted", "planted: wrong criterion")
for p in rng.sample([p for p in P if p["start_year"] is not None], 6):
    s = p["start_year"]
    add("start_year", [p["id"]], s + 10, f"{p['name']} dates from around {s+10}.", "supported", "true within tolerance (+10)")
    add("start_year", [p["id"]], s + 400, f"{p['name']} dates from around {s+400}.", "contradicted", "planted: 400 years off")
for p in rng.sample([p for p in P if p["start_year"] is None and p["category"] == "cultural"], 3):
    add("start_year", [p["id"]], 1500, f"{p['name']} dates from around 1500.", "unsupported", "no start year on record")
pairs = [rng.sample(P, 2) for _ in range(4)]
import math
def km(a, b):
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"]); dl = math.radians(b["lon"] - a["lon"])
    h = math.sin((p2-p1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2; return 2*6371*math.asin(math.sqrt(h))
for a, b in pairs:
    d = round(km(a, b))
    add("distance_km", [a["id"], b["id"]], d, f"{a['name']} and {b['name']} are about {d} km apart.", "supported", "true")
    add("distance_km", [a["id"], b["id"]], round(d * 1.5), f"{a['name']} and {b['name']} are about {round(d*1.5)} km apart.", "contradicted", "planted: distance x1.5")
# border timelines: true rows with precise borders, and the same year with another place's polity planted
precise = [(p, r) for p in P for r in p["polities"] if r[1] and r[3] == 3 and r[0] >= 1800]
for p, r in rng.sample(precise, 6):
    add("polity", [p["id"]], {"polity": r[1], "year": r[0]}, f"{p['name']} lay in {r[1]} in {r[0]}.", "supported", "true (precise borders)")
    others = sorted({x[1] for q in P for x in q["polities"] if x[0] == r[0] and x[1] and x[1] != r[1] and x[2] != r[2]})
    w = rng.choice(others)
    add("polity", [p["id"]], {"polity": w, "year": r[0]}, f"{p['name']} lay in {w} in {r[0]}.", "contradicted", "planted: another polity")
add("country", ["whs-999999"], "Spain", "An unknown place is in Spain.", "unsupported", "unknown id")
out = ROOT / "evals/structured_cases.jsonl"
out.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in cases) + "\n"); print(len(cases), "cases ->", out)
