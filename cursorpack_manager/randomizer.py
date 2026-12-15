"""Shuffle Bag non-repeating rotation algorithm & atomic JSON settings persistence."""
from __future__ import annotations

import json
import os
import random
import tempfile
from pathlib import Path

HOME = Path.home()
XDG_CONFIG_HOME = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
CONFIG_DIR = XDG_CONFIG_HOME / "cursorpack-manager"
CONFIG_FILE = CONFIG_DIR / "settings.json"


def default_settings() -> dict:
    return {
        "active_theme": "",
        "size": 24,
        "interval_minutes": 30,
        "random_enabled": False,
        "random_pool_mode": "selected",  # "selected" | "user_only" | "all"
        "random_included": [],
        "random_included_initialized": False,
        "shuffle_bag": [],
        "last_random_at": 0.0,
        "reset_timer_on_manual": True,
        "hotkey": "Ctrl+Alt+R",
        "gnome_shortcut": "<Primary><Alt>r",
        "random_on_start": False,
        "close_behavior": "auto",  # "auto" | "tray" | "minimize" | "quit"
        "preview_inherit_parent": True,
        "instant_size_apply": True,
        "cursor_mappings": {},
        "custom_cursor_base_id": "",
        "language": "auto",  # "auto" | "vi" | "en"
    }


def load_settings_file(config_file: Path = CONFIG_FILE) -> dict:
    cfg = default_settings()
    try:
        data = json.loads(config_file.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            cfg.update(data)
    except Exception:
        pass
    return cfg


def save_settings_file(cfg: dict, config_file: Path = CONFIG_FILE) -> None:
    """Atomically write settings JSON via temp file + fsync + os.replace."""
    parent = config_file.parent
    parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(cfg, indent=2, ensure_ascii=False)
    fd, tmp_path = tempfile.mkstemp(prefix=".settings-", suffix=".tmp", dir=str(parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, config_file)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def compute_next_random(themes: list[dict], settings: dict) -> tuple[dict | None, list[str]]:
    """Select next theme using Shuffle Bag algorithm so every theme in pool plays once per cycle."""
    if not themes:
        return None, []

    mode = settings.get("random_pool_mode", "selected")
    included_set = set(settings.get("random_included", []))

    if mode == "selected":
        pool = [t for t in themes if t["id"] in included_set]
        if not pool:
            pool = [t for t in themes if t["user"]] or themes
    elif mode == "user_only":
        pool = [t for t in themes if t["user"]] or themes
    else:
        pool = themes

    pool_ids = [t["id"] for t in pool]
    pool_id_set = set(pool_ids)
    current_id = settings.get("active_theme", "")

    bag = [tid for tid in settings.get("shuffle_bag", []) if tid in pool_id_set and tid != current_id]
    if not bag:
        bag = [tid for tid in pool_ids if tid != current_id] if len(pool_ids) > 1 else list(pool_ids)
        random.shuffle(bag)

    next_id = bag.pop(0)
    choice = next((t for t in pool if t["id"] == next_id), pool[0])
    return choice, bag
