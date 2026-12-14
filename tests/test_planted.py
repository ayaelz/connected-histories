from connected_histories.domain.models import CheckResult, Verdict
from connected_histories.services.planted import mutate, name_pool, run_planted

STATE = {"text": "By 1279, the Great Khanate became the largest state, covering 10,560,314 square kilometers.",
         "kind": "largest_state", "value": {"year": 1279, "territory": "Great Khanate"}}
CORRIDOR = {"text": "In 2020, 3,375,095 people migrated from the Russian Federation to Ukraine.",
            "kind": "migration_corridor", "value": {"from": "Russian Federation", "to": "Ukraine", "year": 2020, "people": 3375095}}
OTHER = {**CORRIDOR, "value": {**CORRIDOR["value"], "to": "Kazakhstan"}}


def test_checked_number_changes_sentence_and_value_together():
    mutants = dict(mutate(CORRIDOR, {}))
    m = mutants["checked_number"]
    assert m["value"]["people"] == round(3375095 * 1.3)
    assert f"{round(3375095 * 1.3):,}" in m["text"] and "3,375,095" not in m["text"]


def test_checked_name_swaps_for_another_name_of_the_same_field():
    m = dict(mutate(CORRIDOR, name_pool([CORRIDOR, OTHER])))["checked_name"]
    assert "Kazakhstan" in m["text"] and m["value"]["to"] == "Kazakhstan"


def test_a_longer_form_of_the_same_name_is_not_an_error():
    short = {"text": "About 700,000 people taken from West Central Africa arrived.", "kind": "slave_flow",
             "value": {"from": "West Central Africa", "arrived": 700000}}
    long = {**short, "value": {**short["value"], "from": "West Central Africa and St. Helena"}}
    assert "checked_name" not in dict(mutate(short, name_pool([short, long])))


def test_unchecked_number_leaves_the_value_alone_and_skips_years():
    m = dict(mutate(STATE, {}))["unchecked_number"]
    assert m["value"] == STATE["value"]
    assert "1279" in m["text"] and "10,560,314" not in m["text"]


def test_a_checker_that_reads_only_the_value_misses_unchecked_numbers():
    def check(claim):  # passes whenever the tagged value is the original one
        ok = claim.value in (STATE["value"], CORRIDOR["value"])
        return CheckResult(claim, Verdict.SUPPORTED if ok else Verdict.CONTRADICTED, "")
    report = run_planted([STATE, CORRIDOR], check)
    assert report["summary"]["checked_number"]["catch_rate"] == 1.0
    assert report["summary"]["unchecked_number"]["catch_rate"] == 0.0
