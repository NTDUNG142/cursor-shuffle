"""CLI & Single-Instance GUI bootstrap for CursorPack Manager."""
from __future__ import annotations

import json
import sys
import time

from PySide6.QtWidgets import QApplication

from . import APP_ID, APP_NAME, APP_VERSION
from .platform_backend import apply_theme, send_ipc_command
from .randomizer import compute_next_random, load_settings_file, save_settings_file
from .ui import ADWAITA_STYLESHEET, MainWindow
from .xcursor import scan_themes


def run_headless_cli(args: list[str]) -> int:
    """Handle CLI flags (`--version`, `--status`, `--random`, `--apply <id>`, `--size <px>`)."""
    if "--version" in args or "-v" in args:
        print(f"{APP_NAME} {APP_VERSION}")
        return 0

    if "--status" in args:
        sent, resp = send_ipc_command("STATUS")
        if sent:
            print(resp)
            return 0
        settings = load_settings_file()
        out = {
            "active_theme": settings.get("active_theme", ""),
            "size": int(settings.get("size", 24)),
            "shuffle_bag_remaining": len(settings.get("shuffle_bag", [])),
            "random_enabled": bool(settings.get("random_enabled", False)),
        }
        print(json.dumps(out, ensure_ascii=False))
        return 0

    if "--size" in args:
        idx = args.index("--size")
        if idx + 1 >= len(args) or not args[idx + 1].isdigit():
            print("Missing integer size (16-64) after --size", file=sys.stderr)
            return 2
        size_val = max(16, min(64, int(args[idx + 1])))
        sent, resp = send_ipc_command(f"SIZE:{size_val}")
        if sent:
            print(resp)
            return 0
        settings = load_settings_file()
        tid = settings.get("active_theme", "")
        if tid:
            apply_theme(tid, size_val)
        settings["size"] = size_val
        save_settings_file(settings)
        print(f"SIZE:{size_val}")
        return 0

    if "--random" in args:
        sent, resp = send_ipc_command("RANDOM")
        if sent:
            print(resp)
            return 0
        settings = load_settings_file()
        themes = scan_themes()
        choice, new_bag = compute_next_random(themes, settings)
        if not choice:
            print("NO_THEMES", file=sys.stderr)
            return 1
        size = int(settings.get("size", 24))
        apply_theme(choice["id"], size)
        settings["active_theme"] = choice["id"]
        settings["shuffle_bag"] = new_bag
        settings["last_random_at"] = time.time()
        save_settings_file(settings)
        print(f"APPLIED:{choice['id']}")
        return 0

    if "--apply" in args:
        idx = args.index("--apply")
        if idx + 1 >= len(args):
            print("Missing theme ID after --apply", file=sys.stderr)
            return 2
        tid = args[idx + 1]
        sent, resp = send_ipc_command(f"APPLY:{tid}")
        if sent:
            print(resp)
            return 0
        settings = load_settings_file()
        size = int(settings.get("size", 24))
        apply_theme(tid, size)
        settings["active_theme"] = tid
        save_settings_file(settings)
        print(f"APPLIED:{tid}")
        return 0

    return -1


def main() -> None:
    args = sys.argv[1:]
    cli_code = run_headless_cli(args)
    if cli_code >= 0:
        sys.exit(cli_code)

    background_mode = "--background" in args

    # Single-instance check
    if not background_mode:
        sent, _ = send_ipc_command("SHOW")
        if sent:
            sys.exit(0)
    else:
        sent, _ = send_ipc_command("STATUS")
        if sent:
            sys.exit(0)

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setDesktopFileName(APP_ID)
    app.setStyleSheet(ADWAITA_STYLESHEET)

    w = MainWindow(start_hidden=background_mode)
    if background_mode:
        if w.tray is not None and w.tray.isVisible() and w.tray_supported:
            w.hide()
        else:
            w.showMinimized()
    else:
        w.show()

    sys.exit(app.exec())
