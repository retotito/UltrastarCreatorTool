"""Recording the maintainer's note corrections as training examples (docs/plans/note-learning.md).

The editor (dev version only) sends events: a note changed, added or removed, and what was listened to. They are
appended per song to `<folder>/<session id>/events.jsonl`. Once per song the song's details go into `song.json` and
what there is to hear in the vocals into `frames.npz` (pitch, loudness and a sound picture every 10 ms), so the examples can still be
trained on when the song is deleted. No audio is copied.
"""

import hashlib
import json
import os
import re
import time
from typing import Callable, Optional

import numpy as np

EVENT_KINDS = ("start", "change", "add", "remove", "listen", "lesson")
MAX_EVENTS = 1000              # per request
MAX_EVENT_BYTES = 50_000       # one event as JSON
FRAME_HOP_SEC = 0.01
MEL_BANDS = 64                 # the sound picture: 64 frequency bands up to 8 kHz
MEL_WINDOW_SEC = 0.025
_SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class InvalidEvents(ValueError):
    pass


def song_folder(folder: str, session_id: str) -> str:
    if not _SESSION_ID.match(session_id or ""):
        raise InvalidEvents("Not a session id")
    return os.path.join(folder, session_id)


def validate_events(events) -> list:
    """The events as sent, checked: a list of objects with a known `kind`, not too many, not too large."""
    if not isinstance(events, list) or not events:
        raise InvalidEvents("events must be a non-empty list")
    if len(events) > MAX_EVENTS:
        raise InvalidEvents(f"At most {MAX_EVENTS} events per request")
    for event in events:
        if not isinstance(event, dict) or event.get("kind") not in EVENT_KINDS:
            raise InvalidEvents(f"Each event needs a kind: {', '.join(EVENT_KINDS)}")
        if len(json.dumps(event)) > MAX_EVENT_BYTES:
            raise InvalidEvents("An event is too large")
    return events


def append_events(folder: str, session_id: str, events: list) -> int:
    """Append the checked events to the song's events.jsonl, each with the time it was received. Returns how many."""
    events = validate_events(events)
    target = song_folder(folder, session_id)
    os.makedirs(target, exist_ok=True)
    received = round(time.time(), 3)
    with open(os.path.join(target, "events.jsonl"), "a", encoding="utf-8") as f:
        for event in events:
            f.write(json.dumps({**event, "received": received}, ensure_ascii=False) + "\n")
    return len(events)


def count_corrections(folder: str, session_id: str) -> int:
    """How many corrections by hand the song's events.jsonl holds (undo, redo and listening don't count)."""
    path = os.path.join(song_folder(folder, session_id), "events.jsonl")
    if not os.path.exists(path):
        return 0
    count = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                event = json.loads(line)
            except ValueError:   # a line cut off by a crash
                continue
            count += event.get("kind") in ("change", "add", "remove") and event.get("source") == "edit"
    return count


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def song_info(session: dict) -> dict:
    """What an example needs to know about its song: names, language and how the notes were made. The vocals by
    name, size and checksum, not the audio."""
    result = session.get("result") or {}
    vocals = session.get("vocal_audio")
    info = {
        "artist": session.get("artist", ""), "title": session.get("title", ""),
        "language": session.get("language"), "language2": session.get("language2"),
        "bpm": result.get("bpm"), "gap_ms": result.get("gap_ms"),
        "alignment_method": result.get("alignment_method"), "pitch_method": result.get("pitch_method"),
        "vocals": None,
    }
    if vocals and os.path.isfile(vocals):
        info["vocals"] = {"name": os.path.basename(vocals), "bytes": os.path.getsize(vocals), "sha256": _sha256(vocals)}
    return info


def write_song_info(folder: str, session_id: str, session: dict) -> bool:
    """song.json, once per song (the first recording). Returns whether it was written now."""
    path = os.path.join(song_folder(folder, session_id), "song.json")
    if os.path.exists(path):
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({**song_info(session), "recorded_from": round(time.time(), 3)}, f, ensure_ascii=False, indent=1)
    return True


