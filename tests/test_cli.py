"""The command line wires every command; a fake model stands in for the real one."""
import json

from connected_histories import cli
from connected_histories.adapters import llm
from connected_histories.domain.models import Judgment, Verdict


class FakeWriter:
    def write(self, chapter):
        return [{"text": "Empires rose and fell.", "kind": "relation", "value": None}]


class NoArticles:  # tests make no network calls
    def __init__(self, *a, **k): pass
    def evidence_for_title(self, title): return []


class FakeJudge:
    def judge(self, claim, evidence):
        return Judgment(Verdict.UNCERTAIN, "", "", "fake judge")


def test_narrate_command_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "LLMStoryWriter", FakeWriter)
    monkeypatch.setattr(llm, "LLMJudge", FakeJudge)
    monkeypatch.setattr(cli, "WikipediaSummaries", NoArticles)
    out = tmp_path / "story.json"
    cli._main(["narrate", "--chapters", "empires", "--out", str(out)])
    data = json.loads(out.read_text())
    assert [c["id"] for c in data["chapters"]] == ["empires"]
    assert "meta" in data


def test_offline_eval_command_runs(tmp_path):
    out = tmp_path / "eval.json"
    cli._main(["eval", "--out", str(out)])
    assert json.loads(out.read_text())["rows"]


def test_narrating_one_chapter_keeps_the_others(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "LLMStoryWriter", FakeWriter)
    monkeypatch.setattr(llm, "LLMJudge", FakeJudge)
    monkeypatch.setattr(cli, "WikipediaSummaries", NoArticles)
    out = tmp_path / "story.json"
    out.write_text(json.dumps({"meta": {}, "chapters": [{"id": "empires", "sentences": [{"text": "kept"}]}]}))
    cli._main(["narrate", "--chapters", "colonial", "--out", str(out)])
    ids = [c["id"] for c in json.loads(out.read_text())["chapters"]]
    assert ids == ["empires", "colonial"]
