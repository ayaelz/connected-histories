"""Checks for the story's claims, against the same datasets the map draws. No AI is involved.

Numbers may be rounded: a figure within NUMBER_TOLERANCE of the data is supported. Counts of countries must match
exactly. A name the data does not use (a region, country, ruler or territory) gives "uncertain", never "contradicted":
a name alone proves nothing.
"""
from __future__ import annotations

import re

from dataclasses import dataclass, field

from .checks import COLDAT_RULERS
from .models import CheckResult, Claim, ClaimKind, Evidence, Verdict

NUMBER_TOLERANCE = 0.05


@dataclass(frozen=True)
class StoryData:
    """Everything the story checks need, loaded once by adapters/story_data.py."""
    map_years: tuple[int, ...]
    areas: dict[int, dict[str, float]]                 # map year -> territory -> km2, territories Wikidata calls states
    colonial: tuple[dict, ...]                         # COLDAT periods: country, ruler, start, end
    slave_flows: tuple[dict, ...]                      # decade, from, to, arrived (region codes)
    slave_regions: dict[str, str]                      # region code -> name
    slave_decade_totals: dict[int, int]                # decade -> documented arrivals, all regions
    migration: tuple[dict, ...]                        # year, from_name, to_name, stock (largest corridors only)
    migration_totals: dict[int, int] = field(default_factory=dict)
    thinkers: dict[str, tuple[dict, ...]] = field(default_factory=dict)  # name casefolded -> thinkers with that name
    influences: frozenset[tuple[str, str]] = frozenset()                # (thinker id, influencer id), Wikidata P737
    events: dict[str, tuple[dict, ...]] = field(default_factory=dict)     # name casefolded -> Wikidata events with that name
    ideas: dict[str, frozenset[str]] = field(default_factory=dict)        # idea name casefolded -> ids of thinkers carrying it
    sources: dict[str, str] = field(default_factory=dict)


def _num(v) -> float:
    return float(str(v).replace(",", "").replace(" ", ""))


def _close(claimed: float, actual: float) -> bool:
    return actual == claimed or (actual and abs(claimed - actual) / abs(actual) <= NUMBER_TOLERANCE)


def _ok(claim: Claim, good: bool, said: str, ev: tuple[Evidence, ...]) -> CheckResult:
    return CheckResult(claim, Verdict.SUPPORTED if good else Verdict.CONTRADICTED, said, ev)


RULER_WORDS = {
    "britain": ("britain", "british", "united kingdom", "england"), "france": ("france", "french"),
    "spain": ("spain", "spanish"), "portugal": ("portugal", "portuguese"), "netherlands": ("netherlands", "dutch"),
    "belgium": ("belgium", "belgian"), "germany": ("germany", "german"), "italy": ("italy", "italian"),
}
NUMBER_FIELDS = ("year", "start", "end", "count", "people", "arrived", "born", "died", "times", "influences")
NAME_FIELDS = ("territory", "ruler", "from", "to", "thinker", "influencer", "event", "idea")


def _numbers_in(text: str) -> set[int]:
    """Numbers a reader takes from the sentence: plain ("509,931"), scaled ("11.3 million"), and every year of a
    decade ("the 1960s")."""
    t = re.sub(r"(?<=\d)[,\u202f\u00a0 ](?=\d{3}\b)", "", text)
    out = {int(n) for n in re.findall(r"\d+", t)}
    for n, unit in re.findall(r"(\d+(?:\.\d+)?)\s*(million|billion)", t, re.I):
        out.add(round(float(n) * (1e6 if unit.lower() == "million" else 1e9)))
    for d in re.findall(r"\b(\d{3})0s\b", t):
        out.update(range(int(d) * 10, int(d) * 10 + 10))
    return out


def _has_number(n: int, nums: set[int], rounded: bool) -> bool:
    """Years and counts exactly; numbers of people within 1%, since a sentence may round them ("11.3 million")."""
    return n in nums or (rounded and any(abs(n - m) <= 0.01 * n for m in nums))


def _name_forms(x: str) -> tuple[str, ...]:
    """A name as a sentence may write it: whole, or its short form ("United States", "Iran", "Bight of Biafra")."""
    x = x.casefold().strip()
    return tuple({x, x.split(" (")[0], x.split(" and ")[0], x.removesuffix(" of america")})


