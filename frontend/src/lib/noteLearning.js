// Recording the maintainer's note corrections for the note model (docs/plans/note-learning.md), dev version only.
//
// The editor calls `changed()` after every edit. A short moment later the recorder compares the notes with how they
// were before, in seconds (a BPM or GAP change moves beats, not notes), and sends one event per changed, added or
// removed note, with the notes around it and what was listened to since the last change: played ranges with their
// speed, and scrub positions with their times (lingering shows where was listened carefully). `played()` on pause also sends the notes that were listened to (left unchanged, they
// are examples of "nothing to change").

const DEBOUNCE_MS = 400;
const SEND_EVERY_MS = 3000;
const MAX_SCRUBS = 1000;         // scrub positions kept between two changes
const TIME_EPSILON = 0.0005;     // s: smaller differences are rounding, not a change
const MAX_WAITING = 5000;        // events kept while the backend can't be reached

const round = (x, digits = 4) => (x == null || !Number.isFinite(x) ? null : Math.round(x * 10 ** digits) / 10 ** digits);

/** A note as an example sees it: times in seconds on `grid` ({ bpm, gapMs }), plus its beats. */
export function noteAt(note, grid) {
  const sec = beat => grid.gapMs / 1000 + beat * 15 / grid.bpm;
  const isBreak = note.type === 'break';
  const end = isBreak ? (note.endBeat ?? note.startBeat) : note.startBeat + (note.duration ?? 0);
  return {
    id: note.id, type: note.type || 'normal',
    start: round(sec(note.startBeat)), end: round(sec(end)),
    beat: note.startBeat, length: isBreak ? null : note.duration,
    pitch: isBreak ? null : note.pitch, syllable: isBreak ? null : (note.syllable ?? ''),
    ...(note.singer != null ? { singer: note.singer } : {}),
    ...(note.original && !isBreak ? { original: { beat: note.original.startBeat, length: note.original.duration, pitch: note.original.pitch } } : {}),
  };
}

function sameNote(a, b) {
  return a.type === b.type && a.pitch === b.pitch && a.syllable === b.syllable && a.singer === b.singer
    && Math.abs(a.start - b.start) < TIME_EPSILON && Math.abs(a.end - b.end) < TIME_EPSILON;
}

/** What changed between `before` and `after` (lists from `noteAt`): [{ kind: 'change'|'add'|'remove', before, after }]. */
export function diffNotes(before, after) {
  const old = new Map(before.map(n => [n.id, n]));
  const now = new Map(after.map(n => [n.id, n]));
  const out = [];
  for (const n of after) {
    const was = old.get(n.id);
    if (!was) out.push({ kind: 'add', before: null, after: n });
    else if (!sameNote(was, n)) out.push({ kind: 'change', before: was, after: n });
  }
  for (const n of before) if (!now.has(n.id)) out.push({ kind: 'remove', before: n, after: null });
  return out;
}

/** The notes (not breaks) just before and after `note` in time: what the maintainer hears around it. */
export function neighbours(list, note) {
  const sung = list.filter(n => n.type !== 'break' && n.id !== note.id).sort((a, b) => a.start - b.start);
  const prev = sung.filter(n => n.start < note.start).at(-1) ?? null;
  const next = sung.find(n => n.start >= note.start) ?? null;
  return { prev, next };
}

/**
 * The recorder. `getNotes()` and `getGrid()` give the editor's notes and { bpm, gapMs } now; `getState()` what else
 * matters ({ rate, track }); `getPlayhead()` the playhead's exact time, before rounding to the grid; `send(events)`
 * delivers a batch (returns a promise). `onStatus({ saved, reply })` follows every batch: whether it was saved, and what
 * `send` resolved to.
 */
