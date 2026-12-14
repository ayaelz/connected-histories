"""Domain model. Pure data: no I/O, no model calls."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


@dataclass(frozen=True)
class Place:
    id: str
    kind: str  # "world_heritage" | "intangible"
    name: str
    countries: tuple[str, ...]
    lat: float | None
    lon: float | None
    inscribed_year: int | None = None
    criteria: tuple[str, ...] = ()
    category: str | None = None  # cultural | natural | mixed
    start_year: int | None = None
    start_year_source: str | None = None
    wikidata: str | None = None
    unesco_url: str | None = None
    wikipedia: str | None = None
    former_states: tuple[str, ...] = ()
    # (snapshot_year, polity name, ruling power, border precision 1-3), listed where it changes
    polities: tuple[tuple[int, str | None, str | None, int | None], ...] = ()
    country_iso: tuple[str, ...] = ()
    list: str | None = None  # intangible heritage list


class ClaimKind(str, Enum):
    """Structured kinds are checked against place records. RELATION is free text and needs evidence."""
    START_YEAR = "start_year"          # place started around year N
    INSCRIBED_YEAR = "inscribed_year"  # place inscribed on the list in year N
    COUNTRY = "country"                # place is in country X
    CATEGORY = "category"              # cultural | natural | mixed
    CRITERION = "criterion"            # place inscribed under criterion (iv)
    DISTANCE_KM = "distance_km"        # two places are N km apart
    POLITY = "polity"                  # place lay within polity X around year Y; value {"polity": X, "year": Y}
    LIST = "list"                      # intangible heritage element is on UNESCO list X; value: list name
    OTHER = "other"                    # a kind the checker does not know; always uncertain
    RULED_FROM = "ruled_from"
    # story claims, checked against the datasets the map draws (domain/story_checks.py)
    LARGEST_STATE = "largest_state"            # {"year": Y, "territory": name}
    COLONIAL_COUNT = "colonial_count"          # {"ruler": power, "year": Y, "count": N}
    INDEPENDENCE_COUNT = "independence_count"  # {"start": Y1, "end": Y2, "count": N, "ruler": optional}
    SLAVE_FLOW = "slave_flow"                  # {"from": region, "to": region, "arrived": N, "start"/"end": optional}
    SLAVE_TOTAL = "slave_total"                # {"start": Y1, "end": Y2, "arrived": N}
    MIGRATION_CORRIDOR = "migration_corridor"  # {"from": country, "to": country, "year": Y, "people": N}
    MIGRATION_TOTAL = "migration_total"        # {"year": Y, "people": N}
    INFLUENCED_BY = "influenced_by"            # {"thinker": name, "influencer": name}
    THINKER_LIFE = "thinker_life"              # {"thinker": name, "born": Y, "died": Y}; either year may be left out
    THINKERS_ACTIVE = "thinkers_active"        # {"century": Y, "count": N}: thinkers on the map in the century from Y
    NAMED_AS_INFLUENCE = "named_as_influence"  # {"century": Y, "thinker": name, "times": N}: named N times as an influence by that century's thinkers
    IDEA_THINKERS = "idea_thinkers"            # {"century": Y, "idea": name, "count": N}: thinkers carrying the idea active in that century
    INFLUENCE_BETWEEN = "influence_between"    # {"century": Y, "from": country, "to": country, "influences": N}
    EVENT_YEAR = "event_year"                  # {"event": name, "year": Y}: the event happened (or began) in year Y
    RELATION = "relation"              # any other statement, e.g. "both sat on the Silk Roads"

    @property
    def structured(self) -> bool:
        return self is not ClaimKind.RELATION

    @property
    def story(self) -> bool:
        return self.value in {"largest_state", "colonial_count", "independence_count", "slave_flow", "slave_total",
                              "migration_corridor", "migration_total", "influenced_by", "thinker_life", "event_year",
                              "thinkers_active", "named_as_influence", "influence_between", "idea_thinkers"}


@dataclass(frozen=True)
class ColonialRule:
    """One period of colonial rule over a present-day country, as a dataset records it (COLDAT)."""
    country: str
    ruler: str
    start: int          # last-date aggregate: the year by which all sources agree rule had begun
    end: int            # last-date aggregate: the year by which all sources agree rule had ended
    start_mean: float | None = None
    end_mean: float | None = None


@dataclass(frozen=True)
class Claim:
    text: str
    kind: ClaimKind
    place_ids: tuple[str, ...]
    value: str | int | float | None = None


class Verdict(str, Enum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    UNSUPPORTED = "unsupported"  # no evidence either way in the sources
    UNCERTAIN = "uncertain"      # evidence exists but is too weak or imprecise to decide


@dataclass(frozen=True)
class Evidence:
    source: str  # url or record id
    quote: str


@dataclass(frozen=True)
class Judgment:
    """What an evidence judge returns for a free-text claim."""
    verdict: Verdict
    quote: str  # exact passage from the evidence the verdict rests on; empty when unsupported
    source: str
    reason: str


@dataclass(frozen=True)
class CheckResult:
    claim: Claim
    verdict: Verdict
    reason: str
    evidence: tuple[Evidence, ...] = ()


@dataclass(frozen=True)
class Connection:
    source_id: str
    target_id: str
    theme: str
    summary: str
    claims: tuple[Claim, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class VerifiedConnection:
    connection: Connection
    results: tuple[CheckResult, ...]

    @property
    def verdict(self) -> Verdict:
        return aggregate([r.verdict for r in self.results])


def aggregate(verdicts: list[Verdict]) -> Verdict:
    """A connection is only as strong as its weakest claim.
    Any contradiction sinks it; it is supported only when every claim is supported."""
    if not verdicts:
        return Verdict.UNSUPPORTED
    if Verdict.CONTRADICTED in verdicts:
        return Verdict.CONTRADICTED
    if all(v is Verdict.SUPPORTED for v in verdicts):
        return Verdict.SUPPORTED
    if Verdict.UNSUPPORTED in verdicts:
        return Verdict.UNSUPPORTED
    return Verdict.UNCERTAIN


def claim_from_dict(d: dict) -> Claim:
    """Read a claim from plain data (a model's answer, an eval case, a saved run).
    A model can invent a claim kind; such a claim is kept as "other", so the checker marks it uncertain and the
    original kind stays visible in its text."""
    try:
        kind = ClaimKind(d["kind"])
    except ValueError:
        kind = ClaimKind.OTHER
    text = d["text"] if kind is not ClaimKind.OTHER or str(d["text"]).startswith(str(d["kind"])) else f'{d["kind"]}: {d["text"]}'
    return Claim(text=text, kind=kind, place_ids=tuple(d["place_ids"]), value=d.get("value"))
