"""Opening a song folder and saving back into it (services/song_folder.py)."""
import os

import pytest

from services.song_folder import (FolderChanged, SongFolderError, check_unchanged, folder_files, header_values,
                                  keep_original, read_txt, set_asset_headers, song_txts, source_info, txt_for_folder,
                                  write_into_folder, write_txt)

TXT = """#ARTIST:Alicia Keys
#TITLE:Fallin'
#MP3:Alicia Keys - Fallin'.mp3
#COVER:Alicia Keys - Fallin' [CO].jpg
#VIDEO:Alicia Keys - Fallin' [VD#0].avi
#BPM:200
#GAP:1000
: 0 4 60 I
: 5 4 62 keep
E
"""


@pytest.fixture
def song(tmp_path):
    """A song folder as USDB Syncer and the games have it: one .txt, audio, cover, video and a file of another tool."""
    folder = tmp_path / "Alicia Keys - Fallin'"
    folder.mkdir()
    (folder / "Alicia Keys - Fallin'.txt").write_text(TXT, encoding="utf-8")
    for name in ("Alicia Keys - Fallin'.mp3", "Alicia Keys - Fallin' [CO].jpg", "Alicia Keys - Fallin' [VD#0].avi",
                 "Alicia Keys - Fallin'.usdb"):
        (folder / name).write_bytes(b"x")
    return folder


def test_the_txt_of_a_folder_is_found(song):
    assert song_txts(str(song)) == ["Alicia Keys - Fallin'.txt"]


def test_several_txt_files_are_all_listed_for_the_user_to_choose(song):
    (song / "Alicia Keys - Fallin' [DUET].txt").write_text(TXT, encoding="utf-8")
    assert len(song_txts(str(song))) == 2


def test_a_folder_without_a_song_says_so(tmp_path):
    with pytest.raises(SongFolderError, match="no song"):
        song_txts(str(tmp_path))
    with pytest.raises(SongFolderError, match="doesn't exist"):
        song_txts(str(tmp_path / "gone"))


def test_the_files_the_txt_names_are_found_also_with_other_letter_case(song):
    os.rename(song / "Alicia Keys - Fallin' [CO].jpg", song / "alicia keys - fallin' [co].JPG")
    found = folder_files(str(song), header_values(TXT))
    assert set(found) == {"original", "cover", "video"}
    assert os.path.basename(found["cover"]) == "alicia keys - fallin' [co].JPG"


def test_without_an_mp3_header_the_only_audio_file_is_the_mix(song):
    txt = TXT.replace("#MP3:Alicia Keys - Fallin'.mp3\n", "")
    (song / "Alicia Keys - Fallin' [VOC].mp3").write_bytes(b"v")
    found = folder_files(str(song), header_values(txt))
    assert os.path.basename(found["original"]) == "Alicia Keys - Fallin'.mp3"


def test_an_old_txt_in_windows_1252_is_read(tmp_path):
    path = tmp_path / "old.txt"
    path.write_bytes("#TITLE:Sin Daños\n".encode("cp1252"))
    assert read_txt(str(path)) == "#TITLE:Sin Daños\n"


def test_saving_back_keeps_the_names_of_the_files_already_in_the_folder(song):
    source = source_info(str(song), "Alicia Keys - Fallin'.txt", TXT)
    # As the export writes it elsewhere: named after the song, with Demucs vocals the folder doesn't have
    exported = TXT.replace("[VD#0].avi", "X.mp4").replace("#MP3:Alicia Keys - Fallin'.mp3", "#MP3:Renamed.mp3")
    exported = exported.replace("#BPM", "#VOCALS:Alicia Keys - Fallin' [VOC].mp3\n#BPM")
    text = txt_for_folder(exported, source, {"vocals": "Alicia Keys - Fallin' [VOC].mp3"})
    assert "#MP3:Alicia Keys - Fallin'.mp3" in text
    assert "#VIDEO:Alicia Keys - Fallin' [VD#0].avi" in text
    assert "#VOCALS:Alicia Keys - Fallin' [VOC].mp3" in text   # written now
    assert "#COVER:Alicia Keys - Fallin' [CO].jpg" in text


