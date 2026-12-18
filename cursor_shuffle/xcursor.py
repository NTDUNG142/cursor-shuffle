"""Xcursor theme scanning, parsing, and caching."""

from __future__ import annotations

import os
import struct
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

from .i18n import tr
from .randomizer import CANONICAL_ROLES

# ---------------------------------------------------------------------------
# Constants & Environment
# ---------------------------------------------------------------------------

IS_FLATPAK = os.environ.get("FLATPAK_ID") is not None

# System theme directories (Linux)
SYSTEM_THEME_DIRS = (
    Path("/usr/share/icons"),
    Path("/usr/local/share/icons"),
)

# Flatpak-host theme directories
FLATPAK_HOST_THEME_DIRS = (
    Path("/run/host/share/icons"),
    Path("/run/host/user-share/icons"),
)

# User theme directories
LOCAL_SHARE_THEMES = Path.home() / ".local" / "share" / "icons"
LEGACY_USER_THEMES = Path.home() / ".icons"

# ---------------------------------------------------------------------------
# Xcursor binary parsing
# ---------------------------------------------------------------------------

@lru_cache(maxsize=128)
def parse_xcursor(filepath: Path, preferred_size: int = 24) -> list[tuple[bytes, int, int, int]]:
    """Parse an Xcursor file and return list of (png_bytes, xhot, yhot, delay_ms).

    Returns PNG bytes for each frame (animated cursors have multiple frames).
    """
    try:
        with filepath.open("rb") as f:
            data = f.read()
    except OSError:
        return []

    if len(data) < 20 or data[:4] != b"Xcur":
        return []

    # Header: magic(4), header_size(4), version(4), ntoc(4)
    header_size = struct.unpack("<I", data[4:8])[0]
    version = struct.unpack("<I", data[8:12])[0]
    ntoc = struct.unpack("<I", data[12:16])[0]

    if header_size != 16 or version != 0x10000 or ntoc == 0:
        return []

    # TOC entries: each is type(4), subtype(4), position(4)
    toc_offset = 16
    frames: list[tuple[bytes, int, int, int]] = []

    for i in range(ntoc):
        entry_offset = toc_offset + i * 12
        if entry_offset + 12 > len(data):
            break
        ctype, subtype, pos = struct.unpack("<III", data[entry_offset:entry_offset+12])

        # We only care about cursor chunks (type 0xFFFD0002)
        if ctype != 0xFFFD0002:
            continue

        # Chunk header at pos: size(4), type(4), subtype(4), version(4),
        # width(4), height(4), xhot(4), yhot(4), delay(4)
        if pos + 36 > len(data):
            continue

        chunk_size, _, _, _, width, height, xhot, yhot, delay = struct.unpack(
            "<IIIIIIIII", data[pos:pos+36]
        )

        png_offset = pos + 36
        png_data = data[png_offset:png_offset + chunk_size - 36]

        # Verify PNG signature
        if png_data[:8] == b"\x89PNG\r\n\x1a\n":
            frames.append((png_data, xhot, yhot, delay))

    # Filter by preferred size if multiple sizes exist
    if frames:
        size_frames = [(png, x, y, d) for png, x, y, d in frames
                       if _get_png_size(png) == (preferred_size, preferred_size)]
        if size_frames:
            return size_frames
    return frames


def _get_png_size(png_data: bytes) -> tuple[int, int]:
    """Extract width/height from PNG header (bytes 16-23)."""
    if len(png_data) >= 24 and png_data[12:16] == b"IHDR":
        width = struct.unpack(">I", png_data[16:20])[0]
        height = struct.unpack(">I", png_data[20:24])[0]
        return width, height
    return (0, 0)


# ---------------------------------------------------------------------------
# Theme scanning
# ---------------------------------------------------------------------------

def get_system_theme_dirs() -> tuple[Path, ...]:
    if IS_FLATPAK:
        return FLATPAK_HOST_THEME_DIRS
    return SYSTEM_THEME_DIRS


def get_user_theme_dirs() -> tuple[Path, ...]:
    if sys.platform == "win32":
        localappdata = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        return (localappdata / "cursor-shuffle" / "themes",)
    dirs = [LOCAL_SHARE_THEMES]
    if LEGACY_USER_THEMES.is_dir():
        dirs.append(LEGACY_USER_THEMES)
    return tuple(dirs)


