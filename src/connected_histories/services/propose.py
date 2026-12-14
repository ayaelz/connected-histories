"""Candidate selection and connection proposal."""
from __future__ import annotations

from ..domain.checks import haversine_km, shared_polities
from ..domain.models import Connection, Place
from ..ports import ConnectionProposer, PlaceRepository


def candidates(anchor: Place, places: list[Place], k: int = 12, max_km: float = 2500, k_intangible: int = 4,
               min_km: float = 300) -> list[Place]:
    """Deterministic shortlist the model is allowed to use.
    Sites rank by how many border snapshots they shared a ruling power with the anchor, then shared criteria,
    then distance. Intangible elements are included when they share a country with the anchor."""
    scored = []
    for p in places:
        if p.id == anchor.id or p.lat is None or anchor.lat is None:
            continue
        rulers = len(shared_polities(anchor, p))
        crit = len(set(p.criteria) & set(anchor.criteria))
        d = haversine_km(anchor, p)
        if d < min_km:
            continue  # near neighbours share almost everything; the agent should look further
        if rulers == 0 and crit == 0 and d > max_km:
            continue
        scored.append((-rulers, -crit, d, p.id, p))
    scored.sort()
    sites = [p for *_, p in scored[:k]]
    living = sorted((p for p in places if p.kind == "intangible" and set(p.countries) & set(anchor.countries)),
                    key=lambda p: p.id)[:k_intangible]
    return sites + living


class ProposeConnections:
    def __init__(self, places: PlaceRepository, proposer: ConnectionProposer):
        self._places, self._proposer = places, proposer

    def run(self, anchor_id: str, k: int = 12) -> list[Connection]:
        anchor = self._places.get(anchor_id)
        if anchor is None:
            raise KeyError(anchor_id)
        shortlist = candidates(anchor, list(self._places.all()), k=k)
        allowed = {p.id for p in shortlist} | {anchor.id}
        # Drop anything that points outside the shortlist: the model may not invent places.
        return [c for c in self._proposer.propose(anchor, shortlist)
                if c.source_id in allowed and c.target_id in allowed
                and all(set(cl.place_ids) <= allowed for cl in c.claims)]
