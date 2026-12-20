"""Lyrics from Google's speech model: the key file, the request, the answer and its errors (no network)."""

import io
import json
import os
import stat
import sys
import urllib.error

import pytest

from services import google_lyrics
from services.google_lyrics import GoogleLyricsError, delete_key, parse_answer, read_key, save_key, transcribe
from services.lyric_lines import words_to_lines

KEY = "test-key-" + "x" * 30


def answer(words, reason="STOP", text=None):
    """words: (word, start, end)"""
    return {"candidates": [{"finishReason": reason, "content": {"parts": [{"audioTranscription": {
        "text": text or " ".join(w[0] for w in words),
        "words": [{"word": w, "startOffset": f"{s:.3f}s", "endOffset": f"{e:.3f}s"} for w, s, e in words]}}]}}]}


class TestKey:
    def test_is_saved_read_and_deleted(self, tmp_path):
        path = str(tmp_path / "key")
        assert read_key(path) is None
        save_key(path, f"  {KEY}\n")
        save_key(path, KEY + "2")          # replaces the first one
        assert read_key(path) == KEY + "2"
        delete_key(path)
        delete_key(path)
        assert read_key(path) is None

    @pytest.mark.skipif(sys.platform == "win32", reason="POSIX file rights")
    def test_only_the_user_can_read_the_file(self, tmp_path):
        path = str(tmp_path / "key")
        save_key(path, KEY)
        assert stat.S_IMODE(os.stat(path).st_mode) == 0o600

    @pytest.mark.parametrize("key", ["", "short", KEY + " more", KEY + "\nX-Other: 1", "é" * 30])
    def test_something_else_is_refused(self, tmp_path, key):
        with pytest.raises(GoogleLyricsError):
            save_key(str(tmp_path / "key"), key)


class TestLines:
    def test_a_pause_starts_a_new_line(self):
        words = [("Mi", 0, 0.2), ("deh", 0.3, 0.5), ("yah", 0.6, 1.0), ("wah", 2.0, 2.2), ("gwaan", 2.3, 2.8)]
        assert parse_answer(answer(words)) == ["Mi deh yah", "wah gwaan"]

    def test_after_punctuation_a_short_pause_is_enough(self):
        words = [("Yes,", 0, 0.3), ("man.", 0.4, 0.8), ("Come", 1.1, 1.3), ("again", 1.4, 1.8)]
        assert parse_answer(answer(words)) == ["Yes, man.", "Come again"]

    def test_a_long_line_is_split_at_its_longest_pause_without_losing_words(self):
        words = [{"word": f"w{i}", "start": i * 0.3 + (0.3 if i >= 7 else 0), "end": i * 0.3 + 0.2 + (0.3 if i >= 7 else 0)}
                 for i in range(14)]
        lines = words_to_lines(words)
        assert [len(line.split()) for line in lines] == [7, 7]
        assert " ".join(lines).split() == [w["word"] for w in words]

    @pytest.mark.parametrize("count", [11, 26, 60])
    def test_words_timed_without_gaps_dont_become_tiny_lines(self, count):
        words = [{"word": f"w{i}", "start": i * 0.3, "end": (i + 1) * 0.3} for i in range(count)]
        lengths = [len(line.split()) for line in words_to_lines(words)]
        assert sum(lengths) == count
        assert min(lengths) >= 5 and max(lengths) <= 10

    def test_a_long_line_without_gaps_is_split_after_punctuation(self):
        text = "girl you girly. You just a flash you johnny wurlie again now".split()
        words = [{"word": w, "start": i * 0.3, "end": (i + 1) * 0.3} for i, w in enumerate(text)]
        assert words_to_lines(words) == ["girl you girly.", "You just a flash you johnny wurlie again now"]

    def test_without_times_the_plain_text_is_used(self):
        data = answer([("one", 0, 1), ("two", 1, 2)], text="one two\nthree")
        del data["candidates"][0]["content"]["parts"][0]["audioTranscription"]["words"][1]["startOffset"]
        assert parse_answer(data) == ["one two", "three"]
        assert parse_answer({"candidates": [{"content": {"parts": [{"text": "a\n\nb"}]}}]}) == ["a", "b"]


class TestRefusals:
    @pytest.mark.parametrize("data, message", [
        (answer([("a", 0, 1)], reason="RECITATION"), "published lyrics"),
        (answer([("a", 0, 1)], reason="MAX_TOKENS"), "cut off"),
        ({"promptFeedback": {"blockReason": "SAFETY"}}, "SAFETY"),
        ({"candidates": [{"finishReason": "STOP"}]}, "no words"),
        ({}, "no words"),
    ])
    def test_no_usable_text_is_explained(self, data, message):
        with pytest.raises(GoogleLyricsError, match=message):
            parse_answer(data)


class TestRequest:
    @pytest.fixture(autouse=True)
    def small_audio(self, monkeypatch):
        monkeypatch.setattr(google_lyrics, "_compressed", lambda path, ffmpeg: b"mp3")

    def test_sends_the_audio_and_the_key_only_in_the_header(self, monkeypatch):
        sent = []

        def urlopen(request, timeout):
            sent.append(request)
            return io.BytesIO(json.dumps(answer([("wah", 0, 0.4), ("gwaan", 0.5, 1)])).encode())
        monkeypatch.setattr(google_lyrics.urllib.request, "urlopen", urlopen)
        found = transcribe("vocals.wav", KEY, "ffmpeg")
        assert found == {"text": "wah gwaan", "lines": 1, "words": 2, "model": "gemini-transcribe-1"}
        assert sent[0].get_header("X-goog-api-key") == KEY
        assert KEY not in sent[0].full_url and KEY.encode() not in sent[0].data
        assert json.loads(sent[0].data)["contents"][0]["parts"][0]["inlineData"] == {"mimeType": "audio/mp3", "data": "bXAz"}

    @pytest.mark.parametrize("code, body, message", [
        (400, '{"reason": "API_KEY_INVALID"}', "API key"), (403, "", "API key"), (429, "", "limit"),
        (503, "", "busy"), (404, "", "model"), (400, "User location is not supported", "country"), (400, "", "HTTP 400"),
    ])
    def test_http_errors_are_explained(self, monkeypatch, code, body, message):
        def urlopen(request, timeout):
            raise urllib.error.HTTPError(request.full_url, code, "x", {}, io.BytesIO(body.encode()))
        monkeypatch.setattr(google_lyrics.urllib.request, "urlopen", urlopen)
        with pytest.raises(GoogleLyricsError, match=message):
            transcribe("vocals.wav", KEY, "ffmpeg")

    def test_no_connection_is_explained(self, monkeypatch):
        def urlopen(request, timeout):
            raise urllib.error.URLError("offline")
        monkeypatch.setattr(google_lyrics.urllib.request, "urlopen", urlopen)
        with pytest.raises(GoogleLyricsError, match="internet"):
            transcribe("vocals.wav", KEY, "ffmpeg")

    def test_too_long_a_recording_is_not_sent(self, monkeypatch):
        monkeypatch.setattr(google_lyrics, "MAX_AUDIO_BYTES", 2)
        with pytest.raises(GoogleLyricsError, match="too long"):
            transcribe("vocals.wav", KEY, "ffmpeg")
