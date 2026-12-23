# Changelog

All notable changes to Ultrastar Creator Tool. Newest first.

## 5.0.5 (2026-12-23)

### ✨ New
- **Keys for the sound in the editor**: 6 plays the vocals, 7 the edited vocals, 8 the full mix, and B switches
  between the vocals and the full mix, also while the song plays. The buttons explain in their tips what you hear
- **Replace the full mix from YouTube**: the YouTube field in Step 1 stays there when the song has a full mix, with the
  song's link in it. Another link replaces the mix, after a question; the old one is kept until the new one is ready
- **Download the audio in Step 1**: the full mix, vocals and instrumental each have a Download button, also before there
  are any notes. They are saved as MP3 or OGG, as chosen in the export step
- **Play the audio while you edit the lyrics**: ⌥F (Alt+F on Windows) starts and pauses the full mix, ⌥V the vocals and
  ⇧⌥V the cleaned vocals, also while you type. Starting one pauses the others
- **Search in the lyrics**: ⌘F (Ctrl+F) or the 🔍 button searches the text you're in. Enter goes to the next place,
  Shift+Enter to the one before
- **Calibrate the mic**: the ⏱ button next to Mic measures how late your voice reaches the editor (speakers, mic,
  Bluetooth). Your sung blocks then line up with the notes instead of coming late. The result is kept for each
  speaker and mic, and can also be set by hand

### 🔧 Improved
- **Help & Shortcuts window easier to read**: one shortcut per line with the keys lined up, in boxes by topic, and a
  new Sound box for the keys 6 to 0
- **Singing along works like UltraStar**: Easy now counts ±2 semitones, Medium ±1 and Hard only the exact note, as in
  UltraStar Deluxe and UltrastarDJ (before ±3, ±2, ±1). Your sung fill grows smoothly beat by beat, wrong parts show in
  red at the pitch you sang, and pauses stay open. While you sing, the playhead moves with the front of
  your fill, by the mic delay
- **Difficulty for the vocal trace**: the pink trace from the vocals has its own Easy / Medium / Hard choice next to its
  button (before always ±1). Changing it recolours the trace at once
- **Lyrics from the vocals come in song lines**: Whisper's text had very long lines (up to 47 words). A new line now
  starts where the singer pauses, and lines of more than 10 words are split
- **Your name as creator**: a new song's Creator field is empty instead of "Ultrastar Creator Tool". The name you type
  there (Edit Song, in the export step) is kept and filled in for your next songs, also for imported songs without a
  creator. An imported song that has one keeps it

### 🐛 Fixed
- **Mic and Vocal tool areas grow with their buttons**: after singing or a vocal trace, the extra buttons no longer
  overlap or stick out of their box. Each group now has a light tint (green for the mic, pink for the vocal trace)
- **Toolbar groups easier to see**: the Pitch button has a light blue box, BPM, Tap, GAP, START and END sit in one
  frame, and the Speed and sound buttons (Vocals, Edited, Full Mix) are joined into one strip with the chosen one lit
- **The pink vocal trace came late where the pitch changes**: about 50 ms (two beats at 600 BPM), because it waited
  for the pitch to settle. It now looks a little ahead in the vocals, so it changes where the singer does. It also fills
  each note from its start to its end (it often began up to a beat late and ran past the end)
- **Y selects only the note**: a flag that was selected stayed selected too, so Delete and ←/→ went to the flag
- **Grid lines beside the notes after a BPM or GAP change**: the lines could stand up to half a beat next to the notes
  until the song was opened again. The notes themselves were right
- **MIDI, metronome and scrubbing after sleep, third round**: in 5.0.4 they could still stay silent after the Mac
  slept, until the song was opened again. A new sound engine kept playing into the sound output from before the sleep
  as long as any old one was still open. After a wake all sound engines are now closed first, and new ones are made
  once that's done, as when the song is opened again. Sound events go into the app log (`backend.log`, area AUDIO)

## 5.0.4 (2026-12-12)

### ✨ New
- **Line view, clearer and a bit more useful**: the toolbar and the view dropdown turn green, so you see at once that
  you're in the preview. A click on a note plays its pitch, and ↑/↓ change it (Shift: an octave)

### 🐛 Fixed
- **A note you add lands in its line**: a note added in the editor was saved at the end of the list, so in the
  song file it could come after a line break and fall into the wrong line in the game. The notes are now always saved
  in time order
- **Line breaks of new songs**: a new song could get a line break a beat inside the next line's first note, when that
  line started right after the one before. The break now sits at that note's start at the latest, and songs made
  before are corrected when they're opened
- **MIDI after sleep, second round**: MIDI notes could still stay silent after the Mac slept, for example when only
  the display or a dock went to sleep. Each Play now starts a fresh MIDI sound engine, a change of sound devices or a
  sound clock that stopped renews the sound engines, and a muted engine wakes up at the next click or key

