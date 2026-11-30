import json

from video_title_writer import (TitleWriter, check_title, clean_tags, tags_length, parse_json)

FACTS = {"topic": "Street Racer", "kind": "short", "creator": "SpeedyDan", "language": "en",
         "what_happens": "A driver takes a wrong turn into a dead end, reverses at full speed and still wins the race by a car length."}
CREDITS = [{"creator": "SpeedyDan", "platform": "youtube", "title": "Race night", "channel_url": "https://example.com/c",
            "video_url": "https://example.com/v", "license": "cc-by"}]

GOOD = {
    "titles": [{"t": "Street Racer: He Reversed Out of a Dead End and Won", "style": "contrast", "score": 8},
               {"t": "Why Did He Reverse at Full Speed in Street Racer?", "style": "question", "score": 7},
               {"t": "The Wrong Turn That Still Won Him the Race", "style": "stakes", "score": 7}],
    "hook": "A wrong turn into a dead end almost cost him the race.",
    "about": ("The driver takes a wrong turn and ends up in a dead end with the pack right behind. He puts the car in reverse, "
              "backs out at full speed between two rivals and rejoins the track. On the last corner he gains ground and wins by one car length."),
    "question": "Would you have tried the reverse?",
    "tags": ["street racer", "racing game", "#comeback", "wrong turn", "race finish", "driving"],
}


def fake(answer):
    """A fake llm with the standard shape. It returns canned text, or raises when given an exception."""
    calls = []

    def llm(prompt, *, system=None, images=None, json=False, max_tokens=None, temperature=None):
        calls.append(prompt)
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, str) else __import__("json").dumps(answer)
    llm.calls = calls
    return llm


def test_good_answer_is_used():
    llm = fake(GOOD)
    r = TitleWriter(llm).package(FACTS, credits=CREDITS, n=3)
    assert r.used_ai and not r.fallback
    assert r.title in [t["t"] for t in GOOD["titles"]]
    assert 15 <= len(r.title) <= 100
    assert "SpeedyDan (Youtube)" in r.description and "Original: https://example.com/v" in r.description
    assert "Creative Commons" in r.description
    assert "#Shorts" in r.description
    assert "Street Racer" in r.tags and "comeback" in r.tags and not any("#" in t for t in r.tags)
    assert len(llm.calls) == 1                                   # package is one call
    assert r.sources == {"titles": "ai", "description": "ai", "tags": "ai"}


def test_titles_only_and_n():
    r = TitleWriter(fake(GOOD)).titles(FACTS, n=2)
    assert len(r.titles) == 2 and r.used_ai and len(r.scores) == 2


def test_bad_titles_removed_or_repaired():
    bad = {"titles": [
        {"t": "This INSANE crazy moment is unbelievable", "score": 10},                       # banned words
        {"t": "I can't believe my car did that in Street Racer", "score": 9},                 # speaks as the player
        {"t": "SpeedyDan wins again with a reverse", "score": 9},                             # creator name
        {"t": "Street Racer leaked ending confirmed", "score": 9},                            # claims not in facts
        {"t": "Street Racer: " + "a very long title that keeps going " * 4, "score": 9},      # too long
        {"t": "Hi", "score": 9}]}                                                             # too short
    r = TitleWriter(fake(bad)).titles(FACTS, n=3)
    assert r.titles
    for t in r.titles:
        _, hard, _ = check_title(t, FACTS)
        assert not hard and len(t) <= 100
    assert not any("INSANE" in t for t in r.titles)
    assert r.fallback
    assert any("shortened" in n or "dropped" in n for n in r.notes)


def test_title_longer_than_100_is_repaired():
    long_ = {"titles": ["Street Racer: the wrong turn that nearly ended the whole race before it started, then a huge comeback happened"]}
    r = TitleWriter(fake(long_)).titles(FACTS, n=1)
    assert len(r.titles[0]) <= 70 and r.used_ai


def test_not_json_uses_fallback():
    r = TitleWriter(fake("Sure! Here are some titles: 1. Foo")).package(FACTS, credits=CREDITS)
    assert not r.used_ai and r.fallback
    assert r.title and r.description and r.tags
    assert "not JSON" in " ".join(r.notes)
    assert "SpeedyDan" in r.description


def test_llm_raises_uses_fallback():
    r = TitleWriter(fake(RuntimeError("boom"))).package(FACTS)
    assert not r.used_ai and r.fallback and r.title
    assert "AI call failed" in " ".join(r.notes)


def test_no_llm():
    w = TitleWriter()
    r = w.package(FACTS)
    assert not r.used_ai and r.fallback
    assert r.sources == {"titles": "fallback", "description": "fallback", "tags": "fallback"}
    assert len(w.titles(FACTS, n=4).titles) >= 3
    for t in w.titles(FACTS, n=5).titles:
        assert not check_title(t, FACTS)[1]
    assert w.tags(FACTS).tags[0] == "Street Racer"


def test_empty_facts_still_returns_something():
    r = TitleWriter().package({})
    assert r.title and r.description
    assert any("no topic" in n for n in r.notes)


