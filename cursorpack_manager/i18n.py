"""Internationalization (English & Vietnamese) with automatic system locale detection."""
from __future__ import annotations

import os

TRANSLATIONS: dict[str, dict[str, str]] = {
    "vi": {
        "app_subtitle": "Quản lý & xoay vòng Xcursor theme tối ưu cho GNOME & Flatpak",
        "btn_random_now": "Ngẫu nhiên ngay",
        "active_prefix": "Đang dùng",
        "active_unset": "Chưa đặt",
        "tab_library": "Thư viện",
        "tab_automation": "Tự động hóa & Tích hợp",
        "tab_about": "Giới thiệu & Chẩn đoán",
        "search_placeholder": "Tìm theo tên hoặc ID theme...",
        "filter_all": "Tất cả nguồn",
        "filter_user": "User (~/.icons)",
        "filter_system": "System (/usr/share)",
        "filter_pool": "Trong vòng Random",
        "pool_hint": "Tick ô vuông cạnh theme để đưa vào vòng Random:",
        "btn_select_all_user": "Chọn tất cả User",
        "btn_uncheck_all": "Bỏ chọn hết",
        "btn_refresh": "Làm mới",
        "btn_import": "Nhập pack ▾",
        "act_import_archive": "Nhập từ file nén (ZIP / TAR)...",
        "act_import_folder": "Nhập từ thư mục theme...",
        "btn_rename": "Đổi tên",
        "btn_export": "Xuất ZIP",
        "btn_delete": "Xóa",
        "select_pack_title": "Chọn một cursor pack",
        "btn_open_dir": "Mở thư mục",
        "scan_hint": "Quét theme Xcursor từ ~/.icons, ~/.local/share/icons và thư mục hệ thống.",
        "no_themes_found": "Chưa tìm thấy theme hợp lệ. Hãy nhập một pack có index.theme và thư mục cursors/.",
        "preview_title": "Xem trước con trỏ (di chuột vào ô để thử trực tiếp)",
        "preview_hint": "Hiển thị toàn bộ cursor · Cuộn để xem thêm · Hỗ trợ animation và kế thừa",
        "preview_light_bg": "Nền sáng",
        "preview_inherit_chk": "Kế thừa theme cha",
        "size_group": "Kích thước con trỏ (GNOME cursor-size)",
        "btn_apply_size": "Áp dụng cỡ",
        "chk_instant_size": "Áp dụng kích thước tức thì khi thả thanh trượt",
        "btn_apply_selected": "Áp dụng theme đã chọn",
        "grp_shuffle": "Tự động đổi ngẫu nhiên (Shuffle Bag chống lặp theo vòng)",
        "chk_random_enabled": "Bật tự động đổi theme theo chu kỳ",
        "lbl_interval": "Chu kỳ đổi:",
        "suffix_minutes": " phút",
        "status_off": "Trạng thái: Đang tắt",
        "status_next_in": "Đổi kế tiếp sau",
        "lbl_pool_source": "Nguồn chọn:",
        "pool_selected": "Chỉ các theme đã tick chọn trong Thư viện",
        "pool_user_only": "Tất cả User theme (~/.icons)",
        "pool_all": "Tất cả theme trên hệ thống",
        "lbl_bag_progress": "Tiến độ vòng:",
        "bag_remaining": "Còn {n} pack trong lượt Shuffle Bag hiện tại",
        "btn_reset_bag": "Xáo trộn lại vòng mới",
        "chk_reset_manual": "Đặt lại bộ đếm chu kỳ khi bấm 'Đổi ngẫu nhiên ngay'",
        "chk_random_start": "Tự động đổi ngẫu nhiên một lần khi mở ứng dụng",
        "grp_toggles": "Công tắc tích hợp hệ thống GNOME & Flatpak (Đồng bộ 2 chiều)",
        "chk_autostart": "Tự khởi động chạy nền cùng phiên đăng nhập GNOME (--background)",
        "chk_global_shortcut": "Bật phím tắt toàn cục GNOME (đăng ký vào GNOME Settings)",
        "lbl_gnome_accel": "Tổ hợp phím GNOME:",
        "btn_update_accel": "Cập nhật tổ hợp phím",
        "chk_flatpak_override": "Cấp quyền đọc ~/.icons & GTK config cho các ứng dụng Flatpak khác (flatpak override --user)",
        "btn_install_desktop": "Cài Launcher vào GNOME App Grid",
        "btn_remove_desktop": "Gỡ Launcher khỏi App Grid",
        "lbl_app_hotkey": "Phím tắt khi mở cửa sổ app:",
        "lbl_cli_cmd": "Lệnh CLI trực tiếp:",
        "grp_tray": "Chạy nền & Khay hệ thống trên GNOME",
        "lbl_tray_status": "Trạng thái khay hệ thống",
        "lbl_close_action": "Khi bấm nút đóng (×):",
        "close_auto": "Tự động (Dùng khay hệ thống nếu có, nếu không thì thu nhỏ xuống Dock)",
        "close_tray": "Thu nhỏ xuống khay hệ thống (System Tray)",
        "close_minimize": "Thu nhỏ xuống thanh Dock GNOME",
        "close_quit": "Thoát hẳn ứng dụng",
        "lbl_language": "Ngôn ngữ giao diện:",
        "lang_auto": "Tự động theo hệ thống",
        "btn_save_all": "Lưu toàn bộ thiết lập",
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
        "app_subtitle": "Manage & rotate Xcursor themes for GNOME & Flatpak",
        "btn_random_now": "Randomize Now",
        "active_prefix": "Active",
        "active_unset": "Not set",
        "tab_library": "Library",
        "tab_automation": "Automation & Integration",
        "tab_about": "About & Diagnostics",
        "search_placeholder": "Search by theme name or ID...",
        "filter_all": "All sources",
        "filter_user": "User (~/.icons)",
        "filter_system": "System (/usr/share)",
        "filter_pool": "In Random Pool",
        "pool_hint": "Check themes to include in the Random Shuffle Bag:",
        "btn_select_all_user": "Select All User",
        "btn_uncheck_all": "Uncheck All",
        "btn_refresh": "Refresh",
        "btn_import": "Import Pack ▾",
        "act_import_archive": "Import from Archive (ZIP / TAR)...",
        "act_import_folder": "Import from Theme Folder...",
        "btn_rename": "Rename",
        "btn_export": "Export ZIP",
        "btn_delete": "Delete",
        "select_pack_title": "Select a cursor pack",
        "btn_open_dir": "Open Folder",
        "scan_hint": "Scans Xcursor themes from ~/.icons, ~/.local/share/icons, and system directories.",
        "no_themes_found": "No valid themes found. Import a pack containing index.theme and a cursors/ folder.",
        "preview_title": "Cursor Preview (hover over tiles to test live)",
        "preview_hint": "All cursors · Scroll to see more · Animation and inheritance supported",
        "preview_light_bg": "Light backdrop",
        "preview_inherit_chk": "Inherit parent cursors",
        "size_group": "Cursor Size (GNOME cursor-size)",
        "btn_apply_size": "Apply Size",
        "chk_instant_size": "Apply cursor size immediately when slider is released",
        "btn_apply_selected": "Apply Selected Theme",
        "grp_shuffle": "Automatic Rotation (Non-Repeating Shuffle Bag)",
        "chk_random_enabled": "Enable periodic automatic theme rotation",
        "lbl_interval": "Rotation interval:",
        "suffix_minutes": " min",
        "status_off": "Status: Disabled",
        "status_next_in": "Next switch in",
        "lbl_pool_source": "Rotation pool:",
        "pool_selected": "Only checked themes in Library",
        "pool_user_only": "All User themes (~/.icons)",
        "pool_all": "All themes on system",
        "lbl_bag_progress": "Cycle progress:",
        "bag_remaining": "{n} pack(s) remaining in current Shuffle Bag cycle",
        "btn_reset_bag": "Reshuffle Cycle",
        "chk_reset_manual": "Reset countdown timer when clicking 'Randomize Now'",
        "chk_random_start": "Randomize once automatically on startup",
        "grp_toggles": "GNOME & Flatpak System Toggles (2-Way Live Sync)",
        "chk_autostart": "Autostart in background on GNOME login (--background)",
        "chk_global_shortcut": "Enable GNOME global keyboard shortcut (registered in GNOME Settings)",
        "lbl_gnome_accel": "GNOME keybinding:",
        "btn_update_accel": "Update Keybinding",
        "chk_flatpak_override": "Expose ~/.icons & GTK cursor config to other Flatpak apps (flatpak override --user)",
        "btn_install_desktop": "Install Launcher to GNOME App Grid",
        "btn_remove_desktop": "Remove Launcher from App Grid",
        "lbl_app_hotkey": "In-window shortcut:",
        "lbl_cli_cmd": "Direct CLI command:",
        "grp_tray": "Background & System Tray Behavior",
        "lbl_tray_status": "System tray status",
        "lbl_close_action": "When clicking close (×):",
        "close_auto": "Automatic (System Tray if available, otherwise minimize to Dock)",
        "close_tray": "Minimize to System Tray",
        "close_minimize": "Minimize to GNOME Dock",
        "close_quit": "Quit application completely",
        "lbl_language": "Interface language:",
        "lang_auto": "System default",
        "btn_save_all": "Save All Settings",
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
