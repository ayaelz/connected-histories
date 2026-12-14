"""Build data/events.json from raw/wd_events.csv (scripts/q_events.rq, Wikidata).
Two kinds:
  state  a historical state with a start and end year (its rise and fall), from Wikidata "historical country"
  event  a war, battle, siege, treaty, revolution, rebellion or pandemic with a year
Importance is the number of Wikipedia language editions (sitelinks). Run: python scripts/build_events.py"""
import json, re, pathlib
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent

def year(s):
    if not isinstance(s, str): return None
    m = re.match(r"^([+-]?)(\d+)-", s.strip())
    if not m: return None
    # Wikidata's query service writes BCE years in astronomical numbering (year 0 = 1 BCE, -0479 = 480 BCE): subtract one for years at or below zero.
    y = -int(m.group(2)) if m.group(1) == "-" else int(m.group(2))
    return y - 1 if y <= 0 else y

d = pd.read_csv(ROOT / "raw" / "wd_events.csv")
out, skipped = [], {"no_year": 0, "out_of_range": 0}
for qid, g in d.groupby("e"):
    r = g.sort_values("links", ascending=False).iloc[0]
    types = sorted(set(g.typeLabel.dropna()))
    kind = "state" if "historical country" in types else "event"
    start = min((y for y in map(year, list(g.start) + list(g.inception)) if y is not None), default=None)
    point = min((y for y in map(year, g.point) if y is not None), default=None)
    end = max((y for y in map(year, list(g.end) + list(g.dissolved)) if y is not None), default=None)
    y0 = start if start is not None else point
    if y0 is None or (kind == "state" and end is None):
        skipped["no_year"] += 1; continue
    if y0 < -3000 or y0 > 2026 or (end is not None and end < y0):
        skipped["out_of_range"] += 1; continue
    out.append({"id": qid.rsplit("/", 1)[-1], "kind": kind, "name": r["eLabel"],
                "type": [t for t in types if t != "historical country"][0] if kind == "event" and len(types) else ("state" if kind == "state" else None),
                "from": y0, "to": end if end is not None and end <= 2026 else None,
                "lat": None if pd.isna(r["lat"]) else round(float(r["lat"]), 3), "lon": None if pd.isna(r["lon"]) else round(float(r["lon"]), 3),
                "links": int(r["links"]), "wikipedia": None if pd.isna(r["article"]) else r["article"]})
out.sort(key=lambda e: (e["from"], -e["links"]))
(ROOT / "data" / "events.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
s = pd.DataFrame(out)
print(len(out), "events;", s.kind.value_counts().to_dict(), "skipped", skipped)
print("with coordinates:", int(s.lat.notna().sum()))
print(s.groupby(pd.cut(s["from"], [-3001, -500, 0, 500, 1000, 1500, 1800, 1900, 2026])).size().to_dict())
