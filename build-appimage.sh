#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
cd "$ROOT"

APP_ID="io.github.tx207.cursor-manager"
APP_NAME="Cursor_Manager"
VERSION="$(.venv/bin/python -c 'from cursorpack_manager import APP_VERSION; print(APP_VERSION)' 2>/dev/null || printf '1.0.0')"
ARCH="$(uname -m)"
DIST_DIR="$ROOT/dist/cursor-manager"
APPDIR="$ROOT/AppDir"
OUTPUT="$ROOT/${APP_NAME}-${VERSION}-${ARCH}.AppImage"

if [ ! -x "$ROOT/.venv/bin/python" ]; then
    echo "Error: .venv/bin/python not found. Create it with: python3 -m venv .venv" >&2
    exit 1
fi

"$ROOT/.venv/bin/python" -c "import PySide6; import PyInstaller" >/dev/null

rm -rf "$ROOT/dist" "$ROOT/build" "$APPDIR"
"$ROOT/.venv/bin/python" -m PyInstaller \
    --noconfirm \
    --clean \
    "$ROOT/cursor-manager.spec"

if [ ! -x "$DIST_DIR/cursor-manager" ]; then
    echo "Error: PyInstaller did not create the cursor-manager executable." >&2
    exit 1
fi

mkdir -p \
    "$APPDIR/usr/bin" \
    "$APPDIR/usr/share/applications" \
    "$APPDIR/usr/share/icons/hicolor/scalable/apps" \
    "$APPDIR/usr/share/metainfo"

cp -a "$DIST_DIR/." "$APPDIR/usr/bin/"
cp "$ROOT/data/$APP_ID.desktop" "$APPDIR/$APP_ID.desktop"
cp "$ROOT/data/$APP_ID.desktop" "$APPDIR/usr/share/applications/$APP_ID.desktop"
cp "$ROOT/data/icons/hicolor/scalable/apps/$APP_ID.svg" \
    "$APPDIR/.DirIcon"
cp "$ROOT/data/icons/hicolor/scalable/apps/$APP_ID.svg" \
    "$APPDIR/$APP_ID.svg"
cp "$ROOT/data/icons/hicolor/scalable/apps/$APP_ID.svg" \
    "$APPDIR/usr/share/icons/hicolor/scalable/apps/$APP_ID.svg"
cp "$ROOT/data/$APP_ID.metainfo.xml" \
    "$APPDIR/usr/share/metainfo/$APP_ID.metainfo.xml"

cat > "$APPDIR/AppRun" <<'EOF'
#!/usr/bin/env bash
set -e

HERE="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
export APPDIR="$HERE"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"

APP_ID="io.github.tx207.cursor-manager"
APPIMAGE_PATH="${APPIMAGE:-}"
if [ -n "$APPIMAGE_PATH" ] && [ -f "$APPIMAGE_PATH" ] && [ -x "$APPIMAGE_PATH" ]; then
    DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
    APPLICATIONS_DIR="$DATA_HOME/applications"
    ICONS_DIR="$DATA_HOME/icons/hicolor/scalable/apps"
    DESKTOP_FILE="$APPLICATIONS_DIR/$APP_ID.desktop"
    ICON_FILE="$ICONS_DIR/$APP_ID.svg"
    ESCAPED_APPIMAGE="$(printf '%s' "$APPIMAGE_PATH" | sed \
        -e 's/\\/\\\\/g' \
        -e 's/"/\\"/g' \
        -e 's/`/\\`/g' \
        -e 's/\$/\\$/g')"

    if mkdir -p "$APPLICATIONS_DIR" "$ICONS_DIR" &&
        cp "$HERE/usr/share/icons/hicolor/scalable/apps/$APP_ID.svg" "$ICON_FILE"; then
        DESKTOP_TMP="$DESKTOP_FILE.tmp.$$"
        if cat > "$DESKTOP_TMP" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Cursor Manager
Comment=Manage, preview, and rotate Xcursor themes on GNOME & Linux
Exec="$ESCAPED_APPIMAGE" %U
Icon=$ICON_FILE
Terminal=false
Categories=Settings;DesktopSettings;
Keywords=cursor;mouse;pointer;xcursor;theme;gnome;
StartupNotify=true
DESKTOP
        then
            mv "$DESKTOP_TMP" "$DESKTOP_FILE"
            if command -v update-desktop-database >/dev/null 2>&1; then
                update-desktop-database "$APPLICATIONS_DIR" ||
                    echo "Warning: failed to refresh desktop application database." >&2
            fi
        else
            rm -f "$DESKTOP_TMP"
            echo "Warning: failed to create Cursor Manager desktop entry." >&2
        fi
    else
        echo "Warning: failed to install Cursor Manager desktop icon." >&2
    fi
fi

exec "$HERE/usr/bin/cursor-manager" "$@"
EOF
chmod 755 "$APPDIR/AppRun" "$APPDIR/usr/bin/cursor-manager"

if command -v appimagetool >/dev/null 2>&1; then
    APPIMAGETOOL="$(command -v appimagetool)"
elif [ -x "$ROOT/tools/appimagetool-x86_64.AppImage" ]; then
    APPIMAGETOOL="$ROOT/tools/appimagetool-x86_64.AppImage"
elif [ -x "$ROOT/tools/appimagetool" ]; then
    APPIMAGETOOL="$ROOT/tools/appimagetool"
else
    echo "Error: appimagetool not found." >&2
    echo "Put it at $ROOT/tools/appimagetool or install it on PATH." >&2
    exit 1
fi

rm -f "$OUTPUT"
ARCH="$ARCH" "$APPIMAGETOOL" "$APPDIR" "$OUTPUT"
chmod 755 "$OUTPUT"

echo "Built: $OUTPUT"
ls -lh "$OUTPUT"
