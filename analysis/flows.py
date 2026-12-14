"""Flows for the map: colonial rule, the transatlantic slave trade, and international migration since 1990.

Run: python analysis/flows.py  ->  data/flows.json (map layer) and data/colonial_rule.json (for the claim checker)
Fetch the inputs first: python scripts/fetch_flows.py

Sources and what is taken from each, with no modeling:
  COLDAT, Colonial Dates Dataset (Becker 2019, Harvard Dataverse doi:10.7910/DVN/T9SDEW, CC0)   raw/coldat/COLDAT_dyads.tab
      Colonial rule over present-day countries by 8 European powers. Start and end are the "last-date" aggregates
      (the year by which all of COLDAT's sources agree rule had begun or ended); the mean aggregates are kept for hover.
  Trans-Atlantic Slave Trade Database (SlaveVoyages, tastdb-exp-2019)                         raw/slavevoyages/tastdb-exp-2019.csv
      Documented arrivals (SLAARRIV) per voyage, by the database's region of embarkation (MAJBYIMP) and of
      disembarkation (MJSELIMP), summed by decade of arrival (YEARAM). Voyages with no documented arrival count are
      left out of the sums and counted in "coverage". Region names come from the database codebook.
  International Migrant Stock 2024 (UN DESA, CC BY 3.0 IGO)                                    raw/undesa/undesa_pd_2024_ims_stock_by_sex_destination_and_origin.xlsx
      People living outside their country of birth, both sexes, by country of origin and destination, 1990–2024.
      The largest corridors between countries in each year are kept.
Coordinates
  Countries and capitals: Wikidata (raw/wd_country_coords.csv, query "country_coords" in scripts/fetch_wikidata.py).
  Slave-trade regions: analysis/slave_trade_regions.csv, one point per region, from the region's Wikidata item or,
  where that item has no coordinates or the region is a coast or a broad area, the most-used named port in the voyage
  records; the table states which, for every region.
"""
import json, pathlib
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, DATA = ROOT / "raw", ROOT / "data"
TOP_CORRIDORS = 30

# ---------------- coordinates of present-day countries ----------------
wd = pd.read_csv(RAW / "wd_country_coords.csv", keep_default_na=False, na_values=[""])
wd["iso"] = wd.iso.astype(str).str.zfill(3)
wd = wd.drop_duplicates("iso")  # several capitals for a few countries; the first is enough for a point
by_name = {}
for _, r in wd.iterrows():
    for n in [r.cLabel] + (str(r.aliases).split("|") if isinstance(r.aliases, str) else []):
        by_name.setdefault(n.casefold(), r.iso)
country = wd.set_index("iso")

# ---------------- colonial rule (COLDAT) ----------------
# COLDAT spells some names differently from Wikidata; each is matched by hand to the ISO 3166 numeric code
COLDAT_NAMES = {"Congo - Brazzaville": "178", "Congo - Kinshasa": "180", "Côte d’Ivoire": "384",
                "Micronesia (Federated States of)": "583", "Myanmar (Burma)": "104", "St. Vincent & Grenadines": "670",
                "São Tomé & Príncipe": "678"}
RULER_HOME = {"belgium": ("Belgium", "056"), "britain": ("Britain", "826"), "france": ("France", "250"),
              "germany": ("Germany", "276"), "italy": ("Italy", "380"), "netherlands": ("Netherlands", "528"),
              "portugal": ("Portugal", "620"), "spain": ("Spain", "724")}
dy = pd.read_csv(RAW / "coldat" / "COLDAT_dyads.tab", sep="\t")
dy = dy[dy.col == 1].copy()
dy["iso"] = dy.country.map(lambda n: COLDAT_NAMES.get(n) or by_name.get(n.casefold()))
unmatched = sorted(dy[dy.iso.isna()].country.unique())
assert not unmatched, f"COLDAT names with no Wikidata match: {unmatched}"
rulers = {k: {"name": name, "capital": country.loc[iso, "capLabel"], "lat": float(country.loc[iso, "clat"]),
              "lon": float(country.loc[iso, "clon"])} for k, (name, iso) in RULER_HOME.items()}
links, table = [], {}
for _, r in dy.iterrows():
    c = country.loc[r.iso]
    rec = {"country": c.cLabel, "iso": r.iso, "lat": float(c.lat), "lon": float(c.lon), "ruler": r.colonizer,
           "start": int(r.colstart_max), "end": int(r.colend_max),
           "start_mean": None if pd.isna(r.colstart_mean) else round(float(r.colstart_mean)),
           "end_mean": None if pd.isna(r.colend_mean) else round(float(r.colend_mean)), "coldat_name": r.country}
    links.append(rec)
    table.setdefault(c.cLabel.casefold(), []).append({k: rec[k] for k in ["country", "ruler", "start", "end", "start_mean", "end_mean"]})
colonial = {"source": "COLDAT (Becker 2019), Harvard Dataverse doi:10.7910/DVN/T9SDEW, CC0",
            "dates": "last-date aggregates; mean aggregates on hover", "rulers": rulers,
            "links": sorted(links, key=lambda x: (x["start"], x["country"]))}

