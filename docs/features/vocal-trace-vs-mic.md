# Vocal Trace (Pink) vs Mic Lines (Green) — Design Reference

> **Status:** Current · **Last updated:** 2026-06-22

_Last updated: 2026-06-22. Pink line is fully implemented and working. Green line should be updated to mirror the pink architecture — differences noted in the Green section below._

---

## Pink Line (Vocal Trace) — Implemented ✅

### What it is
Colored overlay blocks drawn on the piano roll showing how well the pre-recorded vocal audio matches each note. Pink = hit, orange = miss.

### Record pipeline (`sampleVocalTrace`, ~line 8846)

Called on a fixed 25ms grid (`VOCAL_TRACE_STEP_SEC = 0.025`) during playback. Only fires inside note windows.

1. Copy `channelData[sample window]` into `vocalTraceSampleBuf`
2. Pitch detect → frequency → MIDI float
3. If unvoiced (low clarity or out-of-range Hz): skip frame entirely
4. Rolling median over 5 samples (smoothing)
5. **Octave-correct toward `note.pitch`** (shift ±12 until `|pitch - note.pitch| <= 6`) — baked into `sungPitch`
6. Clamp to MIDI 36–84
7. Store `{ beat, sungPitch }` — no `isHit`, no note reference
8. Upsert by beat (replace any existing frame within ±half-step tolerance — prevents duplicates on re-pass)

### Draw pipeline (canvas draw loop, ~line 2839)

```
frameW = max(2px, beatToX(vtBeatGap) - beatToX(0))   // pixel width of one 25ms frame
frameH = noteHeight
HARD_TOL = 1  // ±1 semitone, fixed — not user-controlled

for each frame in vocalTraceFrames:
    skip if outside visible beat range

    x = beatToX(frame.beat)           // FIXED — never changes after recording
    missY = pitchToY(frame.sungPitch) // FIXED — never changes after recording

    // Draw-time hit evaluation: look up which note (if any) covers this beat
    isHit = false
    drawY = missY
    for each note:
        if note covers frame.beat:
            isHit = |frame.sungPitch - note.pitch| <= HARD_TOL
            if isHit: drawY = pitchToY(note.pitch)  // snap to note row (Ultrastar style)
            break

    color = pink/gold/rap-orange (hit) or orange (miss/no note)
    fillRect(x, drawY - frameH/2, frameW, frameH)
```

### Key principles

**X is fixed at record time.** `x = beatToX(frame.beat)` — the beat was computed when the frame was recorded and never changes. Moving, resizing, or deleting a note has no effect on any frame's X position.

**Y for misses is fixed at record time.** `missY = pitchToY(frame.sungPitch)` — the octave-corrected sung pitch is stored once and used for miss rendering. Moving a note up/down does not move miss blocks.

**Y for hits snaps to the current note row.** `drawY = pitchToY(note.pitch)` — hit blocks sit exactly on the note rectangle (Ultrastar style). If the note moves vertically, hit blocks follow.

**Color is the only draw-time evaluation.** At each draw, we look up whether the current note at `frame.beat` is a hit or miss. This means:
- Moving a note horizontally → frames no longer covered by it → turn orange immediately
- Moving a note vertically → hit/miss threshold re-evaluated on every redraw
- Deleting a note → frames render orange (no note found)

**Frame width is fixed (`frameW`), not capped at note boundaries.** The last frame of a note may extend a few pixels past the note's right edge into the inter-note gap. This is acceptable and avoids any note-position dependency.

### Constants
- `HARD_TOL = 1` semitone (fixed, not tied to `pitchTolerance` UI)
- `vtBeatGap = VOCAL_TRACE_STEP_SEC * bpm / 15` — beat-space width of one frame
- Frame height = `noteHeight`
- Hit colors: `rgba(255, 80, 180, 0.45)` pink / `rgba(255, 215, 0, 0.45)` gold / `rgba(255, 152, 0, 0.45)` rap
- Miss color: `rgba(255, 140, 50, 0.45)` orange

