"""Binary Xcursor parser, mtime thumbnail cache, theme scanner & Inherits= resolver."""
from __future__ import annotations

import os
import struct
from pathlib import Path

from PySide6.QtGui import QIcon, QImage, QPixmap

IS_FLATPAK = Path("/.flatpak-info").exists()
HOME = Path.home()
LEGACY_USER_THEMES = HOME / ".icons"
if IS_FLATPAK:
    LOCAL_SHARE_THEMES = HOME / ".local" / "share" / "icons"
else:
    XDG_DATA_HOME = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local" / "share")
    LOCAL_SHARE_THEMES = XDG_DATA_HOME / "icons"
USER_THEMES = LOCAL_SHARE_THEMES


def get_user_theme_dirs() -> tuple[Path, ...]:
    roots = [USER_THEMES]
    if not IS_FLATPAK and LEGACY_USER_THEMES not in roots:
        roots.append(LEGACY_USER_THEMES)
    return tuple(roots)


def get_system_theme_dirs() -> tuple[Path, ...]:
    if IS_FLATPAK:
        return (Path("/run/host/usr/share/icons"), Path("/run/host/usr/local/share/icons"))
    return (Path("/usr/share/icons"), Path("/usr/local/share/icons"))


_THUMBNAIL_CACHE: dict[tuple[str, int, int], QIcon] = {}




def parse_xcursor(cursor_path: Path, preferred_size: int = 32) -> list[tuple[QPixmap, int, int, int]]:
    """Parse Xcursor cursor file into list of (QPixmap, xhot, yhot, delay_ms)."""
    try:
        with open(cursor_path, "rb") as f:
            magic = f.read(4)
    except OSError:
        return []


    try:
        with open(cursor_path, "rb") as f:
            header = f.read(16)
            if len(header) < 16:
                return []
            magic, header_size, _version, ntoc = struct.unpack("<4sIII", header)
            if magic != b"Xcur" or ntoc == 0 or ntoc > 4096:
                return []

            f.seek(header_size)
            toc_data = f.read(ntoc * 12)
            if len(toc_data) < ntoc * 12:
                return []

            img_entries: list[tuple[int, int]] = []
            for i in range(ntoc):
                ctype, subtype, pos = struct.unpack_from("<III", toc_data, i * 12)
                if ctype == 0xFFFD0002:
                    img_entries.append((subtype, pos))

            if not img_entries:
                return []

            sizes = {s for s, _ in img_entries}
            best_size = min(sizes, key=lambda s: (abs(s - preferred_size), -s))
            selected_positions = [pos for s, pos in img_entries if s == best_size]

            frames: list[tuple[QPixmap, int, int, int]] = []
            for pos in selected_positions[:32]:
                f.seek(pos)
                chunk_hdr = f.read(36)
                if len(chunk_hdr) < 36:
                    continue
                (
                    _hdr_len,
                    ctype,
                    _csub,
                    _cver,
                    width,
                    height,
                    xhot,
                    yhot,
                    delay,
                ) = struct.unpack("<IIIIIIIII", chunk_hdr)
                if ctype != 0xFFFD0002 or width == 0 or height == 0 or width > 256 or height > 256:
                    continue

                byte_count = width * height * 4
                pixels = f.read(byte_count)
                if len(pixels) != byte_count:
                    continue

                img = QImage(
                    pixels,
                    width,
                    height,
                    width * 4,
                    QImage.Format.Format_ARGB32_Premultiplied,
                ).copy()
                pix = QPixmap.fromImage(img)
                pix.setDevicePixelRatio(1.0)
                if not pix.isNull():
                    frames.append((pix, int(xhot), int(yhot), max(25, int(delay) or 60)))
            return frames
    except OSError:
        return []


def get_cached_thumbnail(theme_path: Path, size: int = 24) -> QIcon:
    """Return cached QIcon for theme's primary pointer cursor keyed by (path, mtime_ns, size)."""
    for name in ("left_ptr", "default", "arrow"):
        cfile = theme_path / "cursors" / name
        try:
            if not cfile.is_file():
                continue
            mtime_ns = cfile.stat().st_mtime_ns
            key = (str(cfile), mtime_ns, size)
            cached = _THUMBNAIL_CACHE.get(key)
            if cached is not None:
                return cached
            frames = parse_xcursor(cfile, size)
            if frames:
                icon = QIcon(frames[0][0])
                _THUMBNAIL_CACHE[key] = icon
                return icon
        except OSError:
            continue
    return QIcon()


def load_theme_info(path: Path) -> dict | None:
    if path.name == "default":
        return None
    idx = path / "index.theme"
    cursors_dir = path / "cursors"
    if not idx.is_file() or not cursors_dir.is_dir():
        return None

    name, comment, inherits = path.name, "", ""
    section = ""
    try:
        for line in idx.read_text(errors="replace").splitlines():
            line = line.strip()
            if line.startswith("["):
                section = line
            elif "=" in line and section == "[Icon Theme]":
                k, v = line.split("=", 1)
                key = k.strip()
                if key == "Name":
                    name = v.strip()
                elif key == "Comment":
                    comment = v.strip()
                elif key == "Inherits":
                    inherits = v.strip()
    except OSError:
        pass

    try:
        count = sum(1 for p in cursors_dir.iterdir() if p.is_file())
    except OSError:
        count = 0

    is_user = any(path == root or root in path.parents for root in get_user_theme_dirs())
    return {
        "id": path.name,
        "name": name or path.name,
        "comment": comment,
        "inherits": inherits,
        "path": str(path),
        "count": count,
        "user": is_user,
        "customized": (path / ".cursorpack-manager-custom-theme.json").is_file(),
    }


def scan_themes(include_custom: bool = False) -> list[dict]:
    found: dict[str, dict] = {}
    for root in [*get_system_theme_dirs(), *get_user_theme_dirs()]:
        if not root.is_dir():
            continue
        try:
            children = list(root.iterdir())
        except OSError:
            continue
        for p in children:
            if p.is_dir():
                info = load_theme_info(p)
                if (
                    info
                    and (include_custom or not info["customized"])
                    and (info["id"] not in found or info["user"])
                ):
                    found[info["id"]] = info
    return sorted(found.values(), key=lambda x: (not x["user"], x["name"].lower()))


def resolve_theme_inheritance_chain(theme_path: Path, max_depth: int = 5) -> list[Path]:
    """Resolve theme directory followed by parent theme directories from Inherits=."""
    search_roots = [*get_user_theme_dirs(), *get_system_theme_dirs()]
    chain: list[Path] = []
    visited: set[str] = set()
    queue: list[Path] = [theme_path]

    while queue and len(chain) < max_depth:
        curr = queue.pop(0)
        key = curr.name
        if key in visited or not curr.is_dir():
            continue
        visited.add(key)
        chain.append(curr)

        idx = curr / "index.theme"
        if not idx.is_file():
            continue
        inherits_raw = ""
        section = ""
        try:
            for line in idx.read_text(errors="replace").splitlines():
                s = line.strip()
                if s.startswith("["):
                    section = s
                elif "=" in s and section == "[Icon Theme]":
                    k, v = s.split("=", 1)
                    if k.strip() == "Inherits":
                        inherits_raw = v.strip()
                        break
        except OSError:
            pass

        for parent_id in [x.strip() for x in inherits_raw.replace(";", ",").split(",") if x.strip()]:
            if parent_id in visited:
                continue
            for root in search_roots:
                cand = root / parent_id
                if (cand / "cursors").is_dir():
                    queue.append(cand)
                    break

    return chain
