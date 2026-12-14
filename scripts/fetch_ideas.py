"""Thinkers and who influenced whom, from Wikidata, for the ideas chapter and the explore lens.

A thinker = a person whose occupation is philosopher (Q4964182) and who has at least MIN_SITELINKS Wikipedia
editions, so the set is people with a record in many languages. Each is placed where they worked (P937) when
Wikidata records it, else where they were born (P19), and dated by birth and death (P569, P570).
Influence = "influenced by" (P737) between two such people. Ideas = the most widely documented religions,
ideologies and movements, and which thinkers Wikidata tags with them. Output: raw/wd_thinkers.csv,
raw/wd_influences.csv, raw/wd_ideas.csv, raw/wd_thinker_tags.csv, raw/wd_tag_under_idea.csv.
"""
from __future__ import annotations

import csv
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIN_SITELINKS = 10
UA = {"User-Agent": "connected-histories/0.1 (portfolio project; contact via GitHub)"}


def sparql(query: str, tries: int = 4) -> list[dict]:
    url = "https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(query)
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
                return json.load(r)["results"]["bindings"]
        except Exception as e:  # rate limits and gateway timeouts are common; wait and retry
            if i == tries - 1:
                raise
            time.sleep(10 * (i + 1))
    return []


def val(b: dict, k: str) -> str:
    return b[k]["value"] if k in b else ""


THINKERS = f"""
SELECT ?p ?pLabel ?born ?died ?links ?bp ?bpLabel ?bpCoord ?bpCountryLabel ?bpContinentLabel ?wp ?wpLabel ?wpCoord ?article WHERE {{
  ?p wdt:P106 wd:Q4964182 ; wdt:P31 wd:Q5 ; wikibase:sitelinks ?links .
  FILTER(?links >= {MIN_SITELINKS})
  OPTIONAL {{ ?p wdt:P569 ?born . }}
  OPTIONAL {{ ?p wdt:P570 ?died . }}
  OPTIONAL {{ ?p wdt:P19 ?bp . ?bp wdt:P625 ?bpCoord .
             OPTIONAL {{ ?bp wdt:P17 ?bpCountry . FILTER NOT EXISTS {{ ?bpCountry wdt:P576 ?gone . }}
                        OPTIONAL {{ ?bpCountry wdt:P30 ?bpContinent . }} }} }}
  OPTIONAL {{ ?p wdt:P937 ?wp . ?wp wdt:P625 ?wpCoord . }}
  OPTIONAL {{ ?article schema:about ?p ; schema:isPartOf <https://en.wikipedia.org/> . }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}"""

# Ideas: the most widely documented religions, ideologies, schools of thought and cultural, social, political and
# art movements (instance of one of IDEA_CLASSES, at least MIN_IDEA_SITELINKS Wikipedia editions). A thinker carries
# an idea when Wikidata tags them with it, or with a narrower item under it (subclass of, P279), as their movement
# (P135), political ideology (P1142) or religion (P140); analysis/ideas.py uses religion only for people who died
# before 1950.
IDEA_CLASSES = {"Q6957341": "major religious group", "Q9174": "religion", "Q13414953": "religious denomination", "Q12909644": "political ideology",
                "Q7257": "ideology", "Q2198855": "cultural movement", "Q2915955": "philosophical movement", "Q1387659": "school of thought",
                "Q12765852": "philosophical schools and traditions", "Q49773": "social movement", "Q2738074": "political movement",
                "Q968159": "art movement", "Q19842652": "monotheistic religion", "Q1189816": "ethnic religion", "Q47280": "Abrahamic religion",
                "Q1826286": "religious movement", "Q49447": "worldview"}
MIN_IDEA_SITELINKS = 60
CANDIDATES = f"""
SELECT ?m ?mLabel ?l ?article ?c WHERE {{
  VALUES ?c {{ {" ".join("wd:" + k for k in IDEA_CLASSES)} }}
  ?m wdt:P31 ?c ; wikibase:sitelinks ?l . FILTER(?l >= {MIN_IDEA_SITELINKS})
  OPTIONAL {{ ?article schema:about ?m ; schema:isPartOf <https://en.wikipedia.org/> . }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}"""
TAGS = f"""
SELECT ?p ?x ?prop WHERE {{
  ?p wdt:P106 wd:Q4964182 ; wikibase:sitelinks ?a . FILTER(?a >= {MIN_SITELINKS})
  {{ ?p wdt:P135 ?x . BIND("P135" AS ?prop) }} UNION {{ ?p wdt:P1142 ?x . BIND("P1142" AS ?prop) }} UNION {{ ?p wdt:P140 ?x . BIND("P140" AS ?prop) }}
}}"""
UNDER = """SELECT ?x ?i WHERE {{ VALUES ?x {{ {xs} }} VALUES ?i {{ {ids} }} ?x wdt:P279* ?i . }}"""

INFLUENCES = f"""
SELECT ?p ?q WHERE {{
  ?p wdt:P106 wd:Q4964182 ; wikibase:sitelinks ?a . FILTER(?a >= {MIN_SITELINKS})
  ?p wdt:P737 ?q .
  ?q wdt:P106 wd:Q4964182 ; wikibase:sitelinks ?b . FILTER(?b >= {MIN_SITELINKS})
}}"""


