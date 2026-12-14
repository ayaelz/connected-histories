"""Deterministic checks of structured claims against place records. Pure functions."""
from __future__ import annotations

import re

import math

from .models import CheckResult, Claim, ClaimKind, ColonialRule, Evidence, Place, Verdict

# A start year in a source is an approximation of when a place began; dates in claims are too.
START_YEAR_TOLERANCE = 25
DISTANCE_TOLERANCE = 0.10  # 10 percent
# Border snapshots are decades to centuries apart; beyond this gap a snapshot says little about the year asked.
POLITY_MAX_GAP = 150
# COLDAT's sources disagree by years to decades on when rule began or ended; a claim this close to an edge is uncertain.
RULE_EDGE_TOLERANCE = 10
# The colonial powers COLDAT covers, with the names claims commonly use for them.
COLDAT_RULERS = {
    "belgium": "belgium", "belgian": "belgium", "britain": "britain", "great britain": "britain", "united kingdom": "britain",
    "british empire": "britain", "england": "britain", "france": "france", "french colonial empire": "france",
    "germany": "germany", "german empire": "germany", "italy": "italy", "kingdom of italy": "italy",
    "netherlands": "netherlands", "dutch empire": "netherlands", "dutch republic": "netherlands",
    "portugal": "portugal", "portuguese empire": "portugal", "spain": "spain", "spanish empire": "spain",
}

ColonialTable = dict[str, tuple[ColonialRule, ...]]  # keyed by present country name, casefolded
MapNames = dict[int, frozenset[str]]  # border-map year -> every territory, ruling power and group name on it, casefolded


# Years of the historical-basemaps snapshots in data/borders.json (a test keeps the two in step).
SNAPSHOT_YEARS = (-3000, -2000, -1500, -1000, -700, -500, -400, -323, -300, -200, -100, -1, 100, 200, 300, 400,
                  500, 600, 700, 800, 900, 1000, 1100, 1200, 1279, 1300, 1400, 1492, 1500, 1530, 1600, 1650, 1700,
                  1715, 1783, 1800, 1815, 1878, 1880, 1900, 1914, 1920, 1930, 1938, 1945, 1960, 1994, 2000)


def polity_at(place: Place, year: int):
    """The polity in force at `year` from the place's timeline, which lists a row only when the polity changes.
    Returns (row, gap) where gap is the distance in years to the nearest snapshot; (None, None) before the first."""
    rows = [r for r in place.polities if r[0] <= year]
    if not rows:
        return None, None
    gap = min(abs(year - y) for y in SNAPSHOT_YEARS)
    return rows[-1], gap


def shared_polities(a: Place, b: Place) -> list[tuple[int, str]]:
    """Snapshot years in which both places lay in the same polity (by ruling power), from the border timelines."""
    years = sorted({r[0] for r in a.polities} | {r[0] for r in b.polities})
    out = []
    for y in years:
        ra, _ = polity_at(a, y)
        rb, _ = polity_at(b, y)
        if ra and rb and ra[2] and ra[2] == rb[2]:
            out.append((y, ra[2]))
    return out


