"""Obsidian PySide6 GUI for CursorPack Manager."""
from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

from PySide6.QtCore import QPoint, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QDesktopServices,
    QIcon,
    QKeySequence,
    QPainter,
    QPixmap,
    QShortcut,
)
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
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
    QSystemTrayIcon,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import APP_ID, APP_NAME, APP_VERSION
from .archive_safe import export_theme_zip, extract_themes_safely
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

PREVIEW_ROLE_SPECS = [
    (("left_ptr", "default", "arrow"), "role_arrow"),
    (("hand2", "pointer", "hand1"), "role_link"),
    (("xterm", "text", "ibeam"), "role_text"),
    (("left_ptr_watch", "watch", "wait", "progress"), "role_wait"),
    (("crosshair", "cross", "tcross"), "role_crosshair"),
    (("fleur", "move", "all-scroll"), "role_move"),
    (("sb_h_double_arrow", "size_hor", "ew-resize"), "role_resize"),
    (("not-allowed", "crossed_circle", "no-drop"), "role_forbidden"),
]

OBSIDIAN_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0f1217;
    color: #e2e8f0;
    font-size: 13px;
}
QFrame#headerBar {
    background-color: #141922;
    border-bottom: 1px solid #232b38;
}
QLabel#appTitle {
    font-size: 17px;
    font-weight: 700;
    color: #f8fafc;
}
QLabel#appSubtitle {
    font-size: 12px;
    color: #8b9bb4;
}
QLabel#envBadge {
    background-color: #182232;
    border: 1px solid #28384f;
    border-radius: 11px;
    padding: 3px 10px;
    color: #7dd3fc;
    font-size: 11px;
    font-weight: 600;
}
QLabel#activeBadge {
    background-color: #132a2e;
    border: 1px solid #1e4d56;
    border-radius: 11px;
    padding: 3px 10px;
    color: #38bdf8;
    font-size: 11px;
    font-weight: 600;
}
QTabWidget::pane {
    border: 1px solid #222a36;
    border-radius: 8px;
    background-color: #131720;
    margin-top: -1px;
}
QTabBar::tab {
    background-color: #0f1217;
    color: #8b9bb4;
    padding: 8px 18px;
    border: 1px solid transparent;
    border-bottom: none;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    margin-right: 4px;
}
QTabBar::tab:hover {
    color: #cbd5e1;
    background-color: #141922;
}
QTabBar::tab:selected {
    background-color: #131720;
    color: #38bdf8;
    border-color: #222a36;
    font-weight: 600;
}
QLineEdit, QComboBox, QSpinBox {
    background-color: #181e29;
    border: 1px solid #283244;
    border-radius: 6px;
    padding: 6px 10px;
    color: #e2e8f0;
    selection-background-color: #0284c7;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border-color: #38bdf8;
}
QComboBox::drop-down {
    border: none;
    width: 22px;
}
QListWidget {
    background-color: #161b24;
    border: 1px solid #252e3d;
    border-radius: 8px;
    padding: 4px;
    outline: none;
}
QListWidget::item {
    padding: 7px 8px;
    border-radius: 6px;
    margin: 1px 0;
}
QListWidget::item:hover {
    background-color: #1c2432;
}
QListWidget::item:selected {
    background-color: #173247;
    color: #7dd3fc;
    border: 1px solid #275678;
}
QListWidget::indicator {
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid #3c4a63;
    background-color: #121721;
}
QListWidget::indicator:checked {
    background-color: #0284c7;
    border-color: #38bdf8;
}
QGroupBox, QFrame#card {
    background-color: #161b24;
    border: 1px solid #242d3c;
    border-radius: 8px;
    margin-top: 10px;
    padding-top: 12px;
    font-weight: 600;
    color: #cbd5e1;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #94a3b8;
}
QPushButton {
    background-color: #1a212e;
    border: 1px solid #2c3648;
    border-radius: 6px;
    padding: 7px 12px;
    color: #e2e8f0;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #222b3b;
    border-color: #38bdf8;
}
QPushButton:pressed {
    background-color: #151b26;
}
QPushButton#primaryBtn {
    background-color: #0284c7;
    border: 1px solid #0ea5e9;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#primaryBtn:hover {
    background-color: #0369a1;
}
QPushButton#accentGhostBtn {
    background-color: #142736;
    border: 1px solid #234966;
    color: #7dd3fc;
    font-weight: 600;
}
QPushButton#accentGhostBtn:hover {
    background-color: #193347;
    border-color: #38bdf8;
}
QPushButton#dangerBtn:hover {
    border-color: #f87171;
    color: #fca5a5;
    background-color: #2a181d;
}
QCheckBox {
    spacing: 8px;
    color: #dce4ee;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #3c4a63;
    background-color: #161c26;
}
QCheckBox::indicator:checked {
    background-color: #0284c7;
    border-color: #38bdf8;
}
QCheckBox::indicator:disabled {
    background-color: #12161f;
    border-color: #232b38;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #232c3b;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #0284c7;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #38bdf8;
    width: 15px;
    height: 15px;
    margin: -5px 0;
    border-radius: 7px;
}
QStatusBar {
    background-color: #0c0f14;
    color: #8b9bb4;
    border-top: 1px solid #1e2531;
}
"""


class CheckerboardCanvas(QLabel):
    """Preview tile with toggleable dark/light checkerboard background for cursor visibility."""

    def __init__(self, size: int = 56):
        super().__init__()
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._pixmap: QPixmap | None = None
        self._light_bg = False

    def set_light_background(self, light: bool) -> None:
        self._light_bg = light
        self.update()

    def set_cursor_frame(self, pixmap: QPixmap | None, xhot: int = 0, yhot: int = 0) -> None:
        self._pixmap = pixmap
        if pixmap and not pixmap.isNull():
            hx = max(0, min(xhot, pixmap.width() - 1))
            hy = max(0, min(yhot, pixmap.height() - 1))
            self.setCursor(QCursor(pixmap, hx, hy))
        else:
            self.unsetCursor()
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        tile = 8
        if self._light_bg:
            c1, c2, border = QColor("#e2e8f0"), QColor("#cbd5e1"), QColor("#94a3b8")
        else:
            c1, c2, border = QColor("#181f2a"), QColor("#212a38"), QColor("#2d384b")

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


class CursorPreviewWidget(QGroupBox):
    """Displays static and animated Xcursor previews with parent theme inheritance & dark/light toggle."""

    def __init__(self, i18n: Translator, inherit_enabled: bool = True):
        super().__init__(i18n.tr("preview_title"))
        self.i18n = i18n
        self._inherit_enabled = inherit_enabled
        self._current_theme_path: Path | None = None
        self._current_size = 32
        self._tiles: list[tuple[CheckerboardCanvas, QLabel]] = []
        self._animations: list[tuple[int, list[tuple[QPixmap, int, int, int]]]] = []
        self._frame_idx = 0

        outer = QVBoxLayout(self)
        outer.setSpacing(8)

        top_bar = QHBoxLayout()
        hint = QLabel(i18n.tr("preview_hint"))
        hint.setStyleSheet("font-size: 11px; color: #7c8da6; font-weight: 400;")

        self.inherit_toggle = QCheckBox(i18n.tr("preview_inherit_chk"))
        self.inherit_toggle.setChecked(inherit_enabled)
        self.inherit_toggle.setStyleSheet("font-size: 11px; color: #94a3b8; font-weight: 400;")
        self.inherit_toggle.toggled.connect(self._on_inherit_toggled)

        self.bg_toggle = QCheckBox(i18n.tr("preview_light_bg"))
        self.bg_toggle.setStyleSheet("font-size: 11px; color: #94a3b8; font-weight: 400;")
        self.bg_toggle.toggled.connect(self._toggle_bg)

        top_bar.addWidget(hint)
        top_bar.addStretch()
        top_bar.addWidget(self.inherit_toggle)
        top_bar.addWidget(self.bg_toggle)
        outer.addLayout(top_bar)

        grid = QGridLayout()
        grid.setSpacing(8)
        for idx, (_aliases, label_key) in enumerate(PREVIEW_ROLE_SPECS):
            cell = QVBoxLayout()
            cell.setSpacing(3)
            cell.setAlignment(Qt.AlignmentFlag.AlignCenter)
            canvas = CheckerboardCanvas(56)
            lbl = QLabel(i18n.tr(label_key))
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet("font-size: 11px; color: #94a3b8; font-weight: 400;")
            cell.addWidget(canvas, alignment=Qt.AlignmentFlag.AlignCenter)
            cell.addWidget(lbl)
            grid.addLayout(cell, idx // 4, idx % 4)
            self._tiles.append((canvas, lbl))
        outer.addLayout(grid)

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
        for (canvas, lbl), (_aliases, label_key) in zip(self._tiles, PREVIEW_ROLE_SPECS):
            canvas.set_cursor_frame(None)
            canvas.setToolTip("")
            lbl.setText(self.i18n.tr(label_key))

    def load_theme(self, theme_path: Path, preferred_size: int = 32) -> None:
        self._current_theme_path = theme_path
        self._current_size = preferred_size
        self._anim_timer.stop()
        self._animations.clear()
        self._frame_idx = 0

        cursors_dir = theme_path / "cursors"
        if not cursors_dir.is_dir():
            self.clear_preview()
            return

        chain = resolve_theme_inheritance_chain(theme_path) if self._inherit_enabled else [theme_path]
        used_files: set[str] = set()
        resolved_slots: list[tuple[Path | None, str, str]] = []

        for aliases, label_key in PREVIEW_ROLE_SPECS:
            display_name = self.i18n.tr(label_key)
            matched: Path | None = None
            source_theme = ""
            for dir_idx, tdir in enumerate(chain):
                cdir = tdir / "cursors"
                if not cdir.is_dir():
                    continue
                for alias in aliases:
                    candidate = cdir / alias
                    if candidate.is_file():
                        matched = candidate
                        source_theme = "" if dir_idx == 0 else tdir.name
                        if dir_idx == 0:
                            used_files.add(alias)
                        break
                if matched is not None:
                    break
            resolved_slots.append((matched, display_name, source_theme))

        extra_files = sorted(
            [p for p in cursors_dir.iterdir() if p.is_file() and p.name not in used_files],
            key=lambda p: p.name,
        )
        extra_iter = iter(extra_files)
        for i, (matched, _display_name, _src) in enumerate(resolved_slots):
            if matched is None:
                nxt = next(extra_iter, None)
                if nxt is not None:
                    resolved_slots[i] = (nxt, nxt.name[:11], "")

        min_delay = 120
        has_animation = False
        for idx, ((canvas, lbl), (cpath, title, inherited_from)) in enumerate(
            zip(self._tiles, resolved_slots)
        ):
            lbl.setText(title)
            if cpath is None:
                canvas.set_cursor_frame(None)
                canvas.setToolTip("")
                continue
            frames = parse_xcursor(cpath, preferred_size)
            if not frames:
                canvas.set_cursor_frame(None)
                canvas.setToolTip("")
                continue
            pix, xhot, yhot, delay = frames[0]
            canvas.set_cursor_frame(pix, xhot, yhot)
            tip = f"{cpath.name} ({pix.width()}x{pix.height()}px)"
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
        self.resize(1040, 710)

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

        # Header Bar
        header = QFrame()
        header.setObjectName("headerBar")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(16, 10, 16, 10)
        hl.setSpacing(10)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        lbl_title = QLabel(f"{APP_NAME}  v{APP_VERSION}")
        lbl_title.setObjectName("appTitle")
        lbl_sub = QLabel(self.tr_key("app_subtitle"))
        lbl_sub.setObjectName("appSubtitle")
        title_col.addWidget(lbl_title)
        title_col.addWidget(lbl_sub)
        hl.addLayout(title_col)
        hl.addStretch()

        self.env_badge = QLabel(f"{self.de_name} · {self.display_proto}")
        self.env_badge.setObjectName("envBadge")
        self.active_badge = QLabel(f"{self.tr_key('active_prefix')}: —")
        self.active_badge.setObjectName("activeBadge")

        hdr_rand_btn = QPushButton(self.tr_key("btn_random_now"))
        hdr_rand_btn.setObjectName("accentGhostBtn")
        hdr_rand_btn.clicked.connect(self.randomize)

        hl.addWidget(self.env_badge)
        hl.addWidget(self.active_badge)
        hl.addWidget(hdr_rand_btn)
        root_vbox.addWidget(header)

        # Main Tabs
        body_wrap = QWidget()
        body_layout = QVBoxLayout(body_wrap)
        body_layout.setContentsMargins(12, 10, 12, 10)
        self.tabs = QTabWidget()
        self.tabs.currentChanged.connect(lambda _: self._sync_system_toggles())
        body_layout.addWidget(self.tabs)
        root_vbox.addWidget(body_wrap, 1)

        # === TAB 1: LIBRARY ===
        home = QWidget()
        home_layout = QHBoxLayout(home)
        home_layout.setContentsMargins(12, 12, 12, 12)
        home_layout.setSpacing(14)

        left = QVBoxLayout()
        left.setSpacing(8)

        filter_row = QHBoxLayout()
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

        pool_bar = QHBoxLayout()
        pool_hint = QLabel(self.tr_key("pool_hint"))
        pool_hint.setStyleSheet("font-size: 11px; color: #8b9bb4;")
        btn_check_user = QPushButton(self.tr_key("btn_select_all_user"))
        btn_check_user.setStyleSheet("padding: 3px 8px; font-size: 11px;")
        btn_check_user.clicked.connect(self._select_all_user_in_pool)
        btn_uncheck_all = QPushButton(self.tr_key("btn_uncheck_all"))
        btn_uncheck_all.setStyleSheet("padding: 3px 8px; font-size: 11px;")
        btn_uncheck_all.clicked.connect(self._clear_all_in_pool)
        pool_bar.addWidget(pool_hint)
        pool_bar.addStretch()
        pool_bar.addWidget(btn_check_user)
        pool_bar.addWidget(btn_uncheck_all)
        left.addLayout(pool_bar)

        self.list = QListWidget()
        self.list.setIconSize(QSize(22, 22))
        self.list.currentItemChanged.connect(self.show_details)
        self.list.itemChanged.connect(self._on_list_item_checked)
        self.list.itemDoubleClicked.connect(lambda _: self.apply_selected())
        left.addWidget(self.list, 1)

        row1 = QHBoxLayout()
        row1.setSpacing(6)
        btn_refresh = QPushButton(self.tr_key("btn_refresh"))
        btn_refresh.clicked.connect(self.refresh)

        btn_import = QPushButton(self.tr_key("btn_import"))
        import_menu = QMenu(btn_import)
        act_import_archive = QAction(self.tr_key("act_import_archive"), self)
        act_import_archive.triggered.connect(self.import_pack_archive)
        act_import_folder = QAction(self.tr_key("act_import_folder"), self)
        act_import_folder.triggered.connect(self.import_pack_folder)
        import_menu.addAction(act_import_archive)
        import_menu.addAction(act_import_folder)
        btn_import.setMenu(import_menu)

        btn_rename = QPushButton(self.tr_key("btn_rename"))
        btn_rename.clicked.connect(self.rename_pack)

        btn_export = QPushButton(self.tr_key("btn_export"))
        btn_export.clicked.connect(self.export_pack)

        btn_delete = QPushButton(self.tr_key("btn_delete"))
        btn_delete.setObjectName("dangerBtn")
        btn_delete.clicked.connect(self.delete_pack)

        for b in (btn_refresh, btn_import, btn_rename, btn_export, btn_delete):
            row1.addWidget(b)
        left.addLayout(row1)

        # Right pane
        right = QVBoxLayout()
        right.setSpacing(10)

        detail_header = QHBoxLayout()
        self.title = QLabel(self.tr_key("select_pack_title"))
        self.title.setStyleSheet("font-size: 19px; font-weight: 700; color: #f8fafc;")
        self.btn_open_dir = QPushButton(self.tr_key("btn_open_dir"))
        self.btn_open_dir.setStyleSheet("padding: 4px 10px; font-size: 12px;")
        self.btn_open_dir.clicked.connect(self.open_selected_folder)
        detail_header.addWidget(self.title, 1)
        detail_header.addWidget(self.btn_open_dir)
        right.addLayout(detail_header)

        self.info = QLabel(self.tr_key("scan_hint"))
        self.info.setWordWrap(True)
        self.info.setStyleSheet("color: #94a3b8; line-height: 1.35;")
        right.addWidget(self.info)

        self.preview = CursorPreviewWidget(
            self.i18n, inherit_enabled=bool(self.settings.get("preview_inherit_parent", True))
        )
        self.preview.inherit_toggle.toggled.connect(self._on_preview_inherit_saved)
        right.addWidget(self.preview)

        sizebox = QGroupBox(self.tr_key("size_group"))
        size_vbox = QVBoxLayout(sizebox)
        size_vbox.setSpacing(6)
        sz = QHBoxLayout()
        self.size = QSlider(Qt.Orientation.Horizontal)
        self.size.setRange(16, 64)
        self.size.setTickInterval(8)
        self.size.setValue(int(self.settings.get("size", 24)))
        self.size_label = QLabel(f"{self.size.value()} px")
        self.size_label.setMinimumWidth(46)
        self.size_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.size.valueChanged.connect(self._on_size_changed)
        self.size.sliderReleased.connect(self._on_size_released)

        self.size_preset = QComboBox()
        self.size_preset.addItems(["24 px", "32 px", "48 px", "64 px"])
        self.size_preset.setCurrentText(f"{self.size.value()} px")
        self.size_preset.currentTextChanged.connect(self._on_preset_selected)

        self.btn_apply_size = QPushButton(self.tr_key("btn_apply_size"))
        self.btn_apply_size.setStyleSheet("padding: 4px 10px; font-size: 12px;")
        self.btn_apply_size.clicked.connect(self._apply_current_size_now)

        sz.addWidget(self.size, 3)
        sz.addWidget(self.size_label)
        sz.addWidget(self.size_preset)
        sz.addWidget(self.btn_apply_size)
        size_vbox.addLayout(sz)

        self.instant_size_chk = QCheckBox(self.tr_key("chk_instant_size"))
        self.instant_size_chk.setStyleSheet("font-size: 12px; color: #94a3b8; font-weight: 400;")
        self.instant_size_chk.setChecked(bool(self.settings.get("instant_size_apply", True)))
        self.instant_size_chk.toggled.connect(self._on_instant_size_toggled)
        size_vbox.addWidget(self.instant_size_chk)
        right.addWidget(sizebox)

        action_row = QHBoxLayout()
        self.apply_btn = QPushButton(self.tr_key("btn_apply_selected"))
        self.apply_btn.setObjectName("primaryBtn")
        self.apply_btn.clicked.connect(self.apply_selected)

        self.random_btn = QPushButton(self.tr_key("btn_random_now"))
        self.random_btn.clicked.connect(self.randomize)

        action_row.addWidget(self.apply_btn, 2)
        action_row.addWidget(self.random_btn, 1)
        right.addLayout(action_row)
        right.addStretch()

        home_layout.addLayout(left, 5)
        home_layout.addLayout(right, 5)
        self.tabs.addTab(home, self.tr_key("tab_library"))

        # === TAB 2: AUTOMATION & SYSTEM INTEGRATION TOGGLES ===
        auto_scroll = QScrollArea()
        auto_scroll.setWidgetResizable(True)
        auto_scroll.setFrameShape(QFrame.Shape.NoFrame)
        settings_page = QWidget()
        auto_vbox = QVBoxLayout(settings_page)
        auto_vbox.setContentsMargins(16, 16, 16, 16)
        auto_vbox.setSpacing(14)

        # Group 1: Shuffle Bag & Timer
        g_rand = QGroupBox(self.tr_key("grp_shuffle"))
        f_rand = QFormLayout(g_rand)
        f_rand.setSpacing(10)

        self.random_check = QCheckBox(self.tr_key("chk_random_enabled"))
        self.random_check.setChecked(bool(self.settings.get("random_enabled", False)))

        interval_row = QHBoxLayout()
        self.interval = QSpinBox()
        self.interval.setRange(1, 1440)
        self.interval.setSuffix(self.tr_key("suffix_minutes"))
        self.interval.setValue(max(1, int(self.settings.get("interval_minutes", 30))))
        self.countdown_lbl = QLabel(self.tr_key("status_off"))
        self.countdown_lbl.setStyleSheet("color: #38bdf8; font-weight: 600;")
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
        self.bag_status_lbl = QLabel("Shuffle Bag: —")
        self.bag_status_lbl.setStyleSheet("color: #94a3b8; font-weight: 400;")
        btn_reset_bag = QPushButton(self.tr_key("btn_reset_bag"))
        btn_reset_bag.setStyleSheet("padding: 4px 10px; font-size: 12px;")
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
        g_toggles = QGroupBox(self.tr_key("grp_toggles"))
        f_toggles = QFormLayout(g_toggles)
        f_toggles.setSpacing(10)

        self.autostart_toggle = QCheckBox(self.tr_key("chk_autostart"))
        self.autostart_toggle.toggled.connect(self._on_autostart_toggled)

        self.gnome_shortcut_toggle = QCheckBox(self.tr_key("chk_global_shortcut"))
        self.gnome_shortcut_toggle.toggled.connect(self._on_gnome_shortcut_toggled)

        gnome_sc_row = QHBoxLayout()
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
        cli_hint = QLineEdit(build_cli_command("--random"))
        cli_hint.setReadOnly(True)
        cli_hint.setStyleSheet("color: #94a3b8; font-family: monospace; font-size: 12px;")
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
        g_tray = QGroupBox(self.tr_key("grp_tray"))
        f_tray = QFormLayout(g_tray)
        f_tray.setSpacing(10)

        tray_info = QLabel(f"{self.tr_key('lbl_tray_status')}: {self.tray_status_msg}")
        tray_info.setStyleSheet("color: #4ade80;" if self.tray_supported else "color: #fbbf24;")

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
        save_btn.clicked.connect(self.save_preferences)
        save_row.addStretch()
        save_row.addWidget(save_btn)
        auto_vbox.addLayout(save_row)
        auto_vbox.addStretch()

        auto_scroll.setWidget(settings_page)
        self.tabs.addTab(auto_scroll, self.tr_key("tab_automation"))

        # === TAB 3: ABOUT & DIAGNOSTICS ===
        about = QWidget()
        al = QVBoxLayout(about)
        al.setContentsMargins(18, 18, 18, 18)
        al.setSpacing(12)

        h_about = QLabel(f"{APP_NAME} v{APP_VERSION} · {APP_ID}")
        h_about.setStyleSheet("font-size: 16px; font-weight: 700; color: #38bdf8;")
        al.addWidget(h_about)

        diag_box = QGroupBox("Environment & Sandbox Diagnostics")
        df = QFormLayout(diag_box)
        df.addRow("Desktop / Session:", QLabel(f"{self.de_name} ({self.display_proto})"))
        df.addRow("Flatpak Sandbox:", QLabel("Active (/.flatpak-info)" if IS_FLATPAK else "Host / Native"))
        df.addRow("System Tray:", QLabel(self.tray_status_msg))
        df.addRow("User Theme Dirs:", QLabel(f"{USER_THEMES}, {LOCAL_SHARE_THEMES}"))
        df.addRow("System Theme Dirs:", QLabel(", ".join(str(p) for p in get_system_theme_dirs())))
        df.addRow("Config File:", QLabel(str(CONFIG_FILE)))
        al.addWidget(diag_box)

        for text in (
            "• Applies Xcursor themes natively via gsettings (org.gnome.desktop.interface) for GNOME Shell Wayland/X11, and synchronizes GTK 3/4, ~/.icons/default, and ~/.Xresources.",
            "• Non-repeating Shuffle Bag rotation cycles cleanly through every checked cursor pack before repeating.",
            "• Supports CLI flags --random, --apply <id>, --size <px>, --status, and --background with single-instance IPC.",
        ):
            lbl = QLabel(text)
            lbl.setWordWrap(True)
            lbl.setStyleSheet("color: #cbd5e1;")
            al.addWidget(lbl)
        al.addStretch()
        self.tabs.addTab(about, self.tr_key("tab_about"))

        self.status_active_lbl = QLabel()
        self.statusBar().addPermanentWidget(self.status_active_lbl)
        self._update_status_indicator()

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
        p.setBrush(QColor("#38bdf8"))
        p.setPen(QColor("#0f172a"))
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

    # --- Theme Library & Pool Checkboxes ---
    def refresh(self) -> None:
        self.themes = scan_themes()
        if not self.settings.get("random_included_initialized", False):
            user_ids = [t["id"] for t in self.themes if t["user"]]
            self.settings["random_included"] = user_ids if user_ids else [t["id"] for t in self.themes]
            self.settings["random_included_initialized"] = True
            self.save_settings()

        included_set = set(self.settings.get("random_included", []))
        active_label = self.tr_key("tag_active")

        self._populating_list = True
        self.list.clear()
        for t in self.themes:
            tag = "USER" if t["user"] else "SYS"
            active_tag = f"  • {active_label}" if t["id"] == self.current_id else ""
            item = QListWidgetItem(f"{t['name']}  ({t['id']})  [{tag}]{active_tag}")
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
            match_text = q in item.text().lower()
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
            return
        self.title.setText(t["name"])
        kind = self.tr_key("kind_user") if t["user"] else self.tr_key("kind_system")
        comment_block = f"\n{self.tr_key('detail_desc')}: {t['comment']}" if t["comment"] else ""
        line1 = self.tr_key(
            "detail_line1",
            id=t["id"],
            count=t["count"],
            inherits=t["inherits"] or self.tr_key("none"),
        )
        line2 = self.tr_key("detail_line2", kind=kind, path=t["path"])
        self.info.setText(f"{line1}\n{line2}{comment_block}")
        self.preview.load_theme(Path(t["path"]), self.size.value())

    def open_selected_folder(self) -> None:
        t = self.selected()
        if not t:
            return
        url = QUrl.fromLocalFile(t["path"])
        if not QDesktopServices.openUrl(url) and shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", t["path"]])

    def _update_list_active_labels(self) -> None:
        active_label = self.tr_key("tag_active")
        self._populating_list = True
        for i in range(self.list.count()):
            it = self.list.item(i)
            tid = it.data(Qt.ItemDataRole.UserRole)
            t = next((x for x in self.themes if x["id"] == tid), None)
            if not t:
                continue
            tag = "USER" if t["user"] else "SYS"
            active_tag = f"  • {active_label}" if tid == self.current_id else ""
            it.setText(f"{t['name']}  ({t['id']})  [{tag}]{active_tag}")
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
        except OSError as e:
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
