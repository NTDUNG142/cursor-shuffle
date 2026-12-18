"""PySide6 UI for Cursor Shuffle — main window, toasts, progress, async previews."""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any, Callable, Optional

from PySide6.QtCore import (
    QAbstractListModel,
    QCoreApplication,
    QEvent,
    QModelIndex,
    QObject,
    QPoint,
    QRect,
    QSize,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QDesktopServices,
    QFont,
    QIcon,
    QImage,
    QKeySequence,
    QPainter,
    QPixmap,
    QStandardItem,
    QStandardItemModel,
)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QProgressDialog,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QSplitter,
    QStyle,
    QStyledItemDelegate,
    QSystemTrayIcon,
    QTabWidget,
    QTextEdit,
    QToolButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from PySide6.QtWidgets import QInputDialog

from . import APP_ID, APP_NAME, APP_VERSION
from .platform_factory import get_backend
from .randomizer import (
    CANONICAL_ROLES,
    LEGACY_MODE_TO_TRIGGERS,
    TRIGGER_IDS,
    AUTO_TRIGGER_IDS,
    default_settings,
    detect_conflicts,
    get_auto_cooldown,
    get_shuffle_pool,
    idle_seconds,
    idle_supported,
    load_settings_file,
    migrate_legacy_config,
    plan_shuffle,
    record_shuffle_outcome,
    sanitize_pinned_roles,
    sanitize_triggers,
    save_settings_file,
)
from .xcursor import (
    extract_preview_frames,
    load_theme_info,
    resolve_theme_inheritance_chain,
    scan_themes,
)
from .windows_cursor import (
    WindowsImportCancelled,
    WindowsImportResult,
    build_windows_theme,
    find_win2xcur,
    map_windows_filename,
    parse_install_inf,
    win2xcur_search_paths,
)
from .backup import create_backup_zip, restore_from_backup
from .i18n import Translator, get_translator, set_translator, tr


# ---------------------------------------------------------------------------
# Stylesheet
# ---------------------------------------------------------------------------

CURSOR_SHUFFLE_STYLESHEET = """
/* Base */
QWidget { font-size: 13px; }
QMainWindow { background: #fafafa; }

/* Tabs */
QTabWidget::pane { border: 1px solid #ddd; background: white; border-radius: 4px; }
QTabBar::tab {
    padding: 8px 16px;
    margin-right: 2px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    background: #f0f0f0;
}
QTabBar::tab:selected { background: white; border-bottom: 2px solid #3584e4; }
QTabBar::tab:hover { background: #e8e8e8; }

/* Buttons */
QPushButton {
    padding: 6px 12px;
    border-radius: 4px;
    background: #3584e4;
    color: white;
    border: none;
}
QPushButton:hover { background: #2a6fd4; }
QPushButton:pressed { background: #1d5bbd; }
QPushButton:disabled { background: #ccc; color: #888; }
QPushButton#secondary { background: #6c757d; }
QPushButton#secondary:hover { background: #5a6268; }
QPushButton#danger { background: #dc3545; }
QPushButton#danger:hover { background: #c82333; }

/* List / Tree */
QListWidget, QTreeView {
    border: 1px solid #ddd;
    border-radius: 4px;
    background: white;
    outline: none;
}
QListWidget::item { padding: 6px; }
QListWidget::item:selected { background: #e3f2fd; color: #1565c0; }
QListWidget::item:hover { background: #f5f5f5; }

/* ComboBox */
QComboBox {
    padding: 4px 8px;
    border: 1px solid #ccc;
    border-radius: 4px;
    background: white;
}
QComboBox::drop-down { border: none; }

/* SpinBox / Slider */
QSpinBox { padding: 4px; border: 1px solid #ccc; border-radius: 4px; }
QSlider::groove:horizontal { height: 6px; background: #ddd; border-radius: 3px; }
QSlider::handle:horizontal { width: 18px; height: 18px; border-radius: 9px; background: #3584e4; margin: -6px 0; }

/* ProgressBar */
QProgressBar {
    border: 1px solid #ddd;
    border-radius: 4px;
    text-align: center;
    background: #f0f0f0;
}
QProgressBar::chunk { background: #3584e4; border-radius: 3px; }

/* GroupBox */
QGroupBox { font-weight: bold; border: 1px solid #ddd; border-radius: 4px; margin-top: 12px; padding-top: 12px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }

/* ScrollArea */
QScrollArea { border: none; background: transparent; }

/* Tooltip */
QToolTip { background: #333; color: white; border: none; padding: 6px; border-radius: 4px; }

/* Toast / Banner */
#ToastLabel { background: #333; color: white; padding: 12px 20px; border-radius: 6px; font-size: 13px; }
#ToastLabel.success { background: #28a745; }
#ToastLabel.error { background: #dc3545; }
#ToastLabel.warning { background: #ffc107; color: #333; }
"""


# ---------------------------------------------------------------------------
# Toast / Banner System
# ---------------------------------------------------------------------------