def scan_themes(include_custom: bool = True) -> list[dict[str, Any]]:
    """Scan for Xcursor themes in system and user directories."""
    themes: dict[str, dict] = {}

    # System themes
    for base in get_system_theme_dirs():
        if not base.is_dir():
            continue
        for theme_dir in base.iterdir():
            if not theme_dir.is_dir():
                continue
            index_file = theme_dir / "index.theme"
            if not index_file.is_file():
                continue
            info = load_theme_info(theme_dir)
            if info:
                info["user"] = False
                themes[info["id"]] = info

    # User themes
    for base in get_user_theme_dirs():
        if not base.is_dir():
            continue
        for theme_dir in base.iterdir():
            if not theme_dir.is_dir():
                continue
            index_file = theme_dir / "index.theme"
            if not index_file.is_file():
                continue
            info = load_theme_info(theme_dir)
            if info:
                info["user"] = True
                themes[info["id"]] = info

    # Custom themes (generated by cursor customization)
    if include_custom:
        custom_dir = Path.home() / ".local" / "share" / "icons"
        if custom_dir.is_dir():
            for theme_dir in custom_dir.iterdir():
                if not theme_dir.is_dir():
                    continue
                if theme_dir.name.startswith("CursorShuffle-"):
                    index_file = theme_dir / "index.theme"
                    if index_file.is_file():
                        info = load_theme_info(theme_dir)
                        if info:
                            info["user"] = True
                            info["custom"] = True
                            themes[info["id"]] = info

    # Sort: user themes first, then alphabetical
    return sorted(themes.values(), key=lambda t: (not t.get("user", False), t["name"].lower()))


def load_theme_info(theme_dir: Path) -> dict[str, Any] | None:
    """Load theme metadata from index.theme."""
    index_file = theme_dir / "index.theme"
    if not index_file.is_file():
        return None

    try:
        content = index_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    name = theme_dir.name
    comment = ""
    inherits = ""
    hidden = False
    example = ""

    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().lower()
        value = value.strip()
        if key == "name":
            name = value
        elif key == "comment":
            comment = value
        elif key == "inherits":
            inherits = value
        elif key == "hidden":
            hidden = value.lower() in ("true", "1", "yes")
        elif key == "example":
            example = value

    if hidden:
        return None

    cursors_dir = theme_dir / "cursors"
    if not cursors_dir.is_dir():
        return None

    # List cursor files
    cursor_files = set()
    for f in cursors_dir.iterdir():
        if f.is_file() and not f.name.startswith("."):
            cursor_files.add(f.name)
        elif f.is_symlink():
            cursor_files.add(f.name)

    return {
        "id": theme_dir.name,
        "name": name,
        "comment": comment,
        "path": theme_dir,
        "cursors_dir": cursors_dir,
        "inherits": inherits,
        "example": example,
        "cursor_files": cursor_files,
        "customized": False,
    }


def resolve_theme_inheritance_chain(theme_id: str) -> list[dict[str, Any]]:
    """Return the inheritance chain from theme to root (e.g., ['Theme', 'Adwaita', 'default'])."""
    chain: list[dict] = []
    current_id = theme_id
    visited = set()

    while current_id and current_id not in visited:
        visited.add(current_id)
        # Find theme in all directories
        theme_info = None
        for base in (*get_system_theme_dirs(), *get_user_theme_dirs()):
            theme_dir = base / current_id
            if theme_dir.is_dir():
                info = load_theme_info(theme_dir)
                if info:
                    theme_info = info
                    break
        if not theme_info:
            break

        chain.append(theme_info)
        inherits = theme_info.get("inherits", "").strip()
        if not inherits:
            break
        # Take first parent in inheritance list
        current_id = inherits.split(",")[0].strip()

    return chain


# ---------------------------------------------------------------------------
# Preview frame extraction (for UI)
# ---------------------------------------------------------------------------

def extract_preview_frames(theme_dir: Path, role: str, preferred_size: int = 24) -> list[tuple[bytes, int, int, int]]:
    """Extract preview frames for a specific cursor role."""
    cursors_dir = theme_dir / "cursors"
    if not cursors_dir.is_dir():
        return []

    # Direct file
    cursor_file = cursors_dir / role
    if cursor_file.exists():
        return parse_xcursor(cursor_file, preferred_size)

    # Try symlink target
    if cursor_file.is_symlink():
        try:
            target = cursor_file.resolve()
            if target.exists():
                return parse_xcursor(target, preferred_size)
        except OSError:
            pass

    # Try inheritance chain
    theme_info = load_theme_info(theme_dir)
    if theme_info:
        inherits = theme_info.get("inherits", "")
        for parent_id in inherits.split(","):
            parent_id = parent_id.strip()
            if not parent_id:
                continue
            for base in (*get_system_theme_dirs(), *get_user_theme_dirs()):
                parent_dir = base / parent_id
                if parent_dir.is_dir():
                    frames = extract_preview_frames(parent_dir, role, preferred_size)
                    if frames:
                        return frames

    return []


# ---------------------------------------------------------------------------
# Cursor validation
# ---------------------------------------------------------------------------

def validate_internal_symlinks(theme_dir: Path) -> bool:
    """Ensure all symlinks in a theme point inside the theme directory."""
    cursors_dir = theme_dir / "cursors"
    if not cursors_dir.is_dir():
        return False

    try:
        theme_resolved = theme_dir.resolve()
    except OSError:
        return False

    for entry in cursors_dir.iterdir():
        if entry.is_symlink():
            try:
                target = entry.resolve()
                if not target.is_relative_to(theme_resolved):
                    return False
            except OSError:
                return False
    return True