"""Colonial-rule table for the "ruled_from" check, read from data/colonial_rule.json (built by analysis/flows.py from COLDAT)."""
from __future__ import annotations

import json
from pathlib import Path

from ..domain.checks import ColonialTable
from ..domain.models import ColonialRule


def load_colonial_rule(path: str | Path) -> ColonialTable | None:
    p = Path(path)
    if not p.exists():
        return None
    data = json.loads(p.read_text(encoding="utf-8"))
    return {k: tuple(ColonialRule(**r) for r in rows) for k, rows in data["countries"].items()}
