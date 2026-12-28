"""The note model that is taught note by note (services/note_teaching.py)."""

import json

import numpy as np
import pytest

from services.note_teaching import NoteModel, Sound, Teacher, ends_softly, examples_of, lessons_from_events, score, summarize

GRID = {"bpm": 600, "gapMs": 0}      # one beat = 25 ms


def song(notes, hiss=0.08, seconds=30):
    """Frames of a song: at each (start, end) a vowel, with a hiss of `hiss` s before it, silence between."""
    n = seconds * 100
    mel, loud, f0 = np.full((n, 64), -90.0), np.full(n, -60.0), np.zeros(n)
    for start, end in notes:
        a, b, h = round(start * 100), round(end * 100), round((start - hiss) * 100)
        mel[h:a, 45:], loud[h:a] = -40, -25
        mel[a:b, 3:25], mel[a:b, 45:], loud[a:b], f0[a:b] = -20, -60, -12, 220
    return {"mel_db": mel.astype(np.float16), "loudness_db": loud, "f0": f0}


def note(i, start, end):
    return {"id": i, "type": "normal", "start": round(start, 4), "end": round(end, 4), "pitch": 60}


SUNG = [(1 + i, 1.3 + i) for i in range(25)]


def lesson(i, before, after, proposal=None, **extra):
    return {"kind": "lesson", "answer": "shown", "before": before, "after": after, "grid": GRID,
            "proposal": proposal or {"start": before["start"], "end": before["end"]}, **extra}


def test_untaught_it_starts_on_the_vowel_and_ends_with_it():
    sound = Sound(song(SUNG))
    p = NoteModel().propose(sound, note(1, 0.93, 1.42))       # the pipeline's start is in the hiss, its end in the silence
    assert p["start"]["time"] == pytest.approx(1.0, abs=0.021)
    assert p["end"]["time"] == pytest.approx(1.3, abs=0.021)
    assert p["start"]["reason"] in ("the vowel begins there", "the singing begins there", "the voice comes in there")


def test_it_learns_the_maintainers_way():
    # This maintainer ends every note 100 ms before the vowel does
    sound = Sound(song(SUNG))
    before = [note(i, s - 0.07, e + 0.05) for i, (s, e) in enumerate(SUNG)]
    lessons = [{"before": b, "after": note(i, s, e - 0.1), "weight": 1.0} for i, (b, (s, e)) in enumerate(zip(before, SUNG))]
    model = NoteModel.learn([examples_of(sound, l) for l in lessons[:20]])
    off = lambda m: np.mean([abs(m.propose(sound, before[i])["end"]["time"] - (SUNG[i][1] - 0.1)) for i in range(20, 25)])
    assert off(NoteModel()) > 0.05
    assert off(model) < off(NoteModel())
    assert model.propose(sound, before[22])["start"]["time"] == pytest.approx(SUNG[22][0], abs=0.021)


def test_letters_after_the_vowel():
    assert all(map(ends_softly, ["run. ", "gir", "moun", "cool ", "soir ", "vole ", "child, ", "worl", "fire ", "seems"]))
    assert not any(map(ends_softly, ["the ", "you", "lie ", "no", "is ", "watch", "rez ", "wake ", "~ ", "", None, "je "]))


def test_taught_it_cuts_off_a_sung_on_n_where_the_vowel_ends():
    frames, vowel = song(SUNG), [0.12 + 0.02 * (i % 5) for i in range(len(SUNG))]
    for (start, end), v in zip(SUNG, vowel):                          # a bright vowel, then a hummed n, just as loud
        a, b, n = round(start * 100), round(end * 100), round((start + v) * 100)
        frames["mel_db"][a:n, 25:], frames["mel_db"][n:b, 25:] = -35, -55
    sound = Sound(frames)
    run = [{**note(i, s, e), "syllable": "run "} for i, (s, e) in enumerate(SUNG)]
    lessons = [{"before": r, "after": {**r, "end": r["start"] + v}, "weight": 1.0} for r, v in zip(run, vowel)]
    model = NoteModel.learn([examples_of(sound, l) for l in lessons[:20]])
    for r, v in zip(run[20:], vowel[20:]):
        assert model.propose(sound, r)["end"]["time"] == pytest.approx(r["start"] + v, abs=0.021)


def test_taught_it_cuts_a_long_fading_end_where_the_fading_begins():
    held = [(1 + 1.5 * i, 2 + 1.5 * i) for i in range(18)]
    frames = song(held)
    for start, _ in held:                                             # sung for 0.3 s, then 0.7 s of echo
        a = round(start * 100)
        frames["loudness_db"][a + 30:a + 100] = np.linspace(-15, -35, 70)
    sound = Sound(frames)
    lessons = [{"before": note(i, s, e), "after": note(i, s, s + 0.36), "weight": 1.0} for i, (s, e) in enumerate(held)]
    model = NoteModel.learn([examples_of(sound, l) for l in lessons[:15]])
    end = model.propose(sound, note(17, *held[17]))["end"]["time"]   # 640 ms earlier
    assert end == pytest.approx(held[17][0] + 0.36, abs=0.06)


def test_a_proposal_stays_between_the_notes_beside_it():
    sound = Sound(song(SUNG))
    p = NoteModel().propose(sound, note(2, 1.1, 1.2), prev=note(1, 0.8, 1.08), next=note(3, 1.22, 1.4))
    assert 1.08 <= p["start"]["time"] < p["end"]["time"] <= 1.221


