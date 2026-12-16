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

_MARKER_NAME = ".cursor-shuffle-custom-theme.json"
_LEGACY_MARKER_NAME = ".cursorpack-manager-custom-theme.json"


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

    custom_id = f"CursorShuffle-{hashlib.sha256(theme_id.encode()).hexdigest()[:12]}"
    destination = themes_root / custom_id
    themes_root.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink():
        raise ValueError(f"Refusing to replace symlink: {destination}")
    marker = destination / _MARKER_NAME
    if not marker.is_file() and (destination / _LEGACY_MARKER_NAME).is_file():
        marker = destination / _LEGACY_MARKER_NAME
    if destination.exists() and not marker.is_file():
        raise FileExistsError(f"Refusing to overwrite an unmanaged theme: {destination}")
    if marker.is_file():
        try:
            metadata = json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Invalid custom theme marker: {marker}") from exc
        if (
            not isinstance(metadata, dict)
            or metadata.get("version") not in (1, 2)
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
            f"Name=Cursor Shuffle - {theme_id}\n"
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


def generate_mixed_cursor_theme(
    theme_paths_by_id: dict[str, Path],
    role_assignments: dict[str, str],
    themes_root: Path,
    display_label: str = "Mixed",
) -> tuple[str, Path]:
    """Materialise a per-role mixed theme (``per_role`` shuffle mode).

    ``role_assignments`` maps a cursor name (usually a canonical role such as
    ``default``/``pointer``/``text``) to the theme id it should be taken from.
    Every cursor name present in any source theme is copied into the result;
    assigned names come from their assigned theme when available there.
    The mixed theme is fully self-contained (no Inherits= back to a single
    base), so later edits to a source theme do not silently change it.
    """
    if not theme_paths_by_id:
        raise ValueError("No source themes available for a mixed cursor theme.")
    for role, source_id in role_assignments.items():
        if source_id not in theme_paths_by_id:
            raise ValueError(f"Unknown source theme for role {role!r}: {source_id!r}")

    # Union of cursor files across sources; first source wins for unassigned names.
    files_by_theme: dict[str, dict[str, tuple[Path, str]]] = {
        tid: collect_cursor_files(path) for tid, path in theme_paths_by_id.items()
    }
    if not any(files_by_theme.values()):
        raise ValueError("No cursor files found in the source themes.")

    signature_src = json.dumps(
        {
            "assignments": dict(sorted(role_assignments.items())),
            "sources": sorted(theme_paths_by_id),
        },
        separators=(",", ":"),
    )
    custom_id = f"CursorShuffleMixed-{hashlib.sha256(signature_src.encode()).hexdigest()[:12]}"
    destination = themes_root / custom_id
    themes_root.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink():
        raise ValueError(f"Refusing to replace symlink: {destination}")

    marker = destination / _MARKER_NAME
    if not marker.is_file() and (destination / _LEGACY_MARKER_NAME).is_file():
        marker = destination / _LEGACY_MARKER_NAME
    if destination.exists() and not marker.is_file():
        raise FileExistsError(f"Refusing to overwrite an unmanaged theme: {destination}")
    if marker.is_file():
        try:
            metadata = json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Invalid custom theme marker: {marker}") from exc
        if not isinstance(metadata, dict) or metadata.get("version") != 2:
            raise ValueError(f"Custom theme ID collision: {destination}")
        return custom_id, destination  # identical mix already materialised

    staging = Path(tempfile.mkdtemp(prefix=f".{custom_id}-", dir=themes_root))
    backup_path: Path | None = None
    try:
        cursors_dir = staging / "cursors"
        cursors_dir.mkdir()
        written: set[str] = set()
        # Assigned roles first, from their chosen source theme.
        for role, source_id in role_assignments.items():
            entry = files_by_theme.get(source_id, {}).get(role)
            if entry is not None:
                shutil.copyfile(entry[0], cursors_dir / role)
                written.add(role)
        # Then every remaining cursor name from any source (stable order).
        for source_id in sorted(files_by_theme):
            for name, (source_path, _src) in sorted(files_by_theme[source_id].items()):
                if name not in written:
                    shutil.copyfile(source_path, cursors_dir / name)
                    written.add(name)

        (staging / "index.theme").write_text(
            "[Icon Theme]\n"
            f"Name=Cursor Shuffle - {display_label}\n"
            "Comment=Per-role mixed theme generated by Cursor Shuffle\n",
            encoding="utf-8",
        )
        (staging / _MARKER_NAME).write_text(
            json.dumps(
                {
                    "version": 2,
                    "base_theme_id": "mixed",
                    "assignments": dict(sorted(role_assignments.items())),
                    "sources": sorted(theme_paths_by_id),
                },
                separators=(",", ":"),
            )
            + "\n",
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
