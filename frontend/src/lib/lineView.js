// "Line by line" playback: while the song plays, the editor shows one song line at a time, fitted to the width, so
// you see whether the line breaks sit well.

/**
 * The song's lines (sung notes between line breaks), in song order: [{ start, first, last }] in beats. `start` is the
 * line break before the line (-Infinity for the first line), `first` its first note's start, `last` its last note's end.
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
    if (!line) line = { start: breakBeat, first: note.startBeat, last: end };
    else {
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
