"""Build reversible user themes with selected cursor-name remappings."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import uuid
from pathlib import Path

from .archive_safe import validate_internal_symlinks
from .xcursor import resolve_theme_inheritance_chain

_MARKER_NAME = ".cursorpack-manager-custom-theme.json"


def collect_cursor_files(theme_path: Path) -> dict[str, tuple[Path, str]]:
    """Return cursor files by name, preferring the selected theme over inherited themes."""
    cursor_files: dict[str, tuple[Path, str]] = {}
    for theme_dir in resolve_theme_inheritance_chain(theme_path):
        cursor_dir = theme_dir / "cursors"
        if not cursor_dir.is_dir():
            continue
        validate_internal_symlinks(theme_dir)
        try:
            entries = sorted(cursor_dir.iterdir(), key=lambda path: path.name)
        except OSError as exc:
            raise OSError(f"Cannot read cursor directory {cursor_dir}: {exc}") from exc
        for path in entries:
            if not path.is_file():
                continue
            resolved = path.resolve(strict=True)
            if not resolved.is_relative_to(theme_dir.resolve()):
                raise ValueError(f"Cursor file escapes its theme directory: {path}")
            cursor_files.setdefault(path.name, (resolved, theme_dir.name))
    return cursor_files


def _backup_original_default(
    theme_id: str,
    cursor_files: dict[str, tuple[Path, str]],
    backup_root: Path,
) -> None:
    source = next(
        (cursor_files[name][0] for name in ("default", "left_ptr", "arrow") if name in cursor_files),
        None,
    )
    if source is None:
        raise ValueError(f"No default cursor exists in theme {theme_id}.")

    backup_dir = backup_root / hashlib.sha256(theme_id.encode()).hexdigest()[:16]
    backup = backup_dir / "default"
    if backup.is_symlink():
        raise ValueError(f"Refusing to overwrite symlink: {backup}")
    if backup.exists():
        return

    backup_dir.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".default-", dir=backup_dir)
    os.close(fd)
    try:
        shutil.copyfile(source, temp_name)
        os.replace(temp_name, backup)
    except OSError:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def generate_custom_cursor_theme(
    theme_path: Path,
    mappings: dict[str, str],
    themes_root: Path,
    backup_root: Path,
) -> tuple[str, Path]:
    """Create/update an app-managed theme; the original cursor assets remain untouched."""
    theme_id = theme_path.name
    if (
        not theme_id
        or theme_id in {".", ".."}
        or Path(theme_id).name != theme_id
        or any(char in theme_id for char in "\r\n;,[]")
    ):
        raise ValueError(f"Invalid cursor theme ID: {theme_id!r}")

    cursor_files = collect_cursor_files(theme_path)
    if not cursor_files:
        raise ValueError(f"No cursor files found in theme {theme_id}.")
    for target, source in mappings.items():
        if target not in cursor_files or source not in cursor_files:
            raise ValueError(f"Unknown cursor mapping: {target!r} -> {source!r}")

    _backup_original_default(theme_id, cursor_files, backup_root)

    custom_id = f"CursorPackManager-{hashlib.sha256(theme_id.encode()).hexdigest()[:12]}"
    destination = themes_root / custom_id
    themes_root.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink():
        raise ValueError(f"Refusing to replace symlink: {destination}")
    marker = destination / _MARKER_NAME
    if destination.exists() and not marker.is_file():
        raise FileExistsError(f"Refusing to overwrite an unmanaged theme: {destination}")
    if marker.is_file():
        try:
            metadata = json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Invalid custom theme marker: {marker}") from exc
        if (
            not isinstance(metadata, dict)
            or metadata.get("version") != 1
            or metadata.get("base_theme_id") != theme_id
        ):
            raise ValueError(f"Custom theme ID collision: {destination}")

    staging = Path(tempfile.mkdtemp(prefix=f".{custom_id}-", dir=themes_root))
    backup_path: Path | None = None
    try:
        cursors_dir = staging / "cursors"
        cursors_dir.mkdir()
        for name, (source_path, _source_theme) in cursor_files.items():
            shutil.copyfile(source_path, cursors_dir / name)
        for target, source in mappings.items():
            shutil.copyfile(cursor_files[source][0], cursors_dir / target)

        (staging / "index.theme").write_text(
            "[Icon Theme]\n"
            f"Name=CursorPack Manager - {theme_id}\n"
            f"Inherits={theme_id}\n",
            encoding="utf-8",
        )
        (staging / _MARKER_NAME).write_text(
            json.dumps({"version": 1, "base_theme_id": theme_id}, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )

        if destination.exists():
            backup_path = themes_root / f".{custom_id}-old-{uuid.uuid4().hex}"
            os.replace(destination, backup_path)
        try:
            os.replace(staging, destination)
        except OSError:
            if backup_path is not None:
                os.replace(backup_path, destination)
                backup_path = None
            raise
        if backup_path is not None:
            shutil.rmtree(backup_path)
    except (OSError, ValueError):
        if staging.exists():
            shutil.rmtree(staging)
        raise

    return custom_id, destination
