"""Binary Xcursor parser, mtime thumbnail cache, theme scanner & Inherits= resolver."""
from __future__ import annotations

import os
import struct
from pathlib import Path

from PySide6.QtGui import QIcon, QImage, QPixmap

IS_FLATPAK = Path("/.flatpak-info").exists()
HOME = Path.home()
USER_THEMES = HOME / ".icons"
LOCAL_SHARE_THEMES = HOME / ".local" / "share" / "icons"


def get_system_theme_dirs() -> tuple[Path, ...]:
    if IS_FLATPAK:
        return (Path("/run/host/usr/share/icons"), Path("/run/host/usr/local/share/icons"))
    return (Path("/usr/share/icons"), Path("/usr/local/share/icons"))


_THUMBNAIL_CACHE: dict[tuple[str, int, int], QIcon] = {}


def _ani_frames(cursor_path: Path) -> list[dict]:
    """Read a .ani file into a list of frame dicts: {w, h, pixels, row_bytes, delay_ms}."""
    try:
        with open(cursor_path, "rb") as f:
            data = f.read()
    except OSError:
        return []

    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"ACON":
        return []

    chunks: dict[bytes, bytes] = {}
    offset = 12
    while offset + 8 <= len(data):
        chunk_id = data[offset : offset + 4]
        chunk_size = struct.unpack_from("<I", data, offset + 4)[0]
        chunk_data = data[offset + 8 : offset + 8 + chunk_size]
        chunks.setdefault(chunk_id, chunk_data)
        offset += 8 + chunk_size + (chunk_size & 1)

    anih = chunks.get(b"anih", b"")
    if len(anih) < 36:
        return []
    (
        _cbSize,
        cFrames,
        _cSteps,
        cx,
        cy,
        _cBitCount,
        _cPlanes,
        _aniDelay,
        _aniCursorType,
        _aniReserved,
    ) = struct.unpack("<10I", anih[:40])

    rate_data = chunks.get(b"rate", b"")
    rates: list[int] = []
    if rate_data:
        n_rates = len(rate_data) // 4
        rates = list(struct.unpack(f"<{n_rates}I", rate_data[: n_rates * 4]))

    fram_data = chunks.get(b"fram", b"")
    frames_order: list[int] = []
    if fram_data:
        n_fram = len(fram_data) // 4
        frames_order = list(struct.unpack(f"<{n_fram}I", fram_data[: n_fram * 4]))

    icon_data = chunks.get(b"icon", b"")
    bitmaps: list[tuple[int, int, bytes, int]] = []
    off = 0
    while off + 40 <= len(icon_data):
        biSize = struct.unpack_from("<I", icon_data, off)[0]
        if biSize < 40:
            break
        biWidth = struct.unpack_from("<i", icon_data, off + 4)[0]
        biHeight = struct.unpack_from("<i", icon_data, off + 8)[0]
        biPlanes = struct.unpack_from("<H", icon_data, off + 12)[0]
        biBitCount = struct.unpack_from("<H", icon_data, off + 14)[0]
        biCompression = struct.unpack_from("<I", icon_data, off + 16)[0]
        biSizeImage = struct.unpack_from("<I", icon_data, off + 20)[0]

        if biBitCount == 32 and biCompression == 0 and biPlanes == 1:
            row_bytes = ((biWidth * 32 + 31) // 32) * 4
            height = abs(biHeight)
            pixel_start = off + biSize
            pixel_end = pixel_start + row_bytes * height
            if pixel_end <= len(icon_data):
                bitmaps.append((biWidth, height, icon_data[pixel_start:pixel_end], row_bytes))
                off = pixel_end
            else:
                break
        else:
            off += biSize + (biSizeImage if biSizeImage else 0)

    if not bitmaps:
        return []

    n_frames = min(cFrames if cFrames else len(bitmaps), len(bitmaps))
    result: list[dict] = []
    for i in range(n_frames):
        frame_index = frames_order[i] if i < len(frames_order) and frames_order[i] < len(bitmaps) else i
        width, height, pixels, row_bytes = bitmaps[frame_index]
        delay = 60
        if i < len(rates) and rates[i] > 0:
            delay = max(25, int(rates[i] * 1000 / 60))
        result.append(
            {
                "w": width,
                "h": height,
                "pixels": pixels,
                "row_bytes": row_bytes,
                "delay_ms": delay,
            }
        )
    return result


def parse_ani(cursor_path: Path, preferred_size: int = 32) -> list[tuple[QPixmap, int, int, int]]:
    """Parse Windows .ani animated cursor (RIFF/ACON) into list of (QPixmap, xhot, yhot, delay_ms)."""
    result: list[tuple[QPixmap, int, int, int]] = []
    for frame in _ani_frames(cursor_path):
        img = QImage(
            frame["pixels"],
            frame["w"],
            frame["h"],
            frame["row_bytes"],
            QImage.Format.Format_ARGB32_Premultiplied,
        ).copy()
        pix = QPixmap.fromImage(img)
        pix.setDevicePixelRatio(1.0)
        if pix.isNull():
            continue
        result.append(
            (
                pix,
                max(0, frame["w"] // 2),
                max(0, frame["h"] // 2),
                int(frame["delay_ms"]),
            )
        )
    return result[:32]


def convert_ani_to_xcursor(ani_path: Path) -> bytes:
    """Convert a Windows .ani animated cursor into Xcursor binary bytes."""
    frames = _ani_frames(ani_path)
    if not frames:
        return b""

    width = frames[0]["w"]
    height = frames[0]["h"]
    n_frames = len(frames)

    toc_entries: list[tuple[int, int, int]] = []
    chunk_blobs: list[bytes] = []
    cursor_pos = 16 + 12 * n_frames
    for frame in frames:
        w, h, pixels = frame["w"], frame["h"], frame["pixels"]
        chunk_hdr = struct.pack(
            "<IIIIIIIII",
            36,
            0xFFFD0002,
            w,
            1,
            w,
            h,
            w // 2,
            h // 2,
            frame["delay_ms"],
        )
        blob = chunk_hdr + pixels
        toc_entries.append((0xFFFD0002, w, cursor_pos))
        chunk_blobs.append(blob)
        cursor_pos += len(blob)

    header = struct.pack("<4sIII", b"Xcur", 16, 0x10000, n_frames)
    toc = b"".join(
        struct.pack("<III", ctype, subtype, pos) for ctype, subtype, pos in toc_entries
    )
    body = header + toc + b"".join(chunk_blobs)
    return body


def parse_xcursor(cursor_path: Path, preferred_size: int = 32) -> list[tuple[QPixmap, int, int, int]]:
    """Parse Xcursor or Windows .ani cursor file into list of (QPixmap, xhot, yhot, delay_ms)."""
    try:
        with open(cursor_path, "rb") as f:
            magic = f.read(4)
    except OSError:
        return []

    if magic == b"RIFF":
        try:
            with open(cursor_path, "rb") as f:
                f.seek(8)
                riff_type = f.read(4)
        except OSError:
            return []
        if riff_type == b"ACON":
            return parse_ani(cursor_path, preferred_size)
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

    is_user = str(path).startswith(str(USER_THEMES)) or str(path).startswith(str(LOCAL_SHARE_THEMES))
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
    for root in [*get_system_theme_dirs(), LOCAL_SHARE_THEMES, USER_THEMES]:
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
    search_roots = [USER_THEMES, LOCAL_SHARE_THEMES, *get_system_theme_dirs()]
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
