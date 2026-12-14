"""Political regime by state, 1789 to 2025, and what happened in the same years as each change. -> data/regimes.json

- Regime: Our World in Data "Political regime" (raw/owid_political_regime.csv), from V-Dem's Regimes of the World
  classification: closed autocracy, electoral autocracy, electoral democracy, liberal democracy. The classification is
  V-Dem's; OWID publishes it per country and year.
- Units: each OWID entity is joined to the CShapes units that carry its name (exact, or the CShapes name before its
  bracket), with the overrides in NAMES where the two spell a country differently or where one CShapes unit is covered by
  more than one OWID entity over time (first entity with a value in a year wins). OWID entities with no CShapes unit
  (the German and Italian states before unification, Hong Kong and others) are kept in the data but not drawn.
- Shifts: a year in which an entity's category differs from its previous year.
- Same years: Wikidata coups d'état, revolutions and civil wars (raw/wd_regime_events.json, scripts/fetch_regimes.py)
  in the same country (ISO 3166-1 alpha-3 from Wikidata P298 against the OWID code, or the Wikidata country label against
  the OWID entity name, or a historical state mapped in STATE_OF) that began in the shift year or the two years before. They are listed as what happened in the
  same years; neither source says they caused the change.
"""
import csv, json, pathlib
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[1]
CATS = ["Closed autocracy", "Electoral autocracy", "Electoral democracy", "Liberal democracy"]
# CShapes unit name -> OWID entities in priority order
NAMES = {
    "Bosnia-Herzegovina": ["Bosnia and Herzegovina"], "Cote D'Ivoire": ["Cote d'Ivoire"],
    "Czech Republic": ["Czechia"], "Czechoslovakia": ["Czechia"],
    "Congo, Democratic Republic of (Zaire)": ["Democratic Republic of Congo"],
    "Vietnam, Democratic Republic of": ["Democratic Republic of Vietnam", "Vietnam"], "Vietnam, Republic of": ["Republic of Vietnam"],
    "German Democratic Republic": ["East Germany"], "German Federal Republic": ["West Germany", "Germany"],
    "Swaziland (Eswatini)": ["Eswatini"], "Italy/Sardinia": ["Italy", "Piedmont-Sardinia"], "Kyrgyz Republic": ["Kyrgyzstan"],
    "Korea": ["South Korea"], "Korea, People's Republic of": ["North Korea"], "Korea, Republic of": ["South Korea"],
    "Macedonia (FYROM/North Macedonia)": ["North Macedonia"], "Rumania": ["Romania"],
    "British Somaliland (Somaliland Republic)": ["Somaliland"], "Surinam": ["Suriname"],
    "United States of America": ["United States"], "Yemen (Arab Republic of Yemen)": ["Yemen Arab Republic", "Yemen"],
    "Yemen, People's Republic of": ["Yemen People's Republic"], "Yugoslavia": ["Serbia"], "Austria-Hungary": ["Austria"],
    "Palestinian territories": ["Palestine/West Bank"], "West Bank": ["Palestine/West Bank"], "Gaza": ["Palestine/Gaza"],
}
# Wikidata country (a historical state) -> the OWID entity whose V-Dem series covers it; only states that fall in V-Dem's
# years (1789 on) and have a single successor in OWID
STATE_OF = {
    "Republic of China": "Taiwan", "Ottoman Empire": "Turkey", "Russian Empire": "Russia", "Russian Republic": "Russia",
    "Soviet Union": "Russia", "Kingdom of Spain": "Spain", "Second Spanish Republic": "Spain", "Spanish Republic at War": "Spain",
    "Spain under the Restoration": "Spain", "First Spanish Republic": "Spain", "Empire of Japan": "Japan",
    "South Vietnam": "Republic of Vietnam", "Weimar Republic": "Germany", "French First Republic": "France",
    "Kingdom of France": "France", "Republic of Upper Volta": "Burkina Faso", "First Republic of Iraq": "Iraq",
    "Kingdom of Iraq": "Iraq", "Kingdom of Romania": "Romania", "Kingdom of Greece": "Greece", "Kingdom of Hungary": "Hungary",
    "Kingdom of Portugal": "Portugal", "Siam": "Thailand", "Kingdom of Yemen": "Yemen Arab Republic", "Qajar Iran": "Iran",
    "Second Syrian Republic": "Syria", "Republic of the Congo (Léopoldville)": "Democratic Republic of Congo",
    "Ethiopian Empire": "Ethiopia", "Empire of Brazil": "Brazil", "First Republic of South Korea": "South Korea",
    "Second Polish Republic": "Poland", "Kingdom of Serbia": "Serbia", "Grand Duchy of Baden": "Baden",
}
WINDOW = 2   # events that began in the shift year or up to this many years before


