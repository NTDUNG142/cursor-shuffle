"""Generate cursors_scalable directory for GNOME Shell (Wayland).

GNOME Shell on Wayland requires a scalable cursor theme (SVG-based) for
proper scaling. This module generates a minimal scalable theme that
references the Xcursor theme's PNG frames.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from .randomizer import CANONICAL_ROLES
from .xcursor import extract_preview_frames, get_user_theme_dirs, load_theme_info


SCALABLE_THEME_DIR = Path.home() / ".local" / "share" / "icons" / "cursor-shuffle-scalable"


def _generate_svg_cursor(png_data: bytes, size: int, xhot: int, yhot: int) -> str:
    """Generate a minimal SVG that embeds the PNG as an image."""
    import base64
    png_b64 = base64.b64encode(png_data).decode("ascii")
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {size} {size}">
  <image x="0" y="0" width="{size}" height="{size}" href="data:image/png;base64,{png_b64}"/>
</svg>'''


def ensure_scalable_cursor_theme(
    theme_path: Path,
    theme_id: str,
    size: int,
    icons_root: Path,
) -> tuple[bool, str]:
    """Generate a scalable cursor theme for GNOME Shell.

    Returns (success, message).
    """
    try:
        theme_info = load_theme_info(theme_path)
        if not theme_info:
            return False, f"Theme not found: {theme_id}"

        # Create scalable theme directory
        scalable_dir = icons_root / f"{theme_id}-scalable"
        cursors_dir = scalable_dir / "cursors"
        scalable_dir.mkdir(parents=True, exist_ok=True)
        cursors_dir.mkdir(exist_ok=True)

        # Generate SVG for each canonical role
        for role in CANONICAL_ROLES:
            frames = extract_preview_frames(theme_path, role, preferred_size=size)
            if not frames:
                continue
            png_data, xhot, yhot, delay = frames[0]

            # For scalable theme, we create an SVG that references the PNG
            # GNOME's scalable cursor theme format uses .cursor files that are SVGs
            svg_content = _generate_svg_cursor(png_data, size, xhot, yhot)
            cursor_file = cursors_dir / role
            cursor_file.write_text(svg_content, encoding="utf-8")

        # Create symlinks for aliases
        from .windows_cursor import SYMLINK_ALIASES
        for anchor, aliases in SYMLINK_ALIASES.items():
            if (cursors_dir / anchor).exists():
                for alias in aliases:
                    link = cursors_dir / alias
                    if not link.exists() and not link.is_symlink():
                        try:
                            os.symlink(anchor, link)
                        except OSError:
                            pass

        # Write index.theme
        (scalable_dir / "index.theme").write_text(
            "[Icon Theme]\n"
            f"Name={theme_id} (Scalable)\n"
            f"Comment=Scalable version for GNOME Shell\n"
            f"Inherits={theme_id}\n"
            "Scalable=true\n",
            encoding="utf-8",
        )

        return True, f"Generated scalable theme at {scalable_dir}"
    except Exception as e:
        return False, f"Failed to generate scalable theme: {e}"


def remove_scalable_cursor_theme(theme_id: str, icons_root: Path) -> None:
    """Remove generated scalable theme."""
    scalable_dir = icons_root / f"{theme_id}-scalable"
    if scalable_dir.is_dir():
        shutil.rmtree(scalable_dir, ignore_errors=True)