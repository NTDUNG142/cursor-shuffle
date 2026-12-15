"""Obsidian PySide6 GUI for CursorPack Manager."""
from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QDesktopServices,
    QEnterEvent,
    QIcon,
    QKeySequence,
    QPainter,
    QPixmap,
    QShortcut,
)
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from . import APP_ID, APP_NAME, APP_VERSION
from .archive_safe import export_theme_zip, extract_themes_safely, validate_internal_symlinks
from .i18n import Translator
from .platform_backend import (
    IPC_SERVER_NAME,
    apply_theme,
    build_cli_command,
    detect_gnome_tray_support,
    is_autostart_enabled,
    is_desktop_launcher_installed,
    is_flatpak_cursor_override_enabled,
    is_flatpak_override_supported,
    is_gnome_shortcut_registered,
    register_gnome_custom_shortcut,
    session_display_info,
    set_autostart_enabled,
    set_desktop_launcher_installed,
    set_flatpak_cursor_override,
    unregister_gnome_custom_shortcut,
    update_ini_section,
)
from .randomizer import CONFIG_DIR, CONFIG_FILE, compute_next_random, load_settings_file, save_settings_file
from .xcursor import (
    IS_FLATPAK,
    LOCAL_SHARE_THEMES,
    USER_THEMES,
    get_cached_thumbnail,
    get_system_theme_dirs,
    parse_xcursor,
    resolve_theme_inheritance_chain,
    scan_themes,
)

