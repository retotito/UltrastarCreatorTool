// "Line by line" playback: while the song plays, the editor shows one song line at a time, fitted to the width, so
// you see whether the line breaks sit well.

/**
 * The song's lines (sung notes between line breaks), in song order: [{ start, first, last, notes }] in beats. `start`
 * is the line break before the line (-Infinity for the first line), `first` its first note's start, `last` its last
 * note's end, `notes` its notes in order.
 */
export function songLines(notes, keep = () => true) {
  // a break at the same beat as a note comes first: that note starts the next line
  const sorted = notes.filter(keep).slice()
    .sort((a, b) => a.startBeat - b.startBeat || (b.type === 'break') - (a.type === 'break'));
  const lines = [];
  let line = null;
  let breakBeat = -Infinity;
  for (const note of sorted) {
    if (note.type === 'break') {
      if (line) lines.push(line);
      line = null;
      breakBeat = note.startBeat;   // with several breaks in a row the last one starts the line
      continue;
    }
    const end = note.startBeat + note.duration;
    if (!line) line = { start: breakBeat, first: note.startBeat, last: end, notes: [note] };
    else {
      line.notes.push(note);
      line.first = Math.min(line.first, note.startBeat);
      line.last = Math.max(line.last, end);
    }
  }
  if (line) lines.push(line);
  return lines;
}

/**
 * The line to show when the playhead is at `beat`: { index, start, first, last }, or null without lines. As in
 * UltraStar Deluxe, a line shows from its line break until the next line's break; before the first break the first
 * line shows, after the last break the last one. So where a break sits in a pause decides when the next line appears.
 */
export function lineAt(lines, beat) {
  if (!lines.length) return null;
  let index = 0;
  for (let i = 1; i < lines.length; i++) if (lines[i].start <= beat) index = i;
  return { index, ...lines[index] };
}

/** Zoom (pixels per beat) and scroll so the line fills `width`, with `space` pixels before its first and after its last note. */
export function fitLine(line, width, space = 40) {
  const zoom = Math.max(0.5, (width - 2 * space) / Math.max(1, line.last - line.first));
  return { zoom, scrollX: line.first * zoom - space };
}

/**
 * The lyrics strip at `beat` (Line view): the line `lineAt` shows, each syllable with how far it's sung (0..1), the
 * next line's text, and the lead-in bar as UltraStar Deluxe draws it (src/base/UDraw.pas, SingDrawLyricHelper): it
 * shows from the line break when more than `minGap` beats lie between the break and the first note, and slides from
 * the left to the text, reaching it at the first note; a longer wait than `moveLimit` beats waits at the left first.
 * `lead` is the slide's progress 0..1, or null without a bar.
 */
export function lyricsAt(lines, beat, { minGap = 8, moveLimit = 40 } = {}) {
  const shown = lineAt(lines, beat);
  if (!shown) return null;
  const syllables = shown.notes.map(n => ({
    text: n.syllable ?? '',
    progress: Math.min(1, Math.max(0, (beat - n.startBeat) / Math.max(1, n.duration))),
  }));
  const next = lines[shown.index + 1];
  const nextText = next ? next.notes.map(n => n.syllable ?? '').join('') : null;
  const wait = shown.first - shown.start;
  const left = shown.first - beat;
  const lead = wait > minGap && left > 0
    ? Math.min(1, Math.max(0, 1 - Math.min(left, moveLimit) / Math.min(wait, moveLimit)))
    : null;
  return { index: shown.index, syllables, nextText, lead };
}
