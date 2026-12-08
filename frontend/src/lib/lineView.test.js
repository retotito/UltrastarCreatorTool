import { test } from 'node:test';
import assert from 'node:assert/strict';
import { songLines, lineAt, fitLine } from './lineView.js';

const note = (startBeat, duration, extra = {}) => ({ startBeat, duration, type: 'normal', ...extra });
const brk = (startBeat, extra = {}) => ({ startBeat, duration: 0, type: 'break', ...extra });

test('songLines splits the notes at the line breaks and keeps the break that starts each line', () => {
  const lines = songLines([note(10, 4), note(16, 4), brk(22), note(24, 2), note(30, 6)]);
  assert.deepEqual(lines, [{ start: -Infinity, first: 10, last: 20 }, { start: 22, first: 24, last: 36 }]);
});

test('songLines ignores the order of the notes; with several breaks the last one starts the line', () => {
  const lines = songLines([note(24, 2), brk(22), note(10, 4), brk(5), brk(23)]);
  assert.deepEqual(lines, [{ start: 5, first: 10, last: 14 }, { start: 23, first: 24, last: 26 }]);
});

test('songLines keeps only the notes asked for (one singer of a duet)', () => {
  const notes = [note(0, 4, { singer: 1 }), note(8, 4, { singer: 2 }), brk(13, { singer: 2 }), note(20, 4, { singer: 2 })];
  assert.deepEqual(songLines(notes, n => n.singer === 2).map(l => [l.first, l.last]), [[8, 12], [20, 24]]);
});

test('songLines: a note at the same beat as a break starts the next line', () => {
  const lines = songLines([note(20, 4), note(10, 4), brk(20)]);
  assert.deepEqual(lines.map(l => [l.first, l.last]), [[10, 14], [20, 24]]);
});

test('lineAt switches at the line break, as UltraStar Deluxe does', () => {
  // "whatever" ends at 14, the next line starts at 60; the break sits at 50
  const lines = songLines([note(10, 4), brk(50), note(60, 8)]);
  assert.equal(lineAt(lines, 30).index, 0);    // the sung line stays during the pause
  assert.equal(lineAt(lines, 49.9).index, 0);
  assert.equal(lineAt(lines, 50).index, 1);    // the next line appears at the break
});

test('lineAt shows the first line before its break and the last line to the end', () => {
  const lines = songLines([note(10, 4), brk(20), note(30, 8)]);
  assert.equal(lineAt(lines, -5).index, 0);
  assert.equal(lineAt(lines, 500).index, 1);
  assert.equal(lineAt([], 5), null);
});

test('fitLine fills the width with 40 px before the first and after the last note', () => {
  const { zoom, scrollX } = fitLine({ first: 100, last: 108 }, 1280);
  assert.equal(zoom, 150);                       // a short line is zoomed in as far as needed
  assert.equal(100 * zoom - scrollX, 40);        // first note 40 px from the left edge
  assert.equal(108 * zoom - scrollX, 1280 - 40); // last note ends 40 px from the right edge
});
