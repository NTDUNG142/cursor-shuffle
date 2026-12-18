"""Cursor Shuffle — Shuffle, preview, and import Xcursor themes on Linux."""

from __future__ import annotations

import subprocess
from pathlib import Path

APP_ID = "io.github.tx207.cursor-shuffle"
APP_NAME = "Cursor Shuffle"
APP_SLUG = "cursor-shuffle"
_FALLBACK_VERSION = "1.0.1"
_RELEASE_VERSION = ""


def _resolve_app_version() -> str:
    if _RELEASE_VERSION:
        return _RELEASE_VERSION.lstrip("v")
    repo_root = Path(__file__).resolve().parent.parent
    if (repo_root / ".git").exists():
        try:
            out = subprocess.check_output(
                ["git", "describe", "--tags", "--abbrev=0"],
                cwd=repo_root,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=1.5,
            ).strip()
            if out:
                return out.lstrip("v")
        except Exception:
            pass
    return _FALLBACK_VERSION


APP_VERSION = _resolve_app_version()

LEGACY_CONFIG_DIRS = ("cursorpack-manager", "cursor-manager")
LEGACY_APP_ID = "io.github.tx207.cursor-manager"

__all__ = [
    "APP_ID",
    "APP_NAME",
    "APP_SLUG",
    "APP_VERSION",
    "LEGACY_CONFIG_DIRS",
    "LEGACY_APP_ID",
]