<script>
  import { sessionId, generationResult, errorMessage, isProcessing, lyricsData, uploadData, currentStep } from '../stores/appStore.js';
  import { getDownloadUrl, getAudioUrl, updateMetadata, getDownloadZipUrl,
           uploadCover, getCoverUrl, deleteCover, uploadBgImage, getBgImageUrl, deleteBgImage, saveAssetsMeta, getAssetsMeta,
           getEditorData, streamYouTubeVideo, deleteYouTubeVideo, getDownloadVideoUrl, exportToFolder, exportToFile, inTauriApp,
           getSongFolder, exportToSongFolder } from '../services/api.js';
  import { open as openDialog, save as saveDialog } from '@tauri-apps/plugin-dialog';
  import { showConfirm } from '../stores/dialogStore.js';
  import TransferModal from './TransferModal.svelte';
  import { saveSongAudio, savedAudioFormat, AUDIO_FORMAT_KEY, EXPORT_FOLDER_KEY } from '../lib/saveAudio.js';
  import { parseUltrastar } from '../lib/ultrastar.js';
  import { chartProblems, describeProblems } from '../lib/chartChecks.js';
  import { resetSession } from '../stores/appStore.js';
  import { SUPPORTED_LANGUAGES, languageHeader } from '../lib/languages';

  let exported = false;
  let showEditPopup = false;

  // ── Download sound + toast ─────────────────────────
  let toastMessage = '';
  let toastVisible = false;
  let _toastTimer = null;

  function showToast(msg) {
    toastMessage = msg;
    toastVisible = true;
    if (_toastTimer) clearTimeout(_toastTimer);
    _toastTimer = setTimeout(() => { toastVisible = false; }, 2500);
  }

  function playDownloadSound() {
    try {
      const ctx = new AudioContext();
      const t = ctx.currentTime;
      [784, 988].forEach((freq, i) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.type = 'sine';
        osc.frequency.value = freq;
        const start = t + i * 0.13;
        gain.gain.setValueAtTime(0, start);
        gain.gain.linearRampToValueAtTime(0.25, start + 0.01);
        gain.gain.exponentialRampToValueAtTime(0.001, start + 0.28);
        osc.start(start);
        osc.stop(start + 0.28);
      });
    } catch (_) {}
  }

  function notifyDownload(msg) {
    playDownloadSound();
    showToast(msg);
  }
  let editArtist = '';
  let editTitle = '';
  let editLanguage = '';    // codes, as everywhere ("en")
  let editLanguage2 = '';
  let editGenre = '';
  let editYear = '';
  let editEdition = '';
  let editCreator = '';
  let loadedCreator = '';    // the song's creator as loaded: a changed one becomes the name for new songs
  let editVocals = '';
  let editInstrumental = '';
  let hasEditedVocals = false;
  let editedVocalsProbeSession = '';
  let saving = false;

  // ZIP export options (all off by default)
  let zipIncludeVocals = false;
  let zipIncludeEditedVocals = false;
  let zipIncludeInstrumental = false;
  let zipIncludeSummary = false;
  let zipIncludeMidi = false;
  let zipIncludeVideo = false;   // off by default: videos are large

  // Clear editVocals when vocal audio is deleted
  $: if (!$uploadData?.hasVocals) editVocals = '';

  // ── Song Assets state ──────────────────────────
  const COVER_DISPLAY = 340;
  const COVER_OUTPUT  = 480;

  // BG crop display: 16:9 at a reasonable width
  const BG_DISPLAY_W = 480;
  const BG_DISPLAY_H = 270; // 16:9
  const BG_OUTPUT_W  = 1920;
  const BG_OUTPUT_H  = 1080;

  // Cover
  let coverPreviewUrl = null;
  let coverUploading = false;
  let showCropModal = false;
  let cropImg = null;
  let cropCanvasEl;
  let cropPanX = 0, cropPanY = 0, cropScale = 1;
  let cropDragging = false, cropDragStartX = 0, cropDragStartY = 0, cropPanStartX = 0, cropPanStartY = 0;

  // Background image
  let bgPreviewUrl = null;
  let bgUploading = false;
  let showBgCropModal = false;
  let bgCropImg = null;
  let bgCropCanvasEl;
  let bgCropPanX = 0, bgCropPanY = 0, bgCropScale = 1;
  let bgCropDragging = false, bgCropDragStartX = 0, bgCropDragStartY = 0, bgCropPanStartX = 0, bgCropPanStartY = 0;

  // Video
  let videoFilename = '';
  let videoGap = 0;
  let youtubeUrl = '';
  let videoSaved = false;
  let videoSaving = false;
  let videoSize = null;          // bytes of the video downloaded from the YouTube link, null = none
  let videoTransfer = null;      // the busy window: { status, percent }
  let cancelVideoTransfer = null;

  $: hasVideoFile = videoSize !== null;
  $: canGetVideo = hasVideoFile || !!youtubeUrl.trim();
  $: videoSizeLabel = hasVideoFile ? `${Math.round(videoSize / 1e6)} MB` : '';

  // Try to load existing assets when session is known
  $: if ($sessionId) loadExistingAssets();

  $: if (!$sessionId) {
    hasEditedVocals = false;
    editedVocalsProbeSession = '';
  }

  // Probable mistakes in the chart (a banner here; never blocks an export)
  let chartWarning = '';

  async function checkChart() {
    try {
      const data = await getEditorData($sessionId);
      chartWarning = describeProblems(chartProblems(parseUltrastar(data.ultrastar_content || '')).list);
    } catch {
      chartWarning = '';   // no chart to read yet
    }
    return chartWarning;
  }

  async function loadExistingAssets() {
    checkChart();
    loadSongFolder();
    // Probe cover
    try {
      const r = await fetch(getCoverUrl($sessionId));
      if (r.ok) coverPreviewUrl = getCoverUrl($sessionId) + '?t=' + Date.now();
    } catch (_) {}
    // Probe bg image
    try {
      const r = await fetch(getBgImageUrl($sessionId));
      if (r.ok) bgPreviewUrl = getBgImageUrl($sessionId) + '?t=' + Date.now();
    } catch (_) {}
    // Load video meta
    try {
      const meta = await getAssetsMeta($sessionId);
      if (meta?.video_filename) videoFilename = meta.video_filename;
      videoSize = meta?.video_size ?? null;
      if (meta?.video_gap != null) videoGap = meta.video_gap;
      if (meta?.youtube_url) youtubeUrl = meta.youtube_url;
      if (meta?.genre) editGenre = meta.genre;
      if (meta?.year) editYear = meta.year;
      if (meta?.edition) editEdition = meta.edition;
      editCreator = loadedCreator = meta?.creator || '';
      if (meta?.vocals_header != null) editVocals = meta.vocals_header;
      if (meta?.instrumental_header != null) editInstrumental = meta.instrumental_header;
      // A song without a creator (new, or imported without one) gets the name the user gave as creator before
      const savedCreator = readCreatorName();
      if (meta && !meta.creator && savedCreator) {
        editCreator = loadedCreator = savedCreator;
        await saveAssetsMeta($sessionId, videoFilename.trim(), videoGap, youtubeUrl.trim(), editGenre.trim(), editYear.trim(), editEdition.trim(), editCreator, editVocals.trim(), editInstrumental.trim());
      }
    } catch (_) {}

    if (editedVocalsProbeSession !== $sessionId) {
      editedVocalsProbeSession = $sessionId;
      void probeEditedVocals($sessionId);
    }
  }

  async function probeEditedVocals(id) {
    try {
      // /cleaned is produced by editor cleanup workflow; 404 means not available yet.
      const res = await fetch(getAudioUrl(id, 'cleaned'), {
        method: 'GET',
        headers: { Range: 'bytes=0-1' },
      });
      if (editedVocalsProbeSession !== id) return;
      hasEditedVocals = res.ok;
    } catch (_) {
      if (editedVocalsProbeSession !== id) return;
      hasEditedVocals = false;
    }
  }

  // ── Cover crop ────────────────────────────────
  function onCoverFileChange(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = '';
    openCropModal(file);
  }

  function onCoverDrop(e) {
    e.preventDefault();
    const file = e.dataTransfer?.files?.[0];
    if (!file || !file.type.startsWith('image/')) return;
    openCropModal(file);
  }

  function openCropModal(file) {
    const reader = new FileReader();
    reader.onload = (ev) => {
      const img = new Image();
      img.onload = () => {
        cropImg = img;
        const scale = Math.max(COVER_DISPLAY / img.width, COVER_DISPLAY / img.height);
        cropScale = scale;
        cropPanX = (COVER_DISPLAY - img.width * scale) / 2;
        cropPanY = (COVER_DISPLAY - img.height * scale) / 2;
        showCropModal = true;
      };
      img.src = ev.target.result;
    };
    reader.readAsDataURL(file);
  }

  function cropMouseDown(e) {
    cropDragging = true;
    cropDragStartX = e.clientX; cropDragStartY = e.clientY;
    cropPanStartX = cropPanX;   cropPanStartY = cropPanY;
  }
  function cropMouseMove(e) {
    if (!cropDragging) return;
    cropPanX = cropPanStartX + (e.clientX - cropDragStartX);
    cropPanY = cropPanStartY + (e.clientY - cropDragStartY);
    drawCrop();
  }
  function cropMouseUp() { cropDragging = false; }
  function cropWheel(e) {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.1 : 0.9;
    const cx = COVER_DISPLAY / 2, cy = COVER_DISPLAY / 2;
    cropPanX = cx + (cropPanX - cx) * factor;
    cropPanY = cy + (cropPanY - cy) * factor;
    cropScale *= factor;
    drawCrop();
  }
  function drawCrop() {
    if (!cropCanvasEl || !cropImg) return;
    const ctx = cropCanvasEl.getContext('2d');
    ctx.clearRect(0, 0, COVER_DISPLAY, COVER_DISPLAY);
    ctx.drawImage(cropImg, cropPanX, cropPanY, cropImg.width * cropScale, cropImg.height * cropScale);
  }
  $: if (showCropModal && cropCanvasEl && cropImg) drawCrop();

  async function confirmCrop() {
    const offscreen = document.createElement('canvas');
    offscreen.width = COVER_OUTPUT;
    offscreen.height = COVER_OUTPUT;
    const ctx = offscreen.getContext('2d');
    const ratio = COVER_OUTPUT / COVER_DISPLAY;
    ctx.drawImage(cropImg,
      cropPanX * ratio, cropPanY * ratio,
      cropImg.width * cropScale * ratio,
      cropImg.height * cropScale * ratio
    );
    offscreen.toBlob(async (blob) => {
      showCropModal = false;
      if (!blob) return;
      coverUploading = true;
      try {
        await uploadCover($sessionId, blob);
        coverPreviewUrl = getCoverUrl($sessionId) + '?t=' + Date.now();
      } finally {
        coverUploading = false;
      }
    }, 'image/jpeg', 0.90);
  }

  async function removeCover() {
    coverPreviewUrl = null;
    try { await deleteCover($sessionId); } catch (_) {}
  }

  async function downloadCover() {
    if (await saveWithDialog('cover', getBaseFilename() + ' [CO].jpg') !== null) return;
    const res = await fetch(getCoverUrl($sessionId));
    const blob = await res.blob();
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = getBaseFilename() + ' [CO].jpg';
    a.click();
    URL.revokeObjectURL(a.href);
    notifyDownload('✓ Cover downloaded');
  }

  // ── Background crop ─────────────────────────────
  function onBgFileChange(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = '';
    openBgCropModal(file);
  }

  function onBgDrop(e) {
    e.preventDefault();
    const file = e.dataTransfer?.files?.[0];
    if (!file || !file.type.startsWith('image/')) return;
    openBgCropModal(file);
  }

  function openBgCropModal(file) {
    const reader = new FileReader();
    reader.onload = (ev) => {
      const img = new Image();
      img.onload = () => {
        bgCropImg = img;
        const scale = Math.max(BG_DISPLAY_W / img.width, BG_DISPLAY_H / img.height);
        bgCropScale = scale;
        bgCropPanX = (BG_DISPLAY_W - img.width * scale) / 2;
        bgCropPanY = (BG_DISPLAY_H - img.height * scale) / 2;
        showBgCropModal = true;
      };
      img.src = ev.target.result;
    };
    reader.readAsDataURL(file);
  }

  function bgCropMouseDown(e) {
    bgCropDragging = true;
    bgCropDragStartX = e.clientX; bgCropDragStartY = e.clientY;
    bgCropPanStartX = bgCropPanX; bgCropPanStartY = bgCropPanY;
  }
  function bgCropMouseMove(e) {
    if (!bgCropDragging) return;
    bgCropPanX = bgCropPanStartX + (e.clientX - bgCropDragStartX);
    bgCropPanY = bgCropPanStartY + (e.clientY - bgCropDragStartY);
    drawBgCrop();
  }
  function bgCropMouseUp() { bgCropDragging = false; }
  function bgCropWheel(e) {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.1 : 0.9;
    const cx = BG_DISPLAY_W / 2, cy = BG_DISPLAY_H / 2;
    bgCropPanX = cx + (bgCropPanX - cx) * factor;
    bgCropPanY = cy + (bgCropPanY - cy) * factor;
    bgCropScale *= factor;
    drawBgCrop();
  }
  function drawBgCrop() {
    if (!bgCropCanvasEl || !bgCropImg) return;
    const ctx = bgCropCanvasEl.getContext('2d');
    ctx.clearRect(0, 0, BG_DISPLAY_W, BG_DISPLAY_H);
    ctx.drawImage(bgCropImg, bgCropPanX, bgCropPanY, bgCropImg.width * bgCropScale, bgCropImg.height * bgCropScale);
  }
  $: if (showBgCropModal && bgCropCanvasEl && bgCropImg) drawBgCrop();

  async function confirmBgCrop() {
    const offscreen = document.createElement('canvas');
    offscreen.width = BG_OUTPUT_W;
    offscreen.height = BG_OUTPUT_H;
    const ctx = offscreen.getContext('2d');
    const ratioW = BG_OUTPUT_W / BG_DISPLAY_W;
    const ratioH = BG_OUTPUT_H / BG_DISPLAY_H;
    ctx.drawImage(bgCropImg,
      bgCropPanX * ratioW, bgCropPanY * ratioH,
      bgCropImg.width * bgCropScale * ratioW,
      bgCropImg.height * bgCropScale * ratioH
    );
    offscreen.toBlob(async (blob) => {
      showBgCropModal = false;
      if (!blob) return;
      bgUploading = true;
      try {
        await uploadBgImage($sessionId, blob);
        bgPreviewUrl = getBgImageUrl($sessionId) + '?t=' + Date.now();
      } finally {
        bgUploading = false;
      }
    }, 'image/jpeg', 0.90);
  }

  async function removeBg() {
    bgPreviewUrl = null;
    try { await deleteBgImage($sessionId); } catch (_) {}
  }

  async function downloadBg() {
    if (await saveWithDialog('background', getBaseFilename() + ' [BG].jpg') !== null) return;
    const res = await fetch(getBgImageUrl($sessionId));
    const blob = await res.blob();
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = getBaseFilename() + ' [BG].jpg';
    a.click();
    URL.revokeObjectURL(a.href);
    notifyDownload('✓ Background image downloaded');
  }

  // ── Video meta ────────────────────────────────
  async function saveVideoMeta() {
    videoSaving = true;
    videoSaved = false;
    try {
      await saveAssetsMeta($sessionId, videoFilename.trim(), videoGap, youtubeUrl.trim(), editGenre.trim(), editYear.trim(), editEdition.trim(), editCreator.trim(), editVocals.trim(), editInstrumental.trim());
      await refreshVideoMeta();
      videoSaved = true;
      setTimeout(() => { videoSaved = false; }, 2000);
    } finally {
      videoSaving = false;
    }
  }

  /** The backend names a downloaded video after the song and drops it when the link changes. */
  async function refreshVideoMeta() {
    const meta = await getAssetsMeta($sessionId);
    videoFilename = meta?.video_filename || '';
    videoSize = meta?.video_size ?? null;
  }

  /** The video of the YouTube link on the backend, downloaded if needed. False if cancelled or failed. */
  async function ensureVideo() {
    errorMessage.set('');
    await saveVideoMeta();   // the link as typed
    if (hasVideoFile) return true;
    videoTransfer = { status: 'Getting the video…', percent: null };
    return new Promise((resolve) => {
      const finish = (ok) => { videoTransfer = null; cancelVideoTransfer = null; resolve(ok); };
      const close = streamYouTubeVideo($sessionId, async (event) => {
        if (event.phase === 'error') {
          errorMessage.set(event.message);
          finish(false);
        } else if (event.phase === 'done') {
          await refreshVideoMeta();
          finish(true);
        } else {
          videoTransfer = { status: event.message, percent: event.percent ?? null };
        }
      });
      cancelVideoTransfer = () => { close(); finish(false); };
    });
  }

  async function saveVideoFile() {
    if (await saveWithDialog('video', videoFilename || getBaseFilename() + '.mp4') !== null) return;
    const blob = await fetch(getDownloadVideoUrl($sessionId)).then(r => r.blob());
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = videoFilename || getBaseFilename() + '.mp4';
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(a.href);
    notifyDownload(`✓ ${a.download} downloaded`);
  }

  // ── Export location ──────────────────────────
  let exportBusy = null;   // the busy window while an export is written: { title, status }
  // Exports that take a while: the ZIP and the audio files are encoded first
  const SLOW_KINDS = new Set(['zip', 'original', 'vocals', 'edited', 'instrumental']);
  const busyTitle = kind => kind === 'zip' ? 'Creating the ZIP' : 'Saving the audio file';
  let lastExportFolder = '';
  try { lastExportFolder = localStorage.getItem(EXPORT_FOLDER_KEY) || ''; } catch { /* no storage: start at the default */ }

  // The creator's name (#CREATOR) for new songs: the last one the user typed in Edit Song
  const CREATOR_NAME_KEY = 'creatorName';
  function readCreatorName() {
    try { return localStorage.getItem(CREATOR_NAME_KEY) || ''; } catch { return ''; }
  }
  function rememberCreatorName(name) {
    try {
      if (name) localStorage.setItem(CREATOR_NAME_KEY, name);
      else localStorage.removeItem(CREATOR_NAME_KEY);
    } catch { /* no storage: new songs start without a creator */ }
  }

  function rememberExportFolder(folder) {
    lastExportFolder = folder;
    try { localStorage.setItem(EXPORT_FOLDER_KEY, folder); } catch { /* the choice lasts until the app closes */ }
  }

  // Where "Export" writes (desktop app). A song opened from its folder: that folder, and the song is saved back into
  // it (only the .txt and files the folder doesn't have yet; everything else there stays). Other songs: the folder of
  // the last export, a folder "Artist - Title" is made inside it.
  let songFolder = null;      // {path, txt, exists, files: {kind: name}, changed: [kinds]} or null
  let exportLocation = lastExportFolder;
  let locationTouched = false;   // the user picked a location: loading the song folder doesn't override it
  $: intoSongFolder = !!(songFolder?.path && songFolder.exists && exportLocation === songFolder.path);

  const samePath = (a, b) => a.replace(/[\\/]+$/, '').toLowerCase() === b.replace(/[\\/]+$/, '').toLowerCase();

  async function loadSongFolder() {
    if (!inTauriApp) return;
    try {
      const info = await getSongFolder($sessionId);
      songFolder = info?.path ? info : null;
    } catch { songFolder = null; }
    if (!locationTouched) exportLocation = songFolder?.exists ? songFolder.path : lastExportFolder;
  }

  async function chooseLocation() {
    const folder = await openDialog({ directory: true, defaultPath: exportLocation || lastExportFolder || undefined,
                                      title: 'Where should the song go?' });
    if (!folder) return;
    exportLocation = folder;
    locationTouched = true;
  }

  function useSongFolder() {
    exportLocation = songFolder.path;
    locationTouched = true;
  }

  /** What saving into the song's own folder leaves as it is: the files the folder has, unless changed in the app. */
  const FOLDER_KIND_LABELS = { original: 'audio', vocals: 'vocals', instrumental: 'instrumental', cover: 'cover',
                               background: 'background', video: 'video' };
  $: keptInFolder = songFolder
    ? Object.keys(songFolder.files || {}).filter(k => !(songFolder.changed || []).includes(k)).map(k => FOLDER_KIND_LABELS[k] || k)
    : [];

  // MP3 plays in every game; UltraStar Play and Melody Mania recommend Ogg Vorbis. Remembered for all songs.
  let audioFormat = savedAudioFormat();
  $: try { localStorage.setItem(AUDIO_FORMAT_KEY, audioFormat); } catch { /* the choice lasts until the app closes */ }
  $: audioExt = `.${audioFormat}`;

  $: includes = {
    vocals: zipIncludeVocals, edited: zipIncludeEditedVocals, instrumental: zipIncludeInstrumental,
    summary: zipIncludeSummary, midi: zipIncludeMidi, video: zipIncludeVideo,
  };

  /** A file of the song, saved where the user says with the system's dialog. Returns true when saved, false when
   * cancelled, null outside the app (no dialog in a browser: the caller downloads instead). */
  async function saveWithDialog(kind, name) {
    if (!inTauriApp) return null;
    errorMessage.set('');
    const start = exportLocation || lastExportFolder;   // the "Save to" location
    const sep = start.includes('\\') ? '\\' : '/';
    const path = await saveDialog({ defaultPath: start ? `${start}${sep}${name}` : name });
    if (!path) return false;
    if (SLOW_KINDS.has(kind)) exportBusy = { title: busyTitle(kind), status: name };
    try {
      await exportToFile($sessionId, kind, path, { ...includes, [kind]: true }, audioFormat);
    } catch (e) {
      errorMessage.set(e.message);
      return false;
    } finally {
      exportBusy = null;
    }
    rememberExportFolder(path.slice(0, Math.max(path.lastIndexOf('/'), path.lastIndexOf('\\'))));
    notifyDownload(`✓ Saved ${path}`);
    return true;
  }

  /** The whole song as a folder "Artist - Title", ready to test in a game. The app asks where each time, starting at the
   * last location. A browser has no dialog: the backend uses Downloads. */
  async function exportFolder() {
    errorMessage.set('');
    if (intoSongFolder) return saveIntoSongFolder();
    if (zipIncludeVideo && !(await ensureVideo())) return;
    // No location yet (first export): ask once, then it is remembered
    if (inTauriApp && !exportLocation) await chooseLocation();
    const folder = inTauriApp ? exportLocation : '';
    if (inTauriApp && !folder) return;
    // The folder it would make is the song's own folder (the collection was chosen): replacing it would remove the
    // video, pictures and files of other programs there, so save into it instead
    if (songFolder?.exists && samePath(`${folder}${folder.includes('\\') ? '\\' : '/'}${getBaseFilename()}`, songFolder.path)) {
      return saveIntoSongFolder();
    }
    exportBusy = { title: 'Exporting the song folder', status: `${getBaseFilename()}…` };
    try {
      let result;
      try {
        result = await exportToFolder($sessionId, folder, includes, false, audioFormat);
      } catch (e) {
        if (!e.message.includes('API error 409')) throw e;
        exportBusy = null;
        const replace = await showConfirm(`"${getBaseFilename()}" already exists in this folder. Replace it?`, { title: 'Replace the song folder?', confirmLabel: 'Replace' });
        if (!replace) return;
        exportBusy = { title: 'Exporting the song folder', status: `${getBaseFilename()}…` };
        result = await exportToFolder($sessionId, folder, includes, true, audioFormat);
      }
      if (folder) rememberExportFolder(folder);
      exported = true;
      notifyDownload(`✓ Exported to ${result.path}`);
    } catch (e) {
      errorMessage.set(e.message);
    } finally {
      exportBusy = null;
    }
  }

  /** Back into the folder the song was opened from: the .txt (a copy of the original stays in the app) and the ticked
   * files the folder doesn't have yet. Asks first when the .txt there was changed by another program meanwhile. */
  // Nothing but the .txt: the .txt button
  const ONLY_TXT = { vocals: false, edited: false, instrumental: false, summary: false, midi: false, video: false };

  async function saveIntoSongFolder(include = includes) {
    exportBusy = { title: 'Saving into the song folder', status: `${songFolder.txt}…` };
    try {
      let result;
      try {
        result = await exportToSongFolder($sessionId, include, audioFormat);
      } catch (e) {
        if (!e.message.includes('API error 409')) throw e;
        exportBusy = null;
        const replace = await showConfirm(`${songFolder.txt} was changed by another program since you opened the song. Replace it with your version?`,
          { title: 'Replace the changed song?', confirmLabel: 'Replace', danger: true });
        if (!replace) return;
        exportBusy = { title: 'Saving into the song folder', status: `${songFolder.txt}…` };
        result = await exportToSongFolder($sessionId, include, audioFormat, true);
      }
      exported = true;
      notifyDownload(`✓ Saved into ${result.path}: ${result.written.join(', ')}`);
      loadSongFolder();   // what the folder has now
    } catch (e) {
      errorMessage.set(e.message.replace(/^API error \d+:\s*/, ''));
    } finally {
      exportBusy = null;
    }
  }

  async function downloadVideo() {
    if (await ensureVideo()) await saveVideoFile();
  }

  async function removeVideo() {
    await deleteYouTubeVideo($sessionId);
    zipIncludeVideo = false;
    await refreshVideoMeta();
  }

  $: hasArtist = !!($lyricsData?.artist?.trim());
  $: hasTitle = !!($lyricsData?.title?.trim());
  $: missingInfo = !hasArtist || !hasTitle;

  $: baseFilename = (() => {
    const artist = ($lyricsData?.artist || '').trim();
    const title = ($lyricsData?.title || '').trim();
    if (artist && title) return `${artist} - ${title}`;
    if (title) return title;
    if (artist) return artist;
    return 'Untitled Song';
  })().replace(/[\\/:*?"<>|]/g, '').trim();   // as the backend's safe_filename

  function getBaseFilename() {
    return baseFilename;
  }

  function openEditPopup() {
    editArtist = $lyricsData?.artist || '';
    editTitle = $lyricsData?.title || '';
    editLanguage = $lyricsData?.language || '';
    editLanguage2 = $lyricsData?.language2 || '';
    editGenre = editGenre; // already loaded
    editYear = editYear;
    editEdition = editEdition;
    // editGenre, editCreator, editVocals, editInstrumental already loaded from assets
    showEditPopup = true;
  }

  async function saveMetadata() {
    saving = true;
    try {
      if (editCreator.trim() !== loadedCreator) rememberCreatorName(editCreator.trim());
      const second = editLanguage2 && editLanguage2 !== editLanguage ? editLanguage2 : '';
      const saved = await updateMetadata($sessionId, editArtist.trim(), editTitle.trim(), editLanguage || undefined, second);
      lyricsData.update(d => ({ ...d, artist: editArtist.trim(), title: editTitle.trim(),
                                 language: editLanguage || d.language, language2: second }));
      // The audio file is renamed to "Artist - Title".
      if (saved?.filename && $uploadData.hasOriginal) uploadData.update(d => ({ ...d, filename: saved.filename }));
      await saveAssetsMeta(
        $sessionId,
        videoFilename.trim(),
        videoGap,
        youtubeUrl.trim(),
        editGenre.trim(),
        editYear.trim(),
        editEdition.trim(),
        editCreator.trim(),
        editVocals.trim(),
        editInstrumental.trim()
      );
      loadedCreator = editCreator.trim();
      await refreshVideoMeta();
      showEditPopup = false;
    } catch (e) {
      console.error('Failed to save metadata:', e);
    } finally {
      saving = false;
    }
  }

  function handleEditKeydown(e) {
    if (e.key === 'Enter') saveMetadata();
    if (e.key === 'Escape') showEditPopup = false;
  }

  async function downloadZip() {
    if (zipIncludeVideo && !(await ensureVideo())) return;
    const saved = await saveWithDialog('zip', getBaseFilename() + '.zip');
    if (saved !== null) {
      if (saved) exported = true;
      return;
    }
    const params = new URLSearchParams({
      include_vocals: zipIncludeVocals ? '1' : '0',
      include_edited_vocals: zipIncludeEditedVocals ? '1' : '0',
      include_instrumental: zipIncludeInstrumental ? '1' : '0',
      include_summary: zipIncludeSummary ? '1' : '0',
      include_midi: zipIncludeMidi ? '1' : '0',
      include_video: zipIncludeVideo ? '1' : '0',
      audio_format: audioFormat,
    });
    const url = getDownloadZipUrl($sessionId) + '?' + params.toString();
    exportBusy = { title: busyTitle('zip'), status: `${getBaseFilename()}.zip` };
    let blob;
    try {
      const response = await fetch(url);
      if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || "Couldn't create the ZIP");
      blob = await response.blob();
    } catch (e) {
      errorMessage.set(e.message);
      return;
    } finally {
      exportBusy = null;
    }
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = getBaseFilename() + '.zip';
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(a.href);
    exported = true;
    notifyDownload('✓ ZIP downloaded');
  }

  /** The .txt for uploading to USDB: the YouTube link as typed goes in its #VIDEO, the id USDB's tools find the video by. */
  async function downloadUsdb() {
    // A reviewer reads this one: worth a question, unlike a test in the game
    const warning = await checkChart();
    if (warning && !(await showConfirm(`${warning}. Save the file for USDB anyway?`, { title: 'Probable mistakes in the chart', confirmLabel: 'Save anyway' }))) return;
    await saveVideoMeta();
    if (!youtubeUrl.trim()) showToast('⚠ No YouTube link: this chart has no video source on USDB');
    if (await saveWithDialog('usdb', `${getBaseFilename()} [USDB].txt`) !== null) return;
    const blob = await fetch(getDownloadUrl($sessionId, 'usdb')).then(r => r.blob());
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${getBaseFilename()} [USDB].txt`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(a.href);
    notifyDownload(youtubeUrl.trim() ? `✓ ${a.download} downloaded` : '⚠ No YouTube link: this chart has no video source on USDB');
  }

  async function downloadFile(type) {
    // In the song's own folder the .txt is saved the safe way: under its name, naming the files there (a .txt from
    // here would name "Artist - Title.mp3", and the game wouldn't find an .m4a)
    if (type === 'txt' && intoSongFolder) return saveIntoSongFolder(ONLY_TXT);
    const names = { txt: '.txt', midi: '.mid', summary: '_summary.txt' };
    if (await saveWithDialog(type, getBaseFilename() + names[type]) !== null) return;
    let url = getDownloadUrl($sessionId, type);
    if (type === 'txt') {
      const params = new URLSearchParams({
        include_vocals: zipIncludeVocals ? '1' : '0',
        include_instrumental: zipIncludeInstrumental ? '1' : '0',
        include_video: zipIncludeVideo ? '1' : '0',
        audio_format: audioFormat,
      });
      url += '?' + params.toString();
    }
    const base = getBaseFilename();
    const extMap = { txt: '.txt', midi: '.mid', summary: '_summary.txt' };
    const blob = await fetch(url).then(r => r.blob());
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = base + (extMap[type] || '.txt');
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(a.href);
    notifyDownload(`✓ ${a.download} downloaded`);
  }

  async function downloadAudio(type) {
    const kind = type === 'cleaned' ? 'edited' : type;
    errorMessage.set('');
    try {
      const saved = await saveSongAudio({ sessionId: $sessionId, kind, base: getBaseFilename(), format: audioFormat,
                                          startFolder: exportLocation || lastExportFolder,
                                          onBusy: name => { exportBusy = { title: busyTitle(kind), status: name }; } });
      if (!saved) return;
      if (saved.folder) rememberExportFolder(saved.folder);
      notifyDownload(saved.path ? `✓ Saved ${saved.path}` : `✓ ${saved.name} downloaded`);
    } catch (e) {
      errorMessage.set(e.message);
    } finally {
      exportBusy = null;
    }
  }

  function startOver() {
    resetSession();
  }
</script>

<div class="step-content">
  <h2>Step 4: Export & Download</h2>

  {#if $generationResult}
    {#if missingInfo}
      {@const previewArtist = ($lyricsData?.artist || '').trim() || 'Unknown'}
      {@const previewTitle = ($lyricsData?.title || '').trim() || 'Unknown'}
      <div class="info-banner">
        <span>⚠️ {!hasArtist && !hasTitle ? 'Artist and title are' : !hasArtist ? 'Artist is' : 'Title is'} missing — filenames will use "{previewArtist} - {previewTitle}"</span>
        <button class="link-btn" on:click={openEditPopup}>✏️ Add now</button>
      </div>
    {/if}

    {#if chartWarning}
      <div class="info-banner">
        <span>⚠️ {chartWarning}</span>
        <button class="link-btn" on:click={() => currentStep.set(4)}>Show in editor</button>
      </div>
    {/if}

    <div class="summary-card">
      <div class="summary-header">
        <h3>Song Info</h3>
        <button class="edit-btn" on:click={openEditPopup} title="Edit artist & title">✏️</button>
      </div>
      <div class="summary-grid">
        <div class="summary-item wide">
          <span class="label">Song</span>
          <span class="value">{$lyricsData?.artist || 'Unknown'} — {$lyricsData?.title || 'Untitled'}</span>
        </div>
        <div class="summary-item">
          <span class="label">BPM</span>
          <span class="value">{$generationResult.bpm}</span>
        </div>
        <div class="summary-item">
          <span class="label">GAP</span>
          <span class="value">{$generationResult.gap_ms}ms</span>
        </div>
        <div class="summary-item">
          <span class="label">Notes</span>
          <span class="value">{$generationResult.syllable_count}</span>
        </div>
        {#if $lyricsData?.language}
          <div class="summary-item">
            <span class="label">Language</span>
            <span class="value">{languageHeader($lyricsData.language, $lyricsData.language2)}</span>
          </div>
        {/if}
        {#if editGenre}
          <div class="summary-item">
            <span class="label">Genre</span>
            <span class="value">{editGenre}</span>
          </div>
        {/if}
        {#if editYear}
          <div class="summary-item">
            <span class="label">Year</span>
            <span class="value">{editYear}</span>
          </div>
        {/if}
        {#if editEdition}
          <div class="summary-item">
            <span class="label">Edition</span>
            <span class="value">{editEdition}</span>
          </div>
        {/if}
        {#if editCreator}
          <div class="summary-item">
            <span class="label">Creator</span>
            <span class="value">{editCreator}</span>
          </div>
        {/if}

      </div>
    </div>

    <!-- Song Assets card -->
    <div class="assets-card">
      <h3>Song Assets</h3>

      <div class="assets-grid">
        <!-- Cover image -->
        <div class="asset-row" style="padding-top: 10px;">
          <span class="asset-label">Cover</span>
          {#if coverPreviewUrl}
            <div class="asset-preview">
              <div class="asset-thumb-col"><img src={coverPreviewUrl} alt="Cover" class="asset-thumb" /></div>
              <div class="asset-preview-actions">
                <button class="asset-action-btn" on:click={() => document.getElementById('cover-file-input').click()}>✏️ Change</button>
                <button class="asset-action-btn" on:click={downloadCover} title="Download">⬇</button>
                <button class="asset-action-btn danger" on:click={removeCover}>✕</button>
              </div>
            </div>
          {:else}
            <!-- svelte-ignore a11y-click-events-have-key-events a11y-no-static-element-interactions -->
            <div class="asset-dropzone" class:uploading={coverUploading}
              on:dragover|preventDefault
              on:drop={onCoverDrop}
              on:click={() => !coverUploading && document.getElementById('cover-file-input').click()}
            >
              <span class="dropzone-icon">{coverUploading ? '⏳' : '🖼'}</span>
              <span class="dropzone-hint">{coverUploading ? 'Uploading…' : 'Drop image or click'}<br>{#if !coverUploading}<small>480×480 crop tool</small>{/if}</span>
            </div>
          {/if}
          <input id="cover-file-input" type="file" accept="image/*" style="display:none" on:change={onCoverFileChange} />
        </div>

        <!-- Background image -->
        <div class="asset-row" style="padding-top: 10px;">
          <span class="asset-label">Background</span>
          {#if bgPreviewUrl}
            <div class="asset-preview">
              <div class="asset-thumb-col"><img src={bgPreviewUrl} alt="Background" class="asset-thumb asset-thumb-bg" /></div>
              <div class="asset-preview-actions">
                <button class="asset-action-btn" on:click={() => document.getElementById('bg-file-input').click()}>✏️ Change</button>
                <button class="asset-action-btn" on:click={downloadBg} title="Download">⬇</button>
                <button class="asset-action-btn danger" on:click={removeBg}>✕</button>
              </div>
            </div>
          {:else}
            <!-- svelte-ignore a11y-click-events-have-key-events a11y-no-static-element-interactions -->
            <div class="asset-dropzone" class:uploading={bgUploading}
              on:dragover|preventDefault
              on:drop={onBgDrop}
              on:click={() => document.getElementById('bg-file-input').click()}
            >
              <span class="dropzone-icon">{bgUploading ? '⏳' : '🖼'}</span>
              <span class="dropzone-hint">{bgUploading ? 'Uploading…' : 'Drop image or click'}<br>{#if !bgUploading}<small>16:9 crop tool · 1920×1080</small>{/if}</span>
            </div>
          {/if}
          <input id="bg-file-input" type="file" accept="image/*" style="display:none" on:change={onBgFileChange} />
        </div>

        <!-- Video -->
        <div class="asset-row asset-row-video">
          <span class="asset-label">Video</span>
          <div class="video-inputs">
            <div class="video-input-row">
              {#if hasVideoFile}
                <span class="asset-value">{videoFilename} · {videoSizeLabel}</span>
                <button class="asset-action-btn danger" on:click={removeVideo} title="Remove the downloaded video">✕</button>
              {:else}
                <input
                  class="video-filename-input"
                  type="text"
                  placeholder="filename.mp4 (leave blank to skip)"
                  bind:value={videoFilename}
                />
              {/if}
            </div>
            <div class="video-input-row">
              <input
                class="video-filename-input"
                type="url"
                placeholder="Video URL (e.g. YouTube link, optional)"
                bind:value={youtubeUrl}
              />
            </div>
            <div class="video-gap-row">
              <span class="video-gap-label">Video GAP (s)</span>
              <input
                class="video-gap-input"
                type="number"
                step="0.1"
                title="VIDEOGAP in seconds. Positive: the video is that many seconds into its file when the audio starts"
                bind:value={videoGap}
              />
              <button class="asset-save-btn" on:click={saveVideoMeta} disabled={videoSaving}>
                {videoSaved ? '✓ Saved' : 'Save'}
              </button>
            </div>
            <p class="video-gap-hint">Leave at 0 if the audio comes from this video. To skip an intro, use START in the editor.</p>
          </div>
          <label class="asset-include" title={canGetVideo ? 'Put the video in the song folder and the ZIP. It is downloaded from the YouTube link if needed' : 'Add a YouTube link first'}>
            <input type="checkbox" bind:checked={zipIncludeVideo} disabled={!canGetVideo} />
            Include
          </label>
        </div>

        <div class="asset-row">
          <span class="asset-label">Audio format</span>
          <div class="video-inputs audio-format" style="padding-top: 10px;">
            <label title="Plays in every game"><input type="radio" bind:group={audioFormat} value="mp3" /> MP3</label>
            <label title="Ogg Vorbis: recommended by UltraStar Play and Melody Mania"><input type="radio" bind:group={audioFormat} value="ogg" /> OGG</label>
            <small style="color:#888;font-size:0.72rem">For all audio files of the song</small>
          </div>
        </div>

        <!-- Full Mix audio (read-only display) -->
        <div class="asset-row">
          <span class="asset-label">Full Mix</span>
          <div class="video-inputs" style="padding-top: 10px;">
            {#if $uploadData?.hasOriginal}
              <span class="asset-value">{baseFilename}{audioExt}</span>
            {:else}
              <small style="color:#f0a500;font-size:0.72rem">
                💡 No audio uploaded yet. Go to
                <button class="link-btn" on:click={() => currentStep.set(1)}>Step 1</button>
                to upload a file.
              </small>
            {/if}
          </div>
        </div>

        <!-- Vocals file (read-only display) -->
        <div class="asset-row">
          <span class="asset-label">Vocals</span>
          <div class="video-inputs" style="padding-top: 10px;">
            {#if $uploadData?.hasVocals}
              <span class="asset-value">{baseFilename} [VOC]{audioExt}</span>
            {:else}
              <small style="color:#f0a500;font-size:0.72rem">
                💡 No vocals yet. Go to
                <button class="link-btn" on:click={() => currentStep.set(1)}>Step 1</button>
                to upload or separate vocals.
              </small>
            {/if}
          </div>
          <label class="asset-include">
            <input type="checkbox" bind:checked={zipIncludeVocals} />
            Include
          </label>
        </div>

        <div class="asset-row">
          <span class="asset-label">Edited Vocals</span>
          <div class="video-inputs" style="padding-top: 10px;">
            {#if hasEditedVocals}
              <span class="asset-value">{baseFilename} [Edited Vocals]{audioExt}</span>
            {:else}
              <small style="color:#888;font-size:0.72rem">Not available — create edited vocals in the editor (Step 3).</small>
            {/if}
          </div>
          <label class="asset-include">
            <input type="checkbox" bind:checked={zipIncludeEditedVocals} disabled={!hasEditedVocals} />
            Include
          </label>
        </div>

        <!-- Instrumental file (#INSTRUMENTAL) -->
        <div class="asset-row">
          <span class="asset-label">Instrumental</span>
          <div class="video-inputs" style="padding-top: 10px;">
            {#if editInstrumental}
              <span class="asset-value">{baseFilename} [INSTR]{audioExt}</span>
            {:else}
              <small style="color:#888;font-size:0.72rem">Not available — extract the vocals from the mix in Step 1.</small>
            {/if}
          </div>
          <label class="asset-include">
            <input type="checkbox" bind:checked={zipIncludeInstrumental} />
            Include
          </label>
        </div>

        <!-- Summary -->
        <div class="asset-row">
          <span class="asset-label">Summary</span>
          <div class="video-inputs" style="padding-top: 10px;">
            <small style="color:#888;font-size:0.72rem">Generation summary log (_summary.txt)</small>
          </div>
          <label class="asset-include">
            <input type="checkbox" bind:checked={zipIncludeSummary} />
            Include
          </label>
        </div>

        <!-- MIDI -->
        <div class="asset-row">
          <span class="asset-label">MIDI</span>
          <div class="video-inputs" style="padding-top: 10px;">
            <small style="color:#888;font-size:0.72rem">Pitch data as MIDI file (.mid)</small>
          </div>
          <label class="asset-include">
            <input type="checkbox" bind:checked={zipIncludeMidi} />
            Include
          </label>
        </div>

      </div>
    </div>

    <div class="download-section">
      <div class="download-header">
        <h3>Download Files</h3>
        <div class="download-header-buttons">
          <button class="btn btn-primary download-all" on:click={exportFolder}
            title={intoSongFolder ? 'The .txt and the ticked files the song folder doesn\'t have yet' : `A folder "${baseFilename}" with the ticked files`}>
            {intoSongFolder ? '💾 Save to song folder' : '📁 Export to folder'}
          </button>
          <button class="btn btn-secondary download-all" on:click={downloadZip} title="The same files as one .zip, to pass on">
            📦 Download ZIP
          </button>
          {#if !inTauriApp}
            <span class="export-location">Exports to your Downloads folder</span>
          {/if}
        </div>
      </div>

      {#if inTauriApp}
        <div class="save-location">
          <span class="save-location-label">Save to</span>
          <span class="save-location-path" title={exportLocation}>{exportLocation || 'Not chosen yet'}</span>
          <button class="btn btn-secondary btn-small" on:click={chooseLocation}>Change…</button>
          {#if songFolder?.exists && !intoSongFolder}
            <button class="link-btn" on:click={useSongFolder} title={songFolder.path}>↺ the song's own folder</button>
          {/if}
        </div>
        <p class="save-location-hint">
          {#if intoSongFolder}
            The song's own folder: <strong>{songFolder.txt}</strong> is replaced with your version (the app keeps a copy of
            the original). {#if keptInFolder.length}Already there and left as it is: {keptInFolder.join(', ')}.{/if}
            Ticked files the folder doesn't have yet are added; nothing else is changed.
          {:else if exportLocation}
            A folder <strong>{baseFilename}</strong> is made in it, with the ticked files.
          {:else}
            Choose where your songs go; the app remembers it.
          {/if}
        </p>
      {/if}

      <div class="download-grid">
        <button class="download-btn" on:click={() => downloadFile('txt')}>
          <span class="file-icon">📄</span>
          <span class="file-name">Ultrastar .txt</span>
          <span class="file-desc">Note file for Ultrastar players</span>
        </button>

        <button class="download-btn" on:click={downloadUsdb}>
          <span class="file-icon">📤</span>
          <span class="file-name">USDB .txt</span>
          <span class="file-desc">{youtubeUrl.trim() ? 'For uploading to USDB, with the YouTube link' : 'For uploading to USDB. Add a YouTube link first'}</span>
        </button>

        {#if $generationResult?.midi_file}
          <button class="download-btn" on:click={() => downloadFile('midi')}>
            <span class="file-icon">🎵</span>
            <span class="file-name">MIDI</span>
            <span class="file-desc">Pitch data as MIDI</span>
          </button>
        {/if}

        <button class="download-btn" on:click={() => downloadAudio('vocals')} disabled={!$uploadData.hasVocals}>
          <span class="file-icon">🎤</span>
          <span class="file-name">Vocals</span>
          <span class="file-desc">{$uploadData.hasVocals ? 'Separated vocal track' : 'Not available'}</span>
        </button>

        <button class="download-btn" on:click={() => downloadAudio('cleaned')} disabled={!hasEditedVocals}>
          <span class="file-icon">✨</span>
          <span class="file-name">Edited Vocals</span>
          <span class="file-desc">{hasEditedVocals ? 'Edited/cleaned vocal track from editor' : 'Not available'}</span>
        </button>

        <button class="download-btn" on:click={() => downloadAudio('instrumental')} disabled={!editInstrumental}>
          <span class="file-icon">🎸</span>
          <span class="file-name">Instrumental</span>
          <span class="file-desc">{editInstrumental ? 'Instrumental track (no vocals)' : 'Not available'}</span>
        </button>

        <button class="download-btn" on:click={() => downloadAudio('original')} disabled={!$uploadData.hasOriginal}>
          <span class="file-icon">🎶</span>
          <span class="file-name">Full Mix</span>
          <span class="file-desc">{$uploadData.hasOriginal ? 'Original audio file' : 'Not available'}</span>
        </button>

        <button class="download-btn" on:click={downloadVideo} disabled={!canGetVideo}>
          <span class="file-icon">🎬</span>
          <span class="file-name">Video</span>
          <span class="file-desc">{hasVideoFile ? `Downloaded from YouTube, ${videoSizeLabel}` : canGetVideo ? 'Downloads from the YouTube link, up to 1080p' : 'Add a YouTube link first'}</span>
        </button>

        {#if $generationResult?.summary_file}
          <button class="download-btn" on:click={() => downloadFile('summary')}>
            <span class="file-icon">📋</span>
            <span class="file-name">Summary</span>
            <span class="file-desc">Processing report</span>
          </button>
        {/if}
      </div>
    </div>

    <div class="actions">
      <button class="btn btn-secondary" on:click={startOver}>
        ↩ Start New Song
      </button>
    </div>
  {:else}
    <p class="no-result">No generation result yet. Go back to Step 3 to generate files.</p>
  {/if}


  {#if exportBusy}
    <!-- Writing can't be stopped halfway: the folder or file appears when it is complete -->
    <div class="modal-overlay"><div class="modal" role="alertdialog" aria-busy="true"><h3>{exportBusy.title}</h3><p>{exportBusy.status}</p></div></div>
  {/if}

  {#if videoTransfer}
    <TransferModal title="Downloading the video" status={videoTransfer.status} percent={videoTransfer.percent}
      on:cancel={() => cancelVideoTransfer?.()} />
  {/if}

  {#if showCropModal}
    <!-- svelte-ignore a11y-click-events-have-key-events a11y-no-static-element-interactions -->
    <div class="modal-overlay" on:click={() => showCropModal = false}>
      <!-- svelte-ignore a11y-click-events-have-key-events a11y-no-static-element-interactions -->
      <div class="modal crop-modal" on:click|stopPropagation>
        <h3>Crop Cover Image</h3>
        <p class="crop-hint">Drag to pan · Scroll to zoom · Square crop (480×480)</p>
        <canvas
          bind:this={cropCanvasEl}
          width={COVER_DISPLAY}
          height={COVER_DISPLAY}
          class="crop-canvas"
          on:mousedown={cropMouseDown}
          on:mousemove={cropMouseMove}
          on:mouseup={cropMouseUp}
          on:mouseleave={cropMouseUp}
          on:wheel|preventDefault={cropWheel}
        ></canvas>
        <div class="modal-actions">
          <button class="btn btn-secondary" on:click={() => showCropModal = false}>Cancel</button>
          <button class="btn btn-primary" on:click={confirmCrop}>Use this crop</button>
        </div>
      </div>
    </div>
  {/if}

  {#if showBgCropModal}
    <!-- svelte-ignore a11y-click-events-have-key-events a11y-no-static-element-interactions -->
    <div class="modal-overlay" on:click={() => showBgCropModal = false}>
      <!-- svelte-ignore a11y-click-events-have-key-events a11y-no-static-element-interactions -->
      <div class="modal crop-modal" on:click|stopPropagation>
        <h3>Crop Background Image</h3>
        <p class="crop-hint">Drag to pan · Scroll to zoom · 16:9 crop (1920×1080)</p>
        <canvas
          bind:this={bgCropCanvasEl}
          width={BG_DISPLAY_W}
          height={BG_DISPLAY_H}
          class="crop-canvas"
          on:mousedown={bgCropMouseDown}
          on:mousemove={bgCropMouseMove}
          on:mouseup={bgCropMouseUp}
          on:mouseleave={bgCropMouseUp}
          on:wheel|preventDefault={bgCropWheel}
        ></canvas>
        <div class="modal-actions">
          <button class="btn btn-secondary" on:click={() => showBgCropModal = false}>Cancel</button>
          <button class="btn btn-primary" on:click={confirmBgCrop}>Use this crop</button>
        </div>
      </div>
    </div>
  {/if}

  {#if showEditPopup}
    <!-- svelte-ignore a11y-click-events-have-key-events a11y-no-static-element-interactions -->
    <div class="modal-overlay" on:click={() => showEditPopup = false}>
      <!-- svelte-ignore a11y-click-events-have-key-events a11y-no-static-element-interactions -->
      <div class="modal" on:click|stopPropagation>
        <h3>Edit Song Info</h3>
        <div class="modal-field">
          <label for="edit-artist">Artist</label>
          <input id="edit-artist" type="text" bind:value={editArtist} placeholder="Artist name" on:keydown={handleEditKeydown} />
        </div>
        <div class="modal-field">
          <label for="edit-title">Title</label>
          <input id="edit-title" type="text" bind:value={editTitle} placeholder="Song title" on:keydown={handleEditKeydown} />
        </div>
        <div class="modal-field">
          <label for="edit-language">Language</label>
          <select id="edit-language" bind:value={editLanguage}>
            <option value="" disabled>Select language…</option>
            {#each SUPPORTED_LANGUAGES as lang}
              <option value={lang.code}>{lang.label}</option>
            {/each}
          </select>
        </div>
        <div class="modal-field">
          <label for="edit-language2">Language 2 (optional)</label>
          <select id="edit-language2" bind:value={editLanguage2}>
            <option value="">None</option>
            {#each SUPPORTED_LANGUAGES.filter(l => l.code !== editLanguage) as lang}
              <option value={lang.code}>{lang.label}</option>
            {/each}
          </select>
        </div>
        <div class="modal-field">
          <label for="edit-genre">Genre</label>
          <input id="edit-genre" type="text" bind:value={editGenre} placeholder="e.g. Pop, Rock, Jazz (optional)" />
        </div>
        <div class="modal-field">
          <label for="edit-year">Year</label>
          <input id="edit-year" type="text" bind:value={editYear} placeholder="e.g. 2000 (optional)" />
        </div>
        <div class="modal-field">
          <label for="edit-edition">Edition</label>
          <input id="edit-edition" type="text" bind:value={editEdition} placeholder="e.g. SingStar PopHit (optional)" />
        </div>
        <div class="modal-field">
          <label for="edit-creator">Creator</label>
          <input id="edit-creator" type="text" bind:value={editCreator} placeholder="Your name or nickname" />
        </div>
        <div class="modal-actions">
          <button class="btn btn-secondary" on:click={() => showEditPopup = false}>Cancel</button>
          <button class="btn btn-primary" on:click={saveMetadata} disabled={saving}>
            {saving ? 'Saving...' : '💾 Save'}
          </button>
        </div>
      </div>
    </div>
  {/if}
</div>

{#if toastVisible}
  <div class="download-toast">{toastMessage}</div>
{/if}

<style>
  .step-content {
    
  }

  h2 { color: #4fc3f7; margin-bottom: 1rem; }
  h3 { color: #aaa; margin: 0; font-size: 0.95rem; }

  .summary-card {
    background: #1a1a2e;
    border: 1px solid #333;
    border-radius: 8px;
    padding: 1rem;
  }

  .summary-card h3 { margin-bottom: 0.75rem; }

  .summary-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 0.75rem;
  }
  .summary-header h3 { margin-bottom: 0; }

  .edit-btn {
    background: none;
    border: 1px solid #555;
    border-radius: 6px;
    color: #aaa;
    cursor: pointer;
    padding: 0.2rem 0.5rem;
    font-size: 0.8rem;
    transition: all 0.15s;
  }
  .edit-btn:hover {
    border-color: #4fc3f7;
    color: #4fc3f7;
  }

  .summary-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 0.5rem 1.5rem;
  }

  .summary-item {
    text-align: left;
  }

  .summary-item.wide {
    grid-column: 1 / -1;
  }

  .label {
    display: block;
    color: #666;
    font-size: 0.75rem;
    text-transform: uppercase;
  }

  .value {
    display: block;
    color: #4fc3f7;
    font-size: 1rem;
    font-weight: 600;
  }

  .download-section {
    margin-top: 1.5rem;
  }

  .download-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 0.75rem;
  }

  .download-all {
    font-size: 0.9rem;
    padding: 0.5rem 1.25rem;
  }

  .download-header-buttons {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 0.5rem;
  }

  .download-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 0.75rem;
  }

  .download-btn {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.3rem;
    padding: 1.25rem 0.5rem;
    border: 1px solid #444;
    border-radius: 8px;
    background: #1a1a2e;
    color: #ccc;
    cursor: pointer;
    transition: all 0.2s;
  }

  .download-btn:hover:not(:disabled) {
    border-color: #4fc3f7;
    background: #1a2e4a;
  }

  .download-btn:disabled {
    opacity: 0.35;
    cursor: not-allowed;
  }

  .file-icon { font-size: 2rem; }
  .file-name { font-weight: 600; font-size: 0.9rem; }
  .file-desc { font-size: 0.7rem; color: #666; text-align: center; }

  .actions {
    margin-top: 2rem;
    text-align: center;
  }

  .btn {
    padding: 0.6rem 1.5rem;
    border: none;
    border-radius: 8px;
    font-size: 0.9rem;
    cursor: pointer;
    transition: all 0.15s;
  }

  .btn-secondary {
    background: #333;
    color: #ccc;
    border: 1px solid #555;
  }
  .btn-secondary:hover { background: #444; }

  .btn-primary {
    background: #238636;
    color: #fff;
  }
  .btn-primary:hover { background: #2ea043; }

  .no-result {
    color: #666;
    text-align: center;
    padding: 2rem;
  }

  .info-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    background: #2a2a1a;
    border: 1px solid #f9a825;
    border-radius: 8px;
    padding: 0.65rem 1rem;
    margin-bottom: 1rem;
    color: #fdd835;
    font-size: 0.85rem;
  }

  .link-btn {
    background: none;
    border: 1px solid #f9a825;
    border-radius: 6px;
    color: #fdd835;
    cursor: pointer;
    padding: 0.3rem 0.75rem;
    font-size: 0.8rem;
    white-space: nowrap;
    transition: all 0.15s;
  }
  .link-btn:hover {
    background: #3a3a2a;
    border-color: #fdd835;
  }


  /* Modal overlay & popup */
  .modal-overlay {
    position: fixed;
    top: 0; left: 0; right: 0; bottom: 0;
    background: rgba(0, 0, 0, 0.6);
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 1000;
  }

  .modal {
    background: #1a1a2e;
    border: 1px solid #444;
    border-radius: 12px;
    padding: 1.5rem;
    width: 360px;
    max-width: 90vw;
  }

  .modal h3 {
    color: #4fc3f7;
    margin: 0 0 1rem;
  }

  .modal-field {
    margin-bottom: 0.75rem;
  }

  .modal-field label {
    display: block;
    color: #888;
    font-size: 0.75rem;
    text-transform: uppercase;
    margin-bottom: 0.25rem;
  }

  .modal-field input, .modal-field select {
    width: 100%;
    padding: 0.5rem 0.75rem;
    border: 1px solid #555;
    border-radius: 6px;
    background: #111;
    color: #eee;
    font-size: 0.95rem;
    box-sizing: border-box;
  }
  .modal-field input:focus, .modal-field select:focus {
    outline: none;
    border-color: #4fc3f7;
  }

  .modal-actions {
    display: flex;
    justify-content: flex-end;
    gap: 0.5rem;
    margin-top: 1rem;
  }

  /* ── Song Assets card ─────────────────────── */
  .assets-card {
    background: #1a1a2e;
    border: 1px solid #333;
    border-radius: 8px;
    padding: 1rem;
    margin-top: 1rem;
  }

  .assets-card h3 {
    margin-bottom: 0.85rem;
  }

  .assets-grid {
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
  }

  .asset-row {
    display: flex;
    align-items: flex-start;
    gap: 0.75rem;
    border-top: 1px solid #333;
  }

  .asset-row-video {
    align-items: flex-start;
    padding-top: 10px;
  }

  .asset-label {
    width: 80px;
    flex-shrink: 0;
    color: #888;
    font-size: 0.8rem;
    text-transform: uppercase;
    padding-top: 0.6rem;
    margin-right: 15px;
  }

  .asset-dropzone {
    flex: 1;
    display: flex;
    gap: 0.5rem;
    align-items: center;
    border: 1px dashed #444;
    border-radius: 8px;
    padding: 0.65rem 1rem;
    cursor: pointer;
    transition: border-color 0.15s;
    min-height: 52px;
  }
  .asset-dropzone:hover, .asset-dropzone.uploading {
    border-color: #4fc3f7;
  }

  .dropzone-icon { font-size: 1.4rem; }
  .dropzone-hint { font-size: 0.78rem; color: #777; line-height: 1.3; }

  .asset-preview {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    flex: 1;
  }

  .asset-thumb-col {
    width: 120px;
    flex-shrink: 0;
    display: flex;
    align-items: center;
  }

  .asset-thumb {
    width: 64px;
    height: 64px;
    object-fit: cover;
    border-radius: 6px;
    border: 1px solid #444;
  }
  .asset-thumb-bg {
    width: 114px;
    height: 64px;
  }

  .asset-preview-actions {
    display: flex;
    gap: 0.4rem;
  }

  .asset-action-btn {
    background: #21262d;
    border: 1px solid #444;
    border-radius: 6px;
    color: #ccc;
    cursor: pointer;
    padding: 0.25rem 0.6rem;
    font-size: 0.78rem;
    transition: all 0.15s;
    text-decoration: none;
    display: inline-flex;
    align-items: center;
  }
  .asset-action-btn:hover { background: #30363d; }
  .asset-action-btn.danger { color: #f44; border-color: #633; }
  .asset-action-btn.danger:hover { background: #3a1a1a; }

  .video-inputs {
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
    flex: 1;
  }

  .video-input-row {
    display: flex;
    width: 100%;
  }

  .video-gap-row {
    display: flex;
    gap: 0.5rem;
    align-items: center;
  }

  .video-gap-label {
    font-size: 0.78rem;
    color: #777;
    white-space: nowrap;
  }

  .export-location {
    flex-basis: 100%;
    font-size: 0.75rem;
    color: #888;
    text-align: right;
    overflow-wrap: anywhere;
  }

  .video-gap-hint {
    margin: 0;
    font-size: 0.72rem;
    color: #777;
  }

  .video-filename-input {
    flex: 1;
    padding: 0.45rem 0.65rem;
    border: 1px solid #444;
    border-radius: 6px;
    background: #111;
    color: #eee;
    font-size: 0.88rem;
    width: 100%;
  }
  .video-filename-input:focus { outline: none; border-color: #4fc3f7; }

  .video-gap-input {
    width: 72px;
    padding: 0.45rem 0.5rem;
    border: 1px solid #444;
    border-radius: 6px;
    background: #111;
    color: #eee;
    font-size: 0.88rem;
  }
  .video-gap-input:focus { outline: none; border-color: #4fc3f7; }

  .asset-save-btn {
    background: #238636;
    border: none;
    border-radius: 6px;
    color: #fff;
    cursor: pointer;
    padding: 0.45rem 0.9rem;
    font-size: 0.85rem;
    transition: background 0.15s;
    white-space: nowrap;
  }
  .asset-save-btn:hover:not(:disabled) { background: #2ea043; }
  .asset-save-btn:disabled { opacity: 0.5; cursor: default; }
  .link-btn {
    background: none;
    border: none;
    color: #58a6ff;
    cursor: pointer;
    padding: 0;
    font-size: inherit;
    text-decoration: underline;
  }
  .link-btn:hover { color: #79c0ff; }
  .audio-format { flex-direction: row; align-items: center; gap: 14px; flex-wrap: wrap; }
  .audio-format label { display: flex; align-items: center; gap: 4px; cursor: pointer; font-size: 0.85rem; }

  .asset-include {
    display: flex;
    align-items: center;
    gap: 0.3rem;
    font-size: 0.78rem;
    color: #888;
    cursor: pointer;
    white-space: nowrap;
    margin-left: auto;
    padding-top: 10px;
    align-self: flex-start;
  }
  .asset-include input { cursor: pointer; }
  .zip-option input[type="checkbox"] {
    accent-color: #58a6ff;
    cursor: pointer;
  }
  .asset-value {
    font-size: 0.88rem;
    color: #ccc;
    word-break: break-all;
  }

  /* ── Crop modal ───────────────────────────── */
  .crop-modal {
    width: auto;
    max-width: none;
  }

  .crop-hint {
    color: #666;
    font-size: 0.78rem;
    margin: 0.25rem 0 0.75rem;
    text-align: center;
  }

  .crop-canvas {
    display: block;
    cursor: grab;
    border-radius: 4px;
    border: 1px solid #333;
  }
  .crop-canvas:active { cursor: grabbing; }

  .download-toast {
    position: fixed;
    bottom: 28px;
    right: 28px;
    background: #1a1a2e;
    border: 1px solid #4fc3f7;
    color: #4fc3f7;
    padding: 10px 18px;
    border-radius: 8px;
    font-size: 0.9rem;
    font-weight: 500;
    z-index: 9999;
    box-shadow: 0 4px 20px rgba(0,0,0,0.5);
    pointer-events: none;
    animation: toast-in 0.2s ease;
  }

  @keyframes toast-in {
    from { opacity: 0; transform: translateY(10px); }
    to   { opacity: 1; transform: translateY(0); }
  }
  .save-location { display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; margin: 0.25rem 0 0.25rem; }
  .save-location-label { color: #aaa; font-size: 0.85rem; }
  .save-location-path {
    flex: 1; min-width: 12rem; padding: 0.35rem 0.6rem; background: #0d1117; border: 1px solid #30363d; border-radius: 6px;
    color: #e0e0e0; font-size: 0.82rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; direction: rtl;
    text-align: left;
  }
  .btn-small { padding: 0.35rem 0.8rem; font-size: 0.82rem; }
  .save-location-hint { margin: 0 0 0.9rem; color: #888; font-size: 0.78rem; line-height: 1.4; }
</style>
