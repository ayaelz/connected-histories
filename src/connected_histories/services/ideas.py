"""The agent reads each idea's Wikipedia article; every item it returns is checked before it reaches the map.

Rules for each item (origin, a place it spread to, an event that shaped it, an event it shaped):
1. its quote must appear word for word in the article (case and spacing ignored), else "uncertain";
2. the quote must name the place or event (one of its words of 4 or more letters), else "uncertain";
3. a year must be written in the quote, else the year is dropped;
4. an event is matched by name to the Wikidata events; when it matches and both years are known, a gap of more than
   one year is "contradicted"; the Wikidata place and year are used on the map;
5. a place is placed through the project gazetteer, then Wikidata; an item that cannot be placed is listed, not drawn.
Otherwise the item is "supported": the article says it, in the quoted words.
"""
from __future__ import annotations

import re
import time
import urllib.parse

from ..domain.models import Evidence
from .verify import _norm

SECTIONS = (("origin", "place"), ("spread", "place"), ("shaped_by", "event"), ("shaped", "event"))
STOP = {"the", "and", "of", "in", "on", "to", "a", "an", "for", "with", "from", "by", "at", "its", "his", "her", "their"}


def _years_in(text: str) -> set[int]:
    out = set()
    for n, era in re.findall(r"(\d{1,4})\s*(BCE|BC|CE|AD)?", text):
        y = int(n)
        out.add(-y if era in ("BCE", "BC") else y)
    # "the 4th century", "the 9th and 10th centuries", "the 6th-5th centuries BCE"
    for run, era in re.findall(r"((?:\d{1,2}(?:st|nd|rd|th)\s*(?:,|and|or|to|–|-)?\s*)+)[- ]?centur(?:y|ies)\s*(BCE|BC)?", text):
        for c in re.findall(r"(\d{1,2})(?:st|nd|rd|th)", run):
            n = int(c)  # the 4th century is 301 to 400; the 6th century BCE is 600 to 501 BCE
            out |= set(range(-n * 100, -(n - 1) * 100)) if era else set(range((n - 1) * 100 + 1, n * 100 + 1))
    return out


def _names_it(name: str, quote: str) -> bool:
    words = [w for w in re.findall(r"[\w'-]+", name.casefold()) if len(w) >= 4 and w not in STOP] or [name.casefold()]
    q = quote.casefold()
    return any(w in q or w.rstrip("s") in q for w in words)


def check_item(item: dict, kind: str, article: Evidence, events_by_name: dict, geo) -> dict:
    name = str(item.get(kind) or "").strip()
    quote = str(item.get("quote") or "").strip()
    year = item.get("year")
    try:
        year = int(year) if year not in (None, "") else None
    except (TypeError, ValueError):
        year = None
    out = {kind: name, "quote": quote, "source": article.source, "year": None, "at": None}  # "at": where it is drawn
    if not name or not quote:
        return {**out, "verdict": "uncertain", "reason": f"the agent gave no {kind} or no quote"}
    if _norm(quote) not in _norm(article.quote):
        return {**out, "verdict": "uncertain", "reason": "the quote is not in the article"}
    if not _names_it(name, quote):
        return {**out, "verdict": "uncertain", "reason": f"the quote does not name {name!r}"}
    if year is not None and year in _years_in(quote):
        out["year"] = year
    reason = "the article states it, in the quoted words"
    if kind == "event":
        hit = events_by_name.get(name.casefold())
        if hit:
            out["wikidata"] = hit["id"]
            if hit.get("lat") is not None:
                out["at"] = {"name": name, "lon": hit["lon"], "lat": hit["lat"], "source": f"Wikidata {hit['id']}"}
            if out["year"] is not None and abs(out["year"] - hit["from"]) > 1:
                return {**out, "verdict": "contradicted", "reason": f"Wikidata dates {hit['name']} to {hit['from']}, not {out['year']}"}
            out["year"] = out["year"] if out["year"] is not None else hit["from"]
            reason += f"; matched to Wikidata ({hit['from']})"
    else:
        out["at"] = geo.find(name) if geo else None
        if out["at"] is None:
            reason += "; the place could not be located, so it is listed, not drawn"
    return {**out, "verdict": "supported", "reason": reason}


def read_ideas(ideas: list[dict], reader, articles, events_by_name: dict, geo, max_chars: int = 9000) -> list[dict]:
    out = []
    for idea in ideas:
        title = (idea.get("wikipedia") or "").rsplit("/", 1)[-1].replace("_", " ")
        row = {"id": idea["id"], "name": idea["name"]}
        try:
            ev = articles.evidence_for_title(urllib.parse.unquote(title), max_chars=max_chars) if title else []
            if not ev and title:  # Wikipedia sometimes refuses a burst of requests; one more try after a pause
                time.sleep(5)
                ev = articles.evidence_for_title(urllib.parse.unquote(title), max_chars=max_chars)
            if not ev:
                out.append({**row, "error": "no Wikipedia text"}); continue
            got = reader.read(idea["name"], ev[0].quote)
            for sec, kind in SECTIONS:
                items = got.get(sec) or []
                items = [items] if isinstance(items, dict) else items
                row[sec] = [check_item(x, kind, ev[0], events_by_name, geo) for x in items if isinstance(x, dict)][:4]
        except Exception as e:  # one idea failing must not stop the run
            row["error"] = f"{type(e).__name__}: {e}"
        out.append(row)
    return out
