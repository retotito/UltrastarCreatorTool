# AI Pipeline

> **Status:** Current · **Last updated:** 2026-10-23

How audio and lyrics become an UltraStar `.txt`, as implemented today. The planned change of the alignment stage is
described in [plans/forced-alignment.md](../plans/forced-alignment.md).

## Overview

```
song.mp3 ──► Demucs ──► vocals.wav ──┬─► WhisperX ASR ─► lyric suggestion ─► user edits + hyphenation ─┐
                                     │        └─► wav2vec2 align ─► whisper_words (fallback only)       │
                                     ├─► BPM + beat phase                                               ▼
                                     ├─► PYIN pitch ─────────────►  syllable alignment ◄───── final lyrics
                                     └─► aligner emissions ──────►  (forced alignment)
                                                                               │
                                                     GAP, BPM refinement, notes ─► .txt  .mid  summary
```

## Stages

### 1. Vocal separation
`services/vocal_separation.py`: Demucs v4 `htdemucs` with `--two-stems vocals`. The vocal output is trimmed or
padded to the exact length of the original. Can be skipped by uploading vocals directly.

**Optional: Mel-Band RoFormer** ("✨ Better separation" in Step 1; `services/roformer_separation.py`, Kimberley
Jensen's vocals model as ONNX by audiojs, MIT, 464 MB, downloaded on first use and SHA-256 checked). As Tune
Studio runs it: 8 s chunks every 6 s, crossfaded; the instrumental is the mix minus the vocals. About 2–3× the
song's length on the CPU (CoreML ran out of memory). Measured 2026-10-24 through the whole chain: on the 6
reference songs pitch is the same (within a semitone 79.8 → 79.5 %), misplaced syllables 7.3 → 8.9 % (all of it
Roxanne, 14 → 24 %); on the duet Amada Mia 118–123 → 141 notes on Tune Studio's pitch, octave off 27–32 → 11.
So it is a choice for hard songs (overlapping voices), not the default.

### 2. Transcription (lyric suggestion)
`main.py` `transcribe_stream`: WhisperX (faster-whisper, CPU, int8, batch size 4) with the model from the UI preset:
`fast` = small, `balanced` = medium, otherwise large-v3. WhisperX defaults apply: pyannote voice activity
detection, beam size 5, `condition_on_previous_text=False`.

**Two languages** (the session has `language2`): Whisper decodes with one language and *translates* lines sung in
another. `services/bilingual_transcription.py` transcribes the vocals once per language in passages of up to 8 s
and keeps, per passage, the version with the higher average log-probability (Whisper's own language detection
mistook several Italian lines of an English/Italian duet for English). About twice the time of one language.
Each language's passages are then aligned with that language's wav2vec2 model.

WhisperX then aligns **its own transcript** with a wav2vec2 model (English: `WAV2VEC2_ASR_BASE_960H`) to get word
and character timestamps, stored in the session. Fallback: vanilla Whisper with `word_timestamps=True` (word level
only, about 200 ms accuracy).

The transcript is shown to the user as a starting point; "Find lyrics online" fetches the published lyrics from
LRCLIB (`services/lyrics_search.py`) into the right field. The user picks which field is used, and corrects words,
line breaks and hyphenation (`services/hyphenation.py`): a pyphen dictionary where one exists for the language,
one syllable per character for Chinese, Japanese and Korean, else a generic vowel rule (Latin script) or no
splitting (scripts without written vowels). English adds sung-syllable rules on top of pyphen (silent "e",
"-es"/"-ed", "-ing"). With a **second language** each line is split with the rules of the language it is in
(`line_languages`: langdetect's n-gram profiles compared between the two languages only, so short lines work;
an empty or unclear line takes the previous line's language). English/Italian duet: "co-se", "pre-se", "co-sì"
on the Italian lines, which English rules left whole ("cose": silent final "e").

**Lines** (`services/lyric_lines.py`): Whisper's passages are up to 30 s long, so the text is split into song lines at
the pauses between the timed words (0.7 s; 0.25 s after punctuation), and lines over 10 words once more.

**Google** (`services/google_lyrics.py`, only in the dev version because of Google's terms) transcribes languages and accents Whisper doesn't know, e.g. Jamaican
Patois, with Gemini Transcribe and the user's own API key. It is the only transcription that sends audio away: the
vocals as a small mono MP3, only on a click. No language is named in the request, so that Patois isn't written as
standard English. Google's word times only make the line breaks (same rule as above); the notes' timing comes
from the forced alignment as for any other text. The key is in `google_api_key` in the app's data folder (file
rights: the user only) and is never sent back to the window or logged.

### 3. BPM detection
`services/bpm_detection.py`: essentia when installed, otherwise librosa; octave correction; beat phase from the
original mix. After alignment, `refine_bpm` adjusts the BPM to fit the syllable onsets.

### 4. Pitch detection
`services/pitch_detection.py` `detect_pitches`: **FCPE** (neural pitch estimator for singing, ONNX, MIT, pinned)
over the whole vocal track, a pitch every 10 ms; librosa PYIN as fallback (`ULTRASTAR_PITCH_ENGINE=pyin`).

A syllable's pitch (`syllable_pitch`) is the median of the unrounded pitch over its **last two thirds** (singers
slide into notes from below), rounded to a semitone. Syllables without any pitch take the previous sung
syllable's pitch (`fill_unvoiced`), not a fixed C4.

**Notes (GAME)** (`services/game_notes.py`, see [ADR 0003](../decisions/0003-game-note-model.md)): after the
melisma split, openvpi's GAME transcribes each lyrics line into notes (the syllable starts as known boundaries)
and each syllable without a pitch of its own takes its longest voiced note; FCPE's median stays where GAME finds
none. Reference songs: pitch class 56 → 64 %, octave errors 4.5 → 3.0 %. `ULTRASTAR_NOTE_ENGINE=fcpe` turns it off.

Then the **octave check** (`fix_octaves`, after Tune Studio's `fixOctaves`) picks for every note a shift of
−1, 0 or +1 octave so the whole song costs least: leaps beyond a fifth between neighbours are expensive (cheaper
after a pause), moving a note costs, and leaving the song's range costs a little. It removes the pitch tracker's
octave slips. One octave at most, as in Tune Studio: with up to three, a duet's low male voice (heard by FCPE an
octave too low) was pulled two octaves up towards the female voice. The price: a note FCPE put several octaves
off (rare) is not brought back. Tune Studio additionally weighs the voice's harmonics per note (odd/even
harmonic energy: whether it really is that low or high). Ported and measured on 2026-10-24, it didn't help here
(reference songs 4.85 → 4.98 % octave errors; Amada Mia 35 → 36 of 97 low notes), so it isn't used.

