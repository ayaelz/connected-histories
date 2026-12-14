"""Verification service: checks every claim of a connection and refuses verdicts it cannot ground."""
from __future__ import annotations

import re

from ..domain.checks import ColonialTable, MapNames, check_structured
from ..domain.models import (CheckResult, Claim, Connection, Evidence, Judgment, Verdict,
                             VerifiedConnection)
from ..ports import ClaimJudge, EvidenceSource, PlaceRepository


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def quote_is_grounded(quote: str, evidence: list[Evidence], source: str) -> bool:
    """The judge's quote must appear word for word (ignoring case and spacing) in the source it names."""
    q = _norm(quote)
    return bool(q) and any(e.source == source and q in _norm(e.quote) for e in evidence)


class Verifier:
    def __init__(self, places: PlaceRepository, evidence: EvidenceSource, judge: ClaimJudge,
                 colonial: ColonialTable | None = None, map_names: MapNames | None = None):
        self._places, self._evidence, self._judge, self._colonial = places, evidence, judge, colonial
        self._map_names = map_names

    def verify(self, connection: Connection) -> VerifiedConnection:
        return VerifiedConnection(connection, tuple(self.check(c) for c in connection.claims))

    def check(self, claim: Claim) -> CheckResult:
        if claim.kind.structured:
            known = {pid: p for pid in claim.place_ids if (p := self._places.get(pid))}
            return check_structured(claim, known, self._colonial, self._map_names)
        return self._check_relation(claim)

    def _check_relation(self, claim: Claim) -> CheckResult:
        evidence: list[Evidence] = []
        missing: list[str] = []
        for pid in claim.place_ids:
            place = self._places.get(pid)
            found = self._evidence.evidence_for(place) if place else []
            if not found:
                missing.append(place.name if place else pid)
            evidence.extend(found)
        if missing:
            # Text that could not be retrieved says nothing about the claim, so this is uncertain, not unsupported.
            return CheckResult(claim, Verdict.UNCERTAIN, "no source text retrieved for " + ", ".join(missing))

        j: Judgment = self._judge.judge(claim, evidence)
        if j.verdict in (Verdict.SUPPORTED, Verdict.CONTRADICTED):
            if not quote_is_grounded(j.quote, evidence, j.source):
                # A verdict without a verifiable passage is downgraded rather than trusted.
                return CheckResult(claim, Verdict.UNCERTAIN,
                                   f"judge said {j.verdict.value} but its quote is not in the cited source")
            return CheckResult(claim, j.verdict, j.reason, (Evidence(j.source, j.quote),))
        return CheckResult(claim, j.verdict, j.reason)
