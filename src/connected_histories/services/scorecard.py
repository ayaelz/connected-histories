"""Agent scorecard: what each agent task produced, and why its claims failed, from the verdicts the checker gave.

The eval cases measure the checker. This measures the agent: for every run it counts the checked items by claim kind
and verdict, and sorts every item that did not pass into a failure mode read from the checker's reason. A change to
a prompt or a model should move these numbers, so they are kept per run, with the model that produced them.
"""
from __future__ import annotations

import re
from collections import Counter

# Checked in order; the first that matches names the failure. Reasons are written by the checker, so they are stable.
FAILURE_MODES = (
    ("quote not found in the source", re.compile(r"quote is not in", re.I)),
    ("quote does not back the claim", re.compile(r"quote does not name", re.I)),
    ("wrong claim kind", re.compile(r"cannot test|tagged as a context sentence|needs a place|claim kind|kept as .other|no rule for this kind", re.I)),
    ("value does not match sentence", re.compile(r"tagged value does not match", re.I)),
    ("figure no check reads", re.compile(r"which no check reads", re.I)),
    ("name not in the data", re.compile(r"no state named|does not use|not on the map|outside COLDAT|no .* named|not in the data|matches no", re.I)),
    ("no source text", re.compile(r"no source text|could not be retrieved", re.I)),
    ("malformed value", re.compile(r"not in the expected form|cannot read|could not read", re.I)),
)


def failure_mode(verdict: str, reason: str) -> str | None:
    if verdict == "supported":
        return None
    for name, rx in FAILURE_MODES:
        if rx.search(reason or ""):
            return name
    return {"contradicted": "contradicted by the data or source", "unsupported": "source does not back it"}.get(
        verdict, "uncertain, other reason")


def score(task: str, model: str | None, finished: str | None, items: list[dict], unit: str = "claims") -> dict:
    """items: {kind, verdict, reason}. Returns one scorecard row with its breakdowns."""
    verdicts = Counter(i["verdict"] for i in items)
    by_kind: dict[str, Counter] = {}
    for i in items:
        by_kind.setdefault(i["kind"], Counter())[i["verdict"]] += 1
    modes = Counter(m for i in items if (m := failure_mode(i["verdict"], i.get("reason", ""))))
    n = len(items)
    wrong = verdicts["contradicted"] + verdicts["unsupported"]
    return {"task": task, "model": model, "finished": finished, "unit": unit, "items": n,
            "supported": verdicts["supported"], "wrong": wrong, "uncertain": verdicts["uncertain"],
            "supported_rate": round(verdicts["supported"] / n, 3) if n else None,
            "wrong_rate": round(wrong / n, 3) if n else None,
            "by_kind": {k: dict(c) for k, c in sorted(by_kind.items())},
            "failure_modes": dict(modes.most_common())}
