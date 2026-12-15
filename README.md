# Cursor Manager

Manage, customize, and preview animated Xcursor themes optimized for **GNOME Linux** and **Flatpak**.

## Features

- **Live Animated Preview:** Preview multi-frame animated cursors (`.Xcur`) over light or dark checkered backgrounds, with full support for parent theme inheritance (`Inherits=`).
- **Non-Destructive Per-Cursor Customization:** Search and swap individual cursor roles using filterable combo boxes while browsing the full scrollable cursor grid. Reset a single role with **Default** or revert everything with **Restore Original**—your original theme files are never modified.
- **Anti-Repeat Theme Rotation:** Uses a **Shuffle Bag** algorithm to cycle randomly through all selected cursor packs before repeating any pack.
- **Seamless GNOME Integration:**
  - Autostarts in the background on login (`--background` via XDG Autostart / Background Portal).
  - Toggles global rotation shortcuts directly in GNOME Settings (`custom-keybindings`).
  - Grants or revokes `~/.icons` and GTK cursor config access for other Flatpak apps (`flatpak override --user`).
  - Applies cursor size changes live as soon as you release the slider.
- **Flatpak & GNOME Shell Ready:**
  - Automatically detects Flatpak sandboxes (`/.flatpak-info`), scans available cursor theme directories, updates settings through host `dconf`, and validates symlinks during archive extraction.
  - Automatically generates scalable SVG/metadata in user data when applying classic Xcursor themes so GNOME Shell renders them properly without touching original files.

---

## Installation

### Option 1: Install via Flatpak (Recommended)

Install `flatpak` and `flatpak-builder`, then add KDE and Flathub repositories if they are not already configured:

```bash
flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
sudo apt install flatpak flatpak-builder
```

Build and install the application for the current user:

```bash
git clone https://github.com/tx207/cursor-manager.git
cd cursor-manager

flatpak-builder --force-clean --user --install --repo=repo build-dir flatpak/io.github.tx207.cursor-manager.yml
```

The Flatpak manifest builds from the pinned GitHub commit declared in `flatpak/io.github.tx207.cursor-manager.yml`. A local uncommitted change is therefore not included in the Flatpak build until it is committed and pushed, and the manifest's `commit` value is updated.

Once installed, launch **Cursor Manager** from your GNOME application grid or run:

```bash
flatpak run io.github.tx207.cursor-manager
```

### Option 2: Run from Source

Use Python 3.10 or newer. The launcher can create a virtual environment and install dependencies from `requirements.txt` automatically:

```bash
git clone https://github.com/tx207/cursor-manager.git
cd cursor-manager
./run.sh
```

To manage the environment manually:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 main.py
```

---

## Quick Start

1. **Download or convert** a cursor theme (see sections below).
2. **Import the theme in the app**, or place it in `$XDG_DATA_HOME/icons/` (usually `~/.local/share/icons/`) so its structure looks like:
   ```text
   $XDG_DATA_HOME/icons/
   └── Your-Cursor-Theme/
       ├── index.theme
       └── cursors/
   ```
3. **Open Cursor Manager** and click **Refresh** to load your new packs.
4. **Select a pack** to preview or customize individual cursor roles, **tick the checkboxes** on the packs you want in your rotation pool, and click **Apply**.

---

## Where to Find Cursor Packs

### Recommended Creator: BLZ Packs
**BLZ** creates high-quality, game-inspired animated cursor themes, including:
- **Wuthering Waves** cursor pack
- **Honkai: Star Rail** cursor pack

You can find BLZ's collections on [VSThemes](https://www.vsthemes.org/) or [DeviantArt](https://www.deviantart.com/). Download an archive and import it in Cursor Manager, or extract it to `$XDG_DATA_HOME/icons/` (usually `~/.local/share/icons/`).

### Free Cursor Pack Repositories
- **[OpenCursor](https://opencursor.org/)** — Community-curated, ready-to-use Xcursor themes.
- **[GNOME-Look.org](https://www.gnome-look.org/)** — Browse the **Cursors** section for thousands of Linux themes.
- **[VSThemes](https://www.vsthemes.org/)** — Desktop themes, icon packs, and animated cursors.
- **[DeviantArt](https://www.deviantart.com/)** — Search for `"xcursor"` or `"cursor theme"` (if you download a Windows `.ani`/`.cur` pack, see the conversion guide below).
- **[GitHub](https://github.com/search?q=xcursor+theme&type=repositories)** — Open-source cursor themes and ports.

---

## Converting Windows Cursors (`.ani` / `.cur`) to Linux

Many packs on DeviantArt or VSThemes ship as Windows cursor archives (`.ani` and `.cur` files with an `install.inf`). You can convert them using [`win2xcur`](https://github.com/quantum5/win2xcur):

```bash
pip install win2xcur
```

> **Important:** `win2xcur` converts image data into Xcursor format, **but it does not rename files or create X11 symlinks**. If you copy its raw output directly into `$XDG_DATA_HOME/icons/`, almost every cursor role (resize handles, links, text selection, drag-and-drop) will be missing. Follow the 4 steps below to build a complete Linux cursor theme.

### 1. Extract and Convert

```bash
unzip pack.zip -d src
cat src/install.inf          # Check which file maps to each Windows cursor role