## 5.0.3 (2026-12-09)

### ✨ New
- **Line view**: the Page / Scroll button is now a dropdown with a third choice, and the keys 1 / 2 / 3 switch
  between them. Line shows the song one line at a time, from its first to its last note. As in UltraStar Deluxe, the
  next line appears at its line break, so you see right away whether the line breaks sit well. It's a preview: ←/→ go
  line by line, Space plays, L loops the line, and Esc or a double-click brings you back to editing at the same spot
- **Lyrics in the Line view**: a strip at the top of the window shows the line being sung, filling blue as it goes, and
  the next line below. Before a line, a blue bar slides toward the first word, timed as in UltraStar Deluxe, so you see
  whether the singer gets a lead-in

### 🔧 Fixes
- After the computer was asleep, the note sounds (MIDI), the metronome and scrubbing could stay silent or play a few
  seconds late. The editor now notices the sleep and starts their sound fresh the next time they play

## 5.0.2 (2026-12-06)

### 📁 Song folders
- **Open Song Folder** on the home screen (desktop app): pick a song's folder from your collection, and the app finds
  the .txt, audio, vocals, cover and video in it. With several songs in one folder it asks which one; the picker starts
  where you were last time
- The export page has a **Save to** location. A song opened from its folder is saved back there: the .txt is replaced
  (the app keeps a copy of the original) and files the folder doesn't have yet are added; audio, cover, video and other
  files there stay as they are. Other songs go into a new "Artist - Title" folder at the location, which is remembered

### 💾 Saving
- A song's progress is saved safely: when the app saved it while it was still changing it (for example right when a
  song finished), the save failed and could leave a broken file, and the song was missing after a restart. Now a save
  writes a new file first and only replaces the old one when it's complete; a failed save keeps the last good state
- Editor changes are saved 2 seconds after you make them (before: up to 10 seconds), and right away when you go back
  to the home screen, close the window or install an update; before, a change from the last seconds could be lost
- Lyrics typed in Step 2 just before going home or closing the window, and the artist and title, are saved too
- An Undo is saved (only Redo was), and so is resetting the metronome downbeats
- A change made while a save is running is saved next: it used to wait for the next change
- No "Saving changes…" popup any more: it came with every save and blocked clicks while it was shown

### ⚠ Editor
- The ⚠ button that goes through possible mistakes (overlapping notes, line breaks inside a note, notes without text)
  is red: another button style made it grey

## 5.0.1 (2026-12-05)

### 🎵 OGG export
- The export page has an **Audio format** choice: MP3 or OGG (Ogg Vorbis, which UltraStar Play and Melody Mania
  recommend). The song folder, the ZIP and single saves use it, and the `.txt` names the `.ogg` files. Remembered for all
  songs; MP3 stays the default

### 🪟 Windows
- The log (`backend.log`) records everything again: on Windows it lost every line with a "→" and stopped completely at
  the first song name with ñ, á or other special characters

### 🔝 Window and hints
- The app window comes to the front when the app starts: after an update's restart it stayed behind other windows
- The export page's hints point to the right steps: edited vocals in the editor (Step 3), vocals extracted in Step 1

### 🎼 BPM and GAP changes
- Notes moved with the arrow keys (also all notes with Ctrl+A), pasted or changed by a tool no longer jump back when
  BPM or GAP is changed afterwards. Before, only notes moved with the mouse stayed where they were put

### ⚠ Warnings for probable mistakes
- Hovering a marked note says why it is marked; hovering the red dot explains it: no space after the syllable, the word
  continues in the next note

## 5.0.0 (2026-11-06)

### ❓ Help
- Help & Shortcuts has its own **Duet** group

### 🔄 Automatic updates
- At start the app checks for a newer release on GitHub and offers it with what's new: **Update now**, **Later** or
  **Skip this version**. Updates are signed, downloaded with progress, and restart the app; songs and models stay

### 💬 Messages you can see
- Errors and status messages appear at the top of the window instead of below the page, where they could be out of sight.
  Errors stay until closed; status messages go by themselves. The editor's "Save failed" was shown nowhere before

### ⚠ Warnings for probable mistakes
- The editor marks notes that overlap a note of the same singer, line breaks inside a note and notes without text: a red
  border and ⚠ on the note, a mark in the bottom bar, and a ⚠ button that goes through them. Two singers at the same time
  in a duet is normal and isn't marked
- The export step shows a banner. Exports aren't blocked; the USDB `.txt` asks once, because a reviewer reads it

### 📊 Real progress
- Generating shows what is really happening, step by step (it listed all steps at the start): tempo, pitch, aligning the
  lyrics and finding the notes, the last two with a real percentage
