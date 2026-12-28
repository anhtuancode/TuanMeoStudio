# Chỉ Đạo Hình Ảnh 16:9 & QA 6 Tầng

*(Chắt lọc phần bổ trợ từ `directing-stickman-videos`, `svg-character-animation`, `character-animation-qa` và `remotion-best-practices`)*

## 1. Bố cục khung ngang `1920x1080`
- **Điểm đặt nhân vật (`stickman_layout.py` tự xử lý khi `width > height`):**
  - 1 nhân vật: `left = 0.24`, `center = 0.50`, `right = 0.76`.
  - 2 nhân vật đối thoại: tự tách rộng `0.30` / `0.70`, hướng mặt vào nhau (`right` ↔ `left`).
  - Mặt đất kẹp `y ∈ [0.72, 0.90]` để chân đứng vững và chừa chỗ phụ đề đáy (`MarginV = 68`).
- **`whiteboard_side` bản ngang:** Bảng auto-fit nằm bên **trái** (`x = 72..1228`, `y ≤ 84%`), mascot giải thích đứng bên **phải** (`x = 0.82`, cao `62%`), chỉ bật khi có ≥ 2 mục (`board_diagram`/`diagram_steps`/`board_bullets`/`whiteboard_items`).
- **Phụ đề 16:9 kiểu điện ảnh (tĩnh, dịu mắt):** `Fontsize = 50`, `MarginL/R = 154px (8%)`, `MarginV = 56`, tối đa 46 ký tự/dòng, không pop-in bounce, **không nhảy lên đỉnh** ở cảnh `close_reaction` (trừ khi đặt `subtitle_y_ratio` tường minh).
- **Chế độ kể chuyện trầm (`calm_story: true` / `meta.pacing: "storytelling"`):**
  - Hình ảnh chỉ đóng vai trò mô phỏng: ưu tiên `motion: "static"` (có cache trạng thái frame để render phim 20 phút rất nhanh) hoặc `slow_zoom_in` siêu nhẹ (`1.00 → 1.035`).
  - Tự động tắt `shock_burst`, `reaction_badge`, `snap_zoom`, `virtual_subshots`, `squash_stretch`.

## 2. Nguyên tắc diễn xuất & đồng bộ frame
- Mỗi câu dẫn quan trọng ứng với 1 thay đổi hình ảnh rõ rệt (đổi biểu cảm, pose, đạo cụ hoặc tiêu điểm camera) và giữ pose đủ lâu để người xem kịp đọc cảm xúc.
- Khi làm cảnh motion graphics bổ sung bằng Remotion (bản đồ trường học, đường đi A/B): tuyệt đối bám frame (`useCurrentFrame()`), khóa pivot ổn định, không dùng `requestAnimationFrame`.
- **Chống lặp nền `$0`:** Mỗi địa điểm nên dùng 1 ảnh nền sạch `1920x1080`, đổi không khí bằng `scene_mood_light` (`daylight` → `dramatic_dusk` → `night_blue`) và góc `motion` (`slow_zoom_in`, `pan_right`, `pan_left`).

## 3. QA 6 tầng trước khi xuất bản (`pass / revise / fail`)
1. **Schema:** `chapter_card` / `survival_hud` / `bgm_segments` / đồng bộ số liệu TTS ↔ subtitle / không để `whiteboard_side` rỗng.
2. **Assets:** Mọi ảnh nền, layer `_fg.png`, BGM và SFX tồn tại đúng đường dẫn.
3. **Preview:** Kiểm tra khung mẫu (đầu chương, cảnh bảng trắng, cảnh 2 nhân vật, cảnh CTA) không đè mặt/HUD/phụ đề.
4. **Motion Delta:** Các cảnh có hoạt ảnh thật (lip-sync, chớp mắt, thanh tiến độ chapter card, pop-in sơ đồ), không đứng hình vô lý.
5. **Final MP4 (`ffprobe` + `quality_check.py`):** `1920x1080`, `30/1` fps, `h264`/`aac` `48000 Hz`, `AV_DIFF ≤ 0.05s`, không `black`/`silence`/`pillarbox`.
6. **Visual Review & Verdict:**
   - `pass`: Đạt kỹ thuật, bố cục rõ, âm thanh khớp.
   - `revise`: Lỗi nhỏ sửa cục bộ (`clip_XX.json` / `subtitle_text` / `sfx`).
   - `fail`: Thiếu asset, lỗi decode, lệch A/V hoặc sai độ phân giải.
