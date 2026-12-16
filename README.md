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

### Recommended: Download the AppImage

Download the latest `Cursor_Manager-*-x86_64.AppImage` from the
[GitHub Releases](https://github.com/tx207/cursor-manager/releases/latest)
page. No Python, Flatpak, or system-wide installation is needed.

On GNOME, right-click the downloaded file, open **Properties → Permissions**,
enable **Allow executing file as program**, then double-click it. Alternatively,
make the downloaded AppImage executable from a terminal:

```bash
chmod +x ~/Downloads/Cursor_Manager-*-x86_64.AppImage
```

Then double-click the downloaded file to launch it.

On first launch, the AppImage creates a desktop launcher and installs its icon
under `$XDG_DATA_HOME` (normally `~/.local/share`), so you can open Cursor
Manager from the application menu next time. If you move the AppImage, launch
it once from its new location to update the launcher.

### Alternative: Run from source

For development, clone the repository and run `run.sh`. It creates a virtual
environment and installs the required packages automatically:

```bash
git clone https://github.com/tx207/cursor-manager.git
cd cursor-manager
./run.sh
```

---

## Quick Start

1. **Download a Linux Xcursor theme or convert a Windows pack** (see sections below).
2. **Import the Xcursor theme in the app**, or place it in `$XDG_DATA_HOME/icons/` (usually `~/.local/share/icons/`) so its structure looks like:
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

You can find BLZ's collections on [VSThemes](https://www.vsthemes.org/) or [DeviantArt](https://www.deviantart.com/). Import an archive directly only if it already contains a Linux Xcursor theme; convert Windows `.ani` / `.cur` packs using the guide below first. You can also extract a ready-to-use Xcursor theme to `$XDG_DATA_HOME/icons/` (usually `~/.local/share/icons/`).

### Free Cursor Pack Repositories
- **[OpenCursor](https://opencursor.org/)** — Community-curated, ready-to-use Xcursor themes.
- **[GNOME-Look.org](https://www.gnome-look.org/)** — Browse the **Cursors** section for thousands of Linux themes.
- **[VSThemes](https://www.vsthemes.org/)** — Desktop themes, icon packs, and animated cursors.
- **[DeviantArt](https://www.deviantart.com/)** — Search for `"xcursor"` or `"cursor theme"` (if you download a Windows `.ani`/`.cur` pack, see the conversion guide below).
- **[GitHub](https://github.com/search?q=xcursor+theme&type=repositories)** — Open-source cursor themes and ports.

---

## Converting Windows Cursors (`.ani` / `.cur`) to Linux

Windows cursor packs often contain `.ani` or `.cur` files. Convert these to
Linux Xcursor format with [`win2xcur`](https://github.com/quantum5/win2xcur).
Packs that include `install.inf` can use the automated conversion below;
without it, follow the manual conversion steps. Install `pipx` with your
distribution's package manager if it is not already available (for example,
`sudo apt install pipx` on Debian or Ubuntu).

```bash
pipx install win2xcur
```

> **Important:** `win2xcur` converts image data, but does not rename files or
> create X11/Wayland aliases. Do not copy its raw output directly into your
> icons directory; the theme also needs canonical cursor names, aliases, and an
> `index.theme` file.

### Automated conversion (packs with `install.inf`)

Set `SRC` to the downloaded ZIP or to an extracted folder containing
`install.inf`. If the archive has both animated and static folders (such as
`Cursors/` and `Static/`), the script prefers a folder whose path contains
`cursor`; set `SRC` to the static folder to use those files instead.

The script reads Windows cursor-role mappings, converts and renames the
available cursors, creates standard aliases, validates the output, and installs
the theme under `$XDG_DATA_HOME/icons/`. It rejects unsafe ZIP paths and will
not overwrite a theme with the same folder name.

```bash
SRC="pack.zip"
THEME_NAME="My-Theme"

python3 - "$SRC" "$THEME_NAME" <<'PY'
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

KEY_TO_XCURSOR = {
    "pointer": "default", "link": "pointer", "busy": "wait", "work": "progress",
    "help": "help", "cross": "crosshair", "text": "text", "hand": "pencil",
    "unavailiable": "not-allowed", "unavailable": "not-allowed",
    "vert": "size_ver", "horz": "size_hor", "dgn1": "size_fdiag",
    "dgn2": "size_bdiag", "move": "fleur", "alternate": "up-arrow",
}
POSITIONAL_XCURSOR = [
    "default", "help", "progress", "wait", "crosshair", "text", "pencil",
    "not-allowed", "size_ver", "size_hor", "size_fdiag", "size_bdiag",
    "fleur", "up-arrow", "pointer",
]
SYMLINKS = {
    "default": "left_ptr arrow alias copy link context-menu grab openhand dnd-copy dnd-link dotbox dot_box_mask icon target zoom-in zoom-out pirate center_ptr color-picker down-arrow left-arrow right-arrow draft_large draft_small draped_box ll_angle lr_angle ul_angle ur_angle top_left_arrow right_ptr top_left_corner top_right_corner top_side bottom_side left_side right_side top_tee bottom_tee left_tee right_tee sb_down_arrow sb_left_arrow sb_right_arrow vertical-text wayland-cursor x-cursor X_cursor 1081e37283d90000800003c07f3ef6bf 3085a0e285430894940527032f8b26df 6407b0e94181790501fd1e167b474872 640fb0e74195791501fd1ed57b41487f a2a266d0498c3104214a47bd64ab0fc8 b66166c04f8c3109214a4fbd64a50fc8".split(),
    "pointer": "hand hand1 hand2 pointing_hand 9d800788f1b08800ae810202380a0822 e29285e634086352946a0e7090d73106".split(),
    "wait": ["watch"],
    "progress": "left_ptr_watch half-busy 00000000000000020006000e7e9ffc3f 08e8e1c95fe2fc01f976f1e063a24ccd 3ecb610c1bf2410f44200f48c40d3599".split(),
    "help": "question_arrow whats_this left_ptr_help 5c6cd98b3f3ebcb1f9c7f1c204630408 d9ce0ab605698f320427677b458ad60b".split(),
    "crosshair": "cross plus cell tcross cross_reverse diamond_cross".split(),
    "text": "xterm ibeam".split(),
    "pencil": ["draft"],
    "not-allowed": "forbidden no-drop dnd-no-drop circle crossed_circle 03b6e0fcb3499374a867c041f52298f0".split(),
    "size_ver": "ns-resize n-resize s-resize row-resize split_v v_double_arrow double_arrow sb_v_double_arrow size-ver 2870a09082c103050810ffdffffe0204 00008160000006810000408080010102".split(),
    "size_hor": "ew-resize e-resize w-resize col-resize split_h h_double_arrow sb_h_double_arrow size-hor 028006030e0e7ebffc7f7070c0600140 14fef782d02440884392942c11205230".split(),
    "size_fdiag": "nwse-resize nw-resize se-resize bd_double_arrow size-fdiag c7088f0f3e6c8088236ef8e1e3e70000".split(),
    "size_bdiag": "nesw-resize ne-resize sw-resize fd_double_arrow size-bdiag fcf1c3c7cd4491d801f1e1c78f100000".split(),
    "fleur": "move size_all grabbing closedhand dnd-move dnd-none dnd-ask all-scroll fcf21c00b30f7e3f83fe0dfd12e71cff 4498f0e0c1937ffe01fd06f973665830 9081237383d90e509aa00f00170e968f".split(),
    "up-arrow": ["sb_up_arrow"],
}

src = Path(sys.argv[1]).expanduser().resolve()
theme_name = sys.argv[2]
dir_name = re.sub(r"[^A-Za-z0-9._-]+", "-", theme_name).strip("-") or "My-Theme"
display_name = theme_name.replace("-", " ")
if not src.exists():
    sys.exit(f"Source does not exist: {src}")

with tempfile.TemporaryDirectory() as tmp:
    tmp_path = Path(tmp)
    if src.is_file() and src.suffix.lower() == ".zip":
        root = tmp_path / "src"
        root.mkdir()
        with zipfile.ZipFile(src) as archive:
            root_resolved = root.resolve()
            for member in archive.infolist():
                dest = (root / member.filename).resolve()
                if not dest.is_relative_to(root_resolved):
                    sys.exit("Error: ZIP contains an unsafe path.")
                if stat.S_ISLNK(member.external_attr >> 16):
                    sys.exit("Error: ZIP contains a symlink; inspect it manually.")
            archive.extractall(root)
    else:
        root = src

    infs = sorted(
        (p for p in root.rglob("*") if p.is_file() and p.name.lower() == "install.inf"),
        key=lambda p: len(p.parts),
    )
    if not infs:
        sys.exit("Error: install.inf not found.")
    inf_path = next(
        (p for p in infs if "cursor" in str(p.parent.relative_to(root)).lower()),
        infs[0],
    )

    raw_bytes = inf_path.read_bytes()
    text = (
        raw_bytes.decode("utf-16")
        if raw_bytes.startswith((b"\xff\xfe", b"\xfe\xff"))
        else raw_bytes.decode("utf-8-sig", errors="replace")
    )
    section, strings, scheme_items = "", {}, []
    for line in text.splitlines():
        line = line.split(";", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip().lower()
        elif section == "strings" and "=" in line:
            key, value = line.split("=", 1)
            strings[key.strip().lower()] = value.strip().strip("\"'")
        elif section == "scheme.cur":
            item = re.sub(
                r"%([^%]+)%",
                lambda match: strings.get(match.group(1).lower(), match.group(0)),
                line.strip("\"'"),
            )
            scheme_items.append(Path(item.replace("\\", "/")).name)

    mapping = {
        xc_name: Path(strings[key].replace("\\", "/")).name
        for key, xc_name in KEY_TO_XCURSOR.items()
        if key in strings
    }
    for index, xc_name in enumerate(POSITIONAL_XCURSOR):
        if xc_name not in mapping and index < len(scheme_items):
            mapping[xc_name] = scheme_items[index]

    files_ci = {
        path.name.lower(): path for path in inf_path.parent.iterdir() if path.is_file()
    }
    plan = [
        (files_ci[windows_name.lower()], xc_name)
        for xc_name, windows_name in mapping.items()
        if windows_name.lower() in files_ci
    ]
    if not plan:
        sys.exit("Error: no cursor files referenced by install.inf were found beside it.")

    raw_out = tmp_path / "raw"
    theme_dir = tmp_path / dir_name
    cursors_dir = theme_dir / "cursors"
    raw_out.mkdir()
    cursors_dir.mkdir(parents=True)
    subprocess.run(
        ["win2xcur", "-o", str(raw_out), *(str(path) for path, _ in plan)],
        check=True,
    )
    for source_file, xc_name in plan:
        converted = raw_out / source_file.stem
        if not converted.is_file():
            sys.exit(f"Conversion did not create expected file: {converted.name}")
        shutil.copy2(converted, cursors_dir / xc_name)

    for target, aliases in SYMLINKS.items():
        if (cursors_dir / target).is_file():
            for alias in aliases:
                (cursors_dir / alias).symlink_to(target)

    (theme_dir / "index.theme").write_text(
        f"[Icon Theme]\nName={display_name}\nInherits=Adwaita\n\n[Cursor]\n",
        encoding="utf-8",
    )
    for cursor in cursors_dir.iterdir():
        if not cursor.resolve().is_file() or cursor.resolve().read_bytes()[:4] != b"Xcur":
            sys.exit(f"Invalid Xcursor file: {cursor.name}")

    data_home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    destination = data_home / "icons" / dir_name
    if destination.exists() or destination.is_symlink():
        sys.exit(f"Theme already exists: {destination}. Choose a different THEME_NAME.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(theme_dir, destination, symlinks=True)
    print(f"Installed '{display_name}' to {destination}")
PY
```

When conversion finishes, click **Refresh** in Cursor Manager. You can also
select **Import → From Folder** and choose the generated theme folder.

### Manual conversion (packs without `install.inf`)

```bash
unzip pack.zip -d src
mkdir -p raw My-Theme/cursors
shopt -s nullglob
files=(src/*.ani src/*.cur)
if ((${#files[@]} == 0)); then
  echo "No .ani or .cur files found" >&2
  exit 1
fi
win2xcur -o raw "${files[@]}"
```

Rename the converted files from `raw/` into `My-Theme/cursors/` according to
the pack's documentation. Ignore Windows-specific roles such as `Pin` and
`Person`.

#### Canonical Xcursor names

| Windows role | Common filename | Canonical Xcursor name |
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

### Generate Xcursor aliases

Run this script inside `My-Theme/cursors/` to create standard X11, Wayland, and
legacy aliases pointing to the canonical files:

<details>
<summary>Show alias generation script</summary>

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

### Finish, verify, and install

Create `My-Theme/index.theme`; the `[Cursor]` section header is required:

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
dest="$icons_dir/My-Theme"
if [ -e "$dest" ]; then
  echo "Theme already exists: $dest" >&2
  exit 1
fi
mkdir -p "$icons_dir" && cp -a ../My-Theme "$icons_dir/"
```

---

## Building and Releasing (For Contributors)

### Build the AppImage

Build on Linux for the target architecture. The script requires the project
virtual environment and `appimagetool` either on `PATH` or in `tools/`:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt pyinstaller
./build-appimage.sh
```

The script writes `Cursor_Manager-<version>-<architecture>.AppImage` in the
repository root. Upload that file as an asset when creating the GitHub release;
the installation instructions above direct users to the latest release.

### Build the Flatpak locally

Install `flatpak` and `flatpak-builder`, add Flathub if needed, then run:

```bash
sudo apt install flatpak flatpak-builder
flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak-builder --force-clean --user --install --repo=repo build-dir flatpak/io.github.tx207.cursor-manager.yml
```

The manifest uses a pinned GitHub commit. Local uncommitted changes are not
included unless the manifest source commit is updated.

## Flatpak Linting (For Contributors)

To validate the Flathub manifest and build repository:

```bash
flatpak run --command=flatpak-builder-lint org.flatpak.Builder manifest flatpak/io.github.tx207.cursor-manager.yml
flatpak run --command=flatpak-builder-lint org.flatpak.Builder repo repo
```

## License

GPL-3.0-only
