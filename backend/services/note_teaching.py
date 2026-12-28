"""The note model: where a note should start and end and at which pitch, taught note by note (docs/plans/note-learning.md).

For each end of a note there are candidate moments, one every 10 ms around where it is now. Each gets a score from
what there is to hear there (does the voice get louder, does a hiss turn into a vowel, does the sound change) and how
far it moves the note; the best one is the proposal. The weights of that score start as a fixed rule (`START_RULE`,
`END_RULE`: start and end on the vowel) and are fitted to the lessons, staying near the rule while there are few.
The pitch is scored in the same way, by how much of the note is sung at each semitone, but with a fixed rule: nearly
all lessons keep the pitch, so learning from them only teaches it never to move one.
"""

import json
import os
import re
from typing import Optional

import numpy as np

HOP_SEC = 0.01
REACH_SEC = {"start": (0.35, 0.35), "end": (0.9, 0.35)}   # how far earlier and later each can be moved
FADE_DB = 3.0                           # a note fades from here on, against its own loudness
MIN_LENGTH_SEC = 0.03
SPAN = 4                                # steps (40 ms) looked at on each side of a candidate
FIT_STRENGTH = 1.0                      # how strongly the weights are held at the rule
SILENT_WEIGHT = 0.5                     # a correction recorded without T counts half

FEATURES = ("earlier", "later", "far", "louder", "softer", "vowel_after", "vowel_before", "to_vowel", "from_vowel",
            "voiced_after", "voiced_before", "sound_change", "loud_after", "loud_before", "short", "long",
            "fading", "other_sound", "soft_move", "soft_fading", "soft_other_sound", "tilde_move", "duller")
_START = dict(earlier=-1.2, later=-0.8, far=-0.5, louder=0.8, to_vowel=0.8, vowel_after=0.5, voiced_after=0.8,
              sound_change=0.5, loud_after=0.5)
_END = dict(earlier=-0.8, later=-1.2, far=-0.5, softer=0.8, from_vowel=0.8, vowel_before=0.5, voiced_before=0.8,
            sound_change=0.5, loud_before=0.5, fading=-1.0, other_sound=-0.5, soft_move=-0.5,
            soft_other_sound=-0.5, duller=1.0)
START_RULE = np.array([_START.get(name, 0.0) for name in FEATURES])
END_RULE = np.array([_END.get(name, 0.0) for name in FEATURES])

PITCH_REACH = 12                        # semitones up and down
PITCH_FEATURES = ("sung", "sung_middle", "sung_octave", "stays", "far")
PITCH_RULE = np.array([5.0, 5.0, 1.0, 1.0, -0.3])
PITCH_SURE, PITCH_SUNG_SEC = 0.95, 0.06      # what is heard counts from here on; else the pipeline's pitch


class Sound:
    """What there is to hear in a song's vocals (frames.npz), as curves every 10 ms."""

    def __init__(self, frames):
        mel = np.asarray(frames["mel_db"], dtype=np.float32)
        self.loud = np.maximum(np.asarray(frames["loudness_db"], dtype=np.float32), -60)
        f0 = np.asarray(frames["f0"], dtype=np.float64)
        self.voiced = (f0 > 0).astype(np.float32)
        self.midi = np.where(f0 > 0, 69 + 12 * np.log2(np.maximum(f0, 1) / 440), np.nan)
        mel = np.maximum(mel, -90)
        self.vowel = np.clip((mel[:, 3:25].mean(1) - mel[:, 45:].mean(1)) / 20, -2, 2)   # low against high: a vowel is > 0
        self.bright = mel[:, 26:].mean(1)      # above ~1.3 kHz: it falls away where a vowel turns into an r, l, n or m
        self.shape = mel - mel.mean(1, keepdims=True)                                    # the colour, without loudness
        self.steps = len(mel)
        self._sums = {}

    def window(self, curve: np.ndarray, first: np.ndarray, last: np.ndarray) -> np.ndarray:
        """Mean of `curve` over the steps first..last-1, for each pair."""
        if id(curve) not in self._sums:      # one running sum per curve: a song's curves never change
            self._sums[id(curve)] = np.concatenate([np.zeros((1,) + curve.shape[1:]),
                                                    np.cumsum(curve, axis=0, dtype=np.float64)])
        total = self._sums[id(curve)]
        first, last = np.clip(first, 0, self.steps), np.clip(last, 0, self.steps)
        width = np.maximum(last - first, 1).reshape((-1,) + (1,) * (curve.ndim - 1))
        return (total[last] - total[first]) / width


