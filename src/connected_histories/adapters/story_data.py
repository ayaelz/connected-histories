"""Load the datasets the story checks use: data/flows.json, data/polities.json, data/story.json and data/ideas.json."""
from __future__ import annotations

import json
from pathlib import Path

from ..domain.story_checks import StoryData


def load_story_data(data_dir: str | Path) -> StoryData | None:
    d = Path(data_dir)
    if not (d / "flows.json").exists() or not (d / "story.json").exists():
        return None
    F = json.loads((d / "flows.json").read_text(encoding="utf-8"))
    pol = json.loads((d / "polities.json").read_text(encoding="utf-8"))
    story = json.loads((d / "story.json").read_text(encoding="utf-8"))
    states = set(story["state_territories"])
    areas: dict[int, dict[str, float]] = {}
    for q in pol:
        if q["key"] in states:
            for y, a in q["series"]:
                areas.setdefault(int(y), {})[q["key"]] = float(a)
    st, mg = F["slave_trade"], F["migration"]
    events: dict[str, list] = {}
    if (d / "events.json").exists():
        for e in json.loads((d / "events.json").read_text(encoding="utf-8")):
            if e.get("from") is not None:
                events.setdefault(e["name"].casefold(), []).append({"name": e["name"], "from": e["from"], "to": e.get("to")})
    thinkers: dict[str, list] = {}
    influences: frozenset = frozenset()
    ideas: dict = {}
    ideas_source = "Wikidata"
    if (d / "ideas.json").exists():
        ID = json.loads((d / "ideas.json").read_text(encoding="utf-8"))
        for t in ID["thinkers"]:
            thinkers.setdefault(t["name"].casefold(), []).append({k: t.get(k) for k in ("id", "name", "born", "died", "from", "to", "country")})
        influences = frozenset((a, b) for a, b in ID["influences"])
        ideas = {x["name"].casefold(): frozenset(x["thinkers"]) for x in ID.get("ideas", [])}
        ideas_source = ID["source"]
    return StoryData(
        map_years=tuple(story["map_years"]), areas=areas,
        colonial=tuple(F["colonial"]["links"]),
        slave_flows=tuple(st["flows"]), slave_regions={k: v["name"] for k, v in st["regions"].items()},
        slave_decade_totals={int(k): int(v) for k, v in st["decade_totals"].items()},
        migration=tuple(mg["corridors"]), migration_totals={int(k): int(v) for k, v in mg["world_total"].items()},
        thinkers={k: tuple(v) for k, v in thinkers.items()}, influences=influences,
        events={k: tuple(v) for k, v in events.items()}, ideas=ideas,
        sources={"borders": "historical-basemaps", "colonial": F["colonial"]["source"],
                 "slave_trade": st["source"], "migration": mg["source"], "ideas": ideas_source,
                 "events": "Wikidata events (CC0), scripts/build_events.py"})
