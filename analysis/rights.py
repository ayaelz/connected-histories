"""Disputed territories, genocides and UN human rights scrutiny. -> data/rights.json

- Disputed and breakaway areas: Natural Earth 1:50m "admin 0 breakaway disputed areas" (public domain,
  raw/ne_disputed/ne_50m_disputed.geojson), with Natural Earth's own note on who administers and who claims each.
  Natural Earth gives no dates; the year each dispute or control began comes from the English Wikipedia articles
  listed in DISPUTES (read 7 December 2026), with the wording that gives the year.
- Genocides: Wikidata items that are an instance of genocide (Q41397) or of a subclass of it, with at least 8 Wikipedia
  editions (raw/wd_genocides_raw.json, scripts/fetch_rights.py). The classification is Wikidata's; recognition of
  several of these events as genocide is disputed, and the viewer says so.
- UN human rights scrutiny: country-specific mandates of the UN Commission on Human Rights and Human Rights Council
  (special rapporteurs, independent experts, special representatives, working groups) and UN commissions of inquiry
  and fact-finding missions, from the UN Office at Geneva Library research guides (read 7 December 2026):
  libraryresources.unog.ch/specialhumanrights/countries and libraryresources.unog.ch/factfinding/chronolist.
  The country guide was last updated around 2020. The current country mandates come from the English Wikipedia
  article "United Nations Special Rapporteur" (table "Country Mandates", read 10 December 2026); mandates the guide
  lists as ongoing that are missing from that table are corrected with a named source (CORRECTIONS).
  A mandate counts from the year it was established to its last year, or to today where it is current.
  An investigation (commission of inquiry, fact-finding mission, group of experts, mechanism) counts as one span from
  the first to the last year the chronolist lists it; EXTEND carries a span past the chronolist where a named source
  says the body went on reporting or was extended.
"""
import json
import math
from collections import defaultdict
from pathlib import Path

from shapely.geometry import mapping, shape

ROOT = Path(__file__).resolve().parents[1]
WP = "https://en.wikipedia.org/wiki/"

# Natural Earth BRK_NAME -> (start year, end year or None, source article, the wording that gives the year)
DISPUTES = {
    "Arunachal Pradesh": (1947, None, "Sino-Indian_border_dispute", "the dispute \"became contentious after India gained its independence\" (1947)"),
    "Tirpani Valleys": (1947, None, "Sino-Indian_border_dispute", "part of the Sino-Indian border dispute, contentious from 1947"),
    "Bara Hotii Valleys": (1947, None, "Sino-Indian_border_dispute", "part of the Sino-Indian border dispute, contentious from 1947"),
    "Samdu Valleys": (1947, None, "Sino-Indian_border_dispute", "part of the Sino-Indian border dispute, contentious from 1947"),
    "Demchok": (1947, None, "Sino-Indian_border_dispute", "part of the Sino-Indian border dispute, contentious from 1947"),
    "Aksai Chin": (1962, None, "Sino-Indian_border_dispute", "China has \"effectively controlled\" the area \"after the 1962 war\""),
    "Shaksam Valley": (1962, None, "Sino-Indian_border_dispute", "part of the area China has controlled since the 1962 war"),
    "Jammu and Kashmir": (1947, None, "Kashmir_conflict", "\"The conflict started after the partition of India in 1947.\""),
    "Gilgit-Baltistan": (1947, None, "Kashmir_conflict", "Pakistan's Political Agent \"took over the administration of Gilgit\" in November 1947"),
    "Siachen Glacier": (1984, None, "List_of_territorial_disputes", "India has controlled it since 1984, after Operation Meghdoot"),
    "Junagadh and Manavadar": (1947, None, "Junagadh_State", "acceded to Pakistan on 15 August 1947; annexed by India in 1948; \"Pakistan claims sovereignty ... to this day\""),
    "Abyei": (2011, None, "Abyei", "after the 2011 independence of South Sudan, \"Both countries continue to claim Abyei\""),
    "Lawa Headwaters": (1891, None, "France–Suriname_border", "after the 1891 ruling, which of the Lawa's tributaries forms the border remains partially unresolved"),
    "Courantyne Headwaters": (1871, None, "List_of_territorial_disputes", "the New River's discovery in 1871 raised the boundary question"),
    "Golan Heights": (1967, None, "List_of_territorial_disputes", "captured by Israel in 1967 and annexed by Israel in 1981"),
    "Ilemi Triangle": (1914, None, "Ilemi_Triangle", "\"The dispute arose from the 1914 treaty\""),
    "W. Sahara": (1976, None, "List_of_territorial_disputes", "Spain relinquished administration in 1976"),
    "N. Cyprus": (1983, None, "List_of_states_with_limited_recognition", "\"Northern Cyprus declared its independence in 1983\""),
    "Kuril Is.": (1945, None, "Kuril_Islands_dispute", "the Soviet Union took the southern Kurils in August and September 1945"),
    "Somaliland": (1991, None, "List_of_states_with_limited_recognition", "\"Somaliland declared its independence in 1991\""),
    "Abkhazia": (1999, None, "List_of_states_with_limited_recognition", "\"Abkhazia declared its independence in 1999\""),
    "Transnistria": (1991, None, "List_of_states_with_limited_recognition", "\"Transnistria ... declared its independence in 1991\""),
    "South Ossetia": (1992, None, "List_of_states_with_limited_recognition", "\"South Ossetia declared its independence in 1992\""),
    "Artsakh": (1991, 2023.75, "Republic_of_Artsakh", "proclaimed 2 September 1991; capitulated on 28 September 2023 and dissolved"),
    "Crimea": (2014, None, "List_of_territorial_disputes", "Russia annexed it in 2014"),
    "Donetsk People's Republic": (2014.27, None, "Donetsk_People%27s_Republic", "proclaimed on 7 April 2014; annexation announced by Russia on 30 September 2022"),
    "Luhansk People's Republic": (2014.32, None, "Luhansk_People%27s_Republic", "proclaimed on 27 April 2014; annexation announced by Russia on 30 September 2022"),
    "North Borneo": (1962, None, "North_Borneo_dispute", "the Philippine government claimed the territory on 12 September 1962"),
}

