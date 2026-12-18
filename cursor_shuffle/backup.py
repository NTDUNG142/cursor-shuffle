"""Portable backup & restore for Cursor Shuffle."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from . import APP_VERSION
from .randomizer import CANONICAL_ROLES, default_settings, sanitize_pinned_roles, sanitize_triggers
from .xcursor import get_user_theme_dirs, load_theme_info, scan_themes, validate_internal_symlinks


MANIFEST_VERSION = 1
BACKUP_MANIFEST_NAME = "manifest.json"
SETTINGS_NAME = "settings.json"
THEMES_DIR_NAME = "themes"


# ---------------------------------------------------------------------------
# Portable settings (keys that travel across machines)
# ---------------------------------------------------------------------------

PORTABLE_SETTINGS_KEYS = {
    "size",
    "interval_minutes",
    "random_pool_mode",
    "random_included",
    "reset_timer_on_manual",
    "hotkey",
    "gnome_shortcut",
    "close_behavior",
    "preview_inherit_parent",
    "instant_size_apply",
    "language",
    "shuffle_triggers",
    "clicks_per_shuffle",
    "startup_delay_seconds",
    "schedule_times",
    "idle_minutes",
    "per_role_random_percent",
    "per_role_avoid_last",
    "auto_cooldown_seconds",
    "pinned_roles",
}

# Keys that are NOT portable (machine/session specific)
NON_PORTABLE_KEYS = {
    "active_theme",
    "shuffle_bag",
    "role_bags",
    "last_random_at",
    "shuffle_click_counter",
    "per_role_last_assignments",
    "random_enabled",
    "random_on_start",
    "random_included_initialized",
    "cursor_mappings",
    "custom_cursor_base_id",
    "blz_guide_seen",
    "triggers_migrated",
    # Legacy
    "shuffle_mode",
    "shuffle_avoid_repeat",
    "shuffle_recent_exclude",
    "shuffle_history",
    "shuffle_stats",
}


def sanitize_settings_for_backup(settings: dict) -> dict:
    """Return only portable settings for backup."""
    portable = {}
    for key in PORTABLE_SETTINGS_KEYS:
        if key in settings:
            portable[key] = settings[key]
    # Special handling for pinned_roles: only keep themes that exist in backup
    if "pinned_roles" in portable:
        portable["pinned_roles"] = sanitize_pinned_roles(portable["pinned_roles"])
    if "shuffle_triggers" in portable:
        portable["shuffle_triggers"] = sanitize_triggers(portable["shuffle_triggers"])
    return portable


def merge_restored_settings(current: dict, restored: dict) -> dict:
    """Merge restored portable settings into current settings."""
    for key in PORTABLE_SETTINGS_KEYS:
        if key in restored:
            current[key] = restored[key]
    # Re-sanitize
    current["pinned_roles"] = sanitize_pinned_roles(current.get("pinned_roles", {}))
    current["shuffle_triggers"] = sanitize_triggers(current.get("shuffle_triggers", []))
    return current


# ---------------------------------------------------------------------------
# Theme validation & collection
# ---------------------------------------------------------------------------

def collect_user_themes() -> list[dict[str, Any]]:
    """Collect all valid user themes for backup."""
    themes = []
    for base in get_user_theme_dirs():
        if not base.is_dir():
            continue
        for theme_dir in base.iterdir():
            if not theme_dir.is_dir():
                continue
            # Skip custom/generated themes
            if theme_dir.name.startswith("CursorShuffle-"):
                continue
            info = load_theme_info(theme_dir)
            if info and validate_internal_symlinks(theme_dir):
                themes.append(info)
    return themes


def copy_theme_to_backup(theme_info: dict, backup_themes_dir: Path) -> None:
    """Copy a theme directory to backup location, preserving symlinks."""
    src = theme_info["path"]
    dst = backup_themes_dir / theme_info["id"]
    dst.parent.mkdir(parents=True, exist_ok=True)

    # Use shutil.copytree with symlinks=True to preserve relative symlinks
    shutil.copytree(src, dst, symlinks=True, dirs_exist_ok=True)

    # Validate no absolute symlinks escaped
    for entry in dst.rglob("*"):
        if entry.is_symlink():
            try:
                target = entry.resolve()
                if not target.is_relative_to(dst):
                    # Absolute symlink - remove it
                    entry.unlink()
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Create backup
# ---------------------------------------------------------------------------

def create_backup_zip(output_path: Path) -> tuple[bool, str]:
    """Create a portable backup ZIP.

    Returns (success, message).
    """
    try:
        settings = load_settings_file()
        themes = collect_user_themes()

        with tempfile.TemporaryDirectory(prefix="cursor-shuffle-backup-") as tmp:
            tmp_path = Path(tmp)
            backup_root = tmp_path / "cursor-shuffle-backup"
            backup_root.mkdir()

            # Write manifest
            manifest = {
                "version": MANIFEST_VERSION,
                "app_version": APP_VERSION,
                "theme_count": len(themes),
            }
            (backup_root / BACKUP_MANIFEST_NAME).write_text(
                json.dumps(manifest, indent=2), encoding="utf-8"
            )

            # Write portable settings
            portable_settings = sanitize_settings_for_backup(settings)
            (backup_root / SETTINGS_NAME).write_text(
                json.dumps(portable_settings, ensure_ascii=False, indent=2), encoding="utf-8"
            )

            # Copy themes
            themes_dir = backup_root / THEMES_DIR_NAME
            themes_dir.mkdir()
            for theme in themes:
                copy_theme_to_backup(theme, themes_dir)

            # Create ZIP
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
                for file in backup_root.rglob("*"):
                    if file.is_file():
                        arcname = file.relative_to(tmp_path)
                        zf.write(file, arcname)

        return True, f"Backup created: {output_path} ({len(themes)} themes)"
    except Exception as e:
        return False, f"Backup failed: {e}"


# ---------------------------------------------------------------------------
# Restore backup
# ---------------------------------------------------------------------------

def restore_from_backup(zip_path: Path) -> tuple[bool, str]:
    """Restore themes and settings from backup ZIP.

    Returns (success, message).
    """
    try:
        with tempfile.TemporaryDirectory(prefix="cursor-shuffle-restore-") as tmp:
            tmp_path = Path(tmp)

            # Extract ZIP safely
            with zipfile.ZipFile(zip_path, "r") as zf:
                # Validate paths
                for member in zf.infolist():
                    target = (tmp_path / member.filename).resolve()
                    if not target.is_relative_to(tmp_path.resolve()):
                        return False, "Unsafe path in backup archive"
                zf.extractall(tmp_path)

            # Find backup root
            backup_root = tmp_path / "cursor-shuffle-backup"
            if not backup_root.is_dir():
                # Maybe extracted directly
                backup_root = tmp_path

            # Read manifest
            manifest_file = backup_root / BACKUP_MANIFEST_NAME
            if not manifest_file.is_file():
                return False, "Invalid backup: missing manifest"

            manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
            if manifest.get("version", 0) != MANIFEST_VERSION:
                return False, f"Unsupported backup version: {manifest.get('version')}"

            # Read settings
            settings_file = backup_root / SETTINGS_NAME
            restored_settings = {}
            if settings_file.is_file():
                restored_settings = json.loads(settings_file.read_text(encoding="utf-8"))

            # Apply settings
            current_settings = load_settings_file()
            merged = merge_restored_settings(current_settings, restored_settings)
            save_settings_file(merged)

            # Restore themes
            themes_dir = backup_root / THEMES_DIR_NAME
            restored_count = 0
            if themes_dir.is_dir():
                for base in get_user_theme_dirs():
                    base.mkdir(parents=True, exist_ok=True)

                for theme_dir in themes_dir.iterdir():
                    if not theme_dir.is_dir():
                        continue
                    # Determine target location (prefer LOCAL_SHARE_THEMES)
                    target_base = get_user_theme_dirs()[0]
                    target_dir = target_base / theme_dir.name

                    # Safety backup of existing theme
                    if target_dir.exists():
                        safety_backup = Path.home() / ".config" / "cursor-shuffle" / "backups" / theme_dir.name
                        safety_backup.parent.mkdir(parents=True, exist_ok=True)
                        if safety_backup.exists():
                            shutil.rmtree(safety_backup, ignore_errors=True)
                        shutil.move(str(target_dir), str(safety_backup))

                    # Copy restored theme
                    shutil.copytree(theme_dir, target_dir, symlinks=True)
                    restored_count += 1

            return True, f"Restored {restored_count} themes and settings from backup"
    except Exception as e:
        return False, f"Restore failed: {e}"


# ---------------------------------------------------------------------------
# Load settings (re-export from randomizer for convenience)
# ---------------------------------------------------------------------------

def load_settings_file() -> dict:
    from .randomizer import load_settings_file as _load
    return _load()


def save_settings_file(settings: dict) -> None:
    from .randomizer import save_settings_file as _save
    _save(settings)