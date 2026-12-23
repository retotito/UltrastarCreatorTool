// The sung fill of mic sing-along, as UltrastarDJ (Core/Game/PlayerScorer, docs/03-game-engine.md "Sung fill") and
// UltraStar Deluxe draw it: every beat of a note is right or wrong, decided when it is sung; the fill grows beat by
// beat, and the beat being sung ends at the sung position, so it grows smoothly. Right beats fill the note, wrong ones
// are drawn at the row sung (the first wrong beat's, so vibrato doesn't make it jitter). Sung position = the song time
// a pitch heard now was sung at (micCalibration.sungTime).

/** Semitones off that still count (octave-invariant), as UltraStar Deluxe and UltrastarDJ. */
export const DIFFICULTIES = [
  { id: 'easy', label: 'Easy (±2)', tolerance: 2 },
  { id: 'medium', label: 'Medium (±1)', tolerance: 1 },
  { id: 'hard', label: 'Hard (exact)', tolerance: 0 },
];
export const BRIDGE_BEATS = 2;   // beats with no sample between two sung ones are filled (frames skip beats at high BPM)
export const BRIDGE_SEC = 0.12;  // ... and gaps up to this long (a dropout of the detection, not a pause)

export function toleranceOf(difficulty) {
  return (DIFFICULTIES.find(d => d.id === difficulty) || DIFFICULTIES[0]).tolerance;
}

/** The difficulty from the editor's old setting (±3 / ±2 / ±1 tolerance). */
export function difficultyFromOldTolerance(value) {
  return { 3: 'easy', 2: 'medium', 1: 'hard' }[value] || 'easy';
}

/** The pitch as a MIDI number with fractions (A4 = 69). */
export function midiOf(frequency) {
  return 12 * Math.log2(frequency / 440) + 69;
}

export function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

/** Semitones between the sung pitch (rounded) and the note, ignoring the octave: 0–6. */
export function octaveDistance(sungPitch, notePitch) {
  const diff = Math.abs(Math.round(sungPitch) - notePitch) % 12;
  return diff > 6 ? 12 - diff : diff;
}

export function matches(sungPitch, notePitch, tolerance) {
  return octaveDistance(sungPitch, notePitch) <= tolerance;
}

/** The sung pitch moved by whole octaves to within ±6 semitones of the note (the row a wrong beat is drawn at). */
export function wrapToNote(sungPitch, notePitch) {
  let p = sungPitch;
  while (p > notePitch + 6) p -= 12;
  while (p < notePitch - 6) p += 12;
  return p;
}

/**
 * The sung beats of a song: per note id a Map of whole beat → { correct, pitch }. `sample()` takes each pitch heard
 * (null for no clear pitch) at its sung position; a correct beat banks one forgiven miss (the joker, as Tune Perfect
 * and UltrastarDJ), a pause clears it. Singing a part again replaces what was sung there.
 */
export function createSungBeats() {
  const notes = new Map();
  let joker = false;
  let lastBeat = -Infinity;
  let live = null;            // the note and position being sung now: { noteId, beat }

  function sample({ beat, note, pitch, tolerance }) {
    const whole = Math.floor(beat);
    if (whole < lastBeat - BRIDGE_BEATS) {       // rewound: what was sung from here on goes
      for (const beats of notes.values()) for (const b of beats.keys()) if (b >= whole) beats.delete(b);
    }
    lastBeat = whole;
    if (pitch == null) { joker = false; live = null; return; }
    if (!note) { live = null; return; }
    let correct;
    if (note.isRap) correct = true;
    else if (note.isFreestyle) correct = true;
    else {
      correct = matches(pitch, note.pitch, tolerance);
      if (correct) joker = true;
      else if (joker) { joker = false; correct = true; }
    }
    if (!notes.has(note.id)) notes.set(note.id, new Map());
    notes.get(note.id).set(whole, { correct, pitch: correct ? note.pitch : wrapToNote(pitch, note.pitch) });
    live = { noteId: note.id, beat };
  }

  /** A pause: the fill stops growing where it is. */
  function silence() { joker = false; live = null; }

  /** The blocks to draw for a note: [{ start, end, correct, pitch }] in beats. `secPerBeat` (15 / BPM) for the
   * gaps that are bridged. */
  function blocks(note, secPerBeat = 0.025) {
    const bridge = Math.max(BRIDGE_BEATS, BRIDGE_SEC / secPerBeat);
    const beats = notes.get(note.id);
    if (!beats?.size) return [];
    const sorted = [...beats.keys()].sort((a, b) => a - b);
    const out = [];
    for (const b of sorted) {
      const { correct, pitch } = beats.get(b);
      const last = out[out.length - 1];
      const bridged = last && b - last.end <= bridge;
      if (bridged && last.correct === correct) {
        last.end = b + 1;                       // the row stays the first wrong beat's
      } else {
        if (bridged) last.end = b;              // right then wrong (or back): the first reaches the second
        out.push({ start: b, end: b + 1, correct, pitch });
      }
    }
    // The beat being sung ends where the voice is now
    if (live?.noteId === note.id && out.length) {
      const last = out[out.length - 1];
      if (last.end === Math.floor(live.beat) + 1) last.end = Math.max(last.start, live.beat);
    }
    const end = note.startBeat + note.duration;
    for (const block of out) block.end = Math.min(block.end, end);
    return out;
  }

  function clear() { notes.clear(); joker = false; lastBeat = -Infinity; live = null; }

  /** For the export: per note id, the beats sung and how many were right. */
  function summary() {
    const out = {};
    for (const [id, beats] of notes) {
      const values = [...beats.values()];
      out[id] = { sungBeats: values.length, correctBeats: values.filter(v => v.correct).length,
                  beats: Object.fromEntries([...beats].map(([b, v]) => [b, v])) };
    }
    return out;
  }

  return { sample, silence, blocks, clear, summary, get size() { return notes.size; }, get live() { return live; } };
}
