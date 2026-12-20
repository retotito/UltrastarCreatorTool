"""Lyrics from Google's speech model (Gemini Transcribe), with the user's own API key: for languages and accents
Whisper doesn't know, e.g. Jamaican Patois.

The only transcription that leaves the computer: the vocals are sent to Google, and only when the user asks for it.
The key is kept in its own file, readable by the user only, never in a song, a log or an answer to the window.
API: https://ai.google.dev/gemini-api/docs/generate-content/transcribe
"""

import base64
import json
import os
import subprocess
import tempfile
import urllib.error
import urllib.request
from typing import Dict, List, Optional

from services.lyric_lines import words_to_lines

MODEL = "gemini-transcribe-1"
API = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
TIMEOUT_SEC = 300
MAX_AUDIO_BYTES = 14_000_000   # a request may have 20 MB, and base64 adds a third (14 MB: about 29 min at 64 kbit/s)


class GoogleLyricsError(Exception):
    """With a message for the user."""


# ──── The key ────

def read_key(path: str) -> Optional[str]:
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip() or None
    except FileNotFoundError:
        return None


def save_key(path: str, key: str) -> None:
    key = key.strip()
    if not (20 <= len(key) <= 200) or not key.isascii() or not key.isprintable() or " " in key:
        raise GoogleLyricsError("This doesn't look like a Google API key. Copy the whole key and paste it again.")
    # Created readable by this user only (not written first and protected afterwards)
    temporary = f"{path}.new"
    if os.path.exists(temporary):
        os.remove(temporary)
    with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        f.write(key)
    os.replace(temporary, path)


def delete_key(path: str) -> None:
    if os.path.exists(path):
        os.remove(path)


# ──── The answer ────

def _seconds(offset) -> Optional[float]:
    """"1.200s" → 1.2"""
    try:
        return float(str(offset).rstrip("s"))
    except ValueError:
        return None


def parse_answer(answer: dict) -> List[str]:
    """The song's lines from Google's answer. Raises GoogleLyricsError when there is no (complete) text."""
    blocked = (answer.get("promptFeedback") or {}).get("blockReason")
    candidate = (answer.get("candidates") or [{}])[0]
    reason = blocked or candidate.get("finishReason") or "STOP"
    if reason == "RECITATION":
        raise GoogleLyricsError("Google refused this song: it recognised published lyrics. "
                                "Try LRCLIB, or Whisper on the vocals.")
    if reason == "MAX_TOKENS":
        raise GoogleLyricsError("Google's answer was cut off before the end of the song. Try again.")
    if reason != "STOP":
        raise GoogleLyricsError(f"Google refused this song ({reason}). Try LRCLIB, or Whisper on the vocals.")

    words, texts, timed = [], [], True
    for part in (candidate.get("content") or {}).get("parts") or []:
        transcription = part.get("audioTranscription") or {}
        text = (transcription.get("text") or part.get("text") or "").strip()
        if text:
            texts.append(text)
        part_words = []
        for w in transcription.get("words") or []:
            word = (w.get("word") or "").strip()
            start, end = _seconds(w.get("startOffset")), _seconds(w.get("endOffset"))
            if not word:
                continue
            if start is None or end is None:
                timed = False
                continue
            part_words.append({"word": word, "start": start, "end": end})
        if text and not part_words:
            timed = False
        words += part_words
    # Without a time for every word the plain text is used, so that no word is lost
    lines = words_to_lines(words) if timed and words else [ln.strip() for t in texts for ln in t.splitlines() if ln.strip()]
    if not lines:
        raise GoogleLyricsError("Google heard no words in these vocals.")
    return lines


# ──── The request ────

def _compressed(audio_path: str, ffmpeg: str) -> bytes:
    """The vocals as a small mono MP3 (Google mixes to mono and 16 kHz anyway)."""
    with tempfile.TemporaryDirectory() as folder:
        target = os.path.join(folder, "vocals.mp3")
        done = subprocess.run([ffmpeg, "-v", "error", "-i", audio_path, "-vn", "-map_metadata", "-1", "-ac", "1",
                               "-ar", "24000", "-b:a", "64k", target],
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=TIMEOUT_SEC)
        if done.returncode != 0 or not os.path.exists(target):
            raise GoogleLyricsError("The vocals couldn't be prepared for sending.")
        with open(target, "rb") as f:
            return f.read()


def _http_message(code: int, body: str) -> str:
    if code in (401, 403) or "API_KEY_INVALID" in body or "API key" in body:
        return "Google didn't accept the API key. Check it under \"Google key…\"."
    if code == 429:
        return "Google's limit for this key is reached. Wait a little, or check your plan in Google AI Studio."
    if code == 404:
        return f"Google no longer offers this model ({MODEL}). An app update is needed."
    if code >= 500:
        return "Google's service is busy right now. Try again in a minute."
    if "location is not supported" in body:
        return "Google doesn't offer this service in your country."
    return f"Google refused the request (HTTP {code})."


def transcribe(audio_path: str, key: str, ffmpeg: Optional[str]) -> Dict:
    """{text, lines, words, model} of the vocals. Raises GoogleLyricsError with a message for the user."""
    if not ffmpeg:
        raise GoogleLyricsError("ffmpeg is missing, so the vocals can't be prepared for sending.")
    audio = _compressed(audio_path, ffmpeg)
    if len(audio) > MAX_AUDIO_BYTES:
        raise GoogleLyricsError("This recording is too long to send to Google (about 29 minutes at most).")
    # No language is named: with "English" the model could write Patois as standard English
    body = {
        "contents": [{"parts": [{"inlineData": {"mimeType": "audio/mp3", "data": base64.b64encode(audio).decode()}}]}],
        "generationConfig": {"audioTranscriptionConfig": {"wordTimestamp": True}},
    }
    request = urllib.request.Request(API, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SEC) as response:
            answer = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise GoogleLyricsError(_http_message(error.code, error.read().decode("utf-8", "replace"))) from None
    except (OSError, ValueError):
        raise GoogleLyricsError("Google couldn't be reached. Check your internet connection.") from None
    lines = parse_answer(answer)
    return {"text": "\n".join(lines), "lines": len(lines), "words": sum(len(ln.split()) for ln in lines), "model": MODEL}
