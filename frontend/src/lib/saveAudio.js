/**
 * Saving one audio file of the song (Step 1 and the export step): with the system's dialog in the app, as a download
 * in a browser. The format (MP3 or OGG) and the last folder are the export step's, remembered for all songs.
 */
import { save as saveDialog } from '@tauri-apps/plugin-dialog';
import { exportToFile, getExportAudioUrl, inTauriApp } from '../services/api.js';

export const AUDIO_FORMAT_KEY = 'export_audio_format';
export const EXPORT_FOLDER_KEY = 'export_folder';
const SUFFIXES = { original: '', vocals: ' [VOC]', instrumental: ' [INSTR]', edited: ' [Edited Vocals]' };

function stored(key) {
  try { return localStorage.getItem(key) || ''; } catch { return ''; /* no storage */ }
}

export const savedAudioFormat = () => (stored(AUDIO_FORMAT_KEY) === 'ogg' ? 'ogg' : 'mp3');

/** "Artist - Title" without characters file systems forbid, as the backend's safe_filename. */
export function songBaseName(artist, title) {
  const names = [artist, title].map(name => (name || '').trim()).filter(Boolean);
  return (names.join(' - ') || 'Untitled Song').replace(/[\\/:*?"<>|]/g, '').trim();
}

export const audioFileName = (base, kind, format) => `${base}${SUFFIXES[kind]}.${format}`;

/**
 * `kind`: original, vocals, edited, instrumental. `onBusy(name)` is called when the file starts being written.
 * Returns { name, path?, folder? }, or null when the dialog was cancelled. Throws what went wrong.
 */
export async function saveSongAudio({ sessionId, kind, base, format = savedAudioFormat(), startFolder = stored(EXPORT_FOLDER_KEY), onBusy = () => {} }) {
  const name = audioFileName(base, kind, format);
  if (inTauriApp) {
    const path = await saveDialog({ defaultPath: startFolder ? `${startFolder}${startFolder.includes('\\') ? '\\' : '/'}${name}` : name });
    if (!path) return null;
    onBusy(name);
    const only = Object.fromEntries(['original', 'vocals', 'edited', 'instrumental', 'summary', 'midi', 'video'].map(k => [k, k === kind]));
    await exportToFile(sessionId, kind, path, only, format);
    const folder = path.slice(0, Math.max(path.lastIndexOf('/'), path.lastIndexOf('\\')));
    try { localStorage.setItem(EXPORT_FOLDER_KEY, folder); } catch { /* no storage */ }
    return { name, path, folder };
  }
  onBusy(name);
  const response = await fetch(getExportAudioUrl(sessionId, kind, format));
  if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || `Couldn't download ${name}`);
  const a = document.createElement('a');
  a.href = URL.createObjectURL(await response.blob());
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(a.href);
  return { name };
}
