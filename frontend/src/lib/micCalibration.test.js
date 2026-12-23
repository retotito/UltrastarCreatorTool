import test from 'node:test';
import assert from 'node:assert/strict';
import { calibrationFor, calibrationKey, estimateDelayMs, isTone, measureDelays, median, saveCalibration, summarize,
         sungTime } from './micCalibration.js';

function memoryStorage() {
  const data = new Map();
  return { getItem: k => data.get(k) ?? null, setItem: (k, v) => data.set(k, String(v)) };
}

test('median of odd and even counts', () => {
  assert.equal(median([300, 100, 200]), 200);
  assert.equal(median([100, 200, 300, 400]), 250);
  assert.equal(median([]), null);
});

test('only a clear tone near A4 counts', () => {
  assert.ok(isTone(440, 0.95));
  assert.ok(isTone(452, 0.95));          // under ¾ of a semitone
  assert.ok(!isTone(466, 0.95));         // a semitone up
  assert.ok(!isTone(880, 0.95));         // an octave up
  assert.ok(!isTone(440, 0.5));          // not clear
});

test('summary: median of the tries heard, null with too few', () => {
  assert.deepEqual(summarize([200, null, 210, 190, 205]), { delayMs: 203, good: 4, spreadMs: 20, unsteady: false });
  assert.equal(summarize([200, null, null, null, 210]), null);
  assert.equal(summarize([200, 210, 400]).unsteady, true);
});

test('estimate from the browser buffers plus the analysis', () => {
  assert.equal(estimateDelayMs({ outputLatency: 0.1, baseLatency: 0.01, inputLatency: 0.02 }), 160);
  assert.equal(estimateDelayMs({}), 30);
});

test('sung time is earlier by the delay, scaled by the speed', () => {
  assert.equal(sungTime(10, 200), 9.8);
  assert.equal(sungTime(10, 200, 0.5), 9.9);
  assert.equal(sungTime(10, -50), 10);
});

test('calibrations are kept per speaker and mic', () => {
  const storage = memoryStorage();
  const jbl = calibrationKey('JBL Charge 5', 'USB Mic');
  saveCalibration(jbl, 312.4, storage);
  saveCalibration(calibrationKey('MacBook Speakers', 'USB Mic'), 90, storage);
  assert.equal(calibrationFor(jbl, storage), 312);
  assert.equal(calibrationFor(calibrationKey('', ''), storage), null);
  saveCalibration(jbl, null, storage);
  assert.equal(calibrationFor(jbl, storage), null);
});

test('measuring finds when the played tone is heard', async () => {
  const DELAY = 120;
  let heardFrom = Infinity;
  const ctx = {
    state: 'running', currentTime: 0, sampleRate: 48000, destination: {},
    createGain: () => ({ gain: { setValueAtTime() {}, linearRampToValueAtTime() {} }, connect: d => d }),
    createOscillator: () => ({
      frequency: {}, connect: g => g, disconnect() {}, stop() {},
      start: at => { heardFrom = performance.now() + at * 1000 + DELAY; },
    }),
  };
  const analyser = { fftSize: 32, getFloatTimeDomainData() {} };
  const findPitch = () => (performance.now() >= heardFrom ? [440, 0.99] : [0, 0]);
  const delays = await measureDelays({ ctx, analyser, findPitch, trials: 2 });
  assert.equal(delays.length, 2);
  for (const d of delays) assert.ok(d >= DELAY && d < DELAY + 40, `delay ${d}`);
});
