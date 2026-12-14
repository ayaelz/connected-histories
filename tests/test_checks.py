"""Unit tests for the deterministic record checks (domain layer, no I/O)."""
import pytest
from connected_histories.domain.checks import check_structured, haversine_km
from connected_histories.domain.models import Claim, ClaimKind as K, Verdict as V
from fakes import place

A = place("alhambra")
B = place("cordoba", lat=37.88, lon=-4.78, start_year=785)
P = {p.id: p for p in (A, B)}

def c(kind, value, *ids): return Claim("t", kind, ids or ("alhambra",), value)

@pytest.mark.parametrize("claim,expected", [
    (c(K.COUNTRY, "spain"), V.SUPPORTED),            # case-insensitive
    (c(K.COUNTRY, "Portugal"), V.CONTRADICTED),
    (c(K.CRITERION, "(iv)"), V.SUPPORTED),
    (c(K.CRITERION, "iv"), V.SUPPORTED),             # with or without brackets
    (c(K.CRITERION, "vii"), V.CONTRADICTED),
    (c(K.CATEGORY, "Cultural"), V.SUPPORTED),
    (c(K.INSCRIBED_YEAR, 1984), V.SUPPORTED),
    (c(K.INSCRIBED_YEAR, 1985), V.CONTRADICTED),     # inscription years are exact
    (c(K.START_YEAR, 1250), V.SUPPORTED),            # within 25 years
    (c(K.START_YEAR, 1300), V.UNCERTAIN),            # 62 years: dates are approximate
    (c(K.START_YEAR, 1700), V.CONTRADICTED),
])
def test_record_checks(claim, expected):
    assert check_structured(claim, P).verdict is expected

def test_missing_field_is_unsupported_not_contradicted():
    p = place("x", start_year=None, countries=())
    assert check_structured(c(K.START_YEAR, 1200, "x"), {"x": p}).verdict is V.UNSUPPORTED
    assert check_structured(c(K.COUNTRY, "Spain", "x"), {"x": p}).verdict is V.UNSUPPORTED

def test_unknown_place_is_unsupported():
    assert check_structured(c(K.COUNTRY, "Spain", "nowhere"), P).verdict is V.UNSUPPORTED

def test_distance_uses_ten_percent_tolerance():
    d = haversine_km(A, B)
    assert check_structured(c(K.DISTANCE_KM, d * 1.08, "alhambra", "cordoba"), P).verdict is V.SUPPORTED
    assert check_structured(c(K.DISTANCE_KM, d * 1.2, "alhambra", "cordoba"), P).verdict is V.CONTRADICTED

def test_supported_results_carry_evidence():
    r = check_structured(c(K.COUNTRY, "Spain"), P)
    assert r.evidence and "Spain" in r.evidence[0].quote

def test_relation_claims_are_rejected_here():
    with pytest.raises(ValueError):
        check_structured(c(K.RELATION, None), P)


def test_claim_about_two_places_must_hold_for_both():
    madrid = place("madrid", countries=("Spain",)); lisbon = place("lisbon", countries=("Portugal",))
    P2 = {"madrid": madrid, "lisbon": lisbon}
    both = Claim("Both are in Spain", K.COUNTRY, ("madrid", "lisbon"), "Spain")
    assert check_structured(both, P2).verdict is V.CONTRADICTED
    assert check_structured(Claim("Both in Iberia", K.COUNTRY, ("madrid", "lisbon"), ["Spain", "Portugal"]), P2).verdict is V.SUPPORTED


def test_country_list_value_means_one_of():
    assert check_structured(c(K.COUNTRY, ["Uzbekistan", "Spain"]), P).verdict is V.SUPPORTED


# ---------------- ruled_from (COLDAT) ----------------
from connected_histories.domain.models import ColonialRule as _CR, Claim, ClaimKind, Place, Verdict

_COL = {"mexico": (_CR("Mexico", "spain", 1521, 1821, 1520, 1821),),
        "india": (_CR("India", "britain", 1857, 1947, 1800, 1947),)}


def _ruled(place_ids, ruler, year):
    return Claim(f"ruled from {ruler} in {year}", ClaimKind.RULED_FROM, tuple(place_ids), {"ruler": ruler, "year": year})


def _p(pid, countries):
    return Place(pid, "world_heritage", pid, tuple(countries), 0.0, 0.0)


def test_ruled_from_inside_the_dates_is_supported():
    r = check_structured(_ruled(["a"], "Spain", 1700), {"a": _p("a", ["Mexico"])}, _COL)
    assert r.verdict is Verdict.SUPPORTED and r.evidence


def test_ruled_from_far_outside_the_dates_is_contradicted():
    assert check_structured(_ruled(["a"], "Spanish Empire", 1900), {"a": _p("a", ["Mexico"])}, _COL).verdict is Verdict.CONTRADICTED


def test_ruled_from_near_an_edge_is_uncertain():
    assert check_structured(_ruled(["a"], "Britain", 1850), {"a": _p("a", ["India"])}, _COL).verdict is Verdict.UNCERTAIN


def test_ruled_from_with_no_recorded_rule_is_unsupported_not_contradicted():
    assert check_structured(_ruled(["a"], "France", 1700), {"a": _p("a", ["Mexico"])}, _COL).verdict is Verdict.UNSUPPORTED


def test_ruled_from_a_power_outside_coldat_is_uncertain():
    r = check_structured(_ruled(["a"], "Ottoman Empire", 1700), {"a": _p("a", ["Mexico"])}, _COL)
    assert r.verdict is Verdict.UNCERTAIN and "outside COLDAT" in r.reason


def test_ruled_from_without_data_is_uncertain():
    assert check_structured(_ruled(["a"], "Spain", 1700), {"a": _p("a", ["Mexico"])}).verdict is Verdict.UNCERTAIN


def test_ruled_from_for_two_places_needs_both():
    places = {"a": _p("a", ["Mexico"]), "b": _p("b", ["India"])}
    assert check_structured(_ruled(["a", "b"], "Spain", 1700), places, _COL).verdict is not Verdict.SUPPORTED


# ---------------- values a model writes in the wrong form ----------------
from connected_histories.adapters.serialize import claim_from_dict as _cfd


def test_a_compound_criterion_is_uncertain_not_contradicted():
    c = Claim("criteria", ClaimKind.CRITERION, ("a",), "(i), (iii) for A; (iv) for B")
    assert check_structured(c, {"a": _p("a", ["France"])}).verdict is Verdict.UNCERTAIN


def test_an_unreadable_year_is_uncertain():
    c = Claim("year", ClaimKind.INSCRIBED_YEAR, ("a",), "around 1990")
    r = check_structured(c, {"a": _p("a", ["France"])})
    assert r.verdict is Verdict.UNCERTAIN and "expected form" in r.reason


def test_an_unknown_claim_kind_is_kept_as_other_and_uncertain():
    c = _cfd({"text": "Representative List", "kind": "heritage_list", "place_ids": ["a"], "value": "x"})
    assert c.kind is ClaimKind.OTHER and c.text.startswith("heritage_list")
    assert check_structured(c, {"a": _p("a", ["France"])}).verdict is Verdict.UNCERTAIN
