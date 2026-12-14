"""PlaceRepository backed by data/places.json."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from ..domain.models import Place
from .serialize import place_from_dict


class JsonPlaceRepository:
    def __init__(self, path: str | Path):
        records = json.loads(Path(path).read_text(encoding="utf-8"))
        self._by_id = {p.id: p for p in map(place_from_dict, records)}

    def get(self, place_id: str) -> Place | None:
        return self._by_id.get(place_id)

    def all(self) -> Iterable[Place]:
        return self._by_id.values()
