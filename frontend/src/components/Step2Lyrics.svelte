<script>
  /**
   * Step 2: the song's artist, title and language, and its lyrics from several sources (YouTube,
   * LRCLIB, Whisper on the vocals or the cleaned vocals, Google) shown as tabs on two sides for comparing.
   * Either side generates the UltraStar file from the text it shows; the text is hyphenated on the way
   * (words the user split stay as they are). See docs/plans/step2-lyrics-tabs.md.
   */
  import { onMount, onDestroy } from 'svelte';
  import { registerPendingSave } from '../lib/pendingSaves.js';
  import 'codemirror/lib/codemirror.css';
  import LyricsPanel from './LyricsPanel.svelte';
  import LyricsVersionsModal from './LyricsVersionsModal.svelte';
  import GoogleKeyModal from './GoogleKeyModal.svelte';
  import { sessionId, lyricsData, uploadData, currentStep, isProcessing, processingStatus, errorMessage, generationModalOpen, generationUseCleaned, generationResult } from '../stores/appStore.js';
  import { showConfirm } from '../stores/dialogStore.js';
  import { isDuet } from '../lib/ultrastar.js';
  import { isMac, lyricsShortcut } from '../lib/lyricsTools.js';
  import { SUPPORTED_LANGUAGES } from '../lib/languages';
  import { getGoogleKeyStatus, getGoogleLyrics, getYouTubeSubtitles, submitLyrics, searchLyricsOnline, getLyricsSources, saveLyricsSources, getTestLyrics, hyphenateLyrics, transcribeAudio, cancelTranscribe, getAudioUrl, updateMetadata, getEditorData, generateEmptyUltrastar } from '../services/api.js';

  // ── Song ────────────────────────────────────────────────
  let artist = $lyricsData.artist || '';
  let title = $lyricsData.title || '';
  let language = $lyricsData.language || '';
  let language2 = $lyricsData.language2 || '';   // optional second sung language

  async function syncMetadata() {
    if (!$sessionId || !artist.trim() || !title.trim()) return;
    lyricsData.update(s => ({ ...s, artist: artist.trim(), title: title.trim() }));
    try {
      await updateMetadata($sessionId, artist.trim(), title.trim(), language || undefined, language2);
    } catch { /* not critical */ }
  }

  // Keep the store in step with the fields (the lyrics text there is the last generated one).
  $: if (language2 && language2 === language) language2 = '';
  $: lyricsData.update(s => ({ ...s, artist, title, language, language2 }));

  // ── Lyric sources ───────────────────────────────────────
  // Each side has its own texts per source, so the two sides are compared and edited independently; nothing is
  // filled in on its own: the user loads LRCLIB or Whisper into a side.
  const EMPTY = () => ({ text: '', marks: [], dividers: [], info: null });
  const SIDE = () => ({ lrclib: EMPTY(), youtube: EMPTY(), vocals: EMPTY(), cleaned: EMPTY(), google: EMPTY() });
  let sides = { left: SIDE(), right: SIDE() };
  let tabs = { left: 'lrclib', right: 'vocals' };
  let sourcesLoadedFor = null;
  let sourcesReady = false;
  const IDLE = () => ({ lrclib: false, youtube: false, vocals: false, cleaned: false, google: false });
  let hasYoutube = false;              // imported from a YouTube link: its subtitles are a source
  let subtitleTracks = [];             // [{ lang, auto, language, label }] of the video
  let bestTrack = null;                // the one in the song's language (preselected)
  let busy = { left: IDLE(), right: IDLE() };
  let saveTimer = null;
  // This step's song: going home clears $sessionId before this step closes, and the last save on closing needs it
  let songId = null;
  $: songId = $sessionId || songId;
  let unregisterPendingSave = null;

  $: if ($sessionId && sourcesLoadedFor !== $sessionId) loadSources($sessionId);

  async function loadSources(id) {
    sourcesLoadedFor = id;
    sourcesReady = false;
    try {
      const stored = await getLyricsSources(id);
      const loaded = { left: SIDE(), right: SIDE() };
      for (const side of ['left', 'right']) {
        for (const key of Object.keys(loaded[side])) loaded[side][key] = { ...loaded[side][key], ...(stored.sides?.[side]?.[key] || {}) };
      }
      const nothing = ['left', 'right'].every(side => Object.values(loaded[side]).every(s => !s.text));
      if (nothing) {
        // Sessions from before the tabs: the left field was "Generated Lyrics", the right one (browser only) "Original".
        for (const side of ['left', 'right']) loaded[side].vocals.text = $lyricsData.text || '';
        try {
          const old = JSON.parse(localStorage.getItem(`comparison_lyrics_${id}`) || 'null');
          if (old?.text) for (const side of ['left', 'right']) loaded[side].lrclib = { ...loaded[side].lrclib, text: old.text, marks: old.marks || [] };
        } catch { /* nothing usable */ }
      }
      sides = loaded;
      tabs = { left: stored.tabs?.left || 'lrclib', right: stored.tabs?.right || 'vocals' };
      hasYoutube = !!stored.has_youtube;
      subtitleTracks = [];
      bestTrack = null;
      if (hasYoutube) listSubtitleTracks(id);
      if (!artist && stored.artist) artist = stored.artist;
      if (!title && stored.title) title = stored.title;
      if (!language && stored.language) language = stored.language;
      if (!language2 && stored.language2) language2 = stored.language2;
    } catch (err) {
      console.warn('[Step2] Could not load lyric sources:', err);
    }
    sourcesReady = true;
  }

  function scheduleSave() {
    if (!$sessionId) return;
    clearTimeout(saveTimer);
    saveTimer = setTimeout(flushSave, 600);
  }

  function flushSave() {
    clearTimeout(saveTimer);
    saveTimer = null;
    if (!songId || !sourcesReady) return Promise.resolve();
    return saveLyricsSources(songId, { sides, tabs }).catch(err => console.warn('[Step2] Could not save lyrics:', err));
  }

  /** On closing the window: the lyrics typed in the last moment (the save waits 0.6 s after typing). */
  function flushPending() {
    return saveTimer ? flushSave() : undefined;
  }

  /** Change one source of one side (the other side keeps its own text). */
  function updateSource(side, id, patch) {
    sides = { ...sides, [side]: { ...sides[side], [id]: { ...sides[side][id], ...patch } } };
    scheduleSave();
  }

  function setBusy(side, id, value) {
    busy = { ...busy, [side]: { ...busy[side], [id]: value } };
  }

  function handlePanelChange(side, event) {
    const { source, ...patch } = event.detail;
    updateSource(side, source, patch);
  }

  function handleTab(event) {
    tabs = { ...tabs, [event.detail.side]: event.detail.tab };
    scheduleSave();
  }

  // ── Cleanup (Step 4) ────────────────────────────────────
  let cleanupSegments = [];
  let cleanedAudioAvailable = false;
  let hasOriginalDemucs = false; // legacy sessions
  let hasEditedVocal = false;

  async function loadCleanupSegments() {
    if (!$sessionId || !$generationResult) return; // no chart yet, so no cleanup either
    try {
      const editorData = await getEditorData($sessionId);
      cleanupSegments = editorData.cleanup_segments || [];
      cleanedAudioAvailable = editorData.cleaned_audio_available || false;
      hasOriginalDemucs = editorData.has_original_demucs || false;
      hasEditedVocal = editorData.has_edited_vocal || false;
    } catch (e) {
      console.error('[Step2] Failed to load cleanup segments:', e);
      cleanupSegments = [];
    }
  }

  $: hasVocals = $uploadData.hasVocals;
  $: hasCleaned = !!$sessionId && (hasEditedVocal || (cleanupSegments.length > 0 && cleanedAudioAvailable));
  $: vocalsUrl = $sessionId && hasVocals ? getAudioUrl($sessionId, hasOriginalDemucs && !hasEditedVocal ? 'demucs' : 'vocals') : '';
  $: cleanedUrl = hasCleaned ? getAudioUrl($sessionId, hasEditedVocal ? 'edited' : 'cleaned') : '';
  $: mixUrl = $sessionId && $uploadData.hasOriginal ? getAudioUrl($sessionId, 'original') : '';
  // From YouTube: its subtitles come first (loaded with the audio when the uploader wrote some).
  $: tabList = [
    ...(hasYoutube ? [{ id: 'youtube', label: 'YouTube' }] : []),
    { id: 'lrclib', label: 'LRCLIB' },
    { id: 'vocals', label: 'Vocals' },
    ...(hasCleaned ? [{ id: 'cleaned', label: 'Cleaned vocals' }] : []),
    ...(GOOGLE_TAB ? [{ id: 'google', label: 'Google' }] : []),
  ];
  // A side left on "Cleaned vocals" when there is no cleanup (any more) shows the vocals.
  // A side left on "YouTube" for a song that isn't from YouTube shows LRCLIB.
  $: if (sourcesReady && !hasYoutube && (tabs.left === 'youtube' || tabs.right === 'youtube')) {
    tabs = { left: tabs.left === 'youtube' ? 'lrclib' : tabs.left, right: tabs.right === 'youtube' ? 'lrclib' : tabs.right };
  }
  $: if (!GOOGLE_TAB && (tabs.left === 'google' || tabs.right === 'google')) {
    tabs = { left: tabs.left === 'google' ? 'vocals' : tabs.left, right: tabs.right === 'google' ? 'vocals' : tabs.right };
  }
  $: if (!hasCleaned && (tabs.left === 'cleaned' || tabs.right === 'cleaned')) {
    tabs = { left: tabs.left === 'cleaned' ? 'vocals' : tabs.left, right: tabs.right === 'cleaned' ? 'vocals' : tabs.right };
  }

  $: if ($currentStep === 2 && $sessionId) {
    checkTestSession();
    loadCleanupSegments();
  }

  // ── LRCLIB ──────────────────────────────────────────────
  let lyricsCandidates = [];
  let chosenCandidateId = { left: null, right: null };
  let songDuration = null;
  let searching = false;

  async function searchLrclib(queryArtist, queryTitle) {
    searching = true;
    setBusy(versionsSide, 'lrclib', true);
    try {
      const found = await searchLyricsOnline($sessionId, queryArtist, queryTitle);
      lyricsCandidates = found.candidates || [];
      songDuration = found.song_duration || null;
      return found;
    } finally {
      searching = false;
      setBusy(versionsSide, 'lrclib', false);
    }
  }

  // The first time Step 2 opens a song: LRCLIB is searched once with its names, and a clear match fills the
  // left side's LRCLIB text (only that; the right side and the tabs stay as they are).
  function autoSearchedKey(id) { return `lrclib_auto_searched_${id}`; }
  function alreadyAutoSearched(id) {
    try { return localStorage.getItem(autoSearchedKey(id)) === '1'; } catch { return false; }
  }
  $: if (sourcesReady && $sessionId && artist.trim() && title.trim() && !sides.left.lrclib.text.trim()
         && !alreadyAutoSearched($sessionId)) {
    autoSearchLeft($sessionId);
  }

  async function autoSearchLeft(id) {
    try { localStorage.setItem(autoSearchedKey(id), '1'); } catch { /* per-browser convenience only */ }
    const query = `"${artist.trim()} – ${title.trim()}"`;
    versionsSide = 'left';
    try {
      const found = await searchLrclib(artist.trim(), title.trim());
      if (id !== $sessionId) return;
      if (found.found) {
        useLyricsCandidate('left', found);
      } else {
        updateSource('left', 'lrclib', { info: { message: lyricsCandidates.length
          ? `No exact match for ${query}. Search LRCLIB to choose a version.`
          : `No lyrics on LRCLIB for ${query}. Search with another title, or paste the lyrics.` } });
      }
    } catch (err) {
      updateSource('left', 'lrclib', { info: { message: err.message.replace(/^API error \d+: /, '') } });
    }
  }

  // The LRCLIB window, opened from one side: search and choose a version for that side.
  let versionsOpen = false;
  let versionsMessage = '';
  let versionsSide = 'left';

  function openVersions(side) {
    versionsSide = side;
    versionsMessage = '';
    versionsOpen = true;
    // The first time: search right away with the song's names (the user asked for it by opening the window).
    if (!lyricsCandidates.length && artist.trim() && title.trim()) {
      handleVersionsSearch({ detail: { artist: artist.trim(), title: title.trim() } });
    }
  }

  async function handleVersionsSearch(event) {
    versionsMessage = '';
    try {
      const found = await searchLrclib(event.detail.artist, event.detail.title);
      if (!lyricsCandidates.length) versionsMessage = '';
      else if (!found.found) versionsMessage = 'No exact match — these are the closest:';
    } catch (err) {
      versionsMessage = err.message.replace(/^API error \d+: /, '');
    }
  }

  function handleVersionChosen(event) {
    useLyricsCandidate(versionsSide, event.detail);
    versionsOpen = false;
  }

  function formatDuration(seconds) {
    if (!seconds) return '';
    const s = Math.round(seconds);
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  }

  function useLyricsCandidate(side, entry) {
    chosenCandidateId = { ...chosenCandidateId, [side]: entry.id };
    const length = entry.duration ? ` · ${formatDuration(entry.duration)}` : '';
    updateSource(side, 'lrclib', {
      text: entry.text, marks: [], dividers: [],
      info: { message: `✓ ${entry.lines} lines: ${entry.artist} – ${entry.track}${length}${entry.synced ? ' · synced' : ''}. Repeated choruses must be written out.` },
    });
  }

  // ── YouTube subtitles ───────────────────────────────────
  /** The video's subtitle tracks for the tab's choice (nothing downloaded). */
  async function listSubtitleTracks(id) {
    try {
      const found = await getYouTubeSubtitles(id, '', false, true);
      if (id !== $sessionId) return;
      subtitleTracks = found.tracks || [];
      bestTrack = found.track || null;
    } catch { /* offline: the button still asks for the best track */ }
  }

  /** Load the video's subtitles (`track`, else the best one) into one side's YouTube tab. */
  async function handleSubtitles(side, event) {
    const track = event.detail?.track || null;
    if (sides[side].youtube.text.trim() && !(await showConfirm(
      'Load the subtitles again and replace this text?', { title: 'YouTube subtitles', confirmLabel: 'Replace' },
    ))) return;
    setBusy(side, 'youtube', true);
    try {
      const found = await getYouTubeSubtitles($sessionId, track?.lang || '', !!track?.auto);
      subtitleTracks = found.tracks || [];
      if (!bestTrack) bestTrack = found.track || null;
      if (!found.text) {
        updateSource(side, 'youtube', { info: { message: found.message || 'These subtitles are empty.' } });
        return;
      }
      const lines = found.text.split('\n').length;
      const auto = found.track?.auto ? ' — speech recognition, check it carefully' : '';
      const warning = found.warning ? ` ⚠️ ${found.warning}` : '';
      updateSource(side, 'youtube', {
        text: found.text, marks: [], dividers: [],
        info: { message: `✓ ${lines} lines from the video's subtitles: ${found.track.label}${auto}.${warning} Repeated choruses must be written out.` },
      });
    } catch (err) {
      updateSource(side, 'youtube', { info: { message: err.message.replace(/^API error \d+: /, '') } });
    } finally {
      setBusy(side, 'youtube', false);
    }
  }

  // ── Google ──────────────────────────────────────────────
  // The only lyrics source that sends the vocals away: only with the user's own key, and only on a click.
  // Only in the dev version: Google's terms don't clearly allow it in an app for everyone (18+, no consumer use).
  const GOOGLE_TAB = import.meta.env.DEV;
  let hasGoogleKey = false;
  let googleKeyOpen = false;

  async function checkGoogleKey() {
    try { hasGoogleKey = (await getGoogleKeyStatus()).has_key; } catch { /* the tab offers the setup */ }
  }

  async function handleGoogle(side) {
    const id = $sessionId;
    if (!hasVocals) { errorMessage.set('No vocals yet: extract or upload them in Step 1.'); return; }
    if (sides[side].google.text.trim() && !(await showConfirm(
      'Ask Google again and replace this text?', { title: 'Lyrics with Google', confirmLabel: 'Replace' },
    ))) return;
    setBusy(side, 'google', true);
    try {
      const found = await getGoogleLyrics(id, hasCleaned);
      if (id !== $sessionId) return;
      updateSource(side, 'google', {
        text: found.text, marks: [], dividers: [],
        info: { message: `Google: ${found.words} words, ${found.lines} lines — check and correct below` },
      });
    } catch (err) {
      if (id === $sessionId) updateSource(side, 'google', { info: { message: err.message.replace(/^API error \d+: /, '') } });
    } finally {
      setBusy(side, 'google', false);
    }
  }

  // ── Whisper ─────────────────────────────────────────────
  let isTranscribing = false;
  let transcribeStatus = '';
  let transcribePhase = '';  // 'loading' | 'transcribing' | 'done' | 'error'
  let transcribeElapsed = 0;
  let transcribeModalOpen = false;
  let whisperFallbackWarning = false;
  let transcribeAbortController = null;
  let transcribeTicker = null;
  const transcribeModelPreset = 'balanced';

  function startTranscribeTicker() {
    transcribeElapsed = 0;
    transcribeTicker = setInterval(() => { transcribeElapsed += 1; }, 1000);
  }
  function stopTranscribeTicker() {
    if (transcribeTicker) { clearInterval(transcribeTicker); transcribeTicker = null; }
  }

  async function handleTranscribe(side, event) {
    const source = event.detail.source;
    const cleaned = source === 'cleaned';
    if (!$sessionId) { errorMessage.set('No session. Upload audio first.'); return; }
    if (!cleaned && !hasVocals) { errorMessage.set('No vocals yet: extract or upload them in Step 1.'); return; }
    if (sides[side][source].text.trim() && !(await showConfirm(
      'Listen again and replace this text?', { title: 'Extract lyrics', confirmLabel: 'Replace' },
    ))) return;
    errorMessage.set('');
    isTranscribing = true;
    setBusy(side, source, true);
    transcribePhase = 'transcribing';
    transcribeStatus = cleaned ? 'Transcribing cleaned vocals with Whisper…' : 'Transcribing vocals with Whisper…';
    transcribeModalOpen = true;
    transcribeAbortController = new AbortController();
    startTranscribeTicker();
    try {
      const result = await transcribeAudio($sessionId, language, transcribeAbortController.signal, cleaned, transcribeModelPreset);
      stopTranscribeTicker();
      updateSource(side, source, {
        text: result.text, marks: [], dividers: [],
        info: { message: `Whisper (${result.model}): ${result.words} words, ${result.lines} lines — check and correct below` },
      });
      transcribePhase = 'done';
      transcribeStatus = `${result.lines} lines, ${result.words} words (${result.language_name}, ${result.model})`;
      if (result.model && !result.model.startsWith('whisperx-')) whisperFallbackWarning = true;
      setTimeout(() => { transcribeModalOpen = false; }, 1800);
    } catch (err) {
      stopTranscribeTicker();
      if (err.name === 'AbortError') return; // cancelled
      transcribePhase = 'error';
      transcribeStatus = err.message;
      errorMessage.set(err.message);
    } finally {
      isTranscribing = false;
      setBusy(side, source, false);
    }
  }

  function cancelTranscription() {
    stopTranscribeTicker();
    isTranscribing = false;
    transcribeModalOpen = false;
    transcribePhase = '';
    if (transcribeAbortController) transcribeAbortController.abort();
    cancelTranscribe($sessionId);
  }

  // ── Generate ────────────────────────────────────────────
  $: missing = [!artist.trim() && 'artist', !title.trim() && 'title', !language && 'language', !hasVocals && 'vocals (Step 1)']
    .filter(Boolean);
  $: canGenerate = !!$sessionId && missing.length === 0;
  $: generateHint = missing.length ? `Needs ${missing.join(', ')}` : '';

  /** The audio the timing is made from follows the tab: Vocals → vocals, Cleaned vocals → cleaned vocals,
   * LRCLIB (no audio of its own) → the cleaned vocals when there is a cleanup, else the vocals. */
  function timesWithCleanedVocals(source) {
    return hasCleaned && source !== 'vocals';
  }

  async function handleGenerate(event) {
    const text = sides[event.detail.side]?.[event.detail.source]?.text || '';
    if (!text.trim() || !canGenerate) return;
    if ($generationResult) {
      // A duet's singer assignment is lost too: the new chart is a solo chart
      const saved = await getEditorData($sessionId).catch(() => null);
      const duetChart = isDuet(saved?.ultrastar_content || $generationResult.ultrastar_content || '');
      const message = duetChart
        ? 'This replaces the UltraStar file you already have, including your changes in the editor.\n\n'
          + 'This song is a duet: the new file is a solo chart. Which notes belong to which singer is lost, and '
          + 'you have to set up the duet again in the editor.'
        : 'This replaces the UltraStar file you already have, including your changes in the editor.';
      if (!(await showConfirm(message, { title: 'Generate again?', confirmLabel: 'Generate', danger: true }))) return;
    }
    errorMessage.set('');
    isProcessing.set(true);
    processingStatus.set('Preparing lyrics…');
    try {
      // Hyphenated on the way, invisibly; words the user split stay as they are.
      // With a second language, each line is split with the rules of the language it is in.
      const hyphenated = (await hyphenateLyrics(text, language, language2)).hyphenated;
      const result = await submitLyrics($sessionId, hyphenated, artist, title, language);
      lyricsData.set({
        text: hyphenated, artist, title, language,
        syllableCount: result.syllable_count, lineCount: result.line_count, preview: result.preview,
      });
      processingStatus.set(`✅ ${result.syllable_count} syllables across ${result.line_count} lines`);
      generationUseCleaned.set(timesWithCleanedVocals(event.detail.source));
      generationModalOpen.set(true);
    } catch (err) {
      errorMessage.set(err.message);
    } finally {
      isProcessing.set(false);
    }
  }

  let emptyGenerating = false;

  async function handleGenerateEmpty() {
    if (!$sessionId) { errorMessage.set('No session. Please upload audio first.'); return; }
    if (!artist.trim() || !title.trim()) { errorMessage.set('Please enter Artist and Title before generating.'); return; }
    if ($generationResult && !(await showConfirm(
      'This replaces the UltraStar file you already have, including your changes in the editor.',
      { title: 'Create an empty file?', confirmLabel: 'Create', danger: true },
    ))) return;
    isProcessing.set(true);
    emptyGenerating = true;
    processingStatus.set('Creating empty Ultrastar file…');
    try {
      const result = await generateEmptyUltrastar($sessionId);
      generationResult.set(result);
      currentStep.set(4);
    } catch (err) {
      errorMessage.set(err.message);
    } finally {
      isProcessing.set(false);
      emptyGenerating = false;
    }
  }

  // ── Test session ────────────────────────────────────────
  async function checkTestSession() {
    if ($sessionId && $sessionId.startsWith('test-') && !sides.left.vocals.text.trim()) {
      try {
        const result = await getTestLyrics();
        updateSource('left', 'vocals', { text: result.lyrics });
        artist = artist || 'U2';
        title = title || 'Beautiful Day';
      } catch { /* test lyrics not available */ }
    }
  }

  // ── Keys: the players and the search, also while typing in a text field ──
  const players = {};   // 'mix' | 'vocals' | 'cleaned' → <audio>
  const panels = {};    // side → LyricsPanel
  let activeSide = 'left';   // the side used last: ⌘F searches there
  const altKey = isMac ? '⌥' : 'Alt+';
  const cleanedKey = isMac ? '⇧⌥V' : 'Shift+Alt+V';

  /** Only one player at a time, however it was started. */
  function pauseOthers(kind) {
    for (const [other, player] of Object.entries(players)) if (other !== kind) player?.pause();
  }

  /** A player clicked with the mouse keeps the keyboard: the browser's controls take every key, so ⌥F and ⌥V wouldn't
   * arrive. Once the player did something (play, pause, a jump, the volume) the focus goes back to the page; the player
   * plays on. Its clicks don't reach the page, so this is the moment to do it. */
  function releaseFocus(e) {
    const player = e.currentTarget;
    setTimeout(() => { if (document.activeElement === player) player.blur(); });
  }

  function handleShortcut(e) {
    const action = lyricsShortcut(e);
    if (!action) return;
    if (action === 'find') {
      if (versionsOpen || googleKeyOpen || transcribeModalOpen || whisperFallbackWarning || $generationModalOpen) return;
      e.preventDefault();
      e.stopPropagation();
      panels[activeSide]?.openSearch();
      return;
    }
    e.preventDefault();   // no "ƒ" or "√" in the text
    e.stopPropagation();
    const player = players[action];
    if (!player || e.repeat) return;
    if (player.paused) player.play().catch(() => { /* paused again before it started, or no file */ });
    else player.pause();
  }

  // ── Text field look (CodeMirror is styled globally: it lives in LyricsPanel) ──
  let zebraStyleEl = null;
  onMount(() => {
    unregisterPendingSave = registerPendingSave(flushPending);
    if (GOOGLE_TAB) checkGoogleKey();
    if (zebraStyleEl) return;
    zebraStyleEl = document.createElement('style');
    zebraStyleEl.setAttribute('data-step2-cm-zebra', 'true');
    zebraStyleEl.textContent = `
      .lyrics-column .CodeMirror {
        border: 1px solid #444; border-radius: 6px; height: 360px;
        font-family: 'Courier New', monospace; font-size: 0.95rem; line-height: 1.5;
        background: #0d0d0d; color: #e0e0e0;
      }
      .lyrics-column .CodeMirror-focused { border-color: #4a90e2; box-shadow: 0 0 8px rgba(74, 144, 226, 0.3); }
      .lyrics-column .CodeMirror-gutters { background: #161616; border-right: 1px solid #333; }
      .lyrics-column .CodeMirror-linenumber { color: #777; }
      .lyrics-column .CodeMirror-cursor { border-left: 1px solid #ddd; }
      .lyrics-column .CodeMirror-selected { background: rgba(79, 140, 255, 0.35); }
      .lyrics-column .CodeMirror-focused .CodeMirror-selected { background: rgba(79, 140, 255, 0.45); }
      .lyrics-column .CodeMirror-focused .CodeMirror-selectedtext,
      .lyrics-column .CodeMirror-selectedtext { color: #ffffff; }
      .lyrics-column .cm-lyrics-match { background: rgba(255, 213, 79, 0.3); border-radius: 2px; }
      .lyrics-column.searching .CodeMirror-selected,
      .lyrics-column.searching .CodeMirror-focused .CodeMirror-selected { background: rgba(255, 145, 0, 0.85); }
      .lyrics-column .CodeMirror-code > div:nth-child(even) .CodeMirror-line,
      .lyrics-column .CodeMirror-code > div:nth-child(even) .CodeMirror-gutter-wrapper { background: rgba(255, 255, 255, 0.08); }
      .lyrics-column .CodeMirror-code > div.cm-line-divider .CodeMirror-line,
      .lyrics-column .CodeMirror-code > div.cm-line-divider .CodeMirror-gutter-wrapper,
      .lyrics-column .CodeMirror-code > div.cm-line-divider .CodeMirror-gutter-elt {
        border-bottom: 2px solid rgba(255, 255, 255, 0.55); box-sizing: border-box;
      }
    `;
    document.head.appendChild(zebraStyleEl);
  });

  onDestroy(() => {
    unregisterPendingSave?.();
    if (saveTimer) flushSave();
    if (zebraStyleEl && zebraStyleEl.parentNode) zebraStyleEl.parentNode.removeChild(zebraStyleEl);
    zebraStyleEl = null;
    if (songId && artist.trim() && title.trim()) {
      updateMetadata(songId, artist.trim(), title.trim(), language || undefined, language2).catch(() => {});
    }
  });
