"""Putting a downloaded full mix into a song, also in place of the one it has."""

import os

from utils.logger import log_step


def _free_path(folder: str, name: str) -> str:
    """`name` in `folder`, as "name (2).wav" and so on while that is taken."""
    stem, ext = os.path.splitext(name)
    path, number = os.path.join(folder, name), 2
    while os.path.exists(path):
        path = os.path.join(folder, f"{stem} ({number}){ext}")
        number += 1
    return path


def _remove_old_mix(session: dict, folder: str) -> None:
    """Delete the song's current mix. Only a file in the song's own folder that nothing else in the song uses."""
    old = session.get("original_audio")
    if not old or not os.path.isfile(old):
        return
    if os.path.realpath(os.path.dirname(old)) != os.path.realpath(folder):
        return
    if any(key != "original_audio" and value == old for key, value in session.items()):
        return
    try:
        os.remove(old)
    except OSError as e:   # Windows: still open in the player. The new mix then gets another name.
        log_step("YOUTUBE", f"Couldn't delete the old mix {os.path.basename(old)}: {e}")


def put_mix(session: dict, new_file: str, folder: str) -> None:
    """Move the finished `new_file` into the song's `folder` as its full mix; the mix it replaces is deleted."""
    _remove_old_mix(session, folder)
    target = _free_path(folder, os.path.basename(new_file))
    os.replace(new_file, target)
    session["original_audio"] = target
    session["filename"] = os.path.basename(target)


def has_lyrics(session: dict) -> bool:
    """Whether the song has lyrics a new video's subtitles must not replace. Subtitles that came with the previous
    video and weren't changed don't count: they belong to that video."""
    from services.lyrics_sources import sides_of
    if (session.get("lyrics") or "").strip():
        return True
    loaded = ((session.get("youtube_subtitles") or {}).get("text") or "").strip()
    for side, sources in sides_of(session.get("lyrics_sources") or {}).items():
        for name, source in sources.items():
            text = (source.get("text") or "").strip()
            if text and not (side == "left" and name == "youtube" and text == loaded):
                return True
    return False
