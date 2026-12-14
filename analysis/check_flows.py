"""Recompute samples of the map's flows straight from the raw files, by separate code, and compare with data/flows.json.

Run: python analysis/check_flows.py   (exits with an error if any value differs)
"""
import csv, json, pathlib, sys
from collections import defaultdict
import openpyxl

ROOT = pathlib.Path(__file__).resolve().parent.parent
F = json.loads((ROOT / "data/flows.json").read_text())
fails = []
def same(label, got, want):
    ok = got == want
    print(f"{'ok  ' if ok else 'FAIL'} {label}: map {got!r}, source {want!r}")
    if not ok: fails.append(label)

# ---- COLDAT: every colony line against the raw dyads file ----
raw = {}
with open(ROOT / "raw/coldat/COLDAT_dyads.tab", encoding="utf-8") as fh:
    for r in csv.DictReader(fh, delimiter="\t"):
        if r["col"] == "1":
            raw[(r["country"], r["colonizer"])] = (int(float(r["colstart_max"])), int(float(r["colend_max"])))
drawn = {(l["coldat_name"], l["ruler"]): (l["start"], l["end"]) for l in F["colonial"]["links"]}
same("colonial lines, count", len(drawn), len(raw))
same("colonial lines, all dates", sorted(drawn.items()), sorted(raw.items()))

# ---- SlaveVoyages: decade sums for every drawn pair, recomputed from the voyage file ----
regions = set(F["slave_trade"]["regions"])
sums, voy, total, n_doc = defaultdict(int), defaultdict(int), 0, 0
with open(ROOT / "raw/slavevoyages/tastdb-exp-2019.csv", encoding="latin-1") as fh:
    for r in csv.DictReader(fh):
        a = r["SLAARRIV"].strip()
        if not a or float(a) <= 0: continue
        n_doc += 1; total += int(float(a))
        frm, to = r["MAJBYIMP"].strip(), r["MJSELIMP"].strip()
        frm = str(int(float(frm))) if frm else ""; to = str(int(float(to))) if to else ""
        if frm in regions and to in regions:
            k = (int(r["YEARAM"]) // 10 * 10, frm, to); sums[k] += int(float(a)); voy[k] += 1
same("slave trade, voyages with documented arrivals", F["slave_trade"]["coverage"]["voyages_with_documented_arrivals"], n_doc)
same("slave trade, documented arrivals", F["slave_trade"]["coverage"]["arrivals_documented"], total)
same("slave trade, every decade and pair", sorted(((f["decade"], f["from"], f["to"]), f["arrived"], f["voyages"]) for f in F["slave_trade"]["flows"]),
     sorted((k, v, voy[k]) for k, v in sums.items()))

# ---- UN DESA: the top corridor of each year, recomputed from the workbook ----
ws = openpyxl.load_workbook(ROOT / "raw/undesa/undesa_pd_2024_ims_stock_by_sex_destination_and_origin.xlsx", read_only=True)["Table 1"]
rows = list(ws.iter_rows(min_row=12, values_only=True))
codes = {c["from"] for c in F["migration"]["corridors"]} | {c["to"] for c in F["migration"]["corridors"]}
keep = json.loads((ROOT / "data/flows.json").read_text())["migration"]["years"]
for i, y in enumerate(keep):
    best = max(((r[7 + i], str(r[6]).zfill(3), str(r[4]).zfill(3)) for r in rows
                if r[4] is not None and r[6] is not None and str(r[4]).zfill(3) in codes and str(r[6]).zfill(3) in codes
                and r[4] != r[6] and isinstance(r[7 + i], (int, float))), default=None)
    top = max((c for c in F["migration"]["corridors"] if c["year"] == y), key=lambda c: c["stock"])
    same(f"migration {y}, largest corridor", (top["stock"], top["from"], top["to"]), (int(best[0]), best[1], best[2]))

print(f"\n{len(fails)} difference(s)")
sys.exit(1 if fails else 0)
