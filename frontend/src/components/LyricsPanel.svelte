<script>
  /**
   * One side of Step 2: tabs for the lyric sources (LRCLIB, vocals, cleaned vocals), the tools of the
   * selected source, its text, and "Generate UltraStar file". Each side has its own texts (`sources`, kept in
   * Step 2), so the two sides can be compared and edited independently.
   */
  import { createEventDispatcher, onMount, onDestroy, tick } from 'svelte';
  import CodeMirror from 'codemirror';
  import { findMatches, isMac, matchFrom, searchPattern } from '../lib/lyricsTools.js';

  export let side = 'left';
  export let tab = 'lrclib';
  /** [{ id, label }] — the tabs to show */
  export let tabs = [];
  /** { lrclib: {text, marks, dividers, info}, vocals: {...}, cleaned: {...} } */
  export let sources = {};
  /** source id → true while it is being produced (search / Whisper) */
  export let busy = {};
  /** LRCLIB: how many versions there are, and whether one of them fills the tab */
  export let versionsCount = 0;
  export let chosen = false;
  export let canGenerate = false;
  export let generateHint = '';
  export let disabled = false;
  /** YouTube: the video's subtitle tracks ([{ lang, auto, language, label }]) and the one in the song's language */
  export let subtitleTracks = [];
  export let bestTrack = null;
  /** Google: whether the user has saved an API key */
  export let hasGoogleKey = false;
  let chosenTrack = '';
  // Preselect the track in the song's language once the tracks are known.
  $: if (chosenTrack === '' && bestTrack && subtitleTracks.length) {
    const k = subtitleTracks.findIndex(t => t.lang === bestTrack.lang && t.auto === bestTrack.auto);
    if (k >= 0) chosenTrack = String(k);
  }

  const dispatch = createEventDispatcher();
  let textarea;
  let editor = null;
  let shownTab = null;
  let applying = false;

  $: source = sources[tab] || { text: '' };
  $: text = source.text || '';
  $: info = source.info || null;
  $: if (editor) syncEditor(tab, text);

  /** Show the selected source's text; only re-render marks when the tab changed or the text came from elsewhere. */
  function syncEditor(currentTab, currentText) {
    const tabChanged = currentTab !== shownTab;
    if (!tabChanged && editor.getValue() === currentText) return;
    applying = true;
    const cursor = editor.getCursor();
    editor.setValue(currentText);
    if (!tabChanged) { try { editor.setCursor(cursor); } catch {} }
    applyMarks(sources[currentTab]?.marks || []);
    applyDividers(sources[currentTab]?.dividers || []);
    shownTab = currentTab;
    applying = false;
  }

  function applyMarks(marks) {
    editor.getAllMarks().forEach(m => m.clear());
    const doc = editor.getDoc();
    for (const mark of marks) {
      if (!mark?.from || !mark?.to || !mark?.color) continue;
      try {
        const cm = doc.markText(mark.from, mark.to, { css: `background-color: ${mark.color};` });
        cm.__highlightColor = mark.color;
      } catch { /* range no longer in the text */ }
    }
  }

  function currentMarks() {
    return editor.getAllMarks()
      .map(m => { const pos = m.find(); return pos ? { from: pos.from, to: pos.to, color: m.__highlightColor || '#ffff0080' } : null; })
      .filter(Boolean);
  }

  function applyDividers(lines) {
    editor.eachLine(handle => {
      if (handle.__lineDividerActive) { editor.removeLineClass(handle, 'wrap', 'cm-line-divider'); handle.__lineDividerActive = false; }
    });
    for (const lineNo of lines) {
      const handle = editor.getLineHandle(lineNo);
      if (!handle) continue;
      editor.addLineClass(handle, 'wrap', 'cm-line-divider');
      handle.__lineDividerActive = true;
    }
  }

  function currentDividers() {
    const lines = [];
    editor.eachLine(handle => { if (handle.__lineDividerActive) lines.push(editor.getLineNumber(handle)); });
    return lines;
  }

  function addMark(from, to, color) {
    const mark = editor.getDoc().markText(from, to, { css: `background-color: ${color};` });
    mark.__highlightColor = color;
  }

  /** Remove the highlights between `from` and `to`; parts of a highlight outside that range stay. */
  function uncolorRange(from, to) {
    const cmp = CodeMirror.cmpPos;
    for (const mark of editor.getAllMarks()) {
      const pos = mark.find();
      if (!pos || cmp(pos.to, from) <= 0 || cmp(pos.from, to) >= 0) continue; // doesn't overlap
      const color = mark.__highlightColor || '#ffff0080';
      mark.clear();
      if (cmp(pos.from, from) < 0) addMark(pos.from, from, color);
      if (cmp(pos.to, to) > 0) addMark(to, pos.to, color);
    }
  }

  function colorSelection(color) {
    const doc = editor.getDoc();
    if (!doc.somethingSelected()) return;
    const from = doc.getCursor('from');
    const to = doc.getCursor('to');
    uncolorRange(from, to); // replace, don't stack colours
    addMark(from, to, color);
    dispatch('change', { source: tab, marks: currentMarks() });
  }

  /** Remove the colour from the selection, or the whole highlight under the cursor when nothing is selected. */
  function uncolorSelection() {
    const doc = editor.getDoc();
    if (doc.somethingSelected()) {
      uncolorRange(doc.getCursor('from'), doc.getCursor('to'));
    } else {
      const cursor = doc.getCursor();
      for (const mark of doc.findMarksAt(cursor)) mark.clear();
    }
    dispatch('change', { source: tab, marks: currentMarks() });
    editor.focus();
  }

  // ── Search (⌘F / Ctrl+F, or 🔍) ─────────────────────────
  // All matches are tinted by an overlay, the current one is the selection. No text marks: those are the user's colours.
  let searchOpen = false;
  let query = '';
  let searchInput;
  let matches = [];
  let current = -1;
  let overlay = null;

  $: matches = searchOpen ? findMatches(text, query) : [];
  $: if (current >= matches.length) current = matches.length - 1;
  $: if (editor) tintMatches(searchOpen ? query : '');

  function tintMatches(words) {
    if (overlay) editor.removeOverlay(overlay);
    overlay = null;
    const pattern = searchPattern(words);
    if (!pattern) return;
    overlay = {
      token(stream) {
        pattern.lastIndex = stream.pos;
        const match = pattern.exec(stream.string);
        if (match?.index === stream.pos) {
          stream.pos += match[0].length;
          return 'lyrics-match';
        }
        if (match) stream.pos = match.index;
        else stream.skipToEnd();
        return null;
      },
    };
    editor.addOverlay(overlay);
  }

  /** Opens the search, with the selected words in it; when it is open already, goes back to its field. */
  export async function openSearch() {
    const selected = editor.getSelection();
    if (selected.trim() && !selected.includes('\n')) query = selected;
    searchOpen = true;
    await tick();
    searchInput?.focus();
    searchInput?.select();
    search();
  }

  function closeSearch() {
    searchOpen = false;
    editor.focus();
  }

  function show(index) {
    current = index;
    if (index < 0) return;
    editor.setSelection(matches[index].from, matches[index].to, { scroll: false });
    editor.scrollIntoView(matches[index], 80);
  }

  /** While typing: the first match from where the cursor is. */
  async function search() {
    await tick();   // `matches` is up to date then
    show(matchFrom(matches, editor.getCursor('from')));
  }

  function step(direction) {
    if (!matches.length) return;
    // From the cursor, so it goes on from where the user clicked or edited meanwhile
    const next = matchFrom(matches, editor.getCursor(direction > 0 ? 'to' : 'from'));
    const before = editor.getCursor('from');
    if (direction > 0) return show(next);
    const isNext = ({ from }) => CodeMirror.cmpPos(from, before) >= 0;
    show((isNext(matches[next]) ? next - 1 + matches.length : matches.length - 1) % matches.length);
  }

  function searchKey(e) {
    if (e.key === 'Enter') { e.preventDefault(); step(e.shiftKey ? -1 : 1); }
    else if (e.key === 'Escape') { e.preventDefault(); closeSearch(); }
  }

  onMount(() => {
    editor = CodeMirror.fromTextArea(textarea, { lineNumbers: true, lineWrapping: true, mode: null });
    editor.on('change', (cm) => {
      if (applying) return;
      dispatch('change', { source: tab, text: cm.getValue(), marks: currentMarks(), dividers: currentDividers() });
    });
    editor.on('gutterClick', (cm, lineNo) => {
      const handle = cm.getLineHandle(lineNo);
      if (!handle) return;
      if (handle.__lineDividerActive) { cm.removeLineClass(handle, 'wrap', 'cm-line-divider'); handle.__lineDividerActive = false; }
      else { cm.addLineClass(handle, 'wrap', 'cm-line-divider'); handle.__lineDividerActive = true; }
      dispatch('change', { source: tab, dividers: currentDividers() });
    });
    syncEditor(tab, text);
  });

  onDestroy(() => { if (editor) { editor.toTextArea(); editor = null; } });

  function selectTab(id) {
    if (id === tab) return;
    tab = id;
    dispatch('tab', { side, tab: id });
  }
