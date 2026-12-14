"""Coordinates for a place name the agent wrote: the project's own gazetteer first (states from CShapes, thinkers'
birthplaces), then Wikidata's search (the first item with coordinates among the top 3 hits). Answers are cached."""
from __future__ import annotations

import json
import urllib.parse
from pathlib import Path

from .wikipedia import USER_AGENT

import time
import urllib.request

API = "https://www.wikidata.org/w/api.php"


class Geocoder:
    def __init__(self, gazetteer: dict[str, list[float]], cache_dir: str | Path = ".cache/geocode", lookup=None):
        self._gaz = {k.casefold(): (k, v) for k, v in gazetteer.items()}
        self._cache = Path(cache_dir); self._cache.mkdir(parents=True, exist_ok=True)
        self._lookup = lookup or self._wikidata

    def find(self, name: str) -> dict | None:
        """{"name", "lon", "lat", "source"} or None."""
        key = (name or "").strip()
        if not key:
            return None
        hit = self._gaz.get(key.casefold())
        if hit:
            return {"name": hit[0], "lon": hit[1][0], "lat": hit[1][1], "source": "project gazetteer"}
        f = self._cache / (urllib.parse.quote(key.casefold(), safe="") + ".json")
        if f.exists():
            return json.loads(f.read_text(encoding="utf-8"))
        out = self._lookup(key)
        f.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        return out

    @staticmethod
    def _call(params: dict) -> dict | None:
        url = API + "?" + urllib.parse.urlencode({**params, "format": "json"})
        for wait in (1, 4, None):
            try:
                time.sleep(0.3)
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=20) as r:
                    return json.loads(r.read())
            except Exception:
                if wait is None:
                    return None
                time.sleep(wait)
        return None

    @classmethod
    def _wikidata(cls, name: str) -> dict | None:
        hits = (cls._call({"action": "wbsearchentities", "search": name, "language": "en", "limit": 3, "type": "item"}) or {}).get("search", [])
        if not hits:
            return None
        ents = (cls._call({"action": "wbgetentities", "ids": "|".join(h["id"] for h in hits), "props": "claims|labels", "languages": "en"}) or {}).get("entities", {})
        for h in hits:
            c = ents.get(h["id"], {}).get("claims", {}).get("P625")
            if c:
                v = c[0]["mainsnak"].get("datavalue", {}).get("value")
                if v:
                    return {"name": h.get("label", name), "lon": round(v["longitude"], 3), "lat": round(v["latitude"], 3),
                            "source": f"Wikidata {h['id']}"}
        return None
