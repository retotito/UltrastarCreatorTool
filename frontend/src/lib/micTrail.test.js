import test from 'node:test';
import assert from 'node:assert/strict';
import { createSungBeats, difficultyFromOldTolerance, matches, midiOf, octaveDistance, toleranceOf,
         wrapToNote } from './micTrail.js';

const NOTE = { id: 'n1', startBeat: 10, duration: 20, pitch: 60 };

test('difficulties as UltraStar Deluxe and UltrastarDJ: easy ±2, medium ±1, hard exact', () => {
  assert.equal(toleranceOf('easy'), 2);
  assert.equal(toleranceOf('medium'), 1);
  assert.equal(toleranceOf('hard'), 0);
  assert.equal(difficultyFromOldTolerance(3), 'easy');
  assert.equal(difficultyFromOldTolerance(1), 'hard');
});

test('matching ignores the octave and counts the nearest semitone', () => {
  assert.equal(midiOf(440), 69);
  assert.equal(octaveDistance(72, 60), 0);
  assert.equal(octaveDistance(49, 60), 1);       // B an octave down
  assert.ok(matches(62.4, 60, 2));
  assert.ok(!matches(62.6, 60, 2));
  assert.ok(matches(60.4, 60, 0));
  assert.ok(!matches(61, 60, 0));
  assert.equal(wrapToNote(75, 60), 63);
});

function sing(sung, pitches, { from = 10, step = 0.7, tolerance = 1 } = {}) {
  let beat = from;
  for (const p of pitches) {
    sung.sample({ beat, note: beat < NOTE.startBeat + NOTE.duration ? NOTE : null, pitch: p, tolerance });
    beat += step;
  }
  return beat;
}

test('right beats are one block, the edge where the voice is', () => {
  const sung = createSungBeats();
  sing(sung, [60, 60, 60, 60]);           // beats 10, 10.7, 11.4, 12.1
  const blocks = sung.blocks(NOTE);
  assert.equal(blocks.length, 1);
  assert.equal(blocks[0].start, 10);
  assert.ok(Math.abs(blocks[0].end - 12.1) < 1e-9);
  assert.equal(blocks[0].pitch, 60);
});

test('wrong beats are drawn at the first wrong row; the joker forgives one', () => {
  const sung = createSungBeats();
  sing(sung, [60, 60, 64, 64, 64, 65, 65], { step: 1 });
  const blocks = sung.blocks(NOTE);
  assert.deepEqual(blocks.map(b => [b.start, b.correct, b.pitch]), [[10, true, 60], [13, false, 64]]);
});

test('a pause longer than the bridge stays open', () => {
  const sung = createSungBeats();
  sing(sung, [60, 60], { step: 1 });
  sung.silence();
  sing(sung, [60, 60], { from: 20, step: 1 });   // 8 beats = 200 ms at BPM 600
  assert.deepEqual(sung.blocks(NOTE).map(b => [b.start, b.end]), [[10, 12], [20, 21]]);
});

test('singing a part again replaces it', () => {
  const sung = createSungBeats();
  sing(sung, [64, 64, 64, 64, 64, 64], { step: 1, tolerance: 0 });
  sing(sung, [60, 60], { from: 10, step: 1, tolerance: 0 });
  const blocks = sung.blocks(NOTE);
  assert.equal(blocks.length, 1);
  assert.equal(blocks[0].correct, true);
});

test('the difficulty decides', () => {
  const easy = createSungBeats();
  sing(easy, [62, 62, 62], { step: 1, tolerance: 2 });
  assert.equal(easy.blocks(NOTE)[0].correct, true);
  const hard = createSungBeats();
  sing(hard, [62, 62, 62], { step: 1, tolerance: 0 });
  assert.equal(hard.blocks(NOTE)[0].correct, false);
});

test('a dropout of the detection is bridged in time, also between right and wrong', () => {
  const sung = createSungBeats();
  sing(sung, [60, 60], { step: 1, tolerance: 0 });            // beats 10, 11
  sing(sung, [60, 60], { from: 15, step: 1, tolerance: 0 });  // 3 beats missing = 75 ms at BPM 600
  sing(sung, [64, 64, 64], { from: 17, step: 1, tolerance: 0 });
  assert.deepEqual(sung.blocks(NOTE, 0.025).map(b => [b.start, b.end, b.correct]), [[10, 18, true], [18, 19, false]]);   // 19: the voice is there now
  // at BPM 300 (50 ms a beat) a gap of 6 beats is a pause
  const slow = createSungBeats();
  sing(slow, [60], { step: 1 });
  sing(slow, [60], { from: 17, step: 1 });
  assert.equal(slow.blocks(NOTE, 0.05).length, 2);
});
