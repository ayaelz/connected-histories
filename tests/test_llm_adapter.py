"""LLM adapter tests with a fake transport: request shape, caching, and tolerance of messy model output."""
import json
import importlib
from connected_histories.domain.models import Claim, ClaimKind as K, Evidence, Verdict as V
from fakes import place


def load(monkeypatch, tmp_path, provider="hf"):
    monkeypatch.setenv("CH_PROVIDER", provider); monkeypatch.setenv("CH_CACHE", str(tmp_path))
    monkeypatch.setenv("HF_TOKEN", "hf_test"); monkeypatch.setenv("CH_MODEL", "some/model")
    import connected_histories.adapters.llm as llm
    return importlib.reload(llm)


def test_hf_request_shape_and_cache(monkeypatch, tmp_path):
    llm = load(monkeypatch, tmp_path)
    calls = []
    def post(url, body, headers):
        calls.append((url, body, headers)); return {"choices": [{"message": {"content": "hello"}}]}
    assert llm.chat("sys", "user", post=post) == "hello"
    assert llm.chat("sys", "user", post=post) == "hello"          # second call served from cache
    url, body, headers = calls[0]
    assert len(calls) == 1 and url == "https://router.huggingface.co/v1/chat/completions"
    assert body["model"] == "some/model" and body["messages"][0]["role"] == "system"
    assert headers["authorization"] == "Bearer hf_test"


def test_parse_json_handles_fences_thinking_and_prose(monkeypatch, tmp_path):
    llm = load(monkeypatch, tmp_path)
    assert llm.parse_json('```json\n[{"a": 1}]\n```') == [{"a": 1}]
    assert llm.parse_json('<think>hmm [x]</think> Here you go: {"verdict": "supported"}') == {"verdict": "supported"}


def test_judge_turns_unreadable_answers_into_uncertain(monkeypatch, tmp_path):
    llm = load(monkeypatch, tmp_path)
    c, ev = Claim("x", K.RELATION, ("a",)), [Evidence("s", "t")]
    assert llm.LLMJudge(lambda *a, **k: "I think it's true").judge(c, ev).verdict is V.UNCERTAIN
    assert llm.LLMJudge(lambda *a, **k: '{"verdict": "Maybe"}').judge(c, ev).verdict is V.UNCERTAIN
    j = llm.LLMJudge(lambda *a, **k: '{"verdict": "Supported", "quote": "q", "source": "s", "reason": "r"}').judge(c, ev)
    assert j.verdict is V.SUPPORTED and j.quote == "q"


def test_proposer_drops_invented_claim_kinds_and_bad_items(monkeypatch, tmp_path):
    llm = load(monkeypatch, tmp_path)
    answer = json.dumps([
        {"source_id": "a", "target_id": "b", "theme": "t", "summary": "s",
         "claims": [{"text": "ok", "kind": "relation", "place_ids": ["a", "b"]}, {"text": "bad", "kind": "vibes", "place_ids": ["a"]}]},
        {"theme": "missing ids"},
    ])
    out = llm.LLMProposer(lambda *a, **k: answer).propose(place("a"), [place("b")])
    assert len(out) == 1 and [c.text for c in out[0].claims] == ["ok"]
    assert llm.LLMProposer(lambda *a, **k: "no json here").propose(place("a"), []) == []


def test_local_provider_uses_base_url_without_a_key(monkeypatch, tmp_path):
    monkeypatch.setenv("CH_BASE_URL", "http://localhost:1234/v1")
    llm = load(monkeypatch, tmp_path, provider="local")
    seen = []
    llm.chat("s", "u", post=lambda url, body, headers: seen.append((url, headers)) or {"choices": [{"message": {"content": "ok"}}]})
    assert seen == [("http://localhost:1234/v1/chat/completions", {})]


def test_fit_facts_halves_the_longest_list_until_the_facts_fit():
    import json
    from connected_histories.adapters.llm import fit_facts
    facts = {"by_decade": [{"decade": d, "n": d * 7} for d in range(1500, 1900, 10)], "summary": {"total": 1}}
    small, notes = fit_facts(facts, 600)
    assert len(json.dumps(small)) <= 600 and small["summary"] == {"total": 1}
    assert small["by_decade"][0] == facts["by_decade"][0] and len(small["by_decade"]) < 40
    assert notes == [f"by_decade: {len(small['by_decade'])} of 40 items sent to fit the model's context"]
    assert fit_facts(facts, 10**6) == (facts, [])


def test_story_writer_stays_inside_the_context_window():
    from connected_histories.adapters.llm import LLMStoryWriter
    chapter = {"title": "t", "intro": "i", "articles": [], "facts": {"rows": list(range(5000))}}
    sizes = []
    w = LLMStoryWriter(chat_fn=lambda s, u, max_tokens: sizes.append(len(s) + len(u)) or "[]", context_tokens=4096)
    w.write(chapter)
    assert sizes[0] <= (4096 - 2500) * 3 and w.notes
