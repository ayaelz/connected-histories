"""ConnectionProposer and ClaimJudge on top of any chat model.

Transports, picked with CH_PROVIDER:
  hf         Hugging Face Inference Providers, OpenAI-compatible router (needs HF_TOKEN). Default.
  local      any OpenAI-compatible server on your machine, e.g. Ollama or LM Studio (CH_BASE_URL, no key).
  anthropic  Anthropic Messages API (needs ANTHROPIC_API_KEY).
CH_MODEL sets the model id. Every response is cached on disk by request, so a rerun costs nothing.
A second judge (--second-judge) uses CH_JUDGE2_PROVIDER and CH_JUDGE2_MODEL, by default gpt-oss-20b on Hugging Face.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

from ..domain.models import Claim, ClaimKind, Connection, Evidence, Judgment, Place, Verdict
from .serialize import connection_from_dict

PROVIDER = os.environ.get("CH_PROVIDER", "hf")
DEFAULT_MODELS = {"hf": "openai/gpt-oss-20b", "local": "qwen3:8b", "anthropic": "claude-sonnet-5-5"}
BASE_URLS = {"hf": "https://router.huggingface.co/v1", "local": os.environ.get("CH_BASE_URL", "http://localhost:11434/v1")}
MODEL = os.environ.get("CH_MODEL", DEFAULT_MODELS.get(PROVIDER, ""))
JUDGE2_PROVIDER = os.environ.get("CH_JUDGE2_PROVIDER", "hf")
JUDGE2_MODEL = os.environ.get("CH_JUDGE2_MODEL", DEFAULT_MODELS.get(JUDGE2_PROVIDER, ""))
CACHE = Path(os.environ.get("CH_CACHE", Path(__file__).resolve().parents[3] / ".cache" / "llm"))
# claim kinds for linking places; the story's kinds are offered only to the story writer
KINDS = ", ".join(k.value for k in ClaimKind if not k.story)


class ModelUnavailable(RuntimeError):
    """The provider refused the request (no credits, unknown model, bad token). Carries the provider's own message."""


HINTS = {401: "the token was refused: check HF_TOKEN and that it may call Inference Providers",
         402: "no inference credits left on this account: use CH_PROVIDER=local (LM Studio or Ollama) or wait for next month's credits",
         404: "this model is not served by any provider for your account: pick another CH_MODEL"}