- Extracting vocals with Demucs shows a real percentage. A step that can't count shows a moving bar, never a made-up number

### 🎵 "Which song is this?" doesn't make you wait
- The names can be edited and confirmed while they are being checked online (it can take 20 s); a late result doesn't
  replace names you changed

### 📁 Choose where the song goes
- **Export to folder…**: pick a location with the system's dialog, starting at the last one; the app writes a folder
  "Artist - Title" with the `.txt`, audio, cover, background and the ticked extras, ready for a game. It asks before
  replacing a folder. Large files no longer pass through memory. It replaces "All Files Individual"; the ZIP stays
- The ZIP and single files (`.txt`, USDB `.txt`, video, audio…) open the system's save dialog in the app
- File names are safe on every system ("AC/DC" no longer makes a subfolder) and match the `.txt`'s headers; the instrumental
  is always an `.mp3`, as its header says. Vocals and instrumental are named `[VOC]` and `[INSTR]`, as the format suggests
- The backend only accepts connections from this computer

### 📤 USDB-ready .txt
- The downloaded `.txt` follows the format and USDB's charts: Windows line endings, typographic apostrophes (’), YASS-style
  line breaks, `#MP3`/`#VOCALS` pointing to `.mp3`, no duplicate or unknown headers, USDB's header order
- **Pitches are written as the format wants them (0 = C4).** They were MIDI numbers, which tools that play the notes
  (Tune Studio, USDB Syncer) read as 5 octaves too high. The editor still shows and edits the same notes
- **New download "USDB .txt"**: for uploading, with `#VIDEO:v=<YouTube id>`, which is how USDB Syncer finds the exact video.
  The normal `.txt` keeps the video's file name for playing in the game
