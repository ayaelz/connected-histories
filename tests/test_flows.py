"""Flows data: every line has coordinates and dates in range, and the colonial table loads for the claim checker."""
import json
from pathlib import Path

from connected_histories.adapters.colonial import load_colonial_rule

ROOT = Path(__file__).resolve().parents[1]
F = json.loads((ROOT / "data/flows.json").read_text())


def test_colonial_lines_have_points_and_ordered_dates():
    for l in F["colonial"]["links"]:
        assert l["start"] <= l["end"] and -90 <= l["lat"] <= 90 and l["ruler"] in F["colonial"]["rulers"]


def test_slave_trade_flows_use_known_regions_and_stay_within_coverage():
    regions, cov = F["slave_trade"]["regions"], F["slave_trade"]["coverage"]
    assert all(f["from"] in regions and f["to"] in regions and f["arrived"] > 0 for f in F["slave_trade"]["flows"])
    assert sum(f["arrived"] for f in F["slave_trade"]["flows"]) == cov["arrivals_drawn"] <= cov["arrivals_documented"]


def test_migration_corridors_per_year():
    m = F["migration"]
    for y in m["years"]:
        assert len([c for c in m["corridors"] if c["year"] == y]) == m["top_per_year"]


def test_colonial_table_loads_for_the_checker():
    t = load_colonial_rule(ROOT / "data/colonial_rule.json")
    assert t and any(r.ruler == "spain" for r in t["mexico"])
