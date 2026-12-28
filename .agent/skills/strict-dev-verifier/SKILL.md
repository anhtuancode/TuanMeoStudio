---
name: strict-dev-verifier
description: >
  Cổng kiểm định kỹ thuật bắt buộc cho mã nguồn TuanMeoStudio: khóa ngân sách $0,
  mock test cho cloud/local driver, bảo toàn tương thích ngược project cũ và kiểm
  chứng bằng unittest + ffprobe trước khi bàn giao.
---

# Strict Dev Verifier

Áp dụng cho mọi thay đổi trong `main.py`, `engine/`, `tests/` hoặc cấu hình pipeline. Không được bỏ qua ngay cả khi bật chế độ Ponytail.

## 1. Khóa ngân sách `$0` & an toàn provider
- Giữ mặc định `pipeline.budget.max_project_cost = 0` (`engine/budget_guard.py`) và `driver = "web_dropin"`, `missing_clip_policy = "camera_fallback"`.
- **Tuyệt đối không** gọi API trả phí thật (FAL, Cloudflare, Gemini, v.v.) trong quá trình phát triển hoặc chạy test tự động.
- Mọi thay đổi ở `engine/image_adapters/` hoặc `engine/i2v_drivers/` phải được kiểm thử bằng **mock** (không cần API key, không tạo chi phí).

## 2. Bảo toàn kiến trúc & tương thích ngược
- Giữ nguyên interface Adapter/Driver (`engine/image_adapters/`, `engine/i2v_drivers/`) và kiến trúc trong `docs/IMPLEMENTATION_PLAN.md` / `README.md`.
- Không phá vỡ `project.json` của các project cũ (cả engine `media` và `remotion` 3D), cơ chế resume/cache SHA-256 trong `.build_tmp/`, và quy tắc chỉ ghi đè `output.mp4` sau khi render/QA thành công.

## 3. Cổng kiểm thử bắt buộc trước khi kết thúc
1. Chạy toàn bộ unit test:
   ```powershell
   python -m unittest discover -s tests -v
   ```
2. Nếu sửa logic render/audio/subtitle/duration/QA: chạy kiểm tra cấu hình hoặc smoke check bằng `--check` / `ffprobe` (xác minh `1080x1920`, `30fps`, H.264/AAC, không lệch thời lượng audio/video, `quality_check` đạt).
3. Báo cáo rõ: lệnh đã chạy, kết quả PASS/FAIL, phần chưa chạy được (ví dụ `RUN_REMOTION_TEST=1`) và rủi ro còn lại.
