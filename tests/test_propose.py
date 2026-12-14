from connected_histories.domain.models import Claim, ClaimKind as K, Connection
from connected_histories.services.propose import ProposeConnections, candidates
from fakes import MemoryPlaces, ScriptedProposer, place

ANCHOR = place("a", criteria=("(ii)", "(iii)"), lat=0, lon=0)
SHARED_FAR = place("far", criteria=("(ii)",), lat=0, lon=100)
NEAR = place("near", criteria=("(x)",), lat=0, lon=5)  # about 550 km: past the 300 km floor
UNRELATED_FAR = place("nope", criteria=("(x)",), lat=0, lon=120)

def test_shared_criteria_rank_above_distance_and_unrelated_far_places_are_dropped():
    got = [p.id for p in candidates(ANCHOR, [ANCHOR, NEAR, SHARED_FAR, UNRELATED_FAR])]
    assert got == ["far", "near"]

def test_proposals_outside_the_shortlist_are_discarded():
    good = Connection("a", "near", "t", "s", (Claim("x", K.RELATION, ("a", "near")),))
    invented = Connection("a", "atlantis", "t", "s")
    sneaky = Connection("a", "near", "t", "s", (Claim("x", K.RELATION, ("a", "nope")),))
    svc = ProposeConnections(MemoryPlaces(ANCHOR, NEAR, SHARED_FAR, UNRELATED_FAR), ScriptedProposer([good, invented, sneaky]))
    assert svc.run("a") == [good]


def test_close_neighbours_are_left_out_of_the_shortlist():
    next_door = place("next", criteria=("(ii)",), lat=0, lon=1)  # about 110 km
    assert [p.id for p in candidates(ANCHOR, [ANCHOR, next_door, SHARED_FAR])] == ["far"]
