"""Song lines from Whisper's passages and their word times (the pause rule itself: test_google_lyrics.py)."""

from services.lyric_lines import assign_words, segment_lines


def timed(text, start, gap=0.0):
    out = []
    for word in text.split():
        out.append({"word": word, "start": start, "end": start + 0.3})
        start += 0.3 + gap
    return out


def test_a_long_passage_becomes_lines_at_the_pauses():
    segments = [{"text": " I went down to the beach and saw Kiki", "start": 0, "end": 9}]
    assign_words(segments, timed("I went down to the beach", 0) + timed("and saw Kiki", 4))
    assert segment_lines(segments) == ["I went down to the beach", "and saw Kiki"]


def test_a_line_can_go_on_over_two_passages():
    segments = [{"text": "I went", "start": 0}, {"text": "down there", "start": 0.6}]
    assign_words(segments, timed("I went down there", 0))
    assert segment_lines(segments) == ["I went down there"]


def test_a_word_without_a_time_is_kept():
    segments = [{"text": "just 17 again", "start": 0}]
    words = timed("just 17 again", 0)
    del words[1]["start"], words[1]["end"]
    assign_words(segments, words)
    assert segment_lines(segments) == ["just 17 again"]


def test_without_matching_words_each_passage_stays_a_line():
    segments = [{"text": "君が好き", "start": 0}, {"text": "  ", "start": 3}, {"text": "hello there", "start": 5}]
    assign_words(segments[:1], [{"word": c, "start": i, "end": i + 1} for i, c in enumerate("君が好き")])
    assign_words(segments[2:], timed("hello there", 5))
    assert segment_lines(segments) == ["君が好き", "hello there"]
    assert segment_lines([]) == []
