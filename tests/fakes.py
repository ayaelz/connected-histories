"""In-memory adapters for tests. They implement the same ports as the real ones."""
from connected_histories.domain.models import Evidence, Judgment, Place, Verdict


class MemoryPlaces:
    def __init__(self, *places: Place):
        self._by_id = {p.id: p for p in places}
    def get(self, place_id): return self._by_id.get(place_id)
    def all(self): return self._by_id.values()


class FixedEvidence:
    def __init__(self, texts: dict[str, str]):
        self._texts = texts
    def evidence_for(self, place):
        t = self._texts.get(place.id)
        return [Evidence(source=f"wiki:{place.id}", quote=t)] if t else []


class ScriptedJudge:
    """Returns a fixed judgment and records what it was shown."""
    def __init__(self, judgment: Judgment):
        self.judgment, self.calls = judgment, []
    def judge(self, claim, evidence):
        self.calls.append((claim, evidence)); return self.judgment


class ScriptedProposer:
    def __init__(self, connections): self.connections, self.seen = connections, None
    def propose(self, anchor, candidates):
        self.seen = (anchor, candidates); return self.connections


def place(id, **kw):
    base = dict(kind="world_heritage", name=id.title(), countries=("Spain",), lat=40.0, lon=-3.0,
                inscribed_year=1984, criteria=("(i)", "(iv)"), category="cultural",
                start_year=1238, start_year_source="test", wikidata=None)
    base.update(kw)
    return Place(id=id, **base)
