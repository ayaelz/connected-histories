"""Reads labelled eval cases from JSON Lines files."""
from __future__ import annotations

import json
from pathlib import Path


def load_cases(path: str | Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
