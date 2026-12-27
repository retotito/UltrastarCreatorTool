# Features

> **Status:** Current · **Last updated:** 2026-11-06

What the app can do, in full. The short version is in the [README](../../README.md).

## AI Pipeline
- **Vocal separation** — Demucs v4, or optionally Mel-Band RoFormer, which is slower but much cleaner where voices overlap
- **Forced alignment** — aligns your lyrics directly to the vocals, in every script, with a model tuned for singing
- **Notes** — a note model (GAME) and neural pitch detection (FCPE) find each syllable's pitch; octave errors are checked against repeated lines
- **Sung like by hand** — notes start on the sung vowel, long notes keep their length, melodies within a syllable become `~` notes
- **Syllables** — split as they are sung, for each language and line by line in two-language songs
- **BPM detection** — automatic tempo analysis with beat-phase alignment
- **Lyrics from several sources** — published lyrics (LRCLIB), Whisper on the vocals, or a YouTube video's subtitles
- **Keys in the lyrics step** — ⌥F / ⌥V / ⇧⌥V (Alt on Windows) play and pause the full mix, vocals and cleaned vocals while typing, one at a time; ⌘F (Ctrl+F) or 🔍 searches the text field used last
- **One-click generation** — audio → Ultrastar format in minutes, with real progress

## Piano Roll Editor
- **Full note editing** — move, resize, split, merge, delete notes
- **Duets** — two singers, shown together, edited one at a time (D switches); notes can be moved or linked between them, and tools act on the singer you edit
- **Golden, rap, golden rap and freestyle notes** — each with its own look
- **Warnings** — notes overlapping within a singer, line breaks inside a note and notes without text are marked, with a button that goes through them
- **Set START and END** — where the game starts and stops playing
- **Find** (Ctrl/Cmd+F) — search for a syllable
- **Toolbar layout** — hide the tools you don't need on small screens
- **Grid alignment** (Ctrl+B) — snap the entire beat grid to match the audio
- **GAP adjustment** (Ctrl+G) — click any grid line to set the GAP position
- **BPM tapper** — tap the beat in a modal (click or press Enter) to measure BPM; shows live BPM with apply buttons for 1×–8× multipliers; play/pause and jump-to-GAP controls included; metronome muted while tapper is open
- **Text editor** — edit raw Ultrastar content with live preview
- **Saving** — every change is saved about 2 seconds after you make it, and right away when you go home or close the window (the window waits up to 4 seconds for that save). Cmd+Q on the Mac quits without waiting, so only a change from the last 2 seconds can be lost
- **Session notes** — jot down reminders while editing; saved automatically per session and restored next time you open the editor
- **Flag markers** — place green marker lines anywhere on the canvas (right-click → Add Flag); drag, nudge ±1 beat, or delete via right-click; shown as green ticks on the scrollbar; persisted per session
- **Custom scrollbar** — fully custom div-based slider; the handle tracks the canvas center beat so zooming in/out never moves it; playhead and flag ticks align perfectly with no browser-offset math
- **Select all** (Ctrl+A) — select all notes for bulk move
- **Undo/Redo** — full snapshot history (notes, BPM, GAP, downbeat offset, headers)
- **Waveform display** — smooth high-resolution waveform (750 peaks/sec) showing full-mix or vocal track alongside notes
- **Downbeat alignment** — independent measure grid offset stored as `#DOWNBEATOFFSET` header
- **Metronome** — accent clicks aligned to the downbeat for timing reference
- **Extra headers** — YOUTUBE, COVER, GENRE and other Ultrastar tags
- **Context menus** — right-click on notes or empty space for quick actions

## Playback & Audio
- **Sing-along mode** — use your microphone to sing along with the song in real time, see your pitch trail overlaid on the notes for realistic editing
- **Difficulty** — Easy (±2), Medium (±1) or Hard (exact) semitones, octave-invariant, as in UltraStar Deluxe and UltrastarDJ; one choice for the mic, one for the vocal trace
- **Pitch line** — precomputes an offline full-song pitch analysis of the vocal audio and draws it as thin continuous dots across the entire canvas (behind all other overlays); toggled on/off with a dedicated button; useful for a quick global pitch overview without running the vocal trace in real time
- **Vocal trace** — automatically runs the separated vocal audio through the same pitch detector as the mic; draws a pink trail behind the notes so you can see exactly where the vocals land and align notes by eye. Right-click a pink frame to insert a note at the exact position and pitch (snapped to grid). Toggle with **V**.
- **Mic device selection** — choose from available microphones with volume gain control
- **Mic calibration** — the ⏱ button measures how late your voice reaches the editor (a tone played and heard 5 times), so your sung blocks line up with the notes; kept per speaker and mic, or set by hand
- **Active mode badge** — pulsing red MIC / pink VOCAL indicator on the canvas when recording
- **MIDI pitch playback** — hear synthesized pitches during playback (triangle wave)
- **Vocal mute toggle** — isolate MIDI pitches or hear both
- **Audio scrub** — drag the playhead to hear frozen audio grains at any position
- **Drag pitch preview** — hear the pitch while moving notes

