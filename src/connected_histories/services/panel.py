"""A panel of two judges: a verdict stands only when both reach it on their own, each with a quote found in the source.

One model's blind spot gets through when it is the only reader. With two models from different families, a claim is
supported (or contradicted) only when both say so and both quotes are found word for word in the cited source; any
disagreement is "uncertain", with both verdicts in the reason. Every pair of verdicts is kept, so how often the
judges agree, and how each does alone, can be measured.
"""
from __future__ import annotations

from collections import Counter

from ..domain.models import Claim, Evidence, Judgment, Verdict
from ..ports import ClaimJudge
from .verify import quote_is_grounded

DECISIVE = (Verdict.SUPPORTED, Verdict.CONTRADICTED)


def grounded(j: Judgment, evidence: list[Evidence]) -> Judgment:
    """A decisive verdict whose quote is not in its cited source counts as uncertain, as in the single-judge rule."""
    if j.verdict in DECISIVE and not quote_is_grounded(j.quote, evidence, j.source):
        return Judgment(Verdict.UNCERTAIN, "", "", f"said {j.verdict.value} but its quote is not in the cited source")
    return j


class PanelJudge:
    def __init__(self, first: ClaimJudge, second: ClaimJudge, names: tuple[str, str] = ("first", "second")):
        self._judges, self.names = (first, second), names
        self.records: list[dict] = []

    def judge(self, claim: Claim, evidence: list[Evidence]) -> Judgment:
        a, b = (grounded(j.judge(claim, evidence), evidence) for j in self._judges)
        self.records.append({"claim": claim.text, self.names[0]: a.verdict.value, self.names[1]: b.verdict.value})
        if a.verdict == b.verdict:
            return Judgment(a.verdict, a.quote, a.source, f"both judges: {a.reason}")
        return Judgment(Verdict.UNCERTAIN, "", "", f"the judges disagree: {self.names[0]} said {a.verdict.value}, "
                        f"{self.names[1]} said {b.verdict.value}")


def cohen_kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Agreement beyond chance between two raters over the same items."""
    n = len(pairs)
    if not n:
        return None
    observed = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(ca[k] * cb[k] for k in ca) / (n * n)
    return round((observed - expected) / (1 - expected), 3) if expected < 1 else 1.0


def panel_report(records: list[dict], names: tuple[str, str], expected: dict[str, str] | None = None) -> dict:
    """Agreement between the judges and, where the right answer is known (claim text -> expected verdict), how each
    judge and the panel do on their own: false passes (a wrong claim called supported) and false alarms (a true claim
    not called supported)."""
    pairs = [(r[names[0]], r[names[1]]) for r in records]
    out = {"judged": len(pairs), "agreement": round(sum(a == b for a, b in pairs) / len(pairs), 3) if pairs else None,
           "kappa": cohen_kappa(pairs), "disagreements": dict(Counter(f"{a}/{b}" for a, b in pairs if a != b))}
    if expected:
        known = [r for r in records if r["claim"] in expected]
        for who in (*names, "panel"):
            def verdict(r):
                return r[who] if who != "panel" else (r[names[0]] if r[names[0]] == r[names[1]] else "uncertain")
            wrong = [r for r in known if expected[r["claim"]] in ("contradicted", "unsupported")]
            right = [r for r in known if expected[r["claim"]] == "supported"]
            out[who] = {"cases": len(known),
                        "false_pass_rate": round(sum(verdict(r) == "supported" for r in wrong) / len(wrong), 3) if wrong else None,
                        "false_alarm_rate": round(sum(verdict(r) != "supported" for r in right) / len(right), 3) if right else None,
                        "exact_match": round(sum(verdict(r) == expected[r["claim"]] for r in known) / len(known), 3) if known else None}
    return out
