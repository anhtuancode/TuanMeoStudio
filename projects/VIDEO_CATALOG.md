# Kho Video Shorts — TuanMeoStudio

Danh mục đồng bộ toàn bộ các tập Shorts `1080×1920 @ 30fps` (`$0` local: Edge TTS + Pillow/FFmpeg 2D).  
Mọi tập đều có thể mở chỉnh sửa trực tiếp qua giao diện web (`api/` + `web/`) hoặc sửa `project.json` rồi render lại:

```bash
python engine/render_short.py projects/<slug>/project.json
```

> `api/routes/projects.py` ưu tiên `output.mp4` → `output_vi.mp4` → file `video_*_vN.mp4` mới nhất để bản clone từ GitHub vẫn xem trước được ngay trên kho video.

## 1. Các tập mới nhất (đạt chuẩn `100/100`)

| # | Slug | Tiêu đề | File cuối (Git) | Thời lượng | Nhạc nền | Thẻ đồ họa chính | Điểm QA |
| :-: | :--- | :--- | :--- | :-: | :--- | :--- | :-: |
| 1 | `am_thanh_gia_100_nam` | Tiếng chụp ảnh điện thoại & đóng cửa xe hơi đều là hàng giả? | `video_am_thanh_gia_v3.mp4` | `37.60s` | `emotional_warm.mp3` | `waveform_compare`, `badge_callout`, `strike_reveal`, `checklist` | `100/100` |
| 2 | `thanh_loading_gia` | Vì sao app cố tình chạy thanh loading giả? | `video_loading_v2.mp4` | `36.30s` | `upbeat_quirky.mp3` | `loading_race`, `badge_callout`, `strike_reveal`, `checklist` | `100/100` |
| 3 | `dieu_hoa_16_do` | Bấm điều hòa 16°C không làm phòng lạnh nhanh hơn 25°C | `video_dieu_hoa_v1.mp4` | `37.77s` | `dark_suspense.mp3` | `thermostat_race`, `stat_callout`, `strike_reveal`, `checklist` | `100/100` |
| 4 | `guong_dao_trai_phai` | Vì sao gương đảo trái–phải nhưng không đảo trên–dưới? | `video_guong_v2.mp4` | `35.57s` | `dark_suspense.mp3` | `axis_flip_diagram`, `badge_callout`, `strike_reveal` | `100/100` |
| 5 | `thu_thach_nhin_ngap` | Thử thách 30 giây: Video này cố tình làm bạn ngáp | `video_nhin_ngap_v2.mp4` | `34.33s` | `emotional_warm.mp3` | `countdown_challenge`, `badge_callout`, `strike_reveal`, `checklist` | `100/100` |
| 6 | `ghe_cong_vien_dau_lung` | Vì sao ghế công viên, sân bay cố tình làm đau lưng? | `video_ghe_v4.mp4` | `38.40s` | `upbeat_quirky.mp3` | `number_counter`, `stat_callout`, `bar_chart`, `strike_reveal` | `100/100` |
| 7 | `nghich_ly_braess_ket_xe` | Nghịch lý Braess — xây thêm đường lại kẹt xe hơn | `video_braess_v2.mp4` | `36.87s` | `dark_suspense.mp3` | `compare`, `diagram`, `bar_chart`, `badge_callout` | `100/100` |
| 8 | `bay_dao_cao_may_in` | Bẫy máy in — mô hình Dao cạo & Lưỡi dao | `video_may_in_v4.mp4` | `34.83s` | `dark_suspense.mp3` | `compare`, `bar_chart`, `diagram`, `strike_reveal`, `checklist` | `100/100` |

## 2. Các tập đầu (đã lưu sẵn trong `projects/`)

- `luot_5_phut_1h_sang` — Lướt "5 phút" lúc 1h sáng (`project.json`, `audio/`, `scenes/`)
- `huy_gia_han_dung_thu` — Nút "Hủy gia hạn" luôn khó hơn nút "Dùng thử" (`project.json`, `audio/`, `scenes/`)

## 3. Kho background & thẻ đồ họa dùng lại (`$0` local)

- **30 nền cơ bản (`LOCATIONS_30`)** + **64 nền 3 lớp tông lạnh theo tập** (`EPISODE_LOCATIONS`, `BRAESS_LOCATIONS`, `HOSTILE_ARCH_LOCATIONS`, `FAKE_SOUND_LOCATIONS`, `LOADING_FAKE_LOCATIONS`, `AC_MYTH_LOCATIONS`, `MIRROR_OPTICS_LOCATIONS`, `YAWN_CHALLENGE_LOCATIONS`) = **94 nền** trong `engine/locations_2d.py` & `engine/locations_pack_b.py` (mở qua API `/api/library/assets/catalog` → trường `locations` & `episode_locations`).
- **Template thẻ động (`engine/card_animator_2d.py`):** `compare`, `bar_chart`, `checklist`, `diagram`, `price_compare_3`, `badge_callout`, `strike_reveal`, `number_counter`, `stat_callout`, `waveform_compare`, `loading_race`, `thermostat_race`, `axis_flip_diagram`, `countdown_challenge`.
- **Foley SFX mới (`assets/audio/sfx_cc0/`):** `camera_shutter.wav`, `car_door_thud.wav`, `engine_rev_soft.wav`.
