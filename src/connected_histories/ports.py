"""Ports: what the core needs from the outside world. Adapters implement these."""
from __future__ import annotations

from typing import Iterable, Protocol

from .domain.models import Claim, Connection, Evidence, Judgment, Place


class PlaceRepository(Protocol):
    def get(self, place_id: str) -> Place | None: ...
    def all(self) -> Iterable[Place]: ...


class EvidenceSource(Protocol):
    """Returns source text about a place, e.g. an encyclopedia summary. Empty list when nothing is found."""
    def evidence_for(self, place: Place) -> list[Evidence]: ...


class ConnectionProposer(Protocol):
    """Proposes connections between an anchor place and candidates, each broken into atomic claims."""
    def propose(self, anchor: Place, candidates: list[Place]) -> list[Connection]: ...


class ClaimJudge(Protocol):
    """Decides a free-text claim from the supplied evidence only, and quotes the passage it relied on."""
    def judge(self, claim: Claim, evidence: list[Evidence]) -> Judgment: ...