def haversine_km(a: Place, b: Place) -> float:
    if None in (a.lat, a.lon, b.lat, b.lon):
        return float("inf")
    r = 6371.0
    p1, p2 = math.radians(a.lat), math.radians(b.lat)
    dp, dl = p2 - p1, math.radians(b.lon - a.lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def _record(place: Place, field: str, value) -> Evidence:
    return Evidence(source=place.wikidata and f"https://www.wikidata.org/wiki/{place.wikidata}" or place.id,
                    quote=f"{place.name}: {field} = {value}")


def check_structured(claim: Claim, places: dict[str, Place], colonial: ColonialTable | None = None,
                     map_names: MapNames | None = None) -> CheckResult:
    """A claim about several places ("both were under the Samanid Empire") holds only if it holds for each of them."""
    if not claim.kind.structured:
        raise ValueError("relation claims need an evidence judge, not a record check")
    missing = [pid for pid in claim.place_ids if pid not in places]
    if missing:
        return CheckResult(claim, Verdict.UNSUPPORTED, f"unknown place id(s): {', '.join(missing)}")
    if claim.kind is ClaimKind.DISTANCE_KM or len(claim.place_ids) == 1:
        return _check_one(claim, places, claim.place_ids[0], colonial, map_names)
    parts = [_check_one(claim, places, pid, colonial, map_names) for pid in claim.place_ids]
    from .models import aggregate
    verdict = aggregate([r.verdict for r in parts])
    reason = "; ".join(f"{places[pid].name}: {r.reason}" for pid, r in zip(claim.place_ids, parts))
    return CheckResult(claim, verdict, reason, tuple(e for r in parts for e in r.evidence))


CRITERION_RE = re.compile(r"^\(?(i|ii|iii|iv|v|vi|vii|viii|ix|x)\)?$", re.I)
POLITY_TEXT_RE = re.compile(r"^\s*(-?\d+)\s*:\s*(.+?)\s*$")  # "1279: France", the form polities are listed in for the model


def _check_one(claim: Claim, places: dict[str, Place], pid: str, colonial: ColonialTable | None = None,
               map_names: MapNames | None = None) -> CheckResult:
    """A value the checker cannot read is never passed or failed: it is uncertain, with the reason."""
    try:
        return _check_one_strict(claim, places, pid, colonial, map_names)
    except (TypeError, ValueError, KeyError, AttributeError) as e:
        return CheckResult(claim, Verdict.UNCERTAIN,
                           f"value not in the expected form for a {claim.kind.value} claim: {claim.value!r}")


def _check_one_strict(claim: Claim, places: dict[str, Place], pid: str, colonial: ColonialTable | None = None,
                      map_names: MapNames | None = None) -> CheckResult:
    p = places[pid]
    k, v = claim.kind, claim.value
    if k is ClaimKind.OTHER:
        return CheckResult(claim, Verdict.UNCERTAIN, "the checker has no rule for this kind of claim")
    if k is ClaimKind.LIST:
        return _result(claim, p.list is not None and str(v).casefold() == p.list.casefold(), p, "list", p.list,
                       known=p.list is not None)
    if k is ClaimKind.RULED_FROM:
        return _check_ruled_from(claim, p, colonial)

    if k is ClaimKind.COUNTRY:
        # a list value means "one of these countries"; the place must be in at least one of them
        wanted = {str(x).casefold() for x in (v if isinstance(v, list) else [v])}
        ok = bool(wanted & {c.casefold() for c in p.countries})
        return _result(claim, ok, p, "countries", ", ".join(p.countries) or "none", known=bool(p.countries))

    if k is ClaimKind.CATEGORY:
        if str(v).lower() not in {"cultural", "natural", "mixed"}:
            raise ValueError("category")
        return _result(claim, p.category == str(v).lower(), p, "category", p.category, known=p.category is not None)

    if k is ClaimKind.CRITERION:
        if not CRITERION_RE.match(str(v).strip()):
            raise ValueError("criterion")  # one criterion per claim, such as "(iv)"
        want = str(v).strip().strip("()").lower()
        have = {c.strip("()").lower() for c in p.criteria}
        return _result(claim, want in have, p, "criteria", " ".join(p.criteria), known=bool(p.criteria))

    if k is ClaimKind.INSCRIBED_YEAR:
        return _result(claim, int(v) == p.inscribed_year, p, "inscribed_year", p.inscribed_year,
                       known=p.inscribed_year is not None)

    if k is ClaimKind.START_YEAR:
        if p.start_year is None:
            return CheckResult(claim, Verdict.UNSUPPORTED, f"no start year on record for {p.name}")
        diff = abs(int(v) - p.start_year)
        ev = (_record(p, f"start_year ({p.start_year_source})", p.start_year),)
        if diff <= START_YEAR_TOLERANCE:
            return CheckResult(claim, Verdict.SUPPORTED, f"within {START_YEAR_TOLERANCE} years of the record", ev)
        if diff <= 4 * START_YEAR_TOLERANCE:
            return CheckResult(claim, Verdict.UNCERTAIN, f"{diff} years from the record; start dates are approximate", ev)
        return CheckResult(claim, Verdict.CONTRADICTED, f"{diff} years from the record", ev)

    if k is ClaimKind.DISTANCE_KM:
        if len(claim.place_ids) != 2:
            return CheckResult(claim, Verdict.UNSUPPORTED, "distance claims need exactly two places")
        q = places[claim.place_ids[1]]
        if None in (p.lat, p.lon, q.lat, q.lon):
            return CheckResult(claim, Verdict.UNSUPPORTED, "missing coordinates")
        d = haversine_km(p, q)
        ok = abs(float(v) - d) <= DISTANCE_TOLERANCE * d
        ev = (Evidence(p.id, f"{p.name} ({p.lat}, {p.lon})"), Evidence(q.id, f"{q.name} ({q.lat}, {q.lon})"))
        return CheckResult(claim, Verdict.SUPPORTED if ok else Verdict.CONTRADICTED,
                           f"computed distance {d:.0f} km", ev)

    if k is ClaimKind.POLITY:
        if isinstance(v, str) and POLITY_TEXT_RE.match(v):
            yr, name = POLITY_TEXT_RE.match(v).groups()
            v = {"polity": name, "year": int(yr)}
        want, year = str(v["polity"]).casefold(), int(v["year"])
        if not p.polities:
            return CheckResult(claim, Verdict.UNSUPPORTED, f"no border timeline for {p.name}")
        run, gap = polity_at(p, year)
        if run is None:
            return CheckResult(claim, Verdict.UNSUPPORTED, f"no border snapshot at or before {year}")
        _, name, power, precision = run
        # the map in force for the claimed year; the timeline row may have started on an earlier map
        snap = max((y for y in SNAPSHOT_YEARS if y <= year), default=run[0])
        ev = (Evidence(f"historical-basemaps:{snap}", f"{p.name} lies in {name or 'no mapped polity'}"
                       f"{f' (ruled by {power})' if power and power != name else ''}, snapshot {snap}, border precision {precision}"),)
        if name is None:
            return CheckResult(claim, Verdict.UNSUPPORTED, f"no mapped polity at this location in {snap}", ev)
        matched = want in {(name or "").casefold(), (power or "").casefold()}
        if gap > POLITY_MAX_GAP:
            return CheckResult(claim, Verdict.UNCERTAIN, f"nearest border snapshot is {gap} years from {year}", ev)
        if matched:
            note = " (borders approximate)" if precision == 1 else ""
            return CheckResult(claim, Verdict.SUPPORTED, f"border snapshot {snap} places it in {name}{note}", ev)
        if precision == 1:
            # approximate borders: a mismatch near a frontier is not proof
            return CheckResult(claim, Verdict.UNCERTAIN, f"snapshot {snap} shows {name}, but its borders are approximate", ev)
        if map_names is None or want not in map_names.get(snap, frozenset()):
            # the maps may call the same state by another name ("USSR" for "Soviet Union"); a name alone proves nothing
            return CheckResult(claim, Verdict.UNCERTAIN,
                               f"no territory named {v['polity']!r} on the {snap} map, which places it in {name}", ev)
        return CheckResult(claim, Verdict.CONTRADICTED, f"border snapshot {snap} places it in {name}, "
                                                        f"and {v['polity']} is elsewhere on that map", ev)

    raise ValueError(f"unhandled claim kind {k}")


def _check_ruled_from(claim: Claim, p: Place, colonial: ColonialTable | None) -> CheckResult:
    v = claim.value if isinstance(claim.value, dict) else {}
    asked, year = str(v.get("ruler", "")).strip(), v.get("year")
    if colonial is None:
        return CheckResult(claim, Verdict.UNCERTAIN, "no colonial-rule data loaded")
    ruler = COLDAT_RULERS.get(asked.casefold())
    if ruler is None or year is None:
        return CheckResult(claim, Verdict.UNCERTAIN,
                           f"{asked or 'this ruler'} is outside COLDAT, which covers Belgium, Britain, France, Germany, "
                           "Italy, the Netherlands, Portugal and Spain" if ruler is None else "claim gives no year")
    year = int(year)
    known = [c for c in p.countries if c.casefold() in colonial]
    if not known:
        return CheckResult(claim, Verdict.UNCERTAIN, f"COLDAT has no entry matching {', '.join(p.countries) or 'this place'}")
    rules = [r for c in known for r in colonial[c.casefold()] if r.ruler == ruler]
    ev = tuple(Evidence("COLDAT", f"{r.country}: {r.ruler} rule {r.start}–{r.end} (last-date aggregate)") for r in rules)
    if not rules:
        return CheckResult(claim, Verdict.UNSUPPORTED,
                           f"COLDAT records no {ruler} rule over {', '.join(known)} (it counts a colony that covered "
                           "at least 10% of the present country)")
    if any(r.start <= year <= r.end for r in rules):
        return CheckResult(claim, Verdict.SUPPORTED, f"COLDAT dates {ruler} rule over {known[0]} to include {year}", ev)
    if any(r.start - RULE_EDGE_TOLERANCE <= year <= r.end + RULE_EDGE_TOLERANCE for r in rules):
        return CheckResult(claim, Verdict.UNCERTAIN, f"{year} is within {RULE_EDGE_TOLERANCE} years of the dates COLDAT gives", ev)
    return CheckResult(claim, Verdict.CONTRADICTED, f"COLDAT dates {ruler} rule over {known[0]} outside {year}", ev)


def _result(claim: Claim, ok: bool, p: Place, field: str, value, known: bool) -> CheckResult:
    if not known:
        return CheckResult(claim, Verdict.UNSUPPORTED, f"no {field} on record for {p.name}")
    ev = (_record(p, field, value),)
    return CheckResult(claim, Verdict.SUPPORTED if ok else Verdict.CONTRADICTED,
                       f"record says {field} = {value}", ev)
