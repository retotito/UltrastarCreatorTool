# Note learning: a model that fine-tunes notes the way the maintainer does

> **Status:** Draft · **Last updated:** 2026-12-27

A small model that learns, note by note, how the maintainer corrects notes in the editor, and then makes those
corrections itself. It is taught like a person: it tries a note, the maintainer says whether that was right or shows
how it's done, and it says what it understood. It is the first step of "corrections as training data" in
[future-stack.md](future-stack.md), for one person's corrections only. Branch: `feature/note-learning`.

## Why

Fine-tuning a generated song by hand takes 2–5 hours. The notes come from the pipeline (aligner, FCPE, GAME); the
hand work is three decisions per note:

1. **Pitch**: at 0.75× speed, listen whether the note is at the sung pitch; correct it.
2. **Start**: scrub to where the syllable's vowel begins; move the note's start to the playhead.
3. **End**: scrub to where its last vowel ends; move the note's end to the playhead.

Goal: the model makes these three decisions for the notes it is sure about and marks the rest, cutting the hand work
to about 10 %. The hard cases (syllables or words that can't be heard clearly) stay with the maintainer.

**Why teaching instead of only recording:** silent recording means hours of training without knowing whether the
model understands anything. In the teaching loop every note is both a lesson and a test, and a running score shows
from the first notes on whether it is learning.

## Scope

- **Note by note.** One example is one note and a short window around it. The model never sees a whole song, and it
  doesn't learn what a finished song looks like: only how a generated note is corrected.
- **Only the maintainer's corrections**, made while editing new songs in the dev version. Sharing or training by
  other users is decided later, if the model works.
- **Dev version only** (`import.meta.env.DEV`, as the Google lyrics tab): the released app records and shows nothing.
- **Local only.** Recordings and the trained model stay on the maintainer's computer, in `backend/training_data/`
  (ignored by git). No audio is copied: the examples hold numbers derived from it.

## Teaching a note

Two ways, both started with **T** on the selected note. While a note is being taught, the keys below belong to the
teaching; everything else in the editor works as usual (scrubbing, playing, dragging, ↑/↓).

### A. It tries, you judge (the main loop)

1. Select a note, press **T**. The model shows its proposal as a ghost on the note (start, end, pitch), with how sure
   it is and a short reason in plain words ("vowel starts here", "too quiet to be sure"), and plays it.
2. Answer:
   - **Enter ✓**: right. The proposal is taken over; it counts as a hit.
   - **R ✗ retry**: wrong. It shows its next-best proposal (up to 3).
   - **T show**: you show it (B), starting from the note as it was.
   - **Esc**: stop, nothing is taken over, nothing counts.

Only its **first try** counts in the score: it guessed before seeing the answer, so this is an honest test.

### B. You show, it watches

1. **T** (or **T show** from A): "I'm starting on this note". From now on it follows what you do with this note:
   scrubbing (positions *and* times, so it sees where you stopped and went back and forth), playing (range, speed,
   sound source), and each change of start, end and pitch.
2. **T** again: "done". It says what it noticed, e.g. *"Start 40 ms later, where the hiss ends and the vowel begins.
   You listened most between 12.38 and 12.45 s. Pitch unchanged."*
3. It learns from it (a second or two), puts the note back as it was before and **tries it again** itself, as a ghost.
   Answer with **Enter ✓**, **R ✗** (it tries again) or **T** (show again).

The repeat try shows whether it took the lesson in; it doesn't count in the score (it has just seen the answer).

### Feedback in the editor

- A small dev-only display in the toolbar: **"● Learning"** while it records, the number of taught notes, and the
  score of its first tries over the last 20 and all notes, per decision: start, end and pitch.
- Right or wrong is judged on the song's grid, since a note can only sit on whole beats: the proposal is rounded to
  beats first, then compared with the maintainer's note. **Start and end:** the same beat is exact, one beat beside
  is close; the score shows both (*"start 11 exact, 16 close of 20"*). **Pitch:** the same semitone in the same
  octave; an octave off is wrong, even though UltraStar's scoring ignores the octave.
- Notes edited **without** T are still recorded, as before, but count less: it didn't see them as lessons.

### Talking in sentences

A small note model can't explain itself in sentences or take rules like "after *sch*, always wait for the vowel".
That is Claude's part (step 6): it reads what the model learned and where it fails, explains it in plain words, and
turns the maintainer's rules into training settings or extra examples. A chat window in the editor only if this proves
too indirect.

### Minimum BPM

The BPM sets how exactly a note can be placed: one beat is 15 / BPM seconds, and rounding moves a start or end by up to
half a beat.

| BPM | One beat | Rounding, at most |
|---|---|---|
| 300 | 50 ms | ±25 ms |
| 400 | 37.5 ms | ±19 ms |
| 600 | 25 ms | ±12.5 ms |
| 650 | 23 ms | ±11.5 ms |

- **Teaching needs at least 600 BPM** (one beat is 25 ms or less). Below that, T says so and offers to double the BPM:
  every note keeps its exact place, because each old beat is also a beat of the new grid. New songs get 424–848 BPM
  (`chart_bpm`), so those between 424 and 599 are doubled to 848–1198 for teaching.
- **The model works in seconds, not beats**, so songs with different BPMs teach the same thing. Only its result is
  rounded to the song's grid.
- With each lesson the exact playhead position used for the start or end is kept too, before rounding to the grid: it is
  a more exact answer than the note itself.

## One example

| Part | Contents |
|---|---|
| The note before | start, end (s), pitch, syllable, type (normal, golden, rap, `~`), and what the pipeline said: aligner confidence, GAME/FCPE agreement |
| What there is to hear | per song: the vocals' sound picture (64 frequency bands every 10 ms, as float16, ~2–3 MB a song), pitch and loudness every 10 ms; the example uses ~0.5 s before to ~0.5 s after the note |
| Its words | the syllable's letters and their aligner times; the notes before and after |
| What was done | the note after: pitch change, start and end change (ms), or a split, merge, delete, type change |
| How it was found | scrub positions with their times, played ranges with speed and sound source, between T and T |
| The teaching | its proposals and the answers (✓, ✗, shown), which try it was, whether it was a repeat after showing |
| Unchanged notes | notes that were played and left as they were: examples of "no change" |
| Context | song id, pipeline and model versions, BPM and GAP at the time (for converting beats to seconds) |

Notes whose change was undone, or changed again shortly after, count less. A note it got wrong and was then shown
is the most useful example: it holds its mistake and the right answer.

## How it learns

- **It doesn't start from zero.** Its first proposal is the pipeline's note plus a simple measure on the sound
  picture: where the vowel begins and ends (voiced, steady energy after a hiss or click) and the pitch sung there. What
  it learns is the maintainer's correction on top of that. So even its first tries make sense.
- **After every answer** it trains again on all examples so far: small models (gradient-boosted trees or similar), a
  second or two on a laptop CPU. One for each decision (pitch change, start offset, end offset).
- **All examples are kept** (a song is ~1–3 MB). A better model can later be trained on everything taught so far, and
  some songs are kept out of training to test on.

## Steps

Each step is checked before the next one starts.

1. **Recording.** Built 2026-12-23 (`services/note_learning.py`, `POST /api/note-learning/{session_id}`,
   `lib/noteLearning.js`): per song `events.jsonl` (start, change, add, remove, listen), `song.json` and `frames.npz`
   (pitch, loudness and the sound picture every 10 ms). Changes made by tools (Fix, regenerating a part) are recorded as `edit` too,
   like hand changes; undo and redo are marked. BPM and GAP changes are not recorded as note changes.
   Added 2026-12-27: the sound picture, a time with each scrub position, the exact playhead position of each change,
   and the "● Learning" display with the song's number of corrections.
   Check: editing one song gives one example per changed note, the editor is not slower, nothing outside that folder
   is written.
**A small version of steps 2–4 was built first** (2026-12-27; `services/note_teaching.py`, `lib/noteTeaching.js`), so
that the model answers from the first note on: T shows its try for start and end as a ghost, with the reason; Enter takes
it over, or the note is corrected as usual and T ends the lesson; Esc stops. It learns after every answer, and the toolbar
shows the score of its first tries (one beat beside counts). Below 600 BPM, T offers to double the BPM. Notes corrected
without T are lessons that count half.

- **The model** scores every moment (10 ms apart, up to 350 ms away, for an end up to 900 ms earlier) by what is heard there and how far it moves the
  note. The weights start as a fixed rule (on the vowel) and are fitted to the lessons of all songs, staying near the rule
  while there are few. Learning takes milliseconds, so nothing is stored but the recordings.
- **First measurement:** 16 notes of one song, corrected without T, each tried by a model that learned from the other 15.
  Right or one beat beside (650 BPM): start 11 of 16 (fixed rule 10, untouched notes 5), end 5 of 15 (rule 3, untouched
  2). Too few notes, from one song, to say more than "starts look promising, ends are still weak".
- **Corrected before T:** such a note teaches from where the pipeline had it to the final answer, and doesn't count in the
  score. Measured again with 51 notes of that song (each tried by a model that learned from the others): start 33 of 51
  (untouched 20), end 28 of 49 (untouched 21).
- **Second song** (2026-12-28, another singer, French, 42 notes), tried by a model that knew only the first song: start 33
  of 42 (untouched 20), end 30 of 41 (untouched 19). The style carries over to another voice and language.
- **Ends of long notes:** the maintainer ends a note where the voice begins to fade (3–5 dB quieter than at its start), up
  to 0.6 s before the pipeline's end. Added: how long the note has been fading, how long it sounds different from its
  beginning, and a reach of 0.9 s. With it, the second song's ends are 37 of 41, still knowing only the first song. The
  other way round (knowing only the 42 French notes) it cuts too much: 30 of 80, untouched 32.
- **Third song** (2026-12-28, Jamaican Patois, 36 notes; 160 notes in all). Each song tried by a model that knew only the
  other two: start 114 of 160 (untouched 71), end 87 of 157 (untouched 69).
- **Letters after the vowel:** the maintainer ends a note with its vowel and cuts off an r, l, n or m sung after it (cut in
  46 of 57 such notes, 18 of 57 that end in a vowel). Added: whether such a letter follows the last vowel, and how much
  the high part of the voice (above ~1.3 kHz) falls away, which shows where the vowel turns into it. Ends: 92 of 157 on songs it
  doesn't know, 103 when it also knows the song's other notes (99 before). Start and end both right: 77 of 157
  (untouched 35). Still weak: long held notes, which it tends to cut too early in a song it doesn't know.
- **Pitch:** what is sung, when that is very clear and lasts at least 60 ms, else the pitch the pipeline gave the note. On
  the 124 notes the pipeline's pitch was right 114 times, the pitch curve alone only 86 times; the combination 113.
- **Still missing** from the steps below: R (try again), playing its try, the repeat try after showing, and the
  summary of where was listened.

2. **Show (B) without learning.** T … T on a note records it as a lesson and shows what was noticed (the change in ms,
   where was listened most). Check: the summary matches what the maintainer did, on a few notes.
3. **Try (A) with the starting proposal.** T shows the pipeline + vowel measure proposal as a ghost; Enter, R, T and
   Esc work; the score is shown. Check: the score of the starting proposal on a few songs, as the line to beat.
4. **Learning per note.** Training after every answer; the proposal is the starting proposal plus the learned
   correction; the repeat try after showing. Logic in `backend/services/` and `backend/training/`, with unit tests.
   Check: on songs kept out of training, its first tries hit more often than the starting proposal, per decision.
5. **Many notes at once.** "Fine-tune" for the selected notes or all notes: its proposals as ghosts, the sure ones
   taken over with one key, the unsure ones marked for listening and taught one by one as in A.
6. **Talking to it through Claude** (Claude Code): train, measure, and explain in plain words what the model learned
   and where it is wrong; the maintainer's rules become training settings or extra examples.
7. **Into the released app** only when it clearly beats the pipeline on songs it hasn't learned from: the model
   file goes into the model mirror (`services/model_mirror.py`, pinned, checksum) or into the app itself if small.

## Open questions

- How many taught notes until it helps, per decision: as a rough guess ~200–500 taught notes for a first sign
  (taught notes with a mistake and its answer teach more than silently recorded ones), ~3,000–5,000 for the frequent
  cases. Songs have ~200–500 notes. The notes must come from several songs (one song's notes share voice, tempo and
  language), and some songs are kept out to test on.
- Whether Tune Studio's syllable-start model (`boundary.onnx`, already in the mirror) is a better starting proposal
  for the start than the vowel measure.
- Vowel ends: the measure from the sound picture may already do most of the end decision without learning.
- Whether a style learned from one maintainer suits other users as the default.