## Loop & Navigation
- **Loop regions** — Shift+drag on the time ruler to set a loop, with draggable handles
- **Playhead scrub** — drag the playhead handle with audio + MIDI preview
- **Page / Scroll / Line** (keys 1 / 2 / 3) — a dropdown for how the view follows the playhead. Page jumps a screen at a time, Scroll moves the notes past a still playhead. Line is a preview of how the song looks in the game: it always shows the line at the playhead (playing, paused or stopped), from its first to its last note, fitted to the full width with 40 pixels of space on both sides; as in UltraStar Deluxe, a line stays until the next line break and the next line appears at its break, so you see where each break sits in a pause. The toolbar and the dropdown turn green there. Only the pitch can be changed: a click on a note plays its pitch, and ↑/↓ change it by 1 (Shift: 12). ←/→ go to the line before or after (Shift: 1 s), Space plays, L or the loop button loops the line (from up to 1 s before its first note; the loop moves along with ←/→), a click or the scrollbar moves the playhead, dragging the playhead scrubs (the line stays still until you let go), and a counter shows "Line 12 / 48". Esc, 1 or a double-click goes back to editing at the same spot with your zoom from before
- **Lyrics strip in Line** — at the very top of the window, in place of the step bar while Line is on: the current line (each syllable fills blue as it's sung) and the next line greyed out below. A blue lead-in bar is timed as in UltraStar Deluxe: it shows from the line break when more than 8 beats lie before the first note, and slides from the left until it touches the first word at the first note (a wait over 40 beats: it waits at the left until 40 beats before)
- **Smart cursors** — move/resize indicators when hovering over notes
- **Keyboard shortcuts** — Space (play/pause), L (loop), Escape (clear loop/deselect)
  - **←/→** — seek −5s/+5s (no selection), or move selected note(s) ±1 beat
  - **Shift+←/→** — seek −1s/+1s (no selection), or move selected note(s) ±4 beats
  - **↑/↓** — shift selected note(s) pitch ±1 semitone
  - **Shift+↑/↓** — shift selected note(s) pitch ±1 octave

## Project Management
- **Project launcher** — create, open, rename, and delete song projects
- **Session persistence** — projects survive server restarts
- **Import** — existing charts with their duets, video link and notes kept; USDB's pitches are converted automatically
- **Open song folder** (desktop app) — pick a song's folder from your collection; the app finds the `.txt` and the audio, vocals, instrumental, cover and video its headers name (`services/song_folder.py`). A folder with several `.txt` files asks which one. The picker starts where the last song folder was
- **YouTube link** — instead of uploading a file: audio, artist, title and language come from the video. With a full mix already there, a link replaces it (`services/mix_replacement.py`): the old mix goes only once the new one is ready; vocals, instrumental, notes and lyrics stay
- **Download audio in Step 1** — full mix, vocals and instrumental, in the export's audio format

## Export
- **Song Assets** — attach a cover image (480×480), background image (1920×1080), and video filename to the song; both images go through an interactive **crop tool** (pan + zoom) before upload
- **Asset headers** — `#COVER`, `#BACKGROUND`, `#VIDEO`, `#VIDEOGAP` are written into the Ultrastar `.txt` automatically whenever an asset is saved
- **Export to folder** — the **Save to** location (desktop app) is remembered; the app writes `Artist - Title/` in it with the `.txt`, audio, images and the extras you ticked, ready for a game
- **Save to song folder** — a song opened from its folder is saved back there by default: the `.txt` under its own name (the app keeps a copy of the original), plus ticked files the folder doesn't have yet. Audio, cover and video already there aren't written again, other files aren't touched, and the `.txt` keeps naming them (a USDB `#VIDEO:v=…` stays). If another program changed the `.txt` meanwhile, the app asks before replacing it
- **Audio format** — MP3 (plays in every game) or OGG (Ogg Vorbis, recommended by UltraStar Play and Melody Mania) for the full mix, vocals and instrumental; the `.txt`'s `#MP3`, `#VOCALS` and `#INSTRUMENTAL` name the chosen files. The choice is remembered; the USDB `.txt` always says `.mp3`
- **USDB `.txt`** — for uploading to [USDB](https://usdb.animux.de): Windows line endings, `#VIDEO:v=<YouTube id>`, pitches relative to C4
- **Video** — download the song's YouTube video (up to 1080p), on its own or in the song folder
- **ZIP** — the same files as the folder, in one file to pass on
- **Ultrastar .txt** — the format's conventions, for the game
- **MIDI export** — pitch data as MIDI file
- **Processing summary** — detailed report of the AI pipeline

## Languages

Lyrics transcription and song generation work in the 97 languages Whisper supports.