</script>

<svelte:window on:keydown|capture={handleShortcut} />

<div class="step-content">
  <style>
    .lang-warning {
      color: #b00;
      font-weight: bold;
      margin-top: 0.5rem;
    }

    .lyrics-comparison-container {
      display: flex;
      align-items: flex-start;
      gap: 1rem;
      width: 100%;
    }

    .lyrics-column {
      flex: 1;
      min-width: 0;
      display: flex;
      flex-direction: column;
    }

    .lyrics-column label {
      min-height: 2.5rem;
    }

    .lyrics-column :global(.CodeMirror) {
      border: 1px solid #444;
      border-radius: 6px;
      height: 360px;
      font-family: 'Courier New', monospace;
      font-size: 0.95rem;
      line-height: 1.5;
      background: #0d0d0d;
      color: #e0e0e0;
    }

    .lyrics-column :global(.CodeMirror-focused) {
      border-color: #4a90e2;
      box-shadow: 0 0 8px rgba(74, 144, 226, 0.3);
    }

    .lyrics-column :global(.CodeMirror-gutters) {
      background: #161616;
      border-right: 1px solid #333;
    }

    .lyrics-column :global(.CodeMirror-linenumber) {
      color: #777;
    }

    .lyrics-column :global(.CodeMirror-cursor) {
      border-left: 1px solid #ddd;
    }

    .color-controls {
      display: flex;
      gap: 0.5rem;
      margin-top: 0.75rem;
      flex-wrap: wrap;
    }

    .color-btn {
      padding: 0.5rem 0.75rem;
      border: 1px solid #444;
      border-radius: 4px;
      background: #1a1a1a;
      color: #e0e0e0;
      cursor: pointer;
      font-size: 1rem;
      transition: all 0.2s ease;
      user-select: none;
    }

    .color-btn:hover {
      border-color: #666;
      background: #252525;
    }

    .color-btn:active {
      transform: scale(0.95);
    }

    .color-btn.clear {
      margin-left: auto;
      background: #2a2a2a;
      border-color: #555;
    }

    .color-btn.clear:hover {
      background: #333;
      border-color: #777;
    }
  </style>
  <h2>Step 2: Lyrics</h2>

  <div class="form-row song-row">
    <div class="form-group">
      <label for="artist">Artist <span class="required">*</span></label>
      <input id="artist" type="text" bind:value={artist} placeholder="Artist name" class:input-missing={!artist.trim()} on:blur={syncMetadata} />
    </div>
    <div class="form-group">
      <label for="title">Title <span class="required">*</span></label>
      <input id="title" type="text" bind:value={title} placeholder="Song title" class:input-missing={!title.trim()} on:blur={syncMetadata} />
    </div>
    <div class="form-group language-group">
      <label for="language">Language <span class="required">*</span></label>
      <select id="language" bind:value={language} on:change={syncMetadata}>
        <option value="" disabled selected>Select language…</option>
        {#each SUPPORTED_LANGUAGES as lang}
          <option value={lang.code}>{lang.label}</option>
        {/each}
      </select>
      {#if !language}<div class="lang-warning">language of the song</div>{/if}
    </div>
    <div class="form-group language-group">
      <label for="language2">Language 2</label>
      <select id="language2" bind:value={language2} on:change={syncMetadata}>
        <option value="">None</option>
        {#each SUPPORTED_LANGUAGES.filter(l => l.code !== language) as lang}
          <option value={lang.code}>{lang.label}</option>
        {/each}
      </select>
    </div>
  </div>

  {#if !hasVocals}
    <div class="no-vocals-warning">
      <p>⚠️ No vocal track yet.</p>
      <p class="hint">LRCLIB works without it, but listening and generating need the vocals: go back to
        <button class="link-btn" on:click={() => currentStep.set(1)}>Step 1</button> to extract or upload them.</p>
    </div>
  {/if}

  {#if mixUrl || vocalsUrl || cleanedUrl}
    <div class="players">
      {#if mixUrl}
        <div class="player-row"><span class="player-label">🎵 Full mix <kbd>{altKey}F</kbd></span><audio bind:this={players.mix} on:play={(e) => { pauseOthers('mix'); releaseFocus(e); }} on:pause={releaseFocus} on:seeked={releaseFocus} on:volumechange={releaseFocus} controls preload="none" src={mixUrl}></audio></div>
      {/if}
      {#if vocalsUrl}
        <div class="player-row"><span class="player-label">🎤 Vocals <kbd>{altKey}V</kbd></span><audio bind:this={players.vocals} on:play={(e) => { pauseOthers('vocals'); releaseFocus(e); }} on:pause={releaseFocus} on:seeked={releaseFocus} on:volumechange={releaseFocus} controls preload="none" src={vocalsUrl}></audio></div>
      {/if}
      {#if cleanedUrl}
        <div class="player-row"><span class="player-label">✨ Cleaned vocals <kbd>{cleanedKey}</kbd></span><audio bind:this={players.cleaned} on:play={(e) => { pauseOthers('cleaned'); releaseFocus(e); }} on:pause={releaseFocus} on:seeked={releaseFocus} on:volumechange={releaseFocus} controls preload="none" src={cleanedUrl}></audio></div>
      {/if}
    </div>
  {/if}

  <div class="lyrics-comparison-container">
    {#each ['left', 'right'] as side (side)}
      <LyricsPanel
        bind:this={panels[side]}
        on:active={() => activeSide = side}
        {side}
        tab={tabs[side]}
        tabs={tabList}
        sources={sides[side]}
        busy={busy[side]}
        versionsCount={lyricsCandidates.length}
        chosen={chosenCandidateId[side] !== null}
        {canGenerate}
        {generateHint}
        disabled={$isProcessing || isTranscribing}
        on:tab={handleTab}
        on:change={(e) => handlePanelChange(side, e)}
        on:versions={() => openVersions(side)}
        on:transcribe={(e) => handleTranscribe(side, e)}
        on:subtitles={(e) => handleSubtitles(side, e)}
        on:google={() => handleGoogle(side)}
        on:googlekey={() => googleKeyOpen = true}
        {hasGoogleKey}
        {subtitleTracks}
        {bestTrack}
        on:generate={handleGenerate}
      />
    {/each}
  </div>

  <div class="generate-row">
    <button class="btn btn-secondary btn-generate" on:click={handleGenerateEmpty} disabled={$isProcessing || !$sessionId || !artist.trim() || !title.trim()} title="Skip note alignment — open editor with empty file">
      📄 Generate empty UltraStar file
    </button>
  </div>

</div>

{#if googleKeyOpen}
  <GoogleKeyModal hasKey={hasGoogleKey} on:close={() => googleKeyOpen = false}
    on:saved={(e) => { hasGoogleKey = e.detail.hasKey; googleKeyOpen = false; }} />
{/if}

{#if versionsOpen}
  <LyricsVersionsModal
    {artist}
    {title}
    candidates={lyricsCandidates}
    chosenId={chosenCandidateId[versionsSide]}
    {songDuration}
    {searching}
    message={versionsMessage}
    on:search={handleVersionsSearch}
    on:choose={handleVersionChosen}
    on:close={() => versionsOpen = false}
  />
{/if}

{#if whisperFallbackWarning}
  <div class="warning-modal-overlay" on:click={() => whisperFallbackWarning = false}>
    <div class="warning-modal" on:click|stopPropagation>
      <h2>⚠️ WhisperX unavailable</h2>
      <p class="warning-modal-msg">WhisperX failed and vanilla Whisper was used instead. Word timestamps are less precise and char-level sync is not available — results may need more manual correction in the editor.</p>
      <p class="warning-modal-hint">Check the backend log for details. You can still proceed.</p>
      <button on:click={() => whisperFallbackWarning = false}>Dismiss</button>
    </div>
  </div>
{/if}

{#if transcribeModalOpen}
  <div class="transcribe-modal-backdrop">
    <div class="transcribe-modal-box">
      <div class="transcribe-modal-header">
        {#if transcribePhase === 'done'}
          <span class="phase-icon">✅</span>
          <h2>Transcription Complete</h2>
        {:else if transcribePhase === 'error'}
          <span class="phase-icon">❌</span>
          <h2>Transcription Failed</h2>
        {:else}
          <span class="t-spinner"></span>
          <h2>Generating Lyrics…</h2>
        {/if}
      </div>
      <p class="transcribe-modal-status">{transcribeStatus}</p>
      {#if transcribePhase === 'transcribing'}
        <div class="transcribe-elapsed">⏱ {transcribeElapsed}s elapsed</div>
        <div class="transcribe-hint">
          Whisper listens to the full vocal track.<br>
          Typical songs take <strong>30–120 seconds</strong>.
        </div>
      {/if}
      <div class="transcribe-modal-footer">
        <button class="btn btn-cancel" on:click={cancelTranscription}>
          {isTranscribing ? '✕ Cancel' : '← Close'}
        </button>
      </div>
    </div>
  </div>
{/if}

{#if emptyGenerating}
  <div class="empty-gen-overlay">
    <div class="empty-gen-card">
      <div class="empty-gen-spinner"></div>
      <p>Creating empty Ultrastar file…</p>
    </div>
  </div>
{/if}

<style>
  .song-row { display: flex; gap: 1rem; flex-wrap: wrap; align-items: flex-start; }
  .song-row .form-group { flex: 1 1 200px; }
  .song-row .language-group { flex: 0 1 220px; }
  .players { display: flex; flex-direction: column; gap: 0.4rem; margin: 0.25rem 0 1rem; }
  .player-row { display: flex; align-items: center; gap: 0.75rem; }
  .player-label kbd { color: #888; border: 1px solid #444; border-radius: 4px; padding: 0 0.3rem; font-size: 0.72rem; font-family: inherit; white-space: nowrap; }
  .player-label { flex: 0 0 180px; color: #bbb; font-size: 0.85rem; }
  .player-row audio { flex: 1; min-width: 0; height: 34px; }

  .warning-modal {
    background: #1e2330;
    border: 1px solid #f5a623;
    border-radius: 10px;
    padding: 1.5rem 2rem;
    max-width: 520px;
    width: 90%;
    display: flex;
    flex-direction: column;
    gap: 0.8rem;
  }

  .warning-modal h2 {
    color: #f5a623;
    margin: 0;
    font-size: 1.1rem;
  }

  .warning-modal-msg {
    color: #ffd180;
    font-size: 0.88rem;
    line-height: 1.5;
    margin: 0;
  }

  .warning-modal-hint {
    color: #888;
    font-size: 0.8rem;
    margin: 0;
  }

  .warning-modal button {
    align-self: flex-end;
    background: #f5a623;
    color: #1a1a1a;
    border: none;
    border-radius: 6px;
    padding: 0.4rem 1.2rem;
    cursor: pointer;
    font-size: 0.9rem;
    font-weight: 600;
  }

  h2 { color: #4fc3f7; margin-bottom: 1rem; }

  .form-row {
    display: flex;
    gap: 1rem;
  }

  .form-group {
    margin-bottom: 1rem;
  }


  label {
    display: block;
    color: #aaa;
    font-size: 0.85rem;
    margin-bottom: 0.3rem;
  }

  .hint {
    color: #666;
    font-size: 0.75rem;
  }

  .required {
    color: #e57373;
    font-size: 0.8rem;
  }

  .input-missing {
    border-color: #555 !important;
    background: #1e1a1a !important;
  }


  input, select {
    width: 100%;
    padding: 0.6rem;
    border: 1px solid #444;
    border-radius: 6px;
    background: #1a1a2e;
    color: #eee;
    font-size: 0.9rem;
    font-family: inherit;
    box-sizing: border-box;
  }


  input:focus, select:focus {
    outline: none;
    border-color: #4fc3f7;
  }









  .transcribe-hint {
    color: #888;
    font-size: 0.8rem;
    line-height: 1.4;
    margin: 0;
  }

  .no-vocals-warning {
    border-radius: 8px;
    padding: 0.75rem 1rem;
    margin-bottom: 0.75rem;
    font-size: 0.85rem;
  }


  .no-vocals-warning {
    background: #3e2e1a;
    border: 1px solid #e65100;
    color: #ffcc80;
  }

  .no-vocals-warning p {
    margin: 0;
  }

  .link-btn {
    background: none;
    border: none;
    color: #4fc3f7;
    cursor: pointer;
    text-decoration: underline;
    font-size: inherit;
    padding: 0;
  }
  .link-btn:hover { color: #81d4fa; }


















  .generate-row {
    display: flex;
    justify-content: flex-end;
    gap: 0.75rem;
    margin-top: 28px;
    flex-wrap: wrap;
  }

  .btn-generate {
    padding: 0.9rem 2rem;
    font-size: 1rem;
  }



  .btn {
    display: inline-block;
    padding: 0.75rem 1.5rem;
    border: none;
    border-radius: 8px;
    font-size: 0.9rem;
    cursor: pointer;
    transition: all 0.2s;
  }
  .btn-secondary { background: #333; color: #ccc; border: 1px solid #555; }
  .btn-secondary:hover:not(:disabled) { background: #444; }
  .btn:disabled { opacity: 0.5; cursor: not-allowed; }










  /* Transcription modal */
  .transcribe-modal-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.75);
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 1000;
  }

  .transcribe-modal-box {
    background: #1a1a2e;
    border: 1px solid #333;
    border-radius: 12px;
    padding: 2rem;
    width: 90%;
    max-width: 480px;
    display: flex;
    flex-direction: column;
    gap: 1rem;
  }

  .transcribe-modal-header {
    display: flex;
    align-items: center;
    gap: 0.75rem;
  }

  .transcribe-modal-header h2 {
    margin: 0;
  }

  .phase-icon {
    font-size: 1.4rem;
    line-height: 1;
  }

  .t-spinner {
    width: 20px;
    height: 20px;
    border: 3px solid #333;
    border-top-color: #4fc3f7;
    border-radius: 50%;
    animation: spin 0.8s linear infinite;
    flex-shrink: 0;
  }

  @keyframes spin {
    to { transform: rotate(360deg); }
  }

  .transcribe-modal-status {
    color: #aaa;
    font-size: 0.9rem;
    margin: 0;
  }

  .transcribe-elapsed {
    font-size: 0.85rem;
    color: #4fc3f7;
    font-variant-numeric: tabular-nums;
  }

  .transcribe-hint {
    font-size: 0.82rem;
    color: #666e7a;
    line-height: 1.5;
  }

  .transcribe-hint strong {
    color: #aaa;
  }

  .transcribe-modal-footer {
    display: flex;
    justify-content: flex-start;
    margin-top: 0.5rem;
  }

  .empty-gen-overlay {
    position: fixed;
    inset: 0;
    background: rgba(0,0,0,0.6);
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 1000;
  }
  .empty-gen-card {
    background: #1e2230;
    border: 1px solid #3a3f5c;
    border-radius: 12px;
    padding: 2rem 3rem;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 1rem;
    color: #e0e0e0;
  }
  .empty-gen-spinner {
    width: 40px;
    height: 40px;
    border: 4px solid #3a3f5c;
    border-top-color: #7c6af7;
    border-radius: 50%;
    animation: spin 0.8s linear infinite;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
</style>