class ToastManager(QObject):
    """Manages transient toast notifications."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._parent = parent
        self._toasts: list[QLabel] = []

    def show_toast(self, message: str, level: str = "info", duration: int = 3000) -> None:
        toast = QLabel(message, self._parent)
        toast.setObjectName("ToastLabel")
        toast.setProperty("class", level)
        toast.setStyleSheet("""
            QLabel#ToastLabel { background: #333; color: white; padding: 12px 20px; border-radius: 6px; }
            QLabel#ToastLabel[class="success"] { background: #28a745; }
            QLabel#ToastLabel[class="error"] { background: #dc3545; }
            QLabel#ToastLabel[class="warning"] { background: #ffc107; color: #333; }
        """)
        toast.setWindowFlags(
            Qt.WindowType.ToolTip
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        toast.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        toast.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        # Position at bottom-right
        parent_rect = self._parent.rect()
        global_pos = self._parent.mapToGlobal(parent_rect.bottomRight())
        toast.adjustSize()
        toast.move(global_pos.x() - toast.width() - 20, global_pos.y() - toast.height() - 20)

        toast.show()
        self._toasts.append(toast)

        QTimer.singleShot(duration, lambda: self._remove_toast(toast))

    def _remove_toast(self, toast: QLabel) -> None:
        if toast in self._toasts:
            self._toasts.remove(toast)
        toast.deleteLater()


# ---------------------------------------------------------------------------
# Theme Library Model
# ---------------------------------------------------------------------------

class ThemeListModel(QAbstractListModel):
    """Model for theme library list with checkboxes."""

    CheckedRole = Qt.ItemDataRole.UserRole + 1
    ThemeIdRole = Qt.ItemDataRole.UserRole + 2
    ThemeDataRole = Qt.ItemDataRole.UserRole + 3

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._themes: list[dict] = []
        self._checked: set[str] = set()
        self._filter = "all"  # all, user, system, pool

    def set_themes(self, themes: list[dict], checked_ids: set[str]) -> None:
        self.beginResetModel()
        self._themes = themes
        self._checked = checked_ids
        self.endResetModel()

    def set_filter(self, filter_name: str) -> None:
        self._filter = filter_name
        self.layoutChanged.emit()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(self._filtered_themes())

    def _filtered_themes(self) -> list[dict]:
        if self._filter == "all":
            return self._themes
        elif self._filter == "user":
            return [t for t in self._themes if t.get("user", False)]
        elif self._filter == "system":
            return [t for t in self._themes if not t.get("user", False)]
        elif self._filter == "pool":
            return [t for t in self._themes if t["id"] in self._checked]
        return self._themes

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        themes = self._filtered_themes()
        if index.row() >= len(themes):
            return None
        theme = themes[index.row()]

        if role == Qt.ItemDataRole.DisplayRole:
            return theme["name"]
        elif role == Qt.ItemDataRole.ToolTipRole:
            return f"{theme['id']}\n{theme.get('comment', '')}"
        elif role == self.CheckedRole:
            return Qt.CheckState.Checked if theme["id"] in self._checked else Qt.CheckState.Unchecked
        elif role == self.ThemeIdRole:
            return theme["id"]
        elif role == self.ThemeDataRole:
            return theme
        return None

    def setData(self, index: QModelIndex, value: Any, role: int = Qt.ItemDataRole.EditRole) -> bool:
        if not index.isValid() or role != self.CheckedRole:
            return False
        themes = self._filtered_themes()
        if index.row() >= len(themes):
            return False
        theme_id = themes[index.row()]["id"]
        if value == Qt.CheckState.Checked:
            self._checked.add(theme_id)
        else:
            self._checked.discard(theme_id)
        self.dataChanged.emit(index, index, [self.CheckedRole])
        return True

    def flags(self, index: QModelIndex) -> Qt.ItemFlag:
        return super().flags(index) | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled

    def checked_ids(self) -> set[str]:
        return self._checked.copy()

    def theme_at(self, index: QModelIndex) -> dict | None:
        themes = self._filtered_themes()
        if 0 <= index.row() < len(themes):
            return themes[index.row()]
        return None


# ---------------------------------------------------------------------------
# Preview Tile Widget
# ---------------------------------------------------------------------------

class CursorPreviewTile(QFrame):
    """Single cursor preview tile with hover-to-try."""

    clicked = Signal(str)  # role

    def __init__(self, role: str, theme_dir: Path, size: int = 32, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.role = role
        self.theme_dir = theme_dir
        self.preview_size = size
        self._pixmap: QPixmap | None = None
        self._hotspot = QPoint(0, 0)
        self._frames: list = []
        self._frame_index = 0
        self._animation_timer = QTimer(self)
        self._animation_timer.timeout.connect(self._next_frame)

        self.setFixedSize(120, 120)
        self.setFrameShape(QFrame.Shape.Box)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(role)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        self._image_label = QLabel()
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setFixedSize(64, 64)
        layout.addWidget(self._image_label, alignment=Qt.AlignmentFlag.AlignHCenter)

        self._role_label = QLabel(role)
        self._role_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._role_label.setWordWrap(True)
        self._role_label.setStyleSheet("font-size: 11px; color: #666;")
        layout.addWidget(self._role_label)

        self._load_preview()

    def _load_preview(self) -> None:
        frames = extract_preview_frames(self.theme_dir, self.role, self.preview_size)
        if frames:
            self._frames = frames
            self._update_frame(0)
            if len(frames) > 1:
                self._animation_timer.start(frames[0][3] or 100)

    def _update_frame(self, index: int) -> None:
        if not self._frames:
            return
        index = min(index, len(self._frames) - 1)
        png_data, xhot, yhot, delay = self._frames[index]
        self._hotspot = QPoint(xhot, yhot)
        img = QImage.fromData(png_data)
        if not img.isNull():
            self._pixmap = QPixmap.fromImage(img)
            scaled = self._pixmap.scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self._image_label.setPixmap(scaled)
        self._frame_index = index
        if len(self._frames) > 1:
            self._animation_timer.setInterval(self._frames[index][3] or 100)

    def _next_frame(self) -> None:
        if len(self._frames) > 1:
            self._update_frame((self._frame_index + 1) % len(self._frames))

    def enterEvent(self, event: QEvent) -> None:
        """On hover, apply this cursor to the tile."""
        if self._pixmap and not self._pixmap.isNull():
            cursor = QCursor(self._pixmap, self._hotspot.x(), self._hotspot.y())
            self.setCursor(cursor)
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        super().leaveEvent(event)

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.role)
        super().mousePressEvent(event)


BLZ_DOWNLOAD_LINKS: tuple[tuple[str, str], ...] = (
    ("blz_link_x", "https://x.com/BLZ_pixel"),
    ("blz_link_pixiv", "https://www.pixiv.net/users/5180178"),
    ("blz_link_kofi", "https://ko-fi.com/blz_404"),
    ("blz_link_kofi_shop", "https://ko-fi.com/blz_404/shop"),
    ("blz_link_vsthemes", "https://vsthemes.org/en/cursors/anime/72070-vivian-zzz.html"),
)
BLZ_OFFICIAL_LINK_KEYS = frozenset({"blz_link_x", "blz_link_pixiv"})


class BlzGuideDialog(QDialog):
    """Guide users to BLZ cursor packs and explain how to import them."""

    def __init__(self, parent: QWidget | None = None, i18n: Translator | None = None) -> None:
        super().__init__(parent)
        self.i18n = i18n
        self.setWindowTitle(self._tr("blz_guide_title"))
        self.setModal(False)
        self.resize(560, 0)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        intro = QLabel(self._tr("blz_guide_intro"))
        intro.setWordWrap(True)
        layout.addWidget(intro)

        def add_section(key: str) -> None:
            label = QLabel(self._tr(key))
            label.setStyleSheet("font-weight: 600;")
            layout.addWidget(label)

        def add_link(name_key: str, url: str, highlight: bool = False) -> None:
            row = QHBoxLayout()
            text_column = QVBoxLayout()
            name_label = QLabel(self._tr(name_key))
            name_label.setStyleSheet("font-weight: 600;")
            description_label = QLabel(self._tr(f"{name_key}_desc"))
            description_label.setObjectName("mutedText")
            description_label.setWordWrap(True)
            text_column.addWidget(name_label)
            text_column.addWidget(description_label)
            row.addLayout(text_column, 1)

            open_button = QPushButton(self._tr("blz_guide_open"))
            if highlight:
                open_button.setStyleSheet(
                    "padding: 5px 12px; font-size: 12px; font-weight: 700; "
                    "background: #e11d48; color: #ffffff; border-radius: 6px;"
                )
            else:
                open_button.setStyleSheet("padding: 5px 12px; font-size: 12px;")
            open_button.clicked.connect(
                lambda _checked=False, target=url: QDesktopServices.openUrl(QUrl(target))
            )
            row.addWidget(open_button)
            layout.addLayout(row)

        add_section("blz_section_official")
        for name_key, url in BLZ_DOWNLOAD_LINKS:
            if name_key in BLZ_OFFICIAL_LINK_KEYS:
                add_link(name_key, url)

        add_section("blz_section_third_party")
        for name_key, url in BLZ_DOWNLOAD_LINKS:
            if name_key not in BLZ_OFFICIAL_LINK_KEYS:
                add_link(name_key, url, highlight=(name_key == "blz_link_kofi_shop"))

        howto = QLabel(self._tr("blz_howto"))
        howto.setWordWrap(True)
        layout.addWidget(howto)

        close_button = QPushButton(self._tr("blz_guide_close"))
        close_button.setObjectName("accentBtn")
        close_button.clicked.connect(self.accept)
        button_row = QHBoxLayout()
        button_row.addStretch()
        button_row.addWidget(close_button)
        layout.addLayout(button_row)

    def _tr(self, key: str) -> str:
        return self.i18n.tr(key) if self.i18n is not None else key


# ---------------------------------------------------------------------------
# Main Window
# ---------------------------------------------------------------------------

def _load_app_icon() -> QIcon:
    """Load the bundled application icon (.ico/.svg) with theme fallback."""
    bases: list[Path] = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        bases.append(Path(sys._MEIPASS))
    bases.append(Path(__file__).resolve().parent.parent)

    for base in bases:
        icon_dir = base / "data" / "icons" / "hicolor" / "scalable" / "apps"
        for ext in ("ico", "svg", "png"):
            candidate = icon_dir / f"{APP_ID}.{ext}"
            if candidate.is_file():
                icon = QIcon(str(candidate))
                if not icon.isNull():
                    return icon

    theme_icon = QIcon.fromTheme(APP_ID)
    if not theme_icon.isNull():
        return theme_icon
    return QIcon(":/icon.png")


class MainWindow(QMainWindow):
    def __init__(self, start_hidden: bool = False) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(_load_app_icon())
        self.setMinimumSize(1000, 700)

        self._backend = get_backend()
        self._settings = load_settings_file()
        self._translator = Translator(self._settings.get("language", "auto"))
        set_translator(self._translator)

        self._themes: list[dict] = []
        self._model = ThemeListModel(self)
        self._toast_manager = ToastManager(self)
        self._ipc_server: QLocalServer | None = None
        self._shuffle_timer: QTimer | None = None
        self._idle_timer: QTimer | None = None
        self._click_counter = 0
        self._blz_guide_dialog: BlzGuideDialog | None = None

        self._init_ipc()
        self._init_ui()
        self._load_themes()
        self._apply_settings_to_ui()
        self._start_background_tasks()
        QTimer.singleShot(600, self._maybe_show_blz_guide_first_run)

        if start_hidden:
            self.hide()

    # -----------------------------------------------------------------------
    # IPC (Single Instance)
    # -----------------------------------------------------------------------

    def _init_ipc(self) -> None:
        self._ipc_server = QLocalServer(self)
        self._ipc_server.newConnection.connect(self._handle_ipc_connection)
        if not self._ipc_server.listen(self._backend.IPC_SERVER_NAME):
            # Server already exists - another instance is running
            pass

    def _handle_ipc_connection(self) -> None:
        socket = self._ipc_server.nextPendingConnection()
        if socket:
            socket.readyRead.connect(lambda: self._process_ipc_command(socket))

    def _process_ipc_command(self, socket: QLocalSocket) -> None:
        data = socket.readAll().data().decode("utf-8", errors="replace").strip()
        response = "OK"

        if data == "SHOW":
            self.showNormal()
            self.raise_()
            self.activateWindow()
        elif data == "STATUS":
            response = self._format_status()
        elif data.startswith("APPLY:"):
            theme_id = data.split(":", 1)[1]
            self._apply_theme_by_id(theme_id)
        elif data.startswith("SIZE:"):
            size = int(data.split(":", 1)[1])
            self._set_size(size)
        elif data == "RANDOM":
            self._shuffle_now(force=False)
        elif data == "RANDOM_FORCE":
            self._shuffle_now(force=True)
        elif data.startswith("SETTRIGGERS:"):
            triggers = data.split(":", 1)[1].split(",")
            self._set_triggers(triggers)
        elif data.startswith("SETMODE:"):
            mode = data.split(":", 1)[1]
            self._set_legacy_mode(mode)

        socket.write(response.encode("utf-8"))
        socket.flush()
        socket.disconnectFromServer()

    def _format_status(self) -> str:
        import json
        pool = get_shuffle_pool(self._themes, self._settings)
        out = {
            "app": APP_NAME,
            "version": APP_VERSION,
            "active_theme": self._settings.get("active_theme", ""),
            "size": int(self._settings.get("size", 24)),
            "shuffle_bag_remaining": len(self._settings.get("shuffle_bag", [])),
            "random_enabled": bool(self._settings.get("random_enabled", False)),
            "triggers": sanitize_triggers(self._settings.get("shuffle_triggers")),
            "pinned_roles": sanitize_pinned_roles(self._settings.get("pinned_roles")),
            "click_counter": int(self._settings.get("shuffle_click_counter", 0) or 0),
            "clicks_per_shuffle": int(self._settings.get("clicks_per_shuffle", 5) or 5),
        }
        return json.dumps(out, ensure_ascii=False)

    # -----------------------------------------------------------------------
    # UI Setup
    # -----------------------------------------------------------------------

    def _init_ui(self) -> None:
        # Central widget with tabs
        self._tabs = QTabWidget()
        self.setCentralWidget(self._tabs)

        # Tab 1: Library
        self._library_widget = self._create_library_tab()
        self._tabs.addTab(self._library_widget, tr("theme_library"))

        # Tab 2: Automation
        self._automation_widget = self._create_automation_tab()
        self._tabs.addTab(self._automation_widget, tr("automation"))

        # Tab 3: Preview
        self._preview_widget = self._create_preview_tab()
        self._tabs.addTab(self._preview_widget, tr("preview"))

        # System Tray
        self._init_tray()

        # Menu bar
        self._init_menu()

    def _create_library_tab(self) -> QWidget:
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # Left: Theme list with filters
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)

        # Filter buttons
        filter_bar = QHBoxLayout()
        self._filter_all_btn = QPushButton(tr("all_themes"))
        self._filter_all_btn.setCheckable(True)
        self._filter_all_btn.setChecked(True)
        self._filter_user_btn = QPushButton(tr("user_themes"))
        self._filter_user_btn.setCheckable(True)
        self._filter_system_btn = QPushButton(tr("system_themes"))
        self._filter_system_btn.setCheckable(True)
        self._filter_pool_btn = QPushButton(tr("shuffle_pool"))
        self._filter_pool_btn.setCheckable(True)

        for btn in [self._filter_all_btn, self._filter_user_btn, self._filter_system_btn, self._filter_pool_btn]:
            btn.clicked.connect(lambda checked, b=btn: self._on_filter_clicked(b))
            filter_bar.addWidget(btn)
        filter_bar.addStretch()

        # Random menu
        self._random_menu_btn = QToolButton()
        self._random_menu_btn.setText(tr("shuffle_pool") + " ▾")
        self._random_menu_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        # Menu will be created in _update_random_menu
        filter_bar.addWidget(self._random_menu_btn)

        left_layout.addLayout(filter_bar)

        # Theme list
        self._theme_list = QListView()
        self._theme_list.setModel(self._model)
        self._theme_list.setSelectionMode(QListView.SelectionMode.SingleSelection)
        self._theme_list.setItemDelegate(ThemeItemDelegate(self._theme_list))
        self._theme_list.clicked.connect(self._on_theme_selected)
        left_layout.addWidget(self._theme_list)

        # Action buttons
        btn_layout = QHBoxLayout()
        self._apply_btn = QPushButton(tr("apply_theme"))
        self._apply_btn.clicked.connect(self._apply_selected_theme)
        self._shuffle_btn = QPushButton(tr("shuffle_now"))
        self._shuffle_btn.clicked.connect(lambda: self._shuffle_now(force=False))
        self._refresh_btn = QPushButton(tr("refresh"))
        self._refresh_btn.clicked.connect(self._load_themes)
        self._import_btn = QToolButton()
        self._import_btn.setText(tr("import_menu") + " ▾")
        self._import_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._init_import_menu()

        btn_layout.addWidget(self._apply_btn)
        btn_layout.addWidget(self._shuffle_btn)
        btn_layout.addWidget(self._refresh_btn)
        btn_layout.addStretch()
        btn_layout.addWidget(self._import_btn)
        left_layout.addLayout(btn_layout)

        layout.addWidget(left, 1)

        # Right: Preview pane
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)

        # Size control
        size_bar = QHBoxLayout()
        size_bar.addWidget(QLabel(tr("size_label")))
        self._size_slider = QSlider(Qt.Orientation.Horizontal)
        self._size_slider.setRange(16, 64)
        self._size_slider.setSingleStep(4)
        self._size_slider.setPageStep(8)
        self._size_slider.setFixedWidth(200)
        self._size_slider.valueChanged.connect(self._on_size_changed)
        size_bar.addWidget(self._size_slider)
        self._size_label = QLabel("24")
        self._size_label.setFixedWidth(30)
        size_bar.addWidget(self._size_label)
        self._instant_apply_cb = QCheckBox(tr("instant_apply"))
        size_bar.addWidget(self._instant_apply_cb)
        size_bar.addStretch()
        right_layout.addLayout(size_bar)

        # Preview grid
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._preview_grid = QWidget()
        self._preview_grid_layout = QGridLayout(self._preview_grid)
        self._preview_grid_layout.setSpacing(8)
        scroll.setWidget(self._preview_grid)
        right_layout.addWidget(scroll)

        layout.addWidget(right, 1)

        return widget

    def _create_automation_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setSpacing(16)

        # Trigger groups
        triggers = [
            ("timer", tr("timer_trigger"), [
                ("interval_minutes", tr("interval_minutes"), QSpinBox, {"min": 1, "max": 1440, "suffix": " min"}),
                ("reset_timer_on_manual", tr("reset_on_manual"), QCheckBox, {}),
            ]),
            ("clicks", tr("clicks_trigger"), [
                ("clicks_per_shuffle", tr("presses_per_shuffle"), QSpinBox, {"min": 1, "max": 100}),
            ]),
            ("startup", tr("startup_trigger"), [
                ("startup_delay_seconds", tr("startup_delay"), QSpinBox, {"min": 0, "max": 60, "suffix": " s"}),
            ]),
            ("schedule", tr("schedule_trigger"), [
                ("schedule_times", tr("schedule_times"), QLineEdit, {"placeholder": "08:00,12:00,18:00"}),
            ]),
            ("per_role", tr("per_role_trigger"), [
                ("per_role_random_percent", tr("per_role_percent"), QSpinBox, {"min": 10, "max": 100, "suffix": "%"}),
                ("per_role_avoid_last", tr("per_role_avoid_last"), QCheckBox, {}),
            ]),
            ("idle", tr("idle_trigger"), [
                ("idle_minutes", tr("idle_minutes"), QSpinBox, {"min": 1, "max": 480, "suffix": " min"}),
            ]),
        ]

        self._trigger_widgets: dict[str, dict] = {}
        for trigger_id, label, fields in triggers:
            group = QGroupBox(label)
            group.setCheckable(True)
            group.setChecked(trigger_id in self._settings.get("shuffle_triggers", []))
            group.toggled.connect(lambda checked, tid=trigger_id: self._on_trigger_toggled(tid, checked))
            form = QFormLayout(group)
            widgets = {}
            for field_name, field_label, widget_class, kwargs in fields:
                if widget_class == QSpinBox:
                    w = QSpinBox()
                    w.setRange(kwargs.get("min", 0), kwargs.get("max", 100))
                    if "suffix" in kwargs:
                        w.setSuffix(kwargs["suffix"])
                elif widget_class == QCheckBox:
                    w = QCheckBox()
                elif widget_class == QLineEdit:
                    w = QLineEdit()
                    w.setPlaceholderText(kwargs.get("placeholder", ""))
                else:
                    w = QWidget()
                w.setProperty("setting_key", field_name)
                if hasattr(w, "valueChanged"):
                    w.valueChanged.connect(lambda v, k=field_name: self._on_setting_changed(k, v))
                elif hasattr(w, "stateChanged"):
                    w.stateChanged.connect(lambda v, k=field_name: self._on_setting_changed(k, v == Qt.CheckState.Checked.value))
                elif hasattr(w, "textChanged"):
                    w.textChanged.connect(lambda v, k=field_name: self._on_setting_changed(k, v))
                form.addRow(field_label, w)
                widgets[field_name] = w
            self._trigger_widgets[trigger_id] = {"group": group, "widgets": widgets}
            content_layout.addWidget(group)

        # Conflicts
        self._conflicts_label = QLabel()
        self._conflicts_label.setWordWrap(True)
        self._conflicts_label.setStyleSheet("color: #856404; background: #fff3cd; padding: 8px; border-radius: 4px;")
        self._conflicts_label.hide()
        content_layout.addWidget(self._conflicts_label)

        # Pinned roles
        pin_group = QGroupBox(tr("pinned_roles"))
        pin_form = QFormLayout(pin_group)
        self._pin_combos: dict[str, QComboBox] = {}
        for role in CANONICAL_ROLES:
            combo = QComboBox()
            combo.addItem(tr("not_pinned"), "")
            combo.setProperty("role", role)
            combo.currentIndexChanged.connect(lambda idx, r=role: self._on_pin_changed(r, idx))
            pin_form.addRow(tr(f"role_{role}"), combo)
            self._pin_combos[role] = combo
        content_layout.addWidget(pin_group)

        # GNOME/Windows integration
        integration_group = QGroupBox(tr("gnome_integration"))
        integration_form = QFormLayout(integration_group)

        # Global shortcut
        shortcut_layout = QHBoxLayout()
        self._shortcut_edit = QLineEdit()
        self._shortcut_edit.setReadOnly(True)
        self._shortcut_edit.setPlaceholderText(tr("shortcut_label"))
        self._set_shortcut_btn = QPushButton(tr("set_shortcut"))
        self._set_shortcut_btn.clicked.connect(self._capture_shortcut)
        self._remove_shortcut_btn = QPushButton(tr("remove_shortcut"))
        self._remove_shortcut_btn.clicked.connect(self._remove_shortcut)
        shortcut_layout.addWidget(self._shortcut_edit)
        shortcut_layout.addWidget(self._set_shortcut_btn)
        shortcut_layout.addWidget(self._remove_shortcut_btn)
        integration_form.addRow(tr("global_shortcut"), shortcut_layout)

        # Autostart
        self._autostart_cb = QCheckBox(tr("enable_autostart"))
        self._autostart_cb.setChecked(self._backend.is_autostart_enabled())
        self._autostart_cb.toggled.connect(self._on_autostart_toggled)
        integration_form.addRow(tr("autostart"), self._autostart_cb)

        # Tray
        self._tray_cb = QCheckBox(tr("minimize_to_tray"))
        self._tray_cb.setChecked(self._settings.get("close_behavior") == "tray")
        self._tray_cb.toggled.connect(self._on_tray_toggled)
        integration_form.addRow(tr("tray"), self._tray_cb)

        content_layout.addWidget(integration_group)

        content_layout.addStretch()
        scroll.setWidget(content)
        layout.addWidget(scroll)

        self._update_conflicts()
        self._update_pin_combos()
        return widget

    def _create_preview_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(8, 8, 8, 8)

        # Role mapping controls
        map_group = QGroupBox("Cursor Role Mapping")
        map_form = QFormLayout(map_group)

        self._target_role_combo = QComboBox()
        self._source_role_combo = QComboBox()
        for role in CANONICAL_ROLES:
            self._target_role_combo.addItem(role, role)
            self._source_role_combo.addItem(role, role)

        self._target_role_combo.currentIndexChanged.connect(self._on_mapping_changed)
        self._source_role_combo.currentIndexChanged.connect(self._on_mapping_changed)

        map_form.addRow("Cursor Role (Target)", self._target_role_combo)
        map_form.addRow("Use Image From (Source)", self._source_role_combo)

        self._default_role_btn = QPushButton(tr("default_btn"))
        self._default_role_btn.clicked.connect(self._reset_single_mapping)
        map_form.addRow("", self._default_role_btn)

        self._restore_all_btn = QPushButton(tr("restore_originals"))
        self._restore_all_btn.clicked.connect(self._restore_all_mappings)
        map_form.addRow("", self._restore_all_btn)

        layout.addWidget(map_group)

        # Preview tiles for current theme
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._preview_detail_grid = QWidget()
        self._preview_detail_layout = QGridLayout(self._preview_detail_grid)
        scroll.setWidget(self._preview_detail_grid)
        layout.addWidget(scroll)

        return widget

    def _init_import_menu(self) -> None:
        menu = QMenu(self)
        menu.addAction(tr("import_xcursor"), lambda: self._import_xcursor_theme())
        menu.addAction(tr("import_windows"), lambda: self._import_windows_cursor())
        menu.addAction(tr("import_windows_folder"), lambda: self._import_windows_cursor_folder())
        menu.addSeparator()
        menu.addAction(tr("import_blz_guide"), lambda: self._show_blz_guide())
        menu.addSeparator()
        menu.addAction(tr("create_backup"), lambda: self._create_backup())
        menu.addAction(tr("restore_backup"), lambda: self._restore_backup())
        self._import_btn.setMenu(menu)

    def _init_random_menu(self) -> None:
        menu = QMenu(self)
        menu.addAction("Select All User Themes", lambda: self._select_all_user_themes())
        menu.addAction("Select All Themes", lambda: self._select_all_themes())
        menu.addAction("Clear Pool", lambda: self._clear_pool())
        self._random_menu_btn.setMenu(menu)

    def _init_menu(self) -> None:
        menubar = self.menuBar()
        # File menu
        file_menu = menubar.addMenu("&File")
        file_menu.addAction(tr("import_xcursor"), self._import_xcursor_theme)
        file_menu.addAction(tr("import_windows"), self._import_windows_cursor)
        file_menu.addSeparator()
        file_menu.addAction(tr("create_backup"), self._create_backup)
        file_menu.addAction(tr("restore_backup"), self._restore_backup)
        file_menu.addSeparator()
        file_menu.addAction("&Quit", self.close)

        # Help menu
        help_menu = menubar.addMenu("&Help")
        help_menu.addAction(tr("import_blz_guide"), self._show_blz_guide)
        help_menu.addAction("About", self._show_about)

    def _init_tray(self) -> None:
        self.tray = QSystemTrayIcon(self)
        self.tray.setIcon(_load_app_icon())
        self.tray.setToolTip(APP_NAME)

        tray_menu = QMenu()
        tray_menu.addAction(tr("shuffle_now"), lambda: self._shuffle_now(force=False))
        tray_menu.addSeparator()
        tray_menu.addAction(tr("apply_theme"), self._show_and_apply)
        tray_menu.addSeparator()
        tray_menu.addAction(tr("import_blz_guide"), self._show_blz_guide)
        tray_menu.addSeparator()
        tray_menu.addAction("&Quit", QCoreApplication.instance().quit)
        self.tray.setContextMenu(tray_menu)

        tray_available, _ = self._backend.detect_tray_support()
        self.tray_supported = tray_available
        if tray_available:
            self.tray.show()

    # -----------------------------------------------------------------------
    # Theme Loading & Selection
    # -----------------------------------------------------------------------

    def _load_themes(self) -> None:
        self._themes = scan_themes(include_custom=True)
        checked = set(self._settings.get("random_included", []))
        self._model.set_themes(self._themes, checked)
        self._update_random_menu()
        self._update_pin_combos()

    def _update_random_menu(self) -> None:
        if self._random_menu_btn.menu() is None:
            self._init_random_menu()
        count = len(self._model.checked_ids())
        self._random_menu_btn.setText(f"{tr('shuffle_pool')} ({count}) ▾")

    def _apply_pool_selection(self, checked: set[str]) -> None:
        self._settings["random_included"] = sorted(checked)
        self._settings["shuffle_bag"] = []
        save_settings_file(self._settings)
        self._model.set_themes(self._themes, checked)
        self._update_random_menu()

    def _select_all_user_themes(self) -> None:
        checked = {t["id"] for t in self._themes if t.get("user", False)}
        self._apply_pool_selection(checked)

    def _select_all_themes(self) -> None:
        checked = {t["id"] for t in self._themes}
        self._apply_pool_selection(checked)

    def _clear_pool(self) -> None:
        self._apply_pool_selection(set())

    def _on_filter_clicked(self, btn: QPushButton) -> None:
        for b in [self._filter_all_btn, self._filter_user_btn, self._filter_system_btn, self._filter_pool_btn]:
            b.setChecked(b == btn)
        filter_map = {
            self._filter_all_btn: "all",
            self._filter_user_btn: "user",
            self._filter_system_btn: "system",
            self._filter_pool_btn: "pool",
        }
        self._model.set_filter(filter_map[btn])

    def _on_theme_selected(self, index: QModelIndex) -> None:
        theme = self._model.theme_at(index)
        if theme:
            self._show_theme_preview(theme["path"])

    def _apply_selected_theme(self) -> None:
        indexes = self._theme_list.selectionModel().selectedIndexes()
        if indexes:
            theme = self._model.theme_at(indexes[0])
            if theme:
                self._apply_theme(theme["id"])

    # -----------------------------------------------------------------------
    # Preview
    # -----------------------------------------------------------------------

    def _show_theme_preview(self, theme_path: Path) -> None:
        # Clear existing tiles
        for i in reversed(range(self._preview_grid_layout.count())):
            item = self._preview_grid_layout.itemAt(i)
            if item and item.widget():
                item.widget().deleteLater()

        # Load theme info
        info = load_theme_info(theme_path)
        if not info:
            return

        # Get all cursor roles (including inherited)
        chain = resolve_theme_inheritance_chain(info["id"])
        all_roles = set()
        for t in chain:
            all_roles.update(t.get("cursor_files", []))

        # Create tiles
        row = col = 0
        max_cols = 5
        for role in sorted(all_roles):
            tile = CursorPreviewTile(role, theme_path, size=self._size_slider.value())
            tile.clicked.connect(lambda r: self._on_preview_tile_clicked(r))
            self._preview_grid_layout.addWidget(tile, row, col)
            col += 1
            if col >= max_cols:
                col = 0
                row += 1

    def _on_preview_tile_clicked(self, role: str) -> None:
        # Set in mapping tab
        self._target_role_combo.setCurrentText(role)
        self._tabs.setCurrentWidget(self._preview_widget)

    def _on_mapping_changed(self, _index: int = 0) -> None:
        target = self._target_role_combo.currentData()
        if not target:
            return
        mappings = dict(self._settings.get("cursor_mappings", {}) or {})
        if self.sender() is self._target_role_combo:
            mapped_source = mappings.get(target, target)
            self._source_role_combo.blockSignals(True)
            try:
                idx = self._source_role_combo.findData(mapped_source)
                if idx >= 0:
                    self._source_role_combo.setCurrentIndex(idx)
            finally:
                self._source_role_combo.blockSignals(False)
            return

        source = self._source_role_combo.currentData()
        if not source or source == target:
            mappings.pop(target, None)
        else:
            mappings[target] = source
        self._settings["cursor_mappings"] = mappings
        save_settings_file(self._settings)

    def _reset_single_mapping(self) -> None:
        target = self._target_role_combo.currentData()
        if not target:
            return
        mappings = dict(self._settings.get("cursor_mappings", {}) or {})
        mappings.pop(target, None)
        self._settings["cursor_mappings"] = mappings
        save_settings_file(self._settings)
        self._source_role_combo.blockSignals(True)
        try:
            idx = self._source_role_combo.findData(target)
            if idx >= 0:
                self._source_role_combo.setCurrentIndex(idx)
        finally:
            self._source_role_combo.blockSignals(False)
        self._toast_manager.show_toast(tr("default_btn"), "info")

    def _restore_all_mappings(self) -> None:
        self._settings["cursor_mappings"] = {}
        save_settings_file(self._settings)
        target = self._target_role_combo.currentData()
        if target:
            self._source_role_combo.blockSignals(True)
            try:
                idx = self._source_role_combo.findData(target)
                if idx >= 0:
                    self._source_role_combo.setCurrentIndex(idx)
            finally:
                self._source_role_combo.blockSignals(False)
        self._toast_manager.show_toast(tr("restore_originals"), "info")

    # -----------------------------------------------------------------------
    # Size
    # -----------------------------------------------------------------------

    def _on_size_changed(self, value: int) -> None:
        self._size_label.setText(str(value))
        if self._instant_apply_cb.isChecked():
            self._set_size(value)
        else:
            self._settings["size"] = value

    def _set_size(self, size: int) -> None:
        self._settings["size"] = size
        active = self._settings.get("active_theme", "")
        if active:
            self._backend.apply_theme(active, size)
        save_settings_file(self._settings)

    # -----------------------------------------------------------------------
    # Shuffle
    # -----------------------------------------------------------------------

    def _shuffle_now(self, force: bool = False) -> None:
        trigger = "force" if force else "manual"
        plan = plan_shuffle(self._themes, self._settings, trigger=trigger)
        self._settings["shuffle_bag"] = plan["shuffle_bag"]
        self._settings["role_bags"] = plan["role_bags"]
        self._settings["shuffle_click_counter"] = plan["click_counter"]

        if plan["triggered"] and plan["choice"]:
            self._apply_theme(plan["choice"]["id"])
            self._settings["active_theme"] = plan["choice"]["id"]
            self._settings["last_random_at"] = time.time()
            record_shuffle_outcome(self._settings, plan["choice"]["id"])
            self._toast_manager.show_toast(tr("shuffle_triggered"), "success")
        elif plan["reason"] == "counted":
            self._toast_manager.show_toast(
                tr("shuffle_counted", count=plan["click_counter"], needed=plan["clicks_needed"]),
                "info"
            )
        elif plan["reason"] == "cooldown":
            self._toast_manager.show_toast(tr("conflict_too_frequent"), "warning")
        elif plan["reason"] == "empty_pool":
            self._toast_manager.show_toast("No themes in shuffle pool", "warning")

        save_settings_file(self._settings)
        self._update_ui_from_settings()

    def _apply_theme(self, theme_id: str) -> None:
        size = int(self._settings.get("size", 24))
        ok, errors = self._backend.apply_theme(theme_id, size)
        if ok:
            self._settings["active_theme"] = theme_id
            save_settings_file(self._settings)
            self._toast_manager.show_toast(tr("theme_applied"), "success")
        else:
            self._toast_manager.show_toast(tr("theme_apply_failed") + ": " + "; ".join(errors), "error")
        self._update_ui_from_settings()

    def _apply_theme_by_id(self, theme_id: str) -> None:
        self._apply_theme(theme_id)

    def _apply_settings_to_ui(self) -> None:
        self._size_slider.setValue(int(self._settings.get("size", 24)))
        self._instant_apply_cb.setChecked(self._settings.get("instant_size_apply", True))

    def _update_ui_from_settings(self) -> None:
        self._size_label.setText(str(self._settings.get("size", 24)))
        # Update trigger checkboxes without re-firing toggle handlers
        triggers = sanitize_triggers(self._settings.get("shuffle_triggers"))
        for tid, data in self._trigger_widgets.items():
            group = data["group"]
            group.blockSignals(True)
            try:
                group.setChecked(tid in triggers)
            finally:
                group.blockSignals(False)
        # Update pinned roles
        self._update_pin_combos()

    def _set_triggers(self, triggers: list[str]) -> None:
        wanted = sanitize_triggers([t.strip() for t in triggers if t and t.strip()])
        self._settings["shuffle_triggers"] = wanted
        self._settings["random_enabled"] = "timer" in wanted
        self._settings["random_on_start"] = "startup" in wanted
        save_settings_file(self._settings)
        self._update_ui_from_settings()
        self._update_conflicts()

    def _set_legacy_mode(self, mode_id: str) -> None:
        mapped = LEGACY_MODE_TO_TRIGGERS.get(mode_id.strip())
        if mapped is None:
            return
        self._settings["shuffle_triggers"] = list(mapped)
        self._settings["random_enabled"] = "timer" in mapped
        self._settings["shuffle_click_counter"] = 0
        self._settings["shuffle_bag"] = []
        save_settings_file(self._settings)
        self._update_ui_from_settings()
        self._update_conflicts()

    # -----------------------------------------------------------------------
    # Automation Tab Handlers
    # -----------------------------------------------------------------------

    def _on_trigger_toggled(self, trigger_id: str, checked: bool) -> None:
        triggers = list(sanitize_triggers(self._settings.get("shuffle_triggers")))
        if checked and trigger_id not in triggers:
            triggers.append(trigger_id)
        elif not checked and trigger_id in triggers:
            triggers.remove(trigger_id)
        self._settings["shuffle_triggers"] = [t for t in TRIGGER_IDS if t in set(triggers)]
        self._settings["random_enabled"] = "timer" in self._settings["shuffle_triggers"]
        self._settings["random_on_start"] = "startup" in self._settings["shuffle_triggers"]
        save_settings_file(self._settings)
        self._update_conflicts()

    def _on_setting_changed(self, key: str, value: Any) -> None:
        self._settings[key] = value
        save_settings_file(self._settings)

    def _update_conflicts(self) -> None:
        conflicts = detect_conflicts(self._settings)
        if conflicts:
            msgs = [tr(c["key"]) for c in conflicts]
            self._conflicts_label.setText("\n".join(["⚠ " + m for m in msgs]))
            self._conflicts_label.show()
        else:
            self._conflicts_label.hide()

    def _update_pin_combos(self) -> None:
        # Populate combo boxes with available themes without firing _on_pin_changed
        theme_names = [""] + [t["id"] for t in self._themes]
        pinned = sanitize_pinned_roles(self._settings.get("pinned_roles"))
        for role, combo in self._pin_combos.items():
            combo.blockSignals(True)
            try:
                combo.clear()
                combo.addItem(tr("not_pinned"), "")
                for tid in theme_names[1:]:
                    combo.addItem(tid, tid)
                idx = combo.findData(pinned.get(role, ""))
                if idx >= 0:
                    combo.setCurrentIndex(idx)
            finally:
                combo.blockSignals(False)

    def _on_pin_changed(self, role: str, index: int) -> None:
        combo = self._pin_combos[role]
        theme_id = combo.currentData()
        pinned = dict(sanitize_pinned_roles(self._settings.get("pinned_roles")))
        if theme_id:
            pinned[role] = theme_id
        elif role in pinned:
            del pinned[role]
        self._settings["pinned_roles"] = pinned
        save_settings_file(self._settings)
        self._update_conflicts()

    # -----------------------------------------------------------------------
    # Shortcut / Autostart / Tray
    # -----------------------------------------------------------------------

    def _capture_shortcut(self) -> None:
        # Simple implementation - in reality would use a key capture dialog
        shortcut, ok = QInputDialog.getText(self, "Set Shortcut", "Enter shortcut (e.g., Ctrl+Alt+R):")
        if ok and shortcut:
            self._shortcut_edit.setText(shortcut)
            self._settings["hotkey"] = shortcut
            ok, msg = self._backend.set_global_shortcut(shortcut)
            if ok:
                self._toast_manager.show_toast(tr("shortcut_set"), "success")
            else:
                self._toast_manager.show_toast(msg, "error")
            save_settings_file(self._settings)

    def _remove_shortcut(self) -> None:
        self._shortcut_edit.clear()
        self._settings["hotkey"] = ""
        ok, msg = self._backend.remove_global_shortcut()
        if ok:
            self._toast_manager.show_toast(tr("shortcut_removed"), "success")
        else:
            self._toast_manager.show_toast(msg, "error")
        save_settings_file(self._settings)

    def _on_autostart_toggled(self, checked: bool) -> None:
        ok, msg = self._backend.set_autostart_enabled(checked)
        if ok:
            self._toast_manager.show_toast(tr("autostart_enabled") if checked else tr("autostart_disabled"), "success")
        else:
            self._toast_manager.show_toast(msg, "error")
            self._autostart_cb.setChecked(not checked)

    def _on_tray_toggled(self, checked: bool) -> None:
        self._settings["close_behavior"] = "tray" if checked else "auto"
        save_settings_file(self._settings)

    # -----------------------------------------------------------------------
    # Import / Backup
    # -----------------------------------------------------------------------

    def _import_xcursor_theme(self) -> None:
        file, _ = QFileDialog.getOpenFileName(self, tr("import_xcursor"), "", "Archives (*.zip *.tar *.tar.gz *.tgz)")
        if file:
            self._extract_and_import_theme(Path(file))

    def _import_windows_cursor(self) -> None:
        file, _ = QFileDialog.getOpenFileName(self, tr("import_windows"), "", "ZIP (*.zip)")
        if file:
            self._import_windows_cursor_zip(Path(file))

    def _import_windows_cursor_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("import_windows_folder"))
        if folder:
            self._import_windows_cursor_zip(Path(folder))

    def _extract_and_import_theme(self, archive_path: Path) -> None:
        # Implementation would extract and add theme
        pass

    def _import_windows_cursor_zip(self, source: Path) -> None:
        progress = QProgressDialog(tr("import_progress"), tr("cancel"), 0, 100, self)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setAutoClose(False)
        progress.setAutoReset(False)

        def progress_cb(pct: int, msg: str) -> None:
            progress.setValue(pct)
            progress.setLabelText(msg)
            QCoreApplication.processEvents()
            if progress.wasCanceled():
                raise WindowsImportCancelled()

        try:
            # Determine theme dir - use backend's theme directory
            theme_dir = self._backend._get_theme_dir() if hasattr(self._backend, '_get_theme_dir') else Path.home() / ".local" / "share" / "icons"

            result = build_windows_theme(source, theme_dir, progress=progress_cb)
            self._toast_manager.show_toast(tr("import_success") + f": {result.display_name}", "success")
            self._load_themes()
        except WindowsImportCancelled:
            self._toast_manager.show_toast("Import cancelled", "warning")
        except Exception as e:
            self._toast_manager.show_toast(tr("import_failed") + f": {e}", "error")
        finally:
            progress.close()

    def _create_backup(self) -> None:
        file, _ = QFileDialog.getSaveFileName(self, tr("create_backup"), f"cursor-shuffle-backup-{time.strftime('%Y%m%d')}.zip", "ZIP (*.zip)")
        if file:
            progress = QProgressDialog(tr("import_progress"), tr("cancel"), 0, 0, self)
            progress.setWindowModality(Qt.WindowModality.WindowModal)
            ok, msg = create_backup_zip(Path(file))
            progress.close()
            if ok:
                self._toast_manager.show_toast(tr("backup_created") + f": {msg}", "success")
            else:
                self._toast_manager.show_toast(tr("backup_failed") + f": {msg}", "error")

    def _restore_backup(self) -> None:
        file, _ = QFileDialog.getOpenFileName(self, tr("restore_backup"), "", "ZIP (*.zip)")
        if file:
            progress = QProgressDialog(tr("import_progress"), tr("cancel"), 0, 0, self)
            progress.setWindowModality(Qt.WindowModality.WindowModal)
            ok, msg = restore_from_backup(Path(file))
            progress.close()
            if ok:
                self._toast_manager.show_toast(tr("backup_restored") + f": {msg}", "success")
                self._load_themes()
                self._apply_settings_to_ui()
            else:
                self._toast_manager.show_toast(tr("backup_failed") + f": {msg}", "error")

    def _show_blz_guide(self) -> None:
        if self._blz_guide_dialog is not None:
            self._blz_guide_dialog.show()
            self._blz_guide_dialog.raise_()
            self._blz_guide_dialog.activateWindow()
            return

        dialog = BlzGuideDialog(self, i18n=self._translator)
        self._blz_guide_dialog = dialog

        def mark_seen(_result: int) -> None:
            if not self._settings.get("blz_guide_seen", False):
                self._settings["blz_guide_seen"] = True
                save_settings_file(self._settings)
            self._blz_guide_dialog = None

        dialog.finished.connect(mark_seen)
        dialog.show()

    def _maybe_show_blz_guide_first_run(self) -> None:
        if not self._settings.get("blz_guide_seen", False):
            self._show_blz_guide()

    def _show_about(self) -> None:
        tag = f"v{APP_VERSION}"
        QMessageBox.about(
            self,
            "About Cursor Shuffle",
            f"<b>{APP_NAME} {tag}</b><br>"
            "Shuffle, preview, and import cursor themes on Linux and Windows.<br>"
            f"<a href='https://github.com/tx207/cursor-shuffle/releases/tag/{tag}'>Release {tag}</a> | "
            "<a href='https://github.com/tx207/cursor-shuffle'>GitHub</a> | "
            "GPL-3.0-only",
        )

    def _show_and_apply(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    # -----------------------------------------------------------------------
    # Background Tasks
    # -----------------------------------------------------------------------

    def _start_background_tasks(self) -> None:
        # Timer trigger
        if "timer" in self._settings.get("shuffle_triggers", []):
            interval = int(self._settings.get("interval_minutes", 30)) * 60 * 1000
            self._shuffle_timer = QTimer(self)
            self._shuffle_timer.timeout.connect(lambda: self._shuffle_now(force=False))
            self._shuffle_timer.start(interval)

        # Idle trigger
        if "idle" in self._settings.get("shuffle_triggers", []) and idle_supported():
            self._idle_timer = QTimer(self)
            self._idle_timer.timeout.connect(self._check_idle)
            self._idle_timer.start(30000)  # Check every 30s

        # Startup trigger
        if "startup" in self._settings.get("shuffle_triggers", []):
            delay = int(self._settings.get("startup_delay_seconds", 1)) * 1000
            QTimer.singleShot(delay, lambda: self._shuffle_now(force=False))

    def _check_idle(self) -> None:
        idle = idle_seconds()
        if idle is not None:
            threshold = int(self._settings.get("idle_minutes", 5)) * 60
            if idle >= threshold:
                self._shuffle_now(force=False)

    # -----------------------------------------------------------------------
    # Window Events
    # -----------------------------------------------------------------------

    def closeEvent(self, event: Any) -> None:
        behavior = self._settings.get("close_behavior", "auto")
        if behavior == "quit" or (behavior == "auto" and not self.tray_supported):
            event.accept()
        elif behavior == "tray" or (behavior == "auto" and self.tray_supported):
            event.ignore()
            self.hide()
        elif behavior == "minimize":
            event.ignore()
            self.showMinimized()
        else:
            event.accept()


# ---------------------------------------------------------------------------
# Theme Item Delegate (for checkboxes in list)
# ---------------------------------------------------------------------------

class ThemeItemDelegate(QStyledItemDelegate):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)

    def paint(self, painter: QPainter, option: Any, index: QModelIndex) -> None:
        super().paint(painter, option, index)

    def editorEvent(self, event: Any, model: Any, option: Any, index: QModelIndex) -> bool:
        return super().editorEvent(event, model, option, index)