def year_of(s):
    if not s or not s[:1] in "+-0123456789":
        return None
    neg = s.startswith("-")
    y = int(s.lstrip("+-").split("-")[0])
    return -(y - 1) if neg else y


def main():
    rows = list(csv.DictReader(open(ROOT / "raw" / "owid_political_regime.csv", encoding="utf-8")))
    series = defaultdict(dict)
    code = {}
    for r in rows:
        series[r["entity"]][int(r["year"])] = CATS.index(r["regime_row_owid"])
        code[r["entity"]] = r["code"]
    # run-length form: [[year, category], ...] at each change
    runs = {}
    shifts = []
    for ent, s in series.items():
        ys = sorted(s)
        out, prev = [], None
        for y in ys:
            c = s[y]
            if c != prev:
                out.append([y, c])
                if prev is not None:
                    shifts.append({"entity": ent, "year": y, "from": prev, "to": c})
            prev = c
        runs[ent] = {"first": ys[0], "last": ys[-1], "runs": out}
    # events in the same country and years
    ev = json.loads((ROOT / "raw" / "wd_regime_events.json").read_text(encoding="utf-8"))
    by_code, by_name = {v: k for k, v in code.items() if v}, set(series)
    seen, events = set(), defaultdict(list)
    for b in ev:
        name = b.get("eLabel", "")
        if not name or name.startswith("Q") and name[1:].isdigit():
            continue   # no English label
        cl = b.get("cLabel")
        ent = by_code.get(b.get("iso", "")) or (cl if cl in by_name else STATE_OF.get(cl))
        y = year_of(b.get("start") or b.get("pit"))
        if not ent or y is None:
            continue
        key = (b["e"], ent)
        if key in seen:
            continue
        seen.add(key)
        events[ent].append({"id": b["e"].rsplit("/", 1)[1], "name": name, "kind": b["kind"], "year": y, "links": int(b["sl"])})
    for sh in shifts:
        near = [e for e in events.get(sh["entity"], []) if sh["year"] - WINDOW <= e["year"] <= sh["year"]]
        near.sort(key=lambda e: -e["links"])
        sh["same_years"] = near[:3]
    # CShapes units -> entities
    cs = json.loads((ROOT / "data" / "cshapes.json").read_text(encoding="utf-8"))
    units = {}
    for f in cs["features"]:
        n = f["n"]
        if n in units:
            continue
        cands = NAMES.get(n) or [x for x in (n, n.split(" (")[0]) if x in series][:1]
        cands = [c for c in cands if c in series]
        if cands:
            units[n] = cands
    # a point per entity for its marks: the representative point of the latest CShapes unit joined to it
    from shapely.geometry import shape
    for f in sorted(cs["features"], key=lambda f: f["e"]):
        for ent in units.get(f["n"], []):
            pt = shape(f["g"]).representative_point()
            runs[ent]["at"] = [round(pt.x, 2), round(pt.y, 2)]
    drawn = {e for c in units.values() for e in c}
    with_events = sum(1 for s in shifts if s["same_years"])
    doc = {"categories": CATS, "entities": runs, "units": units, "shifts": shifts, "window": WINDOW,
           "source": "Our World in Data, Political regime (V-Dem Regimes of the World), https://ourworldindata.org/grapher/political-regime, CC BY 4.0",
           "events_source": "Wikidata (CC0): coups d'état (Q45382), revolutions (Q10931) and civil wars (Q8465) and their subclasses, by country (P17)"}
    (ROOT / "data" / "regimes.json").write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(len(runs), "entities;", len(units), "CShapes units joined;", len(set(series) - drawn), "entities not drawn;",
          len(shifts), "shifts;", with_events, "with a coup, revolution or civil war in the same years;",
          sum(len(v) for v in events.values()), "events matched to a country")
    print("not drawn:", sorted(set(series) - drawn))


if __name__ == "__main__":
    main()