VOWELS = "aeiouyàáâäãåæèéêëìíîïòóôöõøœùúûüÿý"


def ends_softly(syllable: str) -> bool:
    """Whether an r, l, n or m follows the syllable's last vowel ("run", "gir", "vole", "child"). They can be sung on
    like the vowel, but the maintainer's note ends with the vowel. A silent e at the end is not that vowel."""
    letters = re.sub(r"[\W\d_]", "", str(syllable or "").lower())
    silent_e = re.match(rf"(.*[{VOWELS}][^{VOWELS}]+)es?$", letters)
    after = re.search(rf"[{VOWELS}]([^{VOWELS}]*)$", silent_e[1] if silent_e else letters)
    return bool(after and after[1][:1] in tuple("rlnm"))


def candidates(sound: Sound, now: float, other: float, side: str, limits=(None, None)) -> np.ndarray:
    """The moments (s) a start or end now at `now` can move to: not past the note's `other` end or the notes beside."""
    back, forth = REACH_SEC[side]
    k = np.arange(-round(back / HOP_SEC), round(forth / HOP_SEC) + 1)
    times = now + k * HOP_SEC
    keep = (times >= 0) & (times <= sound.steps * HOP_SEC)
    keep &= times <= other - MIN_LENGTH_SEC if side == "start" else times >= other + MIN_LENGTH_SEC
    low, high = limits
    if low is not None:
        keep &= times >= min(low, now)
    if high is not None:
        keep &= times <= max(high, now)
    return times[keep] if keep.any() else np.array([now])


def _inside(sound: Sound, start: float, at: np.ndarray) -> tuple:
    """How much of a note from `start` to each step of `at` is no longer the note itself: the time (in 0.1 s) it has
    been fading, weighted by how far, and the time it sounds different from its beginning."""
    first = int(round(start / HOP_SEC))
    last = max(int(at.max()), first + 1)
    loud, shape = sound.loud[first:last], sound.shape[first:last]
    if not len(loud):
        return np.zeros(len(at)), np.zeros(len(at))
    fade = np.clip((np.percentile(loud[:20], 80) - FADE_DB - loud) / 5, 0, 2)
    other = np.clip(np.abs(shape - shape[2:10].mean(0) if len(shape) > 2 else shape * 0).mean(1) / 5 - 1, 0, 2)
    upto = np.clip(at - first, 0, len(loud))
    return tuple(np.concatenate([[0], np.cumsum(c)])[upto] / 10 for c in (fade, other))


def features(sound: Sound, times: np.ndarray, now: float, other: float, side: str,
             syllable: str = "") -> np.ndarray:
    """What the score is made of, per candidate moment: (moments, FEATURES)."""
    at = np.round(times / HOP_SEC).astype(int)
    before, after = (at - SPAN, at), (at, at + SPAN)
    mean = lambda curve, span: sound.window(curve, *span)
    near = int(round(now / HOP_SEC))
    level = float(np.max(sound.loud[max(0, near - 40):near + 41], initial=-60))
    fading, other_sound = _inside(sound, other, at) if side == "end" else (np.zeros(len(at)), np.zeros(len(at)))
    here = sound.window(sound.bright, at - 5, at + 1)
    duller = np.clip((here - sound.window(sound.bright, at + 4, at + 11)) / 10, -1, 2) * (side == "end")
    move = (times - now) / 0.1
    loud = [np.clip((mean(sound.loud, s) - level) / 10, -3, 0) for s in (before, after)]
    vowel = [mean(sound.vowel, s) for s in (before, after)]
    voiced = [mean(sound.voiced, s) for s in (before, after)]
    change = np.abs(mean(sound.shape, after) - mean(sound.shape, before)).mean(1) / 5
    soft = float(side == "end" and ends_softly(syllable))
    tilde = float(side == "end" and str(syllable or "").strip().startswith("~"))
    moved = np.sign(move) * np.log1p(np.abs(move))
    length = np.log2(np.maximum(np.abs(other - times), MIN_LENGTH_SEC) / 0.12)
    return np.stack([
        np.maximum(-move, 0), np.maximum(move, 0), np.minimum(np.abs(move) ** 2 / 4, 2 + np.abs(move) / 4),
        np.maximum(loud[1] - loud[0], 0), np.maximum(loud[0] - loud[1], 0), vowel[1], vowel[0],
        np.maximum(vowel[1] - vowel[0], 0), np.maximum(vowel[0] - vowel[1], 0), voiced[1], voiced[0], change,
        loud[1], loud[0], np.maximum(-length, 0), np.maximum(length, 0),
        fading, other_sound, soft * moved, soft * fading, soft * other_sound, tilde * moved,
        duller], axis=1)


