"""Story claims against the datasets: every known-answer case, plus the narrate service with a fake writer and judge."""
import json
from pathlib import Path

from connected_histories.adapters.serialize import claim_from_dict
from connected_histories.adapters.story_data import load_story_data
from connected_histories.domain.models import Evidence, Judgment, Verdict
from connected_histories.domain.story_checks import check_story
from connected_histories.services.narrate import StoryVerifier, narrate

ROOT = Path(__file__).resolve().parents[1]
DATA = load_story_data(ROOT / "data")
CASES = [json.loads(l) for l in (ROOT / "evals/story_cases.jsonl").read_text().splitlines() if l.strip()]


def test_every_story_case_gets_its_expected_verdict():
    wrong = []
    for c in CASES:
        r = check_story(claim_from_dict(c["claim"]), DATA)
        if r.verdict.value != c["expected"]:
            wrong.append((c["id"], c["expected"], r.verdict.value, r.reason))
    assert not wrong, wrong


def test_an_unreadable_value_is_uncertain():
    c = claim_from_dict({"text": "x", "kind": "colonial_count", "place_ids": [], "value": {"ruler": "Britain", "year": "the 1900s", "count": 5}})
    assert check_story(c, DATA).verdict is Verdict.UNCERTAIN


class _Writer:
    def write(self, chapter):
        return [{"text": "In 1914 Britain ruled 54 present-day countries.", "kind": "colonial_count", "value": {"ruler": "Britain", "year": 1914, "count": 54}},
                {"text": "Colonial empires spread across the world.", "kind": "relation", "value": None},
                {"text": "Some place claim.", "kind": "country", "value": "France"}]


class _Articles:
    def evidence_for_title(self, t):
        return [Evidence("https://en.wikipedia.org/wiki/X", "Colonial empires spread across the world in the nineteenth century.")]


class _Judge:
    def __init__(self, quote): self.quote = quote
    def judge(self, claim, evidence): return Judgment(Verdict.SUPPORTED, self.quote, "https://en.wikipedia.org/wiki/X", "it says so")


def test_narrate_checks_each_sentence_and_holds_the_quote_rule():
    ch = {"id": "colonial", "articles": ["X"], "title": "t", "intro": "", "facts": {}}
    good = narrate([ch], _Writer(), StoryVerifier(DATA, _Articles(), _Judge("Colonial empires spread across the world")))[0]
    assert [s["verdict"] for s in good["sentences"]] == ["supported", "supported", "uncertain"]
    bad = narrate([ch], _Writer(), StoryVerifier(DATA, _Articles(), _Judge("a sentence that is not in the article")))[0]
    assert bad["sentences"][1]["verdict"] == "uncertain"


def test_a_writer_that_fails_leaves_the_chapter_empty_with_the_reason():
    class Broken:
        def write(self, chapter): raise ValueError("no JSON in model output")
    out = narrate([{"id": "x", "articles": []}], Broken(), StoryVerifier(DATA, _Articles(), _Judge("")))[0]
    assert out["sentences"] == [] and "no JSON" in out["error"]


def test_a_value_that_does_not_restate_the_sentence_is_uncertain():
    from connected_histories.domain.story_checks import mismatch
    ok = claim_from_dict({"text": "In 2024, 11.3 million people born in Mexico lived in the United States.", "kind": "migration_corridor",
                          "place_ids": [], "value": {"from": "Mexico", "to": "United States of America", "year": 2024, "people": 11279561}})
    assert mismatch(ok) is None
    off_year = claim_from_dict({"text": "From 1941 to 1945, two colonies ended colonial rule.", "kind": "largest_state",
                                "place_ids": [], "value": {"year": 1943, "territory": "Italy"}})
    assert "year 1943" in mismatch(off_year) and "Italy" in mismatch(off_year)


def test_recheck_keeps_the_sentences_and_replaces_the_verdicts():
    from connected_histories.services.narrate import recheck
    data = load_story_data(Path(__file__).resolve().parents[1] / "data")
    doc = {"meta": {"model": "m"}, "chapters": [{"id": "independence", "sentences": [
        {"text": "From 1971 to 1975, 14 colonies ended colonial rule, with Portugal managing 6 of them.", "kind": "colonial_count",
         "value": {"ruler": "portugal", "year": 1973, "count": 6}, "verdict": "supported", "reason": "old", "evidence": []}]}]}
    out = recheck(doc, [{"id": "independence", "articles": []}], StoryVerifier(data, None, None))
    s = out[0]["sentences"][0]
    assert s["text"].startswith("From 1971") and s["verdict"] == "uncertain"


def test_every_step_says_what_happened_elsewhere():
    story = json.loads((Path(__file__).resolve().parents[1] / "data" / "story.json").read_text(encoding="utf-8"))
    for ch in story["chapters"]:
        assert set(map(str, ch["years"])) == set(ch["meanwhile"]), ch["id"]
        for y, m in ch["meanwhile"].items():
            w0, w1 = m["window"]
            assert w0 == int(y) and w1 >= w0
            kinds = {i["kind"] for i in m["items"]}
            assert ch["id"] != "ideas" or "thinker" not in kinds      # a chapter's own thread is left out
            assert ch["id"] != "empires" or "state" not in kinds
            assert all(w0 <= i["year"] <= w1 for i in m["items"] if i["kind"] == "event")


def test_a_context_sentence_with_a_figure_never_reaches_the_judge():
    from connected_histories.services.narrate import FIGURE_RE
    v = StoryVerifier(load_story_data(Path(__file__).resolve().parents[1] / "data"), None, None)  # no articles, no judge: must not be called
    fig = claim_from_dict({"text": "From 1500 to 1600, the number of thinkers on the map increased from 219 to 320.", "kind": "relation", "place_ids": [], "value": None})
    r = v.check(fig, {"articles": ["History of philosophy"]})
    assert r.verdict.value == "uncertain" and "figure" in r.reason
    assert FIGURE_RE.search("Between 1790 and 1800, 509,931 enslaved Africans arrived.")
    assert not FIGURE_RE.search("Constantinople fell to the Ottomans in 1453.")
    assert not FIGURE_RE.search("Greek texts reached Toledo from 1100 to 1200 CE.")
    assert not FIGURE_RE.search("From 1100 to 1200, translators in Toledo turned Arabic texts into Latin.")


def test_a_figure_no_check_reads_makes_a_sentence_uncertain():
    from connected_histories.domain.story_checks import figures_in
    assert [m.group(0) for _, m in figures_in("In 1990, 5,018,098 people moved; the 1790s; 500 BCE; 20.0 million km²")] \
        == ["5,018,098", "20.0"]
