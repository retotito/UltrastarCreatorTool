"""Saving a session never leaves a broken file (services/session_store.py)."""
import json
import os
import threading

import pytest

from services import session_store
from services.session_store import save_session_file, session_json, write_atomic


def test_a_session_is_saved_and_reads_back(tmp_path):
    path = tmp_path / "abc.json"
    save_session_file(str(path), {"id": "abc", "title": "Tarde (Sin Daños a Terceros)", "n": 3})
    assert json.loads(path.read_text(encoding="utf-8")) == {"id": "abc", "title": "Tarde (Sin Daños a Terceros)", "n": 3}
    assert os.listdir(tmp_path) == ["abc.json"]   # no temporary file left behind


def test_values_json_cant_store_are_saved_as_text(tmp_path):
    class Odd:
        def __str__(self):
            return "odd"
    path = tmp_path / "s.json"
    save_session_file(str(path), {"x": Odd()})
    assert json.loads(path.read_text(encoding="utf-8")) == {"x": "odd"}


def test_a_session_changed_while_it_is_read_is_tried_again(monkeypatch):
    calls = []
    real_dumps = json.dumps

    def flaky(obj, **kw):
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError("dictionary changed size during iteration")
        return real_dumps(obj, **kw)

    monkeypatch.setattr(session_store.json, "dumps", flaky)
    monkeypatch.setattr(session_store.time, "sleep", lambda s: None)
    assert json.loads(session_json({"a": 1})) == {"a": 1}
    assert len(calls) == 3


def test_a_failed_save_keeps_the_previous_file(tmp_path, monkeypatch):
    # The bug: the file was emptied first, then the write failed, and the song was gone after a restart
    path = tmp_path / "abc.json"
    save_session_file(str(path), {"id": "abc", "step": 2})

    def always_changing(obj, **kw):
        raise RuntimeError("dictionary changed size during iteration")

    monkeypatch.setattr(session_store.json, "dumps", always_changing)
    monkeypatch.setattr(session_store.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError):
        save_session_file(str(path), {"id": "abc", "step": 3})
    assert json.loads(path.read_text(encoding="utf-8")) == {"id": "abc", "step": 2}
    assert os.listdir(tmp_path) == ["abc.json"]


def test_a_write_that_fails_halfway_keeps_the_previous_file_and_removes_the_temporary_one(tmp_path, monkeypatch):
    path = tmp_path / "abc.json"
    path.write_text('{"step": 2}', encoding="utf-8")
    monkeypatch.setattr(session_store.os, "fsync", lambda fd: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(OSError):
        write_atomic(str(path), '{"step": 3}')
    assert path.read_text(encoding="utf-8") == '{"step": 2}'
    assert os.listdir(tmp_path) == ["abc.json"]


def test_windows_lock_on_the_file_is_waited_out(tmp_path, monkeypatch):
    path = tmp_path / "abc.json"
    real_replace = os.replace
    tries = []

    def locked_twice(src, dst):
        tries.append(1)
        if len(tries) <= 2:
            raise PermissionError("in use")
        real_replace(src, dst)

    monkeypatch.setattr(session_store.os, "replace", locked_twice)
    monkeypatch.setattr(session_store.time, "sleep", lambda s: None)
    write_atomic(str(path), '{"ok": true}')
    assert path.read_text(encoding="utf-8") == '{"ok": true}'
    assert len(tries) == 3


def test_saving_while_another_thread_changes_the_session_always_leaves_a_valid_file(tmp_path):
    # As in the Windows test: the song finishes (the session grows) while the title is saved
    path = tmp_path / "abc.json"
    session = {"id": "abc"}
    save_session_file(str(path), session)
    stop = threading.Event()

    def keep_changing():
        i = 0
        while not stop.is_set():
            session[f"k{i % 200}"] = [i] * 20
            session.pop(f"k{(i + 100) % 200}", None)
            i += 1

    worker = threading.Thread(target=keep_changing)
    worker.start()
    try:
        for _ in range(50):
            try:
                save_session_file(str(path), session)
            except RuntimeError:
                pass   # gave up this time; the file must still be the last good one
            assert json.loads(path.read_text(encoding="utf-8"))["id"] == "abc"
    finally:
        stop.set()
        worker.join()
    assert [n for n in os.listdir(tmp_path)] == ["abc.json"]


@pytest.mark.skipif(os.name == "nt", reason="Windows has no Unix permissions")
def test_a_saved_file_gets_the_usual_permissions_not_private_ones(tmp_path):
    # The temporary file starts as owner-only (rw-------); the session file should look like any new file (rw-r--r--)
    plain = tmp_path / "plain.json"
    plain.write_text("{}", encoding="utf-8")
    saved = tmp_path / "abc.json"
    save_session_file(str(saved), {"id": "abc"})
    assert (saved.stat().st_mode & 0o777) == (plain.stat().st_mode & 0o777)
