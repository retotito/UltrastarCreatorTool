import { test } from 'node:test';
import assert from 'node:assert/strict';
import { registerPendingSave, flushPendingSaves } from './pendingSaves.js';

test('closing waits for a save that is still running', async () => {
  let done = false;
  const unregister = registerPendingSave(() => new Promise(resolve => setTimeout(() => { done = true; resolve(); }, 30)));
  assert.equal(await flushPendingSaves(1000), 'saved');
  assert.equal(done, true);
  unregister();
});

test('nothing registered: closes right away', async () => {
  assert.equal(await flushPendingSaves(1000), 'saved');
});

test('a save that hangs does not keep the window open forever', async () => {
  const unregister = registerPendingSave(() => new Promise(() => {}));
  const started = Date.now();
  assert.equal(await flushPendingSaves(50), 'timeout');
  assert.ok(Date.now() - started < 500);
  unregister();
});

test('a save that fails or throws does not stop closing', async () => {
  const a = registerPendingSave(() => Promise.reject(new Error('backend gone')));
  const b = registerPendingSave(() => { throw new Error('bug'); });
  assert.equal(await flushPendingSaves(1000), 'failed');
  a(); b();
});

test('a save with nothing to do (returns nothing) counts as saved', async () => {
  const unregister = registerPendingSave(() => undefined);
  assert.equal(await flushPendingSaves(1000), 'saved');
  unregister();
});

test('an unregistered save is not run any more (the editor was closed)', async () => {
  let runs = 0;
  const unregister = registerPendingSave(() => { runs++; });
  unregister();
  await flushPendingSaves(1000);
  assert.equal(runs, 0);
});