def year(s: str) -> str:
    """Wikidata time string to a signed historical year. Wikidata's query service writes BCE years in astronomical numbering (year 0 = 1 BCE, -0479 = 480 BCE): subtract one for years at or below zero. ('-0468-01-01T00:00:00Z' -> -469, Socrates' birth)"""
    if not s or "T" not in s:
        return ""
    neg = s.startswith("-")
    y = int(s.lstrip("+-").split("-")[0])
    y = -y if neg else y
    return str(y - 1 if y <= 0 else y)


def coord(s: str) -> tuple[str, str]:
    if not s.startswith("Point("):
        return "", ""
    lon, lat = s[6:-1].split()
    return f"{float(lon):.3f}", f"{float(lat):.3f}"


def main() -> None:
    rows = sparql(THINKERS)
    people: dict[str, dict] = {}
    for b in rows:  # one row per combination of optional values; keep the first value of each
        pid = val(b, "p").rsplit("/", 1)[1]
        p = people.setdefault(pid, {"id": pid, "name": val(b, "pLabel"), "born": "", "died": "", "sitelinks": val(b, "links"),
                                    "birthplace": "", "birth_lon": "", "birth_lat": "", "birth_country": "", "birth_continent": "",
                                    "workplaces": [], "wikipedia": val(b, "article")})
        for k, src in (("born", "born"), ("died", "died")):
            if not p[k] and val(b, src):
                p[k] = year(val(b, src))
        if not p["birthplace"] and val(b, "bpCoord"):
            p["birthplace"] = val(b, "bpLabel"); p["birth_lon"], p["birth_lat"] = coord(val(b, "bpCoord"))
        if not p["birth_country"] and val(b, "bpCountryLabel"):
            p["birth_country"] = val(b, "bpCountryLabel")
        if not p["birth_continent"] and val(b, "bpContinentLabel"):
            p["birth_continent"] = val(b, "bpContinentLabel")
        if val(b, "wpCoord"):  # every recorded work location; analysis/ideas.py picks one by a stated rule
            w = (val(b, "wpLabel"), *coord(val(b, "wpCoord")))
            if w not in p["workplaces"]:
                p["workplaces"].append(w)
    for p in people.values():
        p["workplaces"] = ";".join("|".join(w) for w in p["workplaces"])
    out = ROOT / "raw" / "wd_thinkers.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(next(iter(people.values())).keys()))
        w.writeheader(); w.writerows(sorted(people.values(), key=lambda p: p["id"]))
    links = {(val(b, "p").rsplit("/", 1)[1], val(b, "q").rsplit("/", 1)[1]) for b in sparql(INFLUENCES)}
    with (ROOT / "raw" / "wd_influences.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["thinker", "influenced_by"]); w.writerows(sorted(links))
    ideas: dict[str, dict] = {}
    for b in sparql(CANDIDATES):
        mid = val(b, "m").rsplit("/", 1)[1]
        i = ideas.setdefault(mid, {"id": mid, "name": val(b, "mLabel"), "sitelinks": val(b, "l"), "wikipedia": val(b, "article"), "classes": set()})
        i["classes"].add(IDEA_CLASSES[val(b, "c").rsplit("/", 1)[1]])
    with (ROOT / "raw" / "wd_ideas.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "name", "sitelinks", "wikipedia", "classes"]); w.writeheader()
        for i in sorted(ideas.values(), key=lambda i: -int(i["sitelinks"])):
            w.writerow({**i, "classes": ";".join(sorted(i["classes"]))})
    tags = sorted({(val(b, "p").rsplit("/", 1)[1], val(b, "x").rsplit("/", 1)[1], val(b, "prop")) for b in sparql(TAGS)
                   if val(b, "p").rsplit("/", 1)[1] in people and "/entity/Q" in val(b, "x")})
    with (ROOT / "raw" / "wd_thinker_tags.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["thinker", "tag", "property"]); w.writerows(tags)
    xs, ids, under = sorted({t[1] for t in tags}), " ".join("wd:" + k for k in ideas), set()
    for k in range(0, len(xs), 80):
        under |= {(val(b, "x").rsplit("/", 1)[1], val(b, "i").rsplit("/", 1)[1]) for b in sparql(UNDER.format(xs=" ".join("wd:" + x for x in xs[k:k + 80]), ids=ids))}
    with (ROOT / "raw" / "wd_tag_under_idea.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["tag", "idea"]); w.writerows(sorted(under))
    (ROOT / "raw" / "wd_ideas_source.json").write_text(json.dumps({"retrieved": time.strftime("%Y-%m-%d"), "min_sitelinks": MIN_SITELINKS,
        "thinkers": len(people), "influences": len(links),
        "idea_candidates": len(ideas), "min_idea_sitelinks": MIN_IDEA_SITELINKS, "thinker_tags": len(tags), "tags_under_ideas": len(under)}, indent=1))
    print(len(people), "thinkers;", len(links), "influence links;", len(ideas), "idea candidates;", len(tags), "tags;", len(under), "tag-idea pairs")


if __name__ == "__main__":
    main()
