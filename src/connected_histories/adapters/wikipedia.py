"""EvidenceSource: English Wikipedia article text, cached on disk so runs are repeatable.

The judge gets the opening sections of the article (up to MAX_CHARS), not only the one-paragraph summary:
the summary of Petra, for example, does not mention the Nabataeans. Places without a linked article are
looked up by name with Wikipedia search; the title found is cached and reported as the evidence source."""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from ..domain.models import Evidence, Place

USER_AGENT = "connected-histories/0.1 (portfolio project)"
API = "https://en.wikipedia.org/w/api.php"
MAX_CHARS = 6000  # about 1,500 tokens per place: enough for history sections, small enough for a local model


class WikipediaSummaries:
    def __init__(self, cache_dir: str | Path = ".cache/wikipedia", fetch=None, find=None):
        self._cache = Path(cache_dir)
        self._cache.mkdir(parents=True, exist_ok=True)
        self._fetch = fetch or self._http_text
        self._find = find or self._http_search

    def evidence_for(self, place: Place) -> list[Evidence]:
        title = self._title(place)
        if not title:
            return []
        cached = self._cache / (urllib.parse.quote(title, safe="") + ".json")
        if cached.exists():
            data = json.loads(cached.read_text(encoding="utf-8"))
        else:
            data = self._fetch(title)
            if data is None:
                return []
            cached.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        text = (data.get("extract") or "").strip()[:MAX_CHARS]
        url = place.wikipedia or "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))
        return [Evidence(source=url, quote=text)] if text else []

    def evidence_for_title(self, title: str, max_chars: int = MAX_CHARS) -> list[Evidence]:
        """Text of a named article, for claims about a chapter of the story rather than a place."""
        cached = self._cache / (urllib.parse.quote(title, safe="") + ".json")
        if cached.exists():
            data = json.loads(cached.read_text(encoding="utf-8"))
        else:
            data = self._fetch(title)
            if data is None:
                return []
            cached.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        text = (data.get("extract") or "").strip()[:max_chars]
        url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))
        return [Evidence(source=url, quote=text)] if text else []

    def _title(self, place: Place) -> str | None:
        if place.wikipedia:
            return urllib.parse.unquote(place.wikipedia.rsplit("/", 1)[-1])
        key = self._cache / ("search_" + urllib.parse.quote(place.name, safe="") + ".json")
        if key.exists():
            return json.loads(key.read_text(encoding="utf-8")).get("title")
        # search with the short name: long UNESCO titles ("..., the Properties of the Holy See...") pull up the wrong article
        title = self._find(re.split(r"[,–(:]", place.name)[0].strip())
        key.write_text(json.dumps({"title": title}, ensure_ascii=False), encoding="utf-8")
        return title

    @staticmethod
    def _get(params: dict) -> dict | None:
        """One API call, paced and retried with growing waits on rate limits (HTTP 429 or a "maxlag" reply),
        server errors and network timeouts. Returns None only when every try failed."""
        url = API + "?" + urllib.parse.urlencode({**params, "format": "json", "formatversion": 2, "maxlag": 5})
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        for wait in (1, 3, 8, None):
            time.sleep(0.5)
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    out = json.loads(r.read())
                # Wikipedia asks clients to back off with an error body (code "maxlag") rather than an HTTP error
                if (out.get("error") or {}).get("code") == "maxlag":
                    if wait is None:
                        return None
                    time.sleep(wait)
                    continue
                return out
            except urllib.error.HTTPError as e:
                if (e.code != 429 and e.code < 500) or wait is None:
                    return None
                time.sleep(wait)
            except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
                if wait is None:
                    return None
                time.sleep(wait)
        return None

    @classmethod
    def _http_text(cls, title: str) -> dict | None:
        out = cls._get({"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1, "titles": title})
        pages = (out or {}).get("query", {}).get("pages", [])
        return {"extract": pages[0].get("extract", "")} if pages and not pages[0].get("missing") else None

    @classmethod
    def _http_search(cls, name: str) -> str | None:
        out = cls._get({"action": "query", "list": "search", "srsearch": name, "srlimit": 1})
        hits = (out or {}).get("query", {}).get("search", [])
        return hits[0]["title"] if hits else None
