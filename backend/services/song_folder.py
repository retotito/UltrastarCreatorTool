"""A song folder on the user's computer: open it, and save the improved song back into it (GitHub issue #5).

Songs live one per folder ("Artist - Title/" with the .txt, the audio, a cover [CO], a background [BG], a video). The
app opens such a folder: the .txt names its files in its headers (#MP3, #VOCALS, …), so they are found from there.

Saving back writes into that folder and leaves every file it doesn't write alone: the folder may hold a video, extra
pictures or files of other tools. The .txt keeps its name (a second .txt would show the song twice in the game) and
keeps naming the files that are already there. Audio already in the folder isn't written again (encoding it once more
would lose quality), unless it changed in the app.
"""
import hashlib
import os
import re
import shutil
from typing import Dict, List, Optional, Tuple, Union

# The headers that name a file next to the .txt, and the export kind (services in main._export_files) each belongs to.
# #AUDIO is #MP3's newer name (format 1.1); a .txt that had it gets both.
ASSET_HEADERS = {"MP3": "original", "AUDIO": "original", "VOCALS": "vocals", "INSTRUMENTAL": "instrumental",
                 "COVER": "cover", "BACKGROUND": "background", "VIDEO": "video"}
_AUDIO_EXTS = {".mp3", ".ogg", ".m4a", ".wav", ".flac", ".opus", ".aac"}


class SongFolderError(ValueError):
    """Something to tell the user: the folder can't be opened or written."""


class FolderChanged(SongFolderError):
    """The folder's .txt changed since the song was opened (another program, a sync): only replaced when confirmed."""


def song_txts(folder: str) -> List[str]:
    """The .txt files directly in `folder`, sorted. Raises SongFolderError without a folder or without a .txt."""
    if not folder or not os.path.isabs(folder) or not os.path.isdir(folder):
        raise SongFolderError(f"The folder doesn't exist: {folder}")
    names = sorted(n for n in os.listdir(folder)
                   if n.lower().endswith(".txt") and not n.startswith(".") and os.path.isfile(os.path.join(folder, n)))
    if not names:
        raise SongFolderError("There is no song (.txt file) in this folder.")
    return names


def read_txt(path: str) -> str:
    """A .txt as text: UTF-8 (with or without BOM), else Windows-1252 as older songs were written."""
    with open(path, "rb") as f:
        raw = f.read()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def file_hash(path: str) -> Optional[str]:
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def header_values(content: str) -> Dict[str, str]:
    """The asset headers as the .txt has them: {"MP3": "Artist - Title.mp3", "COVER": …}."""
    values = {}
    for line in content.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        m = re.match(r"^#([A-Za-z0-9]+):(.*)$", line.strip())
        if m and m.group(1).upper() in ASSET_HEADERS and m.group(2).strip():
            values.setdefault(m.group(1).upper(), m.group(2).strip())
    return values


def _find(folder: str, name: str) -> Optional[str]:
    """`name` in `folder`, also when only the case differs (a .txt written on Windows, opened on a Mac)."""
    if not name or "/" in name or "\\" in name:
        return None
    # From the listing, so the name is the file's real one (a Mac finds "a.JPG" as "a.jpg" too)
    names = [n for n in os.listdir(folder) if os.path.isfile(os.path.join(folder, n))]
    if name in names:
        return os.path.join(folder, name)
    lower = name.lower()
    return next((os.path.join(folder, n) for n in names if n.lower() == lower), None)


def folder_files(folder: str, headers: Dict[str, str]) -> Dict[str, str]:
    """The song's files that are really in the folder, by kind: {"original": path, "vocals": path, …}. Without an
    #MP3/#AUDIO that exists, the only audio file that isn't vocals or instrumental counts as the mix."""
    found = {}
    for key, kind in ASSET_HEADERS.items():
        path = _find(folder, headers.get(key, ""))
        if path and kind not in found:
            found[kind] = path
    if "original" not in found:
        taken = set(found.values())
        audio = [os.path.join(folder, n) for n in sorted(os.listdir(folder))
                 if os.path.splitext(n)[1].lower() in _AUDIO_EXTS and not re.search(r"\[(VOC|INSTR)", n, re.I)
                 and os.path.join(folder, n) not in taken]
        if len(audio) == 1:
            found["original"] = audio[0]
    return found


