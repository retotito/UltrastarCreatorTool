"""The app's version number, as the released app has it."""

import json
import os
from functools import lru_cache
from typing import Optional

_TAURI_CONF = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "src-tauri", "tauri.conf.json")


@lru_cache(maxsize=1)
def app_version() -> Optional[str]:
    """The version passed by the desktop shell (src-tauri main.rs), else the one in tauri.conf.json (started by hand,
    from the source), else None. A release only changes tauri.conf.json; nothing else needs updating."""
    version = os.environ.get("ULTRASTAR_APP_VERSION", "").strip()
    if version and version != "dev":
        return version
    try:
        with open(_TAURI_CONF, encoding="utf-8") as f:
            return str(json.load(f).get("version") or "").strip() or None
    except (OSError, ValueError):
        return None
