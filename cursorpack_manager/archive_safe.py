"""Safe archive extraction with Path Traversal and symlink validation."""
from __future__ import annotations

import os
import shutil
import tarfile
import zipfile
from pathlib import Path


def validate_internal_symlinks(theme_dir: Path) -> None:
    """Ensure every symlink inside theme_dir resolves strictly inside theme_dir."""
    root_resolved = theme_dir.resolve()
    for dirpath, dirnames, filenames in os.walk(theme_dir, followlinks=False):
        base = Path(dirpath)
        for name in [*dirnames, *filenames]:
            entry = base / name
            if entry.is_symlink():
                raw_target = os.readlink(entry)
                target_path = Path(raw_target)
                if target_path.is_absolute():
                    raise ValueError(f"Symlink tuyệt đối không hợp lệ: {entry.name} -> {raw_target}")
                resolved_target = (entry.parent / target_path).resolve()
                if not resolved_target.is_relative_to(root_resolved):
                    raise ValueError(
                        f"Phát hiện symlink thoát ra ngoài thư mục theme: {entry.name} -> {raw_target}"
                    )


def extract_themes_safely(archive_path: Path, staging_dir: Path) -> list[Path]:
    """Extract ZIP or TAR archive safely into staging_dir and return valid Xcursor theme directories."""
    shutil.rmtree(staging_dir, ignore_errors=True)
    staging_dir.mkdir(parents=True, exist_ok=True)
    staging_resolved = staging_dir.resolve()

    if zipfile.is_zipfile(archive_path):
        with zipfile.ZipFile(archive_path) as z:
            for m in z.infolist():
                dest = (staging_dir / m.filename).resolve()
                if not dest.is_relative_to(staging_resolved):
                    raise ValueError("Archive chứa đường dẫn không an toàn (Path Traversal).")
            z.extractall(staging_dir)
    elif tarfile.is_tarfile(archive_path):
        with tarfile.open(archive_path) as tar:
            for m in tar.getmembers():
                dest = (staging_dir / m.name).resolve()
                if not dest.is_relative_to(staging_resolved):
                    raise ValueError("Archive chứa đường dẫn không an toàn (Path Traversal).")
                if m.ischr() or m.isblk() or m.isfifo():
                    raise ValueError("Archive chứa tệp thiết bị không hợp lệ.")
            try:
                tar.extractall(staging_dir, filter="data")
            except TypeError:
                tar.extractall(staging_dir)
    else:
        raise ValueError("Định dạng archive không được hỗ trợ.")

    candidates: list[Path] = []
    for root, _dirs, files in os.walk(staging_dir):
        rp = Path(root)
        if "index.theme" in files and (rp / "cursors").is_dir():
            validate_internal_symlinks(rp)
            candidates.append(rp)

    if not candidates:
        raise ValueError("Không tìm thấy theme Xcursor hợp lệ (cần có index.theme và thư mục cursors/).")

    return candidates


def export_theme_zip(theme_dir: Path, dest_zip: Path) -> None:
    with zipfile.ZipFile(dest_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for f in theme_dir.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(theme_dir.parent))