def source_info(folder: str, txt_name: str, content: str) -> dict:
    """What the session keeps about the folder it came from (session["source_folder"])."""
    headers = header_values(content)
    files = folder_files(folder, headers)
    return {
        "path": folder,
        "txt": txt_name,
        "headers": headers,                                             # as the .txt named its files
        "files": {kind: os.path.basename(p) for kind, p in files.items()},   # those that are there
        "txt_hash": file_hash(os.path.join(folder, txt_name)),
    }


def set_asset_headers(content: str, values: Dict[str, Optional[str]]) -> str:
    """Set each asset header in `values` to its value, or remove it (None). Others stay. A new header goes before the
    first note line."""
    lines = content.split("\n")
    for key, value in values.items():
        pattern = re.compile(rf"^#{key}:", re.I)
        at = [i for i, line in enumerate(lines) if pattern.match(line)]
        if value is None:
            lines = [line for i, line in enumerate(lines) if i not in at]
        elif at:
            lines[at[0]] = f"#{key}:{value}"
            lines = [line for i, line in enumerate(lines) if i not in at[1:]]
        else:
            first_note = next((i for i, line in enumerate(lines) if line and not line.startswith("#")), len(lines))
            lines.insert(first_note, f"#{key}:{value}")
    return "\n".join(lines)


def txt_for_folder(content: str, source: dict, written: Dict[str, str]) -> str:
    """The .txt to write into the song's own folder. `content` is the .txt as exported elsewhere; `written`: kind →
    name of the files written now. Each asset header names the file written now, else the one that was there (as the
    original .txt named it), else it goes. A #VIDEO with USDB's tags (v=…) stays as it was: USDB Syncer needs it."""
    headers = source.get("headers") or {}
    present = source.get("files") or {}
    values: Dict[str, Optional[str]] = {}
    for key, kind in ASSET_HEADERS.items():
        if key == "AUDIO" and "AUDIO" not in headers:
            continue   # only a .txt that used #AUDIO gets it
        if key == "VIDEO" and re.match(r"^\w+=", headers.get("VIDEO", "")):
            values[key] = headers["VIDEO"]
        elif kind in written:
            values[key] = written[kind]
        elif kind in present:
            values[key] = headers.get(key) or present[kind]
        else:
            values[key] = None
    return set_asset_headers(content, values)


def check_unchanged(source: dict) -> None:
    """Raises FolderChanged when the folder's .txt isn't the one the song was opened from (or last saved as)."""
    path = os.path.join(source["path"], source["txt"])
    current = file_hash(path)
    if current is not None and source.get("txt_hash") and current != source["txt_hash"]:
        raise FolderChanged(f"{source['txt']} was changed outside the app since you opened the song.")


def keep_original(source: dict, backup_dir: str) -> Optional[str]:
    """A copy of the folder's .txt as it was before the app first replaced it, in the app's own data (a copy in the
    song folder would show up as a second song). Kept once: later saves don't overwrite it."""
    path = os.path.join(source["path"], source["txt"])
    target = os.path.join(backup_dir, source["txt"])
    if os.path.exists(target) or not os.path.isfile(path):
        return target if os.path.exists(target) else None
    os.makedirs(backup_dir, exist_ok=True)
    shutil.copy2(path, target)
    return target


def write_into_folder(folder: str, files: List[Tuple[str, Union[bytes, str]]]) -> List[str]:
    """Write `files` (name, content or path to copy) into `folder`. Each file is written beside its place and then
    swapped in, so a failed write leaves the file that was there; files not named here aren't touched."""
    if not os.path.isdir(folder):
        raise SongFolderError(f"The folder doesn't exist any more: {folder}")
    written = []
    try:
        for name, source in files:
            target = os.path.join(folder, name)
            if isinstance(source, bytes):
                tmp = f"{target}.part"
                with open(tmp, "wb") as f:
                    f.write(source)
                os.replace(tmp, target)
            elif os.path.abspath(source) != os.path.abspath(target):
                tmp = f"{target}.part"
                shutil.copyfile(source, tmp)
                os.replace(tmp, target)
            written.append(target)
    except OSError as e:
        raise SongFolderError(f"Couldn't write into the song folder: {e}") from e
    finally:
        for name, _ in files:
            part = os.path.join(folder, name) + ".part"
            if os.path.exists(part):
                try:
                    os.remove(part)
                except OSError:
                    pass
    return written


def write_txt(folder: str, name: str, text: str) -> str:
    """The .txt into the folder with Windows line endings, as the export writes it (as bytes: a text-mode write on
    Windows would make them \\r\\r\\n); never half written."""
    data = text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")
    return write_into_folder(folder, [(name, data)])[0]