---

## Green Line (Mic / Sing-Along) — Target Architecture

The green draw loop should mirror the pink draw loop above. The record pipeline is different (live mic, rAF timing), but the draw principles are identical.

### How green differs from pink

| | Pink | Green |
|---|---|---|
| Audio source | Pre-recorded vocal file | Live mic (`micAnalyser`) |
| Sample rate | Fixed 25ms grid | rAF ~16ms (variable) |
| Stored per frame | `{ beat, sungPitch }` | `{ beat, sungPitch, isHit }` |
| `isHit` | Draw-time only (not stored) | Currently baked at record time → **should move to draw time** |
| `HARD_TOL` | Fixed = 1 | Should use `pitchTolerance` UI setting (1/2/3) |
| Frame rendering | Frame-by-frame (25ms → ~50px, no overlap) | Group consecutive same-state frames into one rect (16ms rAF → dense frames, grouping avoids tiny fragmented blocks) |
| First-frame snap | None — X purely from `frame.beat` | None — gap ≤ 1 rAF frame (~8px), acceptable |
| Miss color | Orange | Orange (same) |

### Target draw pipeline (green)

```
HARD_TOL = pitchTolerance  // 1=hard, 2=medium, 3=easy — user-controlled

Group consecutive frames by draw-time isHit:
    for each group of consecutive same-state frames:
        x_start = beatToX(group[0].beat)
        x_end   = beatToX(group[-1].beat) + frameW

        note = note covering group[0].beat (if any)
        isHit = note exists AND |group[0].sungPitch - note.pitch| <= HARD_TOL
        drawY = isHit ? pitchToY(note.pitch) : pitchToY(group[0].sungPitch)
        color = green/gold/rap-orange (hit) or orange (miss)
        fillRect(x_start, drawY - frameH/2, x_end - x_start, frameH)
```

**What changes from current green:**
1. Re-evaluate `isHit` at draw time using `pitchTolerance` instead of stored value
2. Miss color: red → orange `rgba(255, 140, 50, 0.45)`
3. Keep grouping (don't switch to frame-by-frame)

**What stays the same:**
- Record pipeline (rAF mic sampling, rolling median, octave correction)
- `micNoteHits` data structure
- Grouping logic for consecutive frames

### Sung fill (2026-12-23)

As UltrastarDJ (`Core/Game/PlayerScorer`, its docs "Sung fill") and UltraStar Deluxe, in `lib/micTrail.js`
(`createSungBeats`, tested); it replaces the per-frame drawing above. Each frame's pitch (median of the last 3, each moved
an octave toward the note) is scored at its sung position (`sungTime`): the whole beat is right or wrong, decided then.
**Difficulty** as the games: Easy ±2, Medium ±1, Hard exact, octave-invariant, nearest semitone (`DIFFICULTIES`; the
old ±3/±2/±1 setting is read once as easy/medium/hard). A right beat banks one forgiven miss (joker); a pause clears it.
Rap and freestyle notes: any sound is right. Drawing: beats of the same kind join, gaps of up to 2 beats bridged (frames
skip beats at high BPM); right beats fill the note, wrong ones are drawn at the row of the first wrong beat (no vibrato
jitter); the beat being sung ends at the sung position, so the fill grows smoothly. Singing a part again replaces it.
While singing (mic on, playing) the playhead is drawn at the sung position (`sungTime`, the mic delay earlier), so
the fill grows at the line. Only the drawn line moves; playback, page scrolling and scoring keep the real position.
It is then slightly behind what you hear, by the mic's own part of the delay (10–40 ms); the calibration measures
only the total. The pink vocal trace has
its own choice (`vocalDifficulty`, default Medium = the ±1 it always had), shown next to its button, octave-invariant
and decided when drawing, so a change recolours it at once.

### Mic delay (calibration)

