from connected_histories.domain.models import Claim, ClaimKind, Evidence, Judgment, Verdict
from connected_histories.services.panel import PanelJudge, cohen_kappa, panel_report

EV = [Evidence("wiki", "Petra was the capital of the Nabataeans.")]
CLAIM = Claim("Petra was the Nabataean capital.", ClaimKind.RELATION, ("whs-1",))


class Fixed:
    def __init__(self, verdict, quote="Petra was the capital of the Nabataeans.", source="wiki"):
        self.j = Judgment(verdict, quote, source, "because")

    def judge(self, claim, evidence):
        return self.j


def test_both_judges_agree_with_grounded_quotes():
    j = PanelJudge(Fixed(Verdict.SUPPORTED), Fixed(Verdict.SUPPORTED), ("a", "b")).judge(CLAIM, EV)
    assert j.verdict is Verdict.SUPPORTED and j.quote


def test_disagreement_is_uncertain_and_names_both():
    j = PanelJudge(Fixed(Verdict.SUPPORTED), Fixed(Verdict.UNSUPPORTED, ""), ("a", "b")).judge(CLAIM, EV)
    assert j.verdict is Verdict.UNCERTAIN and "a said supported" in j.reason and "b said unsupported" in j.reason


def test_an_invented_quote_breaks_agreement():
    panel = PanelJudge(Fixed(Verdict.SUPPORTED), Fixed(Verdict.SUPPORTED, quote="Petra was built by Rome."), ("a", "b"))
    assert panel.judge(CLAIM, EV).verdict is Verdict.UNCERTAIN
    assert panel.records == [{"claim": CLAIM.text, "a": "supported", "b": "uncertain"}]


def test_kappa_and_per_judge_rates():
    assert cohen_kappa([("s", "s"), ("u", "u")]) == 1.0
    assert cohen_kappa([("s", "u"), ("u", "s")]) == -1.0
    records = [{"claim": "true", "a": "supported", "b": "supported"},
               {"claim": "false", "a": "supported", "b": "unsupported"}]
    r = panel_report(records, ("a", "b"), {"true": "supported", "false": "unsupported"})
    assert r["agreement"] == 0.5
    assert r["a"]["false_pass_rate"] == 1.0 and r["b"]["false_pass_rate"] == 0.0 and r["panel"]["false_pass_rate"] == 0.0