def mismatch(claim: Claim) -> str | None:
    """The check reads the claim's value, so the value must say what the sentence says. Every number and name in the
    value has to appear in the sentence; otherwise the check would test something the sentence does not claim."""
    v, text = claim.value, claim.text
    if not isinstance(v, dict):
        return None
    low, nums, missing = text.casefold(), _numbers_in(text), []
    for k in NUMBER_FIELDS:
        x = v.get(k)
        if x is None or x == "":
            continue
        try:
            n = int(float(str(x).replace(",", "")))
        except ValueError:
            missing.append(f"{k} {x!r}"); continue
        if not _has_number(abs(n), nums, k in ("people", "arrived")):  # "384 BCE" is written without its sign
            missing.append(f"{k} {n}")
    for k in NAME_FIELDS:
        x = v.get(k)
        if not isinstance(x, str) or not x.strip():
            continue
        forms = RULER_WORDS.get(x.casefold(), _name_forms(x))
        if not any(f in low for f in forms):
            missing.append(f"{k} {x!r}")
    if missing:
        return "the tagged value does not match the sentence (" + ", ".join(missing) + " not in the sentence), so the check would test a different claim"
    return None


FIGURE_RE = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?![\w])")
FIGURE_UNIT_RE = re.compile(r"\s*(million|billion|km|square|people|%|percent)", re.I)
# Words that mark a sentence about the end of rule, which colonial_count (rule in force in one year) cannot test.
END_OF_RULE_RE = re.compile(r"\b(ended|ending|end of|independen|decoloni)", re.I)


def figures_in(text: str) -> list[tuple[float, re.Match]]:
    """Figures a reader takes as facts: every number of 10 or more in the sentence except years and decades ("in
    1990", "the 1790s", "500 BCE"). A number with a unit ("20.0 million km²") or thousands separators is a figure."""
    out = []
    for m in FIGURE_RE.finditer(text):
        token = m.group(1)
        n = float(token.replace(",", ""))
        unit = FIGURE_UNIT_RE.match(text, m.end(1))
        word = unit.group(1).lower() if unit else ""
        if n < 10 and not unit:
            continue  # small counts that read as words ("the two largest")
        if n.is_integer() and 100 <= n <= 2100 and "," not in token and not unit:
            continue  # a year
        out.append((n * {"million": 1e6, "billion": 1e9}.get(word, 1), m))
    return out


def _value_figures(v: dict) -> list[float]:
    out = []
    for x in v.values():
        try:
            out.append(abs(float(str(x).replace(",", ""))))
        except (TypeError, ValueError):
            continue
    return out


def _explained(claim: Claim, d: StoryData) -> list[float]:
    """Figures the data confirms beyond the tagged value: the areas of the states a largest-state sentence names."""
    if claim.kind is ClaimKind.LARGEST_STATE:
        snap = max(y for y in d.map_years if y <= int(claim.value["year"]))
        low = claim.text.casefold()
        return [a for s, a in d.areas.get(snap, {}).items() if s.casefold() in low]
    return []


def unchecked_figures(claim: Claim, d: StoryData) -> list[str]:
    """Figures in the sentence that no check reads. A sentence is only as checked as its least checked figure."""
    if not isinstance(claim.value, dict):
        return []
    known = _value_figures(claim.value)
    confirmed = _explained(claim, d)
    return [m.group(0) for n, m in figures_in(claim.text)
            if not any(n == k or (k and abs(n - k) / k <= 0.01) for k in known)
            and not any(_close(n, c) for c in confirmed)]


def check_story(claim: Claim, d: StoryData) -> CheckResult:
    try:
        why = mismatch(claim)
        if why:
            return CheckResult(claim, Verdict.UNCERTAIN, why)
        if claim.kind is ClaimKind.COLONIAL_COUNT and END_OF_RULE_RE.search(claim.text):
            return CheckResult(claim, Verdict.UNCERTAIN, "the sentence is about the end of colonial rule, which a "
                               "colonial_count claim (rule in force in one year) cannot test; it needs independence_count")
        result = _check(claim, d)
        if result.verdict is Verdict.SUPPORTED:
            rest = unchecked_figures(claim, d)
            if rest:
                return CheckResult(claim, Verdict.UNCERTAIN, result.reason + "; but the sentence also states "
                                   + ", ".join(repr(x) for x in rest) + ", which no check reads", result.evidence)
        return result
    except (TypeError, ValueError, KeyError, AttributeError):
        return CheckResult(claim, Verdict.UNCERTAIN, f"value not in the expected form for a {claim.kind.value} claim: {claim.value!r}")


