"""JSON <-> domain objects. Kept out of the domain so the model stays free of I/O formats."""
from __future__ import annotations

from ..domain.models import Claim, ClaimKind, Connection, Place, VerifiedConnection


def place_from_dict(d: dict) -> Place:
    return Place(id=d["id"], kind=d["kind"], name=d["name"], countries=tuple(d.get("countries") or ()),
                 lat=d.get("lat"), lon=d.get("lon"), inscribed_year=d.get("inscribed_year"),
                 criteria=tuple(d.get("criteria") or ()), category=d.get("category"),
                 start_year=d.get("start_year"), start_year_source=d.get("start_year_source"),
                 wikidata=d.get("wikidata"), unesco_url=d.get("unesco_url"), wikipedia=d.get("wikipedia"),
                 former_states=tuple(d.get("former_states") or ()),
                 polities=tuple(tuple(r) for r in d.get("polities") or ()),
                 country_iso=tuple(d.get("country_iso") or ()), list=d.get("list"))


def claim_from_dict(d: dict) -> Claim:
    """A model can invent a claim kind; such a claim is kept as "other", so the checker marks it uncertain and the
    original kind stays visible in its text."""
    try:
        kind = ClaimKind(d["kind"])
    except ValueError:
        kind = ClaimKind.OTHER
    text = d["text"] if kind is not ClaimKind.OTHER or str(d["text"]).startswith(str(d["kind"])) else f'{d["kind"]}: {d["text"]}'
    return Claim(text=text, kind=kind, place_ids=tuple(d["place_ids"]), value=d.get("value"))


def claim_to_dict(c: Claim) -> dict:
    return {"text": c.text, "kind": c.kind.value, "place_ids": list(c.place_ids), "value": c.value}


def connection_from_dict(d: dict) -> Connection:
    return Connection(source_id=d["source_id"], target_id=d["target_id"], theme=d["theme"],
                      summary=d["summary"], claims=tuple(claim_from_dict(c) for c in d.get("claims", [])))


def connection_to_dict(c: Connection) -> dict:
    return {"source_id": c.source_id, "target_id": c.target_id, "theme": c.theme, "summary": c.summary,
            "claims": [claim_to_dict(x) for x in c.claims]}


def verified_to_dict(v: VerifiedConnection) -> dict:
    d = connection_to_dict(v.connection)
    d["verdict"] = v.verdict.value
    d["results"] = [{"claim": claim_to_dict(r.claim), "verdict": r.verdict.value, "reason": r.reason,
                     "evidence": [{"source": e.source, "quote": e.quote} for e in r.evidence]}
                    for r in v.results]
    return d