- Mid-word syllables no longer get a `-` on download ("gon" + "na ", as in USDB's charts); the `-` was shown in the lyrics.
  Imports and downloads remove it from charts made with older versions; `-` in the lyrics ("three-wheeler") stays
- Note texts are cleaned in the editor and on download: odd spaces and invisible characters that can come in with pasted
  lyrics. `~-` no longer happens
- The `.txt` in the ZIP is now the same file as the single download; before it missed most of this
- Downloading the `.txt` of a song with a character like `’` in its title no longer fails
- Re-importing a downloaded `.txt` no longer stores a blank line after every line; downloads drop blank lines anyway

### 🎛️ Toolbar layout
- New 🎛️ button at the top right in the editor: tick off toolbar controls you don't need, one by one, for small
  screens. Shortcuts keep working, a tool in use stays visible, and a duet song always shows Duet

### ⏱ START and video
- **START** in the editor's toolbar, next to END: click where the game should start playing, to skip an intro
  (`#START`). Refused after the first note, because notes before it score nothing in the game; a warning shows if
  notes later end up before it. `#START` also stays in the downloaded .txt now; before it was dropped
- Importing a chart keeps its `#VIDEO` file, `#VIDEOGAP` and YouTube link (`#YOUTUBE` or USDB's `v=`); before they were
  removed unless the mix was downloaded in the import
- Export step: a hint at Video GAP, 0 if the audio comes from this video
- **Export the video**: with a YouTube link, the 🎬 Video button downloads it (H.264, up to 1080p), and the Include
  checkbox puts it in the ZIP and "All Files Individual", with `#VIDEO` in the `.txt`

### 🪟 Windows
- The installer includes ffmpeg again (the CI build put it on PATH in a form Windows doesn't read; the build now
  stops if ffmpeg is missing)
- Models in the Hugging Face cache open on Windows 11 with Developer Mode: the cache's symlinks, which Windows
  refuses to follow ("WinError 448 ... untrusted mount point", WhisperX "model.bin is 0 bytes"), are replaced at
  startup with hard links to the same file, and new downloads are stored without symlinks. Nothing is downloaded
  again

### 🔊 Audio players
- The audio server answers every request with the same file's bytes and handles "last bytes" ranges; before, a
  request without a range got a converted MP3 while ranges got the WAV (found while testing a Linux build, which
  isn't released for now)
- Space ignores key repeats and a second press within 150 ms (one press could start and at once pause playback)
- MIDI notes end on time when the playhead lags: a note's end is set on the audio clock when it starts
- The editor's waveform for the full mix is loaded in advance again (it asked for an audio type that doesn't exist)

### 🗄 Storage manager
- Lists the newer models and tools too: lyrics aligner + FCPE, GAME, RoFormer, yt-dlp and QuickJS, other
  languages' alignment models, and leftovers (original downloads, stock MMS aligner, Tune Studio's note correctors),
  each with what it is used for and whether the app uses it
- Model sizes are right: files in the Hugging Face cache were counted twice

### ⭐ Golden rap notes
- Golden rap notes (`G`, a rap note with the golden bonus) are kept when a chart is opened or imported; before,
  they disappeared. New type **G Golden Rap** in the right-click menu (orange with a gold border)
- Imports also keep standard rap (`R`) and freestyle (`F`) notes in the session's timings

### 🎤 Duets
- Duet charts (`P1`/`P2`) keep both singers' parts when opened in the editor and saved; before, both parts were
  mixed into one. Notes sung together are read as one note. Headers `#P1`/`#P2` and `#DUETSINGERP1`/`P2`
- Importing a duet shows "Duet · name & name" (names from `#P1`/`#P2`, older headers or USDB's `#VIDEO`); duet
  sessions have a 🎤 Duet badge in the recent sessions list
- Import: the full mix can come from YouTube. The mix card takes a link, filled in from the chart's video
  (`#VIDEO:v=…` as in USDB charts, or `#YOUTUBE`); **⬇ Download** gets the audio in the same busy window as Step 1
  (progress, Cancel), then Import Song uses it
- **Duet 🎤** button in the editor: make a song a duet and name the singers, rename them, or go back to a
  solo chart keeping one singer. The singers' chips choose who you edit: their notes are drawn on top and clicked
  first, the other singer's are faint and dashed, notes sung by both have a second border
- Right-click in a duet: **Move to** / **Link with** the other singer, **Unlink**, **Only** one singer, **Select all**
  of a singer's notes. Refused where the singer already has a note (no overlapping notes within a singer)
- Only the singer you edit ("Editing:" chips, **D** switches) can be clicked, selected and changed; the other
  singer's notes are only shown. Notes sung by both change for both
- Line breaks in a duet are shared, unless a singer needs their own: a new break inside the other singer's note is
  only for the singer you edit; right-click a break for **For both singers** / **Only for …**. Shared breaks red,
  a singer's own in their colour
- In a duet the tools act on the singer you edit: AI regenerate (loop, cleanup section, segment recording) and
  Analyze 5s replace only their notes, Join only joins their notes, the vibrato tool keeps linked notes linked, mic
  sing-along and vocal trace compare with their notes. **MIDI** has a *Both* / *only [singer]* toggle
- The editor's pitch range fits the song (its notes ± half an octave, at least two octaves) instead of always
  showing at least C2–C6, which left octaves empty
- Imported charts with relative pitches (USDB: C4 = 0) are moved up to the app's MIDI pitches (C4 = 60), so they
  match the pitch line at once instead of sitting 5 octaves too low
- **Cmd/Ctrl+A** in a duet asks which notes to select: the singer you edit, the other singer, the synced notes
  (each note once, so moving everything moves synced notes only once)
- Generating a duet song again warns that the new chart is a solo chart and the singer assignment is lost
- Bottom bar: a note lane shows where the notes are (a duet: singer 1's row and singer 2's, notes sung by both in
  both); line break marks only in the top half, in a duet coloured like the editor's and only the edited singer's
- A BPM or GAP change keeps golden and freestyle notes (they became normal notes when the chart was rebuilt from
  its timings), and in a duet keeps each note's singer

### 🎹 Editor after regenerating
- After generating, the editor is set up for checking the result: MIDI on, playing the vocals the chart was made
  from (the cleaned vocal if you generated from it). Metronome, speed, playhead, scroll and zoom go back to their
  defaults (mic, waveform height, notes and flags are kept)
- MIDI notes no longer stay silent when MIDI was already on when the editor opened
- 🔍 button at the top right of the editor opens the syllable search; Ctrl+F now works on Windows too

### 🛟 Own model copy
- The lyrics aligner and the FCPE pitch model are now downloaded from an unchanged copy on Hugging Face
  ([Retotito/ultrastar-models](https://huggingface.co/Retotito/ultrastar-models)), checked file by file, so the app
  doesn't depend on the original repositories staying online. Already downloaded models are kept

### ▶ YouTube link in Step 1
- Paste a YouTube link instead of uploading a file: the app shows the video, downloads its audio as the full mix and
  fills in artist, title and (when YouTube knows it) the language for Step 2; the link is written as `#YOUTUBE`
- The download tools (yt-dlp, QuickJS) are downloaded on first use and updated automatically when YouTube changes
- One step: paste the link and press **⬇ Download**. Uploads and downloads both show a blocking window with a
  spinner and **Cancel**, then "Which song is this?"; the card shows the file as "Artist - Title"

### 🎯 Lyrics timing without hallucinated notes
- **Forced alignment of your lyrics**: syllable timing now comes from aligning the lyrics you confirmed directly to
  the vocals, instead of matching Whisper's transcript. Words Whisper didn't hear no longer get guessed positions.
  On six test songs, misplaced syllables (> 0.5 s off) dropped from 57 % to 7 %.
- Uses [Tune Studio](https://github.com/ZerNico/tunestudio)'s singing-tuned aligner (new ~1.2 GB download in setup,
  non-commercial licence)
- Generating works without running "Generate Lyrics from Vocals" first; segment re-generation no longer runs Whisper
- Previous behaviour available with `ULTRASTAR_ALIGNMENT_ENGINE=legacy`
- Works for lyrics in every script (Cyrillic, Greek, Arabic, Chinese, Japanese, …) via uroman

### 🎵 "Which song is this?"
- After an upload (full mix or vocals) or a YouTube download, a window proposes artist and title to check, correct
  or swap. The proposal is checked online in the background, so "Title - Artist" file names and wrong tags are
  recognised. Confirming names the audio file "Artist - Title". Step 2 searches the lyrics only with confirmed
  names (they can be changed later in Step 2)
- The window also asks for the song's language and, for songs sung in two languages, an optional second one.
  Both are written as English names (`#LANGUAGE:English, German`), as the UltraStar format wants; Step 2 has the
  same two fields, and imported charts with two languages keep both
- Step 4's "Edit song info" has dropdowns for language and an optional second language (it used to save the
  typed name instead of the code). In the editor's text view, changing `#ARTIST`, `#TITLE` or `#LANGUAGE` and
  pressing "Apply Changes" now saves them like everywhere else (before, they were ignored)
- With two languages, Whisper (Vocals tab) transcribes every passage in its own language instead of translating
  the second language into the first; this takes about twice as long

### 📝 New Step 2
- Artist, title and language at the top; for file uploads taken from the file's tags or name
- Two sides with tabs for the lyrics sources: **LRCLIB** (published lyrics, searched automatically), **Vocals**
  (Whisper) and **Cleaned vocals** (Whisper on your Step 4 cleanup) — compare any two side by side
- Each side has its own "Generate UltraStar file"; the timing audio follows the tab (Vocals or Cleaned vocals;
  LRCLIB uses the cleaned vocals when there is a cleanup)
- Hyphenation happens automatically when generating; words you split yourself are kept
- Asks before replacing an existing UltraStar file; lyrics are saved with the project, not only in the browser

### 🚦 App start more robust
- The start screen waits as long as the backend needs (it gave up after 2 minutes: the first start after installing
  or updating, when the computer checks the new program, could hang until the app was started a second time) and
  shows the elapsed time
- A backend left over from an older version is noticed (the app passes its version; "quit and start again")
- The setup screen says when the installation is broken (a library built into the app is missing) instead of
  features quietly doing less, and now shows which models are already there (it got the start check under the
  wrong name)

### 🌐 Two-language songs hyphenated line by line
- With a second language set, each lyrics line is split into syllables with the rules of its own language (an
  English/Italian duet: "co-se", "pre-se", "co-sì" on the Italian lines; English rules left them whole)

### 📺 Lyrics from the YouTube video's subtitles
- Songs imported from YouTube get a "YouTube" tab in Step 2: "Load subtitles" takes the video's subtitles as lyrics
  (written by the uploader first, else YouTube's automatic captions). Lyrics only shown in the picture can't be read
- The YouTube download already brings the uploader's subtitles: Step 2 opens with them in the left YouTube tab
- Translated subtitles are kept out: once the song's language is confirmed, subtitles in another language are
  swapped for the right track or removed; the tab lists the tracks by language and warns when a text reads as
  another language

### ↔️ Step 2: two independent sides, nothing automatic
- Each side has its own texts for LRCLIB, Vocals and Cleaned vocals: load a version or Whisper into one side,
  edit it, compare with the other. Only the first visit loads LRCLIB on its own, into the left side; nothing is
  switched on its own any more
- Existing sessions keep their texts (on both sides)

### 🎶 Long notes split like by hand
- Syllables held for a second or more get finer "~" notes (up to 12): Ben Harper's final "sun" 6 → 12 notes
  (fine-tuned chart: 11), long syllables overall 72 → 105 notes (fine-tuned: 98) at the same pitch accuracy

### 🎶 Held notes keep their length
- The last long note before a pause is no longer cut short (Ben Harper's final "sun": 0.2 s → 5.5 s, then split
  into "~" notes); it lasts as long as the voice keeps singing. `ULTRASTAR_HOLD_NOTES=0` turns it off

### 🔁 "AI generate notes" on a loop = the same notes as Generate
- A loop in the editor now gets the same note steps as the whole song: GAME's notes, octave check, repeated lines,
  consonant trimming (it had FCPE's pitch only), and its timings match its notes one to one

### 🔤 English split into sung syllables
- Words pyphen left whole are split as they are sung: "sing-ing", "pie-ces", "ban-da-ges", "un-pre-dic-ta-ble"
  (silent "e", "-es"/"-ed" and "-ing" handled). Agreement with the syllables of 7 real charts: 95.4 → 98.3 %

### ✂️ Notes trimmed like by hand
- Notes start where the voice sings (not on "s", "sh", "f", "t"…: the aligner's letter times show where the first
  vowel or l/m/n/r/w begins), end where it fades and leave air before the
  next syllable, as in hand fine-tuned charts: note lengths much closer to them (Robert Post: +103 → +36 ms).
  `ULTRASTAR_TRIM_CONSONANTS=0` turns it off
- The chart BPM is brought near 600 (slow songs doubled: 356 → 712), so the beat grid is fine enough for it
  (Ben Harper against the fine-tuned chart: start error 49 → 35 ms, starts more than 150 ms off 20 → 7)

### 🛑 Files without sound are refused
- Uploading a file with no audio track (e.g. a video-only .mp4) now says so right away, instead of failing later
  in the vocal separation ("Demucs failed: index 0 is out of bounds")

### ✨ Better vocal separation (optional)
- Step 1 has a second button, "✨ Better separation (slow, ~10 min)": Mel-Band RoFormer instead of Demucs.
  Much cleaner where voices overlap (duets, backing vocals); downloads its model (464 MB) the first time

### ✍️ Numbers and signs in lyrics
- Numbers are timed as they are sung ("12" → "twelve", in Italian "dodici") and "&" as "and"; the chart keeps
  the text as written
- Signs on their own ("—", "…") no longer become notes of their own; they stay with the previous word

### 🎵 Notes from a note model (GAME)
- Each syllable's pitch now comes from GAME (openvpi), a model that transcribes sung notes, as Tune Studio does;
  much better where two voices overlap. Reference songs: right pitch class 56 → 64 %, octave errors 4.5 → 3.0 %
- First-run setup downloads it (~362 MB, non-commercial licence, see docs/decisions/0003)

### 🎼 Octave check keeps low voices
- Notes are moved at most one octave (was three). In duets the low male voice was pushed up towards the female
  voice; on "Amada Mia, Amore Mio" 35 of 97 low notes now match Tune Studio's chart, before 3
- Repeated lines (choruses) are compared: a note an octave off where the other repetitions clearly agree is
  moved back (reference songs: octave errors 4.85 → 4.5 %)

### 🌍 Hyphenation in more languages
- Uses pyphen's dictionary for every language that has one (Russian, Greek, Ukrainian, Catalan, …), one syllable
  per character for Chinese, Japanese and Korean, and a generic vowel rule otherwise. Before, all languages but 17
  were silently hyphenated with English rules

### 🎵 Pitch
- New neural pitch detection (FCPE, ~48 MB download in setup): more notes on the right pitch (within a semitone of
  the reference charts 77 % instead of 71 %), a pitch for every sung syllable, and about 10× faster than before
- The slide into a note no longer pulls its pitch down
- Octave check: notes the pitch detection put one to three octaves off are moved back next to their
  neighbours (no more jumps of more than an octave inside a line)
- **Melisma:** long syllables whose melody moves are split into `~` notes (e.g. "gas ~ ~"), also in segment
  regenerate; vibrato and slides into a note don't split. Off with `ULTRASTAR_MELISMA=off`
- Syllables without a detected pitch take the neighbouring note's pitch instead of C4 (no more octave jumps)

### 🐛 Bug Fixes
- Downloading a re-imported song no longer turns mid-word syllables into `Beau--`

## v4.1.0

### 🎵 Freestyle Note Support
- New **freestyle note type** (`F` prefix) — parsed, rendered in purple, available via context menu, and supported in the backend pipeline
- Standard `R` prefix used for rap notes (legacy `F:` prefix accepted as input for compatibility)

### 🐛 Bug Fixes
- **Selection panel** — deselect button now works correctly; close button made larger for easier clicking
- **L key** — works correctly with notes selected; toolbar buttons no longer accidentally deselect notes
- **Metronome grid** — uses nearest power-of-2 for `BEATS_PER_QUARTER` to fix grid alignment at unusual BPMs (e.g. 464)

## v4.0.0

### ⚙️ Storage Manager
- New **Storage Manager** modal (gear icon) — lists all sessions with size, lets you delete orphaned sessions and debug data, and remove downloaded AI models to free up disk space

### ✂️ Vocal Audio Cleanup Sections
- Draw, drag, resize, split, and join **cleanup segments** directly on the waveform
- Segments define regions to silencr or  replace witch voice recording
- Waveform context menu shortcut to add a cleanup section at the cursor

### 🎙️ Record Over Sections
- **Segment recording** — record a replacement vocal take over any cleanup section
- Review recorded take with loop playback; hand off directly to AI note generation
- Source switching (original / vocals / edited) inside the recording modal

### 🤖 AI Re-generation Over Section or Loop
- Generate new Ultrastar notes for any loop region or cleanup section using the AI pipeline
- Use edited-vocal or original-vocal as source

### 🎛️ Metronome & BPM Tools
- **Draggable diamond handle** in the canvas top strip — drag to set the downbeat anchor visually without opening a modal
- Metronome modal: time signature, speed factor, persist settings across sessions
- **BPM guard** — orange warning below 200 BPM, red/disabled below 100 with confirm dialog

### 🎵 Pitch Lines
- **Blue pitch line** — precomputed full-song vocal pitch displayed as continuous dots across the canvas
- **Green pitch line** — recorded/patched section pitch, independent of blue line

### 🎸 Vibrato Tool
- Auto generate Vibrato on a long notes

### 💾 .txt Backup
- **Auto backup** — configurable timer saves a snapshot of the session at regular intervals
- **Manual backup** — save a named snapshot at any time


### 📝 Lyrics Editor (Step 2)
- **CodeMirror** editor replaces the plain textarea — zebra stripes, line numbers, syntax highlighting, proper selection colors
- **Comparison field** — second text field side-by-side for comparing against an alternative lyrics source

### 🎹 Editor Keyboard & UX
- **Y key** — select the note at the current playhead position (also on double-click)
- **N key** — add a new note at the cursor position (beat + pitch from mouse)
- **S key** — splits at playhead position when playhead is inside the selected note; otherwise splits at midpoint
- Right-click split also prefers playhead position when inside the note
- **Fix Spaces modal** — explains old vs. new word-space convention with before/after example before applying
- **Help modal** (ℹ️ button) — keyboard shortcut reference accessible at any time
- Escape correctly deselects newly added notes
- Selection preserved through undo/redo
- Multi-select: clicking an already-selected note collapses to single selection
- Viewport auto-centers on selected note after arrow key moves (only when note not visible)
- Unified blue note borders; golden ★ and rap R indicators drawn above notes
- White syllable text; trailing-space syllables shown in grey with · marker
- Editor fills full viewport height dynamically
- Find widget (Cmd+F) — search syllables, jump to match, highlight
- `#END` marker — canvas line, toolbar controls, scrollbar tick, navigation support
- Tab/Shift+Tab plays the note's MIDI pitch while navigating
- Playhead position persisted across navigation and session reopen
- Loop region shown as a tinted band in the scrollbar track
- Tauri app opens maximized on launch

### 🐛 Bug Fixes
- BPM change corruption fixed — direct beat scaling prevents gaps between adjacent notes
- encode uploads to WAV — eliminates encoder delay and frame-quantized seeking
- Precount countdown timing corrected for non-1× playback speeds
- Vocal trace hit detection applies same octave-correction as mic mode
- Vocal trace fixed-X position, no note-tracking gaps, correct timing center
- Cleanup segment drag auto-scroll; keyboard nudge in viewport
- Backup restore: reset data guard before reload; custom confirm dialog (no browser `confirm()`)
- Canvas find widget, ShortcutBar, pitch utilities extracted to separate files (smaller editor bundle)

## v3.1.0

- **App renamed** — product name and window title changed from "Ultrastar Creator" to `UltrastarCreatorTool` for consistency with the GitHub repo name
- **Kill backend on close** — closing the Tauri window now cleanly kills the backend sidecar process (and releases port 8001) on both macOS and Windows
- **WhisperX fallback warning** — if WhisperX is unavailable and vanilla Whisper was used instead, a dismissable amber modal warns the user that timestamps are less precise
- **Windows model integrity fix** — `_file_size_accurate()` used for all model size checks to handle NTFS hardlink edge cases; 0-byte snapshot files from HuggingFace blobs are auto-repaired by copying from the blobs folder
- **Detailed model status logging** — `log_step()` calls added throughout model status checks and download flow for easier debugging
- **Version bump to 3.1.0**

## v3.0.2
- **Vocal trace determinism** — removed sticky pitch prediction from `sampleVocalTrace`; the vocal trace now produces identical results regardless of where playback starts
- **Unvoiced reset** — on an unvoiced frame the rolling median window is immediately cleared, preventing stale pitches from influencing the next voiced frame
- **Frame clearing on play** — all vocal trace frames ahead of the playhead are cleared when playback starts, so stale data from a previous run never bleeds into a new recording pass
- **Loop wrap re-warmup** — on loop wrap, frames are cleared and the rolling median is re-seeded via backward scan, keeping trace consistent across repeated loops
- **View-only frames visible during playback** — frames outside the current playback pass (view-only mode) are now drawn correctly while audio is playing
- **Between-note frame clicks** — right-clicking a vocal trace frame in the gap between notes no longer accidentally blocks a seek

## v3.0.1
- **BPM tapper** — new Tap button next to the BPM input opens a modal where you tap the beat by clicking or pressing Enter; shows live BPM and apply buttons for 1×–8× multipliers; play/pause and jump-to-GAP controls included; metronome is muted while the tapper is open
- **BPM change: no gaps** — fixed double-rounding that caused gaps to appear between adjacent notes when changing BPM; notes now scale using a single proportional multiply
- **BPM change: preserve edits** — syllable, pitch, and x-position/duration edits are now preserved when BPM is changed
- **BPM change: clear overlays** — pitch line, vocal trace, and mic trail are automatically cleared on BPM change (they would be misaligned at the new BPM)
- **GAP change: stable positions** — notes now stay at their absolute audio positions when only the GAP is adjusted
- **Vocal trace octave correction** — vocal trace hit detection now applies the same octave-correction logic as mic sing-along, so singing an octave higher or lower still counts as a hit

## v3.0.0
- **Pitch line overlay** — precomputes an offline full-song pitch analysis of the vocal audio and draws thin continuous dots across the entire canvas; toggle on/off with a dedicated button
- **Pitch tolerance selector** — choose Hard (±1 semitone), Medium (±2), or Easy (±3) hit tolerance for both mic sing-along and vocal trace modes; dropdown appears in the mic controls panel
- **Hit/miss overlap fix** — red (miss) blocks no longer extend into the start of adjacent green (hit) blocks; miss blocks now end exactly at their last detected sample beat
- **Mic startup latency fix** — disabled `echoCancellation` and `noiseSuppression` on mic input to eliminate the initial audio processing delay before pitch detection begins

## v2.0.5
- **Header editing** — `#GENRE`, `#CREATOR`, `#VOCALS`, `#INSTRUMENTAL`, `#YEAR`, `#EDITION`, and `#LANGUAGE` fields are now editable in the Edit Song modal; all are written into the exported `.txt` and ZIP
- **Song Assets UI overhaul** — Vocals and Full Mix shown as read-only display rows; Instrumental is editable; hints shown for missing audio; archive filename for vocals fixed
- **Audio normalisation on upload** — all uploaded audio (m4a, wav, flac, …) is converted to 44 100 Hz MP3 at upload time, ensuring playback compatibility with QuickTime and Apple Music
- **Session cleanup** — deleting a session now removes *all* generated files across multiple generation runs (tracked via `generated_files` list), plus session-prefixed mic trail, mic audio, and comparison files
- **ZIP export checkboxes in asset rows** — Vocals, Instrumental, Summary, and MIDI checkboxes are now inline with each asset row instead of a separate options panel
- **Instrumental download button** — a dedicated download button for the instrumental track is available in the export grid
- **"All Files Individual" respects checkboxes** — the bulk download button honours the Vocals / Instrumental / Summary / MIDI include flags
- **`subprocess` import fix** — fixed a `NameError` that silently prevented audio normalisation from running
- **ffprobe bundled** — ffprobe is now bundled alongside ffmpeg in the PyInstaller sidecar

## v2.0.4
- **Custom app icon** — new branded 1024×1024 icon (with padding) used across macOS, Windows, Android, and iOS builds
- **Negative beats / early GAP** — removed the beat-0 lower-bound constraint; GAP can now be set before the first note, allowing songs that start before beat 0
- **Metronome divisor** — three click intervals: quarter note (♩), half note (𝅗𝅥), and full bar (𝄺); buttons appear when metronome is active
- **Dynamic BEATS_PER_QUARTER** — `Math.round(bpm / 30)` so the grid and downbeat modulo work correctly with fractional BPM values
- **CRLF import fix** — Windows `.txt` files with `\r\n` line endings now parse correctly (notes no longer missing after import)
- **m4a / AAC support** — audio is pre-converted to WAV before Demucs so m4a uploads no longer fail vocal separation
- **Vocal download extension** — downloaded vocals always use `.mp3` instead of inheriting the wrong uploaded-file extension
- **Audio ended event** — playback animation frame is now cancelled when the audio track ends naturally, preventing a stale playhead
- **Word-space red dot** — the indicator dot is drawn on the note *missing* the trailing space (not on the following note)
- **Auto-fix word spaces across breaks** — `autoFixWordSpaces()` correctly moves leading spaces to the trailing position on the previous note even across line breaks

## v2.0.3 and earlier
- Bohning UltraStar format compliance (BPM×4, `#LANGUAGE`, no blank line after headers, `#MP3`, GAP/beat-0, YASS linebreaks, trailing word spaces)
- Trailing word-space feature with visual red-dot indicator and one-click auto-fix