</script>

<div class="lyrics-panel lyrics-column" class:searching={searchOpen} data-side={side} on:focusin={() => dispatch('active')}>
  <div class="panel-tabs" role="tablist" aria-label="Lyrics source ({side})">
    {#each tabs as t (t.id)}
      <button role="tab" class="panel-tab" class:active={t.id === tab} aria-selected={t.id === tab}
              on:click={() => selectTab(t.id)}>
        {t.label}{#if busy[t.id]} <span class="spinner small" aria-label="working"></span>{/if}
      </button>
    {/each}
  </div>

  <div class="panel-tools">
    {#if tab === 'lrclib'}
      <span class="tool-info">
        {#if busy.lrclib}<span class="spinner" aria-hidden="true"></span> Searching LRCLIB…
        {:else if info?.message}{info.message}
        {:else}Lyrics published online (lrclib.net): search to load a version into this side.{/if}
      </span>
      <button class="link-btn" on:click={() => dispatch('versions')} disabled={disabled || busy.lrclib}>
        {chosen && versionsCount > 1 ? `Choose another version (${versionsCount - 1})` : 'Search LRCLIB…'}
      </button>
    {:else if tab === 'youtube'}
      <div class="tool-row">
        <span class="tool-info">
          {#if busy.youtube}<span class="spinner" aria-hidden="true"></span> Getting the subtitles…
          {:else if info?.message}{info.message}
          {:else}The YouTube video's subtitles, if it has any (written by the uploader, else automatic captions).{/if}
        </span>
        {#if subtitleTracks.length > 1}
          <select class="track-select" bind:value={chosenTrack} disabled={disabled || busy.youtube} aria-label="Subtitle language">
            {#if !bestTrack}<option value="">Best track</option>{/if}
            {#each subtitleTracks as t, k}<option value={String(k)}>{t.label}</option>{/each}
          </select>
        {/if}
        <button class="btn btn-transcribe small" disabled={disabled || busy.youtube}
                on:click={() => dispatch('subtitles', { track: chosenTrack === '' ? null : subtitleTracks[Number(chosenTrack)] })}>
          📺 {text.trim() ? 'Load again' : 'Load subtitles'}
        </button>
      </div>
    {:else if tab === 'google'}
      <div class="tool-row">
        <span class="tool-info">
          {#if busy.google}<span class="spinner" aria-hidden="true"></span> Google is listening to the vocals…
          {:else if info?.message}{info.message}
          {:else}Google writes down what it hears, also in accents Whisper doesn't know. Sends the vocals to Google.{/if}
        </span>
        {#if hasGoogleKey}
          <button class="link-btn key-btn" on:click={() => dispatch('googlekey')} disabled={disabled || busy.google}>Google key…</button>
          <button class="btn btn-transcribe small" on:click={() => dispatch('google')} disabled={disabled || busy.google}>
            🎙️ {text.trim() ? 'Ask Google again' : 'Ask Google'}
          </button>
        {:else}
          <button class="btn btn-transcribe small" on:click={() => dispatch('googlekey')} {disabled}>🔑 Set up…</button>
        {/if}
      </div>
    {:else}
      <div class="tool-row">
        <span class="tool-info">
          {#if info?.message}{info.message}
          {:else if tab === 'cleaned'}Whisper listens to the cleaned vocals (your Step 4 cleanup).
          {:else}Whisper listens to the vocals and writes down what it hears.{/if}
        </span>
        <button class="btn btn-transcribe small" on:click={() => dispatch('transcribe', { source: tab })}
                disabled={disabled || busy[tab]}>
          🎙️ {text.trim() ? 'Listen again' : 'Extract lyrics'}
        </button>
      </div>
    {/if}
  </div>

  <textarea bind:this={textarea} rows="15" aria-label="Lyrics ({side}, {tab})"></textarea>

  {#if searchOpen}
    <div class="search-bar" role="search">
      <input type="text" bind:this={searchInput} bind:value={query} on:input={search} on:keydown={searchKey}
             placeholder="Search in this text" aria-label="Search in the {side} text" autocomplete="off" spellcheck="false" />
      <span class="search-count" aria-live="polite">
        {#if query.trim()}{matches.length ? `${current + 1} / ${matches.length}` : 'Not found'}{/if}
      </span>
      <button on:click={() => step(-1)} disabled={!matches.length} title="Previous (Shift+Enter)" aria-label="Previous">↑</button>
      <button on:click={() => step(1)} disabled={!matches.length} title="Next (Enter)" aria-label="Next">↓</button>
      <button on:click={closeSearch} title="Close (Esc)" aria-label="Close the search">✕</button>
    </div>
  {/if}

  <div class="color-controls">
    <button class="color-btn" on:click={openSearch} title="Search in this text ({isMac ? '⌘F' : 'Ctrl+F'})" aria-label="Search">🔍</button>
    <button class="color-btn yellow" on:click={() => colorSelection('#ffff0080')} title="Highlight in yellow">🟨</button>
    <button class="color-btn red" on:click={() => colorSelection('#ff000080')} title="Highlight in red">🟥</button>
    <button class="color-btn green" on:click={() => colorSelection('#00ff0080')} title="Highlight in green">🟩</button>
    <button class="color-btn blue" on:click={() => colorSelection('#0000ff80')} title="Highlight in blue">🟦</button>
    <button class="color-btn eraser" on:click={uncolorSelection}
            title="Remove the colour from the selected text (or from the highlight at the cursor)">🧽 Remove colour</button>
  </div>

  <button class="btn btn-primary btn-generate panel-generate" on:click={() => dispatch('generate', { side, source: tab })}
          disabled={disabled || !canGenerate || !text.trim()} title={generateHint}>
    🚀 Generate UltraStar file
  </button>
  {#if generateHint && !disabled}<p class="generate-hint">{generateHint}</p>{/if}
</div>

<style>
  .lyrics-panel { display: flex; flex-direction: column; gap: 0.5rem; min-width: 0; }
  .panel-tabs { display: flex; gap: 0.25rem; border-bottom: 1px solid #333; }
  .panel-tab {
    background: transparent; color: #999; border: none; border-bottom: 2px solid transparent;
    padding: 0.45rem 0.75rem; cursor: pointer; font-size: 0.9rem;
  }
  .panel-tab:hover { color: #ddd; }
  .spinner {
    display: inline-block; width: 0.85em; height: 0.85em; vertical-align: -0.1em;
    border: 2px solid rgba(79, 195, 247, 0.3); border-top-color: #4fc3f7; border-radius: 50%;
    animation: spin 0.8s linear infinite;
  }
  .spinner.small { width: 0.7em; height: 0.7em; border-width: 1.5px; }
  @keyframes spin { to { transform: rotate(360deg); } }
  .panel-tab.active { color: #4fc3f7; border-bottom-color: #4fc3f7; font-weight: 600; }
  /* Same height on every tab, so both text fields start at the same line and can be compared. */
  .track-select { background: #11111d; color: #e0e0e0; border: 1px solid #444; border-radius: 6px; padding: 0.2rem 0.3rem;
    font-size: 0.78rem; max-width: 12rem; }
  .panel-tools { display: flex; flex-direction: column; justify-content: center; gap: 0.25rem; height: 4.2rem; overflow: hidden; }
  .tool-info { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  .tool-row { display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; }
  .tool-info { color: #999; font-size: 0.82rem; }
  .link-btn:disabled { opacity: 0.5; cursor: not-allowed; }
  .link-btn {
    align-self: flex-start; background: none; border: none; color: #4fc3f7; cursor: pointer;
    padding: 0; font-size: 0.82rem; text-decoration: underline;
  }
  .key-btn { align-self: center; white-space: nowrap; }
  .panel-generate { width: 100%; }
  .generate-hint { color: #888; font-size: 0.78rem; margin: 0; }

  /* Same look as the rest of Step 2 (its styles are scoped to it) */
  .btn {
    display: inline-block; padding: 0.75rem 1.5rem; border: none; border-radius: 8px;
    font-size: 0.9rem; cursor: pointer; transition: all 0.2s;
  }
  .btn.small { font-size: 0.8rem; padding: 0.5rem 1rem; }
  .btn-primary { background: #1976d2; color: white; }
  .btn-primary:hover:not(:disabled) { background: #1565c0; }
  .btn-transcribe { background: #6a1b9a; color: white; white-space: nowrap; }
  .btn-transcribe:hover:not(:disabled) { background: #8e24aa; }
  .btn-generate { padding: 0.9rem 2rem; font-size: 1rem; }
  .btn:disabled { opacity: 0.5; cursor: not-allowed; }
  .search-bar { display: flex; align-items: center; gap: 0.35rem; }
  .search-bar input {
    flex: 1; min-width: 0; background: #11111d; color: #e0e0e0; border: 1px solid #444; border-radius: 6px;
    padding: 0.4rem 0.6rem; font-size: 0.85rem;
  }
  .search-bar input:focus { outline: none; border-color: #4a90e2; }
  .search-bar button {
    background: #1a1a1a; color: #e0e0e0; border: 1px solid #444; border-radius: 4px; padding: 0.35rem 0.6rem; cursor: pointer;
  }
  .search-bar button:hover:not(:disabled) { background: #252525; border-color: #666; }
  .search-bar button:disabled { opacity: 0.4; cursor: not-allowed; }
  .search-count { color: #999; font-size: 0.8rem; min-width: 4.2rem; text-align: center; white-space: nowrap; }
  .color-controls { display: flex; gap: 0.5rem; flex-wrap: wrap; }
  .color-btn {
    padding: 0.5rem 0.75rem; border: 1px solid #444; border-radius: 4px; background: #1a1a1a;
    color: #e0e0e0; cursor: pointer; font-size: 1rem; transition: all 0.2s ease; user-select: none;
  }
  .color-btn:hover { border-color: #666; background: #252525; }
  .color-btn:active { transform: scale(0.95); }
  .color-btn.eraser { margin-left: auto; font-size: 0.85rem; }
</style>
