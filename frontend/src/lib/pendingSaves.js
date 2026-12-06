// Saves that must finish before the window closes. The editor registers a function that saves its last change; when
// the window is closed, the app waits for these (but not longer than a few seconds) before it really closes.

const savers = new Set();

/** Register `save` (returns a promise, or nothing when there is nothing to save). Returns a function to unregister. */
export function registerPendingSave(save) {
  savers.add(save);
  return () => savers.delete(save);
}

/** Run every registered save and wait for them, at most `timeoutMs`. Never throws: closing must not get stuck.
 * Resolves to 'saved', 'failed' (a save threw or rejected) or 'timeout'. */
export async function flushPendingSaves(timeoutMs = 4000) {
  const runs = [...savers].map(save => {
    try {
      return Promise.resolve(save()).then(() => 'saved', () => 'failed');
    } catch {
      return Promise.resolve('failed');
    }
  });
  let timer;
  const timeout = new Promise(resolve => { timer = setTimeout(() => resolve('timeout'), timeoutMs); });
  const all = Promise.all(runs).then(results => (results.includes('failed') ? 'failed' : 'saved'));
  try {
    return await Promise.race([all, timeout]);
  } finally {
    clearTimeout(timer);
  }
}
