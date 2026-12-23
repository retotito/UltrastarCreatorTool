"""The app's version for #USCT, see `services.app_version`."""

import json
import os

from services import app_version as module

TAURI_CONF = os.path.join(os.path.dirname(__file__), "..", "..", "..", "frontend", "src-tauri", "tauri.conf.json")


def _version(monkeypatch, env):
    module.app_version.cache_clear()
    if env is None:
        monkeypatch.delenv("ULTRASTAR_APP_VERSION", raising=False)
    else:
        monkeypatch.setenv("ULTRASTAR_APP_VERSION", env)
    try:
        return module.app_version()
    finally:
        module.app_version.cache_clear()


def test_the_desktop_app_passes_its_version(monkeypatch):
    assert _version(monkeypatch, "9.8.7") == "9.8.7"


def test_started_by_hand_it_is_the_version_in_tauri_conf(monkeypatch):
    with open(TAURI_CONF, encoding="utf-8") as f:
        expected = json.load(f)["version"]
    assert _version(monkeypatch, None) == expected
    assert _version(monkeypatch, "dev") == expected


def test_no_version_file_no_version(monkeypatch, tmp_path):
    monkeypatch.setattr(module, "_TAURI_CONF", str(tmp_path / "missing.json"))
    assert _version(monkeypatch, None) is None
