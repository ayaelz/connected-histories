"""The idea reader's output is checked item by item before it reaches the map; a fake reader stands in for the model."""
from connected_histories.domain.models import Evidence
from connected_histories.services.ideas import check_item, read_ideas

ARTICLE = Evidence("https://en.wikipedia.org/wiki/Confucianism",
                   "Confucianism originated in the state of Lu in China during the 6th century BCE. It spread to Korea "
                   "by the 4th century and to Japan in 285. The Neo-Confucian revival shaped the Joseon dynasty, founded in 1392.")
EVENTS = {"founding of joseon": {"id": "Q1", "name": "Founding of Joseon", "from": 1392, "lon": 127.0, "lat": 37.5}}


class Geo:
    def find(self, name):
        return {"name": name, "lon": 1.0, "lat": 2.0, "source": "test"} if name in ("China", "Korea", "Japan") else None


def test_a_quoted_place_is_supported_and_placed():
    r = check_item({"place": "Korea", "year": 400, "quote": "It spread to Korea by the 4th century"}, "place", ARTICLE, EVENTS, Geo())
    assert r["verdict"] == "supported" and r["at"]["name"] == "Korea" and r["year"] == 400


def test_a_quote_not_in_the_article_is_uncertain():
    r = check_item({"place": "Vietnam", "year": 1000, "quote": "It spread to Vietnam in 1000"}, "place", ARTICLE, EVENTS, Geo())
    assert r["verdict"] == "uncertain" and "not in the article" in r["reason"]


def test_a_quote_that_does_not_name_the_item_is_uncertain():
    r = check_item({"place": "Vietnam", "year": 285, "quote": "to Japan in 285"}, "place", ARTICLE, EVENTS, Geo())
    assert r["verdict"] == "uncertain" and "does not name" in r["reason"]


def test_a_year_missing_from_the_quote_is_dropped():
    r = check_item({"place": "Japan", "year": 300, "quote": "to Japan in 285"}, "place", ARTICLE, EVENTS, Geo())
    assert r["verdict"] == "supported" and r["year"] is None


def test_an_event_dated_differently_by_wikidata_is_contradicted():
    art = Evidence(ARTICLE.source, ARTICLE.quote + " The founding of Joseon in 1350 ended the Goryeo period.")
    r = check_item({"event": "Founding of Joseon", "year": 1350, "quote": "The founding of Joseon in 1350"}, "event", art, EVENTS, Geo())
    assert r["verdict"] == "contradicted" and "1392" in r["reason"]


def test_a_place_that_cannot_be_located_is_listed_not_drawn():
    r = check_item({"place": "Lu", "year": -550, "quote": "originated in the state of Lu in China"}, "place", ARTICLE, EVENTS, Geo())
    assert r["verdict"] == "supported" and r["at"] is None and "listed, not drawn" in r["reason"]


def test_read_ideas_keeps_going_when_one_idea_fails():
    class Articles:
        def evidence_for_title(self, title, max_chars=12000):
            return [ARTICLE] if title == "Confucianism" else []
    class Reader:
        def read(self, idea, article):
            return {"origin": {"place": "China", "year": -550, "quote": "originated in the state of Lu in China during the 6th century BCE"}}
    rows = read_ideas([{"id": "Q9581", "name": "Confucianism", "wikipedia": "https://en.wikipedia.org/wiki/Confucianism"},
                       {"id": "Q0", "name": "Nothing", "wikipedia": ""}], Reader(), Articles(), EVENTS, Geo())
    assert rows[0]["origin"][0]["verdict"] == "supported" and rows[0]["origin"][0]["year"] == -550
    assert rows[1]["error"]
