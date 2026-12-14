"""Planted errors: take sentences the checker passed, plant one known error in each, and see whether it is caught.

A wrong sentence that still comes back "supported" is a false pass. The cases with known answers (evals/) measure
the rules one by one; this measures them on the sentences the agent actually writes, with the errors a writer makes:

- checked_number  a figure the check reads is changed, in the sentence and in its tagged value alike;
- checked_name    a name the check reads (state, ruler, country, region) is swapped for another of the same field;
- unchecked_number a figure in the sentence that the tagged value does not carry is changed, and nothing else.

Every mutant should come back other than "supported". The catch rate is reported per error type.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Callable, Iterable

from ..domain.models import CheckResult, claim_from_dict

CHECKED_NUMBER_FIELDS = ("count", "people", "arrived", "times", "influences")
CHECKED_NAME_FIELDS = ("territory", "ruler", "from", "to", "thinker", "influencer", "event", "idea")
NUMBER_RE = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?![\w])")


def _as_number(token: str) -> float:
    return float(token.replace(",", ""))


def _format_like(original: str, value: float) -> str:
    if "," in original:
        return f"{round(value):,}"
    if "." in original:
        return f"{value:.1f}"
    return str(round(value))


def _value_numbers(value: dict) -> list[float]:
    out = []
    for v in value.values():
        try:
            out.append(abs(float(str(v).replace(",", ""))))
        except (TypeError, ValueError):
            continue
    return out


def _covered(n: float, by: list[float]) -> bool:
    return any(n == m or (m and abs(n - m) / m <= 0.01) for m in by)


def _replace_number(text: str, old: float, new: float) -> str | None:
    for m in NUMBER_RE.finditer(text):
        if _as_number(m.group(1)) == old:
            return text[: m.start(1)] + _format_like(m.group(1), new) + text[m.end(1):]
    return None


def _bump(field: str, n: float) -> float:
    """A wrong figure, clearly outside rounding: counts move by 3, numbers of people by 30%."""
    return n + 3 if field in ("count", "times", "influences") else round(n * 1.3)


def mutate(sentence: dict, names: dict[tuple[str, str], list[str]]) -> Iterable[tuple[str, dict]]:
    """Yields (error type, mutant) for one sentence; a type that does not apply is skipped."""
    text, kind, value = sentence["text"], sentence["kind"], dict(sentence.get("value") or {})

    for field in CHECKED_NUMBER_FIELDS:
        if field in value:
            old = abs(float(str(value[field]).replace(",", "")))
            new = _bump(field, old)
            t = _replace_number(text, old, new)
            if t:
                yield "checked_number", {"text": t, "kind": kind, "value": {**value, field: new}}
            break

    for field in CHECKED_NAME_FIELDS:
        old = value.get(field)
        if not isinstance(old, str):
            continue
        # a longer or shorter form of the same name is not an error ("West Central Africa and St. Helena")
        others = [x for x in names.get((kind, field), [])
                  if old.casefold() not in x.casefold() and x.casefold() not in old.casefold()]
        hit = re.search(re.escape(old), text, re.I)
        if others and hit:
            new = others[0]
            yield "checked_name", {"text": text[: hit.start()] + new + text[hit.end():], "kind": kind,
                                   "value": {**value, field: new}}
            break

    checked = _value_numbers(value)
    for m in NUMBER_RE.finditer(text):
        n = _as_number(m.group(1))
        if n >= 10 and not _covered(n, checked) and not _is_year_like(n, text, m):
            t = text[: m.start(1)] + _format_like(m.group(1), n * 1.5) + text[m.end(1):]
            yield "unchecked_number", {"text": t, "kind": kind, "value": value}
            break


def _is_year_like(n: float, text: str, m: re.Match) -> bool:
    """A year (or decade) is context, not a figure: "in 1990", "the 1790s", "500 BCE"."""
    after = text[m.end(1): m.end(1) + 5]
    return n.is_integer() and 100 <= n <= 2100 and "," not in m.group(1) and not re.match(r"\s*(million|billion|km|square|people|%)", after)


def name_pool(sentences: list[dict]) -> dict[tuple[str, str], list[str]]:
    pool: dict[tuple[str, str], list[str]] = {}
    for s in sentences:
        for field in CHECKED_NAME_FIELDS:
            x = (s.get("value") or {}).get(field)
            if isinstance(x, str) and x not in pool.setdefault((s["kind"], field), []):
                pool[(s["kind"], field)].append(x)
    return pool


def run_planted(base: list[dict], check: Callable) -> dict:
    """base: supported sentences, each {text, kind, value, origin}. check: claim -> CheckResult, the story checker."""
    names = name_pool(base)
    rows = []
    for s in base:
        for error, mutant in mutate(s, names):
            r: CheckResult = check(claim_from_dict({**mutant, "place_ids": []}))
            rows.append({"error": error, "origin": s.get("origin", ""), "kind": s["kind"], "original": s["text"],
                         "mutant": mutant["text"], "value": mutant["value"], "got": r.verdict.value,
                         "caught": r.verdict.value != "supported", "reason": r.reason})
    summary = {}
    for error in ("checked_number", "checked_name", "unchecked_number"):
        rs = [r for r in rows if r["error"] == error]
        summary[error] = {"mutants": len(rs), "caught": sum(r["caught"] for r in rs),
                          "catch_rate": round(sum(r["caught"] for r in rs) / len(rs), 3) if rs else None,
                          "verdicts": dict(Counter(r["got"] for r in rs))}
    return {"summary": summary, "base_sentences": len(base), "rows": rows}