A pitch heard now was sung a moment ago: speaker, air, mic, the system's input buffers and the pitch window (≈ 10 ms)
add up, on Windows often 100–300 ms, with Bluetooth more. `sampleMicPitch` therefore compares it with the song at
`sungTime(playhead, micDelayMs, playbackRate)` (`lib/micCalibration.js`): earlier by the delay, scaled by the speed. The
voice is not delayed or played back (the editor never plays the mic); the green blocks lag the playhead by the delay,
as expected. As in UltrastarDJ (`LatencyTest`):

- **Calibrate** (⏱ button next to Mic, `MicCalibrationModal.svelte`): an A4 tone on the mic's AudioContext, 5 times;
  the editor's own detection (pitchy, after the high-pass) must hear it twice in a row; median of at least 3 tries
  heard, flagged when they are more than 80 ms apart. The delay can also be set by hand (0–1000 ms).
- **Kept per speaker and mic** (`localStorage.micCalibrations`, key `<default output label>|<mic label>`): Bluetooth
  adds hundreds of ms, so a value is only valid where it was measured.
- **Not calibrated**: an estimate from `AudioContext.outputLatency + baseLatency` and the track's `latency` (where the
  browser gives them) + 30 ms, shown with a `?`.

Checked with a 200 ms DelayNode between the tone and the analyser in Chrome: 211 ms measured (the rest is the pitch
window). Segment recording (recorded voice placed in the song) does not use the delay yet.

---

## Resolved Bugs

### ✅ PL/green timing offset — dots appeared ~23ms early
Stored beat used `startSample / sampleRate` (FFT window start). Fixed to `(startSample + fftSize/2) / sampleRate` (center of the 46ms window). Applied in `_detectPitchFrames`.

### ✅ PL/green Y snapping — dots on integer semitone rows
Stored `pitch = Math.round(midiFloat)` caused staircase. Fixed: `_detectPitchFrames` now also stores `pitchRaw` (float MIDI). Draw loops use `pitchToY(frame.pitchRaw ?? frame.pitch)` for smooth curves.

### ✅ Pink came late where the pitch changes (2026-12-23)
`sampleVocalTrace` took the median of the last 5 steps (125 ms): a new pitch won only after 3 steps, ≈ 50 ms late
(2 beats at BPM 600), and each window started at its point (23 ms early). The file is all there, so now each step's raw
pitch is read with its window centred on it (`vocalTraceRawAt`, cached per step) and the median is of the 2 steps
before and the 2 after. Checked with legato tone bursts that change pitch exactly at the note starts: the pink starts
and ends with each note, at 1× and 0.5×.

Then the steps: every 25 ms, a beat at 531 BPM is 28 ms, so the first step inside a note fell up to almost a beat after
its start (and the last one's block ran past its end). A frame now stands for half a step either side of its point: it
is recorded where that reaches into a note, and a hit is drawn on each note it overlaps, cut at the note's start and
end; a miss stays at the pitch heard. Checked on a real song (531 BPM): every note pink from start to end.

Less clear readings: a step needs clarity 0.8 (`micClarityThreshold`); one from 0.4 counts too when a clear reading
within 4 steps (100 ms) is at most 2 semitones away, octave-invariant (`vocalTraceRawAt`): the start and end of a
sound and consonants are less clear. On the real song's first 40 s it filled 3 more of 424 steps in notes (419 before):
nearly every note was clear already; an empty note is usually one where the voice isn't (the first "I" lay 3 beats
before the sung one).

### ✅ Pink frames moved when notes were moved
First-frame snap (`x = beatToX(n.startBeat)`) and noteEndX capping (`cappedW = min(frameW, noteEndX - x)`) both depended on current note position. Fixed: both removed. X is now purely `beatToX(frame.beat)`, width is always `frameW`. (2026-12-23: hits are cut at the note's edges again, see above; a frame keeps its place, only the part outside the note isn't drawn.)
