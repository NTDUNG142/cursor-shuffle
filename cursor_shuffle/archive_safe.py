"""Safe archive extraction (ZIP/TAR) with path traversal protection."""

from __future__ import annotations

import io
import os
import tarfile
import zipfile
from pathlib import Path


def extract_themes_safely(archive_path: Path, dest: Path) -> list[Path]:
    """Extract a theme archive (ZIP or TAR) safely.

    Returns list of extracted theme directories.
    Raises ValueError on unsafe paths or invalid archives.
    """
    dest.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest.resolve()

    if zipfile.is_zipfile(archive_path):
        return _extract_zip_safely(archive_path, dest, dest_resolved)
    elif tarfile.is_tarfile(archive_path):
        return _extract_tar_safely(archive_path, dest, dest_resolved)
    else:
        raise ValueError("Unsupported archive format")


def _extract_zip_safely(archive_path: Path, dest: Path, dest_resolved: Path) -> list[Path]:
    """Extract ZIP with path traversal protection."""
    extracted_dirs: set[Path] = set()

    with zipfile.ZipFile(archive_path) as archive:
        # First pass: validate all paths
        for member in archive.infolist():
            target = (dest / member.filename).resolve()
            if not target.is_relative_to(dest_resolved):
                raise ValueError(f"Unsafe path in archive: {member.filename}")

        # Second pass: extract
        archive.extractall(dest)

        # Find theme directories (those with index.theme)
        for member in archive.infolist():
            if member.filename.endswith("/index.theme") or member.filename == "index.theme":
                theme_dir = (dest / member.filename).parent
                extracted_dirs.add(theme_dir)

    return list(extracted_dirs)


def _extract_tar_safely(archive_path: Path, dest: Path, dest_resolved: Path) -> list[Path]:
    """Extract TAR with path traversal protection (Python 3.12+ data_filter)."""
    extracted_dirs: set[Path] = set()

    # Use data_filter if available (Python 3.12+)
    if hasattr(tarfile, "data_filter"):
        # Custom filter to block absolute paths and symlinks outside dest
        def safe_filter(member: tarfile.TarInfo, path: str) -> tarfile.TarInfo | None:
            target = (dest / member.name).resolve()
            if not target.is_relative_to(dest_resolved):
                raise ValueError(f"Unsafe path in archive: {member.name}")
            # Block absolute symlinks
            if member.issym() or member.islnk():
                link_target = member.linkname
                if os.path.isabs(link_target):
                    return None
                # Resolve relative symlink target
                link_target_path = (dest / os.path.dirname(member.name) / link_target).resolve()
                if not link_target_path.is_relative_to(dest_resolved):
                    return None
            return member

        with tarfile.open(archive_path, "r", data_filter=safe_filter) as archive:
            archive.extractall(dest)
    else:
        # Python < 3.12: manual validation
        with tarfile.open(archive_path, "r") as archive:
            for member in archive.getmembers():
                target = (dest / member.name).resolve()
                if not target.is_relative_to(dest_resolved):
                    raise ValueError(f"Unsafe path in archive: {member.name}")
                if member.issym() or member.islnk():
                    link_target = member.linkname
                    if os.path.isabs(link_target):
                        continue  # Skip absolute symlinks
                    link_target_path = (dest / os.path.dirname(member.name) / link_target).resolve()
                    if not link_target_path.is_relative_to(dest_resolved):
                        continue
            archive.extractall(dest)

    # Find theme directories
    for root, dirs, files in os.walk(dest):
        if "index.theme" in files:
            extracted_dirs.add(Path(root))

    return list(extracted_dirs)


def export_theme_zip(theme_dir: Path, output_path: Path) -> None:
    """Export a theme directory to ZIP, rejecting external symlinks."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    theme_resolved = theme_dir.resolve()

    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for root, dirs, files in os.walk(theme_dir):
            root_path = Path(root)
            for file in files:
                file_path = root_path / file
                arcname = file_path.relative_to(theme_dir.parent)

                # Check if it's a symlink
                if file_path.is_symlink():
                    try:
                        target = file_path.resolve()
                        if not target.is_relative_to(theme_resolved):
                            raise ValueError(f"Symlink points outside theme: {file_path}")
                    except OSError:
                        raise ValueError(f"Invalid symlink: {file_path}")

                zf.write(file_path, arcname)