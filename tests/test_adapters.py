"""Contract tests: real adapters against the shapes the core expects (no network)."""
import json
from pathlib import Path
from connected_histories.adapters.json_repo import JsonPlaceRepository
from connected_histories.adapters.serialize import connection_from_dict, connection_to_dict
from connected_histories.adapters.wikipedia import WikipediaSummaries
from fakes import place

ROOT = Path(__file__).resolve().parents[1]

def test_places_file_loads_and_ids_are_unique():
    repo = JsonPlaceRepository(ROOT / "data/places.json")
    places = list(repo.all())
    raw = json.loads((ROOT / "data/places.json").read_text())
    assert len(places) == len(raw) > 1000
    sites = [p for p in places if p.kind == "world_heritage"]
    assert all(p.lat is not None and -90 <= p.lat <= 90 and -180 <= p.lon <= 180 for p in sites)
    # intangible heritage has no point location by design: it is placed by country
    assert all(p.lat is None and p.list for p in places if p.kind == "intangible")


def test_snapshot_years_match_the_border_file():
    from connected_histories.domain.checks import SNAPSHOT_YEARS
    borders = json.loads((ROOT / "data/borders.json").read_text())
    assert tuple(b["year"] for b in borders) == SNAPSHOT_YEARS


def test_polity_timelines_only_list_changes():
    repo = JsonPlaceRepository(ROOT / "data/places.json")
    for p in repo.all():
        rows = [r[1:] for r in p.polities]
        assert all(a != b for a, b in zip(rows, rows[1:])), p.id

def test_connection_round_trips():
    d = {"source_id": "a", "target_id": "b", "theme": "t", "summary": "s",
         "claims": [{"text": "x", "kind": "country", "place_ids": ["a"], "value": "Spain"}]}
    assert connection_to_dict(connection_from_dict(d)) == d

def test_wikipedia_adapter_caches_and_handles_misses(tmp_path):
    calls = []
    def fetch(title):
        calls.append(title); return {"extract": "An ancient city."} if title == "Petra" else None
    searched = []
    def find(name):
        searched.append(name); return "Petra" if name == "Rose City" else None
    w = WikipediaSummaries(tmp_path, fetch=fetch, find=find)
    p = place("petra", wikipedia="https://en.wikipedia.org/wiki/Petra")
    assert w.evidence_for(p)[0].quote == "An ancient city."
    assert w.evidence_for(p)[0].quote == "An ancient city." and calls == ["Petra"]  # second call from cache
    assert w.evidence_for(place("x", wikipedia="https://en.wikipedia.org/wiki/Nowhere")) == []
    # no linked article: found by name, and the found article is named as the source
    ev = w.evidence_for(place("y", name="Rose City", wikipedia=None))
    assert ev[0].source == "https://en.wikipedia.org/wiki/Petra"
    assert w.evidence_for(place("z", name="Nothing", wikipedia=None)) == []
    w.evidence_for(place("y", name="Rose City", wikipedia=None)); assert searched.count("Rose City") == 1  # search cached


def test_border_rings_are_lon_lat_pairs_in_place():
    # Luxembourg in the 1878 map once came out spanning 0-50 degrees, because some source features carry a z value
    borders = {b["year"]: b for b in json.loads((ROOT / "data/borders.json").read_text())}
    lux = [f for f in borders[1878]["features"] if f["name"] == "Luxembourg"][0]
    for r in lux["rings"]:
        assert 5 < min(r[0::2]) and max(r[0::2]) < 7 and 49 < min(r[1::2]) and max(r[1::2]) < 51