def _region(name: str, d: StoryData) -> list[str]:
    """Exact region name, or its first part ("West Central Africa" for "West Central Africa and St. Helena").
    A broader word such as "Brazil" matches no single region, so the claim is uncertain."""
    n = name.casefold().strip()
    exact = [c for c, r in d.slave_regions.items() if r.casefold() == n]
    return exact or [c for c, r in d.slave_regions.items() if r.casefold().startswith(n + " and ")]


def _check(claim: Claim, d: StoryData) -> CheckResult:
    k, v = claim.kind, claim.value
    if k is ClaimKind.LARGEST_STATE:
        year, name = int(v["year"]), str(v["territory"])
        snap = max(y for y in d.map_years if y <= year)
        states = d.areas.get(snap, {})
        if not states:
            return CheckResult(claim, Verdict.UNCERTAIN, f"no states identified on the {snap} map")
        top = max(states, key=states.get)
        ev = (Evidence(d.sources.get("borders", "historical-basemaps"), f"largest state on the {snap} map: {top}, {states[top]:,.0f} km²"),)
        if name.casefold() not in {s.casefold() for s in states}:
            return CheckResult(claim, Verdict.UNCERTAIN, f"no state named {name!r} on the {snap} map; the largest is {top}", ev)
        return _ok(claim, name.casefold() == top.casefold(), f"the largest state on the {snap} map is {top}", ev)

    if k is ClaimKind.COLONIAL_COUNT:
        ruler = COLDAT_RULERS.get(str(v["ruler"]).casefold())
        if ruler is None:
            return CheckResult(claim, Verdict.UNCERTAIN, f"{v['ruler']} is outside COLDAT's 8 European powers")
        year, n = int(v["year"]), int(_num(v["count"]))
        actual = sum(1 for p in d.colonial if p["ruler"] == ruler and p["start"] <= year <= p["end"])
        ev = (Evidence(d.sources.get("colonial", "COLDAT"), f"{ruler} ruled {actual} present-day countries in {year}"),)
        return _ok(claim, n == actual, f"COLDAT counts {actual} present-day countries ruled by {ruler} in {year}", ev)

    if k is ClaimKind.INDEPENDENCE_COUNT:
        a, b, n = int(v["start"]), int(v["end"]), int(_num(v["count"]))
        ruler = COLDAT_RULERS.get(str(v.get("ruler", "")).casefold()) if v.get("ruler") else None
        if v.get("ruler") and ruler is None:
            return CheckResult(claim, Verdict.UNCERTAIN, f"{v['ruler']} is outside COLDAT's 8 European powers")
        actual = sum(1 for p in d.colonial if a <= p["end"] <= b and (ruler is None or p["ruler"] == ruler))
        who = f" by {ruler}" if ruler else ""
        ev = (Evidence(d.sources.get("colonial", "COLDAT"), f"colonial rule{who} ended over {actual} present-day countries in {a}–{b}"),)
        return _ok(claim, n == actual, f"COLDAT dates the end of colonial rule{who} over {actual} countries in {a}–{b}", ev)

    if k in (ClaimKind.SLAVE_FLOW, ClaimKind.SLAVE_TOTAL):
        a, b = int(v.get("start", -10_000)), int(v.get("end", 10_000))
        claimed = _num(v["arrived"])
        if k is ClaimKind.SLAVE_TOTAL:
            actual = sum(t for dec, t in d.slave_decade_totals.items() if a <= dec <= b)
            ev = (Evidence(d.sources.get("slave_trade", "SlaveVoyages"), f"{actual:,} documented arrivals in the decades {a}–{b}"),)
            return _ok(claim, _close(claimed, actual), f"the voyage records document {actual:,} arrivals in the decades {a}–{b}", ev)
        fr, to = _region(str(v["from"]), d), _region(str(v["to"]), d)
        if len(fr) != 1 or len(to) != 1:
            bad = v["from"] if len(fr) != 1 else v["to"]
            return CheckResult(claim, Verdict.UNCERTAIN, f"{bad!r} does not name exactly one region of the voyage database")
        actual = sum(f["arrived"] for f in d.slave_flows if f["from"] == fr[0] and f["to"] == to[0] and a <= f["decade"] <= b)
        span = "" if v.get("start") is None and v.get("end") is None else f" in the decades {a}–{b}"
        ev = (Evidence(d.sources.get("slave_trade", "SlaveVoyages"),
                       f"{d.slave_regions[fr[0]]} to {d.slave_regions[to[0]]}{span}: {actual:,} documented arrivals"),)
        return _ok(claim, _close(claimed, actual), f"the voyage records document {actual:,} arrivals{span}", ev)

    if k in (ClaimKind.INFLUENCED_BY, ClaimKind.THINKER_LIFE):
        return _check_thinker(claim, d)

    if k in (ClaimKind.THINKERS_ACTIVE, ClaimKind.NAMED_AS_INFLUENCE, ClaimKind.INFLUENCE_BETWEEN, ClaimKind.IDEA_THINKERS):
        c0 = int(v["century"])
        if c0 % 100:
            return CheckResult(claim, Verdict.UNCERTAIN, f"{c0} is not the start of a century step")
        everyone = {t["id"]: t for ts in d.thinkers.values() for t in ts}
        on = {i for i, t in everyone.items() if t["from"] <= c0 + 99 and t["to"] >= c0}
        src = d.sources.get("ideas", "Wikidata")
        if k is ClaimKind.IDEA_THINKERS:
            carriers = d.ideas.get(str(v["idea"]).casefold().strip())
            if carriers is None:
                return CheckResult(claim, Verdict.UNCERTAIN, f"{v['idea']!r} is not one of the ideas on the map")
            n = len(carriers & on)
            return _ok(claim, int(v["count"]) == n, f"{n} thinkers carrying {v['idea']} are active in {_yr(c0)}–{_yr(c0 + 99)}",
                       (Evidence(src, f"{v['idea']}: {n} thinkers active {_yr(c0)}–{_yr(c0 + 99)} (Wikidata tags)"),))
        if k is ClaimKind.INFLUENCE_BETWEEN:
            fr, to = str(v["from"]).casefold().strip(), str(v["to"]).casefold().strip()
            countries = {(t.get("country") or "").casefold() for t in everyone.values()}
            for c in (fr, to):
                if c not in countries:
                    return CheckResult(claim, Verdict.UNCERTAIN, f"no thinker in the set was born in a country named {c!r}")
            n = sum(1 for a, b in d.influences if a in on and (everyone[a].get("country") or "").casefold() == to
                    and (everyone.get(b, {}).get("country") or "").casefold() == fr)
            return _ok(claim, int(v["influences"]) == n, f"thinkers born in {v['to']} and active in {_yr(c0)}–{_yr(c0 + 99)} name thinkers born in {v['from']} as influences {n} times",
                       (Evidence(src, f"{v['from']} → {v['to']}, {_yr(c0)}–{_yr(c0 + 99)}: {n} influences (P737, present-day countries of birthplace)"),))
        if k is ClaimKind.THINKERS_ACTIVE:
            n = len(on)
            return _ok(claim, int(v["count"]) == n, f"{n} thinkers are active in {_yr(c0)}–{_yr(c0 + 99)} on the map",
                       (Evidence(src, f"{n} thinkers active {_yr(c0)}–{_yr(c0 + 99)} (active from age 20 to death)"),))
        who = d.thinkers.get(str(v["thinker"]).casefold().strip(), ())
        if not who:
            return CheckResult(claim, Verdict.UNCERTAIN, f"no thinker named {v['thinker']!r} in the Wikidata set")
        ids = {t["id"] for t in who}
        n = sum(1 for a, b in d.influences if a in on and b in ids)
        return _ok(claim, int(v["times"]) == n, f"thinkers active in {_yr(c0)}–{_yr(c0 + 99)} name {who[0]['name']} as an influence {n} times",
                   (Evidence(src, f"{who[0]['name']}: named {n} times (P737) by thinkers active {_yr(c0)}–{_yr(c0 + 99)}"),))

    if k is ClaimKind.EVENT_YEAR:
        name, year = str(v["event"]), int(v["year"])
        found = d.events.get(name.casefold().strip(), ())
        if not found:
            return CheckResult(claim, Verdict.UNCERTAIN, f"no event named {name!r} in the Wikidata events")
        ev = tuple(Evidence(d.sources.get("events", "Wikidata"), f"{e['name']}: {_yr(e['from'])}" + (f" to {_yr(e['to'])}" if e.get("to") not in (None, e["from"]) else "")) for e in found)
        hit = any(e["from"] <= year <= (e.get("to") if e.get("to") is not None else e["from"]) for e in found)
        span = "; ".join(x.quote for x in ev)
        return _ok(claim, hit, f"Wikidata dates {span}", ev)

    if k is ClaimKind.MIGRATION_TOTAL:
        year, claimed = int(v["year"]), _num(v["people"])
        if year not in d.migration_totals:
            return CheckResult(claim, Verdict.UNCERTAIN, f"the UN reports migrant stock for {sorted(d.migration_totals)}, not {year}")
        actual = d.migration_totals[year]
        ev = (Evidence(d.sources.get("migration", "UN DESA"), f"{actual:,} international migrants in {year}"),)
        return _ok(claim, _close(claimed, actual), f"the UN counts {actual:,} international migrants in {year}", ev)

    if k is ClaimKind.MIGRATION_CORRIDOR:
        year, claimed = int(v["year"]), _num(v["people"])
        fr, to = str(v["from"]).casefold(), str(v["to"]).casefold()
        rows = [c for c in d.migration if c["year"] == year and c["from_name"].casefold() == fr and c["to_name"].casefold() == to]
        if not rows:
            return CheckResult(claim, Verdict.UNCERTAIN, f"{v['from']} to {v['to']} is not among the corridors kept for {year}")
        actual = rows[0]["stock"]
        ev = (Evidence(d.sources.get("migration", "UN DESA"), f"{rows[0]['from_name']} to {rows[0]['to_name']}, {year}: {actual:,} people"),)
        return _ok(claim, _close(claimed, actual), f"the UN counts {actual:,} people born in {rows[0]['from_name']} living in {rows[0]['to_name']} in {year}", ev)

    raise ValueError(k)