def pitch_features(sound: Sound, start: float, end: float, now: int) -> tuple:
    """(semitones, features) for a note from `start` to `end` at pitch `now`; (None, None) when nothing is sung there."""
    a, b = int(round(start / HOP_SEC)), max(int(round(end / HOP_SEC)), int(round(start / HOP_SEC)) + 1)
    third = (b - a) // 4
    pitches = np.arange(now - PITCH_REACH, now + PITCH_REACH + 1)

    def sung(first, last, shifts=(0,)):
        curve = sound.midi[first:last]
        curve = curve[~np.isnan(curve)]
        if not len(curve):
            return np.zeros(len(pitches))
        return sum(np.exp(-0.5 * ((curve[None, :] - pitches[:, None] - k) / 0.4) ** 2).mean(1) for k in shifts)

    whole = sung(a, b)
    if np.isnan(sound.midi[a:b]).all():
        return None, None
    away = np.abs(pitches - now)
    return pitches, np.stack([whole, sung(a + third, max(b - third, a + third + 1)), sung(a, b, (-12, 12)),
                              (away == 0).astype(float), away / 4], axis=1)


def chances(x: np.ndarray, weights: np.ndarray) -> np.ndarray:
    score = x @ weights
    p = np.exp(score - score.max())
    return p / p.sum()


def fit(rule: np.ndarray, examples: list, strength: float = FIT_STRENGTH, steps: int = 40) -> np.ndarray:
    """Weights under which the maintainer's moments are likely, held near `rule`. `examples`: (features per moment,
    how much each moment is the right one (sums to 1), how much the example counts). Convex: Newton's method."""
    if not examples:
        return rule.copy()

    # All examples in one table, filled up with moments that can't be chosen
    longest = max(len(y) for _, y, _ in examples)
    x = np.zeros((len(examples), longest, len(rule)))
    y = np.zeros((len(examples), longest))
    out = np.full((len(examples), longest), -np.inf)
    counts = np.array([c for _, _, c in examples], dtype=float)
    for i, (features_i, answer, _) in enumerate(examples):
        x[i, :len(answer)], y[i, :len(answer)], out[i, :len(answer)] = features_i, answer, 0.0
    wanted = counts @ np.einsum("nm,nmf->nf", y, x)

    def chances_of(w):
        points = x @ w + out
        top = points.max(1, keepdims=True)
        p = np.exp(points - top)
        total = p.sum(1, keepdims=True)
        return p / total, (top + np.log(total))[:, 0]

    def cost(w, norm):
        return strength / 2 * ((w - rule) ** 2).sum() + counts @ norm - wanted @ w

    w = rule.copy()
    p, norm = chances_of(w)
    current = cost(w, norm)
    for _ in range(steps):
        mean = np.einsum("nm,nmf->nf", p, x)
        gradient = strength * (w - rule) + counts @ mean - wanted
        flat = (x * np.sqrt(p * counts[:, None])[:, :, None]).reshape(-1, len(rule))
        curvature = strength * np.eye(len(rule)) + flat.T @ flat - (mean * counts[:, None]).T @ mean
        step = np.linalg.solve(curvature, gradient)
        size = 1.0
        p, norm = chances_of(w - step)
        after = cost(w - step, norm)
        while after > current and size > 1e-3:
            size /= 2
            p, norm = chances_of(w - size * step)
            after = cost(w - size * step, norm)
        w = w - size * step
        if current - after < 1e-6:
            break
        current = after
    return w