def _post(url: str, body: dict, headers: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={**headers, "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        raise ModelUnavailable(f"HTTP {e.code} from {url}: {HINTS.get(e.code, 'request refused')}. Provider says: {detail}") from None
    except urllib.error.URLError as e:
        raise ModelUnavailable(f"could not reach {url} ({e.reason}). For CH_PROVIDER=local, start the model server first.") from None


def chat(system: str, user: str, max_tokens: int = 4000, post=_post, provider: str | None = None,
         model: str | None = None) -> str:
    """One system + user turn; returns the text. Cached by provider, model and messages."""
    PROVIDER, MODEL = provider or globals()["PROVIDER"], model or globals()["MODEL"]
    key = hashlib.sha256(json.dumps([PROVIDER, MODEL, system, user, max_tokens]).encode()).hexdigest()
    hit = CACHE / f"{key}.txt"
    if hit.exists():
        return hit.read_text(encoding="utf-8")
    if PROVIDER in BASE_URLS:
        auth = {"authorization": f"Bearer {os.environ['HF_TOKEN']}"} if PROVIDER == "hf" else {}
        # local reasoning models (Qwen3 and others) think before answering; give them room so the answer is not cut off
        budget = max_tokens * 2 if PROVIDER == "local" else max_tokens
        out = post(f"{BASE_URLS[PROVIDER]}/chat/completions",
                   {"model": MODEL, "max_tokens": budget, "temperature": 0,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}, auth)
        text = out["choices"][0]["message"]["content"] or ""
    elif PROVIDER == "anthropic":
        out = post("https://api.anthropic.com/v1/messages",
                   {"model": MODEL, "max_tokens": max_tokens, "system": system, "messages": [{"role": "user", "content": user}]},
                   {"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"})
        text = "".join(b.get("text", "") for b in out["content"])
    else:
        raise ValueError(f"unknown CH_PROVIDER {PROVIDER!r}")
    CACHE.mkdir(parents=True, exist_ok=True)
    hit.write_text(text, encoding="utf-8")
    return text


def parse_json(text: str):
    """Models wrap JSON in prose or code fences, and reasoning models may prefix their thinking. Take the JSON value."""
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        return json.loads(m.group(1))
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    starts = [i for i in (text.find("["), text.find("{")) if i >= 0]
    if not starts:
        raise ValueError("no JSON in model output")
    start = min(starts)
    end = max(text.rfind("]"), text.rfind("}"))
    return json.loads(text[start:end + 1])


def _brief(p: Place) -> dict:
    d = {"id": p.id, "kind": p.kind, "name": p.name, "countries": list(p.countries)}
    if p.kind == "intangible":
        d["list"] = p.list
    else:
        d |= {"category": p.category, "criteria": list(p.criteria), "inscribed_year": p.inscribed_year,
              "start_year": p.start_year,
              "polities": [f"{r[0]}: {r[1]}" for r in p.polities if r[1]]}  # from historical border snapshots
    return d


PROPOSER_SYSTEM = f"""You connect heritage places through shared history: trade routes, empires, religions,
techniques, people, ideas. Use only the place ids you are given. For each connection, break the reasoning
into atomic claims a checker can test one by one. Claim kinds: {KINDS}. Use a structured kind when the claim
is about a single recorded attribute (value holds the year, country, criterion like "iv", category, or km).
For "polity", value is {{"polity": name, "year": year}}, taken from the polities lists you are given.
For "ruled_from", value is {{"ruler": power, "year": year}}: the place's present country was a colony of that European
power (Belgium, Britain, France, Germany, Italy, the Netherlands, Portugal or Spain) in that year.
Use "relation" for everything else.
Shared rulers and shared countries are context, not a connection on their own. Every connection must include at least one
"relation" claim about how the places are actually linked: trade or pilgrimage routes, building techniques or styles,
religion, people, events or ideas that moved between them. Prefer places far apart over near neighbours.
Intangible heritage elements have no point location; connect them to a site through shared countries or practices. Never state a date or fact you are unsure of; leave it out.
Answer with JSON only: [{{"source_id","target_id","theme","summary","claims":[{{"text","kind","place_ids","value"}}]}}]"""


class LLMProposer:
    def __init__(self, chat_fn=None):
        self._chat = chat_fn or chat

    def propose(self, anchor: Place, candidates: list[Place]) -> list[Connection]:
        user = json.dumps({"anchor": _brief(anchor), "candidates": [_brief(c) for c in candidates],
                           "task": "Propose up to 5 connections from the anchor to candidates."}, ensure_ascii=False)
        try:
            raw = parse_json(self._chat(PROPOSER_SYSTEM, user))
        except (ValueError, json.JSONDecodeError):
            return []  # a malformed answer yields no connections rather than half-parsed ones
        out = []
        for d in raw if isinstance(raw, list) else []:
            # small models invent claim kinds; drop those claims, keep the rest of the connection
            d = {**d, "claims": [c for c in d.get("claims", []) if c.get("kind") in {k.value for k in ClaimKind}]}
            try:
                out.append(connection_from_dict(d))
            except (KeyError, TypeError, ValueError):
                continue
        return out


JUDGE_SYSTEM = """You check one claim against the evidence passages provided, and nothing else.
Verdicts: supported, contradicted, unsupported (the passages do not address it), uncertain (they address it
but cannot settle it). For supported or contradicted, copy the exact sentence you relied on into "quote" and
its source into "source". Answer with JSON only: {"verdict","quote","source","reason"}"""


def chat_with(provider: str, model: str):
    """chat() bound to another provider and model, e.g. for a second judge."""
    def bound(system: str, user: str, max_tokens: int = 4000, post=_post) -> str:
        return chat(system, user, max_tokens, post, provider=provider, model=model)
    return bound


class LLMJudge:
    def __init__(self, chat_fn=None, name: str | None = None):
        self._chat = chat_fn or chat
        self.name = name or MODEL

    def judge(self, claim: Claim, evidence: list[Evidence]) -> Judgment:
        user = json.dumps({"claim": claim.text,
                           "evidence": [{"source": e.source, "text": e.quote} for e in evidence]}, ensure_ascii=False)
        try:
            d = parse_json(self._chat(JUDGE_SYSTEM, user, max_tokens=1200))
            verdict = Verdict(str(d.get("verdict", "")).strip().lower())
        except (ValueError, json.JSONDecodeError, AttributeError):
            # an unreadable answer is not a verdict
            return Judgment(Verdict.UNCERTAIN, "", "", "judge answer could not be read")
        return Judgment(verdict, d.get("quote", "") or "", d.get("source", "") or "", d.get("reason", "") or "")


STORY_SYSTEM = """You write the captions of one chapter of a map of world history, for a general reader.
Write 3 to 5 short sentences. Each sentence states one fact taken from the FACTS you are given, or one piece of
context that the listed Wikipedia articles state. One of the sentences, beginning "Meanwhile", states one item from
FACTS.meanwhile_elsewhere, so the reader sees what else was happening in the world in those years. Every sentence must be checkable, so return each with its claim.
Claim kinds and their value:
  largest_state       {"year": Y, "territory": name exactly as in FACTS}
  colonial_count      {"ruler": one of the rulers in FACTS, "year": Y, "count": N}
  independence_count  {"start": Y1, "end": Y2, "count": N}            (add "ruler" to count one power only)
  slave_flow          {"from": region exactly as in FACTS, "to": region exactly as in FACTS, "arrived": N}
                      (add "start" and "end" decades to limit it to those decades)
  slave_total         {"start": first decade, "end": last decade, "arrived": N}
  migration_corridor  {"from": country exactly as in FACTS, "to": country exactly as in FACTS, "year": Y, "people": N}
  migration_total     {"year": Y, "people": N}
  influenced_by       {"thinker": name, "influencer": name}   (names exactly as in FACTS)
  thinker_life        {"thinker": name, "born": Y, "died": Y}  (BCE years negative, e.g. -384)
  event_year          {"event": name, "year": Y}
  thinkers_active     {"century": Y, "count": N}               (Y = century_start in FACTS)
  named_as_influence  {"century": Y, "thinker": name, "times": N}  (the thinker was NAMED as an influence N times by that century's thinkers)
  idea_thinkers       {"century": Y, "idea": name, "count": N}  (thinkers carrying the idea active in that century)
  influence_between   {"century": Y, "from": country, "to": country, "influences": N}  (thinkers born in "to" named thinkers born in "from" N times)
  relation            value: null. Context only, from the listed articles; no numbers in relation sentences.
Use numbers as they appear in FACTS; you may round them in the sentence text, never in the value.
The value must restate the sentence: every year, count and name in the value is written in the sentence, and the kind
matches what the sentence says (a sentence about how many countries gained independence is independence_count).
Answer with JSON only: [{"text": sentence, "kind": kind, "value": value}, ...]"""


# The model's context window in tokens (LM Studio loads small models with 4096 or 8192). 0 means no limit.
CONTEXT_TOKENS = int(os.environ.get("CH_CONTEXT_TOKENS", "8192" if PROVIDER == "local" else "0"))
CHARS_PER_TOKEN = 3  # a cautious estimate for JSON with names and numbers


def fit_facts(facts: dict, max_chars: int) -> tuple[dict, list[str]]:
    """Shrink a chapter's facts until their JSON fits in max_chars: the longest list keeps every other item, again
    and again. Every remaining fact is still checked against the full data, so trimming only narrows what the writer
    can say. Returns the facts and a note per list that was shortened."""
    facts = dict(facts)
    notes: dict[str, tuple[int, int]] = {}
    while len(json.dumps(facts, ensure_ascii=False)) > max_chars:
        lists = [k for k, v in facts.items() if isinstance(v, list) and len(v) > 2]
        if not lists:
            break
        k = max(lists, key=lambda k: len(json.dumps(facts[k], ensure_ascii=False)))
        before = notes.get(k, (len(facts[k]), 0))[0]
        facts[k] = facts[k][::2]
        notes[k] = (before, len(facts[k]))
    return facts, [f"{k}: {n} of {total} items sent to fit the model's context" for k, (total, n) in notes.items()]


class LLMStoryWriter:
    def __init__(self, chat_fn=None, context_tokens: int | None = None):
        self._chat = chat_fn or chat
        self._context = CONTEXT_TOKENS if context_tokens is None else context_tokens
        self.notes: list[str] = []  # what the last write had to leave out

    def write(self, chapter: dict) -> list[dict]:
        max_tokens = 2500
        facts, self.notes = chapter["facts"], []
        if self._context:
            # room for the answer (local reasoning models get twice the tokens, see chat()) and the fixed parts
            answer = max_tokens * (2 if PROVIDER == "local" else 1)
            fixed = len(STORY_SYSTEM) + len(chapter["title"]) + len(chapter["intro"]) + len(json.dumps(chapter["articles"])) + 80
            room = (self._context - answer) * CHARS_PER_TOKEN - fixed
            facts, self.notes = fit_facts(facts, max(room, 0))
        user = json.dumps({"chapter": chapter["title"], "intro": chapter["intro"], "articles": chapter["articles"],
                           "FACTS": facts}, ensure_ascii=False)
        out = parse_json(self._chat(STORY_SYSTEM, user, max_tokens=max_tokens))
        return [x for x in out if isinstance(x, dict) and x.get("text")] if isinstance(out, list) else []


IDEA_SYSTEM = """You read one Wikipedia article about an idea (a religion, ideology or movement) and record, from that
article only:
- origin: where and when the idea began;
- spread: up to 4 places it spread to, with when;
- shaped_by: up to 4 events, earlier ideas or conditions that shaped it, with when;
- shaped: up to 4 events it shaped or led to, with when.
Every item carries a quote: a sentence or phrase copied WORD FOR WORD from the article that states it. If the article
does not state an item, leave it out; never use outside knowledge. Years: a number, negative for BCE (-500); leave
"year" null when the quote gives none. Places: a present-day country, a historical state or a city, as the article
names it. Return only JSON:
{"origin": {"place": "...", "year": Y, "quote": "..."},
 "spread": [{"place": "...", "year": Y, "quote": "..."}],
 "shaped_by": [{"event": "...", "year": Y, "quote": "..."}],
 "shaped": [{"event": "...", "year": Y, "quote": "..."}]}"""


class LLMIdeaReader:
    """Reads an idea's Wikipedia article and returns origin, spread and the events in both directions, each with a quote."""

    def __init__(self, chat_fn=None):
        self._chat = chat_fn or chat

    def read(self, idea: str, article: str) -> dict:
        out = parse_json(self._chat(IDEA_SYSTEM, json.dumps({"idea": idea, "article": article}, ensure_ascii=False), max_tokens=2000))
        return out if isinstance(out, dict) else {}


RELIGION_SYSTEM = """You read one part of a Wikipedia article about how a religion spread, and record, from that part only,
up to 6 steps: a place the religion reached or took hold in, when, and how. "how" is a list drawn only from:
"trade", "conquest", "missionaries", "colonial rule", "migration", "rulers' conversion"; give only what the quote says.
Every step carries a quote: a sentence copied WORD FOR WORD from the part that names the place. If the part states no
such step, return an empty list; never use outside knowledge. Years: a number, negative for BCE (-250); leave "year" null
when the quote gives none. Places: a present-day country, a historical state, a region or a city, as the part names it.
Return only JSON:
{"steps": [{"place": "...", "year": Y, "how": ["..."], "quote": "..."}]}"""


class LLMReligionReader:
    """Reads part of an article on a religion's spread and returns steps (place, year, how, quote)."""

    def __init__(self, chat_fn=None):
        self._chat = chat_fn or chat

    def read(self, religion: str, part: str) -> dict:
        text = self._chat(RELIGION_SYSTEM, json.dumps({"religion": religion, "article_part": part}, ensure_ascii=False), max_tokens=2000)
        # small models write a year as a bare 1860s or 11th; quote it so the answer parses, and the check reads it
        text = re.sub(r'("year"\s*:\s*)(-?\d+(?:s|st|nd|rd|th)\b[^,\n}]*)', lambda m: m.group(1) + json.dumps(m.group(2).strip()), text)
        out = parse_json(text)
        return out if isinstance(out, dict) else {"steps": out if isinstance(out, list) else []}
