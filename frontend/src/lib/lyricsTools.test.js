import { test } from 'node:test';
import assert from 'node:assert/strict';
import { findMatches, lyricsShortcut, matchFrom } from './lyricsTools.js';

test('search finds every place, in any case, as typed', () => {
  assert.deepEqual(findMatches('Love me\nmy LOVE, love', 'love'), [
    { from: { line: 0, ch: 0 }, to: { line: 0, ch: 4 } },
    { from: { line: 1, ch: 3 }, to: { line: 1, ch: 7 } },
    { from: { line: 1, ch: 9 }, to: { line: 1, ch: 13 } },
  ]);
  assert.equal(findMatches('Was? (oh) a-ha', '? (').length, 1);
  assert.equal(findMatches('a-ha / [x]', 'a-ha / [').length, 1);
  assert.equal(findMatches('ÜBER über', 'über').length, 2);
  assert.equal(findMatches('don’t', "don't").length, 1);
  assert.deepEqual(findMatches('a b', ' '), []);
});

test('the search starts at the cursor and goes round', () => {
  const matches = findMatches('la\nla\nla', 'la');
  assert.equal(matchFrom(matches, { line: 1, ch: 0 }), 1);
  assert.equal(matchFrom(matches, { line: 1, ch: 1 }), 2);
  assert.equal(matchFrom(matches, { line: 2, ch: 1 }), 0);
  assert.equal(matchFrom([], { line: 0, ch: 0 }), -1);
});

test('keys: paste stays paste, AltGr still types', () => {
  assert.equal(lyricsShortcut({ altKey: true, code: 'KeyF', key: 'ƒ' }, true), 'mix');
  assert.equal(lyricsShortcut({ altKey: true, code: 'KeyV', key: '√' }, true), 'vocals');
  assert.equal(lyricsShortcut({ altKey: true, shiftKey: true, code: 'KeyV' }, true), 'cleaned');
  assert.equal(lyricsShortcut({ metaKey: true, code: 'KeyV', key: 'v' }, true), null);
  assert.equal(lyricsShortcut({ ctrlKey: true, altKey: true, code: 'KeyF', key: 'f' }, false), null);
  assert.equal(lyricsShortcut({ metaKey: true, key: 'f' }, true), 'find');
  assert.equal(lyricsShortcut({ ctrlKey: true, key: 'f' }, true), null);
  assert.equal(lyricsShortcut({ ctrlKey: true, key: 'f' }, false), 'find');
});
