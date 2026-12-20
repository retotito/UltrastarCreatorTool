import test from 'node:test';
import assert from 'node:assert/strict';
import { audioFileName, songBaseName } from './saveAudio.js';

test('a saved audio file is named after artist and title, or what there is', () => {
  assert.equal(songBaseName('AC/DC', ' Hells Bells '), 'ACDC - Hells Bells');
  assert.equal(songBaseName('', 'Title'), 'Title');
  assert.equal(songBaseName(undefined, ''), 'Untitled Song');
});

test('saved vocals and instrumental are marked in the name', () => {
  assert.equal(audioFileName('A - B', 'original', 'mp3'), 'A - B.mp3');
  assert.equal(audioFileName('A - B', 'vocals', 'ogg'), 'A - B [VOC].ogg');
  assert.equal(audioFileName('A - B', 'instrumental', 'mp3'), 'A - B [INSTR].mp3');
});
