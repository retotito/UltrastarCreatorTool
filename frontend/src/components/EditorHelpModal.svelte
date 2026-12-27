<script>
  export let onClose = () => {};

  // One shortcut per row: [keys, what it does]
  const GROUPS = [
    { label: 'Playback', rows: [
      [['Space'], 'play / pause'],
      [['←', '→'], 'seek 5 s'],
      [['Shift+←→'], 'seek 1 s'],
      [['L'], 'loop on / off'],
      [['M'], 'mic on / off'],
      [['Shift+M'], 'show / hide what you sang'],
      [['V'], 'vocal trace on / off'],
      [['Shift+V'], 'show / hide the vocal trace'],
    ] },
    { label: 'Sound', rows: [
      [['6'], 'vocals only'],
      [['7'], 'edited vocals'],
      [['8'], 'full mix'],
      [['B'], 'switch vocals ↔ full mix'],
      [['9'], 'MIDI tones on / off'],
      [['0'], 'metronome on / off'],
    ] },
    { label: 'Navigate', rows: [
      [['Scroll'], 'pan left / right'],
      [['Ctrl+Scroll'], 'zoom'],
      [[',', '.'], 'previous / next position'],
      [['Shift+,', 'Shift+.'], 'previous / next marker'],
      [['⌘/Ctrl+F'], 'find a syllable (or 🔍)'],
    ] },
    { label: 'View', rows: [
      [['1'], 'Page: jumps a page at the edge'],
      [['2'], 'Scroll: the notes move, the playhead stays'],
      [['3'], 'Line: one line at a time, as in the game'],
    ] },
    { label: 'Line view (3)', note: 'A preview: only the pitch can be changed. Page and Scroll use all the other shortcuts.', rows: [
      [['←', '→'], 'line before / after'],
      [['Shift+←→'], 'seek 1 s'],
      [['Space'], 'play / pause'],
      [['L'], 'loop this line'],
      [['Click'], 'on the scrollbar: move the playhead, drag to scrub'],
      [['Click'], 'on a note: hear its pitch'],
      [['↑', '↓'], 'pitch of that note ±1 (Shift: ±12)'],
      [['Esc', '1'], 'or double-click: back to editing'],
    ] },
    { label: 'Select', rows: [
      [['Click'], 'select a note'],
      [['Ctrl+Click'], 'select more notes'],
      [['Ctrl+Drag'], 'select with a box'],
      [['Tab'], 'next note'],
      [['Shift+Tab'], 'previous note'],
      [['Y'], 'select the note at the playhead'],
      [['Esc'], 'deselect'],
    ] },
    { label: 'Edit note', rows: [
      [['Drag'], 'move'],
      [['Shift+Drag'], 'move in time only'],
      [['↑', '↓'], 'pitch ±1 semitone'],
      [['Ctrl+↑↓'], 'pitch ±1 octave'],
      [['Option+←→'], 'extend to the next note'],
      [['Shift+Option+←→'], 'move the border between notes'],
      [['Ctrl+←→'], 'resize the right edge'],
      [['Shift+Ctrl+←→'], 'resize the left edge'],
      [['S'], 'split'],
      [['Del'], 'delete'],
      [['N'], 'new note at the cursor'],
      [['P'], 'play its pitch'],
      [['E'], 'edit the syllable'],
    ] },
    { label: 'Clipboard & Tools', rows: [
      [['Ctrl+X/C/V'], 'cut / copy / paste'],
      [['Ctrl+Z'], 'undo'],
      [['Shift+Ctrl+Z'], 'redo'],
      [['Ctrl+S'], 'save'],
      [['Ctrl+G'], 'set GAP'],
    ] },
    { label: 'Duet', rows: [
      [['D'], 'switch the singer you edit'],
      [['Duet 🎤'], 'start a duet, rename or swap singers, back to solo'],
      [['Right-click'], 'on a note: move, link, unlink, select a singer\'s notes'],
      [['Right-click'], 'on a break: for both singers or only one'],
      [['Both'], 'next to MIDI: tones for both singers or only yours'],
    ] },
  ];

  function handleKeydown(e) {
    if (e.key === 'Escape') onClose();
  }
</script>

<svelte:window on:keydown={handleKeydown} />

