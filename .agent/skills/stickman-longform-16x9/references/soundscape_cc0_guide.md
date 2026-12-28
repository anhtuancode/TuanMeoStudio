# Hướng Dẫn Âm Thanh CC0 & Đo Lường Cho Video Dài

*(Chắt lọc phần bổ trợ từ `openverse-sfx` kết hợp `engine/sfx_catalog.py` của TuanMeoStudio)*

## 1. Phân cấp âm lượng chuẩn (theo đo lường, không chỉnh mò)
- **Tầng 1 — Giọng kể (Loudest):** Chuẩn hóa `-14 LUFS` (VieNeu-TTS + EQ trầm/sáng + compressor có sẵn trong `render_short.py`).
- **Tầng 2 — SFX chuyển cảnh & foley:**
  - Dùng thư viện sẵn có trong `assets/audio/sfx_cc0/` trước (`boom_deep`, `footstep`, `door_knock`, `ui_chime`, `soft_pop`, `whoosh_soft`, `electric_zap`).
  - **Quy tắc quan trọng từ `openverse-sfx`:** SFX ngắn one-shot phải chuẩn hóa theo **peak `-3 dBTP`** — tuyệt đối **không chạy `loudnorm`** lên file SFX ngắn (bộ đệm 3s làm hỏng biên độ transient).
  - Trên video giải thích khoa học/tâm lý, tránh SFX 8-bit chói (`success_chime` → tự remap sang `ui_chime`).
- **Tầng 3 — Nhạc nền theo chương (`audio.bgm_segments`):**
  - Chuẩn hóa bed quanh `-20 LUFS` / `-23 dB` dưới giọng kể; tự động sidechain ducking khi có thoại.
  - Ví dụ phân đoạn 3 chương:
    - Chương mở đầu / nguy cơ: `bgm/dark_suspense.mp3`
    - Chương giải thích luật / lập kế hoạch: `bgm/upbeat_quirky.mp3`
    - Chương tình người / cao trào cảm xúc / kết: `bgm/emotional_warm.mp3`
  - Chuyển đoạn crossfade `1.0s` mượt, và đặt `pause_after_ms: 400–650` giữa các cảnh kể chuyện chậm để giữ nhịp thở tự nhiên.
  - Trong `meta.pacing: "storytelling"`, VieNeu-TTS tự tách câu và chèn nghỉ `320ms` sau `. / ? / !` và `440ms` sau `... / —`.

## 2. Tìm SFX mới miễn phí (`$0`) khi thiếu
- Dùng skill toàn cục `openverse-sfx` (nếu đã có trong `C:\Users\TUAN\.agents\skills\openverse-sfx\`):
  - Lọc bắt buộc `license=cc0,by,pdm`, `source=freesound,jamendo`.
  - **1 lần tìm / 1 loại âm thanh** (giới hạn ~200 req/ngày của Openverse anonymous).
  - Luôn lưu thông tin ghi công CC-BY vào `credits.txt` khi sử dụng bản ghi không phải CC0.
  - Ưu tiên bản ghi thật thay vì âm tổng hợp sine thô.

## 3. Nghiệm thu âm thanh trước khi đăng
- Đo **trên file MP4 đã xuất cuối cùng** (`ebur128` / `quality_check.py`), không chỉ đo file WAV trung gian vì nén AAC có thể tăng peak thêm `0.3–0.6 dB`.
- Không tự khẳng định "nghe hay" khi agent không nghe trực tiếp: luôn gửi **5 mốc thời gian** (đầu chương 1, vào cảnh thoại, vào `whiteboard_side`, điểm đổi BGM, cuối CTA) để người dùng kiểm tra nhanh bằng tai nghe.