UNOG_C = "https://libraryresources.unog.ch/specialhumanrights/countries"
UNOG_F = "https://libraryresources.unog.ch/factfinding/chronolist"
NOW = 2026
# (CShapes name, country as the guide gives it, start, end (None = ongoing in the guide), mandate)
MANDATES = [
    ("Afghanistan", "Afghanistan", 1984, 2003, "Special Rapporteur"), ("Afghanistan", "Afghanistan", 2003, 2005, "Independent Expert"),
    ("Belarus (Byelorussia)", "Belarus", 2004, 2007, "Special Rapporteur"), ("Belarus (Byelorussia)", "Belarus", 2012, None, "Special Rapporteur"),
    ("Bolivia", "Bolivia", 1981, 1984, "Special Envoy"),
    ("Burundi", "Burundi", 1995, 2004, "Special Rapporteur"), ("Burundi", "Burundi", 2004, 2011, "Independent Expert"),
    ("Cambodia (Kampuchea)", "Cambodia", 1993, None, "Special Representative / Special Rapporteur"),
    ("Central African Republic", "Central African Republic", 2013, None, "Independent Expert"),
    ("Chad", "Chad", 1997, 1998, "Independent Expert"),
    ("Chile", "Chile", 1975, 1979, "Working Group"), ("Chile", "Chile", 1979, 1990, "Special Rapporteur"),
    ("Cote D'Ivoire", "Côte d'Ivoire", 2011, 2017, "Independent Expert"),
    ("Cuba", "Cuba", 1991, 1998, "Special Representative / Special Rapporteur"),
    ("Korea, People's Republic of", "Democratic People's Republic of Korea", 2004, None, "Special Rapporteur"),
    ("Congo, Democratic Republic of (Zaire)", "Zaire / Democratic Republic of the Congo", 1994, 2004, "Special Rapporteur"),
    ("Congo, Democratic Republic of (Zaire)", "Democratic Republic of the Congo", 2004, 2008, "Independent Expert"),
    ("El Salvador", "El Salvador", 1981, 1992, "Special Representative"), ("El Salvador", "El Salvador", 1992, 1995, "Independent Expert"),
    ("Equatorial Guinea", "Equatorial Guinea", 1980, 1993, "Expert"), ("Equatorial Guinea", "Equatorial Guinea", 1993, 1999, "Special Rapporteur"),
    ("Equatorial Guinea", "Equatorial Guinea", 1999, 2002, "Special Representative"),
    ("Eritrea", "Eritrea", 2012, None, "Special Rapporteur"),
    ("Guatemala", "Guatemala", 1982, 1986, "Special Rapporteur"), ("Guatemala", "Guatemala", 1986, 1987, "Special Representative"),
    ("Guatemala", "Guatemala", 1987, 1997, "Independent Expert"),
    ("Haiti", "Haiti", 1986, 1987, "Special Representative"), ("Haiti", "Haiti", 1987, 1992, "Expert / Independent Expert"),
    ("Haiti", "Haiti", 1992, 1995, "Special Rapporteur"), ("Haiti", "Haiti", 1995, 2017, "Independent Expert"),
    ("Iran (Persia)", "Iran", 1984, 2002, "Special Representative"), ("Iran (Persia)", "Iran", 2011, None, "Special Rapporteur"),
    ("Iraq", "Iraq", 1991, 2004, "Special Rapporteur"), ("Kuwait", "occupied Kuwait", 1991, 1992, "Special Rapporteur"),
    ("Liberia", "Liberia", 2003, 2008, "Independent Expert"), ("Mali", "Mali", 2013, None, "Independent Expert"),
    ("Mauritania", "Mauritania", 1981, 1987, "Expert"), ("Myanmar (Burma)", "Myanmar", 1992, None, "Special Rapporteur"),
    ("Nigeria", "Nigeria", 1997, 1999, "Special Rapporteur"),
    ("Palestinian territories", "Palestinian territories occupied since 1967", 1993, None, "Special Rapporteur"),
    ("Papua New Guinea", "Papua New Guinea (Bougainville)", 1994, 1995, "Special Representative"),
    ("Poland", "Poland", 1982, 1984, "Special Representative"), ("Rumania", "Romania", 1989, 1992, "Special Rapporteur"),
    ("Rwanda", "Rwanda", 1994, 1997, "Special Rapporteur"), ("Rwanda", "Rwanda", 1997, 2001, "Special Representative"),
    ("Somalia", "Somalia", 1993, None, "Independent Expert"),
    ("South Africa", "Southern Africa (apartheid)", 1967, 1995, "Ad hoc Working Group of Experts"),
    ("Sudan", "Sudan", 1993, 2004, "Special Rapporteur"), ("Sudan", "Sudan", 2005, 2009, "Special Rapporteur"),
    ("Sudan", "Sudan", 2009, 2020, "Independent Expert"), ("Sudan", "Sudan", 2021, None, "Designated Expert of the High Commissioner"),
    ("Yugoslavia", "former Yugoslavia", 1992, 2001, "Special Rapporteur"), ("Bosnia-Herzegovina", "former Yugoslavia", 1992, 2001, "Special Rapporteur"),
    ("Yugoslavia", "Bosnia and Herzegovina and the Federal Republic of Yugoslavia", 2001, 2003, "Special Representative"),
    ("Bosnia-Herzegovina", "Bosnia and Herzegovina and the Federal Republic of Yugoslavia", 2001, 2003, "Special Representative"),
]
SR = "https://en.wikipedia.org/wiki/United_Nations_Special_Rapporteur"
# current country mandates missing from the UNOG guide: (CShapes name, label, start, end, mandate, source)
CURRENT = [
    ("Afghanistan", "Afghanistan", 2021, None, "Special Rapporteur", SR),
    ("Burundi", "Burundi", 2021, None, "Special Rapporteur", SR),
    ("Russia (Soviet Union)", "the Russian Federation", 2022, None, "Special Rapporteur", SR),
    ("Syria", "the Syrian Arab Republic", 2011, None, "Special Rapporteur", SR),
]
# guide entries corrected against a later source: CShapes name, start -> (source, wording)
CORRECTIONS = {
    ("Cote D'Ivoire", 2011): ("https://digitallibrary.un.org/record/1302312", "HRC President's statement PRST 35/1 (23 June 2017) notes \"the expiry of the mandate of the Independent Expert\" in June 2017"),
    ("Sudan", 2021): ("https://www.hrw.org/news/2026/08/21/sudan-extend-the-fact-finding-missions-mandate-and-ensure-adequate-resources-for", "OHCHR reporting \"is ongoing with the assistance of the High Commissioner's designated Expert\" (August 2026)"),
}
# investigation name (lower case) -> (last year, ongoing, source, wording)
EXTEND = {
    "independent international commission of inquiry on syria": (2025, False, "https://en.wikipedia.org/wiki/Independent_International_Commission_of_Inquiry_on_the_Syrian_Arab_Republic", "\"produced more than 30 reports between 2011 and 2025\""),
    "un commission on human rights in south sudan": (2024, False, "https://en.wikipedia.org/wiki/Commission_on_Human_Rights_in_South_Sudan", "mandate renewed yearly; a March 2024 report is its latest dated output on the page"),
    "independent international commission of inquiry on the occupied palestinian territory and israel": (None, True, "https://en.wikipedia.org/wiki/United_Nations_Human_Rights_Council", "\"the inquiry is open ended\""),
    "independent international fact-finding mission on iran": (2026, False, "https://en.wikipedia.org/wiki/United_Nations_Human_Rights_Council", "the Council voted in 2026 for \"extending the mandate of the investigative mission for the country\""),
    "independent international fact-finding mission for sudan": (2025, False, "https://sudantribune.com/article/303350", "in July 2025 Sudan asked to end the mission \"established by the U.N. Human Rights Council in October 2023\""),
}
# (year, CShapes name(s), name as the guide lists it)
INVESTIGATIONS = [
    (2024, ["Belarus (Byelorussia)"], "Group of Independent Experts on Belarus"),
    (2022, ["China"], "OHCHR assessment of human rights concerns in the Xinjiang Uyghur Autonomous Region"),
    (2023, ["Sudan"], "Independent International Fact-Finding Mission for Sudan"),
    (2022, ["Iran (Persia)"], "Independent International Fact-Finding Mission on Iran"),
    (2022, ["Nicaragua"], "Group of Human Rights Experts on Nicaragua"),
    (2022, ["Libya"], "Independent Fact-finding Mission on Libya"),
    (2022, ["Belarus (Byelorussia)"], "OHCHR examination of the human rights situation in Belarus"),
    (2022, ["Ukraine"], "Independent International Commission of Inquiry on Ukraine"),
    (2022, ["Ethiopia"], "International Commission of Human Rights Experts on Ethiopia"),
    (2022, ["Venezuela"], "Independent International Fact-Finding Mission on Venezuela"),
    (2021, ["Libya"], "Independent Fact-finding Mission on Libya"),
    (2021, ["Venezuela"], "Independent International Fact-Finding Mission on Venezuela"),
    (2021, ["Sri Lanka (Ceylon)"], "OHCHR Sri Lanka accountability project"),
    (2021, ["Palestinian territories", "Israel"], "Independent International Commission of Inquiry on the Occupied Palestinian Territory and Israel"),
    (2021, ["Belarus (Byelorussia)"], "OHCHR examination of the human rights situation in Belarus"),
    (2020, ["Venezuela"], "Independent International Fact-Finding Mission on Venezuela"),
    (2020, ["Libya"], "Independent Fact-Finding Mission on Libya"),
    (2019, ["Venezuela"], "Independent International Fact-Finding Mission on Venezuela"),
    (2018, ["Myanmar (Burma)"], "Independent Investigative Mechanism for Myanmar"),
    (2018, ["Congo, Democratic Republic of (Zaire)"], "International Team of Experts on the Kasai region"),
    (2018, ["Palestinian territories"], "UN Commission of Inquiry on the 2018 protests in the Occupied Palestinian Territory"),
    (2018, ["Mali"], "International Commission of Inquiry for Mali"),
    (2017, ["Yemen (Arab Republic of Yemen)"], "Group of Eminent Experts on Yemen"),
    (2017, ["Congo, Democratic Republic of (Zaire)"], "Team of international experts on Kasai"),
    (2017, ["Myanmar (Burma)"], "Independent International Fact-Finding Mission on Myanmar"),
    (2017, ["Myanmar (Burma)"], "OHCHR mission to Bangladesh (interviews with Rohingya from Rakhine State)"),
    (2016, ["Syria"], "International, Impartial and Independent Mechanism on Syria"),
    (2016, ["Burundi"], "Commission of Inquiry on human rights in Burundi"),
    (2016, ["South Sudan"], "UN Commission on Human Rights in South Sudan"),
    (2015, ["Burundi"], "UN Independent Investigation on Burundi"),
    (2015, ["South Sudan"], "OHCHR Assessment mission for South Sudan"),
    (2015, ["Cameroon", "Chad", "Niger", "Nigeria"], "OHCHR Fact-finding mission on Boko Haram"),
    (2015, ["Libya"], "OHCHR Investigation mission to Libya"),
    (2015, ["Syria"], "Independent International Commission of Inquiry on Syria"),
    (2014, ["Korea, People's Republic of"], "OHCHR Democratic People's Republic of Korea accountability project"),
    (2014, ["Iraq"], "OHCHR Fact-finding mission to Iraq"),
    (2014, ["Palestinian territories"], "UN Independent Commission of Inquiry on the 2014 Gaza Conflict"),
    (2014, ["Eritrea"], "Commission of Inquiry on Eritrea"),
    (2014, ["Sri Lanka (Ceylon)"], "OHCHR investigation on Sri Lanka"),
    (2014, ["Syria"], "Independent International Commission of Inquiry on Syria"),
    (2013, ["Central African Republic"], "International Commission of Inquiry on the Central African Republic"),
    (2013, ["Syria"], "Independent International Commission of Inquiry on Syria"),
    (2013, ["Mali"], "OHCHR Fact-finding mission on Mali"),
    (2013, ["Central African Republic"], "OHCHR Fact-finding mission to the Central African Republic"),
    (2013, ["Korea, People's Republic of"], "Commission of Inquiry on Human Rights in the Democratic People's Republic of Korea"),
    (2012, ["Syria"], "Independent International Commission of Inquiry on Syria"),
    (2012, ["Palestinian territories"], "Independent International Fact-Finding Mission on Israeli settlements"),
    (2011, ["Syria"], "Independent International Commission of Inquiry on Syria"),
    (2011, ["Libya"], "International Commission of Inquiry on Libya"),
    (2011, ["Cote D'Ivoire"], "International Independent Commission of Inquiry on Côte d'Ivoire"),
    (2011, ["Syria"], "OHCHR Fact-finding mission to the Syrian Arab Republic"),
    (2010, ["Israel", "Palestinian territories"], "Committee of independent experts on Israeli and Palestinian domestic proceedings"),
    (2010, ["Israel"], "International fact-finding mission on the Israeli attack on the Gaza flotilla"),
    (2010, ["Sri Lanka (Ceylon)"], "Secretary-General's Panel of Experts on accountability in Sri Lanka"),
    (2009, ["Honduras"], "OHCHR Mission on Honduras"),
    (2009, ["Palestinian territories"], "UN Fact-finding mission on the Gaza conflict"),
    (2009, ["Guinea"], "International Commission of Inquiry on Guinea"),
    (2009, ["Nepal"], "Nepal conflict mapping"),
    (2008, ["Congo, Democratic Republic of (Zaire)"], "Mapping exercise on the Democratic Republic of the Congo (1993-2003)"),
    (2008, ["Kenya"], "OHCHR Fact-finding mission to Kenya"),
    (2006, ["Sudan"], "High-level Mission on Darfur"),
    (2006, ["Palestinian territories"], "High-level fact-finding mission to Beit Hanoun, Gaza"),
    (2006, ["Morocco"], "OHCHR mission to Western Sahara and the Tindouf refugee camps"),
    (2006, ["Lebanon"], "Commission of Inquiry on Lebanon"),
    (2006, ["East Timor"], "Independent Special Commission of Inquiry for Timor-Leste"),
    (2006, ["Afghanistan"], "Afghanistan conflict mapping"),
    (2005, ["Togo"], "OHCHR fact-finding mission to Togo"),
    (2005, ["Uzbekistan"], "OHCHR mission to Kyrgyzstan (Andijan events, Uzbekistan)"),
    (2004, ["Cote D'Ivoire"], "International Commission of Inquiry on Côte d'Ivoire"),
    (2004, ["Sudan"], "OHCHR Fact-finding mission to Darfur"),
    (2004, ["Sudan"], "International Commission of Inquiry on Darfur"),
    (2004, ["Cote D'Ivoire"], "Commission of Inquiry on the 25 March 2004 march in Abidjan"),
    (2002, ["Cote D'Ivoire"], "OHCHR Fact-finding mission to Côte d'Ivoire"),
    (2002, ["Colombia"], "OHCHR inquiry into an alleged massacre in the Chocó region"),
    (2000, ["Cote D'Ivoire"], "Commission d'enquête internationale pour la Côte d'Ivoire"),
    (2000, ["Palestinian territories"], "Commission of inquiry on the Israeli-occupied Palestinian territories"),
    (2000, ["Togo"], "Commission of Inquiry for Togo"),
    (1999, ["East Timor", "Indonesia"], "International Commission of Inquiry on East Timor"),
    (1999, ["Afghanistan"], "OHCHR Investigative team for Afghanistan"),
    (1998, ["Cambodia (Kampuchea)"], "Group of experts for Cambodia"),
    (1998, ["Afghanistan"], "OHCHR Exploratory mission to Afghanistan"),
    (1997, ["Congo, Democratic Republic of (Zaire)"], "Investigative team on the Democratic Republic of the Congo"),
    (1997, ["Congo, Democratic Republic of (Zaire)"], "Joint investigative mission on Eastern Zaire"),
    (1997, ["Guatemala"], "UN Mission to Guatemala"),
    (1995, ["Burundi"], "International Commission of Inquiry for Burundi"),
    (1994, ["Rwanda"], "Commission of experts on Rwanda"),
    (1993, ["Burundi"], "Preparatory fact-finding mission to Burundi"),
    (1993, ["Georgia"], "Fact-finding mission on Abkhazia, Republic of Georgia"),
    (1993, ["Liberia"], "Panel of Inquiry on Liberia"),
    (1992, ["Yugoslavia", "Bosnia-Herzegovina"], "Commission of experts on the former Yugoslavia"),
    (1988, ["Cuba"], "Mission to Cuba"),
    (1979, ["Israel"], "Security Council Commission on Israeli settlements in occupied Arab territories"),
    (1975, ["Chile"], "Ad Hoc Working Group on Chile"),
    (1973, ["Mozambique"], "Commission of inquiry on the Mozambique massacres"),
    (1963, ["Vietnam, Republic of"], "UN Fact-finding mission to South Viet-Nam"),
]
NOT_EVENTS = {"extermination camp", "Final Solution"}  # a kind of place and a duplicate name of the Holocaust