After it, **repeated lines** (`fix_repeated_lines`): lines with the same words and number of notes (3+) are
compared note by note; where at least 60 % of the repetitions agree on a note, a repetition with that note one or
two octaves off is moved to it, if the rest of that repetition agrees too. Reference songs: octave errors
4.85 → 4.5 %. It can't help where the repetitions themselves disagree, as in a duet where the other singer
covers a line (Amada Mia: the pitch tracker follows the louder voice; the right note isn't in its output).
A spike filter (notes far from their line's median) was tried and dropped: it also "fixed" real octave leaps.

Measured on 6 reference songs (pitch class, octave ignored): FCPE 57.6 % exact / 77.3 % within a semitone;
PYIN 52.7 % / 70.5 %. Octave check: notes in the wrong octave 5.2 % → 4.4 %, jumps of more than an octave
inside a line 27 → 0. Melisma syllables can't match yet: one note per syllable (see `~` notes, plan step 4).

### 5. Syllable alignment
`services/syllable_alignment.py` `align_syllables` picks the engine (`ULTRASTAR_ALIGNMENT_ENGINE`, default `ctc`)
and falls back in this order: **forced alignment → WhisperX matching → energy-based**.

**Forced alignment** (`services/forced_alignment.py`, default): the user's final lyrics are timed directly
against the vocals, so a word Whisper missed still gets its real position.

1. Lyrics → words and syllables (`parse_lyrics`); each syllable romanised with **uroman** (any script, with the
   language's rules: "Привет" → "privet", "Mädchen" → "maedchen", as in MMS training) and reduced to the
   aligner's letters (a–z, `'`). Without uroman only Latin script works; others raise `UnsupportedText` → fallback.
   Numbers are spelled in the song's language for the aligner (`spell_numbers`, num2words: "12" → "dodici",
   years as years), `&` as the sung "and"/"und"/…; the chart keeps the text as written. Words without letters,
   digits or `&` ("—", "…") join their neighbour in `parse_lyrics` and get no note of their own.
2. **Emissions**: Tune Studio's singing fine-tune of the MMS aligner (`tuneperfect/tunestudio-aligner`, ONNX,
   downloaded from our unchanged copy in
   [`Retotito/ultrastar-models`](https://huggingface.co/Retotito/ultrastar-models), pinned and checked by SHA-256 —
   `services/model_mirror.py`, same for FCPE) over the whole vocal track in 30 s windows with 2 s context → letter log-probabilities every 20 ms.
   Cached per audio file in the session's `cache/` folder.
3. **Silence gate**: frames more than 30 dB below the song's loud singing (widened by 60 ms) can't hold letters.
4. **Viterbi search** (`forced_align`) for the best path of all letters, in order. A free `<star>` token before
   every word and after the last absorbs sound that isn't in the lyrics (ad-libs, outros).
5. Word times from the letter spikes; syllables split where their first letter is; a line's first or last word
   more than 0.8 s from its neighbour is pulled back (`pull_in_edges`). (`snap_to_voice` exists but is off: it
   measured worse.)
6. `confidence` = exp(mean log-probability) per word; `low_confidence` when it is below −2.

**WhisperX matching** (`services/alignment_whisper.py`, `legacy`):

1. Rebuild words from syllables and match each lyric word to a Whisper word in order, with up to 20 words of
   lookahead (`_match_words`).
2. Fill runs of unmatched words (`_fill_gaps_hybrid`) by interpolation or energy-based sub-alignment.
3. Split each word into syllables by WhisperX character timestamps, else proportionally.

> **Known limitation (legacy).** Timing comes from Whisper's transcript, not from the corrected lyrics. Where
> Whisper missed or misheard words, step 2 guesses their positions, which causes misplaced notes.
>
> **Known limitation (forced alignment).** Repetitive vocalise ("la la dee", "ooh") and backing vocals that
> repeat the lead can still make a section drift until the next clearly sung words, much less with the singing
> model than with the stock one. Lyrics that differ from what is sung ("la la dee" typed, "la da dee" sung) make it
> worse. See [known-issues.md](../known-issues.md).

### 6. Onset snapping
`services/onset_snapping.py`: moves each syllable start to the nearest spectral onset within a window. Only
applied after WhisperX matching; forced alignment snaps to the voice itself (onset snapping measured worse on it).

### 7. Melisma (`~` notes)
`services/melisma.py` `split_melismas`: after GAP, BPM refinement and line assignment (so those see syllables),
long syllables whose pitch moves are split into several timing entries: the syllable's text, then `~` (`~ ` at a
word end). A new note starts only where the pitch stays at least 1 semitone away from the current note for
0.12 s (hysteresis: vibrato doesn't split); first/last parts under 0.25 s are slides into or off the note and
are merged. Each part carries its own `pitch`. One timing entry per note keeps the .txt, MIDI and the editor's
re-quantisation (`rawTimings`) in step. Off with `ULTRASTAR_MELISMA=off`.

Measured on 6 reference songs: frame pitch (right pitch class over time) 42.3 → 44.9 %, within a semitone
53.3 → 56.1 %, syllable pitch 57.4 → 59.0 %; 218 `~` notes against 212 in the charts.

Syllables of 1 s or more (held notes, see 7a) are split finer, as hand fine-tuned charts do: up to 12 notes
(else 6) and slides from 0.1 s count (else 0.25 s). Ben Harper's long syllables: 72 → 105 notes (fine-tuned
chart 98) at the same pitch accuracy inside them (71.2 → 70.6 % exact, 83.6 → 84.0 % within a semitone);
Robert Post 98.0 → 98.8 %. Community charts split more coarsely: frame pitch there unchanged, more `~` notes.

### 7a. One note pipeline for the song and for a range
First **held notes** (`services/note_holds.py`): the aligner places letters, and a long-held vowel adds none, so
it ends the last word before a pause far too early (Ben Harper's final "sun": held 5.3 s, aligned 0.2 s; Robert
Post's "me": 5.6 s, 0.6 s). A syllable followed by at least 0.4 s of room grows while the pitch tracker hears a
pitch that moves smoothly (≤ 4 semitones between frames, ≤ 0.2 s unvoiced) and the voice is within 20 dB of the
syllable's peak, judged on the next 60 ms (after a short break the voice comes back quiet for a frame or two:
Ben Harper's "sun" at 3:23 stopped there, now 203.4–207.0 s, fine-tuned 203.5–207.0 s); consonant trimming then cuts such a note only 10 dB down (6 dB shortened "me" again). On the
two fine-tuned charts long notes cut short 2/20 and 3/19 → 1/20 and 1/19, other note ends unchanged (46 → 47 ms,
73 → 73 ms). `ULTRASTAR_HOLD_NOTES=0` turns it off.

Then melisma (7), GAME's notes, the final pitches and consonant trimming (7b) run in `services/note_pipeline.py`
`build_notes`, for the whole song (Generate) and for a range (the editor's "AI generate notes" on a loop,
`/api/segment-generate`). The range path used to have FCPE's median only (no GAME, octave check or trimming)
and returned one timing per syllable while its notes included melisma parts; it now returns one per note.

### 7b. Consonant trimming
`services/consonant_trim.py`, after the notes' pitches are decided (GAME, octave check) and frozen
(`freeze_pitches`): a note starts after the first voiced frame (FCPE), moved halfway towards where the aligner
hears the syllable's first vowel or sounding consonant (l, m, n, r, w; the alignment results carry each syllable's
`letters` with their times), so unvoiced consonants ("s", "sh", "f", "t", "k") are mostly left out. Halfway because
the two fine-tuned charts disagree: Robert Post (BPM 612) starts after the consonant (start error 48 → 35 ms at the
letter), Ben Harper (BPM 178) rather on it (44 → 69 ms); halfway gives 35 and 52 ms. It ends at the last voiced frame and where the loudness drops 6 dB below
its peak; inside a line it ends at least 140 ms before the next syllable. Melisma parts stay joined. That's how
notes are fine-tuned by hand. On two such charts (Ben Harper, Robert Post): start error 52/54 → 41/48 ms, end
error 164/139 → 61/45 ms; in the finished Robert Post chart note lengths +103 → +36 ms against the fine-tuned
one (the beat grid, 30 ms at BPM 494, takes part of the start gain). Community charts mostly keep consonants:
timing there is unchanged, and the pitch is decided before trimming because shorter notes made it ~2 points
worse. `ULTRASTAR_TRIM_CONSONANTS=0` turns it off.

### 8. Output
`main.py` `generate_ultrastar_files` → `services/ultrastar.py`:

- **GAP** = start of the first syllable (beat 0 = first sung syllable).
- Notes are quantised to the beat grid. UltraStar BPM is 4× the musical BPM. See
  [ultrastar-grid-gap.md](ultrastar-grid-gap.md).
- Pitch per note from the PYIN track over the note's time span.
- Line breaks from the lyric lines; trailing spaces after words; mid-word syllables have no ending; apostrophes
  normalised to `’`. The downloaded file: see [ultrastar-grid-gap.md](ultrastar-grid-gap.md), "The Exported File".
- Also written: MIDI (`services/midi_export.py`) and a processing summary.

If a reference `.txt` is stored for the song, the result is compared to it automatically
(`services/reference_comparison.py` `compare_timing_ms`).

## Partial pipelines

| Feature | Endpoint | Stages run |
|---|---|---|
| Lyrics-only generation | `generate` (lyrics-only path) | Text and timing placeholders, no audio analysis |
| Segment preview | `segment-preview` | Whisper on a clip, text only |
| Segment regenerate | `segment-generate` | Pitch + alignment + melisma on a clip (Whisper only if forced alignment falls back), see [segment-regenerate.md](../features/segment-regenerate.md) |
| Analyze 5s | Step 4 | Pitch + local Whisper, see [vocal-tracing-strategy.md](../features/vocal-tracing-strategy.md) |
