"""Saving a session to disk without ever leaving a broken file.

The old save opened the session file for writing (which empties it) and then wrote the live session dict into it. When
another thread changed the dict meanwhile (the song finishing while the title was saved), json raised "dictionary
changed size during iteration": the file stayed empty or half written, and the song was gone after a restart.

Now the session is turned into text first (tried again if it changed underneath), written to a temporary file next to
the real one, and only then swapped in. A failed save leaves the previous file as it was.
"""
import json
import os
import tempfile
import threading
import time

_write_lock = threading.Lock()   # one save at a time, so an older state can't overwrite a newer one


def session_json(session: dict, attempts: int = 5) -> str:
    """The session as JSON text. Tried again when another thread changed the session while it was read."""
    for attempt in range(attempts):
        try:
            return json.dumps(session, default=str)
        except RuntimeError:   # "dictionary changed size during iteration"
            if attempt == attempts - 1:
                raise
            time.sleep(0.01 * (attempt + 1))
    raise AssertionError("unreachable")


def write_atomic(path: str, text: str, attempts: int = 5) -> None:
    """Write `text` to `path` so the file is always either the old or the new content, never a part of it."""
    folder = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=os.path.basename(path) + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            # mkstemp makes the file readable only by its owner; keep the permissions a normal new file gets
            os.chmod(tmp, _FILE_MODE)
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        for attempt in range(attempts):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:   # Windows: the file is open elsewhere for a moment (reading, virus scanner)
                if attempt == attempts - 1:
                    raise
                time.sleep(0.05 * (attempt + 1))
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _read_umask() -> int:
    umask = os.umask(0)
    os.umask(umask)
    return umask


# The permissions open(path, "w") gives a new file (0o666 minus the umask). Read once at start: os.umask() changes it
# for the whole process for a moment, which other threads must not see.
_FILE_MODE = 0o666 & ~_read_umask()


def save_session_file(path: str, session: dict) -> None:
    """Save a session as JSON at `path`; raises on failure, the previous file stays intact."""
    with _write_lock:
        write_atomic(path, session_json(session))
