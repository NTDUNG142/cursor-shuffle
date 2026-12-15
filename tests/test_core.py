"""Headless unit tests for CursorPack Manager."""
from __future__ import annotations

import os
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QGuiApplication

from cursorpack_manager.archive_safe import extract_themes_safely, validate_internal_symlinks
from cursorpack_manager.randomizer import compute_next_random, load_settings_file, save_settings_file
from cursorpack_manager.xcursor import parse_xcursor, resolve_theme_inheritance_chain


def make_synthetic_xcursor(path: Path, size: int = 16) -> None:
    # Header: magic(4), header_size(16), version(0x10000), ntoc(1)
    header = struct.pack("<4sIII", b"Xcur", 16, 0x10000, 1)
    toc_pos = 16 + 12
    toc = struct.pack("<III", 0xFFFD0002, size, toc_pos)
    chunk_hdr = struct.pack("<IIIIIIIII", 36, 0xFFFD0002, size, 1, size, size, 2, 2, 50)
    pixels = b"\x00\x80\xff\xff" * (size * size)
    path.write_bytes(header + toc + chunk_hdr + pixels)


class TestCursorPackManager(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QGuiApplication.instance() or QGuiApplication([])

    def test_xcursor_binary_parse(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfile = Path(tmp) / "left_ptr"
            make_synthetic_xcursor(cfile, size=24)
            frames = parse_xcursor(cfile, preferred_size=24)
            self.assertEqual(len(frames), 1)
            pix, xhot, yhot, delay = frames[0]
            self.assertEqual((pix.width(), pix.height(), xhot, yhot, delay), (24, 24, 2, 2, 50))

    def test_shuffle_bag_non_repeating(self) -> None:
        themes = [{"id": f"t{i}", "user": True} for i in range(4)]
        settings = {
            "random_pool_mode": "all",
            "active_theme": "",
            "shuffle_bag": [],
        }
        seen = []
        for _ in range(4):
            choice, bag = compute_next_random(themes, settings)
            self.assertIsNotNone(choice)
            seen.append(choice["id"])
            settings["active_theme"] = choice["id"]
            settings["shuffle_bag"] = bag
        self.assertEqual(len(set(seen)), 4)

    def test_atomic_settings_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_file = Path(tmp) / "settings.json"
            data = {"active_theme": "Miku-Cursor", "size": 32}
            save_settings_file(data, cfg_file)
            loaded = load_settings_file(cfg_file)
            self.assertEqual(loaded["active_theme"], "Miku-Cursor")
            self.assertEqual(loaded["size"], 32)

    def test_symlink_escape_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            theme_dir = Path(tmp) / "evil-theme"
            (theme_dir / "cursors").mkdir(parents=True)
            (theme_dir / "index.theme").write_text("[Icon Theme]\nName=Evil\n")
            os.symlink("/etc/passwd", theme_dir / "cursors" / "left_ptr")
            with self.assertRaises(ValueError):
                validate_internal_symlinks(theme_dir)

    def test_archive_extraction_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            zpath = tmp_p / "pack.zip"
            with zipfile.ZipFile(zpath, "w") as z:
                z.writestr("DemoPack/index.theme", "[Icon Theme]\nName=Demo\n")
                z.writestr("DemoPack/cursors/left_ptr", b"dummy")
            found = extract_themes_safely(zpath, tmp_p / "stage")
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0].name, "DemoPack")


if __name__ == "__main__":
    unittest.main()
