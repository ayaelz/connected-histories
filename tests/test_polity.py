"""Border-timeline checks and the shared-ruler signal behind the shortlist."""
from connected_histories.domain.checks import check_structured, polity_at, shared_polities
from connected_histories.domain.models import Claim, ClaimKind as K, Verdict as V
from connected_histories.services.propose import candidates
from fakes import place

# timelines list a row only where the polity changes: (snapshot year, name, ruling power, precision)
BUKHARA = place("bukhara", countries=("Uzbekistan",), lat=39.77, lon=64.42, criteria=("(ii)",), polities=(
    (-500, "Achaemenid Empire", "Achaemenid Empire", 1), (-323, "Empire of Alexander", "Empire of Alexander", 1),
    (1878, "Russian Empire", "Russian Empire", 3), (1920, "USSR", "USSR", 3), (1994, "Uzbekistan", "Uzbekistan", 3)))
PERSEPOLIS = place("persepolis", countries=("Iran",), lat=29.93, lon=52.89, criteria=("(i)",), polities=(
    (-3000, "Elam", "Elam", 1), (-500, "Achaemenid Empire", "Achaemenid Empire", 1),
    (-323, "Empire of Alexander", "Empire of Alexander", 1), (-300, "Seleucid Kingdom", "Seleucid Kingdom", 1)))
P = {p.id: p for p in (BUKHARA, PERSEPOLIS)}

def claim(polity, year, pid="bukhara"):
    return Claim("t", K.POLITY, (pid,), {"polity": polity, "year": year})

def test_row_in_force_carries_forward_until_the_next_change():
    row, gap = polity_at(BUKHARA, 1960)
    assert row[1] == "USSR" and gap == 0
    assert polity_at(BUKHARA, -600) == (None, None)

# the 1945 map (in force in 1950) has a territory called "Ottoman Empire"? No: it names the states on that map
MAP = {1945: frozenset({"ussr", "turkey", "iran"}), 1938: frozenset({"ussr", "turkey"})}

def test_polity_claims():
    assert check_structured(claim("USSR", 1950), P).verdict is V.SUPPORTED
    assert check_structured(claim("ussr", 1938), P).verdict is V.SUPPORTED          # case-insensitive
    assert check_structured(claim("Turkey", 1950), P, map_names=MAP).verdict is V.CONTRADICTED  # on the map, elsewhere
    assert check_structured(claim("Seleucid Kingdom", -450), P).verdict is V.UNCERTAIN  # approximate borders

def test_a_name_the_map_does_not_use_is_uncertain_not_contradicted():
    r = check_structured(claim("Soviet Union", 1950), P, map_names=MAP)
    assert r.verdict is V.UNCERTAIN and "no territory named" in r.reason
    assert check_structured(claim("Turkey", 1950), P).verdict is V.UNCERTAIN  # without map names nothing is contradicted

def test_far_from_any_snapshot_is_uncertain_even_when_names_match():
    # nearest snapshots to 1250 are 1200 and 1279, so this stays decidable; 2000 snapshots run out at 2000
    assert check_structured(claim("Uzbekistan", 2200), P).verdict is V.UNCERTAIN

def test_shared_rulers_are_found_per_snapshot():
    assert [n for _, n in shared_polities(BUKHARA, PERSEPOLIS)] == ["Achaemenid Empire", "Empire of Alexander"]

def test_shortlist_ranks_shared_rulers_first_and_adds_living_heritage_by_country():
    near = place("near", lat=39.8, lon=70.0, criteria=("(x)",), countries=("Uzbekistan",))  # about 480 km
    ich = place("ich-1", kind="intangible", lat=None, lon=None, countries=("Uzbekistan",), criteria=())
    ich_other = place("ich-2", kind="intangible", lat=None, lon=None, countries=("Peru",), criteria=())
    got = [p.id for p in candidates(BUKHARA, [BUKHARA, near, PERSEPOLIS, ich, ich_other])]
    assert got == ["persepolis", "near", "ich-1"]
