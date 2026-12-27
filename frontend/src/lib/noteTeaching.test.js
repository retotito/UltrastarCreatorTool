import { test } from 'node:test';
import assert from 'node:assert/strict';
import { describeProposal, describeResult, proposalOnGrid, scoreText } from './noteTeaching.js';

const grid = { bpm: 600, gapMs: 1000 };   // one beat = 25 ms
const proposal = { start: { time: 1.21, sure: 0.8, reason: 'the vowel begins there' }, end: { time: 1.49, sure: 0.2, reason: 'the vowel ends there' } };

test('a proposal sits on whole beats, at least one long', () => {
  assert.deepEqual(proposalOnGrid(proposal, grid), { startBeat: 8, duration: 12, start: 1.2, end: 1.5, pitch: null });
  assert.equal(proposalOnGrid({ start: { time: 1.21 }, end: { time: 1.205 } }, grid).duration, 1);
});

test('what it would do and how it did, in words', () => {
  const on = proposalOnGrid(proposal, grid);
  assert.equal(describeProposal({ start: 1.15, end: 1.5 }, on, proposal), 'Start 50 ms later: the vowel begins there · End stays (not sure)');
  assert.equal(describeResult(on, { start: 1.2, end: 1.45 }, grid), 'start right · end 2 beats too late');
  assert.equal(describeResult(on, { start: 1.225, end: 1.3 }, grid, true), 'start 1 beat too early');
});

test('the pitch, when it proposes one', () => {
  const p = { ...proposal, pitch: { pitch: 62, sure: 0.9, reason: "that's what is sung there" } };
  const on = proposalOnGrid(p, grid);
  assert.match(describeProposal({ start: 1.2, end: 1.5, pitch: 65 }, on, p), /· Pitch 3 down: that's what is sung there$/);
  assert.match(describeProposal({ start: 1.2, end: 1.5, pitch: 62 }, on, p), /· Pitch stays$/);
  assert.equal(describeResult(on, { start: 1.2, end: 1.5, pitch: 61 }, grid), 'start right · end right · pitch 1 too high');
});

test('no score before the first try', () => {
  assert.equal(scoreText({ tries: 0, last: {} }), '');
  assert.equal(scoreText({ tries: 2, last: { start: { close: 1, of: 2 }, end: { close: 0, of: 1 } } }), 'start 1/2 · end 0/1');
});
