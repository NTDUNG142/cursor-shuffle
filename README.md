# CursorPack Manager

Manage and preview animated Xcursor themes optimized for **GNOME Linux** and **Flatpak**.

## Key Features

- **Live Animated Preview:** Supports multi-frame animated cursors (`.Xcur`), light/dark checkered backgrounds, and cursor inheritance from parent themes (`Inherits=`).
- **Per-cursor type customization:** Type directly into the two combo boxes to find cursor types/replacements; the scrollable grid still previews all cursors. **Default** restores the selected type, while **Restore Original** clears all customizations. Original themes are never modified.
- **Shuffle Bag anti-repeat algorithm:** Randomly cycles through all ticked packs before repeating a cycle.
- **Integrated two-way system toggle:**
  - Starts in the background on GNOME login (`--background` / XDG Autostart / Background Portal).
  - Toggles global shortcuts in GNOME Settings (`custom-keybindings`).
  - Grants/revokes read access to `~/.icons` and GTK cursor config for other Flatpak apps (`flatpak override --user`).
  - Applies cursor size immediately when releasing the slider.
- **Flatpak sandbox compatibility:** Automatically detects `/.flatpak-info`, scans only host themes via `/run/host/usr/share/icons`, writes GNOME config through host dconf, and checks symlink safety during extraction.
- **GNOME Shell compatibility:** When applying classic Xcursor themes without scalable cursors, automatically generates SVG/metadata in user data so GNOME Shell can load those cursors; original themes are untouched.

## Run from source

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 main.py
```

## Build & test Flatpak package (Flathub)

```bash
flatpak-builder --force-clean --user --install --repo=repo build-dir flatpak/io.github.tx207.CursorPackManager.yml
flatpak run --command=flatpak-builder-lint org.flatpak.Builder manifest flatpak/io.github.tx207.CursorPackManager.yml
flatpak run --command=flatpak-builder-lint org.flatpak.Builder repo repo
```

## Using win2xcur

[win2xcur](https://github.com/2beoneguy/win2xcur) converts Windows `.cur`/`.ani` cursor files into the Xcursor format used by this manager.

### Installation

```bash
# Clone and build from source
git clone https://github.com/2beoneguy/win2xcur.git
cd win2xcur
cargo build --release
```

or install via your package manager if available.

### Conversion

```bash
# Convert a single Windows cursor file
./target/release/win2xcur input.cur output.theme

# Convert an animated cursor
./target/release/win2xcur input.ani output.theme
```

Place the generated theme folder into `~/.icons` (or your Flatpak host icon path), then refresh the manager to see it appear in the pack list. Select it, tick the cursors you want to rotate, and apply.

## Free cursor pack download sites

- [OpenCursor](https://opencursor.org/) – community-curated free Xcursor themes
- [GNOME-Look.org](https://www.gnome-look.org/) – Xcursor themes under Icons section
- [DeviantArt](https://www.deviantart.com/) – search "xcursor" or "cursor theme" for free packs
- [GitHub](https://github.com/search?q=xcursor+theme&type=repositories) – many open source cursor packs

## Recommended theme & cursor resources

- [VSThemes](https://www.vsthemes.org/) – themes, icons, and cursor packs for Linux desktops

### Favourite: BLZ packs

BLZ is a favourite cursor pack author with game-inspired themes, including:

- **Wuthering Waves** cursor pack
- **Honkai: Star Rail** cursor pack

Browse BLZ's collections on [VSThemes](https://www.vsthemes.org/) or [DeviantArt](https://www.deviantart.com/), download the pack, extract it to `~/.icons`, and select it in CursorPack Manager.

## License

GPL-3.0-only