export function createNoteRecorder({ getNotes, getGrid, getState = () => ({}), getPlayhead = () => null, send, onStatus = () => {}, now = () => Date.now() }) {
  let baseline = [];
  let queue = [];
  let listening = { played: [], scrubs: [] };
  let playFrom = null;
  let debounce = null;
  let pendingSource = 'edit';
  let pendingPlayhead = null;
  let sender = null;
  let batch = 0;

  const snapshot = () => {
    const grid = getGrid();
    return getNotes().map(n => noteAt(n, grid));
  };

  function enqueue(events) {
    queue.push(...events);
    if (!sender) sender = setTimeout(() => { sender = null; flush(); }, SEND_EVERY_MS);
  }

  function compare(source) {
    debounce = null;
    const current = snapshot();
    const changes = diffNotes(baseline, current);
    baseline = current;
    if (!changes.length) return;
    batch += 1;
    const heard = listening;
    listening = { played: [], scrubs: [] };
    const state = getState();
    enqueue(changes.map(c => {
      const note = c.after || c.before;
      return { ...c, source, batch, at: now(), playhead: pendingPlayhead, grid: getGrid(), ...state,
               ...neighbours(current, note), heard };
    }));
  }

  return {
    /** Compare a change still waiting now: before something that moves every note (a BPM or GAP change). */
    settle() {
      if (debounce) { clearTimeout(debounce); compare(pendingSource); }
    },
    /** The notes as they are now become the reference, without recording a change: after a BPM or GAP change, or
     * the text editor (call `settle()` before it). */
    rebaseline() {
      if (debounce) { clearTimeout(debounce); debounce = null; }
      baseline = snapshot();
    },
    start(info = {}) {
      baseline = snapshot();
      enqueue([{ kind: 'start', at: now(), grid: getGrid(), notes: baseline.length, ...info }]);
    },
    /** After an edit; `source`: 'edit', 'undo', 'redo'. Changes close together become one comparison. */
    changed(source = 'edit') {
      if (debounce) clearTimeout(debounce);
      else pendingSource = 'edit';
      if (source !== 'edit') pendingSource = source;   // an undo stays an undo when markUnsaved follows
      pendingPlayhead = round(getPlayhead());
      debounce = setTimeout(() => compare(pendingSource), DEBOUNCE_MS);
    },
    playStarted(timeSec) { playFrom = timeSec; },
    /** Playback paused at `timeSec`: the range goes with the next change, and its notes are sent as listened to. */
    playStopped(timeSec) {
      if (playFrom == null) return;
      const from = Math.min(playFrom, timeSec), to = Math.max(playFrom, timeSec);
      playFrom = null;
      if (to - from < 0.05) return;
      const state = getState();
      listening.played.push({ from: round(from, 3), to: round(to, 3), at: now(), ...state });
      const heard = snapshot().filter(n => n.type !== 'break' && n.end > from && n.start < to);
      if (heard.length) enqueue([{ kind: 'listen', at: now(), from: round(from, 3), to: round(to, 3), ...state, notes: heard }]);
    },
    /** One scrub position, kept as [position in the song (s), when (ms)]. */
    scrubbed(timeSec) {
      const scrubs = listening.scrubs;
      if (scrubs.length >= MAX_SCRUBS) scrubs.shift();
      scrubs.push([round(timeSec, 3), now()]);
    },
    /** A note taught with T: the event is sent at once, after the changes made during the lesson. */
    lesson(event) {
      this.settle();
      enqueue([{ kind: 'lesson', at: now(), grid: getGrid(), ...getState(), ...event }]);
      return flush();
    },
    /** Send what is waiting; also when the window closes. */
    flush() { return flush(); },
    stop() {
      if (debounce) { clearTimeout(debounce); compare(pendingSource); }
      return flush();
    },
  };

  function flush() {
    if (sender) { clearTimeout(sender); sender = null; }
    if (!queue.length) return Promise.resolve();
    const events = queue;
    queue = [];
    return Promise.resolve(send(events)).then(
      reply => { onStatus({ saved: true, reply }); },
      () => {
        queue = events.concat(queue).slice(-MAX_WAITING);
        onStatus({ saved: false });
      });
  }
}
