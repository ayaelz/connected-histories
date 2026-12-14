"""Fetch UNESCO World Heritage properties from Wikidata (P757 = World Heritage Site ID).
Run: python scripts/fetch_wikidata.py  -> raw/wd_*.csv"""
import subprocess, sys, pathlib
Q = {
 "base": """SELECT ?item ?itemLabel ?whsid ?lat ?lon WHERE { ?item wdt:P757 ?whsid . FILTER(REGEX(?whsid,"^[0-9]+(bis|ter|rev)?$"))
   OPTIONAL { ?item p:P625/psv:P625 [ wikibase:geoLatitude ?lat ; wikibase:geoLongitude ?lon ] . }
   SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }""",
 "country": """SELECT ?item ?countryLabel WHERE { ?item wdt:P757 ?w . FILTER(REGEX(?w,"^[0-9]+(bis|ter|rev)?$")) ?item wdt:P17 ?country . FILTER NOT EXISTS { ?country wdt:P576 ?dissolved . }
   SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }""",
 "country_all": """SELECT ?item ?countryLabel ?dissolved WHERE { ?item wdt:P757 ?w . FILTER(REGEX(?w,"^[0-9]+(bis|ter|rev)?$")) ?item wdt:P17 ?country .
   OPTIONAL { ?country wdt:P576 ?dissolved . }
   SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }""",
 "ich": """SELECT ?item ?itemLabel ?ichid ?listLabel ?inscribed ?article WHERE { ?item wdt:P10221 ?ichid .
   OPTIONAL { ?item p:P3259 ?st . ?st ps:P3259 ?list . FILTER(?list IN (wd:Q110319947, wd:Q110319951, wd:Q110319943))
              OPTIONAL { ?st pq:P580 ?inscribed . } }
   OPTIONAL { ?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> . }
   SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }""",
 "ich_country": """SELECT ?item ?prop ?countryLabel ?iso WHERE { ?item wdt:P10221 ?x .
   { ?item wdt:P17 ?country . BIND("P17" AS ?prop) } UNION { ?item wdt:P495 ?country . BIND("P495" AS ?prop) }
   UNION { ?item wdt:P276 ?loc . ?loc wdt:P17 ?country . BIND("P276" AS ?prop) }
   ?country wdt:P31 wd:Q6256 . OPTIONAL { ?country wdt:P299 ?iso . }
   SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }""",
 "inception": """SELECT ?item ?inception WHERE { ?item wdt:P757 ?w . FILTER(REGEX(?w,"^[0-9]+(bis|ter|rev)?$")) ?item wdt:P571 ?inception . }""",
 "inscribed": """SELECT ?item ?inscribed WHERE { ?item wdt:P757 ?w . FILTER(REGEX(?w,"^[0-9]+(bis|ter|rev)?$")) ?item p:P1435 ?st . ?st ps:P1435 wd:Q9259 ; pq:P580 ?inscribed . }""",
 "criteria": """SELECT ?item ?critLabel WHERE { ?item wdt:P757 ?w . FILTER(REGEX(?w,"^[0-9]+(bis|ter|rev)?$")) ?item wdt:P2614 ?crit .
   SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }""",
 "article": """SELECT ?item ?article WHERE { ?item wdt:P757 ?w . FILTER(REGEX(?w,"^[0-9]+(bis|ter|rev)?$")) ?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> . }""",
 "country_coords": """SELECT ?c ?cLabel ?iso ?iso3 ?iso2 ?lat ?lon ?capLabel ?clat ?clon (GROUP_CONCAT(DISTINCT ?alt; SEPARATOR="|") AS ?aliases) WHERE {
   ?c wdt:P31 wd:Q3624078 ; wdt:P299 ?iso . FILTER NOT EXISTS { ?c wdt:P576 ?end . }
   OPTIONAL { ?c wdt:P298 ?iso3 . } OPTIONAL { ?c wdt:P297 ?iso2 . }
   OPTIONAL { ?c p:P625/psv:P625 [ wikibase:geoLatitude ?lat ; wikibase:geoLongitude ?lon ] . }
   OPTIONAL { ?c wdt:P36 ?cap . ?cap p:P625/psv:P625 [ wikibase:geoLatitude ?clat ; wikibase:geoLongitude ?clon ] . }
   OPTIONAL { ?c skos:altLabel ?alt . FILTER(LANG(?alt) = "en") }
   SERVICE wikibase:label { bd:serviceParam wikibase:language "en". ?c rdfs:label ?cLabel . ?cap rdfs:label ?capLabel . } }
   GROUP BY ?c ?cLabel ?iso ?iso3 ?iso2 ?lat ?lon ?capLabel ?clat ?clon""",
}
out = pathlib.Path(__file__).resolve().parent.parent / "raw"; out.mkdir(exist_ok=True)
for name in (sys.argv[1:] or Q):
    r = subprocess.run(["curl","-s","-m","180","-G","https://query.wikidata.org/sparql","--data-urlencode",f"query={Q[name]}",
        "-H","Accept: text/csv","-H","User-Agent: connected-histories/0.1 (portfolio project)","-o",str(out/f"wd_{name}.csv"),"-w","%{http_code}"],capture_output=True,text=True)
    print(name, r.stdout, sum(1 for _ in open(out/f"wd_{name}.csv")))
