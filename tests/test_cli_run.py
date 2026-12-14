"""End to end: the run command with the model and Wikipedia replaced by stubs."""
import json
import connected_histories.adapters.llm as llm
import connected_histories.adapters.wikipedia as wiki
from connected_histories import cli


def test_run_writes_a_verified_file(monkeypatch, tmp_path):
    persepolis_text = "Persepolis was the ceremonial capital of the Achaemenid Empire."
    def fake_chat(system, user, max_tokens=4000):
        if "connect heritage places" in system:
            return json.dumps([{"source_id": "whs-602", "target_id": "whs-114", "theme": "Achaemenid rule", "summary": "s",
                "claims": [{"text": "Bukhara lay in the Achaemenid Empire around 450 BCE.", "kind": "polity", "place_ids": ["whs-602"],
                            "value": {"polity": "Achaemenid Empire", "year": -450}},
                           {"text": "Persepolis was the ceremonial capital of the Achaemenid Empire.", "kind": "relation", "place_ids": ["whs-114"]}]}])
        return json.dumps({"verdict": "supported", "quote": persepolis_text, "source": "https://en.wikipedia.org/wiki/Persepolis", "reason": "stated"})
    monkeypatch.setattr(llm, "chat", fake_chat)
    monkeypatch.setattr(wiki.WikipediaSummaries, "_http_text", classmethod(lambda cls, title: {"extract": persepolis_text} if title == "Persepolis" else None))
    monkeypatch.setattr(wiki.WikipediaSummaries, "_http_search", classmethod(lambda cls, name: None))
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "places.json").write_text((cli.Path(__file__).resolve().parents[1] / "data" / "places.json").read_text())
    monkeypatch.setattr(cli, "PLACES", tmp_path / "data" / "places.json")
    cli._main(["run", "whs-602", "-k", "300"])  # a wide shortlist so Persepolis is in it
    out = json.loads((tmp_path / "runs" / "whs-602.verified.json").read_text())
    assert out[0]["verdict"] == "supported"
    assert [r["verdict"] for r in out[0]["results"]] == ["supported", "supported"]
