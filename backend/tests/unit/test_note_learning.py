"""Recording note corrections as training examples (services/note_learning.py)."""

import json

import numpy as np
import pytest

from services.note_learning import (InvalidEvents, append_events, compute_frames, count_corrections, ensure_frames,
                                    loudness_db, song_info, sound_picture, write_song_info)


def test_events_are_appended_per_song(tmp_path):
    assert append_events(str(tmp_path), "abc123", [{"kind": "start"}, {"kind": "change", "before": {"pitch": 60}}]) == 2
    append_events(str(tmp_path), "abc123", [{"kind": "listen"}])
    lines = [json.loads(l) for l in (tmp_path / "abc123" / "events.jsonl").read_text().splitlines()]
    assert [e["kind"] for e in lines] == ["start", "change", "listen"]
    assert all("received" in e for e in lines)


def test_only_corrections_by_hand_are_counted(tmp_path):
    assert count_corrections(str(tmp_path), "s1") == 0
    append_events(str(tmp_path), "s1", [{"kind": "start"}, {"kind": "change", "source": "edit"}, {"kind": "listen"},
                                        {"kind": "add", "source": "edit"}, {"kind": "change", "source": "undo"}])
    with open(tmp_path / "s1" / "events.jsonl", "a") as f:
        f.write('{"kind": "cha')   # cut off
    assert count_corrections(str(tmp_path), "s1") == 2


@pytest.mark.parametrize("events", [[], {"kind": "change"}, [{"kind": "delete everything"}], ["text"],
                                    [{"kind": "change", "x": "a" * 60_000}], [{"kind": "listen"}] * 1001])
def test_unexpected_events_are_refused(tmp_path, events):
    with pytest.raises(InvalidEvents):
        append_events(str(tmp_path), "abc123", events)
    assert not (tmp_path / "abc123").exists()


def test_a_session_id_cant_leave_the_folder(tmp_path):
    for bad in ("../x", "a/b", "", "."):
        with pytest.raises(InvalidEvents):
            append_events(str(tmp_path), bad, [{"kind": "start"}])


def test_song_info_names_the_vocals_without_copying_them(tmp_path):
    vocals = tmp_path / "v.wav"
    vocals.write_bytes(b"abc")
    session = {"artist": "A", "title": "B", "language": "en", "vocal_audio": str(vocals),
               "result": {"bpm": 600, "gap_ms": 1000, "pitch_method": "FCPE + GAME"}}
    info = song_info(session)
    assert info["vocals"] == {"name": "v.wav", "bytes": 3,
                              "sha256": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"}
    assert (info["bpm"], info["pitch_method"]) == (600, "FCPE + GAME")
    assert write_song_info(str(tmp_path), "s1", session)
    assert not write_song_info(str(tmp_path), "s1", {**session, "title": "changed"})   # once per song
    assert json.loads((tmp_path / "s1" / "song.json").read_text())["title"] == "B"


def test_loudness_follows_the_voice():
    sr = 16000
    t = np.arange(sr) / sr
    audio = np.where(t < 0.5, 0.0, 0.5 * np.sin(2 * np.pi * 220 * t))
    db = loudness_db(audio, sr)
    assert len(db) == 100
    assert db[20] == -100.0
    assert -10 < db[80] < -8     # RMS of a 0.5 sine: -9 dB


def test_the_sound_picture_tells_a_hiss_from_a_vowel():
    sr = 16000
    t = np.arange(sr) / sr
    noise = np.random.default_rng(0).normal(size=sr)
    hiss = 0.1 * np.diff(noise, prepend=0)                    # energy at the top, as "sch"
    vowel = 0.1 * sum(np.sin(2 * np.pi * 220 * k * t) for k in range(1, 5))
    picture = sound_picture(np.where(t < 0.5, hiss, vowel), sr)
    assert picture.shape == (100, 64) and picture.dtype == np.float16
    low, high = picture[:, :20].max(axis=1), picture[:, 45:].max(axis=1)
    assert (high[5:47] > low[5:47]).all()
    assert (low[53:95] > high[53:95] + 20).all()
    assert (sound_picture(np.zeros(sr), sr) == -100).all()


def test_frames_put_pitch_and_loudness_on_one_time_grid(tmp_path):
    sr = 16000
    audio = 0.5 * np.sin(2 * np.pi * 220 * np.arange(sr) / sr)
    pitch = lambda path: {"times": np.arange(0, 1, 0.02), "frequencies": np.full(50, 220.0), "method": "test"}
    frames = compute_frames("v.wav", pitch, load=lambda path: (audio, sr))
    assert len(frames["times"]) == len(frames["f0"]) == len(frames["loudness_db"]) == 100
    assert frames["f0"][50] == pytest.approx(220.0)
    assert frames["method"] == "test"

    assert not ensure_frames(str(tmp_path), "s1", str(tmp_path / "missing.wav"), pitch)   # no vocals: nothing
    vocals = tmp_path / "v.wav"
    import soundfile
    soundfile.write(str(vocals), audio, sr)
    assert ensure_frames(str(tmp_path), "s1", str(vocals), pitch)
    assert not ensure_frames(str(tmp_path), "s1", str(vocals), pitch)                       # once per song
    saved = np.load(tmp_path / "s1" / "frames.npz")
    assert len(saved["f0"]) == len(saved["mel_db"]) == 100
