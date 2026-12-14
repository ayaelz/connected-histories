"""The agent reads Wikipedia articles on how each religion spread; every step it returns is checked before the map
shows it.

The agent reads each article in parts (CHUNK characters at paragraph breaks, at most MAX_PARTS parts) and returns, for
each part, steps: a place the religion reached, when, how (from HOW) and a quote copied from the part.

Rules for each step:
1. the quote must appear word for word in the part (case and spacing ignored), else "uncertain";
2. the quote must name the place (one of its words of 4 or more letters), else "uncertain";
3. a year must be written in the quote, else the year is dropped;
4. each "how" is kept only when the quote has one of its words (KEYWORDS); the others are listed as not stated;
5. the place is located through the project gazetteer, then Wikidata; a step that cannot be located is listed, not drawn.
Otherwise the step is "supported": the article says it, in the quoted words. Whether the place was under colonial rule
in that year is worked out in the viewer from COLDAT, not by the agent.
"""
from __future__ import annotations

import re
import time

from .ideas import _names_it, _years_in
from .verify import _norm

# religion -> Wikipedia articles about how it spread
RELIGIONS = {
    "Christianity": ["Spread of Christianity", "Christian mission"],
    "Islam": ["Spread of Islam"],
    "Buddhism": ["Silk Road transmission of Buddhism", "History of Buddhism"],
    "Hinduism": ["Hinduism in Southeast Asia", "Hinduism by country"],
    "Judaism": ["Jewish diaspora"],
    "Sikhism": ["Sikh diaspora"],
}
HOW = ["trade", "conquest", "missionaries", "colonial rule", "migration", "rulers' conversion"]
# a "how" stands only when the quote itself uses one of these words (case ignored); a trailing * matches any ending
KEYWORDS = {
    "trade": ["trade*", "trading", "trader*", "merchant*", "commerc*", "caravan*", "silk road", "port", "ports", "sea route*", "maritime"],
    "conquest": ["conquest*", "conquer*", "invasion*", "invad*", "army", "armies", "campaign*", "siege*", "captur*", "war", "wars"],
    "missionaries": ["mission*", "monk*", "preach*", "evangel*", "sufi*", "apostle*", "priest*", "jesuit*", "friar*", "convert*"],
    "colonial rule": ["colon*", "empire*", "imperial*", "settler*", "protectorate*"],
    "migration": ["migra*", "immigra*", "emigra*", "settle*", "diaspora*", "refugee*", "exile*", "fled", "expel*", "deport*"],
    "rulers' conversion": ["king", "kings", "queen", "ruler*", "emperor*", "sultan*", "khan", "khans", "prince*", "court", "dynast*", "state religion", "official religion"],
}
PATTERNS = {h: [re.compile(r"\b" + re.escape(k.rstrip("*")) + ("" if k.endswith("*") else r"\b")) for k in ks] for h, ks in KEYWORDS.items()}
CHUNK, MAX_PARTS = 8000, 8


def parts_of(text: str, size: int = CHUNK, most: int = MAX_PARTS) -> list[str]:
    """The article in parts of about `size` characters, cut at paragraph breaks."""
    out, cur = [], ""
    for para in text.split("\n"):
        if len(cur) + len(para) + 1 > size and cur:
            out.append(cur); cur = ""
        cur += para + "\n"
    if cur.strip():
        out.append(cur)
    return [p for p in out if p.strip()][:most]


def year_value(v) -> int | None:
    """A year from the model: a number, or text such as "1860s" (1860) or "11th century" / "11th" (1001); BCE negative."""
    if isinstance(v, bool) or v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return int(v)
    t = str(v).strip()
    neg = bool(re.search(r"\bBC", t, re.I)) or t.startswith("-")
    m = re.match(r"-?(\d+)\s*(s|st|nd|rd|th)?\b", t)
    if not m:
        return None
    n = int(m.group(1))
    if m.group(2) and m.group(2) != "s":       # an ordinal is a century
        return -(n * 100) if neg else (n - 1) * 100 + 1
    return -n if neg else n


def how_supported(how: list, quote: str) -> tuple[list[str], list[str]]:
    q = quote.casefold()
    kept, dropped = [], []
    for h in how if isinstance(how, list) else [how]:
        h = str(h).strip().casefold()
        if h not in KEYWORDS:
            continue
        (kept if any(p.search(q) for p in PATTERNS[h]) else dropped).append(h)
    return kept, dropped


def check_step(step: dict, part: str, source: str, geo) -> dict:
    place = str(step.get("place") or "").strip()
    quote = str(step.get("quote") or "").strip()
    year = year_value(step.get("year"))
    out = {"place": place, "quote": quote, "source": source, "year": None, "how": [], "how_not_in_quote": [], "at": None}
    if not place or not quote:
        return {**out, "verdict": "uncertain", "reason": "the agent gave no place or no quote"}
    if _norm(quote) not in _norm(part):
        return {**out, "verdict": "uncertain", "reason": "the quote is not in the article"}
    if not _names_it(place, quote):
        return {**out, "verdict": "uncertain", "reason": f"the quote does not name {place!r}"}
    if year is not None and year in _years_in(quote):
        out["year"] = year
    out["how"], out["how_not_in_quote"] = how_supported(step.get("how") or [], quote)
    reason = "the article states it, in the quoted words"
    if out["year"] is None:
        reason += "; no year in the quote"
    out["at"] = geo.find(place) if geo else None
    if out["at"] is None:
        reason += "; the place could not be located, so it is listed, not drawn"
    return {**out, "verdict": "supported", "reason": reason}


def read_religions(religions: dict, reader, articles, geo, pause: float = 5) -> list[dict]:
    out = []
    for name, titles in religions.items():
        row = {"religion": name, "articles": [], "steps": []}
        try:
            for title in titles:
                ev = articles.evidence_for_title(title, max_chars=CHUNK * MAX_PARTS)
                if not ev:  # Wikipedia sometimes refuses a burst of requests; one more try after a pause
                    time.sleep(pause)
                    ev = articles.evidence_for_title(title, max_chars=CHUNK * MAX_PARTS)
                if not ev:
                    row["articles"].append({"title": title, "error": "no Wikipedia text"}); continue
                parts = parts_of(ev[0].quote)
                row["articles"].append({"title": title, "source": ev[0].source, "parts": len(parts)})
                for i, part in enumerate(parts):
                    try:
                        got = reader.read(name, part)
                    except Exception as e:  # a malformed answer loses this part only
                        row.setdefault("part_errors", []).append(f"{title} part {i + 1}: {type(e).__name__}: {e}")
                        continue
                    steps = got.get("steps") if isinstance(got, dict) else got
                    for s in (steps or [])[:8]:
                        if isinstance(s, dict):
                            row["steps"].append(check_step(s, part, ev[0].source, geo))
        except Exception as e:  # one religion failing must not stop the run
            row["error"] = f"{type(e).__name__}: {e}"
        out.append(row)
    return out
