// Mic delay for singing along in the editor: the time from a sound leaving the speaker to the editor's pitch detection
// recognising it (speaker, air, mic, the system's input buffers, the analysis window). Without it the sung blocks come
// late and a singer on time misses. As in UltrastarDJ: a tone is played and listened for, 5 times, the median is kept
// per speaker and mic. The voice is never delayed; it is compared with the song a moment earlier (`sungTime`).

export const TONE_HZ = 440;           // A4
export const TRIALS = 5;
export const MIN_GOOD_TRIALS = 3;
export const TONE_SEC = 0.5;
export const LISTEN_MS = 1500;        // a tone not heard by then: that try failed
export const PAUSE_MS = 400;          // between tries, so the room is quiet again
export const UNSTEADY_MS = 80;        // tries further apart than this: the result is shown with a warning
export const MAX_DELAY_MS = 1000;
const STORAGE_KEY = 'micCalibrations';
const ANALYSIS_MS = 30;               // the pitch window (2048 samples) half filled, and one display frame

export function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  if (!sorted.length) return null;
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

/** The test tone heard: a clear pitch within ¾ of a semitone of it. */
export function isTone(frequency, clarity, toneHz = TONE_HZ) {
  if (!(frequency > 0) || clarity < 0.85) return false;
  return Math.abs(12 * Math.log2(frequency / toneHz)) <= 0.75;
}

/** The result of the tries (delays in ms, null for one not heard): { delayMs, good, spreadMs, unsteady } or null
 * when too few were heard. */
export function summarize(trials, minGood = MIN_GOOD_TRIALS) {
  const good = trials.filter(t => Number.isFinite(t) && t >= 0 && t <= MAX_DELAY_MS);
  if (good.length < minGood) return null;
  const spreadMs = Math.max(...good) - Math.min(...good);
  return { delayMs: Math.round(median(good)), good: good.length, spreadMs: Math.round(spreadMs),
           unsteady: spreadMs > UNSTEADY_MS };
}

/** A guess before calibrating, from what the browser says about its buffers (not every browser says it). */
export function estimateDelayMs({ outputLatency = 0, baseLatency = 0, inputLatency = 0 } = {}) {
  const sec = (Number(outputLatency) || 0) + (Number(baseLatency) || 0) + (Number(inputLatency) || 0);
  return Math.round(sec * 1000 + ANALYSIS_MS);
}

/** The song time a pitch heard now was sung at: earlier by the delay, in song time (slower at a lower speed). */
export function sungTime(timeSec, delayMs, rate = 1) {
  return timeSec - (Math.max(0, delayMs || 0) / 1000) * (rate || 1);
}

/** A calibration is valid for one speaker with one mic. */
export function calibrationKey(outputLabel, micLabel) {
  return `${(outputLabel || 'default').trim()}|${(micLabel || 'default').trim()}`;
}

export function readCalibrations(storage = globalThis.localStorage) {
  try {
    const value = JSON.parse(storage?.getItem(STORAGE_KEY) || '{}');
    return value && typeof value === 'object' && !Array.isArray(value) ? value : {};
  } catch {
    return {};
  }
}

export function calibrationFor(key, storage = globalThis.localStorage) {
  const ms = readCalibrations(storage)[key];
  return Number.isFinite(ms) ? ms : null;
}

/** Keep a delay for a speaker and mic; null forgets it. */
export function saveCalibration(key, delayMs, storage = globalThis.localStorage) {
  const all = readCalibrations(storage);
  if (delayMs == null) delete all[key];
  else all[key] = Math.max(0, Math.min(MAX_DELAY_MS, Math.round(delayMs)));
  try { storage?.setItem(STORAGE_KEY, JSON.stringify(all)); } catch { /* lasts until the app closes */ }
  return all;
}

/**
 * Measure the delay: plays the tone `trials` times on `ctx` and listens on `analyser` with `findPitch(buffer, rate)`
 * (the editor's own detection). Resolves with the delays in ms (null for a try not heard). `onProgress(i, delayMs)`
 * after each try; `isCancelled()` stops early.
 */
export async function measureDelays({ ctx, analyser, findPitch, trials = TRIALS, onProgress = () => {},
                                      isCancelled = () => false, now = () => performance.now() }) {
  const buffer = new Float32Array(analyser.fftSize);
  const results = [];
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  if (ctx.state === 'suspended') await ctx.resume();
  for (let i = 0; i < trials && !isCancelled(); i++) {
    const startAt = ctx.currentTime + 0.15;
    const startPerf = now() + (startAt - ctx.currentTime) * 1000;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.frequency.value = TONE_HZ;
    gain.gain.setValueAtTime(0, startAt);
    gain.gain.linearRampToValueAtTime(0.5, startAt + 0.005);
    gain.gain.setValueAtTime(0.5, startAt + TONE_SEC - 0.02);
    gain.gain.linearRampToValueAtTime(0, startAt + TONE_SEC);
    osc.connect(gain).connect(ctx.destination);
    osc.start(startAt);
    osc.stop(startAt + TONE_SEC + 0.05);

    let heardAt = null;
    let first = null;         // two readings in a row, so a stray one doesn't count
    while (now() - startPerf < LISTEN_MS && !isCancelled()) {
      await wait(4);
      const t = now();
      if (t < startPerf) continue;
      analyser.getFloatTimeDomainData(buffer);
      const [frequency, clarity] = findPitch(buffer, ctx.sampleRate);
      if (isTone(frequency, clarity)) {
        if (first != null) { heardAt = first; break; }
        first = t;
      } else {
        first = null;
      }
    }
    osc.disconnect();
    const delayMs = heardAt == null ? null : Math.round(heardAt - startPerf);
    results.push(delayMs);
    onProgress(i + 1, delayMs);
    await wait(Math.max(0, TONE_SEC * 1000 + PAUSE_MS - (now() - startPerf)));
  }
  return results;
}