def answer_curve(times: np.ndarray, answer: float, blur: float = 0.012) -> Optional[np.ndarray]:
    """How right each moment is: most at `answer`, a little right beside it (a note sits on a beat, not on the exact
    moment). None when the answer is out of reach."""
    if np.min(np.abs(times - answer)) > 0.02:
        return None
    y = np.exp(-0.5 * ((times - answer) / blur) ** 2)
    return y / y.sum()


def lessons_from_events(events: list) -> list:
    """What was taught in a song: [{before, after, prev, next, weight, start, end}], the last answer per note.

    A lesson (T … T, or Enter) counts fully. A note corrected without T gives a lesson from its first state to its
    last, which counts half: which of the steps were tries isn't known. `end` is False for a note that was split:
    where it was cut says nothing about where a note ends."""
    lessons = []
    taught, silent, skipped = {}, {}, set()

    def finish():
        for note, lesson in taught.items():        # corrected before T was pressed: from there on
            if note in silent and note not in skipped:
                lesson.update(before=silent[note]["before"], end=lesson["end"] and silent[note]["end"])
        lessons.extend(taught.values())
        lessons.extend(l for note, l in silent.items() if note not in taught and note not in skipped)
        taught.clear(), silent.clear(), skipped.clear()

    for event in events:
        kind, before, after = event.get("kind"), event.get("before"), event.get("after")
        if kind == "start":           # the song was opened again: its notes can have other ids
            finish()
        elif kind == "lesson" and before:
            if event.get("answer") in ("right", "shown") and after:
                taught[before["id"]] = {"before": before, "after": after, "prev": event.get("prev"),
                                        "next": event.get("next"), "weight": 1.0, "end": not event.get("split")}
            else:                     # cancelled: nothing is learned from this note
                skipped.add(before["id"])
        elif kind == "change" and before and after and after.get("type") != "break":
            lesson = silent.setdefault(after["id"], {"before": before, "prev": event.get("prev"),
                                                     "next": event.get("next"), "weight": SILENT_WEIGHT, "end": True})
            lesson["after"] = after
        elif kind == "add" and after:
            skipped.add(after["id"])  # made by hand: the pipeline had no note there
            for lesson in silent.values():
                if abs(lesson["after"]["end"] - after["start"]) < 0.001:
                    lesson["end"] = False
        elif kind == "remove" and before:
            skipped.add(before["id"])
    finish()
    return _joined(lessons)


def _joined(lessons: list) -> list:
    """A note corrected first and taught afterwards is one lesson, from where the pipeline had put it to the last
    answer. Otherwise the second one would only teach "leave it alone". Matched by text and place, not by id: the song
    can have been opened again, or its BPM changed (which moves a note by up to half a beat)."""
    out = []
    for lesson in lessons:
        note = lesson["before"]
        for i in range(len(out) - 1, -1, -1):
            was = out[i]["after"]
            if (str(was.get("syllable", "")).strip() == str(note.get("syllable", "")).strip()
                    and abs(was["start"] - note["start"]) < 0.02 and abs(was["end"] - note["end"]) < 0.02):
                first = out.pop(i)
                lesson = {**lesson, "before": first["before"], "prev": first["prev"], "next": first["next"],
                          "end": lesson["end"] and first["end"]}
                break
        out.append(lesson)
    return out


def _limits(note: dict, beside: Optional[dict], side: str):
    if not beside:
        return (None, None)
    return (beside["end"], None) if side == "start" else (None, beside["start"])


def _has_pitch(note: dict) -> bool:
    """Rap and freestyle notes have no pitch that counts."""
    return note.get("pitch") is not None and not any(t in str(note.get("type", "")).lower() for t in ("rap", "free"))


def examples_of(sound: Sound, lesson: dict) -> dict:
    """The lesson as fit() examples: {'start': (…), 'end': (…)}, without a side that wasn't answered."""
    before, after, out = lesson["before"], lesson["after"], {}
    sides = [("start", before["end"], lesson.get("prev"))]
    if lesson.get("end", True):
        sides.append(("end", after["start"], lesson.get("next")))
    for side, other, beside in sides:
        times = candidates(sound, before[side], other, side, _limits(before, beside, side))
        curve = answer_curve(times, after[side])
        if curve is not None:
            out[side] = (features(sound, times, before[side], other, side, before.get("syllable")), curve, lesson["weight"])
    return out


