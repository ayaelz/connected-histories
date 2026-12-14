"""Context for the viewer's Evaluation tab: each site's UNESCO region and the sites drawn for the evaluation runs.

Run: python analysis/eval_context.py  ->  data/eval_context.json
Inputs: raw/unesco_whc_list.xlsx (UNESCO's region for each property), evals/run_sample.json.
Evidence per region is measured from the runs themselves in the viewer (which claims got source text, and how much),
because the verifier also finds articles by searching Wikipedia, so a missing link in Wikidata does not mean missing text.
"""
import json, pathlib
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
L = pd.read_excel(ROOT / "raw/unesco_whc_list.xlsx", keep_default_na=False, na_values=[""])
REGIONS = ["Europe and North America", "Asia and the Pacific", "Latin America and the Caribbean", "Africa", "Arab States"]
region_of = {f"whs-{int(r.id_no)}": r.region_en for _, r in L.iterrows()}
sample = json.loads((ROOT / "evals/run_sample.json").read_text())
out = {"region_of": region_of, "regions": REGIONS,
       "multi_region_sites": sum(1 for v in region_of.values() if "," in v),
       "run_sample": {"seed": sample["seed"], "per_region": sample["per_region"], "sites": [s["id"] for s in sample["sites"]]}}
(ROOT / "data/eval_context.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
print(len(region_of), "properties;", len(out["run_sample"]["sites"]), "sites in the run sample")