def test_a_header_naming_a_file_that_is_not_there_goes(song):
    source = source_info(str(song), "Alicia Keys - Fallin'.txt", TXT)
    text = txt_for_folder(TXT + "", source, {})
    assert "#INSTRUMENTAL" not in text
    exported = TXT.replace("#BPM", "#INSTRUMENTAL:Alicia Keys - Fallin' [INSTR].mp3\n#BPM")
    assert "#INSTRUMENTAL" not in txt_for_folder(exported, source, {})   # not written, not in the folder


def test_usdb_video_tags_stay_as_they_were(song):
    txt = TXT.replace("#VIDEO:Alicia Keys - Fallin' [VD#0].avi", "#VIDEO:v=abcdefghijk,co=cover.jpg")
    source = source_info(str(song), "Alicia Keys - Fallin'.txt", txt)
    text = txt_for_folder(TXT.replace("[VD#0].avi", "X.mp4"), source, {"video": "Alicia Keys - Fallin'.mp4"})
    assert "#VIDEO:v=abcdefghijk,co=cover.jpg" in text


def test_a_txt_that_used_audio_keeps_it(song):
    txt = TXT.replace("#MP3:", "#AUDIO:")
    source = source_info(str(song), "Alicia Keys - Fallin'.txt", txt)
    text = txt_for_folder(TXT, source, {})
    assert "#AUDIO:Alicia Keys - Fallin'.mp3" in text and "#MP3:Alicia Keys - Fallin'.mp3" in text


def test_set_asset_headers_replaces_removes_and_adds():
    text = set_asset_headers("#TITLE:x\n#MP3:a.mp3\n#MP3:dup.mp3\n: 0 1 60 la\nE", {"MP3": "b.mp3", "COVER": "c.jpg",
                                                                                    "VOCALS": None})
    assert text == "#TITLE:x\n#MP3:b.mp3\n#COVER:c.jpg\n: 0 1 60 la\nE"


def test_writing_into_the_folder_leaves_every_other_file_alone(song):
    write_into_folder(str(song), [("Alicia Keys - Fallin' [VOC].mp3", b"vocals")])
    path = write_txt(str(song), "Alicia Keys - Fallin'.txt", "#TITLE:new\n: 0 1 60 la\nE\n")
    assert sorted(os.listdir(song)) == sorted(["Alicia Keys - Fallin'.txt", "Alicia Keys - Fallin'.mp3",
                                               "Alicia Keys - Fallin' [CO].jpg", "Alicia Keys - Fallin' [VD#0].avi",
                                               "Alicia Keys - Fallin'.usdb", "Alicia Keys - Fallin' [VOC].mp3"])
    with open(path, "rb") as f:
        assert f.read() == b"#TITLE:new\r\n: 0 1 60 la\r\nE\r\n"   # Windows line endings, never \r\r\n


def test_a_txt_changed_outside_the_app_is_noticed(song):
    source = source_info(str(song), "Alicia Keys - Fallin'.txt", TXT)
    check_unchanged(source)
    (song / "Alicia Keys - Fallin'.txt").write_text(TXT + "\n", encoding="utf-8")
    with pytest.raises(FolderChanged):
        check_unchanged(source)


def test_the_original_txt_is_kept_once(song, tmp_path):
    source = source_info(str(song), "Alicia Keys - Fallin'.txt", TXT)
    backups = str(tmp_path / "backups")
    kept = keep_original(source, backups)
    write_txt(str(song), "Alicia Keys - Fallin'.txt", "#TITLE:new\nE\n")
    keep_original(source, backups)   # a later save doesn't overwrite the copy
    with open(kept, encoding="utf-8") as f:
        assert f.read() == TXT
