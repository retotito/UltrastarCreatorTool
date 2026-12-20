"""A downloaded full mix in place of the song's current one."""

import os

from services.mix_replacement import has_lyrics, put_mix


def _file(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return str(path)


def test_first_mix_is_moved_into_the_song(tmp_path):
    session = {"original_audio": None}
    put_mix(session, _file(tmp_path / "new" / "A - B.wav", b"new"), str(tmp_path))
    assert session["original_audio"] == str(tmp_path / "A - B.wav")
    assert session["filename"] == "A - B.wav"


def test_old_mix_is_replaced_also_under_the_same_name(tmp_path):
    for old_name in ("Old.wav", "A - B.wav"):
        session = {"original_audio": _file(tmp_path / old_name, b"old")}
        put_mix(session, _file(tmp_path / "new" / "A - B.wav", b"new"), str(tmp_path))
        assert (tmp_path / "A - B.wav").read_bytes() == b"new"
        assert sorted(p.name for p in tmp_path.iterdir() if p.is_file()) == ["A - B.wav"]


def test_files_outside_the_song_and_shared_files_stay(tmp_path):
    song = tmp_path / "song"
    outside = _file(tmp_path / "collection" / "A - B.wav", b"mine")
    put_mix({"original_audio": outside}, _file(song / "new" / "A - B.wav", b"new"), str(song))
    assert os.path.exists(outside)

    shared = _file(song / "C.wav", b"vocals")
    session = {"original_audio": shared, "vocal_audio": shared}
    put_mix(session, _file(song / "new" / "C.wav", b"new"), str(song))
    assert open(session["vocal_audio"], "rb").read() == b"vocals"
    assert session["filename"] == "C (2).wav"


def test_has_lyrics():
    assert not has_lyrics({"lyrics": None})
    assert not has_lyrics({"lyrics_sources": {"sides": {"left": {"youtube": {"text": " "}}}}})
    assert has_lyrics({"lyrics": "la la"})
    assert has_lyrics({"lyrics_sources": {"sides": {"right": {"vocals": {"text": "la"}}}}})


def test_unchanged_subtitles_of_the_previous_video_are_not_kept():
    session = {"youtube_subtitles": {"text": "old words"},
               "lyrics_sources": {"sides": {"left": {"youtube": {"text": "old words"}}}}}
    assert not has_lyrics(session)
    session["lyrics_sources"]["sides"]["left"]["youtube"]["text"] = "old words, corrected"
    assert has_lyrics(session)
