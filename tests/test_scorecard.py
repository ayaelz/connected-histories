from connected_histories.services.scorecard import failure_mode, score


def test_failure_modes_come_from_the_checkers_reasons():
    assert failure_mode("supported", "anything") is None
    assert failure_mode("uncertain", "judge said supported but its quote is not in the cited source") == "quote not found in the source"
    assert failure_mode("uncertain", "the sentence also states '9,999', which no check reads") == "figure no check reads"
    assert failure_mode("contradicted", "COLDAT counts 12") == "contradicted by the data or source"
    assert failure_mode("uncertain", "something new") == "uncertain, other reason"


def test_score_counts_by_kind_and_rates():
    items = [{"kind": "a", "verdict": "supported", "reason": ""}, {"kind": "a", "verdict": "contradicted", "reason": "x"},
             {"kind": "b", "verdict": "uncertain", "reason": "the tagged value does not match the sentence"},
             {"kind": "b", "verdict": "unsupported", "reason": "y"}]
    r = score("t", "m", None, items)
    assert (r["items"], r["supported"], r["wrong"], r["uncertain"]) == (4, 1, 2, 1)
    assert r["wrong_rate"] == 0.5 and r["by_kind"]["a"] == {"supported": 1, "contradicted": 1}
    assert r["failure_modes"]["value does not match sentence"] == 1