def loudness_db(audio: np.ndarray, sample_rate: int, hop_sec: float = FRAME_HOP_SEC) -> np.ndarray:
    """Loudness of mono `audio` every `hop_sec` (RMS of the frame around each step, in dB; -100 for silence)."""
    hop = max(1, int(round(sample_rate * hop_sec)))
    count = int(np.ceil(len(audio) / hop))
    padded = np.pad(audio.astype(np.float64), (hop, 2 * hop))
    frames = np.lib.stride_tricks.sliding_window_view(padded, 2 * hop)[::hop][:count]
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    return np.where(rms > 1e-5, 20 * np.log10(np.maximum(rms, 1e-5)), -100.0).astype(np.float32)


def _mel_filters(sample_rate: int, n_fft: int, bands: int) -> np.ndarray:
    """Triangular filters, evenly spaced on the mel scale from 0 Hz to half the sample rate: (bands, n_fft / 2 + 1)."""
    top = 2595 * np.log10(1 + sample_rate / 2 / 700)
    edges = 700 * (10 ** (np.linspace(0, top, bands + 2) / 2595) - 1)
    freqs = np.fft.rfftfreq(n_fft, 1 / sample_rate)
    low, mid, high = edges[:-2, None], edges[1:-1, None], edges[2:, None]
    return np.maximum(0, np.minimum((freqs - low) / (mid - low), (high - freqs) / (high - mid)))


def sound_picture(audio: np.ndarray, sample_rate: int, hop_sec: float = FRAME_HOP_SEC,
                  bands: int = MEL_BANDS) -> np.ndarray:
    """How much energy `audio` has in each frequency band every `hop_sec`, in dB (-100 for silence), as float16
    (steps, bands): it tells a hiss, a click and a vowel apart, which pitch and loudness can't. Each step is the
    middle of its window, as in `loudness_db`."""
    hop = max(1, int(round(sample_rate * hop_sec)))
    window = int(round(sample_rate * MEL_WINDOW_SEC))
    n_fft = max(1024, 2 ** int(np.ceil(np.log2(window))))   # fine enough for the narrow low bands
    count = int(np.ceil(len(audio) / hop))
    padded = np.pad(audio.astype(np.float32), (window // 2, window + hop))
    frames = np.lib.stride_tricks.sliding_window_view(padded, window)[::hop][:count]
    hann = np.hanning(window).astype(np.float32)
    filters = _mel_filters(sample_rate, n_fft, bands)
    out = np.empty((count, bands), dtype=np.float16)
    for i in range(0, count, 2000):   # in parts: a whole song at once takes hundreds of MB
        power = np.abs(np.fft.rfft(frames[i:i + 2000] * hann, n_fft)) ** 2 / hann.sum() ** 2
        out[i:i + 2000] = 10 * np.log10(np.maximum(power @ filters.T, 1e-10))
    return out


def compute_frames(vocal_path: str, pitch: Callable[[str], dict], load: Optional[Callable] = None) -> dict:
    """The vocals' curves every 10 ms: `times`, `f0` (Hz, 0 = unvoiced) from `pitch` (detect_pitches_fcpe's format)
    `loudness_db` and `mel_db` (the sound picture), on the same times."""
    if load is None:
        import librosa
        load = lambda p: librosa.load(p, sr=16000, mono=True)
    audio, sample_rate = load(vocal_path)
    found = pitch(vocal_path)
    times = np.arange(int(np.ceil(len(audio) / (sample_rate * FRAME_HOP_SEC)))) * FRAME_HOP_SEC
    f0 = np.interp(times, np.asarray(found["times"], float), np.asarray(found["frequencies"], float), left=0, right=0)
    return {"times": times.astype(np.float32), "f0": f0.astype(np.float32),
            "loudness_db": loudness_db(audio, sample_rate)[:len(times)],
            "mel_db": sound_picture(audio, sample_rate)[:len(times)], "method": str(found.get("method", ""))}


def ensure_frames(folder: str, session_id: str, vocal_path: Optional[str], pitch: Callable[[str], dict]) -> bool:
    """frames.npz for the song, once (the first recording; a pitch run takes a few seconds). Returns whether it was
    made now. Nothing without vocals."""
    path = os.path.join(song_folder(folder, session_id), "frames.npz")
    if os.path.exists(path) or not vocal_path or not os.path.isfile(vocal_path):
        return False
    frames = compute_frames(vocal_path, pitch)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temp = path + ".tmp.npz"
    np.savez_compressed(temp, **frames)
    os.replace(temp, path)
    return True