ADWAITA_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #181a1f;
    color: #f3f4f6;
    font-family: "Cantarell", "Noto Sans", "Inter", system-ui, sans-serif;
    font-size: 13px;
}
QScrollArea {
    background-color: transparent;
    border: none;
}
QScrollArea > QWidget > QWidget {
    background-color: transparent;
}
QFrame#headerBar {
    background-color: #1e2128;
    border-bottom: 1px solid #303642;
}
QLabel#appTitle {
    font-size: 15px;
    font-weight: 700;
    color: #ffffff;
}
QFrame#viewSwitcher {
    background-color: #14161b;
    border: 1px solid #343a47;
    border-radius: 10px;
    padding: 3px;
}
QPushButton#viewTabBtn {
    background-color: transparent;
    border: none;
    border-radius: 7px;
    padding: 6px 16px;
    color: #9ca3af;
    font-weight: 600;
    font-size: 13px;
}
QPushButton#viewTabBtn:hover {
    color: #ffffff;
    background-color: #252932;
}
QPushButton#viewTabBtn:checked {
    background-color: #3584e4;
    color: #ffffff;
}
QLabel#activeBadge {
    background-color: #1c2d42;
    border: 1px solid #3584e4;
    border-radius: 12px;
    padding: 4px 12px;
    color: #cfe3fc;
    font-size: 12px;
    font-weight: 600;
}
QLabel#sectionTitle {
    font-size: 13px;
    font-weight: 700;
    color: #f3f4f6;
    padding-left: 2px;
}
QLabel#mutedText {
    font-size: 12px;
    color: #9ca3af;
    font-weight: 400;
}
QFrame#card {
    background-color: #22252d;
    border: 1px solid #333946;
    border-radius: 12px;
}
QFrame#divider {
    background-color: #333946;
    max-height: 1px;
    min-height: 1px;
}
QLineEdit, QComboBox, QSpinBox {
    background-color: #2b2f3a;
    border: 1px solid #414858;
    border-radius: 8px;
    padding: 7px 11px;
    color: #f9fafb;
    selection-background-color: #3584e4;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #62a0ea;
    background-color: #303542;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox QAbstractItemView, QMenu {
    background-color: #252932;
    border: 1px solid #414858;
    border-radius: 8px;
    padding: 4px;
    color: #f3f4f6;
    selection-background-color: #3584e4;
    selection-color: #ffffff;
}
QMenu::item {
    padding: 6px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #3584e4;
}
QListWidget {
    background-color: #22252d;
    border: 1px solid #333946;
    border-radius: 12px;
    padding: 6px;
    outline: none;
}
QListWidget::item {
    padding: 9px 10px;
    border-radius: 8px;
    margin: 2px 0;
    color: #e5e7eb;
    border: 1px solid transparent;
}
QListWidget::item:hover {
    background-color: #2c313c;
}
QListWidget::item:selected {
    background-color: #203754;
    color: #ffffff;
    border: 1px solid #3584e4;
}
QListWidget::indicator {
    width: 16px;
    height: 16px;
    border-radius: 5px;
    border: 1px solid #6b7280;
    background-color: #181a1f;
    margin-right: 4px;
}
QListWidget::indicator:checked {
    background-color: #3584e4;
    border-color: #62a0ea;
}
QPushButton {
    background-color: #2c313b;
    border: 1px solid #434a59;
    border-radius: 8px;
    padding: 7px 14px;
    color: #f3f4f6;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #363c48;
    border-color: #5b6478;
}
QPushButton:pressed {
    background-color: #232730;
}
QPushButton:disabled {
    background-color: #22252d;
    border-color: #2e333e;
    color: #6b7280;
}
QPushButton#primaryBtn {
    background-color: #3584e4;
    border: 1px solid #5298ec;
    color: #ffffff;
    font-weight: 700;
}
QPushButton#primaryBtn:hover {
    background-color: #4a94ec;
}
QPushButton#primaryBtn:pressed {
    background-color: #1c71d8;
}
QPushButton#accentGhostBtn {
    background-color: #22354d;
    border: 1px solid #3584e4;
    color: #dbeafe;
    font-weight: 600;
}
QPushButton#accentGhostBtn:hover {
    background-color: #2c4768;
    border-color: #62a0ea;
    color: #ffffff;
}
QPushButton#dangerBtn {
    color: #fca5a5;
    border-color: #5c3338;
}
QPushButton#dangerBtn:hover {
    border-color: #e01b24;
    color: #ffffff;
    background-color: #991b1b;
}
QPushButton#dangerBtn:disabled {
    color: #6b7280;
    border-color: #2e333e;
    background-color: #22252d;
}
QCheckBox {
    spacing: 10px;
    color: #e5e7eb;
    background-color: transparent;
}
QCheckBox::indicator {
    width: 17px;
    height: 17px;
    border-radius: 5px;
    border: 1px solid #6b7280;
    background-color: #181a1f;
}
QCheckBox::indicator:checked {
    background-color: #3584e4;
    border-color: #62a0ea;
}
QCheckBox::indicator:disabled {
    background-color: #20232a;
    border-color: #333946;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #363c48;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #3584e4;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #ffffff;
    border: 2px solid #3584e4;
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 9px;
}
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px 0;
}
QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 0.22);
    border-radius: 4px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: rgba(255, 255, 255, 0.38);
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
    height: 0px;
}
QStatusBar {
    background-color: #14161b;
    color: #9ca3af;
    border-top: 1px solid #2b303a;
    padding: 2px 10px;
}
QToolTip {
    background-color: #14161b;
    color: #f9fafb;
    border: 1px solid #414858;
    border-radius: 6px;
    padding: 4px 8px;
}
"""

OBSIDIAN_STYLESHEET = ADWAITA_STYLESHEET


def _make_card() -> QFrame:
    """Create a GNOME Adwaita-style rounded surface card."""
    card = QFrame()
    card.setObjectName("card")
    return card


def _make_section_title(text: str) -> QLabel:
    """Create a clean section header label placed above an Adwaita card."""
    lbl = QLabel(text)
    lbl.setObjectName("sectionTitle")
    return lbl


def _make_info_btn(tooltip: str, on_click) -> QPushButton:
    """Create a compact GNOME-style circular info button."""
    btn = QPushButton("i")
    btn.setFixedSize(24, 24)
    btn.setToolTip(tooltip)
    btn.setStyleSheet(
        "QPushButton { border-radius: 12px; padding: 0px; font-weight: 700; "
        "font-size: 12px; background-color: #2b2f3a; border: 1px solid #414858; color: #b4bcc8; }"
        "QPushButton:hover { background-color: #363c48; color: #ffffff; border-color: #62a0ea; }"
    )
    btn.clicked.connect(on_click)
    return btn


def _make_clamped_scroll(max_width: int = 760) -> tuple[QScrollArea, QVBoxLayout]:
    """Create a centered, horizontally clamped scroll page (AdwPreferencesPage style)."""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)

    outer = QWidget()
    outer_hbox = QHBoxLayout(outer)
    outer_hbox.setContentsMargins(24, 24, 24, 28)
    outer_hbox.addStretch(1)

    col_widget = QWidget()
    col_widget.setMaximumWidth(max_width)
    col_widget.setMinimumWidth(520)
    col_vbox = QVBoxLayout(col_widget)
    col_vbox.setContentsMargins(0, 0, 0, 0)
    col_vbox.setSpacing(18)

    outer_hbox.addWidget(col_widget, 10)
    outer_hbox.addStretch(1)
    scroll.setWidget(outer)
    return scroll, col_vbox


class CheckerboardCanvas(QLabel):
    """Preview tile with toggleable dark/light checkerboard background for cursor visibility."""

    def __init__(self, size: int = 56):
        super().__init__()
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._pixmap: QPixmap | None = None
        self._xhot = 0
        self._yhot = 0
        self._light_bg = False
        self._hovering = False

    def set_light_background(self, light: bool) -> None:
        self._light_bg = light
        self.update()

    def set_cursor_frame(self, pixmap: QPixmap | None, xhot: int = 0, yhot: int = 0) -> None:
        self._pixmap = pixmap
        self._xhot = xhot
        self._yhot = yhot
        if self._hovering and pixmap and not pixmap.isNull():
            hx = max(0, min(xhot, pixmap.width() - 1))
            hy = max(0, min(yhot, pixmap.height() - 1))
            self.setCursor(QCursor(pixmap, hx, hy))
        elif self._hovering:
            self.unsetCursor()
        self.update()

    def enterEvent(self, event: QEnterEvent) -> None:
        self._hovering = True
        self.set_cursor_frame(self._pixmap, self._xhot, self._yhot)
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._hovering = False
        self.unsetCursor()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        tile = 8
        if self._light_bg:
            c1, c2, border = QColor("#e5e7eb"), QColor("#d1d5db"), QColor("#9ca3af")
        else:
            c1, c2, border = QColor("#181b22"), QColor("#212630"), QColor("#3c4352")

        for y in range(0, self.height(), tile):
            for x in range(0, self.width(), tile):
                painter.fillRect(x, y, tile, tile, c1 if ((x // tile + y // tile) % 2 == 0) else c2)

        painter.setPen(border)
        painter.drawRect(0, 0, self.width() - 1, self.height() - 1)

        if self._pixmap and not self._pixmap.isNull():
            scaled = self._pixmap
            max_dim = self.width() - 12
            if scaled.width() > max_dim or scaled.height() > max_dim:
                scaled = scaled.scaled(
                    max_dim,
                    max_dim,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            px = (self.width() - scaled.width()) // 2
            py = (self.height() - scaled.height()) // 2
            painter.drawPixmap(px, py, scaled)
        painter.end()


class CursorPreviewWidget(QFrame):
    """Displays static and animated Xcursor previews with parent theme inheritance & dark/light toggle."""

    def __init__(self, i18n: Translator, inherit_enabled: bool = True):
        super().__init__()
        self.setObjectName("card")
        self.i18n = i18n
        self._inherit_enabled = inherit_enabled
        self._current_theme_path: Path | None = None
        self._current_size = 32
        self._tiles: list[tuple[CheckerboardCanvas, QLabel]] = []
        self._animations: list[tuple[int, list[tuple[QPixmap, int, int, int]]]] = []
        self._frame_idx = 0

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(10)

        header_row = QHBoxLayout()
        header_row.setSpacing(8)
        title_lbl = QLabel(i18n.tr("preview_title"))
        title_lbl.setObjectName("sectionTitle")

        info_btn = _make_info_btn(
            i18n.tr("preview_hint"),
            lambda: QMessageBox.information(self, i18n.tr("preview_title"), i18n.tr("preview_hint")),
        )

        self.inherit_toggle = QCheckBox(i18n.tr("preview_inherit_chk"))
        self.inherit_toggle.setChecked(inherit_enabled)
        self.inherit_toggle.setStyleSheet("font-size: 12px; color: #b4bcc8; font-weight: 400;")
        self.inherit_toggle.toggled.connect(self._on_inherit_toggled)

        self.bg_toggle = QCheckBox(i18n.tr("preview_light_bg"))
        self.bg_toggle.setStyleSheet("font-size: 12px; color: #b4bcc8; font-weight: 400;")
        self.bg_toggle.toggled.connect(self._toggle_bg)

        header_row.addWidget(title_lbl)
        header_row.addWidget(info_btn)
        header_row.addStretch()
        header_row.addWidget(self.inherit_toggle)
        header_row.addWidget(self.bg_toggle)
        outer.addLayout(header_row)

        self._preview_content = QWidget()
        self._preview_grid = QGridLayout(self._preview_content)
        self._preview_grid.setContentsMargins(4, 6, 4, 6)
        self._preview_grid.setSpacing(12)
        self._preview_scroll = QScrollArea()
        self._preview_scroll.setWidgetResizable(True)
        self._preview_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._preview_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._preview_scroll.setMinimumHeight(210)
        self._preview_scroll.setWidget(self._preview_content)
        outer.addWidget(self._preview_scroll, 1)

        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._advance_animation)

    def _toggle_bg(self, checked: bool) -> None:
        for canvas, _lbl in self._tiles:
            canvas.set_light_background(checked)

    def _on_inherit_toggled(self, checked: bool) -> None:
        self._inherit_enabled = checked
        if self._current_theme_path is not None:
            self.load_theme(self._current_theme_path, self._current_size)

    def clear_preview(self) -> None:
        self._anim_timer.stop()
        self._animations.clear()
        while self._preview_grid.count():
            item = self._preview_grid.takeAt(0)
            tile = item.widget()
            if tile is not None:
                tile.deleteLater()
        self._tiles.clear()

    def load_theme(self, theme_path: Path, preferred_size: int = 32) -> None:
        self._current_theme_path = theme_path
        self._current_size = preferred_size
        self.clear_preview()
        self._frame_idx = 0

        cursors_dir = theme_path / "cursors"
        if not cursors_dir.is_dir():
            return

        chain = resolve_theme_inheritance_chain(theme_path) if self._inherit_enabled else [theme_path]
        cursor_files: dict[str, tuple[Path, str]] = {}
        for dir_idx, theme_dir in enumerate(chain):
            cursor_dir = theme_dir / "cursors"
            if not cursor_dir.is_dir():
                continue
            try:
                entries = sorted(cursor_dir.iterdir(), key=lambda path: path.name)
            except OSError:
                continue
            for path in entries:
                if path.is_file():
                    cursor_files.setdefault(path.name, (path, "" if dir_idx == 0 else theme_dir.name))

        min_delay = 120
        has_animation = False
        for idx, (name, (cpath, inherited_from)) in enumerate(sorted(cursor_files.items())):
            tile = QWidget()
            cell = QVBoxLayout(tile)
            cell.setContentsMargins(4, 4, 4, 4)
            cell.setSpacing(5)
            cell.setAlignment(Qt.AlignmentFlag.AlignCenter)
            canvas = CheckerboardCanvas(60)
            canvas.set_light_background(self.bg_toggle.isChecked())
            lbl = QLabel(name)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setWordWrap(True)
            lbl.setStyleSheet("font-size: 11px; color: #a3a3a3; font-weight: 400;")
            cell.addWidget(canvas, alignment=Qt.AlignmentFlag.AlignCenter)
            cell.addWidget(lbl)
            self._preview_grid.addWidget(tile, idx // 4, idx % 4)
            self._tiles.append((canvas, lbl))

            frames = parse_xcursor(cpath, preferred_size)
            if not frames:
                canvas.set_cursor_frame(None)
                canvas.setToolTip(f"{name} (unsupported or invalid Xcursor file)")
                continue
            pix, xhot, yhot, delay = frames[0]
            canvas.set_cursor_frame(pix, xhot, yhot)
            tip = f"{name} ({pix.width()}x{pix.height()}px)"
            if inherited_from:
                tip += f" [Inherits: {inherited_from}]"
            canvas.setToolTip(tip)
            if len(frames) > 1:
                has_animation = True
                min_delay = min(min_delay, delay)
                self._animations.append((idx, frames))

        if has_animation:
            self._anim_timer.start(max(40, min_delay))

    def _advance_animation(self) -> None:
        self._frame_idx += 1
        for tile_idx, frames in self._animations:
            pix, xhot, yhot, _delay = frames[self._frame_idx % len(frames)]
            self._tiles[tile_idx][0].set_cursor_frame(pix, xhot, yhot)


class MainWindow(QMainWindow):
    def __init__(self, start_hidden: bool = False):
        super().__init__()
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self.settings = load_settings_file()
        self.i18n = Translator(self.settings.get("language", "auto"))

        self.setWindowTitle(APP_NAME)
        self.resize(1080, 740)
        self.setMinimumSize(860, 600)

        self.themes: list[dict] = []
        self.current_id: str = self.settings.get("active_theme", "")
        self._quitting = False
        self._populating_list = False
        self._syncing_toggles = False
        self._next_random_ts: float = 0.0
        self._start_hidden = start_hidden

        self.de_name, self.display_proto = session_display_info()
        self.tray_supported, self.tray_status_msg = detect_gnome_tray_support()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.randomize)

        self.countdown_ticker = QTimer(self)
        self.countdown_ticker.setInterval(1000)
        self.countdown_ticker.timeout.connect(self._tick_countdown)
        self.countdown_ticker.start()

        self.build_ui()
        self.setup_ipc_server()
        self.setup_tray()
        self._sync_system_toggles()
        self.refresh()
        self.restore_schedule()

        self.shortcut = QShortcut(QKeySequence(self.settings.get("hotkey", "Ctrl+Alt+R")), self)
        self.shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
        self.shortcut.activated.connect(self.randomize)

    def tr_key(self, key: str, **kwargs) -> str:
        return self.i18n.tr(key, **kwargs)

    def save_settings(self) -> None:
        save_settings_file(self.settings)

    # --- Single-Instance IPC Server ---
    def setup_ipc_server(self) -> None:
        QLocalServer.removeServer(IPC_SERVER_NAME)
        self.ipc_server = QLocalServer(self)
        if self.ipc_server.listen(IPC_SERVER_NAME):
            self.ipc_server.newConnection.connect(self._on_ipc_connection)

    def _on_ipc_connection(self) -> None:
        while self.ipc_server.hasPendingConnections():
            sock = self.ipc_server.nextPendingConnection()
            if not sock:
                continue
            sock.waitForReadyRead(200)
            cmd = bytes(sock.readAll()).decode("utf-8", errors="replace").strip()
            reply = "OK"
            if cmd == "RANDOM":
                self.randomize()
                reply = f"APPLIED:{self.current_id}"
            elif cmd.startswith("APPLY:"):
                tid = cmd.split(":", 1)[1].strip()
                if tid:
                    self._apply_by_id(tid, show_dialog=False)
                    reply = f"APPLIED:{tid}"
            elif cmd.startswith("SIZE:"):
                raw_sz = cmd.split(":", 1)[1].strip()
                if raw_sz.isdigit():
                    clamped = max(16, min(64, int(raw_sz)))
                    self.size.setValue(clamped)
                    if self.current_id:
                        self._apply_by_id(self.current_id, show_dialog=False)
                    reply = f"SIZE:{clamped}"
            elif cmd == "STATUS":
                bag_len = len(self.settings.get("shuffle_bag", []))
                reply = f"THEME={self.current_id or 'none'} SIZE={self.size.value()} BAG={bag_len} AUTO={int(self.timer.isActive())}"
            elif cmd == "SHOW":
                self._restore_from_tray()
                reply = "SHOWN"
            sock.write(reply.encode("utf-8"))
            sock.flush()
            sock.disconnectFromServer()

    # --- UI Construction ---
    def build_ui(self) -> None:
        root_container = QWidget()
        root_vbox = QVBoxLayout(root_container)
        root_vbox.setContentsMargins(0, 0, 0, 0)
        root_vbox.setSpacing(0)
        self.setCentralWidget(root_container)

        # GNOME-style HeaderBar with centered ViewSwitcher
        header = QFrame()
        header.setObjectName("headerBar")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(20, 10, 20, 10)
        hl.setSpacing(12)

        lbl_title = QLabel(APP_NAME)
        lbl_title.setObjectName("appTitle")
        hl.addWidget(lbl_title)
        hl.addStretch(1)

        switcher_frame = QFrame()
        switcher_frame.setObjectName("viewSwitcher")
        sw_layout = QHBoxLayout(switcher_frame)
        sw_layout.setContentsMargins(3, 3, 3, 3)
        sw_layout.setSpacing(4)

        self.view_group = QButtonGroup(self)
        self.view_group.setExclusive(True)
        tab_labels = (
            self.tr_key("tab_library"),
            self.tr_key("tab_automation"),
            self.tr_key("tab_about"),
        )
        for idx, text in enumerate(tab_labels):
            btn = QPushButton(text)
            btn.setObjectName("viewTabBtn")
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            self.view_group.addButton(btn, idx)
            sw_layout.addWidget(btn)

        hl.addWidget(switcher_frame)
        hl.addStretch(1)

        self.active_badge = QLabel(f"{self.tr_key('active_prefix')}: —")
        self.active_badge.setObjectName("activeBadge")

        hdr_rand_btn = QPushButton(self.tr_key("btn_random_now"))
        hdr_rand_btn.setObjectName("accentGhostBtn")
        hdr_rand_btn.clicked.connect(self.randomize)

        hl.addWidget(self.active_badge)
        hl.addWidget(hdr_rand_btn)
        root_vbox.addWidget(header)

        # Main Stacked Pages (no outer QTabWidget border)
        self.pages = QStackedWidget()
        root_vbox.addWidget(self.pages, 1)

        # === PAGE 1: LIBRARY ===
        home = QWidget()
        home_layout = QHBoxLayout(home)
        home_layout.setContentsMargins(20, 18, 20, 18)
        home_layout.setSpacing(20)

        left = QVBoxLayout()
        left.setSpacing(10)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText(self.tr_key("search_placeholder"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter_themes)

        self.source_filter = QComboBox()
        self.source_filter.addItems(
            [
                self.tr_key("filter_all"),
                self.tr_key("filter_user"),
                self.tr_key("filter_system"),
                self.tr_key("filter_pool"),
            ]
        )
        self.source_filter.currentIndexChanged.connect(lambda _: self.filter_themes(self.search.text()))
        filter_row.addWidget(self.search, 3)
        filter_row.addWidget(self.source_filter, 2)
        left.addLayout(filter_row)

        self.list = QListWidget()
        self.list.setIconSize(QSize(24, 24))
        self.list.currentItemChanged.connect(self.show_details)
        self.list.itemChanged.connect(self._on_list_item_checked)
        self.list.itemDoubleClicked.connect(lambda _: self.apply_selected())
        left.addWidget(self.list, 1)

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        btn_import = QPushButton(self.tr_key("btn_import"))
        btn_import.setObjectName("accentGhostBtn")
        import_menu = QMenu(btn_import)
        act_import_archive = QAction(self.tr_key("act_import_archive"), self)
        act_import_archive.triggered.connect(self.import_pack_archive)
        act_import_folder = QAction(self.tr_key("act_import_folder"), self)
        act_import_folder.triggered.connect(self.import_pack_folder)
        import_menu.addAction(act_import_archive)
        import_menu.addAction(act_import_folder)
        btn_import.setMenu(import_menu)

        btn_refresh = QPushButton(self.tr_key("btn_refresh"))
        btn_refresh.clicked.connect(self.refresh)

        btn_pool = QPushButton(self.tr_key("btn_pool_menu"))
        pool_menu = QMenu(btn_pool)
        act_check_user = QAction(self.tr_key("btn_select_all_user"), self)
        act_check_user.triggered.connect(self._select_all_user_in_pool)
        act_uncheck_all = QAction(self.tr_key("btn_uncheck_all"), self)
        act_uncheck_all.triggered.connect(self._clear_all_in_pool)
        pool_menu.addAction(act_check_user)
        pool_menu.addAction(act_uncheck_all)
        btn_pool.setMenu(pool_menu)

        row1.addWidget(btn_import, 2)
        row1.addWidget(btn_refresh, 1)
        row1.addWidget(btn_pool, 1)
        left.addLayout(row1)

        # Right pane
        right = QVBoxLayout()
        right.setSpacing(14)

        detail_card = _make_card()
        detail_vbox = QVBoxLayout(detail_card)
        detail_vbox.setContentsMargins(18, 14, 18, 14)
        detail_vbox.setSpacing(8)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        self.title = QLabel(self.tr_key("select_pack_title"))
        self.title.setStyleSheet("font-size: 19px; font-weight: 700; color: #ffffff;")
        self.btn_pack_info = _make_info_btn("Details", self._show_pack_details_dialog)
        self.btn_pack_info.setEnabled(False)
        title_row.addWidget(self.title, 1)
        title_row.addWidget(self.btn_pack_info)
        detail_vbox.addLayout(title_row)

        self.info = QLabel(self.tr_key("scan_hint"))
        self.info.setWordWrap(True)
        self.info.setStyleSheet("color: #9ca3af; font-size: 12px;")
        detail_vbox.addWidget(self.info)

        pack_actions = QHBoxLayout()
        pack_actions.setSpacing(8)
        self.btn_open_dir = QPushButton(self.tr_key("btn_open_dir"))
        self.btn_open_dir.setStyleSheet("padding: 5px 11px; font-size: 12px;")
        self.btn_open_dir.clicked.connect(self.open_selected_folder)

        self.btn_rename = QPushButton(self.tr_key("btn_rename"))
        self.btn_rename.setStyleSheet("padding: 5px 11px; font-size: 12px;")
        self.btn_rename.clicked.connect(self.rename_pack)

        self.btn_export = QPushButton(self.tr_key("btn_export"))
        self.btn_export.setStyleSheet("padding: 5px 11px; font-size: 12px;")
        self.btn_export.clicked.connect(self.export_pack)

        self.btn_delete = QPushButton(self.tr_key("btn_delete"))
        self.btn_delete.setObjectName("dangerBtn")
        self.btn_delete.setStyleSheet("padding: 5px 11px; font-size: 12px;")
        self.btn_delete.clicked.connect(self.delete_pack)

        for b in (self.btn_open_dir, self.btn_rename, self.btn_export, self.btn_delete):
            pack_actions.addWidget(b)
        pack_actions.addStretch()
        detail_vbox.addLayout(pack_actions)
        right.addWidget(detail_card)

        self.preview = CursorPreviewWidget(
            self.i18n, inherit_enabled=bool(self.settings.get("preview_inherit_parent", True))
        )
        self.preview.inherit_toggle.toggled.connect(self._on_preview_inherit_saved)
        right.addWidget(self.preview, 1)

        size_card = _make_card()
        size_vbox = QVBoxLayout(size_card)
        size_vbox.setContentsMargins(16, 14, 16, 14)
        size_vbox.setSpacing(10)
        size_title = _make_section_title(self.tr_key("size_group"))
        size_vbox.addWidget(size_title)

        sz = QHBoxLayout()
        sz.setSpacing(10)
        self.size = QSlider(Qt.Orientation.Horizontal)
        self.size.setRange(16, 64)
        self.size.setTickInterval(8)
        self.size.setValue(int(self.settings.get("size", 24)))
        self.size_label = QLabel(f"{self.size.value()} px")
        self.size_label.setMinimumWidth(46)
        self.size_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.size_label.setStyleSheet("font-weight: 600; color: #ffffff;")
        self.size.valueChanged.connect(self._on_size_changed)
        self.size.sliderReleased.connect(self._on_size_released)

        self.size_preset = QComboBox()
        self.size_preset.addItems(["24 px", "32 px", "48 px", "64 px"])
        self.size_preset.setCurrentText(f"{self.size.value()} px")
        self.size_preset.currentTextChanged.connect(self._on_preset_selected)

        self.btn_apply_size = QPushButton(self.tr_key("btn_apply_size"))
        self.btn_apply_size.setStyleSheet("padding: 6px 12px; font-size: 12px;")
        self.btn_apply_size.clicked.connect(self._apply_current_size_now)

        sz.addWidget(self.size, 3)
        sz.addWidget(self.size_label)
        sz.addWidget(self.size_preset)
        sz.addWidget(self.btn_apply_size)
        size_vbox.addLayout(sz)

        self.instant_size_chk = QCheckBox(self.tr_key("chk_instant_size"))
        self.instant_size_chk.setStyleSheet("font-size: 12px; color: #b8b8b8; font-weight: 400;")
        self.instant_size_chk.setChecked(bool(self.settings.get("instant_size_apply", True)))
        self.instant_size_chk.toggled.connect(self._on_instant_size_toggled)
        size_vbox.addWidget(self.instant_size_chk)
        right.addWidget(size_card)

        action_row = QHBoxLayout()
        action_row.setSpacing(10)
        self.apply_btn = QPushButton(self.tr_key("btn_apply_selected"))
        self.apply_btn.setObjectName("primaryBtn")
        self.apply_btn.setMinimumHeight(38)
        self.apply_btn.clicked.connect(self.apply_selected)

        self.random_btn = QPushButton(self.tr_key("btn_random_now"))
        self.random_btn.setMinimumHeight(38)
        self.random_btn.clicked.connect(self.randomize)

        action_row.addWidget(self.apply_btn, 2)
        action_row.addWidget(self.random_btn, 1)
        right.addLayout(action_row)

        home_layout.addLayout(left, 5)
        home_layout.addLayout(right, 6)
        self.pages.addWidget(home)

        # === PAGE 2: AUTOMATION & SYSTEM INTEGRATION TOGGLES ===
        auto_scroll, auto_vbox = _make_clamped_scroll(760)

        # Group 1: Shuffle Bag & Timer
        auto_vbox.addWidget(_make_section_title(self.tr_key("grp_shuffle")))
        g_rand = _make_card()
        f_rand = QFormLayout(g_rand)
        f_rand.setContentsMargins(18, 16, 18, 16)
        f_rand.setSpacing(12)

        self.random_check = QCheckBox(self.tr_key("chk_random_enabled"))
        self.random_check.setChecked(bool(self.settings.get("random_enabled", False)))

        interval_row = QHBoxLayout()
        interval_row.setSpacing(12)
        self.interval = QSpinBox()
        self.interval.setRange(1, 1440)
        self.interval.setSuffix(self.tr_key("suffix_minutes"))
        self.interval.setValue(max(1, int(self.settings.get("interval_minutes", 30))))
        self.countdown_lbl = QLabel(self.tr_key("status_off"))
        self.countdown_lbl.setStyleSheet("color: #99c1f1; font-weight: 600;")
        interval_row.addWidget(self.interval)
        interval_row.addWidget(self.countdown_lbl)
        interval_row.addStretch()

        self.pool_mode_combo = QComboBox()
        self.pool_mode_combo.addItem(self.tr_key("pool_selected"), "selected")
        self.pool_mode_combo.addItem(self.tr_key("pool_user_only"), "user_only")
        self.pool_mode_combo.addItem(self.tr_key("pool_all"), "all")
        saved_mode = self.settings.get("random_pool_mode", "selected")
        idx_mode = self.pool_mode_combo.findData(saved_mode)
        if idx_mode >= 0:
            self.pool_mode_combo.setCurrentIndex(idx_mode)

        bag_row = QHBoxLayout()
        bag_row.setSpacing(10)
        self.bag_status_lbl = QLabel("Shuffle Bag: —")
        self.bag_status_lbl.setObjectName("mutedText")
        btn_reset_bag = QPushButton(self.tr_key("btn_reset_bag"))
        btn_reset_bag.setStyleSheet("padding: 5px 12px; font-size: 12px;")
        btn_reset_bag.clicked.connect(self._reset_shuffle_bag)
        bag_row.addWidget(self.bag_status_lbl, 1)
        bag_row.addWidget(btn_reset_bag)

        self.reset_on_manual_check = QCheckBox(self.tr_key("chk_reset_manual"))
        self.reset_on_manual_check.setChecked(bool(self.settings.get("reset_timer_on_manual", True)))

        self.on_start = QCheckBox(self.tr_key("chk_random_start"))
        self.on_start.setChecked(bool(self.settings.get("random_on_start", False)))

        f_rand.addRow(self.random_check)
        f_rand.addRow(self.tr_key("lbl_interval"), interval_row)
        f_rand.addRow(self.tr_key("lbl_pool_source"), self.pool_mode_combo)
        f_rand.addRow(self.tr_key("lbl_bag_progress"), bag_row)
        f_rand.addRow(self.reset_on_manual_check)
        f_rand.addRow(self.on_start)
        auto_vbox.addWidget(g_rand)

        # Group 2: 2-Way GNOME & Flatpak System Toggles
        auto_vbox.addWidget(_make_section_title(self.tr_key("grp_toggles")))
        g_toggles = _make_card()
        f_toggles = QFormLayout(g_toggles)
        f_toggles.setContentsMargins(18, 16, 18, 16)
        f_toggles.setSpacing(12)

        self.autostart_toggle = QCheckBox(self.tr_key("chk_autostart"))
        self.autostart_toggle.toggled.connect(self._on_autostart_toggled)

        self.gnome_shortcut_toggle = QCheckBox(self.tr_key("chk_global_shortcut"))
        self.gnome_shortcut_toggle.toggled.connect(self._on_gnome_shortcut_toggled)

        gnome_sc_row = QHBoxLayout()
        gnome_sc_row.setSpacing(8)
        self.gnome_accel = QLineEdit(self.settings.get("gnome_shortcut", "<Primary><Alt>r"))
        self.gnome_accel.setPlaceholderText("<Primary><Alt>r")
        btn_update_gnome = QPushButton(self.tr_key("btn_update_accel"))
        btn_update_gnome.setObjectName("accentGhostBtn")
        btn_update_gnome.clicked.connect(self._on_update_gnome_accel)
        gnome_sc_row.addWidget(self.gnome_accel, 1)
        gnome_sc_row.addWidget(btn_update_gnome)

        self.flatpak_override_toggle = QCheckBox(self.tr_key("chk_flatpak_override"))
        self.flatpak_override_toggle.setEnabled(is_flatpak_override_supported())
        self.flatpak_override_toggle.toggled.connect(self._on_flatpak_override_toggled)

        self.hotkey = QLineEdit(self.settings.get("hotkey", "Ctrl+Alt+R"))
        self.hotkey.setPlaceholderText("Ctrl+Alt+R")

        cli_row = QHBoxLayout()
        cli_row.setSpacing(8)
        cli_hint = QLineEdit(build_cli_command("--random"))
        cli_hint.setReadOnly(True)
        cli_hint.setStyleSheet("color: #a3a3a3; font-family: monospace; font-size: 12px;")
        self.btn_desktop_launcher = QPushButton(self.tr_key("btn_install_desktop"))
        self.btn_desktop_launcher.setVisible(not IS_FLATPAK)
        self.btn_desktop_launcher.clicked.connect(self._on_toggle_desktop_launcher)
        cli_row.addWidget(cli_hint, 1)
        cli_row.addWidget(self.btn_desktop_launcher)

        f_toggles.addRow(self.autostart_toggle)
        f_toggles.addRow(self.gnome_shortcut_toggle)
        f_toggles.addRow(self.tr_key("lbl_gnome_accel"), gnome_sc_row)
        f_toggles.addRow(self.flatpak_override_toggle)
        f_toggles.addRow(self.tr_key("lbl_app_hotkey"), self.hotkey)
        f_toggles.addRow(self.tr_key("lbl_cli_cmd"), cli_row)
        auto_vbox.addWidget(g_toggles)

        # Group 3: GNOME Window Close, Tray & Language
        auto_vbox.addWidget(_make_section_title(self.tr_key("grp_tray")))
        g_tray = _make_card()
        f_tray = QFormLayout(g_tray)
        f_tray.setContentsMargins(18, 16, 18, 16)
        f_tray.setSpacing(12)

        tray_info = QLabel(f"{self.tr_key('lbl_tray_status')}: {self.tray_status_msg}")
        tray_info.setStyleSheet("color: #33d17a;" if self.tray_supported else "color: #f6d32d;")

        self.close_behavior_combo = QComboBox()
        self.close_behavior_combo.addItem(self.tr_key("close_auto"), "auto")
        self.close_behavior_combo.addItem(self.tr_key("close_tray"), "tray")
        self.close_behavior_combo.addItem(self.tr_key("close_minimize"), "minimize")
        self.close_behavior_combo.addItem(self.tr_key("close_quit"), "quit")
        cb_idx = self.close_behavior_combo.findData(self.settings.get("close_behavior", "auto"))
        if cb_idx >= 0:
            self.close_behavior_combo.setCurrentIndex(cb_idx)

        self.lang_combo = QComboBox()
        self.lang_combo.addItem(self.tr_key("lang_auto"), "auto")
        self.lang_combo.addItem("Tiếng Việt", "vi")
        self.lang_combo.addItem("English", "en")
        l_idx = self.lang_combo.findData(self.settings.get("language", "auto"))
        if l_idx >= 0:
            self.lang_combo.setCurrentIndex(l_idx)

        f_tray.addRow(tray_info)
        f_tray.addRow(self.tr_key("lbl_close_action"), self.close_behavior_combo)
        f_tray.addRow(self.tr_key("lbl_language"), self.lang_combo)
        auto_vbox.addWidget(g_tray)

        save_row = QHBoxLayout()
        save_btn = QPushButton(self.tr_key("btn_save_all"))
        save_btn.setObjectName("primaryBtn")
        save_btn.setMinimumHeight(38)
        save_btn.clicked.connect(self.save_preferences)
        save_row.addStretch()
        save_row.addWidget(save_btn)
        auto_vbox.addLayout(save_row)
        auto_vbox.addStretch()

        self.pages.addWidget(auto_scroll)

        # === PAGE 3: ABOUT & DIAGNOSTICS ===
        about_scroll, al = _make_clamped_scroll(760)

        hero = QWidget()
        hero_vbox = QVBoxLayout(hero)
        hero_vbox.setContentsMargins(0, 8, 0, 8)
        hero_vbox.setSpacing(6)
        hero_vbox.setAlignment(Qt.AlignmentFlag.AlignCenter)

        h_about = QLabel(APP_NAME)
        h_about.setAlignment(Qt.AlignmentFlag.AlignCenter)
        h_about.setStyleSheet("font-size: 22px; font-weight: 700; color: #ffffff;")
        hero_vbox.addWidget(h_about)

        ver_pill = QLabel(f"v{APP_VERSION}  ·  {APP_ID}")
        ver_pill.setObjectName("activeBadge")
        ver_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_vbox.addWidget(ver_pill, alignment=Qt.AlignmentFlag.AlignCenter)

        sub_about = QLabel(self.tr_key("app_subtitle"))
        sub_about.setObjectName("mutedText")
        sub_about.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_vbox.addWidget(sub_about)
        al.addWidget(hero)

        al.addWidget(_make_section_title("Environment & Sandbox Diagnostics"))
        diag_box = _make_card()
        df = QFormLayout(diag_box)
        df.setContentsMargins(18, 16, 18, 16)
        df.setSpacing(10)
        df.addRow("Desktop / Session:", QLabel(f"{self.de_name} ({self.display_proto})"))
        df.addRow("Flatpak Sandbox:", QLabel("Active (/.flatpak-info)" if IS_FLATPAK else "Host / Native"))
        df.addRow("System Tray:", QLabel(self.tray_status_msg))
        df.addRow("User Theme Dirs:", QLabel(f"{USER_THEMES}, {LOCAL_SHARE_THEMES}"))
        df.addRow("System Theme Dirs:", QLabel(", ".join(str(p) for p in get_system_theme_dirs())))
        df.addRow("Config File:", QLabel(str(CONFIG_FILE)))
        al.addWidget(diag_box)

        how_row = QHBoxLayout()
        btn_how = QPushButton(self.tr_key("how_it_works_btn"))
        btn_how.clicked.connect(self._show_how_it_works_dialog)
        how_row.addStretch()
        how_row.addWidget(btn_how)
        how_row.addStretch()
        al.addLayout(how_row)
        al.addStretch()
        self.pages.addWidget(about_scroll)

        self.status_active_lbl = QLabel()
        self.statusBar().addPermanentWidget(self.status_active_lbl)
        self._update_status_indicator()
        self.view_group.idClicked.connect(self._on_view_switched)

    def _on_view_switched(self, idx: int) -> None:
        self.pages.setCurrentIndex(idx)
        self._sync_system_toggles()

    # --- 2-Way System Toggle Sync & Handlers ---
    def _sync_system_toggles(self) -> None:
        self._syncing_toggles = True
        try:
            self.autostart_toggle.setChecked(is_autostart_enabled())
            self.gnome_shortcut_toggle.setChecked(is_gnome_shortcut_registered())
            if is_flatpak_override_supported():
                self.flatpak_override_toggle.setChecked(is_flatpak_cursor_override_enabled())
            if not IS_FLATPAK:
                installed = is_desktop_launcher_installed()
                self.btn_desktop_launcher.setText(
                    self.tr_key("btn_remove_desktop") if installed else self.tr_key("btn_install_desktop")
                )
        finally:
            self._syncing_toggles = False

    def _on_autostart_toggled(self, checked: bool) -> None:
        if self._syncing_toggles:
            return
        ok, msg = set_autostart_enabled(checked)
        self.statusBar().showMessage(msg, 4500)
        if not ok:
            self._syncing_toggles = True
            self.autostart_toggle.setChecked(not checked)
            self._syncing_toggles = False
            QMessageBox.warning(self, APP_NAME, msg)

    def _on_gnome_shortcut_toggled(self, checked: bool) -> None:
        if self._syncing_toggles:
            return
        if checked:
            accel = self.gnome_accel.text().strip() or "<Primary><Alt>r"
            self.settings["gnome_shortcut"] = accel
            self.save_settings()
            ok, msg = register_gnome_custom_shortcut(accel)
        else:
            ok, msg = unregister_gnome_custom_shortcut()
        self.statusBar().showMessage(msg, 4500)
        if not ok:
            self._syncing_toggles = True
            self.gnome_shortcut_toggle.setChecked(not checked)
            self._syncing_toggles = False
            QMessageBox.warning(self, APP_NAME, msg)

    def _on_update_gnome_accel(self) -> None:
        accel = self.gnome_accel.text().strip() or "<Primary><Alt>r"
        self.settings["gnome_shortcut"] = accel
        self.save_settings()
        ok, msg = register_gnome_custom_shortcut(accel)
        if ok:
            self._syncing_toggles = True
            self.gnome_shortcut_toggle.setChecked(True)
            self._syncing_toggles = False
            QMessageBox.information(self, APP_NAME, msg)
        else:
            QMessageBox.warning(self, APP_NAME, msg)

    def _on_flatpak_override_toggled(self, checked: bool) -> None:
        if self._syncing_toggles:
            return
        ok, msg = set_flatpak_cursor_override(checked)
        self.statusBar().showMessage(msg, 4500)
        if not ok:
            self._syncing_toggles = True
            self.flatpak_override_toggle.setChecked(not checked)
            self._syncing_toggles = False
            QMessageBox.warning(self, APP_NAME, msg)

    def _on_toggle_desktop_launcher(self) -> None:
        currently = is_desktop_launcher_installed()
        ok, msg = set_desktop_launcher_installed(not currently)
        self._sync_system_toggles()
        if ok:
            QMessageBox.information(self, APP_NAME, msg)
        else:
            QMessageBox.warning(self, APP_NAME, msg)

    def _on_preview_inherit_saved(self, checked: bool) -> None:
        self.settings["preview_inherit_parent"] = checked
        self.save_settings()

    def _on_instant_size_toggled(self, checked: bool) -> None:
        self.settings["instant_size_apply"] = checked
        self.save_settings()

    # --- Size & Status Helpers ---
    def _on_size_changed(self, value: int) -> None:
        self.size_label.setText(f"{value} px")
        t = self.selected()
        if t:
            self.preview.load_theme(Path(t["path"]), value)

    def _on_size_released(self) -> None:
        if self.settings.get("instant_size_apply", True):
            self._apply_current_size_now()

    def _on_preset_selected(self, text: str) -> None:
        digits = "".join(ch for ch in text if ch.isdigit())
        if digits:
            self.size.setValue(int(digits))
            if self.settings.get("instant_size_apply", True):
                self._apply_current_size_now()

    def _apply_current_size_now(self) -> None:
        target_id = self.current_id
        if not target_id:
            t = self.selected()
            if t:
                target_id = t["id"]
        if target_id:
            self._apply_by_id(target_id, show_dialog=False)
        else:
            self.settings["size"] = self.size.value()
            self.save_settings()
            self._update_status_indicator()

    def _update_status_indicator(self) -> None:
        theme_txt = self.current_id or self.tr_key("active_unset")
        self.active_badge.setText(f"{self.tr_key('active_prefix')}: {theme_txt} · {self.size.value()}px")
        bag = self.settings.get("shuffle_bag", [])
        self.bag_status_lbl.setText(self.tr_key("bag_remaining", n=len(bag)))
        self.status_active_lbl.setText(f"{theme_txt} ({self.size.value()} px)")

    def _tick_countdown(self) -> None:
        if not self.timer.isActive() or self._next_random_ts <= 0:
            self.countdown_lbl.setText(self.tr_key("status_off"))
            return
        rem = max(0, int(self._next_random_ts - time.time()))
        mins, secs = divmod(rem, 60)
        hours, mins = divmod(mins, 60)
        prefix = self.tr_key("status_next_in")
        if hours > 0:
            self.countdown_lbl.setText(f"{prefix}: {hours:02d}:{mins:02d}:{secs:02d}")
        else:
            self.countdown_lbl.setText(f"{prefix}: {mins:02d}:{secs:02d}")

    def _reset_shuffle_bag(self) -> None:
        self.settings["shuffle_bag"] = []
        self.save_settings()
        self._update_status_indicator()
        self.statusBar().showMessage("Shuffle Bag reshuffled.", 3500)

    # --- System Tray ---
    def setup_tray(self) -> None:
        self.tray: QSystemTrayIcon | None = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        self.tray = QSystemTrayIcon(self._build_tray_icon(), self)
        self.tray.setToolTip(APP_NAME)
        self.tray.activated.connect(self._on_tray_activated)

        self.tray_menu = QMenu()
        act_show = QAction(f"Open {APP_NAME}", self)
        act_show.triggered.connect(self._restore_from_tray)

        act_rand = QAction(self.tr_key("btn_random_now"), self)
        act_rand.triggered.connect(self.randomize)

        self.tray_quick_menu = QMenu("Quick Apply", self.tray_menu)

        act_quit = QAction("Quit", self)
        act_quit.triggered.connect(self._quit_application)

        self.tray_menu.addAction(act_show)
        self.tray_menu.addAction(act_rand)
        self.tray_menu.addMenu(self.tray_quick_menu)
        self.tray_menu.addSeparator()
        self.tray_menu.addAction(act_quit)

        self.tray.setContextMenu(self.tray_menu)
        self.tray.show()

    def _build_tray_icon(self) -> QIcon:
        if self.current_id:
            for root in (USER_THEMES, LOCAL_SHARE_THEMES, *get_system_theme_dirs()):
                cfile = root / self.current_id / "cursors" / "left_ptr"
                if cfile.is_file():
                    frames = parse_xcursor(cfile, 32)
                    if frames:
                        return QIcon(frames[0][0])

        pix = QPixmap(32, 32)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor("#3584e4"))
        p.setPen(QColor("#1c1c1c"))
        p.drawPolygon(
            [
                QPoint(7, 4),
                QPoint(7, 25),
                QPoint(13, 20),
                QPoint(18, 28),
                QPoint(21, 26),
                QPoint(16, 18),
                QPoint(24, 18),
            ]
        )
        p.end()
        return QIcon(pix)

    def _rebuild_tray_quick_menu(self) -> None:
        if not self.tray:
            return
        self.tray_quick_menu.clear()
        user_list = [t for t in self.themes if t["user"]]
        display_list = user_list if user_list else self.themes[:12]
        for t in display_list[:15]:
            act = QAction(t["name"], self.tray_quick_menu)
            act.setCheckable(True)
            act.setChecked(t["id"] == self.current_id)
            tid = t["id"]
            act.triggered.connect(lambda _checked=False, theme_id=tid: self._apply_by_id(theme_id))
            self.tray_quick_menu.addAction(act)
        self.tray.setIcon(self._build_tray_icon())

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self.isVisible() and not self.isMinimized():
                self.hide()
            else:
                self._restore_from_tray()

    def _restore_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _quit_application(self) -> None:
        self._quitting = True
        if self.tray:
            self.tray.hide()
        QApplication.quit()

    def closeEvent(self, event) -> None:
        if self._quitting:
            super().closeEvent(event)
            return

        behavior = self.settings.get("close_behavior", "auto")
        if behavior == "auto":
            if self.tray is not None and self.tray.isVisible() and self.tray_supported:
                behavior = "tray"
            elif self.timer.isActive():
                behavior = "minimize"
            else:
                behavior = "quit"

        if behavior == "tray" and self.tray is not None and self.tray.isVisible():
            event.ignore()
            self.hide()
            return
        if behavior == "minimize":
            event.ignore()
            self.showMinimized()
            return

        super().closeEvent(event)

    def _format_theme_label(self, t: dict) -> str:
        active_tag = f"  •  {self.tr_key('tag_active')}" if t["id"] == self.current_id else ""
        return f"{t['name']}{active_tag}"

    # --- Theme Library & Pool Checkboxes ---
    def refresh(self) -> None:
        self.themes = scan_themes()
        if not self.settings.get("random_included_initialized", False):
            user_ids = [t["id"] for t in self.themes if t["user"]]
            self.settings["random_included"] = user_ids if user_ids else [t["id"] for t in self.themes]
            self.settings["random_included_initialized"] = True
            self.save_settings()

        included_set = set(self.settings.get("random_included", []))

        self._populating_list = True
        self.list.clear()
        for t in self.themes:
            item = QListWidgetItem(self._format_theme_label(t))
            item.setToolTip(f"{t['id']} ({'User' if t['user'] else 'System'})")
            item.setData(Qt.ItemDataRole.UserRole, t["id"])
            item.setData(Qt.ItemDataRole.UserRole + 1, t["user"])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if t["id"] in included_set else Qt.CheckState.Unchecked
            )
            icon = get_cached_thumbnail(Path(t["path"]), 24)
            if not icon.isNull():
                item.setIcon(icon)
            self.list.addItem(item)
        self._populating_list = False

        self.filter_themes(self.search.text())
        selected_row = -1
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.ItemDataRole.UserRole) == self.current_id:
                selected_row = i
                break
        if selected_row >= 0:
            self.list.setCurrentRow(selected_row)
        elif self.list.count() > 0:
            self.list.setCurrentRow(0)
        else:
            self.preview.clear_preview()
            self.info.setText(self.tr_key("no_themes_found"))
        self._rebuild_tray_quick_menu()
        self._update_status_indicator()

    def _on_list_item_checked(self, item: QListWidgetItem) -> None:
        if self._populating_list:
            return
        included: list[str] = []
        for i in range(self.list.count()):
            it = self.list.item(i)
            if it.checkState() == Qt.CheckState.Checked:
                included.append(it.data(Qt.ItemDataRole.UserRole))
        self.settings["random_included"] = included
        self.save_settings()
        self._update_status_indicator()
        if self.source_filter.currentIndex() == 3:
            self.filter_themes(self.search.text())

    def _select_all_user_in_pool(self) -> None:
        self._populating_list = True
        included: list[str] = []
        for i in range(self.list.count()):
            it = self.list.item(i)
            is_user = bool(it.data(Qt.ItemDataRole.UserRole + 1))
            it.setCheckState(Qt.CheckState.Checked if is_user else Qt.CheckState.Unchecked)
            if is_user:
                included.append(it.data(Qt.ItemDataRole.UserRole))
        self._populating_list = False
        self.settings["random_included"] = included
        self.settings["shuffle_bag"] = []
        self.save_settings()
        self._update_status_indicator()
        self.filter_themes(self.search.text())

    def _clear_all_in_pool(self) -> None:
        self._populating_list = True
        for i in range(self.list.count()):
            self.list.item(i).setCheckState(Qt.CheckState.Unchecked)
        self._populating_list = False
        self.settings["random_included"] = []
        self.settings["shuffle_bag"] = []
        self.save_settings()
        self._update_status_indicator()
        self.filter_themes(self.search.text())

    def filter_themes(self, text: str) -> None:
        q = text.lower().strip()
        mode = self.source_filter.currentIndex()
        for i in range(self.list.count()):
            item = self.list.item(i)
            is_user = bool(item.data(Qt.ItemDataRole.UserRole + 1))
            is_checked = item.checkState() == Qt.CheckState.Checked
            match_source = (
                mode == 0
                or (mode == 1 and is_user)
                or (mode == 2 and not is_user)
                or (mode == 3 and is_checked)
            )
            match_text = q in item.text().lower() or q in str(item.data(Qt.ItemDataRole.UserRole) or "").lower()
            item.setHidden(not (match_source and match_text))

    def selected(self) -> dict | None:
        item = self.list.currentItem()
        if not item:
            return None
        tid = item.data(Qt.ItemDataRole.UserRole)
        return next((t for t in self.themes if t["id"] == tid), None)

    def show_details(self, current: QListWidgetItem | None, previous: QListWidgetItem | None = None) -> None:
        t = self.selected()
        if not t:
            self.preview.clear_preview()
            for btn in (self.btn_pack_info, self.btn_open_dir, self.btn_export, self.btn_rename, self.btn_delete):
                btn.setEnabled(False)
            return
        self.btn_pack_info.setEnabled(True)
        self.btn_open_dir.setEnabled(True)
        self.btn_export.setEnabled(True)
        self.btn_rename.setEnabled(bool(t["user"]))
        self.btn_delete.setEnabled(bool(t["user"]))
        self.title.setText(t["name"])
        kind = "User" if t["user"] else "System"
        self.info.setText(self.tr_key("summary_short", kind=kind, count=t["count"]))
        self.preview.load_theme(Path(t["path"]), self.size.value())

    def _show_pack_details_dialog(self) -> None:
        t = self.selected()
        if not t:
            return
        kind = self.tr_key("kind_user") if t["user"] else self.tr_key("kind_system")
        comment_block = f"\n{self.tr_key('detail_desc')}: {t['comment']}" if t["comment"] else ""
        line1 = self.tr_key(
            "detail_line1",
            id=t["id"],
            count=t["count"],
            inherits=t["inherits"] or self.tr_key("none"),
        )
        line2 = self.tr_key("detail_line2", kind=kind, path=t["path"])
        QMessageBox.information(self, t["name"], f"{line1}\n{line2}{comment_block}")

    def _show_how_it_works_dialog(self) -> None:
        QMessageBox.information(
            self,
            self.tr_key("how_it_works_btn"),
            "• Applies Xcursor themes natively via gsettings (org.gnome.desktop.interface) for GNOME Shell Wayland/X11, and synchronizes GTK 3/4, ~/.icons/default, and ~/.Xresources.\n\n"
            "• Non-repeating Shuffle Bag rotation cycles cleanly through every checked cursor pack before repeating.\n\n"
            "• Supports CLI flags --random, --apply <id>, --size <px>, --status, and --background with single-instance IPC.",
        )

    def open_selected_folder(self) -> None:
        t = self.selected()
        if not t:
            return
        url = QUrl.fromLocalFile(t["path"])
        if not QDesktopServices.openUrl(url) and shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", t["path"]])

    def _update_list_active_labels(self) -> None:
        self._populating_list = True
        for i in range(self.list.count()):
            it = self.list.item(i)
            tid = it.data(Qt.ItemDataRole.UserRole)
            t = next((x for x in self.themes if x["id"] == tid), None)
            if not t:
                continue
            it.setText(self._format_theme_label(t))
        self._populating_list = False

    def _apply_by_id(self, theme_id: str, show_dialog: bool = False) -> None:
        ok, errors = apply_theme(theme_id, self.size.value())
        self.current_id = theme_id
        self.settings["active_theme"] = self.current_id
        self.settings["size"] = self.size.value()
        self.save_settings()
        self._update_list_active_labels()
        self._rebuild_tray_quick_menu()
        self._update_status_indicator()

        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.ItemDataRole.UserRole) == theme_id:
                self.list.setCurrentRow(i)
                break

        self.statusBar().showMessage(f"{self.tr_key('active_prefix')}: {theme_id} ({self.size.value()} px)", 5000)
        if show_dialog:
            msg = self.tr_key("msg_applied_body")
            if errors:
                msg += "\n\n" + "\n".join(errors[:5])
            QMessageBox.information(self, self.tr_key("msg_applied_title"), msg if ok else msg)

    def apply_selected(self) -> None:
        t = self.selected()
        if not t:
            return
        self._apply_by_id(t["id"], show_dialog=True)

    def randomize(self) -> None:
        if not self.themes:
            return
        choice, new_bag = compute_next_random(self.themes, self.settings)
        if not choice:
            return

        self.settings["shuffle_bag"] = new_bag
        self.settings["last_random_at"] = time.time()
        self._apply_by_id(choice["id"], show_dialog=False)

        if self.timer.isActive() and self.settings.get("reset_timer_on_manual", True):
            ms = max(1, int(self.settings.get("interval_minutes", 30))) * 60 * 1000
            self.timer.start(ms)
            self._next_random_ts = time.time() + (ms / 1000.0)

        self.statusBar().showMessage(f"{choice['name']} ({len(new_bag)} left)", 5000)

    def restore_schedule(self) -> None:
        if self.settings.get("random_on_start", False):
            QTimer.singleShot(900, self.randomize)

        minutes = max(1, int(self.settings.get("interval_minutes", 30)))
        interval_sec = minutes * 60
        if self.settings.get("random_enabled", False):
            last_ts = float(self.settings.get("last_random_at", 0.0))
            elapsed = time.time() - last_ts if last_ts > 0 else 0.0
            if 0 < elapsed < interval_sec:
                rem_sec = max(5.0, interval_sec - elapsed)
            else:
                rem_sec = float(interval_sec)
            self.timer.start(int(rem_sec * 1000))
            self._next_random_ts = time.time() + rem_sec
        else:
            self.timer.stop()
            self._next_random_ts = 0.0
        self._update_status_indicator()
        self._tick_countdown()

    def save_preferences(self) -> None:
        old_lang = self.settings.get("language", "auto")
        new_lang = self.lang_combo.currentData()
        self.settings.update(
            {
                "random_enabled": self.random_check.isChecked(),
                "interval_minutes": self.interval.value(),
                "random_pool_mode": self.pool_mode_combo.currentData(),
                "reset_timer_on_manual": self.reset_on_manual_check.isChecked(),
                "random_on_start": self.on_start.isChecked(),
                "close_behavior": self.close_behavior_combo.currentData(),
                "hotkey": self.hotkey.text().strip() or "Ctrl+Alt+R",
                "gnome_shortcut": self.gnome_accel.text().strip() or "<Primary><Alt>r",
                "size": self.size.value(),
                "language": new_lang,
            }
        )
        self.save_settings()
        if self.settings["random_enabled"]:
            ms = self.interval.value() * 60 * 1000
            self.timer.start(ms)
            self._next_random_ts = time.time() + (ms / 1000.0)
        else:
            self.timer.stop()
            self._next_random_ts = 0.0

        try:
            self.shortcut.setKey(QKeySequence(self.settings["hotkey"]))
        except Exception:
            pass
        self._update_status_indicator()
        self._tick_countdown()
        msg = self.tr_key("msg_saved_body")
        if new_lang != old_lang:
            msg += "\n(Restart app to apply interface language change)"
        QMessageBox.information(self, self.tr_key("msg_saved_title"), msg)

    # --- Import / Rename / Delete / Export ---
    def _install_theme_dirs(self, candidates: list[Path]) -> list[str]:
        USER_THEMES.mkdir(parents=True, exist_ok=True)
        installed: list[str] = []
        included = list(self.settings.get("random_included", []))
        for src in candidates:
            validate_internal_symlinks(src)
            dest_name = src.name
            dest = USER_THEMES / dest_name
            if dest.exists():
                new_name, ok = QInputDialog.getText(
                    self,
                    "Duplicate theme folder",
                    f"Theme '{dest_name}' already exists in ~/.icons.\nEnter a new folder name (or keep to overwrite):",
                    text=f"{dest_name}-imported",
                )
                if not ok:
                    continue
                cleaned = new_name.strip().replace("/", "_").replace("\\", "_")
                if not cleaned or cleaned in (".", ".."):
                    continue
                dest_name = cleaned
                dest = USER_THEMES / dest_name
                if dest.exists():
                    shutil.rmtree(dest)

            shutil.copytree(src, dest, symlinks=True)
            installed.append(dest_name)
            if dest_name not in included:
                included.append(dest_name)

        self.settings["random_included"] = included
        self.save_settings()
        return installed

    def import_pack_archive(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select ZIP/TAR pack",
            "",
            "Archive (*.zip *.tar *.tar.gz *.tgz *.tar.xz *.tar.bz2);;All files (*)",
        )
        if not path:
            return

        staging = CONFIG_DIR / "import-staging"
        try:
            candidates = extract_themes_safely(Path(path), staging)
            installed = self._install_theme_dirs(candidates)
            if installed:
                self.current_id = installed[0]
                self.refresh()
                QMessageBox.information(
                    self,
                    APP_NAME,
                    f"Installed {len(installed)} theme(s) to {USER_THEMES}:\n• " + "\n• ".join(installed),
                )
        except Exception as e:
            QMessageBox.critical(self, APP_NAME, str(e))
        finally:
            shutil.rmtree(staging, ignore_errors=True)

    def import_pack_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select cursor theme folder")
        if not folder:
            return
        fp = Path(folder)
        candidates: list[Path] = []
        if (fp / "index.theme").is_file() and (fp / "cursors").is_dir():
            candidates.append(fp)
        else:
            for child in fp.iterdir():
                if child.is_dir() and (child / "index.theme").is_file() and (child / "cursors").is_dir():
                    candidates.append(child)

        if not candidates:
            QMessageBox.warning(self, APP_NAME, self.tr_key("no_themes_found"))
            return

        try:
            installed = self._install_theme_dirs(candidates)
            if installed:
                self.current_id = installed[0]
                self.refresh()
                QMessageBox.information(
                    self,
                    APP_NAME,
                    f"Installed {len(installed)} theme(s) to {USER_THEMES}:\n• " + "\n• ".join(installed),
                )
        except (OSError, ValueError) as e:
            QMessageBox.critical(self, APP_NAME, str(e))

    def rename_pack(self) -> None:
        t = self.selected()
        if not t or not t["user"]:
            return
        new_title, ok = QInputDialog.getText(
            self,
            self.tr_key("btn_rename"),
            "New display Name in index.theme:",
            text=t["name"],
        )
        if not ok or not new_title.strip():
            return
        try:
            idx_path = Path(t["path"]) / "index.theme"
            update_ini_section(idx_path, "[Icon Theme]", {"Name": new_title.strip()})
            self.refresh()
        except OSError as e:
            QMessageBox.critical(self, APP_NAME, str(e))

    def delete_pack(self) -> None:
        t = self.selected()
        if not t or not t["user"]:
            return
        answer = QMessageBox.question(
            self,
            self.tr_key("btn_delete"),
            f"Delete '{t['name']}' ({t['id']}) from {USER_THEMES}?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            shutil.rmtree(Path(t["path"]))
            if self.current_id == t["id"]:
                self.current_id = ""
                self.settings["active_theme"] = ""
            self.settings["random_included"] = [
                x for x in self.settings.get("random_included", []) if x != t["id"]
            ]
            self.settings["shuffle_bag"] = [
                x for x in self.settings.get("shuffle_bag", []) if x != t["id"]
            ]
            self.save_settings()
            self.refresh()
        except OSError as e:
            QMessageBox.critical(self, APP_NAME, str(e))

    def export_pack(self) -> None:
        t = self.selected()
        if not t:
            return
        dest, _ = QFileDialog.getSaveFileName(self, self.tr_key("btn_export"), f"{t['id']}.zip", "ZIP (*.zip)")
        if not dest:
            return
        try:
            export_theme_zip(Path(t["path"]), Path(dest))
            QMessageBox.information(self, APP_NAME, f"Exported to:\n{dest}")
        except OSError as e:
            QMessageBox.critical(self, APP_NAME, str(e))
