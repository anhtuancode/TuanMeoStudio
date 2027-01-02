"""Procedural 2D layered location library: 30 unique locations x 6 views x 3 lighting variants = 540 combos.

Zero external API cost ($0). Full-bleed native 1080x1920 with cool/contrasting
depth-of-field palettes (never solid orange/red walls behind the orange hoodie mascot).
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from stickman_layout import CANVAS_HEIGHT, CANVAS_WIDTH

VIEWS_6: tuple[str, ...] = (
    "exterior",
    "wide",
    "counter_or_desk",
    "over_shoulder",
    "top_down",
    "window_side",
)

LIGHTINGS_3: tuple[str, ...] = ("day", "night", "cool_studio")


@dataclass(frozen=True)
class LocationSpec:
    id: str
    theme: str
    motif: str
    accent_hex: str
    floor_hex: str
    wall_hex: str
    label_vi: str = ""
    tags_vi: str = ""


LOCATIONS_30: tuple[LocationSpec, ...] = (
    # Mua sắm (3)
    LocationSpec("supermarket", "shopping", "shelves", "#14b8a6", "#334155", "#1e3a4c", "Siêu thị", "siêu thị mua sắm kệ hàng giảm giá giỏ"),
    LocationSpec("convenience_store", "shopping", "cooler", "#38bdf8", "#3b4d5f", "#1a3b52", "Cửa hàng tiện lợi", "tiện lợi tủ mát nước ngọt 24h"),
    LocationSpec("shopping_mall", "shopping", "mall", "#22d3ee", "#475569", "#1e2f46", "Trung tâm thương mại", "trung tâm thương mại thang cuốn"),
    # Tài chính (3)
    LocationSpec("bank", "finance", "bank", "#10b981", "#334155", "#16353a", "Ngân hàng", "ngân hàng quầy giao dịch tiền thẻ tín dụng"),
    LocationSpec("atm_booth", "finance", "atm", "#38bdf8", "#1e293b", "#132c44", "Cây ATM", "atm rút tiền quét mã thẻ"),
    LocationSpec("trading_desk", "finance", "trading", "#2dd4bf", "#1f2937", "#0f2437", "Bàn giao dịch", "chứng khoán đầu tư biểu đồ nến"),
    # Công sở (3)
    LocationSpec("office_open", "office", "desk", "#14b8a6", "#425866", "#1d3d4a", "Văn phòng mở", "văn phòng công sở đồng nghiệp bàn làm việc"),
    LocationSpec("meeting_room", "office", "meeting", "#22d3ee", "#3c5261", "#173342", "Phòng họp", "phòng họp sếp thuyết trình lịch"),
    LocationSpec("boss_office", "office", "window_city", "#0ea5e9", "#2f3f52", "#14273c", "Phòng sếp", "phòng sếp cửa kính lương thưởng"),
    # Ăn uống (3)
    LocationSpec("cafe", "food", "cafe", "#2dd4bf", "#4b3f3c", "#1f3a3f", "Quán cà phê", "cà phê cafe quán đồ uống quầy"),
    LocationSpec("restaurant", "food", "restaurant", "#34d399", "#374151", "#1a343b", "Nhà hàng", "nhà hàng ăn uống bàn tiệc hóa đơn"),
    LocationSpec("street_eatery", "food", "eatery", "#22d3ee", "#475569", "#1d3647", "Quán ăn vỉa hè", "quán ăn vỉa hè mái hiên đèn lồng"),
    # Gia đình (3)
    LocationSpec("living_room", "home", "living", "#38bdf8", "#485665", "#1c3347", "Phòng khách", "phòng khách sofa nhà freeship điện thoại"),
    LocationSpec("bedroom", "home", "bed", "#818cf8", "#364155", "#182442", "Phòng ngủ", "phòng ngủ giường khuya thức đêm"),
    LocationSpec("kitchen", "home", "kitchen", "#2dd4bf", "#435361", "#1b3944", "Nhà bếp", "nhà bếp nấu ăn tủ bếp"),
    # Giao thông (4)
    LocationSpec("city_street", "transport", "street", "#38bdf8", "#334155", "#152b42", "Đường phố", "đường phố shipper giao hàng đèn đường"),
    LocationSpec("car_interior", "transport", "car", "#22d3ee", "#1e293b", "#112236", "Trong ô tô", "ô tô lái xe vô lăng kính chắn gió"),
    LocationSpec("bus_interior", "transport", "bus", "#14b8a6", "#2f3e4e", "#173140", "Trên xe buýt", "xe buýt công cộng tay vịn cửa sổ"),
    LocationSpec("airport", "transport", "airport", "#60a5fa", "#3d4c5c", "#142b44", "Sân bay", "sân bay bảng chuyến bay du lịch"),
    # Công nghệ (2)
    LocationSpec("computer_room", "tech", "pc", "#22d3ee", "#1e293b", "#0e2238", "Phòng máy tính", "máy tính code ai laptop công nghệ"),
    LocationSpec("data_center", "tech", "datacenter", "#10b981", "#162030", "#0b192c", "Trung tâm dữ liệu", "server dữ liệu mạng cloud ai"),
    # Giáo dục (2)
    LocationSpec("classroom", "education", "classroom", "#34d399", "#465564", "#1b3b42", "Lớp học", "lớp học bảng xanh học tập bài giảng"),
    LocationSpec("library", "education", "library", "#60a5fa", "#3e4c5a", "#192d42", "Thư viện", "thư viện sách đọc đèn bàn"),
    # Y tế (2)
    LocationSpec("clinic", "medical", "clinic", "#2dd4bf", "#4c5d6b", "#1b4049", "Phòng khám", "phòng khám bác sĩ sức khỏe thuốc"),
    LocationSpec("hospital_hall", "medical", "hospital", "#38bdf8", "#435666", "#163547", "Hành lang bệnh viện", "bệnh viện hành lang cấp cứu"),
    # Tâm lý (2)
    LocationSpec("mind_void", "psychology", "mind", "#38bdf8", "#0d1a2d", "#0b1628", "Không gian tâm lý", "tâm lý não bộ suy nghĩ trừu tượng"),
    LocationSpec("inner_stage", "psychology", "stage", "#22d3ee", "#11243a", "#0e1e33", "Sân khấu nội tâm", "nội tâm rạp hát đèn rọi cảm xúc"),
    # Khoa học (2)
    LocationSpec("science_lab", "science", "lab", "#2dd4bf", "#2e414f", "#12323d", "Phòng thí nghiệm", "thí nghiệm khoa học bình tam giác"),
    LocationSpec("factory_floor", "science", "factory", "#38bdf8", "#2d3748", "#172536", "Nhà máy", "nhà máy sản xuất băng chuyền công nghiệp"),
    # Đời sống (1)
    LocationSpec("city_park", "life", "trees", "#34d399", "#284c47", "#153642", "Công viên", "công viên cây xanh đời sống chạy bộ"),
)

LOCATIONS_BY_ID: dict[str, LocationSpec] = {loc.id: loc for loc in LOCATIONS_30}
assert len(LOCATIONS_30) == 30, f"Expected 30 locations, got {len(LOCATIONS_30)}"

_MEDICAL_LOCATIONS = frozenset({"clinic", "hospital_hall"})
_MEDICAL_KEYWORDS = (
    "bác sĩ", "bac si", "bệnh viện", "benh vien", "thuốc", "thuoc",
    "sức khỏe", "suc khoe", "y tế", "y te", "phòng khám", "phong kham",
    "cấp cứu", "cap cuu", "khám bệnh", "bệnh nhân", "viện phí", "doctor", "hospital", "clinic",
)


def sanitize_location_for_script(location_id: str, script_text: str) -> str:
    """Ban hospital/clinic cross backgrounds from non-medical scripts (remap to clean cool 'library')."""
    lid = str(location_id or "").strip().lower()
    if lid in _MEDICAL_LOCATIONS:
        txt = str(script_text or "").casefold()
        if not any(kw in txt for kw in _MEDICAL_KEYWORDS):
            return "library"
    return lid

TOTAL_COMBINATIONS = len(LOCATIONS_30) * len(VIEWS_6) * len(LIGHTINGS_3)
assert TOTAL_COMBINATIONS == 540


def catalog_locations() -> list[dict[str, Any]]:
    return [
        {
            "id": loc.id,
            "theme": loc.theme,
            "label_vi": loc.label_vi or loc.id,
            "tags_vi": loc.tags_vi,
            "accent_hex": loc.accent_hex,
        }
        for loc in LOCATIONS_30
    ]


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    s = value.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    u = max(0.0, min(1.0, float(t)))
    return (
        int(round(a[0] + (b[0] - a[0]) * u)),
        int(round(a[1] + (b[1] - a[1]) * u)),
        int(round(a[2] + (b[2] - a[2]) * u)),
    )


def _lighting_palette(spec: LocationSpec, lighting: str) -> dict[str, tuple[int, int, int]]:
    wall = _hex_to_rgb(spec.wall_hex)
    floor = _hex_to_rgb(spec.floor_hex)
    accent = _hex_to_rgb(spec.accent_hex)
    if lighting == "day":
        top = _mix(wall, (36, 68, 96), 0.35)
        bot = _mix(wall, (18, 42, 62), 0.25)
        floor_c = _mix(floor, (74, 96, 114), 0.22)
        window_c = (156, 214, 236)
    elif lighting == "night":
        top = _mix(wall, (6, 12, 26), 0.58)
        bot = _mix(wall, (10, 20, 38), 0.42)
        floor_c = _mix(floor, (12, 18, 30), 0.52)
        window_c = (28, 54, 88)
    else:  # cool_studio
        top = _mix(wall, (16, 36, 58), 0.30)
        bot = _mix(wall, (24, 52, 74), 0.20)
        floor_c = _mix(floor, (38, 56, 74), 0.20)
        window_c = _mix(accent, (180, 228, 240), 0.45)
    return {"top": top, "bot": bot, "floor": floor_c, "accent": accent, "window": window_c}


def _gradient_canvas(width: int, height: int, top: tuple[int, int, int], bot: tuple[int, int, int]) -> Image.Image:
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    t = np.array(top, dtype=np.float32)[None, None, :]
    b = np.array(bot, dtype=np.float32)[None, None, :]
    arr = t * (1.0 - y) + b * y
    arr = np.broadcast_to(arr, (height, width, 3)).copy()
    xs = np.linspace(-1.0, 1.0, width, dtype=np.float32)[None, :, None]
    ys = np.linspace(-1.0, 1.0, height, dtype=np.float32)[:, None, None]
    vig = 1.0 - 0.16 * np.clip(xs * xs * 0.75 + ys * ys * 0.55, 0.0, 1.2)
    arr = np.clip(arr * vig, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


def _draw_light_cone(overlay: ImageDraw.ImageDraw, top_x: float, top_y: float, bot_w: float, bot_y: float, rgb: tuple[int, int, int], alpha: int = 44) -> None:
    overlay.polygon(
        [(top_x - 22, top_y), (top_x + 22, top_y), (top_x + bot_w / 2, bot_y), (top_x - bot_w / 2, bot_y)],
        fill=(rgb[0], rgb[1], rgb[2], alpha),
    )


def _draw_motif(draw: ImageDraw.ImageDraw, spec: LocationSpec, view: str, pal: dict[str, tuple[int, int, int]], w: int, h: int, glow_draw: ImageDraw.ImageDraw | None = None) -> None:
    ink = (15, 28, 44)
    acc = pal["accent"]
    win = pal["window"]
    warm = (254, 240, 138)
    # Layer 3 ground line aligned strictly to ground_level_ratio (78%..81%)
    horizon = int(h * (0.48 if view == "top_down" else 0.79))
    prop_bot = int(h * 0.788)
    shift_x = {
        "exterior": 0, "wide": 0, "counter_or_desk": -int(w * 0.06),
        "over_shoulder": int(w * 0.08), "top_down": 0, "window_side": int(w * 0.10),
    }.get(view, 0)

    if view == "top_down":
        step = max(40, w // 9)
        line_c = _mix(pal["floor"], acc, 0.25)
        for x in range(0, w + step, step):
            draw.line((x, 0, x, h), fill=line_c, width=2)
        for y in range(0, h + step, step):
            draw.line((0, y, w, y), fill=line_c, width=2)
        draw.rounded_rectangle((int(w * 0.12), int(h * 0.14), int(w * 0.88), int(h * 0.64)),
                               radius=32, fill=_mix(pal["top"], acc, 0.16), outline=ink, width=4)
        return

    lid = spec.id
    # Subtle wall molding wainscoting / ceiling trim below top 10%
    trim_c = _mix(pal["top"], (226, 232, 240), 0.14)
    if lid not in {"city_street", "city_park", "mind_void", "inner_stage"}:
        draw.line((0, int(h * 0.66), w, int(h * 0.66)), fill=trim_c, width=3)

    # 100% unique 3-layer storytelling silhouette per location (kept clear of top 10% letterbox band)
    if lid == "supermarket":
        draw.line((int(w * 0.24), int(h * 0.11), int(w * 0.24), int(h * 0.16)), fill=ink, width=3)
        draw.line((int(w * 0.76), int(h * 0.11), int(w * 0.76), int(h * 0.16)), fill=ink, width=3)
        draw.rounded_rectangle((int(w * 0.18), int(h * 0.15), int(w * 0.82), int(h * 0.22)), radius=10, fill=acc, outline=ink, width=4)
        if glow_draw:
            for lx in (0.28, 0.72):
                _draw_light_cone(glow_draw, w * lx, h * 0.12, w * 0.36, h * 0.66, (224, 242, 254), 30)
        for row in range(3):
            ry = int(h * (0.31 + row * 0.11))
            draw.rectangle((int(w * 0.08), ry, int(w * 0.92), ry + int(h * 0.018)), fill=ink)
            for col in range(5):
                bx = int(w * (0.11 + col * 0.16))
                bh = int(h * 0.062)
                c = _mix(acc, (226, 232, 240), (col + row) % 3 * 0.28)
                draw.rounded_rectangle((bx, ry - bh, bx + int(w * 0.12), ry), radius=6, fill=c, outline=ink, width=3)
                draw.rectangle((bx + 6, ry + 2, bx + 26, ry + 12), fill=(250, 204, 21))
    elif lid == "convenience_store":
        draw.rectangle((int(w * 0.08), int(h * 0.15), int(w * 0.92), int(h * 0.18)), fill=(56, 189, 248))
        if glow_draw:
            glow_draw.rounded_rectangle((int(w * 0.08), int(h * 0.15), int(w * 0.92), int(h * 0.50)), radius=16, fill=(56, 189, 248, 34))
        for di in range(3):
            dx0 = int(w * (0.10 + di * 0.27))
            draw.rounded_rectangle((dx0, int(h * 0.21), dx0 + int(w * 0.24), int(h * 0.50)), radius=10, fill=_mix(win, pal["top"], 0.45), outline=ink, width=5)
            for r in range(3):
                ry = int(h * (0.28 + r * 0.075))
                draw.line((dx0 + 8, ry, dx0 + int(w * 0.24) - 8, ry), fill=ink, width=3)
                draw.rectangle((dx0 + 18, ry - 18, dx0 + 34, ry - 2), fill=(52, 211, 153))
                draw.rectangle((dx0 + 44, ry - 22, dx0 + 60, ry - 2), fill=(96, 165, 250))
        draw.rectangle((int(w * 0.08), int(h * 0.52), int(w * 0.92), int(h * 0.66)), fill=(51, 65, 85), outline=ink, width=4)
    elif lid == "shopping_mall":
        draw.arc((int(w * 0.14), int(h * 0.11), int(w * 0.86), int(h * 0.44)), 180, 360, fill=_mix(win, pal["top"], 0.35), width=12)
        for lv in (0.31, 0.45):
            draw.rectangle((0, int(h * lv), w, int(h * (lv + 0.04))), fill=_mix(pal["top"], (203, 213, 225), 0.30), outline=ink, width=4)
        draw.line((int(w * 0.22), int(h * 0.65), int(w * 0.72), int(h * 0.33)), fill=acc, width=12)
    elif lid == "bank":
        for px in (0.14, 0.36, 0.64, 0.86):
            draw.rectangle((int(w * px) - 18, int(h * 0.12), int(w * px) + 18, int(h * 0.66)), fill=_mix(pal["top"], (203, 213, 225), 0.35), outline=ink, width=4)
        draw.rounded_rectangle((int(w * 0.12), int(h * 0.42), int(w * 0.88), int(h * 0.66)), radius=12, fill=_mix(acc, (15, 23, 42), 0.5), outline=ink, width=5)
        draw.rectangle((int(w * 0.22), int(h * 0.22), int(w * 0.78), int(h * 0.39)), fill=_mix(win, acc, 0.3), outline=ink, width=4)
    elif lid == "atm_booth":
        draw.rounded_rectangle((int(w * 0.20), int(h * 0.14), int(w * 0.80), int(h * 0.66)), radius=24, fill=_mix(pal["top"], (51, 65, 85), 0.5), outline=ink, width=6)
        draw.rounded_rectangle((int(w * 0.28), int(h * 0.20), int(w * 0.72), int(h * 0.38)), radius=14, fill=(56, 189, 248), outline=ink, width=4)
        if glow_draw:
            glow_draw.ellipse((int(w * 0.20), int(h * 0.14), int(w * 0.80), int(h * 0.48)), fill=(56, 189, 248, 42))
        for r in range(3):
            for c in range(3):
                bx = int(w * (0.35 + c * 0.11))
                by = int(h * (0.43 + r * 0.04))
                draw.rectangle((bx, by, bx + int(w * 0.08), by + int(h * 0.028)), fill=(203, 213, 225), outline=ink, width=2)
    elif lid == "trading_desk":
        draw.rounded_rectangle((int(w * 0.08), int(h * 0.18), int(w * 0.92), int(h * 0.46)), radius=16, fill=(10, 18, 30), outline=acc, width=5)
        candles = [(0.16, 0.36, 0.28, True), (0.27, 0.32, 0.39, False), (0.38, 0.38, 0.26, True),
                   (0.49, 0.30, 0.22, True), (0.60, 0.24, 0.33, False), (0.71, 0.34, 0.21, True), (0.82, 0.25, 0.19, True)]
        for xf, y0f, y1f, up in candles:
            col = (16, 185, 129) if up else (244, 63, 94)
            cx = int(w * xf)
            top_y, bot_y = int(h * min(y0f, y1f)), int(h * max(y0f, y1f))
            draw.line((cx, top_y - 16, cx, bot_y + 16), fill=col, width=3)
            draw.rectangle((cx - 12, top_y, cx + 12, bot_y), fill=col)
        draw.rectangle((int(w * 0.14), int(h * 0.50), int(w * 0.86), int(h * 0.66)), fill=(30, 41, 59), outline=ink, width=4)
    elif lid == "office_open":
        # Ceiling LED strips + large glass window with distant skyline + workstation desk + potted plant + wall clock
        if glow_draw:
            for lx in (0.28, 0.72):
                _draw_light_cone(glow_draw, w * lx, h * 0.12, w * 0.38, h * 0.66, (186, 230, 253), 32)
        draw.rounded_rectangle((int(w * 0.22), int(h * 0.115), int(w * 0.42), int(h * 0.13)), radius=4, fill=(224, 242, 254))
        draw.rounded_rectangle((int(w * 0.58), int(h * 0.115), int(w * 0.78), int(h * 0.13)), radius=4, fill=(224, 242, 254))
        # Large panoramic window with muted skyline
        wx0, wy0, wx1, wy1 = int(w * 0.08) + shift_x, int(h * 0.18), int(w * 0.66) + shift_x, int(h * 0.46)
        draw.rounded_rectangle((wx0, wy0, wx1, wy1), radius=14, fill=_mix(win, pal["top"], 0.35), outline=ink, width=6)
        for i in range(5):
            bx = wx0 + 14 + i * int((wx1 - wx0 - 28) / 5)
            bh = int((wy1 - wy0) * (0.34 + ((i * 29) % 38) / 100.0))
            draw.rectangle((bx, wy1 - bh, bx + int((wx1 - wx0 - 40) / 5) - 6, wy1 - 4), fill=_mix(pal["top"], (30, 58, 92), 0.55))
        draw.line(((wx0 + wx1) // 2, wy0, (wx0 + wx1) // 2, wy1), fill=ink, width=5)
        # Wall clock
        cx_c, cy_c, r_c = int(w * 0.80), int(h * 0.24), int(w * 0.068)
        draw.ellipse((cx_c - r_c, cy_c - r_c, cx_c + r_c, cy_c + r_c), fill=(241, 245, 249), outline=ink, width=4)
        draw.line((cx_c, cy_c, cx_c, cy_c - int(r_c * 0.60)), fill=ink, width=3)
        draw.line((cx_c, cy_c, cx_c + int(r_c * 0.52), cy_c), fill=(239, 68, 68), width=3)
        # Office workstation + dual monitors silhouette + potted plant
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.48), int(w * 0.42), int(h * 0.58)), radius=6, fill=(15, 23, 42), outline=acc, width=4)
        draw.rectangle((int(w * 0.27), int(h * 0.58), int(w * 0.31), int(h * 0.61)), fill=(100, 116, 139))
        draw.rectangle((int(w * 0.08), int(h * 0.60), int(w * 0.68), int(h * 0.66)), fill=(51, 65, 85), outline=ink, width=4)
        # Potted plant on right side
        px_p, py_p = int(w * 0.84), int(h * 0.62)
        draw.polygon([(px_p - 26, py_p), (px_p + 26, py_p), (px_p + 20, prop_bot - int(h * 0.11)), (px_p - 20, prop_bot - int(h * 0.11))], fill=(180, 83, 9), outline=ink, width=4)
        for ox, oy, rr in ((-22, -26, 26), (18, -28, 24), (0, -48, 28)):
            draw.ellipse((px_p + ox - rr, py_p + oy - rr, px_p + ox + rr, py_p + oy + rr), fill=(16, 185, 129), outline=ink, width=3)
    elif lid == "meeting_room":
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.45, h * 0.12, w * 0.65, h * 0.60, (186, 230, 253), 26)
        draw.rounded_rectangle((int(w * 0.10) + shift_x, int(h * 0.18), int(w * 0.78) + shift_x, int(h * 0.44)), radius=14, fill=(15, 36, 48), outline=acc, width=5)
        for i, hf in enumerate((0.08, 0.15, 0.11, 0.19)):
            bx = int(w * (0.18 + i * 0.14)) + shift_x
            by1 = int(h * 0.40)
            draw.rectangle((bx, by1 - int(h * hf), bx + int(w * 0.08), by1), fill=acc if i % 2 == 0 else (250, 204, 21))
        cx_c, cy_c = int(w * 0.85), int(h * 0.22)
        r_c = int(w * 0.065)
        draw.ellipse((cx_c - r_c, cy_c - r_c, cx_c + r_c, cy_c + r_c), fill=(241, 245, 249), outline=ink, width=4)
        draw.line((cx_c, cy_c, cx_c, cy_c - int(r_c * 0.65)), fill=ink, width=3)
        draw.line((cx_c, cy_c, cx_c + int(r_c * 0.50), cy_c), fill=(220, 38, 38), width=3)
        draw.rounded_rectangle((int(w * 0.10), int(h * 0.56), int(w * 0.90), int(h * 0.66)), radius=10, fill=(51, 65, 85), outline=ink, width=4)
    elif lid == "boss_office":
        wx0, wx1 = int(w * 0.12), int(w * 0.88)
        wy0, wy1 = int(h * 0.12), int(h * 0.48)
        draw.rounded_rectangle((wx0, wy0, wx1, wy1), radius=16, fill=win, outline=ink, width=6)
        bw = max(36, (wx1 - wx0) // 6)
        for i in range(6):
            bh = int((wy1 - wy0) * (0.30 + ((i * 37) % 45) / 100.0))
            bx0 = wx0 + 8 + i * bw
            draw.rectangle((bx0, wy1 - bh, bx0 + bw - 10, wy1 - 4), fill=_mix(win, pal["top"], 0.55))
        draw.line(((wx0 + wx1) // 2, wy0, (wx0 + wx1) // 2, wy1), fill=ink, width=5)
        draw.rectangle((int(w * 0.20), int(h * 0.54), int(w * 0.80), int(h * 0.66)), fill=(51, 65, 85), outline=ink, width=4)
    elif lid == "cafe":
        for lx in (0.26, 0.50, 0.74):
            draw.line((int(w * lx), int(h * 0.10), int(w * lx), int(h * 0.19)), fill=ink, width=4)
            draw.pieslice((int(w * lx) - 34, int(h * 0.17), int(w * lx) + 34, int(h * 0.24)), 180, 360, fill=(250, 204, 21), outline=ink, width=3)
            if glow_draw:
                _draw_light_cone(glow_draw, w * lx, h * 0.22, w * 0.28, h * 0.62, warm, 38)
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.28), int(w * 0.84), int(h * 0.43)), radius=14, fill=(17, 24, 39), outline=acc, width=5)
        for i in range(3):
            draw.line((int(w * 0.24), int(h * (0.32 + i * 0.038)), int(w * (0.64 + (i % 2) * 0.10)), int(h * (0.32 + i * 0.038))), fill=(226, 232, 240), width=5)
        draw.rectangle((int(w * 0.08), int(h * 0.54), int(w * 0.92), int(h * 0.66)), fill=(92, 64, 51), outline=ink, width=5)
    elif lid == "restaurant":
        # Arched evening windows + warm pendant lamps + glowing cones + dressed dining table with wine glasses & candle
        for wx in (0.12, 0.58):
            draw.rounded_rectangle((int(w * wx), int(h * 0.15), int(w * (wx + 0.30)), int(h * 0.44)), radius=90, fill=_mix(win, (15, 23, 42), 0.35), outline=ink, width=5)
            draw.line((int(w * (wx + 0.15)), int(h * 0.15), int(w * (wx + 0.15)), int(h * 0.44)), fill=ink, width=4)
        for lx in (0.27, 0.50, 0.73):
            draw.line((int(w * lx), int(h * 0.10), int(w * lx), int(h * 0.22)), fill=ink, width=4)
            draw.pieslice((int(w * lx) - 32, int(h * 0.20), int(w * lx) + 32, int(h * 0.27)), 180, 360, fill=(253, 224, 71), outline=ink, width=3)
            if glow_draw:
                _draw_light_cone(glow_draw, w * lx, h * 0.24, w * 0.30, h * 0.68, warm, 42)
        # Dining table draped in crisp cloth + 2 wine glasses + glowing candle
        tx0, tx1, ty0 = int(w * 0.14), int(w * 0.86), int(h * 0.55)
        draw.rounded_rectangle((tx0, ty0, tx1, int(h * 0.67)), radius=14, fill=(226, 232, 240), outline=ink, width=5)
        draw.rectangle((tx0, ty0, tx1, ty0 + 24), fill=(248, 250, 252), outline=ink, width=3)
        # Twin wine glasses
        for gx in (0.32, 0.68):
            cx_g = int(w * gx)
            draw.line((cx_g, ty0 - 4, cx_g, ty0 - 34), fill=(203, 213, 225), width=4)
            draw.line((cx_g - 14, ty0 - 4, cx_g + 14, ty0 - 4), fill=(203, 213, 225), width=4)
            draw.pieslice((cx_g - 14, ty0 - 60, cx_g + 14, ty0 - 28), 0, 180, fill=(190, 24, 93), outline=(226, 232, 240), width=3)
        # Center candle + warm glow
        cx_k = w // 2
        draw.rectangle((cx_k - 7, ty0 - 32, cx_k + 7, ty0), fill=(254, 249, 195), outline=ink, width=2)
        draw.ellipse((cx_k - 6, ty0 - 48, cx_k + 6, ty0 - 30), fill=(250, 204, 21))
        if glow_draw:
            glow_draw.ellipse((cx_k - 55, ty0 - 80, cx_k + 55, ty0 + 18), fill=(250, 204, 21, 56))
    elif lid == "street_eatery":
        for i in range(6):
            ax0 = int(w * (i / 6.0))
            col_a = (20, 184, 166) if i % 2 == 0 else (240, 253, 250)
            draw.rectangle((ax0, int(h * 0.14), ax0 + int(w / 6.0) + 2, int(h * 0.25)), fill=col_a, outline=ink, width=3)
        for lx in (0.22, 0.50, 0.78):
            draw.ellipse((int(w * lx) - 22, int(h * 0.29), int(w * lx) + 22, int(h * 0.36)), fill=(250, 204, 21), outline=ink, width=3)
            if glow_draw:
                glow_draw.ellipse((int(w * lx) - 64, int(h * 0.26), int(w * lx) + 64, int(h * 0.42)), fill=(250, 204, 21, 44))
    elif lid == "living_room":
        # Curtained window + framed wall painting + plush sofa + standing floor lamp + low coffee table
        wx0, wy0, wx1, wy1 = int(w * 0.08), int(h * 0.14), int(w * 0.44), int(h * 0.40)
        draw.rounded_rectangle((wx0, wy0, wx1, wy1), radius=12, fill=win, outline=ink, width=5)
        draw.line(((wx0 + wx1) // 2, wy0, (wx0 + wx1) // 2, wy1), fill=ink, width=4)
        draw.line((wx0, (wy0 + wy1) // 2, wx1, (wy0 + wy1) // 2), fill=ink, width=4)
        # Side curtains
        draw.rectangle((wx0 - 12, wy0 - 6, wx0 + 22, wy1 + 18), fill=(51, 65, 85), outline=ink, width=3)
        draw.rectangle((wx1 - 22, wy0 - 6, wx1 + 12, wy1 + 18), fill=(51, 65, 85), outline=ink, width=3)
        # Framed landscape painting
        px0, py0, px1, py1 = int(w * 0.54), int(h * 0.17), int(w * 0.86), int(h * 0.34)
        draw.rounded_rectangle((px0, py0, px1, py1), radius=8, fill=(241, 245, 249), outline=ink, width=6)
        draw.polygon([(px0 + 10, py1 - 10), (px0 + 66, py0 + 38), (px1 - 10, py1 - 10)], fill=_mix(acc, (30, 58, 92), 0.35))
        draw.ellipse((px1 - 54, py0 + 22, px1 - 26, py0 + 50), fill=(250, 204, 21))
        # Standing floor lamp on right casting warm glow cone
        lx_f = int(w * 0.88)
        draw.line((lx_f, int(h * 0.33), lx_f, int(h * 0.65)), fill=ink, width=7)
        draw.polygon([(lx_f - 36, int(h * 0.34)), (lx_f + 36, int(h * 0.34)), (lx_f + 24, int(h * 0.25)), (lx_f - 24, int(h * 0.25))], fill=(254, 240, 138), outline=ink, width=4)
        if glow_draw:
            _draw_light_cone(glow_draw, lx_f, h * 0.30, w * 0.42, h * 0.72, warm, 48)
        # Plush multi-cushion sofa
        sx0, sx1, sy0, sy1 = int(w * 0.12), int(w * 0.78), int(h * 0.47), int(h * 0.65)
        draw.rounded_rectangle((sx0, sy0, sx1, sy1), radius=24, fill=(45, 78, 108), outline=ink, width=5)
        draw.rounded_rectangle((sx0 - 16, sy0 + 46, sx0 + 24, sy1), radius=14, fill=(36, 62, 88), outline=ink, width=4)
        draw.rounded_rectangle((sx1 - 24, sy0 + 46, sx1 + 16, sy1), radius=14, fill=(36, 62, 88), outline=ink, width=4)
        draw.rounded_rectangle((sx0 + 28, sy0 + 18, (sx0 + sx1) // 2 - 4, sy0 + 82), radius=14, fill=(56, 189, 248), outline=ink, width=3)
        draw.rounded_rectangle(((sx0 + sx1) // 2 + 4, sy0 + 18, sx1 - 28, sy0 + 82), radius=14, fill=(56, 189, 248), outline=ink, width=3)
    elif lid == "bedroom":
        # Night window with crescent moon & stars + headboard + bed with 2 fluffy pillows & folded duvet + bedside lamp
        wx0, wy0, wx1, wy1 = int(w * 0.10), int(h * 0.14), int(w * 0.48), int(h * 0.39)
        draw.rounded_rectangle((wx0, wy0, wx1, wy1), radius=16, fill=(15, 23, 52), outline=ink, width=6)
        mx_c, my_c = wx0 + 70, wy0 + 72
        draw.ellipse((mx_c - 30, my_c - 30, mx_c + 30, my_c + 30), fill=(254, 240, 138))
        draw.ellipse((mx_c - 16, my_c - 34, mx_c + 40, my_c + 22), fill=(15, 23, 52))
        for st_x, st_y in ((0.70, 0.24), (0.82, 0.48), (0.48, 0.62), (0.76, 0.72)):
            sx_p, sy_p = int(wx0 + (wx1 - wx0) * st_x), int(wy0 + (wy1 - wy0) * st_y)
            draw.ellipse((sx_p - 4, sy_p - 4, sx_p + 4, sy_p + 4), fill=(224, 242, 254))
        draw.line(((wx0 + wx1) // 2, wy0, (wx0 + wx1) // 2, wy1), fill=ink, width=5)
        # Wooden headboard + bed + 2 fluffy pillows + duvet blanket
        bx0, bx1, by0, by1 = int(w * 0.08), int(w * 0.72), int(h * 0.44), int(h * 0.66)
        draw.rounded_rectangle((bx0, by0 - 38, bx1, by0 + 28), radius=18, fill=(71, 55, 48), outline=ink, width=5)
        draw.rounded_rectangle((bx0, by0, bx1, by1), radius=18, fill=(226, 232, 240), outline=ink, width=5)
        # 2 fluffy pillows
        draw.rounded_rectangle((bx0 + 18, by0 + 12, bx0 + int((bx1 - bx0) * 0.46), by0 + 70), radius=16, fill=(248, 250, 252), outline=ink, width=4)
        draw.rounded_rectangle((bx0 + int((bx1 - bx0) * 0.52), by0 + 12, bx1 - 18, by0 + 70), radius=16, fill=(248, 250, 252), outline=ink, width=4)
        # Folded indigo duvet
        draw.rounded_rectangle((bx0, by0 + 62, bx1, by1), radius=16, fill=(67, 56, 202), outline=ink, width=5)
        draw.rectangle((bx0 + 4, by0 + 62, bx1 - 4, by0 + 92), fill=(129, 140, 248))
        # Bedside nightstand + warm glowing lamp
        nx0, nx1, ny0 = int(w * 0.76), int(w * 0.94), int(h * 0.54)
        draw.rounded_rectangle((nx0, ny0, nx1, int(h * 0.66)), radius=10, fill=(71, 55, 48), outline=ink, width=4)
        lx_b = (nx0 + nx1) // 2
        draw.line((lx_b, ny0, lx_b, ny0 - 38), fill=ink, width=5)
        draw.polygon([(lx_b - 34, ny0 - 34), (lx_b + 34, ny0 - 34), (lx_b + 22, ny0 - 80), (lx_b - 22, ny0 - 80)], fill=(254, 240, 138), outline=ink, width=4)
        if glow_draw:
            _draw_light_cone(glow_draw, lx_b, ny0 - 52, w * 0.44, h * 0.72, warm, 54)
    elif lid == "kitchen":
        # Upper cabinets + handles + stainless range hood + backsplash grid + countertop with kettle & pot
        for cx_f in (0.06, 0.34, 0.66):
            rx0, rx1 = int(w * cx_f), int(w * (cx_f + 0.28))
            draw.rounded_rectangle((rx0, int(h * 0.13), rx1, int(h * 0.30)), radius=8, fill=_mix(pal["top"], (203, 213, 225), 0.32), outline=ink, width=4)
            draw.line((rx1 - 24, int(h * 0.22), rx1 - 24, int(h * 0.27)), fill=ink, width=4)
        # Subtle tile backsplash grid
        for gx in range(int(w * 0.06), int(w * 0.94), max(28, w // 14)):
            draw.line((gx, int(h * 0.31), gx, int(h * 0.50)), fill=_mix(pal["top"], (226, 232, 240), 0.18), width=2)
        for gy in range(int(h * 0.32), int(h * 0.50), max(24, h // 28)):
            draw.line((int(w * 0.06), gy, int(w * 0.94), gy), fill=_mix(pal["top"], (226, 232, 240), 0.18), width=2)
        # Stainless range hood + warm under-cabinet light strip
        draw.polygon([(int(w * 0.40), int(h * 0.24)), (int(w * 0.60), int(h * 0.24)), (int(w * 0.70), int(h * 0.36)), (int(w * 0.30), int(h * 0.36))], fill=(148, 163, 184), outline=ink, width=4)
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.50, h * 0.35, w * 0.52, h * 0.60, warm, 34)
        # Countertop + kettle + cooking pot
        cy_t = int(h * 0.50)
        draw.rectangle((int(w * 0.06), cy_t, int(w * 0.94), int(h * 0.66)), fill=_mix(pal["floor"], acc, 0.28), outline=ink, width=5)
        draw.rectangle((int(w * 0.06), cy_t, int(w * 0.94), cy_t + 20), fill=(226, 232, 240), outline=ink, width=3)
        # Cooking pot on left
        draw.rounded_rectangle((int(w * 0.18), cy_t - 48, int(w * 0.34), cy_t), radius=8, fill=(100, 116, 139), outline=ink, width=4)
        draw.arc((int(w * 0.22), cy_t - 62, int(w * 0.30), cy_t - 42), 180, 360, fill=ink, width=4)
        # Kettle with spout + handle on right
        draw.ellipse((int(w * 0.62), cy_t - 54, int(w * 0.78), cy_t), fill=(56, 189, 248), outline=ink, width=4)
        draw.arc((int(w * 0.64), cy_t - 76, int(w * 0.76), cy_t - 34), 180, 360, fill=ink, width=5)
        draw.line((int(w * 0.63), cy_t - 28, int(w * 0.56), cy_t - 42), fill=(56, 189, 248), width=8)
    elif lid == "city_street":
        # 2-layer distant + midground skyline with lit windows + glowing streetlamps + crosswalk
        far_base = int(h * 0.64)
        for i in range(7):
            bh = int(h * (0.28 + (i * 23) % 24 / 100.0))
            bx0 = int(w * (i * 0.145 - 0.02))
            draw.rectangle((bx0, far_base - bh, bx0 + int(w * 0.14), far_base), fill=_mix(pal["top"], (20, 42, 70), 0.65))
        for i in range(5):
            bh = int(h * (0.20 + (i * 19) % 20 / 100.0))
            bx0 = int(w * (0.02 + i * 0.20))
            bw = int(w * 0.17)
            draw.rectangle((bx0, horizon - bh, bx0 + bw, horizon), fill=_mix(pal["top"], (30, 58, 92), 0.45), outline=ink, width=3)
            for wy in range(horizon - bh + 22, horizon - 30, 38):
                for wx in range(bx0 + 16, bx0 + bw - 22, 32):
                    if (wx + wy) % 3 != 0:
                        draw.rectangle((wx, wy, wx + 16, wy + 20), fill=(254, 240, 138))
        # Twin glowing streetlamps with radial halos
        for lx in (0.14, 0.86):
            lxp = int(w * lx)
            draw.line((lxp, int(h * 0.24), lxp, horizon), fill=ink, width=8)
            draw.ellipse((lxp - 26, int(h * 0.21), lxp + 26, int(h * 0.27)), fill=(254, 240, 138), outline=ink, width=3)
            if glow_draw:
                glow_draw.ellipse((lxp - 96, int(h * 0.16), lxp + 96, int(h * 0.33)), fill=(254, 240, 138, 44))
                _draw_light_cone(glow_draw, lxp, h * 0.25, w * 0.32, h * 0.74, warm, 24)
    elif lid == "car_interior":
        draw.polygon([(int(w * 0.08), int(h * 0.44)), (int(w * 0.20), int(h * 0.15)), (int(w * 0.80), int(h * 0.15)), (int(w * 0.92), int(h * 0.44))], fill=win, outline=ink)
        draw.rounded_rectangle((int(w * 0.04), int(h * 0.44), int(w * 0.96), int(h * 0.66)), radius=28, fill=(24, 34, 48), outline=ink, width=6)
        draw.ellipse((int(w * 0.18), int(h * 0.40), int(w * 0.44), int(h * 0.56)), outline=(148, 163, 184), width=12)
    elif lid == "bus_interior":
        draw.line((0, int(h * 0.15), w, int(h * 0.15)), fill=(148, 163, 184), width=8)
        for hx in (0.20, 0.40, 0.60, 0.80):
            draw.line((int(w * hx), int(h * 0.15), int(w * hx), int(h * 0.23)), fill=ink, width=4)
            draw.ellipse((int(w * hx) - 12, int(h * 0.23), int(w * hx) + 12, int(h * 0.27)), outline=(250, 204, 21), width=4)
        for wx in (0.06, 0.37, 0.68):
            draw.rounded_rectangle((int(w * wx), int(h * 0.29), int(w * (wx + 0.26)), int(h * 0.54)), radius=14, fill=win, outline=ink, width=5)
        # Continuous horizontal metal trim & backrest rail across full width (no dark side letterbox bars)
        draw.rectangle((0, int(h * 0.56), w, int(h * 0.60)), fill=_mix(pal["accent"], (100, 116, 139), 0.45))
        draw.line((0, int(h * 0.66), w, int(h * 0.66)), fill=(148, 163, 184), width=5)
    elif lid == "airport":
        draw.arc((int(-w * 0.05), int(h * 0.11), int(w * 1.05), int(h * 0.34)), 180, 360, fill=_mix(pal["top"], (148, 163, 184), 0.45), width=8)
        draw.rounded_rectangle((int(w * 0.14), int(h * 0.22), int(w * 0.86), int(h * 0.42)), radius=14, fill=(15, 23, 42), outline=acc, width=5)
        for r in range(4):
            draw.line((int(w * 0.20), int(h * (0.26 + r * 0.04)), int(w * 0.62), int(h * (0.26 + r * 0.04))), fill=(250, 204, 21), width=6)
            draw.line((int(w * 0.68), int(h * (0.26 + r * 0.04)), int(w * 0.80), int(h * (0.26 + r * 0.04))), fill=(56, 189, 248), width=6)
    elif lid == "computer_room":
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.19), int(w * 0.68), int(h * 0.42)), radius=14, fill=(15, 23, 42), outline=acc, width=5)
        draw.rectangle((int(w * 0.20), int(h * 0.23), int(w * 0.64), int(h * 0.38)), fill=(56, 189, 248))
        draw.rectangle((int(w * 0.38), int(h * 0.42), int(w * 0.46), int(h * 0.48)), fill=(100, 116, 139))
        draw.rounded_rectangle((int(w * 0.72), int(h * 0.20), int(w * 0.90), int(h * 0.49)), radius=10, fill=(30, 41, 59), outline=ink, width=4)
        draw.ellipse((int(w * 0.79), int(h * 0.24), int(w * 0.83), int(h * 0.265)), fill=(16, 185, 129))
        draw.rectangle((int(w * 0.10), int(h * 0.48), int(w * 0.92), int(h * 0.66)), fill=(51, 65, 85), outline=ink, width=4)
    elif lid == "data_center":
        for col in range(4):
            rx = int(w * (0.10 + col * 0.21))
            draw.rounded_rectangle((rx, int(h * 0.14), rx + int(w * 0.16), int(h * 0.66)), radius=10, fill=_mix(pal["top"], (15, 23, 42), 0.45), outline=ink, width=4)
            for r in range(8):
                ly = int(h * (0.18 + r * 0.048))
                draw.ellipse((rx + 18, ly, rx + 34, ly + 14), fill=acc if (r + col) % 2 == 0 else (56, 189, 248))
                draw.line((rx + 46, ly + 7, rx + int(w * 0.13), ly + 7), fill=_mix(pal["floor"], acc, 0.35), width=4)
    elif lid == "classroom":
        draw.rounded_rectangle((int(w * 0.08), int(h * 0.17), int(w * 0.92), int(h * 0.44)), radius=12, fill=(20, 83, 65), outline=(120, 80, 50), width=8)
        for i in range(3):
            draw.line((int(w * 0.16), int(h * (0.24 + i * 0.055)), int(w * (0.62 + (i % 2) * 0.14)), int(h * (0.24 + i * 0.055))), fill=(226, 232, 240), width=5)
        draw.rectangle((int(w * 0.22), int(h * 0.52), int(w * 0.78), int(h * 0.66)), fill=(120, 80, 50), outline=ink, width=4)
    elif lid == "library":
        for col in range(3):
            bx0 = int(w * (0.08 + col * 0.30))
            draw.rounded_rectangle((bx0, int(h * 0.14), bx0 + int(w * 0.24), int(h * 0.66)), radius=8, fill=(58, 48, 46), outline=ink, width=4)
            for row in range(4):
                ry = int(h * (0.23 + row * 0.09))
                draw.line((bx0, ry, bx0 + int(w * 0.24), ry), fill=ink, width=4)
                for bi in range(4):
                    sp_c = _mix(acc, (203, 213, 225), ((bi + row + col) % 4) * 0.22)
                    bh = int(h * (0.05 + (bi % 2) * 0.02))
                    draw.rectangle((bx0 + 8 + bi * int(w * 0.05), ry - bh, bx0 + 4 + (bi + 1) * int(w * 0.05), ry), fill=sp_c)
    elif lid == "clinic":
        cx_m, cy_m = w // 2, int(h * 0.25)
        draw.ellipse((cx_m - 64, cy_m - 64, cx_m + 64, cy_m + 64), fill=(240, 253, 250), outline=ink, width=5)
        draw.rectangle((cx_m - 16, cy_m - 42, cx_m + 16, cy_m + 42), fill=(16, 185, 129))
        draw.rectangle((cx_m - 42, cy_m - 16, cx_m + 42, cy_m + 16), fill=(16, 185, 129))
        draw.rounded_rectangle((int(w * 0.12), int(h * 0.48), int(w * 0.88), int(h * 0.66)), radius=12, fill=(203, 213, 225), outline=ink, width=4)
    elif lid == "hospital_hall":
        draw.rectangle((0, int(h * 0.46), w, int(h * 0.50)), fill=acc)
        draw.rounded_rectangle((int(w * 0.28), int(h * 0.22), int(w * 0.72), int(h * 0.66)), radius=10, fill=(203, 213, 225), outline=ink, width=6)
        draw.line((w // 2, int(h * 0.22), w // 2, int(h * 0.66)), fill=ink, width=6)
        for dx in (0.36, 0.56):
            draw.rounded_rectangle((int(w * dx), int(h * 0.28), int(w * (dx + 0.08)), int(h * 0.40)), radius=8, fill=win, outline=ink, width=3)
    elif lid == "mind_void":
        nodes = [(0.22, 0.22), (0.50, 0.17), (0.78, 0.26), (0.30, 0.40), (0.64, 0.36), (0.50, 0.52)]
        edges = [(0, 1), (1, 2), (0, 3), (1, 4), (3, 4), (3, 5), (4, 5), (2, 4)]
        for a, b in edges:
            draw.line((int(w * nodes[a][0]), int(h * nodes[a][1]), int(w * nodes[b][0]), int(h * nodes[b][1])), fill=_mix(pal["top"], acc, 0.55), width=4)
        for xf, yf in nodes:
            nx, ny = int(w * xf), int(h * yf)
            nr = int(w * 0.036)
            draw.ellipse((nx - nr, ny - nr, nx + nr, ny + nr), fill=acc, outline=(224, 242, 254), width=3)
    elif lid == "inner_stage":
        draw.polygon([(int(w * 0.38), int(h * 0.12)), (int(w * 0.62), int(h * 0.12)), (int(w * 0.84), horizon), (int(w * 0.16), horizon)], fill=_mix(pal["top"], acc, 0.26))
        for side_x in ((0, int(w * 0.18)), (int(w * 0.82), w)):
            draw.rectangle((side_x[0], int(h * 0.12), side_x[1], horizon), fill=(26, 36, 56), outline=ink, width=4)
        draw.ellipse((int(w * 0.20), horizon - 20, int(w * 0.80), horizon + 30), fill=_mix(pal["floor"], acc, 0.38))
    elif lid == "science_lab":
        draw.rounded_rectangle((int(w * 0.12), int(h * 0.16), int(w * 0.88), int(h * 0.42)), radius=20, fill=_mix(pal["top"], acc, 0.18), outline=ink, width=6)
        for i in range(5):
            fx = int(w * (0.20 + i * 0.15))
            draw.polygon([(fx, int(h * 0.28)), (fx - 26, int(h * 0.39)), (fx + 26, int(h * 0.39))], fill=_mix(acc, (224, 242, 254), 0.3), outline=ink)
    elif lid == "factory_floor":
        draw.rectangle((int(w * 0.06), int(h * 0.15), int(w * 0.94), int(h * 0.20)), fill=(51, 65, 85), outline=ink, width=4)
        for i in range(7):
            sx = int(w * (0.06 + i * 0.13))
            draw.polygon([(sx, int(h * 0.20)), (sx + 26, int(h * 0.20)), (sx + 10, int(h * 0.23)), (sx - 16, int(h * 0.23))], fill=(250, 204, 21) if i % 2 == 0 else ink)
        draw.rectangle((int(w * 0.06), int(h * 0.50), int(w * 0.94), int(h * 0.55)), fill=(71, 85, 105), outline=ink, width=4)
        for rx in range(7):
            cx = int(w * (0.14 + rx * 0.12))
            draw.ellipse((cx - 14, int(h * 0.515), cx + 14, int(h * 0.54)), fill=(203, 213, 225), outline=ink, width=2)
    else:  # city_park
        for i in range(5):
            tx = int(w * (0.10 + i * 0.20)) + shift_x // 2
            tr = int(w * (0.11 + (i % 2) * 0.02))
            draw.rectangle((tx - 16, horizon - int(h * 0.22), tx + 16, horizon), fill=(64, 52, 48))
            draw.ellipse((tx - tr, horizon - int(h * 0.34), tx + tr, horizon - int(h * 0.16)), fill=_mix(acc, (22, 101, 52), 0.45), outline=ink, width=4)


def render_location_bg(
    location_id: str,
    view: str = "wide",
    lighting: str = "cool_studio",
    width: int = CANVAS_WIDTH,
    height: int = CANVAS_HEIGHT,
    *,
    blur_radius: float = 4.0,
) -> Image.Image:
    """Render a full-bleed 3-layer 2D background aligned to ground_level_ratio=0.79 (0 letterbox)."""
    spec = LOCATIONS_BY_ID.get(location_id, LOCATIONS_30[0])
    v = view if view in VIEWS_6 else "wide"
    lt = lighting if lighting in LIGHTINGS_3 else "cool_studio"
    pal = _lighting_palette(spec, lt)

    # Layer 1: Atmosphere gradient + directional glow overlay
    img = _gradient_canvas(width, height, pal["top"], pal["bot"])
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)

    # Layer 2: Storytelling props (moderate DOF blur keeps silhouettes recognizable in 0.5s)
    bg_layer = img.copy()
    bd = ImageDraw.Draw(bg_layer)
    _draw_motif(bd, spec, v, pal, width, height, glow_draw=gd)
    eff_blur = min(float(blur_radius), 2.4) if blur_radius > 0 else 0.0
    if eff_blur > 0:
        bg_layer = bg_layer.filter(ImageFilter.GaussianBlur(radius=eff_blur))

    # Layer 3: Ground plane aligned to y=79% (baseboard molding + AO shadow + subtle perspective)
    horizon = int(height * (0.79 if v != "top_down" else 0.72))
    draw = ImageDraw.Draw(bg_layer)
    if v != "top_down":
        # Clean baseboard molding above floor line
        bb_top = max(0, horizon - max(8, int(height * 0.011)))
        draw.rectangle((0, bb_top, width, horizon), fill=_mix(pal["top"], pal["floor"], 0.60))
        draw.rectangle((0, horizon, width, height), fill=pal["floor"])
        draw.line((0, horizon, width, horizon), fill=_mix(pal["floor"], pal["accent"], 0.42), width=max(3, height // 380))
        # Subtle ambient occlusion contact strip directly under baseboard
        ao_h = max(12, int(height * 0.028))
        for step_i in range(ao_h):
            t = 1.0 - step_i / float(ao_h)
            c = _mix(pal["floor"], (8, 14, 24), 0.34 * t)
            draw.line((0, horizon + 2 + step_i, width, horizon + 2 + step_i), fill=c, width=1)
        if spec.id == "city_street":
            # Soft calm night asphalt with subtle center lane dash (no distracting bright crosswalk bars)
            draw.line((0, horizon + int(height * 0.08), width, horizon + int(height * 0.08)), fill=_mix(pal["floor"], (148, 163, 184), 0.16), width=3)
        else:
            line_c = _mix(pal["floor"], (15, 23, 42), 0.28)
            for i in range(-2, 10):
                tx = int(width * i / 7.0)
                bx = int(width * 0.5 + (tx - width * 0.5) * 2.1)
                draw.line((tx, horizon + 4, bx, height), fill=line_c, width=2)

    acc = pal["accent"]
    # Keep soft ambient glow ellipses safely inside frame edges (prevents clipped square glow at corners)
    gd.ellipse((int(width * 0.04), int(height * 0.08), int(width * 0.62), int(height * 0.48)),
               fill=(acc[0], acc[1], acc[2], 18))
    if spec.id != "city_street":
        gd.ellipse((int(width * 0.38), int(height * 0.24), int(width * 0.94), int(height * 0.62)),
                   fill=(acc[0], acc[1], acc[2], 14))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=max(18, int(min(width, height) * 0.045))))
    return Image.alpha_composite(bg_layer.convert("RGBA"), glow).convert("RGB")


def cached_location_png(
    folder: Path,
    location_id: str,
    view: str = "wide",
    lighting: str = "cool_studio",
    width: int = CANVAS_WIDTH,
    height: int = CANVAS_HEIGHT,
    *,
    blur_radius: float = 4.0,
) -> Path:
    """Save and reuse procedural location PNG by deterministic SHA-256 filename."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    key = f"loc2d-v2|{location_id}|{view}|{lighting}|{width}x{height}|b{blur_radius}"
    name = f"loc_{location_id}_{hashlib.sha256(key.encode()).hexdigest()[:12]}.png"
    target = folder / name
    if not target.is_file():
        img = render_location_bg(location_id, view, lighting, width, height, blur_radius=blur_radius)
        img.save(target, "PNG")
    return target
