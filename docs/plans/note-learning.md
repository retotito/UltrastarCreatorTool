# Note learning: a model that fine-tunes notes the way the maintainer does

> **Status:** Draft · **Last updated:** 2026-12-23

A small model that learns, note by note, the corrections the maintainer makes by hand in the editor, and then makes
them itself. It is the first step of "corrections as training data" in [future-stack.md](future-stack.md), for one
person's corrections only. Branch: `feature/note-learning`.

## Why

Fine-tuning a generated song by hand takes 2–5 hours. The notes come from the pipeline (aligner, FCPE, GAME); the
hand work is three decisions per note:

1. **Pitch**: at 0.75× speed, listen whether the note is at the sung pitch; correct it.
2. **Start**: scrub to where the syllable's vowel begins; move the note's start to the playhead.
3. **End**: scrub to where its last vowel ends; move the note's end to the playhead.

Goal: the model makes these three decisions for the notes it is sure about and marks the rest, cutting the hand work
to about 10 %. The hard cases (syllables or words that can't be heard clearly) stay with the maintainer.

## Scope

- **Note by note.** One example is one note and a short window around it. The model never sees a whole song, and it
  doesn't learn what a finished song looks like: only how a generated note is corrected.
- **Only the maintainer's corrections**, recorded while editing new songs in the dev version. Sharing or training by
  other users is decided later, if the model works.
- **Dev version only** (`import.meta.env.DEV`, as the Google lyrics tab): the released app records and shows nothing.
- **Local only.** Recordings and the trained model stay on the maintainer's computer, in `backend/training_data/`
  (ignored by git). No audio is copied: the examples hold numbers derived from it.

## One example

| Part | Contents |
|---|---|
| The note before | start, end (s), pitch, syllable, type (normal, golden, rap, `~`), and what the pipeline said: aligner confidence, GAME/FCPE agreement |
| Its window | the pitch curve and loudness of the vocals from ~0.5 s before to ~0.5 s after the note; the syllable's letters and their aligner times; the notes before and after |
| What was done | the note after: pitch change, start and end change (ms), or a split, merge, delete, type change |
| How it was decided | the playback speed, and the scrub positions and played ranges just before the change (where the maintainer listened) |
| Unchanged notes | notes that were played and left as they were: examples of "no change" |
| Context | song id, pipeline and model versions, BPM and GAP at the time (for converting beats to seconds) |

Notes whose change was undone, or changed again shortly after, count less.

## Steps

Each step is checked before the next one starts.

1. **Recording.** The editor sends each committed note change (after a drag is let go, a key, a tool) to a new
   backend endpoint; the backend adds the window and appends the example to the song's file in
   `backend/training_data/note_learning/`. Logic in `backend/services/`, with unit tests. Check: editing one song
   gives one example per changed note, the editor is not slower, nothing outside that folder is written.
   Built 2026-12-23 (`services/note_learning.py`, `POST /api/note-learning/{session_id}`, `lib/noteLearning.js`):
   per song `events.jsonl` (start, change, add, remove, listen), `song.json` and `frames.npz` (pitch and loudness
   every 10 ms). Changes made by tools (Fix, regenerating a part) are recorded as `edit` too, like hand changes;
   undo and redo are marked. BPM and GAP changes are not recorded as note changes.
2. **Training.** `backend/training/train_notes.py` trains three small models (pitch change, start offset, end offset)
   on all examples, gradient-boosted trees or similar, minutes on a laptop CPU, saved as ONNX in the same folder.
   It keeps whole songs out of training to test on. Check: on those songs, the model's notes are closer to the
   maintainer's than the pipeline's notes, per decision (pitch hits, start and end error in ms).
3. **"Fine-tune" in the editor (dev).** For the selected notes or all notes: the model's suggestions shown as
   markers; ✓ takes one over, ✗ rejects it, "I'll show you" lets the maintainer set it by scrubbing, as by hand: the
   position set is the right answer, the scrubbing before it how it was found. Every answer is a new example. Notes the model isn't sure about are marked for listening.
4. **Talking to it through Claude** (Claude Code): train, measure, and explain in plain words what the model learned
   and where it is wrong; the maintainer's rules (e.g. "start at the vowel after *sch*") become training settings
   or extra examples. A chat window in the editor only if this proves too indirect.
5. **Into the released app** only when it clearly beats the pipeline on songs it hasn't learned from: the model
   file goes into the model mirror (`services/model_mirror.py`, pinned, checksum) or into the app itself if small.

## Open questions

- How many corrected notes until it helps, counted per decision (pitch, start, end), as a rough guess: ~1,000 for a
  first test, ~3,000–5,000 for the frequent cases, 10,000+ for rarer ones (Tune Studio's note corrector: ~1.2 million
  notes from ~2,600 songs). Songs have ~200–500 notes, so a first test after about 3–5 songs. The notes must come
  from several songs (one song's notes share voice, tempo and language), and some songs are kept out to test on.
  Quality counts more than the number: Tune Studio's charts come from many charters, with many faulty songs; these
  examples are one careful person's consistent corrections, so far fewer notes can teach as much.
- Whether Tune Studio's syllable-start model (`boundary.onnx`, already in the mirror) gives a better starting point
  for step 2 (start) than the aligner alone.
- Vowel ends: a measure from pitch and loudness may already do most of step 3 without learning.
- Whether a style learned from one maintainer suits other users as the default.
