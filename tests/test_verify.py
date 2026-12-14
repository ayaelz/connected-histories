"""Service tests: the verifier with fake adapters."""
from connected_histories.domain.models import Claim, ClaimKind as K, Connection, Judgment, Verdict as V
from connected_histories.services.verify import Verifier, quote_is_grounded
from fakes import FixedEvidence, MemoryPlaces, ScriptedJudge, place

PLACES = MemoryPlaces(place("petra"), place("persepolis"))
TEXT = {"petra": "Petra is an ancient city in southern Jordan.", "persepolis": "Persepolis was the ceremonial capital of the Achaemenid Empire."}
REL = Claim("Persepolis was an Achaemenid capital.", K.RELATION, ("persepolis",))

def verifier(judgment, texts=TEXT):
    j = ScriptedJudge(judgment)
    return Verifier(PLACES, FixedEvidence(texts), j), j

def test_grounded_verdict_is_kept():
    v, _ = verifier(Judgment(V.SUPPORTED, "the ceremonial capital of the Achaemenid  Empire", "wiki:persepolis", "states it"))
    r = v.check(REL)
    assert r.verdict is V.SUPPORTED and r.evidence[0].source == "wiki:persepolis"

def test_invented_quote_is_downgraded():
    v, _ = verifier(Judgment(V.SUPPORTED, "Persepolis was built by Cyrus in 550 BC", "wiki:persepolis", "made up"))
    assert v.check(REL).verdict is V.UNCERTAIN

def test_quote_from_the_wrong_source_is_downgraded():
    v, _ = verifier(Judgment(V.SUPPORTED, "the ceremonial capital", "wiki:petra", "wrong source"))
    assert v.check(REL).verdict is V.UNCERTAIN

def test_no_retrieved_text_means_uncertain_without_asking_the_judge():
    v, j = verifier(Judgment(V.SUPPORTED, "x", "y", "z"), texts={})
    r = v.check(REL)
    assert r.verdict is V.UNCERTAIN and "no source text retrieved" in r.reason and j.calls == []

def test_judge_sees_evidence_for_every_place_in_the_claim():
    v, j = verifier(Judgment(V.UNSUPPORTED, "", "", "silent"))
    v.check(Claim("both are old", K.RELATION, ("petra", "persepolis")))
    assert {e.source for e in j.calls[0][1]} == {"wiki:petra", "wiki:persepolis"}

def test_structured_claims_skip_the_judge():
    v, j = verifier(Judgment(V.SUPPORTED, "x", "y", "z"))
    assert v.check(Claim("in Spain", K.COUNTRY, ("petra",), "Spain")).verdict is V.SUPPORTED and j.calls == []

def test_connection_verdict_follows_its_weakest_claim():
    v, _ = verifier(Judgment(V.SUPPORTED, "ceremonial capital", "wiki:persepolis", "ok"))
    conn = Connection("petra", "persepolis", "empires", "s", (REL, Claim("in Peru", K.COUNTRY, ("petra",), "Peru")))
    assert v.verify(conn).verdict is V.CONTRADICTED

def test_quote_matching_ignores_case_and_spacing_only():
    from connected_histories.domain.models import Evidence
    ev = [Evidence("s", "The Rose  City")]
    assert quote_is_grounded("the rose city", ev, "s")
    assert not quote_is_grounded("the rose town", ev, "s")
    assert not quote_is_grounded("", ev, "s")