def test_bad_description_parts_replaced():
    bad = dict(GOOD, hook="In this clip you won't believe what I did", about="Watch to see the chaos.", question="x" * 300)
    r = TitleWriter(fake(bad)).description(FACTS)
    assert "won't believe" not in r.text and "chaos" not in r.text
    assert r.fallback
    assert r.hook.startswith("A driver takes a wrong turn")


def test_description_limits_and_credits_kept():
    facts = dict(FACTS, what_happens="word " * 1500, chapters=["0:00 Start %d" % i for i in range(300)])
    r = TitleWriter().description(facts, credits=CREDITS)
    assert len(r.text) <= 5000
    assert "Original: https://example.com/v" in r.text
    r = TitleWriter(fake(dict(GOOD, about="long words here " * 800))).description(facts, credits=CREDITS)
    assert len(r.text) <= 5000 and "Original:" in r.text


def test_description_no_angle_brackets():
    r = TitleWriter(fake(dict(GOOD, about=GOOD["about"] + " <script>x</script>"))).description(FACTS)
    assert "<" not in r.text and ">" not in r.text


def test_tags_cleaned_and_limited():
    many = {"tags": ["tag number %d with some words" % i for i in range(100)] + ["#Dup", "dup", "dup "]}
    r = TitleWriter(fake(many)).tags(FACTS)
    assert tags_length(r.tags) <= 500
    assert all(len(t) <= 30 for t in r.tags)
    assert len([t for t in r.tags if t.lower() == "dup"]) <= 1
    assert r.tags[0] == "Street Racer"


def test_too_few_tags_topped_up():
    r = TitleWriter(fake({"tags": ["only one"]})).tags(FACTS)
    assert r.used_ai and r.fallback and len(r.tags) > 3


def test_clean_tags_total_limit():
    assert tags_length(clean_tags(["abc def"] + ["word%d" % i for i in range(200)])) <= 500


def test_languages():
    es = dict(FACTS, language="es", topic="Carreras", what_happens="")
    r = TitleWriter().package(es)
    assert "Suscríbete" in r.description
    bad = {"titles": [{"t": "Una locura increíble en Carreras hoy", "score": 9}]}
    r = TitleWriter(fake(bad)).titles(es, n=2)
    assert not any("increíble" in t for t in r.titles)
    llm = fake(GOOD)
    TitleWriter(llm).titles(dict(FACTS, language="German"))
    assert "German" in llm.calls[0]


def test_styles_per_kind():
    t = TitleWriter().titles({"topic": "Excel", "kind": "tutorial"}, n=3)
    assert any("how" in x.lower() or "guide" in x.lower() or "tips" in x.lower() for x in t.titles)
    t = TitleWriter().titles({"topic": "Excel", "kind": "short"}, n=3, style="news")
    assert any("know" in x.lower() or "news" in x.lower() for x in t.titles)


def test_check_title_rules():
    assert check_title("x" * 101)[1]
    assert check_title("This is epic and amazing today")[1]
    assert check_title("Two ALL CAPS WORDS in a title here")[0] < check_title("Two caps words in a title here")[0]
    assert check_title("Wait for the last door in Street Racer", {"topic": "Street Racer"})[1] == []


def test_parse_json():
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json('Here: {"a": 2} done') == {"a": 2}
    assert parse_json("nope") is None


def test_readme_quick_start():
    llm = fake(GOOD)                                              # in the README this is a real llm
    writer = TitleWriter(llm)
    facts = {"topic": "Street Racer", "kind": "short", "what_happens": "A driver reverses out of a dead end and wins.",
             "creator": "SpeedyDan", "language": "en"}
    result = writer.package(facts)
    assert result.title and result.description and result.tags
    assert isinstance(result.used_ai, bool) and isinstance(result.fallback, bool)


def test_package_can_also_ask_for_thumbnail_words():
    good = json.dumps({"titles": [{"t": "He Backed Out of a Dead End and Still Won", "style": "contrast", "score": 8}], "hook": "A driver reverses out of a dead end and wins.",
                       "about": "A driver takes a wrong turn into a dead end, reverses all the way out at full speed, and still crosses the line a car length ahead of everyone else.",
                       "question": "Would you have taken that turn?", "tags": ["street racer", "racing"], "thumb_headline": "no way!", "thumb_scene": "A neon city street at night with a car sliding past"})
    prompts = []

    def llm(prompt, **kw):
        prompts.append(prompt)
        return good
    r = TitleWriter(llm).package({"topic": "Street Racer", "kind": "short", "what_happens": "A driver reverses out of a dead end and wins."}, thumbnail=True)
    assert r.thumb_headline == "NO WAY!" and "neon" in r.thumb_scene and "thumb_headline" in prompts[0]
    plain = TitleWriter(llm).package({"topic": "Street Racer", "kind": "short"})
    assert plain.thumb_headline == "" and "thumb_headline" not in prompts[-1]


def test_bad_thumbnail_words_are_dropped():
    bad = json.dumps({"titles": [], "thumb_headline": "THIS IS ABSOLUTELY WAY TOO LONG FOR A THUMBNAIL", "thumb_scene": "see https://evil.example now"})
    r = TitleWriter(lambda p, **k: bad).package({"topic": "X"}, thumbnail=True)
    assert r.thumb_headline == "" and r.thumb_scene == ""
