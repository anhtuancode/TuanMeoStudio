# Người Que Giải Mã — Blueprint Nền 2D Flat Cartoon

## 1. Mẫu `location_bible` (2–3 bối cảnh 2D nhất quán)
```json
[
  {
    "id": "loc_street",
    "name": "Phố sáng sủa & tiệm cà phê",
    "environment": "Clean flat 2D vector cartoon city sidewalk with simple pastel storefront, trees and blue sky with fluffy clouds",
    "lighting": "crisp bright natural daylight, flat cel-shaded colors",
    "palette_notes": "sky blue, soft green trees, warm beige wall, grey flat sidewalk"
  },
  {
    "id": "loc_room",
    "name": "Phòng làm việc ấm cúng",
    "environment": "Clean flat 2D vector cartoon home study room, cream wall, window with golden rays, wooden desk and oak floor",
    "lighting": "warm cozy sunlit indoor lighting",
    "palette_notes": "cream wall, honey oak floor, soft amber sunlight"
  }
]
```

## 2. Mẫu `stickman_cast` (Khóa cứng nhân vật thương hiệu)
```json
[
  { "id": "nguoi_que_giai_ma", "outfit_type": "hoodie", "outfit_color": "#F97316", "headgear": "glasses" },
  { "id": "nhan_vat_phu", "outfit_type": "suit", "outfit_color": "#0EA5E9", "headgear": "top_hat" }
]
```

## 3. Mẫu cảnh chuẩn (nhân vật đứng sát mặt sàn `0.785–0.805`)
```json
{
  "id": "scene_01",
  "phase": "hook",
  "location_id": "loc_street",
  "shot_type": "wide_world",
  "scene_mood_light": "daylight",
  "ground_level_ratio": 0.800,
  "image_prompt": "Clean flat 2D vector cartoon animation background of a sunny city sidewalk with simple cozy storefront, soft pastel blue sky, flat horizontal sidewalk occupying the lower quarter, eye-level straight-on perspective, empty background only, zero people, no signage, no readable text, vertical 9:16 portrait.",
  "stickman_overlay": [
    {
      "character_id": "nguoi_que_giai_ma",
      "expression": "happy",
      "pose": "pointing_side",
      "prop": "magnifier",
      "position": "center",
      "facing": "right",
      "scale": 0.88
    }
  ]
}
```
- Cảnh cận vật thể (`macro_object_only`): đặt `stickman_overlay: []`.
- Sau khi `UPLOADED` lên YouTube: giữ nguyên `project.json`, tự xóa `scenes/*`, `.build_tmp/` và `output*.mp4`.