REASONS = {
    "start": {"to_vowel": "the vowel begins there", "vowel_after": "the vowel begins there",
              "louder": "the voice comes in there", "loud_after": "the voice comes in there",
              "voiced_after": "the singing begins there", "sound_change": "the sound changes there"},
    "end": {"soft_move": "the vowel ends there, before the r, l, n or m",
            "soft_other_sound": "the vowel ends there, before the r, l, n or m", "soft_fading": "the voice fades from there",
            "duller": "the vowel ends there",
            "fading": "the voice fades from there", "other_sound": "the vowel ends there", "from_vowel": "the vowel ends there", "vowel_before": "the vowel ends there",
            "softer": "the voice gets quieter there", "loud_before": "the voice gets quieter there",
            "voiced_before": "the singing stops there", "sound_change": "the sound changes there"},
}


class NoteModel:
    """The weights for start and end, and how many lessons they come from."""

    def __init__(self, start=None, end=None, lessons: int = 0):
        self.weights = {"start": START_RULE if start is None else start, "end": END_RULE if end is None else end}
        self.lessons = lessons

    @classmethod
    def learn(cls, examples: list) -> "NoteModel":
        """From the lessons' examples (`examples_of`)."""
        side = lambda name: [e[name] for e in examples if name in e]
        return cls(fit(START_RULE, side("start")), fit(END_RULE, side("end")), len(examples))

    def _best(self, sound, note, other, side, beside):
        times = candidates(sound, note[side], other, side, _limits(note, beside, side))
        x = features(sound, times, note[side], other, side, note.get("syllable"))
        p = chances(x, self.weights[side])
        best = int(np.argmax(p))
        stay = int(np.argmin(np.abs(times - note[side])))
        gain = dict(zip(FEATURES, self.weights[side] * (x[best] - x[stay])))
        words = {name: g for name, g in gain.items() if name in REASONS[side]}
        reason = "it fits already"
        if abs(times[best] - note[side]) > 0.015:
            top = max(words, key=words.get)
            reason = REASONS[side][top] if words[top] > 0 else "as you usually do"
        sure = float(p[np.abs(times - times[best]) < 0.026].sum())
        return {"time": float(times[best]), "sure": round(sure, 2), "reason": reason}

    def propose(self, sound: Sound, note: dict, prev: Optional[dict] = None, next: Optional[dict] = None) -> dict:
        """Where the note should be: {'start' | 'end': {time (s), sure (0–1), reason}, 'pitch': {pitch, sure, reason}}.
        Without 'pitch' for a note that has none (rap) or where nothing is sung."""
        start = self._best(sound, note, note["end"], "start", prev)
        end = self._best(sound, note, start["time"], "end", next)
        pitch = self.best_pitch(sound, note, start["time"], end["time"])
        return {"start": start, "end": end, **({"pitch": pitch} if pitch else {})}

    def best_pitch(self, sound: Sound, note: dict, start: float, end: float) -> Optional[dict]:
        """What is sung, when that is very clear and long enough to tell; else the pitch the pipeline gave the note
        (right in 9 of 10 taught notes, more often than the pitch curve alone)."""
        if not _has_pitch(note):
            return None
        now = int(note["pitch"])
        pitches, x = pitch_features(sound, start, end, now)
        if x is None:
            return None
        p = chances(x, PITCH_RULE)
        best = int(np.argmax(p))
        heard, sure = int(pitches[best]), round(float(p[best]), 2)
        if heard == now or (sure >= PITCH_SURE and end - start >= PITCH_SUNG_SEC):
            return {"pitch": heard, "sure": sure, "reason": "that's what is sung there"}
        first = (note.get("original") or {}).get("pitch")
        return {"pitch": now if first is None else int(first), "sure": 0.5, "reason": "that's where the app had it"}


def read_events(path: str) -> list:
    events = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                events.append(json.loads(line))
            except ValueError:   # a line cut off by a crash
                continue
    return events


