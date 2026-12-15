# CursorPack Manager

Ứng dụng quản lý, xem trước con trỏ động và xoay vòng **Xcursor** theme tối ưu cho **GNOME Linux** và **Flatpak**.

## Tính năng nổi bật
- **Xem trước con trỏ trực tiếp (Live Animated Preview):** Hỗ trợ cả con trỏ động nhiều khung hình (`.Xcur`), nền caro sáng/tối, và kế thừa con trỏ từ theme cha (`Inherits=`).
- **Tùy chỉnh từng loại cursor:** Gõ trực tiếp vào hai hộp chọn để tìm loại cursor/hình thay thế; lưới cuộn vẫn xem trước toàn bộ cursor. **Mặc định** khôi phục loại đang chọn, còn **Khôi phục gốc** xóa mọi tùy chỉnh. Theme gốc không bị sửa.
- **Thuật toán Shuffle Bag chống lặp:** Xoay vòng ngẫu nhiên qua toàn bộ các pack được tick chọn trước khi lặp lại chu kỳ mới.
- **Công tắc tích hợp hệ thống 2 chiều:**
  - Tự khởi động nền khi đăng nhập GNOME (`--background` / XDG Autostart / Background Portal).
  - Bật/tắt phím tắt toàn cục trong GNOME Settings (`custom-keybindings`).
  - Cấp/thu hồi quyền đọc `~/.icons` & cấu hình con trỏ GTK cho các ứng dụng Flatpak khác (`flatpak override --user`).
  - Áp dụng kích thước con trỏ tức thì khi thả thanh trượt.
- **Tương thích Sandbox Flatpak:** Tự động nhận diện `/.flatpak-info`, chỉ quét theme của host qua `/run/host/usr/share/icons`, ghi cấu hình GNOME qua dconf của host và kiểm tra an toàn symlink khi giải nén.
- **Tương thích GNOME Shell mới:** Khi áp dụng theme Xcursor cổ điển không có cursor scalable, tự tạo SVG/metadata trong dữ liệu người dùng để GNOME Shell có thể tải các con trỏ đó; không sửa theme gốc.

## Chạy trực tiếp từ mã nguồn
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 main.py
```

## Build & Kiểm tra gói Flatpak (Flathub)
```bash
flatpak-builder --force-clean --user --install --repo=repo build-dir flatpak/io.github.tx207.CursorPackManager.yml
flatpak run --command=flatpak-builder-lint org.flatpak.Builder manifest flatpak/io.github.tx207.CursorPackManager.yml
flatpak run --command=flatpak-builder-lint org.flatpak.Builder repo repo
```

## License

GPL-3.0-only
