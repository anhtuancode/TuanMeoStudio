# Blueprint `project.json` cho Video Dài 16:9

## 1. Cấu hình `meta` & `audio`
```json
{
  "engine": "media",
  "style_ref": "stickman_2d_on_3d",
  "director_skill": "skill_whiteboard_explainer",
  "meta": {
    "title": "Zombie Bùng Phát: 30 Ngày Kẹt Trong Trường Đại Học",
    "language": "vi",
    "aspect_ratio": "16:9",
    "format": "long_16_9",
    "pacing": "storytelling",
    "width": 1920,
    "height": 1080,
    "voice": "vieneu:Thiện Minh",
    "voiceRate": "-2%",
    "targetDurationSec": 1200
  },
  "pipeline": {
    "i2v": { "missing_clip_policy": "camera_fallback" },
    "budget": { "max_project_cost": 0.0 }
  },
  "audio": {
    "bgm_volume_db": -22,
    "bgm_segments": [
      { "track": "bgm/dark_suspense.mp3", "start_scene": "scene_01" },
      { "track": "bgm/upbeat_quirky.mp3", "start_scene": "scene_03" },
      { "track": "bgm/emotional_warm.mp3", "start_scene": "scene_05" }
    ]
  }
}
```

## 2. Hai khối overlay riêng cho Long-Form (`$0` Pillow)

### `chapter_card` (không bắt buộc có ảnh nền PNG)
```json
{
  "id": "scene_01",
  "chapter_card": {
    "eyebrow": "CHƯƠNG 1 · ĐÊM ĐẦU TIÊN",
    "title": "Kẹt Trong Thư Viện Tầng Năm",
    "subtitle": "23:00 · 3 chai nước · Nửa ổ bánh mì",
    "accent": "#F97316"
  },
  "narration": "Chương một: Đêm đầu tiên. Mười một giờ đêm, cả trường bỗng tắt đèn.",
  "subtitle_text": "Chương một: Đêm đầu tiên. 11 giờ đêm, cả trường bỗng tắt đèn.",
  "sfx": "boom_deep",
  "pause_after_ms": 200
}
```
> **Lưu ý đồng bộ số liệu:** viết khớp giá trị giữa `narration` và `subtitle_text` (vd: `"mười một giờ"` ↔ `"11 giờ"`, tránh `"mười một giờ"` ↔ `"23:00"` để không kích hoạt warning `number_fact_mismatch`).

### `survival_hud` (hiển thị góc trên trái/phải suốt cảnh)
```json
"survival_hud": {
  "day": "NGÀY 8 / 30",
  "resources": ["Nước: 2 chai", "Cơm nóng: Còn"]
}
```

## 3. Phân vai đa giọng VieNeu
- Giữ cố định 1 dàn `stickman_cast` (`huy`, `mai_anh`, `chu_danh`...) khác màu áo + phụ kiện (`glasses`, `ponytail`, `chef_hat` + `apron`).
- Trong từng cảnh thoại, đặt `active_speaker_id` và gắn `voice` riêng trong `stickman_overlay`:
  - Dẫn chuyện / nhân vật chính: `vieneu:Thiện Minh` (trầm, kể chuyện)
  - Nhân vật nam phụ / đầu bếp: `vieneu:Hải Đăng`
  - Nhân vật nữ: `vieneu:Trúc Ly`

## 4. Công thức giữ chân 20 phút
- **Mở đầu (00:00–00:45):** Ném thẳng vào nguy cơ + con số ràng buộc tài nguyên (`3 chai nước`, `nửa ổ bánh mì`).
- **Mỗi chương (1,5–2,5 phút):** `chapter_card` → sự cố nhỏ → `whiteboard_side` giải thích mẹo/luật sống còn → cảm xúc / phát hiện mới.
- **Kết tập:** Câu hỏi lựa chọn **A / B** (vd: *Quốc lộ 9 nhanh nhưng đông* vs *Tỉnh lộ vắng nhưng phải dừng cây xăng*) kéo comment + mở sang Phần 2.
- Xuất mốc `startSec` của các cảnh có `chapter_card` từ `.build_tmp/vi/resolved_timeline.json` làm danh sách YouTube Chapters trong phần mô tả.
