"""The structured eval set doubles as a regression test for the checker rules."""
from pathlib import Path
from connected_histories.adapters.json_repo import JsonPlaceRepository
from connected_histories.adapters.cases import load_cases
from connected_histories.services.evaluate import run_eval
from connected_histories.adapters.colonial import load_colonial_rule
from connected_histories.adapters.map_names import load_map_names
from fakes import FixedEvidence

ROOT = Path(__file__).resolve().parents[1]

def test_structured_eval_has_no_false_passes():
    report = run_eval(load_cases(ROOT / "evals/structured_cases.jsonl"),
                      JsonPlaceRepository(ROOT / "data/places.json"), FixedEvidence({}), None,
                      load_colonial_rule(ROOT / "data/colonial_rule.json"),
                      load_map_names(ROOT / "data/borders.json", ROOT / "data/polities.json"))
    s = report["summary"]["structured"]["reviewed"]
    assert s["false_pass_rate"] == 0.0
    assert s["exact_match"] == 1.0, [r for r in report["rows"] if r["expected"] != r["got"]]
