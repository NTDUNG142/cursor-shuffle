<div align="center">

# Cursor Shuffle

**Manage, preview and *shuffle* Xcursor themes on Linux — with native Windows cursor (.cur/.ani) import built right into the app.**

[![Release](https://img.shields.io/github/v/release/tx207/cursor-shuffle?style=flat-square&color=3584e4)](https://github.com/tx207/cursor-shuffle/releases)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue?style=flat-square)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20Windows-brightgreen?style=flat-square&logo=linux)](https://github.com/tx207/cursor-shuffle)
[![PySide6](https://img.shields.io/badge/PySide6-Qt6-41CD52?style=flat-square&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)

![Cursor Shuffle main window](assets/screenshot-main.png)

*Main window — theme library, live cursor previews and the main actions.*

</div>

## 🎯 Quick Start

### Windows
**Installer (recommended):**
```powershell
# Download from GitHub Releases
# Run: Cursor_Shuffle_Setup_1.1.0_x64.exe
```

**Portable:**
```powershell
# Download Cursor_Shuffle_Portable_1.1.0_x64.zip
# Extract anywhere and run cursor-shuffle.exe
```

### Linux (AppImage)
```bash
chmod +x Cursor_Shuffle-1.1.0-x86_64.AppImage
./Cursor_Shuffle-1.1.0-x86_64.AppImage
```

### From Source (Linux / Windows)
```bash
git clone https://github.com/tx207/cursor-shuffle.git
cd cursor-shuffle
./run.sh            # Linux: creates .venv and installs PySide6
# Windows: .venv\Scripts\python.exe main.py
```

> **No bundled cursor packs** — Cursor Shuffle ships **without any themes**. On first launch, use **Import ▸ Download BLZ cursor packs…** to add cursor sets from the official BLZ channels, or import Windows `.cur`/`.ani` packs.

---

## 📥 BLZ Cursor Packs — Where to Download

Cursor Shuffle ships without bundled themes. The packs used most with this app are the cursor sets by **BLZ** — grab them from the official channels below, then use **Import** in the app to add them to your library (Windows `.cur`/`.ani` packs are converted automatically):

**Official BLZ channels**

- **X (Twitter) — Pixel & Cursor:** [x.com/BLZ_pixel](https://x.com/BLZ_pixel) — BLZ's dedicated side account for pixel art and mouse cursor sets. This is the canonical address to DM for permission and to link credit directly for packs you use.
- **Pixiv:** [pixiv.net/users/5180178](https://www.pixiv.net/users/5180178) — the `BLZ_部落長` page, a full archive of cursor sets with preview images and the original download links.
- [ko-fi.com/blz_404](https://ko-fi.com/blz_404)

**Third-party aggregators (unofficial)**

- **VSThemes:** [vsthemes.org/en/user/BLZ/](https://vsthemes.org/en/user/BLZ/) — a community archive that re-uploads BLZ's cursor sets. Use it only to look up which packs exist; credits/links inside Cursor Shuffle should point straight to the original posts on [X](https://x.com/BLZ_pixel) or Pixiv.

---

## ✨ Highlights

| Feature | Description |
|---|---|
| **One random mechanism + 6 triggers** | Shuffle Bag (draw without repetition) fires on: timer, N presses, startup, scheduled times, per-role, idle |
| **Pin per cursor role** | Fix a specific pack for pointer, text, wait, resize, etc. |
| **Windows `.cur`/`.ani` import** | Pick a ZIP/folder → auto-converts to Xcursor (Linux) or installs via Registry (Windows) |
| **Live previews** | Hover a tile to try the exact cursor (hotspot + animation) |
| **Cross-platform** | Linux: GNOME/KDE/XFCE/Hyprland · Windows: Registry + Win32 APIs |
| **Backup & restore** | Portable ZIP with themes + settings, works across OSes |
| **System tray & hotkeys** | Global shortcut (`Ctrl+Alt+R`), autostart, single-instance |

---

## 🎲 One Random Mechanism — Six Trigger Situations

There is exactly **one** random mechanism: the **Shuffle Bag** — every theme in the pool is used once in random order before reshuffling. You choose **which situation fires it**:

| Situation | How it works | Tuning |
|---|---|---|
| **Time interval** | Rotates every N minutes | Interval (min), reset on manual |
| **After N presses** | Rotates after N Shuffle presses | Presses per rotation (1–100) |
| **On startup** | Rotates once after launch | Delay (0–60 s) |
| **Scheduled times** | Rotates at specific clock times | `HH:MM` list (e.g., `08:00,18:00`) |
| **Per cursor function** | Each role drawn independently | % roles randomised (10–100%) |
| **When idle** | Rotates after N minutes idle | Idle threshold (1–480 min) |

**Conflicts flagged in UI:** per-role + pinned cursors, very short interval + low press count, idle + timer (auto-cooldown prevents double-fire).

> **Note:** Wayland blocks system-wide click tracking. "After N presses" counts *shuffle requests* (button, hotkey, CLI) — works consistently on both Wayland and X11.

---

## 📌 Pin a Fixed Cursor Per Role

In **Automation ▸ Pin a fixed cursor per role**: choose one pack for each of the 15 canonical roles. That role *always* uses that pack's cursor, regardless of shuffle. Changes apply instantly.

---

## 🪟 Windows Cursor Import — No Manual Conversion

1. **Import ▸ Windows cursor (.zip of .cur/.ani)** or **… (folder of .cur/.ani)**
2. Choose your Windows cursor pack (folder or ZIP — may contain `install.inf`)
3. The app reads role mapping from `install.inf` (or infers from filenames like `Arrow.cur`, `Wait.ani`, `Hand.cur`…), and installs directly to the Windows Registry (`HKCU\Control Panel\Cursors`).

**Windows-specific:**
- No `win2xcur` needed — the app writes `.cur`/`.ani` paths directly to Registry
- Theme size: Windows handles DPI scaling automatically
- Portable ZIP backup/restore works cross-platform

---

## 🖥️ Installation Details

### Windows

| Method | Description |
|---|---|
| **NSIS Installer** | `Cursor_Shuffle_Setup_1.1.0_x64.exe` — per-user install to `%LOCALAPPDATA%\Cursor Shuffle`, Start Menu shortcut, optional desktop shortcut & autostart |
| **Portable ZIP** | `Cursor_Shuffle_Portable_1.1.0_x64.zip` — extract anywhere, run `cursor-shuffle.exe`, no admin required |
| **From Source** | `.venv\Scripts\python.exe main.py` (requires PySide6) |

**Data locations (Windows):**
```
%APPDATA%\cursor-shuffle\           # settings.json, backups
%LOCALAPPDATA%\cursor-shuffle\themes\  # imported cursor themes
%LOCALAPPDATA%\cursor-shuffle\cache\   # cache files
```

### Linux (AppImage)

```bash
chmod +x Cursor_Shuffle-1.1.0-x86_64.AppImage
./Cursor_Shuffle-1.1.0-x86_64.AppImage
```

**First run from AppImage** installs a `.desktop` entry to `~/.local/share/applications` so it appears in the App Grid.

**Data locations (Linux):**
```
~/.config/cursor-shuffle/           # settings.json, cursor-originals/
~/.local/share/icons/<Theme>/       # user Xcursor themes
~/.cache/cursor-shuffle/            # cache
```

---

## ⌨️ Shortcuts & CLI

| Action | How |
|---|---|
| Shuffle now | *Shuffle now* button, `Ctrl+Alt+R`, tray, `cursor-shuffle --random` |
| Force shuffle (ignore counter) | `cursor-shuffle --shuffle-force` |
| Set triggers | `cursor-shuffle --set-triggers timer,clicks` (ids: `timer`, `clicks`, `startup`, `schedule`, `per_role`, `idle`) |
| Apply theme by ID | `cursor-shuffle --apply <theme-id>` |
| Set cursor size | `cursor-shuffle --size 32` |
| Show status (JSON) | `cursor-shuffle --status` |
| Run in background | `cursor-shuffle --background` |
| Global hotkey (GNOME) | Enable on Automation tab |

Single-instance: invoking `cursor-shuffle` again raises the existing window.

---

## 🛠️ Development & Packaging

```bash
# Tests (headless Qt)
QT_QPA_PLATFORM=offscreen python3 -m pytest tests/ -q

# Linux: Build AppImage
pip install pyinstaller
./build-appimage.sh        # -> Cursor_Shuffle-<version>-x86_64.AppImage

# Windows: Build installer (run on Windows or in CI)
.venv\Scripts\pip.exe install pyinstaller pywin32 pillow
.venv\Scripts\python.exe -m PyInstaller cursor-shuffle-win.spec
.\build-windows.ps1        # -> Cursor_Shuffle_Setup_<version>_x64.exe + Portable ZIP
```

**CI/CD:** GitHub Actions builds both platforms on tag push (`v*`):
- `ubuntu-latest` → AppImage (zstd compressed, FUSE 3 runtime)
- `windows-latest` → NSIS Installer + Portable ZIP

---

## 📦 Compact Architecture

```
main.py                     thin entrypoint (--version needs no Qt)
cursor_shuffle/
├── app.py                  CLI + GUI bootstrap (lazy Qt imports)
├── platform_factory.py     # Runtime OS detection -> backend
├── platform_backend.py     # Linux: gsettings/dconf/GTK/KDE/Hyprland
├── platform_backend_win.py # Windows: Registry/Win32/NSIS
├── ui.py                   # PySide6 UI (toasts, progress, async previews)
├── randomizer.py           # Shuffle Bag + triggers + pins + migration
├── windows_cursor.py       # .cur/.ani parser + install.inf → Xcursor
├── xcursor.py              # Xcursor parser (QImage), LRU cache, scanner
├── cursor_customization.py # Theme remapping + per-role mixed themes
├── backup.py               # Portable backup/restore (manifest + themes)
├── distro_info.py          # os-release based distribution detection
├── gnome_cursor_theme.py   # Generates cursors_scalable for GNOME Shell
├── archive_safe.py         # Safe ZIP/TAR extraction (path traversal protection)
└── i18n.py                 # Translation (vi/en)
```

---

## ❓ Troubleshooting

| Issue | Fix |
|---|---|
| **Cursor doesn't change in some windows** | Close/reopen affected apps (Flatpak/XWayland on Linux; Explorer on Windows) |
| **No tray icon on GNOME** | Enable *App Indicator* extension or use "Minimize to Dock" close behavior |
| **Windows import fails** | Ensure `.cur`/`.ani` files are valid; check `install.inf` format |
| **Theme not in library** | Needs `index.theme` + `cursors/` folder; press *Refresh* after manual copy |
| **AppImage won't start on FUSE3-only distro** | Run with `APPIMAGE_EXTRACT_AND_RUN=1 ./Cursor_Shuffle-*.AppImage` |

---

## 📄 License

GPL-3.0 — see [LICENSE](LICENSE)

---

<div align="center">

⭐ **Star this repo** if Cursor Shuffle makes your desktop feel more alive every day.

</div>