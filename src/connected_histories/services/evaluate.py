"""Eval runner: compares verifier verdicts with labelled expectations.

The number that matters most is the false-pass rate: how often a wrong claim comes back "supported".
Cases carry a "reviewed" flag; only human-reviewed labels count toward the headline numbers."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from ..adapters.serialize import claim_from_dict
from ..domain.models import Verdict
from ..ports import ClaimJudge, EvidenceSource, PlaceRepository
from .verify import Verifier


def load_cases(path: str | Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


class _NoJudge:
    def judge(self, claim, evidence):
        raise RuntimeError("relation cases need a judge; run with --live")


def run_eval(cases: list[dict], places: PlaceRepository, evidence: EvidenceSource,
             judge: ClaimJudge | None, colonial=None, map_names=None, story_data=None) -> dict:
    """Same verifier settings as the agent runs, so the test results describe the checker that judged them."""
    from ..domain.story_checks import check_story
    verifier = Verifier(places, evidence, judge or _NoJudge(), colonial, map_names)
    rows = []
    for case in cases:
        claim = claim_from_dict(case["claim"])
        got = check_story(claim, story_data) if case["set"] == "story" else verifier.check(claim)
        rows.append({"id": case["id"], "set": case["set"], "reviewed": case.get("reviewed", False),
                     "expected": case["expected"], "got": got.verdict.value, "reason": got.reason})
    return {"summary": {s: _summary([r for r in rows if r["set"] == s]) for s in sorted({r["set"] for r in rows})},
            "rows": rows}


def _summary(rows: list[dict]) -> dict:
    def stats(rs):
        wrong = [r for r in rs if r["expected"] in ("contradicted", "unsupported")]
        right = [r for r in rs if r["expected"] == "supported"]
        return {
            "cases": len(rs),
            "exact_match": round(sum(r["expected"] == r["got"] for r in rs) / len(rs), 3) if rs else None,
            # wrong claims that the verifier let through
            "false_pass_rate": round(sum(r["got"] == "supported" for r in wrong) / len(wrong), 3) if wrong else None,
            # true claims the verifier failed to confirm
            "false_alarm_rate": round(sum(r["got"] != "supported" for r in right) / len(right), 3) if right else None,
            "confusion": dict(Counter(f"{r['expected']}->{r['got']}" for r in rs)),
        }
    return {"reviewed": stats([r for r in rows if r["reviewed"]]),
            "all_including_unreviewed": stats(rows)}


__all__ = ["load_cases", "run_eval", "Verdict"]
