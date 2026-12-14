"""Religion by state, 1945 to 2010, from the World Religion Project national data (raw/wrp/WRP_national.csv).
-> data/religion.json: for each Gleditsch-Ward code (the CShapes key) and each five-year step, the religion families with
at least 1% of the population, largest first, and the share of the population with no religion.

Families: the WRP 'general' columns (all denominations together). Taoism, Confucianism and syncretic religions are grouped as
"Chinese and syncretic religions"; the rest keep their WRP name. WRP uses Correlates of War state codes, which match the
Gleditsch-Ward codes except where listed in COW_TO_GW. WRP covers independent states only, so colonies before independence
and the Palestinian territories have no data."""
import csv, json, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
FAMILIES = {
    "Christianity": ["chrstgenpct"], "Islam": ["islmgenpct"], "Hinduism": ["hindgenpct"], "Buddhism": ["budgenpct"],
    "Judaism": ["judgenpct"], "Sikhism": ["sikhgenpct"], "Shinto": ["shntgenpct"],
    "Chinese and syncretic religions": ["taogenpct", "confgenpct", "syncgenpct"], "Bahá'í": ["bahgenpct"],
    "Zoroastrianism": ["zorogenpct"], "Jainism": ["jaingenpct"], "Animist religions": ["anmgenpct"],
    "No religion": ["nonreligpct"], "Other": ["othrgenpct"],
}
COW_TO_GW = {255: 260, 679: 678, 345: 345}   # Germany; unified Yemen continues North Yemen's code in Gleditsch-Ward


def main():
    rows = list(csv.DictReader(open(ROOT / "raw" / "wrp" / "WRP_national.csv", encoding="utf-8")))
    by = {}
    for r in rows:
        gw = COW_TO_GW.get(int(r["state"]), int(r["state"]))
        shares = []
        for fam, cols in FAMILIES.items():
            v = sum(float(r[c] or 0) for c in cols)
            if v >= 0.01:
                shares.append([fam, round(v, 3)])
        shares.sort(key=lambda x: -x[1])
        by.setdefault(str(gw), {})[r["year"]] = shares
    doc = {"years": sorted({int(r["year"]) for r in rows}), "families": list(FAMILIES), "states": by,
           "source": "World Religion Project, national data v1.1 (Maoz and Henderson 2013), Correlates of War, https://correlatesofwar.org/data-sets/world-religion-data/"}
    (ROOT / "data" / "religion.json").write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(len(by), "states", doc["years"][0], "to", doc["years"][-1])


if __name__ == "__main__":
    main()