def score(events: list) -> list:
    """The first tries of all lessons, in order: how many beats the proposal's start and end were beside the
    maintainer's, and how many the untouched note was: [{start, end, pitch, was_…}] (pitch in
    semitones; None: not answered).
    A note already corrected or taught before is no test: the answer was there to see."""
    tries, touched = [], {}      # note id -> when it was first changed or taught, since the song was opened
    for event in events:
        note = (event.get("after") or event.get("before") or {}).get("id")
        if event.get("kind") == "start":
            touched.clear()
        elif event.get("kind") in ("change", "add"):
            touched.setdefault(note, event.get("at", 0))
        elif event.get("kind") == "lesson":
            known = touched.get(note)
            touched[note] = 0
            if known is not None and known <= event.get("startedAt", float("inf")):
                continue
        if event.get("kind") != "lesson" or event.get("answer") not in ("right", "shown") or not event.get("proposal"):
            continue
        beat = 15 / event["grid"]["bpm"]
        off = lambda a, b, side: abs(round((a[side] - b[side]) / beat))
        after, split = event["after"], event.get("split")
        tries.append({"start": off(event["proposal"], after, "start"),
                      "end": None if split else off(event["proposal"], after, "end"),
                      "pitch": None if (event["proposal"].get("pitch") is None or after.get("pitch") is None)
                      else abs(event["proposal"]["pitch"] - after["pitch"]),
                      "was_pitch": None if after.get("pitch") is None else abs(event["before"]["pitch"] - after["pitch"]),
                      "was_start": off(event["before"], after, "start"),
                      "was_end": None if split else off(event["before"], after, "end")})
    return tries


def summarize(tries: list, last: int = 20) -> dict:
    """The score as shown: over all tries and over the last ones, per end: answered, exact, close (one beat beside or
    better), and close for the untouched note."""
    def part(some):
        out = {}
        for side in ("start", "end"):
            answered = [t for t in some if t[side] is not None]
            out[side] = {"of": len(answered), "exact": sum(t[side] == 0 for t in answered),
                         "close": sum(t[side] <= 1 for t in answered),
                         "untouched_close": sum(t["was_" + side] <= 1 for t in answered)}
        answered = [t for t in some if t["pitch"] is not None]
        out["pitch"] = {"of": len(answered), "exact": sum(t["pitch"] == 0 for t in answered),
                        "untouched_exact": sum(t["was_pitch"] == 0 for t in answered)}
        return out
    return {"tries": len(tries), "all": part(tries), "last": part(tries[-last:])}


class Teacher:
    """The model over all taught songs in `folder` (the recordings of services/note_learning.py). It learns again
    whenever a recording has changed: some milliseconds, only the changed songs are read again."""

    def __init__(self, folder: str):
        self.folder = folder
        self._songs = {}      # session id -> (state of its events.jsonl, examples, tries)
        self._sounds = {}
        self._model = NoteModel()

    def sound(self, session_id: str) -> Optional[Sound]:
        """None while the song's frames.npz isn't there yet."""
        path = os.path.join(self.folder, session_id, "frames.npz")
        if session_id not in self._sounds and os.path.exists(path):
            with np.load(path) as frames:
                if "mel_db" in frames:
                    self._sounds[session_id] = Sound(frames)
        return self._sounds.get(session_id)

    def refresh(self) -> NoteModel:
        changed = False
        for session_id in sorted(os.listdir(self.folder)) if os.path.isdir(self.folder) else []:
            path = os.path.join(self.folder, session_id, "events.jsonl")
            if not os.path.isfile(path):
                continue
            info = os.stat(path)
            state = (info.st_mtime_ns, info.st_size)
            if self._songs.get(session_id, (None,))[0] == state:
                continue
            sound = self.sound(session_id)
            if sound is None:
                continue
            events = read_events(path)
            examples = [e for e in (examples_of(sound, l) for l in lessons_from_events(events)) if e]
            self._songs[session_id] = (state, examples, score(events))
            changed = True
        if changed:
            self._model = NoteModel.learn([e for _, examples, _ in self._songs.values() for e in examples])
        return self._model

    def status(self) -> dict:
        model = self.refresh()
        return {"lessons": model.lessons, **summarize([t for _, _, tries in self._songs.values() for t in tries])}

    def propose(self, session_id: str, note: dict, prev=None, next=None) -> Optional[dict]:
        sound = self.sound(session_id)
        return None if sound is None else self.refresh().propose(sound, note, prev, next)
