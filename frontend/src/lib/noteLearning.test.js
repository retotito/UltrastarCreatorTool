import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createNoteRecorder, diffNotes, neighbours, noteAt } from './noteLearning.js';

const grid = { bpm: 600, gapMs: 1000 };   // one beat = 25 ms
const note = (id, startBeat, duration, pitch = 60, syllable = 'la', extra = {}) => ({ id, startBeat, duration, pitch, syllable, ...extra });
const wait = ms => new Promise(r => setTimeout(r, ms));

test('a note in seconds', () => {
  assert.deepEqual(noteAt(note(1, 40, 8, 62, 'lo', { original: { startBeat: 38, duration: 10, pitch: 61 } }), grid),
    { id: 1, type: 'normal', start: 2, end: 2.2, beat: 40, length: 8, pitch: 62, syllable: 'lo',
      original: { beat: 38, length: 10, pitch: 61 } });
  assert.equal(noteAt({ id: 2, type: 'break', startBeat: 80, endBeat: 90 }, grid).end, 3.25);
});

test('changes, added and removed notes are found; the same moment on another grid is no change', () => {
  const before = [note(1, 0, 4), note(2, 8, 4), note(3, 16, 4)].map(n => noteAt(n, grid));
  const after = [note(1, 0, 4, 61), note(3, 16, 4), note(4, 24, 2)].map(n => noteAt(n, grid));
  assert.deepEqual(diffNotes(before, after).map(c => [c.kind, (c.after || c.before).id]), [['change', 1], ['add', 4], ['remove', 2]]);
  // Twice the BPM, twice the beats: the notes are where they were
  const doubled = { bpm: 1200, gapMs: 1000 };
  assert.deepEqual(diffNotes(before, [note(1, 0, 8), note(2, 16, 8), note(3, 32, 8)].map(n => noteAt(n, doubled))), []);
});

test('the notes around a note, in time', () => {
  const list = [note(3, 16, 4), note(1, 0, 4), { id: 9, type: 'break', startBeat: 10 }, note(2, 8, 4)].map(n => noteAt(n, grid));
  const { prev, next } = neighbours(list, list.find(n => n.id === 2));
  assert.deepEqual([prev.id, next.id], [1, 3]);
});

test('the recorder sends one event per changed note, with what was heard before', async () => {
  let notes = [note(1, 0, 4), note(2, 8, 4)];
  const sent = [];
  const rec = createNoteRecorder({ getNotes: () => notes, getGrid: () => grid, getState: () => ({ rate: 0.75, track: 'vocals' }),
                                   getPlayhead: () => 1.21537, now: () => 5000,
                                   send: events => { sent.push(...events); } });
  rec.start({ songs: 'x' });
  rec.playStarted(1.0); rec.playStopped(1.3);   // notes 1 and 2 heard
  rec.scrubbed(1.21); rec.scrubbed(1.215);
  notes = [note(1, 0, 4), note(2, 9, 3, 59)];
  rec.changed(); rec.changed();                  // one drag, two calls: one comparison
  await wait(450);
  await rec.flush();
  assert.deepEqual(sent.map(e => e.kind), ['start', 'listen', 'change']);
  const change = sent[2];
  assert.deepEqual([change.before.start, change.after.start, change.after.pitch], [1.2, 1.225, 59]);
  assert.deepEqual(change.heard.scrubs, [[1.21, 5000], [1.215, 5000]]);   // where, and when
  assert.equal(change.playhead, 1.2154);                                  // exact, the note is on the grid
  assert.deepEqual(change.heard.played, [{ from: 1, to: 1.3, at: 5000, rate: 0.75, track: 'vocals' }]);
  assert.equal(change.prev.id, 1);
  assert.equal(sent[1].notes.length, 2);
});

test('a BPM change is no correction; a failed send is kept for the next one', async () => {
  let notes = [note(1, 0, 4)];
  let g = grid, fail = true;
  const sent = [], status = [];
  const rec = createNoteRecorder({ getNotes: () => notes, getGrid: () => g, onStatus: s => status.push(s.saved),
                                   send: events => fail ? Promise.reject(new Error('offline')) : sent.push(...events) });
  rec.start();
  notes = [note(1, 0, 4, 62)]; rec.changed('undo'); rec.changed();   // an undo, then markUnsaved
  rec.settle();                                                       // before the BPM change
  g = { bpm: 1200, gapMs: 1000 }; notes = [note(1, 0, 9, 62)];      // the rounding moves the end by 12.5 ms
  rec.rebaseline();
  rec.changed(); await wait(450);
  await rec.flush();          // fails: kept
  fail = false;
  await rec.flush();
  assert.deepEqual(sent.map(e => [e.kind, e.source]), [['start', undefined], ['change', 'undo']]);
  assert.deepEqual(status, [false, true]);
});