def _yr(y: int) -> str:
    return f"{-y} BCE" if y < 0 else str(y)


def _check_thinker(claim: Claim, d: StoryData) -> CheckResult:
    """Influence and life dates, against Wikidata as fetched (scripts/fetch_ideas.py). A link Wikidata does not record
    is uncertain, not contradicted: the record is incomplete. A link is contradicted only when the dates make it
    impossible, that is when the influencer was born after the thinker died."""
    v, src = claim.value, d.sources.get("ideas", "Wikidata")
    who = d.thinkers.get(str(v["thinker"]).casefold().strip(), ())
    if not who:
        return CheckResult(claim, Verdict.UNCERTAIN, f"no thinker named {v['thinker']!r} in the Wikidata set")
    if claim.kind is ClaimKind.THINKER_LIFE:
        if len(who) > 1:
            return CheckResult(claim, Verdict.UNCERTAIN, f"{len(who)} thinkers named {v['thinker']!r} in the Wikidata set")
        t, checked, wrong = who[0], [], []
        for k in ("born", "died"):
            if v.get(k) in (None, ""):
                continue
            if t[k] is None:
                return CheckResult(claim, Verdict.UNCERTAIN, f"Wikidata records no {k} year for {t['name']}")
            (checked if int(v[k]) == t[k] else wrong).append(f"{k} {_yr(t[k])}")
        if not checked and not wrong:
            return CheckResult(claim, Verdict.UNCERTAIN, "the value gives neither a birth nor a death year")
        ev = (Evidence(src, f"{t['name']}: born {_yr(t['born']) if t['born'] is not None else '?'}, died {_yr(t['died']) if t['died'] is not None else '?'}"),)
        return _ok(claim, not wrong, f"Wikidata records {t['name']}: " + ", ".join(checked + wrong), ev)
    by = d.thinkers.get(str(v["influencer"]).casefold().strip(), ())
    if not by:
        return CheckResult(claim, Verdict.UNCERTAIN, f"no thinker named {v['influencer']!r} in the Wikidata set")
    pairs = [(a, b) for a in who for b in by]
    ev = lambda a, b: (Evidence(src, f"{a['name']} influenced by {b['name']} (P737)"),)
    for a, b in pairs:
        if (a["id"], b["id"]) in d.influences:
            return CheckResult(claim, Verdict.SUPPORTED, f"Wikidata records {b['name']} as an influence on {a['name']}", ev(a, b))
    if all(a["died"] is not None and b["born"] is not None and b["born"] > a["died"] for a, b in pairs):
        a, b = pairs[0]
        return CheckResult(claim, Verdict.CONTRADICTED, f"{b['name']} was born in {_yr(b['born'])}, after {a['name']} died in {_yr(a['died'])}",
                           (Evidence(src, f"{a['name']} died {_yr(a['died'])}; {b['name']} born {_yr(b['born'])}"),))
    return CheckResult(claim, Verdict.UNCERTAIN, f"Wikidata records no influence of {by[0]['name']} on {who[0]['name']}; the record is incomplete, so this is not a contradiction")