# ---------------- transatlantic slave trade (SlaveVoyages) ----------------
REG = pd.read_csv(ROOT / "analysis" / "slave_trade_regions.csv")
regions = {int(r.code): {"name": r.region, "lat": float(r.lat), "lon": float(r.lon), "placed_by": r.placed_by,
                         "wikidata": r.qid} for _, r in REG.iterrows()}
sv = pd.read_csv(RAW / "slavevoyages" / "tastdb-exp-2019.csv", low_memory=False, encoding="latin-1",
                 usecols=["VOYAGEID", "YEARAM", "MAJBYIMP", "MJSELIMP", "SLAARRIV"])
documented = sv[sv.SLAARRIV.notna() & (sv.SLAARRIV > 0)].copy()
documented["decade"] = (documented.YEARAM // 10 * 10).astype(int)
placed = documented[documented.MAJBYIMP.isin(regions) & documented.MJSELIMP.isin(regions)]
f = placed.groupby(["decade", "MAJBYIMP", "MJSELIMP"]).agg(arrived=("SLAARRIV", "sum"), voyages=("VOYAGEID", "size")).reset_index()
slave = {
    "source": "Trans-Atlantic Slave Trade Database, SlaveVoyages (tastdb-exp-2019); region names from its codebook",
    "measure": "people recorded as arriving on documented voyages (SLAARRIV), by decade of arrival",
    "regions": {str(k): v for k, v in regions.items()},
    "flows": [{"decade": int(r.decade), "from": str(int(r.MAJBYIMP)), "to": str(int(r.MJSELIMP)),
               "arrived": int(r.arrived), "voyages": int(r.voyages)} for _, r in f.iterrows()],
    "coverage": {"voyages_in_database": int(len(sv)), "voyages_with_documented_arrivals": int(len(documented)),
                 "arrivals_documented": int(documented.SLAARRIV.sum()), "arrivals_drawn": int(placed.SLAARRIV.sum()),
                 "arrivals_region_unspecified": int(documented.SLAARRIV.sum() - placed.SLAARRIV.sum()),
                 "first_year": int(documented.YEARAM.min()), "last_year": int(documented.YEARAM.max())},
    # every documented arrival by decade, including those whose region the database leaves unspecified
    "decade_totals": {str(int(d)): int(v) for d, v in documented.groupby("decade").SLAARRIV.sum().items()},
}

# ---------------- international migrant stock (UN DESA) ----------------
xl = RAW / "undesa" / "undesa_pd_2024_ims_stock_by_sex_destination_and_origin.xlsx"
t = pd.read_excel(xl, sheet_name="Table 1", header=10)
years = [1990, 1995, 2000, 2005, 2010, 2015, 2020, 2024]
both = t.columns[7:15]  # the first eight year columns are both sexes combined
t = t.rename(columns={"Location code of destination": "dest", "Location code of origin": "orig",
                      "Region, development group, country or area of destination": "dest_name",
                      "Region, development group, country or area of origin": "orig_name"})
t["dest"] = t.dest.astype(str).str.zfill(3); t["orig"] = t.orig.astype(str).str.zfill(3)
# UN names carry "*" where a footnote applies (see the "Migrant notes" sheet); the marker is dropped from display names
t["dest_name"] = t.dest_name.astype(str).str.rstrip("*").str.strip(); t["orig_name"] = t.orig_name.astype(str).str.rstrip("*").str.strip()
countries_only = t[t.dest.isin(country.index) & t.orig.isin(country.index) & (t.dest != t.orig)]
corr = []
for y, col in zip(years, both):
    s = countries_only[["dest", "orig", "dest_name", "orig_name", col]].rename(columns={col: "stock"})
    s = s[pd.to_numeric(s.stock, errors="coerce") > 0].astype({"stock": float})
    for _, r in s.sort_values("stock", ascending=False).head(TOP_CORRIDORS).iterrows():
        corr.append({"year": y, "from": r.orig, "to": r.dest, "from_name": r.orig_name, "to_name": r.dest_name,
                     "stock": int(r.stock), "from_lat": float(country.loc[r.orig, "lat"]), "from_lon": float(country.loc[r.orig, "lon"]),
                     "to_lat": float(country.loc[r.dest, "lat"]), "to_lon": float(country.loc[r.dest, "lon"])})
world = t[(t.dest == "900") & (t.orig == "900")].iloc[0]
migration = {"source": "UN DESA Population Division, International Migrant Stock 2024 (CC BY 3.0 IGO)",
             "measure": "people living outside their country of birth, by country of origin and destination, mid-year",
             "years": years, "top_per_year": TOP_CORRIDORS, "corridors": corr,
             "world_total": {y: int(world[c]) for y, c in zip(years, both)},
             "note": "Corridors are between sovereign states with coordinates in Wikidata; territories and unknown origins are left out."}

(DATA / "flows.json").write_text(json.dumps({"colonial": colonial, "slave_trade": slave, "migration": migration},
                                            ensure_ascii=False, separators=(",", ":")))
(DATA / "colonial_rule.json").write_text(json.dumps({"source": colonial["source"], "countries": table}, ensure_ascii=False, indent=0))

print("colonial links:", len(links), "countries:", len(table))
print("slave trade:", json.dumps(slave["coverage"]), "flows:", len(slave["flows"]))
print("migration corridors:", len(corr), "years:", years)
