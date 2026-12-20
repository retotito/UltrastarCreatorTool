/** Step 2's search in a text field and its keys (⌘F, ⌥F, ⌥V; Ctrl and Alt on Windows). */

export const isMac = typeof navigator !== 'undefined' && /mac/i.test(navigator.platform || '');

/** A global regex for what is typed in the search field: any case, and ' finds ’ too. Null for nothing to search. */
export function searchPattern(query) {
  if (!query || !query.trim()) return null;
  const escaped = query.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&').replace(/['’‘`´]/g, "['’‘`´]");
  return new RegExp(escaped, 'giu');
}

/** Where `query` is in `text`, as CodeMirror positions: [{ from: {line, ch}, to: {line, ch} }]. */
export function findMatches(text, query) {
  const pattern = searchPattern(query);
  if (!pattern) return [];
  return (text || '').split(/\r\n?|\n/).flatMap((content, line) =>
    [...content.matchAll(pattern)].map(m => ({ from: { line, ch: m.index }, to: { line, ch: m.index + m[0].length } })));
}

/** The index of the first match at or after `pos`, from the start again after the last one; -1 without matches. */
export function matchFrom(matches, pos) {
  if (!matches.length) return -1;
  return Math.max(0, matches.findIndex(({ from }) => from.line > pos.line || (from.line === pos.line && from.ch >= pos.ch)));
}

/**
 * What a key press does in Step 2: 'mix', 'vocals', 'cleaned', 'find' or null. ⌘V stays paste and ⌘F searches, so the
 * players have ⌥. `code` is the key itself: with ⌥ a Mac reports the special character (ƒ, √) as `key`.
 */
export function lyricsShortcut(e, mac = isMac) {
  if (e.altKey && !e.ctrlKey && !e.metaKey) {   // AltGr on Windows is Ctrl+Alt: that types
    if (e.code === 'KeyF' && !e.shiftKey) return 'mix';
    if (e.code === 'KeyV') return e.shiftKey ? 'cleaned' : 'vocals';
    return null;
  }
  const command = mac ? e.metaKey && !e.ctrlKey : e.ctrlKey && !e.metaKey;
  return command && !e.altKey && !e.shiftKey && (e.key || '').toLowerCase() === 'f' ? 'find' : null;
}
