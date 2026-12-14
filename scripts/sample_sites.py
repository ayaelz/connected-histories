"""Pick the sites for the evaluation runs: the same number from each UNESCO region, at random with a fixed seed.

Run: python scripts/sample_sites.py  ->  evals/run_sample.json and the command to run them
A site is eligible if it is on the map (has coordinates) and lists exactly one UNESCO region. Sites that already
have a run in runs/ are skipped. The seed is fixed so the same sample comes out every time.
"""
import json, pathlib, random
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
PER_REGION, SEED = 6, 2026
REGIONS = ["Europe and North America", "Asia and the Pacific", "Latin America and the Caribbean", "Africa", "Arab States"]

L = pd.read_excel(ROOT / "raw/unesco_whc_list.xlsx", keep_default_na=False, na_values=[""])
on_map = {p["id"] for p in json.loads((ROOT / "data/places.json").read_text()) if p["kind"] != "intangible"}
done = {f.name.split(".")[0] for f in (ROOT / "runs").glob("whs-*.json")} if (ROOT / "runs").exists() else set()
L["pid"] = "whs-" + L.id_no.astype(str)
L = L[L.pid.isin(on_map) & ~L.pid.isin(done) & ~L.region_en.str.contains(",")]

rng = random.Random(SEED)
sample = []
for r in REGIONS:
    pool = sorted(L[L.region_en == r].pid)
    for pid in rng.sample(pool, PER_REGION):
        row = L[L.pid == pid].iloc[0]
        sample.append({"id": pid, "name": row.name_en, "region": r, "category": row.category.lower(), "states": row.states_name_en})
(ROOT / "evals/run_sample.json").write_text(json.dumps({"seed": SEED, "per_region": PER_REGION, "skipped_existing": sorted(done),
                                                        "sites": sample}, ensure_ascii=False, indent=1))
for s in sample: print(f"{s['id']:10s} {s['region']:32s} {s['category']:9s} {s['name'][:60]}")
print("\n" + " ".join(s["id"] for s in sample))
