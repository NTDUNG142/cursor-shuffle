"""Internationalization (English & Vietnamese) with automatic system locale detection."""
from __future__ import annotations

import os

TRANSLATIONS: dict[str, dict[str, str]] = {
    "vi": {
        "app_subtitle": "Quản lý con trỏ Xcursor cho GNOME & Flatpak",
        "btn_random_now": "Ngẫu nhiên",
        "active_prefix": "Đang dùng",
        "active_unset": "Chưa đặt",
        "tab_library": "Thư viện",
        "tab_automation": "Tự động",
        "tab_about": "Thông tin",
        "search_placeholder": "Tìm theme...",
        "filter_all": "Tất cả",
        "filter_user": "User",
        "filter_system": "System",
        "filter_pool": "Vòng Random",
        "btn_pool_menu": "Random ▾",
        "btn_select_all_user": "Chọn tất cả User",
        "btn_uncheck_all": "Bỏ chọn hết",
        "btn_refresh": "Làm mới",
        "btn_import": "Nhập ▾",
        "act_import_archive": "Từ file nén (ZIP / TAR)...",
        "act_import_folder": "Từ thư mục theme...",
        "btn_rename": "Đổi tên",
        "btn_export": "Xuất ZIP",
        "btn_delete": "Xóa",
        "select_pack_title": "Chọn một cursor pack",
        "btn_open_dir": "Thư mục",
        "scan_hint": "Chọn theme ở danh sách bên trái để xem trước.",
        "no_themes_found": "Không tìm thấy theme hợp lệ.",
        "summary_short": "{kind}  ·  {count} con trỏ",
        "preview_title": "Xem trước",
        "preview_hint": "Di chuột vào ô để thử trực tiếp · Cuộn để xem thêm",
        "preview_light_bg": "Nền sáng",
        "preview_inherit_chk": "Kế thừa",
        "size_group": "Kích thước",
        "btn_apply_size": "Áp dụng",
        "chk_instant_size": "Tức thì",
        "btn_apply_selected": "Áp dụng theme",
        "grp_shuffle": "Xoay vòng tự động",
        "chk_random_enabled": "Bật tự động đổi",
        "lbl_interval": "Chu kỳ",
        "suffix_minutes": " phút",
        "status_off": "Tắt",
        "status_next_in": "Còn",
        "lbl_pool_source": "Nguồn",
        "pool_selected": "Theme đã tick",
        "pool_user_only": "Tất cả User theme",
        "pool_all": "Tất cả theme",
        "lbl_bag_progress": "Tiến độ",
        "bag_remaining": "Còn {n} pack",
        "btn_reset_bag": "Xáo lại",
        "chk_reset_manual": "Đặt lại bộ đếm khi đổi thủ công",
        "chk_random_start": "Đổi ngẫu nhiên khi mở app",
        "grp_toggles": "Tích hợp GNOME & Flatpak",
        "chk_autostart": "Tự khởi động nền (--background)",
        "chk_global_shortcut": "Phím tắt toàn cục GNOME",
        "lbl_gnome_accel": "Tổ hợp phím",
        "btn_update_accel": "Cập nhật",
        "chk_flatpak_override": "Cấp quyền Flatpak (~/.icons)",
        "btn_install_desktop": "Cài vào App Grid",
        "btn_remove_desktop": "Gỡ khỏi App Grid",
        "lbl_app_hotkey": "Phím tắt cửa sổ",
        "lbl_cli_cmd": "Lệnh CLI",
        "grp_tray": "Cửa sổ & Giao diện",
        "lbl_tray_status": "Khay hệ thống",
        "lbl_close_action": "Khi đóng (×)",
        "close_auto": "Tự động",
        "close_tray": "Khay hệ thống",
        "close_minimize": "Thu nhỏ Dock",
        "close_quit": "Thoát hẳn",
        "lbl_language": "Ngôn ngữ",
        "lang_auto": "Tự động",
        "btn_save_all": "Lưu thiết lập",
        "how_it_works_btn": "Cách hoạt động",
        "msg_saved_title": "Đã lưu",
        "msg_saved_body": "Thiết lập tự động hóa & tích hợp hệ thống đã được lưu.",
        "msg_applied_title": "Áp dụng cursor pack",
        "msg_applied_body": "Đã áp dụng theme con trỏ cho GNOME & Xcursor.\nLưu ý: Một số cửa sổ Flatpak hoặc XWayland cũ có thể cần mở lại để nhận kích thước mới.",
        "tag_active": "ĐANG DÙNG",
        "kind_user": "User theme (~/.icons)",
        "kind_system": "System theme (chỉ đọc)",
        "detail_line1": "ID: {id}  •  Assets: {count}  •  Kế thừa: {inherits}",
        "detail_line2": "Nguồn: {kind}  •  {path}",
        "detail_desc": "Mô tả",
        "none": "Không",
    },
    "en": {
        "app_subtitle": "Xcursor manager for GNOME & Flatpak",
        "btn_random_now": "Randomize",
        "active_prefix": "Active",
        "active_unset": "Not set",
        "tab_library": "Library",
        "tab_automation": "Automation",
        "tab_about": "About",
        "search_placeholder": "Search themes...",
        "filter_all": "All",
        "filter_user": "User",
        "filter_system": "System",
        "filter_pool": "Random Pool",
        "btn_pool_menu": "Pool ▾",
        "btn_select_all_user": "Select All User",
        "btn_uncheck_all": "Uncheck All",
        "btn_refresh": "Refresh",
        "btn_import": "Import ▾",
        "act_import_archive": "From Archive (ZIP / TAR)...",
        "act_import_folder": "From Theme Folder...",
        "btn_rename": "Rename",
        "btn_export": "Export ZIP",
        "btn_delete": "Delete",
        "select_pack_title": "Select a cursor pack",
        "btn_open_dir": "Folder",
        "scan_hint": "Select a theme on the left to preview.",
        "no_themes_found": "No valid themes found.",
        "summary_short": "{kind}  ·  {count} cursors",
        "preview_title": "Preview",
        "preview_hint": "Hover tiles to test live · Scroll to see more",
        "preview_light_bg": "Light",
        "preview_inherit_chk": "Inherit",
        "size_group": "Cursor Size",
        "btn_apply_size": "Apply",
        "chk_instant_size": "Instant",
        "btn_apply_selected": "Apply Theme",
        "grp_shuffle": "Automatic Rotation",
        "chk_random_enabled": "Enable auto-rotation",
        "lbl_interval": "Interval",
        "suffix_minutes": " min",
        "status_off": "Off",
        "status_next_in": "Next in",
        "lbl_pool_source": "Pool",
        "pool_selected": "Checked themes",
        "pool_user_only": "All User themes",
        "pool_all": "All themes",
        "lbl_bag_progress": "Progress",
        "bag_remaining": "{n} remaining",
        "btn_reset_bag": "Reshuffle",
        "chk_reset_manual": "Reset timer on manual switch",
        "chk_random_start": "Randomize on startup",
        "grp_toggles": "GNOME & Flatpak Integration",
        "chk_autostart": "Autostart in background (--background)",
        "chk_global_shortcut": "GNOME global shortcut",
        "lbl_gnome_accel": "Keybinding",
        "btn_update_accel": "Update",
        "chk_flatpak_override": "Flatpak permission (~/.icons)",
        "btn_install_desktop": "Install App Grid Launcher",
        "btn_remove_desktop": "Remove App Grid Launcher",
        "lbl_app_hotkey": "Window hotkey",
        "lbl_cli_cmd": "CLI command",
        "grp_tray": "Window & Interface",
        "lbl_tray_status": "System tray",
        "lbl_close_action": "On close (×)",
        "close_auto": "Automatic",
        "close_tray": "System Tray",
        "close_minimize": "Minimize to Dock",
        "close_quit": "Quit",
        "lbl_language": "Language",
        "lang_auto": "System default",
        "btn_save_all": "Save Settings",
        "how_it_works_btn": "How it works",
        "msg_saved_title": "Saved",
        "msg_saved_body": "Automation & system integration settings have been saved.",
        "msg_applied_title": "Cursor Pack Applied",
        "msg_applied_body": "Applied Xcursor theme for GNOME & desktop sessions.\nNote: Existing Flatpak or XWayland windows may need a restart to pick up size changes.",
        "tag_active": "ACTIVE",
        "kind_user": "User theme (~/.icons)",
        "kind_system": "System theme (read-only)",
        "detail_line1": "ID: {id}  •  Assets: {count}  •  Inherits: {inherits}",
        "detail_line2": "Source: {kind}  •  {path}",
        "detail_desc": "Description",
        "none": "None",
    },
}


def detect_language(pref: str = "auto") -> str:
    if pref in ("vi", "en"):
        return pref
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(var, "").lower()
        if val.startswith("vi"):
            return "vi"
        if val:
            break
    return "en"


class Translator:
    def __init__(self, pref: str = "auto"):
        self.pref = pref
        self.lang = detect_language(pref)

    def set_preference(self, pref: str) -> None:
        self.pref = pref
        self.lang = detect_language(pref)

    def tr(self, key: str, **kwargs) -> str:
        table = TRANSLATIONS.get(self.lang, TRANSLATIONS["en"])
        text = table.get(key) or TRANSLATIONS["en"].get(key) or key
        if kwargs:
            try:
                return text.format(**kwargs)
            except Exception:
                return text
        return text