def test_it_finds_the_sung_pitch_and_leaves_a_right_one():
    sound = Sound(song(SUNG))                                        # sung at 220 Hz: MIDI 57
    pitch = lambda **n: NoteModel().propose(sound, {**note(1, 1.0, 1.3), **n}).get("pitch")
    assert [pitch(pitch=p)["pitch"] for p in (57, 58, 54, 62, 45, 69)] == [57] * 6
    assert pitch(pitch=60, type="rap") is None
    # Too short to tell: back to where the pipeline had it, or left alone
    short = {**note(1, 1.0, 1.04), "pitch": 60}
    find = lambda n: NoteModel().best_pitch(sound, n, 1.0, 1.04)["pitch"]
    assert (find({**short, "original": {"pitch": 58}}), find(short), find({**short, "pitch": 57})) == (58, 60, 57)
    assert NoteModel().best_pitch(sound, note(1, 0.5, 0.6), 0.5, 0.6) is None    # nothing is sung there


def test_lessons_are_the_final_answers():
    a, b, c = note(1, 1, 1.5), note(1, 1.1, 1.5), note(1, 1.05, 1.4)
    silent = [{"kind": "change", "before": a, "after": b}, {"kind": "change", "before": b, "after": c}]
    [only] = lessons_from_events(silent)
    assert (only["before"], only["after"], only["weight"]) == (a, c, 0.5)
    [taught] = lessons_from_events(silent + [lesson(1, b, c)])        # with T: the lesson counts, not its steps
    assert (taught["before"], taught["after"], taught["weight"]) == (a, c, 1.0)
    # Corrected, opened again (other ids, a finer grid) and only then taught with T, T: still where the pipeline had it
    again = note(7, 1.06, 1.41)
    [joined] = lessons_from_events(silent + [{"kind": "start"}, lesson(7, again, again)])
    assert (joined["before"], joined["after"], joined["weight"]) == (a, again, 1.0)
    assert lessons_from_events(silent + [{"kind": "lesson", "answer": "cancelled", "before": a}]) == []
    assert lessons_from_events(silent + [{"kind": "remove", "before": c}]) == []
    # Opened again, the same id can be another note
    assert len(lessons_from_events(silent + [{"kind": "start"}] + silent)) == 2


def test_a_split_note_says_nothing_about_its_end():
    cut = note(1, 1, 1.2)
    [l] = lessons_from_events([{"kind": "change", "before": note(1, 1, 1.5), "after": cut},
                               {"kind": "add", "source": "edit", "before": None, "after": note(9, 1.2, 1.5)}])
    assert l["end"] is False
    assert set(examples_of(Sound(song(SUNG)), l)) == {"start"}


def test_the_score_counts_first_tries_in_beats():
    before = note(1, 1.0, 1.5)
    events = [lesson(1, before, note(1, 1.1, 1.4), {"start": 1.1, "end": 1.425}),
              lesson(2, before, note(2, 1.1, 1.4), {"start": 1.0, "end": 1.4}, split=True),
              {"kind": "lesson", "answer": "cancelled", "before": before}]
    tries = score(events)
    assert [(t["start"], t["end"], t["was_start"]) for t in tries] == [(0, 1, 4), (4, None, 4)]
    # Changed during the lesson: a test. Changed before T, or taught a second time: none
    change = {"kind": "change", "before": before, "after": note(1, 1.1, 1.4), "at": 50}
    taught = lesson(1, before, note(1, 1.1, 1.4))
    assert len(score([change, {**taught, "startedAt": 40}])) == 1
    assert len(score([change, {**taught, "startedAt": 60}])) == 0
    assert len(score([taught, taught])) == 1
    total = summarize(tries)["all"]
    assert total["start"] == {"of": 2, "exact": 1, "close": 1, "untouched_close": 0}
    assert total["pitch"]["of"] == 0                         # not asked for a pitch
    [tried] = score([lesson(3, before, {**before, "pitch": 62}, {"start": 1.0, "end": 1.5, "pitch": 62})])
    assert (tried["pitch"], tried["was_pitch"]) == (0, 2)
    assert total["end"] == {"of": 1, "exact": 0, "close": 1, "untouched_close": 0}


def test_the_teacher_learns_from_every_new_lesson(tmp_path):
    teacher = Teacher(str(tmp_path / "none"))
    assert teacher.status()["lessons"] == 0                    # nothing recorded yet
    teacher = Teacher(str(tmp_path))
    folder = tmp_path / "s1"
    folder.mkdir()
    events = folder / "events.jsonl"
    events.write_text(json.dumps(lesson(1, note(1, 0.93, 1.35), note(1, 1, 1.3))) + "\n")
    assert teacher.propose("s1", note(2, 1.93, 2.35)) is None  # the voice isn't read yet
    np.savez(folder / "frames.npz", **song(SUNG))
    assert teacher.propose("s1", note(2, 1.93, 2.35))["start"]["time"] == pytest.approx(2.0, abs=0.021)
    assert teacher.status()["lessons"] == 1
    with open(events, "a") as f:
        f.write(json.dumps(lesson(2, note(2, 1.93, 2.35), note(2, 2, 2.3))) + "\n")
    status = teacher.status()
    assert (status["lessons"], status["tries"]) == (2, 2)
