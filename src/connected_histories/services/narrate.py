"""The story writer: for each chapter, the agent writes captions as claims, and each claim is checked.

Facts on record go to domain/story_checks.py (no AI). Context sentences go to the AI judge with the chapter's
Wikipedia articles, under the same rule as elsewhere: its quote must be found word for word, or the verdict is
"uncertain". Kinds meant for linking places cannot be checked here and are "uncertain".
"""
from __future__ import annotations

from ..domain.models import claim_from_dict
from ..domain.models import CheckResult, Claim, ClaimKind, Verdict
from ..domain.story_checks import StoryData, check_story
from .verify import quote_is_grounded

import re

# A context sentence must not carry a figure: figures are checked against the datasets, never against Wikipedia text.
# A sentence that does is routed nowhere and marked uncertain, so a true figure is not called "unsupported" because
# an article does not repeat it (the first ideas run: "the number of thinkers on the map increased from 219 to 320").
FIGURE_RE = re.compile(r"\d[\d,]*\s*(?:%|percent|per cent|thousand|million|billion|thinkers|people|countries|colonies|"
                       r"enslaved|migrants|times|voyages|states|km)|\b(?:increased|decreased|rose|fell|grew|dropped|doubled)\s+from\s+\d[\d,]*\s+to\s+\d|\d{1,3}(?:,\d{3})+", re.I)


class StoryVerifier:
    def __init__(self, data: StoryData, articles_source, judge):
        self._data, self._articles, self._judge = data, articles_source, judge

    def check(self, claim: Claim, chapter: dict) -> CheckResult:
        if claim.kind.story:
            return check_story(claim, self._data)
        if claim.kind is not ClaimKind.RELATION:
            return CheckResult(claim, Verdict.UNCERTAIN, f"a {claim.kind.value} claim needs a place, and story sentences have none")
        m = FIGURE_RE.search(claim.text)
        if m:
            return CheckResult(claim, Verdict.UNCERTAIN, f"states a figure ({m.group(0).strip()!r}) but was tagged as a context sentence; "
                               "figures are checked against the datasets, so it needs a figure's claim kind")
        evidence = [e for t in chapter["articles"] for e in self._articles.evidence_for_title(t)]
        if not evidence:
            return CheckResult(claim, Verdict.UNCERTAIN, "no source text retrieved for " + ", ".join(chapter["articles"]))
        j = self._judge.judge(claim, evidence)
        if j.verdict in (Verdict.SUPPORTED, Verdict.CONTRADICTED):
            if not quote_is_grounded(j.quote, evidence, j.source):
                return CheckResult(claim, Verdict.UNCERTAIN, f"judge said {j.verdict.value} but its quote is not in the cited source")
            from ..domain.models import Evidence
            return CheckResult(claim, j.verdict, j.reason, (Evidence(j.source, j.quote),))
        return CheckResult(claim, j.verdict, j.reason)


def narrate(chapters: list[dict], writer, verifier: StoryVerifier) -> list[dict]:
    out = []
    for ch in chapters:
        try:
            drafts = writer.write(ch)
            error = None
        except Exception as e:  # an unreadable answer leaves the chapter without captions, and says why
            drafts, error = [], f"{type(e).__name__}: {e}"
        sentences = []
        for d in drafts:
            d = {"text": d.get("text", ""), "kind": d.get("kind", "relation"), "place_ids": [], "value": d.get("value")}
            claim = claim_from_dict(d)
            r = verifier.check(claim, ch)
            sentences.append({"text": claim.text, "kind": claim.kind.value, "value": claim.value, "verdict": r.verdict.value,
                              "reason": r.reason, "evidence": [{"source": e.source, "quote": e.quote} for e in r.evidence]})
        notes = list(getattr(writer, "notes", []) or [])
        out.append({"id": ch["id"], "sentences": sentences, **({"error": error} if error else {}),
                    **({"notes": notes} if notes else {})})
    return out


def recheck(doc: dict, chapters: list[dict], verifier: StoryVerifier) -> list[dict]:
    """Check sentences the agent already wrote again, with the current verifier, without asking the model to write."""
    by_id = {c["id"]: c for c in chapters}
    out = []
    for c in doc["chapters"]:
        ch = by_id.get(c["id"])
        if ch is None:
            continue  # a chapter the story no longer has (the ideas chapter was removed, D63)
        sentences = []
        for s in c["sentences"]:
            claim = claim_from_dict({"text": s["text"], "kind": s["kind"], "place_ids": [], "value": s["value"]})
            r = verifier.check(claim, ch) if ch else None
            sentences.append({**s, **({"verdict": r.verdict.value, "reason": r.reason,
                              "evidence": [{"source": e.source, "quote": e.quote} for e in r.evidence]} if r else {})})
        out.append({**c, "sentences": sentences})
    return out
