"""Names of the territories on each historical border map, so the polity check can tell a wrong place from a
name the maps do not use (data/borders.json and data/polities.json, built by scripts/build_data.py)."""
from __future__ import annotations

import json
from pathlib import Path

from ..domain.checks import MapNames


def load_map_names(borders: str | Path, polities: str | Path) -> MapNames | None:
    b, p = Path(borders), Path(polities)
    if not b.exists():
        return None
    groups = {}
    if p.exists():
        for q in json.loads(p.read_text(encoding="utf-8")):
            for n in q["names"]:
                groups[n] = q["key"]
    out: MapNames = {}
    for snap in json.loads(b.read_text(encoding="utf-8")):
        names = set()
        for f in snap["features"]:
            for n in (f.get("name"), f.get("subjecto"), groups.get(f.get("name") or "")):
                if n:
                    names.add(n.casefold())
        out[int(snap["year"])] = frozenset(names)
    return out