<!-- Backdrop -->
<div class="help-backdrop" on:mousedown|self={onClose}>
  <div class="help-modal">
    <div class="help-header">
      <span class="help-title">? Help &amp; Shortcuts</span>
      <button class="help-close" on:click={onClose}>✕</button>
    </div>

    <div class="help-body">

      <!-- Legend -->
      <section>
        <h3>Legend</h3>
        <div class="legend-grid">
          <div class="legend-item">
            <span class="swatch" style="background:#4fc3f744;border:1px solid #4fc3f7"></span>
            Normal note
          </div>
          <div class="legend-item">
            <span class="swatch" style="background:#ffd70044;border:1px solid #ffd700"></span>
            Golden note (2× points)
          </div>
          <div class="legend-item">
            <span class="swatch" style="background:#ff980044;border:1px solid #ff9800"></span>
            Rap / Freestyle note
          </div>
          <div class="legend-item">
            <span class="swatch" style="background:#ff980044;border:1px solid #ffd700"></span>
            Golden rap note (G)
          </div>
          <div class="legend-item">
            <span class="swatch" style="background:#ef535044;border:1px solid #ef5350"></span>
            Break line (pause)
          </div>
          <div class="legend-item">
            <span class="swatch dot" style="background:#ef5350"></span>
            Red dot = word continues (no space)
          </div>
          <div class="legend-item">
            <span class="swatch dot" style="background:#7ecbf7"></span>
            Blue dot · = has trailing space
          </div>
          <div class="legend-item">
            <span class="swatch" style="background:rgba(0,220,255,0.55)"></span>
            Blue pitch line (reference vocal)
          </div>
          <div class="legend-item">
            <span class="swatch" style="background:rgba(80,240,120,0.7)"></span>
            Green pitch line (recorded patch)
          </div>
          <div class="legend-item">
            <span class="outline-swatch"></span>
            Yellow outline = selected note
          </div>
          <div class="legend-item wide">
            <span class="swatch" style="background:#4fc3f744;border:2px solid #ff1744"></span>
            ⚠ Probably a mistake: overlaps a note of the same singer, has a line break inside or no text. The ⚠ button goes through them
          </div>
        </div>
      </section>

      <div class="divider"></div>

      <!-- Shortcuts -->
      <section>
        <h3>Keyboard Shortcuts</h3>
        <div class="shortcut-columns">
          {#each GROUPS as group}
            <div class="shortcut-group">
              <div class="group-label">{group.label}</div>
              {#if group.note}<div class="group-note">{group.note}</div>{/if}
              <div class="rows">
                {#each group.rows as [keys, text]}
                  <div class="keys">{#each keys as k}<kbd>{k}</kbd>{/each}</div>
                  <div class="text">{text}</div>
                {/each}
              </div>
            </div>
          {/each}
        </div>
      </section>

    </div>
  </div>
</div>

<style>
  .help-backdrop {
    position: fixed;
    inset: 0;
    z-index: 2000;
    background: rgba(0, 0, 0, 0.6);
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .help-modal {
    background: #0f1420;
    border: 1px solid #2a3040;
    border-radius: 10px;
    width: min(1080px, 95vw);
    max-height: 85vh;
    display: flex;
    flex-direction: column;
    box-shadow: 0 12px 40px rgba(0, 0, 0, 0.7);
    overflow: hidden;
  }

  .help-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 14px 18px;
    border-bottom: 1px solid #1e2433;
    flex-shrink: 0;
  }

  .help-title {
    font-size: 0.95rem;
    font-weight: 600;
    color: #90caf9;
  }

  .help-close {
    background: none;
    border: none;
    color: #546e7a;
    cursor: pointer;
    font-size: 1rem;
    padding: 2px 6px;
  }
  .help-close:hover { color: #ef9a9a; }

  .help-body {
    overflow-y: auto;
    padding: 18px 20px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  section h3 {
    font-size: 0.78rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: #4fc3f7;
    margin: 0 0 10px 0;
  }

  /* Legend */
  .legend-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
    gap: 8px 20px;
  }
  .legend-item.wide { grid-column: 1 / -1; }

  .legend-item {
    display: flex;
    align-items: center;
    gap: 7px;
    font-size: 0.78rem;
    color: #9ea8b3;
  }

  .swatch {
    display: inline-block;
    width: 28px;
    height: 12px;
    border-radius: 2px;
    flex-shrink: 0;
  }

  .swatch.dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
  }

  .outline-swatch {
    display: inline-block;
    width: 28px;
    height: 12px;
    border-radius: 3px;
    border: 1.5px solid #ffe082;
    flex-shrink: 0;
  }

  .divider {
    height: 1px;
    background: #1e2433;
  }

  /* Shortcuts: cards that fill the columns evenly */
  .shortcut-columns {
    column-width: 290px;
    column-gap: 14px;
  }

  .shortcut-group {
    break-inside: avoid;
    margin-bottom: 14px;
    background: #131927;
    border: 1px solid #1f2738;
    border-radius: 8px;
    padding: 10px 12px 11px;
  }

  .group-label {
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #4fc3f7;
    margin-bottom: 8px;
  }

  .group-note {
    font-size: 0.72rem;
    font-style: italic;
    color: #6b7a86;
    margin: -3px 0 8px;
    line-height: 1.4;
  }

  /* keys on the left, all starting at the same line; the text on the right */
  .rows {
    display: grid;
    grid-template-columns: max-content 1fr;
    gap: 5px 10px;
    align-items: baseline;
  }

  .keys {
    display: flex;
    gap: 3px;
    white-space: nowrap;
  }

  .text {
    font-size: 0.76rem;
    color: #8a98a4;
    line-height: 1.4;
  }

  kbd {
    display: inline-block;
    background: #1a1f2b;
    border: 1px solid #2a3040;
    border-radius: 3px;
    padding: 1px 5px;
    font-family: -apple-system, BlinkMacSystemFont, sans-serif;
    font-size: 0.68rem;
    color: #aab;
    line-height: 1.5;
    white-space: nowrap;
  }
</style>
