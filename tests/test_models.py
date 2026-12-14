from connected_histories.domain.models import Verdict as V, aggregate

def test_any_contradiction_sinks_a_connection():
    assert aggregate([V.SUPPORTED, V.CONTRADICTED, V.SUPPORTED]) is V.CONTRADICTED

def test_supported_only_when_every_claim_is():
    assert aggregate([V.SUPPORTED, V.SUPPORTED]) is V.SUPPORTED
    assert aggregate([V.SUPPORTED, V.UNCERTAIN]) is V.UNCERTAIN
    assert aggregate([V.SUPPORTED, V.UNSUPPORTED, V.UNCERTAIN]) is V.UNSUPPORTED

def test_empty_connection_is_unsupported():
    assert aggregate([]) is V.UNSUPPORTED
