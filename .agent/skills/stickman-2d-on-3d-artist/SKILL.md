---
name: stickman-2d-on-3d-artist
description: >
  Skill duy nhất cho toàn bộ flow sản xuất video Người Que Giải Mã: kịch bản tiếng Việt 9:16,
  nhân vật thương hiệu cố định (hoodie cam #F97316 + kính tròn), nền 2D hoạt hình phẳng sạch đẹp,
  ghép lớp 2 tầng (Pillow 4x + cel-shading/rim-light + 6 đạo cụ + lip-sync 30fps), xuất MP4 và
  tự động dọn media sau khi đăng YouTube ($0 token ảnh, 2 tài khoản Cloudflare miễn phí).
---

# Người Que Giải Mã — Unified 2D Flat Cartoon Flow (Skill duy nhất)

Toàn bộ kênh cố định 1 preset **`stickman_2d_on_3d`** (tên hiển thị: **Người Que Giải Mã (2D Cartoon)**; giữ key cũ để tương thích ngược dữ liệu). **Không dùng nền 3D photorealistic/Pixar nữa** — toàn bộ bối cảnh là **2D vector cartoon phẳng (cel-shaded)** đồng bộ nét mực với nhân vật.

## 1. Nhân vật thương hiệu cố định (`brand_mascot`)
Tự động khóa làm nhân vật đầu tiên trong `character_profiles` và `stickman_cast` (`script_generator.py`):
- `id`: `"nguoi_que_giai_ma"` | `name`: `"Người Que Giải Mã"`
- Đầu tròn trắng tinh, nét mực biến thiên độ dày (+28% phía đáy), cel-shadow & rim light theo ánh sáng cảnh (`cardshade`).
- `outfit_type`: `"hoodie"` | `outfit_color`: `"#F97316"` (áo hoodie cam sáng)
- `headgear`: `"glasses"` (kính tròn gọng đen có gọng thái dương)
- Vai phụ (nếu có): khác màu áo & khác phụ kiện để phân biệt ngay trong 1 giây.

## 2. Luật bối cảnh 2D phẳng & khóa mặt sàn
1. **4 góc máy (`shot_type`):**
   - `wide_world` (nhân vật 26%–32%, mặc định `ground_level_ratio = 0.800`)
   - `medium_scene` (nhân vật 35%–42%, mặc định `ground_level_ratio = 0.805`)
   - `close_reaction` (nhân vật 48%–55%, mặc định `ground_level_ratio = 0.785`, nền mờ nhẹ)
   - `macro_object_only` (cận cảnh vật thể/cơ chế 2D → **BẮT BUỘC `stickman_overlay: []`**)
2. **Vùng an toàn phụ đề (`MarginV = 360`):**
   - Chân nhân vật kẹp an toàn `y <= 0.810` (`1555px < 1560px`) — đặt **vững trên vỉa hè/sàn nhà thật**, không lơ lửng và không bị phụ đề che.
3. **Bối cảnh nhất quán (`location_bible`):** 2–3 địa điểm 2D gắn sát chủ đề (`id`, `name`, `environment`, `lighting`, `palette_notes`).
4. **Cấm chữ rác & 3D lạc quẻ (`negative_prompt`):**
   - Chặn `3D render, photorealistic, neon cyberpunk, magenta lighting, signage, storefront lettering, readable words, people, characters, stick figure, watermark, logo`.
5. **Ánh sáng (`scene_mood_light`):** `daylight` | `warm_indoor` | `cool_tech_clean` | `dramatic_dusk` (tự động nhuộm nhẹ màu áo + rim light + bóng tiếp đất định hướng).

## 3. Diễn xuất, Đạo cụ & Dàn nhân vật phụ (học từ 7 video Ricks Clips — 66M view)
- `expression` (11): `neutral` | `smug` | `suspicious` | `angry_purple` | `shocked` | `sweating` | `happy` | `wink` | `cold_bot` | `grit_teeth` | `bliss_smile`
- `pose` (10): `standing` | `sitting` | `pointing_up` | `pointing_side` | `pushing` | `celebrating` | `panicking` | `leaning` | `lying_down` | `faceplant`
- `outfit_type` (8): `hoodie` | `vest` | `uniform` | `suit` | `tshirt` | `open_jacket` | `apron` | `fancy_vest`
- `headgear` (16): `none` | `security_cap` | `antenna` | `glasses` | `engineer_hat` | `top_hat` | `cowboy_hat` | `bowler_hat` | `chef_hat` | `captain_cap` | `pirate_hat` | `bandana` | `short_hair` | `ponytail` | `headphones` | `iron_helmet`
- `facial_hair` (5): `none` | `mustache` | `handlebar` | `beard` | `stubble`
- `prop` (7, gắn tay phải): `none` | `magnifier` | `bulb` | `phone` | `pointer_stick` | `book` | `coffee`
- `scene_mood_light` (5): `daylight` → `warm_indoor` → `dramatic_dusk` → `night_blue` → quay về ánh sáng `hook` (`cool_tech_clean` cho cảnh công nghệ)
- `camera_angle` (6): `wide` | `medium` | `close_up` | `low_angle` | `over_shoulder` | `window_frame`
- **Nhịp vàng 50/25/25:** ~50% cảnh nhân vật / ~25% `macro_object_only` (cảnh cận đồ vật/cơ chế 2D thật — **cấm dùng `whiteboard_sketch` placeholder có chữ cứng "Kết quả"**) / ~25% `close_reaction` (tự động `bokeh blur` nền + `shock_burst`).
- **Chuyển cảnh Shorts sắc nét:** mặc định **`transition: "cut"`** (hard cut bằng `concat`, không dùng `cross-fade` mờ chồng đè mặt).
- **Khóa vật lý & chống lộ watermark:** ưu tiên `standing` / `leaning` / `pointing_side` (tránh `sitting` lơ lửng khi nền không có ghế khớp), `ground_level_ratio = 0.80`, và tự động **scale `107%` + crop tâm** cho clip Google Flow/Gemini dọc để đẩy logo ngôi sao góc dưới phải ra ngoài khung.
- **Phụ đề con số:** luôn viết **chữ** trong `narration` (để TTS đọc chuẩn) và viết **số gọn** trong `subtitle_text` (ví dụ: `12.000 hộp bánh`, `chỉ 25 xu`, `1.000.000+ dặm bay`).
- **Chiều sâu nhóm:** khi có 2 nhân vật, vai phụ phía sau tự thu nhỏ còn ~82%.
- **Tự động trong `stickman_animator.py` (30fps):** parallax 2.5D, chớp mắt, **lip-sync theo `word_timestamps` (~6 Hz)**, nhịp thở nhẹ, `bokeh` nền cận cảnh, `shock_burst` cho `shocked`/`grit_teeth`/`angry_purple`, tự chọn `reaction_icon` và né đạo cụ giơ cao.

## 4. Pipeline vận hành gọn nhẹ (`$0` ảnh & giọng)
1. **Tạo kịch bản:** `script_generator.py` (chỉ dùng `gemini-3.5-flash-lite`, retry tối đa 2 lần, prompt gọn, cấm `whiteboard_sketch`, tự bật BGM CC0 `-25 dB` + `cut` transitions) → tự chuyển thẳng sang `/projects/<slug>`.
2. **Tạo nền 2D:** `AutoImageAdapter` (`Cloudflare Account 1 → Account 2 → Pollinations(keyed) → AIHorde`, **20.000 neurons/ngày miễn phí**). Ghép lại biểu cảm/tư thế/đạo cụ tức thì **`$0`**.
3. **Xuất video MP4:** `render_short.py` (giọng **VieNeu-TTS v3 Turbo** offline `$0` — mặc định **`vieneu:Thiện Minh`** nam miền Bắc kể chuyện, tốc độ `+12%` + hậu kỳ **EQ trầm/sáng + compressor**; BGM `bgm/upbeat_quirky.mp3` → `bgm/emotional_warm.mp3` ở `-25 dB` tự ducking, không fade-out đuôi để loop mượt, **Comedy Silence `0.5s`** khi `sfx: "comic_cut"`, `MarginV=360`, crop `107%` clip Flow dọc, 1080×1920 30fps).
4. **Đăng YouTube & tự dọn bộ nhớ:** Sau khi YouTube xác nhận `UPLOADED` (`youtube_video_id`), `cleanup_uploaded_project_media()` giữ gọn `scenes/*_bg.png` cho sửa nhanh `$0` (dọn sau 7 ngày `public`) và xóa `output*.mp4` + `.build_tmp/`, đồng thời tự đăng bình luận đầu ($0 AI) khi video công khai.

Xem mẫu JSON chuẩn tại [references/prompt_blueprint.md](references/prompt_blueprint.md).