mkdir -p raw My-Theme/cursors
win2xcur -o raw src/*.ani    # Add src/*.cur if the pack also includes .cur files
```

### 2. Rename the 15 Core Files to Canonical Xcursor Names

Copy the 15 converted files from `raw/` into `My-Theme/cursors/` and rename them according to `install.inf` (ignore `Pin` and `Person`):

| Windows Role (`install.inf`) | Common Filename | Canonical Xcursor Name |
| :--- | :--- | :--- |
| `Arrow` | `Normal`, `Pointer` | `default` |
| `Hand` | `Link` | `pointer` |
| `Wait` | `Busy` | `wait` |
| `AppStarting` | `Working` | `progress` |
| `Help` | `Help` | `help` |
| `Crosshair` | `Precision` | `crosshair` |
| `IBeam` | `Text` | `text` |
| `NWPen` | `Handwriting` | `pencil` |
| `No` | `Unavailable` | `not-allowed` |
| `SizeNS` | `Vertical` | `size_ver` |
| `SizeWE` | `Horizontal` | `size_hor` |
| `SizeNWSE` | `Diagonal1` | `size_fdiag` |
| `SizeNESW` | `Diagonal2` | `size_bdiag` |
| `SizeAll` | `Move` | `fleur` |
| `UpArrow` | `Alternate` | `up-arrow` |

### 3. Generate All Required Xcursor Alias Symlinks

Run this script inside `My-Theme/cursors/` to create all standard X11, Wayland, and legacy MD5 hex symlinks pointing to your 15 core files:

<details>
<summary><b>Click to expand symlink generation script</b></summary>

```bash
cd My-Theme/cursors

while read -r target aliases; do
  for a in $aliases; do ln -sf "$target" "$a"; done
done << 'EOF'
default left_ptr arrow alias copy link context-menu grab openhand dnd-copy dnd-link dotbox dot_box_mask icon target zoom-in zoom-out pirate center_ptr color-picker down-arrow left-arrow right-arrow draft_large draft_small draped_box ll_angle lr_angle ul_angle ur_angle top_left_arrow right_ptr top_left_corner top_right_corner top_side bottom_side left_side right_side top_tee bottom_tee left_tee right_tee sb_down_arrow sb_left_arrow sb_right_arrow vertical-text wayland-cursor x-cursor X_cursor 1081e37283d90000800003c07f3ef6bf 3085a0e285430894940527032f8b26df 6407b0e94181790501fd1e167b474872 640fb0e74195791501fd1ed57b41487f a2a266d0498c3104214a47bd64ab0fc8 b66166c04f8c3109214a4fbd64a50fc8
pointer hand hand1 hand2 pointing_hand 9d800788f1b08800ae810202380a0822 e29285e634086352946a0e7090d73106
wait watch
progress left_ptr_watch half-busy 00000000000000020006000e7e9ffc3f 08e8e1c95fe2fc01f976f1e063a24ccd 3ecb610c1bf2410f44200f48c40d3599
help question_arrow whats_this left_ptr_help 5c6cd98b3f3ebcb1f9c7f1c204630408 d9ce0ab605698f320427677b458ad60b
crosshair cross plus cell tcross cross_reverse diamond_cross
text xterm ibeam
pencil draft
not-allowed forbidden no-drop dnd-no-drop circle crossed_circle 03b6e0fcb3499374a867c041f52298f0
size_ver ns-resize n-resize s-resize row-resize split_v v_double_arrow double_arrow sb_v_double_arrow size-ver 2870a09082c103050810ffdffffe0204 00008160000006810000408080010102
size_hor ew-resize e-resize w-resize col-resize split_h h_double_arrow sb_h_double_arrow size-hor 028006030e0e7ebffc7f7070c0600140 14fef782d02440884392942c11205230
size_fdiag nwse-resize nw-resize se-resize bd_double_arrow size-fdiag c7088f0f3e6c8088236ef8e1e3e70000
size_bdiag nesw-resize ne-resize sw-resize fd_double_arrow size-bdiag fcf1c3c7cd4491d801f1e1c78f100000
fleur move size_all grabbing closedhand dnd-move dnd-none dnd-ask all-scroll fcf21c00b30f7e3f83fe0dfd12e71cff 4498f0e0c1937ffe01fd06f973665830 9081237383d90e509aa00f00170e968f
up-arrow sb_up_arrow
EOF
```

</details>

### 4. Create `index.theme`, Verify, and Install

Create `My-Theme/index.theme` (the `[Cursor]` section header is required):

```ini
[Icon Theme]
Name=My Theme
Inherits=Adwaita

[Cursor]
```

Verify that there are no broken symlinks or invalid files, then install to the XDG user icon directory:

```bash
cd My-Theme
find cursors -xtype l          # Should output nothing (no broken symlinks)
for f in cursors/*; do
  file "$(readlink -f "$f")" | grep -q 'Xcursor data' || echo "INVALID: $f"
done

icons_dir="${XDG_DATA_HOME:-$HOME/.local/share}/icons"
mkdir -p "$icons_dir" && cp -r ../My-Theme "$icons_dir/"
```

---

## Flatpak Linting (For Contributors)

To validate the Flathub manifest and build repository:

```bash
flatpak run --command=flatpak-builder-lint org.flatpak.Builder manifest flatpak/io.github.tx207.cursor-manager.yml
flatpak run --command=flatpak-builder-lint org.flatpak.Builder repo repo
```

## License

GPL-3.0-only