def year_of(s):
    if not s or s.startswith("http"):
        return None
    neg = s.startswith("-")
    y = int(s.lstrip("+-").split("-")[0])
    return -(y - 1) if neg else y


def point(xy):
    if not xy or not xy.startswith("Point("):
        return None
    lon, lat = xy[6:-1].split()
    return [round(float(lon), 3), round(float(lat), 3)]


def main():
    # disputed areas
    ne = json.loads((ROOT / "raw" / "ne_disputed" / "ne_50m_disputed.geojson").read_text(encoding="utf-8"))
    disputes = []
    for f in ne["features"]:
        p = f["properties"]
        name = p["BRK_NAME"]
        start, end, art, basis = DISPUTES[name]
        g = shape(f["geometry"]).simplify(0.01, preserve_topology=True)
        disputes.append({"name": name, "note": p.get("NOTE_BRK") or "", "start": start, "end": end,
                         "basis": basis, "source": WP + art, "g": mapping(g)})
    # genocides
    raw = json.loads((ROOT / "raw" / "wd_genocides_raw.json").read_text(encoding="utf-8"))
    by = defaultdict(list)
    for b in raw:
        by[b["g"]["value"]].append(b)
    genocides = []
    for uri, rows in by.items():
        b0 = rows[0]
        name = b0["gLabel"]["value"]
        if name in NOT_EVENTS or name.startswith("Q"):
            continue
        ys = [year_of(r.get(k, {}).get("value")) for r in rows for k in ("start", "pit")]
        ye = [year_of(r.get(k, {}).get("value")) for r in rows for k in ("end", "pit")]
        ys = [y for y in ys if y is not None]; ye = [y for y in ye if y is not None and y <= NOW]
        if not ys:
            continue
        at = next((point(r["xy"]["value"]) for r in rows if "xy" in r), None) \
            or next((point(r["locxy"]["value"]) for r in rows if "locxy" in r), None) \
            or next((point(r["ctyxy"]["value"]) for r in rows if "ctyxy" in r), None)
        if not at:
            continue
        basis = "own coordinates" if any("xy" in r for r in rows) else "location" if any("locxy" in r for r in rows) else "country"
        start = min(ys)
        has_end = any("end" in r for r in rows)
        has_pit = any("pit" in r and (year_of(r["pit"]["value"]) or 0) <= NOW for r in rows)
        # a start with no end or point in time is an event Wikidata records as still going on
        future = any((year_of(r[k]["value"]) or 0) > NOW for r in rows for k in ("end", "pit") if k in r)
        ongoing = (not has_end and not has_pit) or future  # an end year after today also marks it as going on
        end = NOW if ongoing else max([y for y in ye if y >= start] or [start])
        genocides.append({"id": uri.rsplit("/", 1)[1], "name": name, "start": start, "end": end, "at": at, "at_basis": basis,
                          "links": int(b0["sl"]["value"]), "wikipedia": b0.get("article", {}).get("value"), "ongoing": ongoing})
    genocides.sort(key=lambda g: (g["start"], -g["links"]))
    # UN scrutiny
    mandates = []
    for c, lab, s, e, m in MANDATES:
        src, basis = CORRECTIONS.get((c, s), (UNOG_C, ""))
        mandates.append({"country": c, "label": lab, "start": s, "end": e if e is not None else NOW, "ongoing": e is None,
                         "mandate": m, "source": src, "basis": basis})
    for c, lab, s, e, m, src in CURRENT:
        mandates.append({"country": c, "label": lab, "start": s, "end": e if e is not None else NOW, "ongoing": e is None,
                         "mandate": m, "source": src, "basis": "listed among current country mandates"})
    mandates.sort(key=lambda m: (m["label"], m["start"]))
    spans = {}
    for y, cs, n in INVESTIGATIONS:
        k = n.lower()
        sp = spans.setdefault(k, {"name": n, "countries": [], "years": [], "source": UNOG_F})
        sp["years"].append(y)
        sp["countries"] += [c for c in cs if c not in sp["countries"]]
    inv = []
    for k, sp in spans.items():
        first, last = min(sp["years"]), max(sp["years"])
        ongoing, src, basis = False, sp["source"], ""
        if "xinjiang" in k:
            src, basis = "https://digitallibrary.un.org/record/3985699", "published by OHCHR on 31 August 2022"
        if k in EXTEND:
            end, ongoing, src, basis = EXTEND[k]
            last = NOW if ongoing else max(last, end)
        inv.append({"start": first, "end": last, "ongoing": ongoing, "countries": sp["countries"], "name": sp["name"],
                    "source": src, "basis": basis})
    inv.sort(key=lambda i: (-i["start"], i["name"]))
    doc = {"disputes": disputes, "genocides": genocides, "un": {"mandates": mandates, "investigations": inv},
           "sources": {
               "disputes": "Natural Earth 1:50m breakaway and disputed areas (public domain); start years from the English Wikipedia articles named per area, read 7 December 2026",
               "genocides": "Wikidata (CC0): instances of genocide (Q41397) or a subclass, with at least 8 Wikipedia editions; the classification is Wikidata's and recognition of several is disputed",
               "un": "UN Office at Geneva Library research guides, read 7 December 2026: " + UNOG_C + " and " + UNOG_F
                     + "; current country mandates from " + SR + ", read 10 December 2026; corrections and extensions carry their own source"}}
    (ROOT / "data" / "rights.json").write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(len(disputes), "disputed areas;", len(genocides), "genocides;", len(mandates), "mandates;", len(inv), "investigations")


if __name__ == "__main__":
    main()
