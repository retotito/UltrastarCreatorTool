// Teaching the note model note by note (docs/plans/note-learning.md), dev version only: the texts and the sums.
// Times are in seconds, `grid` is { bpm, gapMs }; a note can only sit on whole beats.

export const MIN_BPM = 600;

/** The model's proposal ({ start: { time }, end: { time }, pitch?: { pitch } }) on the song's grid:
 * { startBeat, duration, start, end, pitch }; pitch null when it has none to propose. */
export function proposalOnGrid(proposal, grid) {
  const beat = t => Math.round((t - grid.gapMs / 1000) * grid.bpm / 15);
  const sec = b => Math.round((grid.gapMs / 1000 + b * 15 / grid.bpm) * 1e4) / 1e4;
  const startBeat = beat(proposal.start.time);
  const duration = Math.max(1, beat(proposal.end.time) - startBeat);
  return { startBeat, duration, start: sec(startBeat), end: sec(startBeat + duration), pitch: proposal.pitch?.pitch ?? null };
}

const move = ms => (Math.abs(ms) < 1 ? 'stays' : `${Math.abs(ms)} ms ${ms > 0 ? 'later' : 'earlier'}`);
const ms = seconds => Math.round(seconds * 1000);

/** What it would do, and why: "Start 70 ms later: the vowel begins there · End stays". */
export function describeProposal(before, onGrid, proposal) {
  const part = (name, side) => {
    const by = ms(onGrid[side] - before[side]);
    const unsure = proposal[side].sure < 0.4 ? ' (not sure)' : '';
    return `${name} ${move(by)}${Math.abs(by) < 1 ? '' : `: ${proposal[side].reason}`}${unsure}`;
  };
  const by = onGrid.pitch == null ? 0 : onGrid.pitch - before.pitch;
  const pitch = onGrid.pitch == null ? '' : ` · Pitch ${by ? `${Math.abs(by)} ${by > 0 ? 'up' : 'down'}: ${proposal.pitch.reason}` : 'stays'}${proposal.pitch.sure < 0.4 ? ' (not sure)' : ''}`;
  return `${part('Start', 'start')} · ${part('End', 'end')}${pitch}`;
}

/** How its try compares with the maintainer's note: "start right · end 2 beats too late". */
export function describeResult(onGrid, after, grid, split = false) {
  const beats = side => Math.round((onGrid[side] - after[side]) * grid.bpm / 15);
  const say = n => (n === 0 ? 'right' : `${Math.abs(n)} beat${Math.abs(n) === 1 ? '' : 's'} too ${n > 0 ? 'late' : 'early'}`);
  const by = onGrid.pitch == null || after.pitch == null ? null : onGrid.pitch - after.pitch;
  const pitch = by == null ? '' : ` · pitch ${by ? `${Math.abs(by)} too ${by > 0 ? 'high' : 'low'}` : 'right'}`;
  return `start ${say(beats('start'))}${split ? '' : ` · end ${say(beats('end'))}`}${pitch}`;
}

/** The score in the toolbar: its first tries, one beat beside counts: "start 6/10 · end 4/10". '' before the first. */
export function scoreText(teaching) {
  const last = teaching?.last;
  if (!last || !teaching.tries) return '';
  const pitch = last.pitch?.of ? ` · pitch ${last.pitch.exact}/${last.pitch.of}` : '';
  return `start ${last.start.close}/${last.start.of} · end ${last.end.close}/${last.end.of}${pitch}`;
}

export function scoreTip(teaching) {
  if (!teaching) return '';
  const all = teaching.all;
  const line = (name, s) => `${name}: ${s.close} of ${s.of} right or one beat beside (${s.exact} exact). Without the model: ${s.untouched_close}`;
  const lessons = `Learned from ${teaching.lessons} notes.`;
  if (!teaching.tries) return `${lessons} Click a note and press T to teach`;
  return `${lessons} Its first tries, all songs:\n${line('Start', all.start)}\n${line('End', all.end)}\n${all.pitch?.of ? `Pitch: ${all.pitch.exact} of ${all.pitch.of} right. Without the model: ${all.pitch.untouched_exact}\n` : ''}The toolbar shows the last 20`;
}
