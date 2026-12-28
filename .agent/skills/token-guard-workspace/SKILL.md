---
name: token-guard-workspace
description: >
  Tiết kiệm input token và bảo vệ context window trong workspace TuanMeoStudio.
  Dùng khi tìm kiếm, đọc mã nguồn, kiểm tra log/build hoặc dọn ngữ cảnh để tránh
  đọc file rác, thư mục nặng và nhị phân.
---

# Token Guard Workspace

## 1. Đường dẫn cấm đọc / grep mặc định
Trừ khi người dùng yêu cầu đích danh một file cụ thể, **không bao giờ** liệt kê đệ quy, `grep` hoặc `read_file` vào:
- `engine/node_modules/`, `engine/package-lock.json`, `**/__pycache__/`, `.git/`
- `projects/*/.build_tmp/`, `projects/*/output.mp4`, `output.mp4`
- `example_video/`, `assets/`, `tests/remotion-smoke/output.mp4`, `tests/speech-smoke/output.mp4`
- Mọi file nhị phân/media (`.mp4`, `.mov`, `.png`, `.jpg`, `.webp`, `.mp3`, `.wav`, `.ttf`, `.otf`) và file log dài.

## 2. Quy tắc đọc mã nguồn tiết kiệm token
- **Khoanh vùng trước, đọc sau:** Dùng danh sách file hoặc tìm theo symbol/từ khóa hẹp trước khi mở file.
- **Đọc theo lát cắt:** Với file > 150 dòng, luôn truyền `StartLine` / `EndLine` chỉ quanh hàm hoặc khối cần sửa.
- **Không đọc lặp:** Nếu đã đọc file trong phiên, chỉ đọc lại vùng vừa thay đổi khi thật sự cần xác minh.
- **Không dump log dài:** Khi chạy lệnh test/CLI, ưu tiên cờ gọn (`-v` vừa đủ hoặc lọc dòng lỗi `FAIL`/`ERROR`) thay vì in hàng trăm dòng stdout.

## 3. Quy tắc mở rộng skill & tài liệu
- Chỉ nạp file trong `references/` của skill khi tác vụ thực sự cần mẫu JSON/prompt/checklist đó.
- Khi ngữ cảnh phiên trở nên dài, gợi ý người dùng dùng `/compact`.
