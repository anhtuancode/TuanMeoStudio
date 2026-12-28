---
name: stickman-longform-16x9
description: >
  Skill duy nhất cho sản xuất video dài 16:9 (1920x1080, 3–20+ phút) trên TuanMeoStudio theo phong cách
  hoạt hình người que sinh tồn / kể chuyện theo chương (như Kang sinh tồn). Tổng hợp ưu điểm bổ trợ từ
  5 skill GitHub đã cài toàn cục (directing-stickman-videos, svg-character-animation, character-animation-qa,
  openverse-sfx, remotion-best-practices) gắn chặt với pipeline $0 sẵn có (VieNeu-TTS đa vai, Pillow/FFmpeg,
  cache SHA-256).
---

# Người Que Long-Form 16:9 — Unified Production Skill

Giữ nguyên toàn bộ engine Shorts `9:16` cũ. Skill này chỉ kích hoạt khi dự án đặt `meta.aspect_ratio: "16:9"` (hoặc `meta.format: "long_16_9"` / `meta.width: 1920, meta.height: 1080`).

## 1. Cấu trúc gọn nhẹ (chỉ lọc phần bổ trợ)

| Nguồn | Phần giữ lại & ứng dụng thực tế | Phần bỏ qua (tránh trùng lặp) |
|---|---|---|
| **TuanMeoStudio (có sẵn)** | `stickman_compositor.py`, `stickman_animator.py` (lip-sync 30fps, parallax), VieNeu-TTS đa vai (`active_speaker_id`), cache SHA-256 `.build_tmp/`, `quality_check.py` | Không thay bằng pipeline JS/Node cho cảnh thường |
| **directing-stickman-videos** | Nhịp kể theo chương & quy tắc rõ ràng (1 thay đổi hình mỗi câu, bảng trắng ngang giải thích luật sinh tồn), giữ nhất quán giọng kể xuyên suốt, phụ đề đáy yên tĩnh | Không kéo B1–B10 CLI/API trả phí riêng |
| **svg-character-animation** | Khóa tâm xoay/pivot ổn định, giữ pose đủ lâu để đọc cảm xúc, animation hoàn toàn bám frame (`frame / durationInFrames`, cấm `requestAnimationFrame`) | Không ép vẽ lại mascot bằng SVG mới |
| **character-animation-qa** | Quy trình QA 6 tầng (`Schema → Assets → Preview → Motion Delta → ffprobe → Visual Review`) và phân loại `pass / revise / fail` | Không phụ thuộc Playwright cho cảnh Pillow thuần |
| **openverse-sfx** | Chuẩn hóa âm lượng theo đo lường (`SFX peak -3 dBTP`, KHÔNG chạy `loudnorm` trên SFX ngắn; `BGM -20 LUFS`; `ebur128` trên MP4 cuối), ghi `credits.txt` cho CC-BY, bàn giao 5 mốc thời gian để nghe thử bằng tai nghe | Không gọi API tìm kiếm quá 1 lần / loại âm thanh |
| **remotion-best-practices** | Chỉ dùng nhánh `remotion/` khi cần bản đồ tầng lầu, tuyến đường di chuyển, hoặc motion graphics phức tạp | Không thay renderer mặc định 16:9 Pillow/FFmpeg |

## 2. Quy trình 5 bước sản xuất video dài 15–20 phút (`$0`)
1. **Khởi tạo kịch bản 2 tầng (10–13 chương, ~2.400–3.400 từ):**
   ```powershell
   python main.py --create-longform --idea "Zombie bùng phát: 30 ngày kẹt trong trường đại học" --slug zombie_30_ngay --duration-min 15 --chapters 10
   ```
   - Tầng 1 (Showrunner) chốt `stickman_cast`, `location_bible` (10–15 nền tái sử dụng), khung 10–13 chương.
   - Tầng 2 (Chapter Writer) viết từng chương chi tiết (`50–80` từ/cảnh, tiết tấu chậm, sâu giác quan & logic sinh tồn), tự động xuất **`chapters.txt`** khi render.
   - Đặt `meta.pacing: "storytelling"`, `meta.voiceRate: "-2%"` (hoặc `"+0%"`), `calm_story: true`.
   - Khoảng thở tự động trong giọng đọc VieNeu: `320ms` cuối câu, `440ms` tại `...` / `—`, và `pause_after_ms: 400–650` giữa các cảnh.
2. **Hình ảnh chỉ để mô phỏng (tiết chế hiệu ứng & camera):**
   - Chủ yếu dùng `motion: "static"` (chỉ giữ chớp mắt & lip-sync nhẹ, tự bật **static frame cache** giúp render nhanh gấp 15–30× cho phim 20 phút) hoặc `slow_zoom_in` siêu nhẹ (`1.00 → 1.035`).
   - Tự động tắt toàn bộ hiệu ứng kiểu Shorts: `shock_burst`, `reaction_badge`, `snap_zoom`, `virtual_subshots`, `squash_stretch`.
   - Phụ đề đáy tĩnh (`Fontsize 50`, `MarginV 56`, tối đa `46` ký tự/dòng, không nhảy pop-in).
   - Quy tắc bố cục ngang & QA 6 tầng tại [references/visual_direction_and_qa.md](references/visual_direction_and_qa.md).
3. **Đa giọng VieNeu & Thiết kế âm thanh theo chương:**
   - Gắn `voice` riêng cho nhân vật phụ trong `stickman_overlay` (`active_speaker_id`).
   - Dùng `audio.bgm_segments` chuyển nhạc theo không khí từng chương (crossfade `1.0s`, `-23 dB`, sidechain ducking).
   - Quy tắc âm thanh CC0 & đo lường tại [references/soundscape_cc0_guide.md](references/soundscape_cc0_guide.md).
4. **Render video dài an toàn (tự batch concat `> 20` cảnh):**
   ```powershell
   $env:STUDIO_SKIP_AUTO_SEO="1"
   python main.py projects/<slug>/project.json --stage render --lang vi
   ```
   - Tự động batch `concatenate_voice` theo nhóm 20 file và dùng FFmpeg concat demuxer cho `> 20` clip hard-cut, tránh tràn giới hạn dòng lệnh Windows trên phim 15–20 phút.
5. **QA 6 tầng & Đóng gói YouTube:**
   - Kiểm tra `ffprobe` (`1920x1080`, `30/1` fps, `h264`/`aac` `48000 Hz`, `AV_DIFF ≤ 0.05s`), `ebur128`, `.build_tmp/vi/qa_report.json`, và file timestamp `chapters.txt`.
   - Cuối video phân tích rõ 2 phương án **A / B** để kéo bình luận và mở sang Phần tiếp theo.
