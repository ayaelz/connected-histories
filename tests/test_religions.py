"""The religion reader's steps are checked one by one before they reach the map; a fake reader stands in for the model."""
from connected_histories.domain.models import Evidence
from connected_histories.services.religions import check_step, how_supported, parts_of, read_religions, year_value
from connected_histories.adapters.llm import LLMReligionReader

PART = ("Arabs founded permanent colonies on the offshore islands, especially on Zanzibar, in the 9th and 10th centuries. "
        "In 1380, Sufi orders carried Islam from here on to Mindanao. Muslim merchants reached Malacca by 1414.")
SRC = "https://en.wikipedia.org/wiki/Spread_of_Islam"


class Geo:
    def find(self, name):
        return {"name": name, "lon": 1.0, "lat": 2.0, "source": "test"} if name in ("Mindanao", "Malacca", "Zanzibar") else None


def test_a_quoted_step_is_supported_with_its_year_and_how():
    r = check_step({"place": "Mindanao", "year": 1380, "how": ["missionaries", "trade"],
                    "quote": "In 1380, Sufi orders carried Islam from here on to Mindanao."}, PART, SRC, Geo())
    assert r["verdict"] == "supported" and r["year"] == 1380 and r["at"]["name"] == "Mindanao"
    assert r["how"] == ["missionaries"] and r["how_not_in_quote"] == ["trade"]


def test_a_quote_not_in_the_part_is_uncertain():
    r = check_step({"place": "Java", "year": 1400, "how": ["trade"], "quote": "Islam reached Java in 1400"}, PART, SRC, Geo())
    assert r["verdict"] == "uncertain" and "not in the article" in r["reason"]


def test_a_quote_that_does_not_name_the_place_is_uncertain():
    r = check_step({"place": "Java", "year": 1414, "how": ["trade"], "quote": "Muslim merchants reached Malacca by 1414."}, PART, SRC, Geo())
    assert r["verdict"] == "uncertain" and "does not name" in r["reason"]


def test_a_year_not_in_the_quote_is_dropped_and_centuries_count():
    r = check_step({"place": "Zanzibar", "year": 950, "how": ["colonial rule"],
                    "quote": "especially on Zanzibar, in the 9th and 10th centuries"}, PART, SRC, Geo())
    assert r["verdict"] == "supported" and r["year"] == 950 and r["how"] == []
    r = check_step({"place": "Malacca", "year": 1500, "how": ["trade"], "quote": "Muslim merchants reached Malacca by 1414."}, PART, SRC, Geo())
    assert r["year"] is None and r["how"] == ["trade"]


def test_how_words_are_matched_as_words():
    assert how_supported(["trade"], "Portuguese ships arrived") == ([], ["trade"])
    assert how_supported(["trade", "conquest"], "Arab traders and armies") == (["trade", "conquest"], [])
    assert how_supported(["magic"], "anything") == ([], [])


def test_parts_cut_at_paragraphs_and_stop_at_the_limit():
    text = "\n".join("x" * 50 for _ in range(10))
    ps = parts_of(text, size=120, most=3)
    assert len(ps) == 3 and all(len(p) <= 120 for p in ps)


def test_read_religions_keeps_going_when_an_article_is_missing():
    class Articles:
        def evidence_for_title(self, title, max_chars=0):
            return [Evidence(SRC, PART)] if title == "Spread of Islam" else []
    class Reader:
        def read(self, religion, part):
            return {"steps": [{"place": "Malacca", "year": 1414, "how": ["trade"], "quote": "Muslim merchants reached Malacca by 1414."}]}
    rows = read_religions({"Islam": ["Spread of Islam", "Missing article"]}, Reader(), Articles(), Geo(), pause=0)
    assert rows[0]["steps"][0]["verdict"] == "supported" and rows[0]["steps"][0]["how"] == ["trade"]
    assert rows[0]["articles"][1]["error"] == "no Wikipedia text"


def test_a_malformed_answer_loses_only_its_part():
    class Articles:
        def evidence_for_title(self, title, max_chars=0):
            return [Evidence(SRC, PART + "\n" + "y" * 9000 + "\n" + PART)]
    calls = []
    class Reader:
        def read(self, religion, part):
            calls.append(1)
            if len(calls) == 1:
                raise ValueError("Expecting ',' delimiter")
            return {"steps": [{"place": "Malacca", "year": 1414, "how": ["trade"], "quote": "Muslim merchants reached Malacca by 1414."}]}
    rows = read_religions({"Islam": ["Spread of Islam"]}, Reader(), Articles(), Geo(), pause=0)
    assert len(rows[0]["part_errors"]) == 1 and "error" not in rows[0]
    assert any(s["verdict"] == "supported" for s in rows[0]["steps"])


def test_years_written_as_decades_or_centuries():
    assert year_value("1860s") == 1860 and year_value("11th") == 1001 and year_value("6th century BCE") == -600
    assert year_value(711) == 711 and year_value(None) is None and year_value("unknown") is None


def test_the_reader_repairs_bare_decade_and_century_years():
    raw = '{"steps": [{"place": "China", "year": 1860s, "how": ["missionaries"], "quote": "q"}, {"place": "Sahel", "year": 11th, "how": [], "quote": "q"}]}'
    got = LLMReligionReader(chat_fn=lambda *a, **k: raw).read("Islam", "part")
    assert [s["year"] for s in got["steps"]] == ["1860s", "11th"]
