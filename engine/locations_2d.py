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


def _draw_motif(draw: ImageDraw.ImageDraw, spec: LocationSpec, view: str, pal: dict[str, tuple[int, int, int]], w: int, h: int) -> None:
    ink = (15, 28, 44)
    acc = pal["accent"]
    win = pal["window"]
    horizon = int(h * (0.48 if view == "top_down" else 0.56 if view == "window_side" else 0.62))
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
    # 100% unique silhouette per location (30 distinct illustrations, kept below top 10% strip)
    if lid == "supermarket":
        # Hanging aisle banner + wide grocery shelves + price tags
        draw.line((int(w * 0.24), int(h * 0.11), int(w * 0.24), int(h * 0.16)), fill=ink, width=3)
        draw.line((int(w * 0.76), int(h * 0.11), int(w * 0.76), int(h * 0.16)), fill=ink, width=3)
        draw.rounded_rectangle((int(w * 0.18), int(h * 0.15), int(w * 0.82), int(h * 0.22)), radius=10, fill=acc, outline=ink, width=4)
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
        # Glass beverage cooler doors + bright neon teal strip + checkout counter
        draw.rectangle((int(w * 0.08), int(h * 0.15), int(w * 0.92), int(h * 0.18)), fill=(56, 189, 248))
        for di in range(3):
            dx0 = int(w * (0.10 + di * 0.27))
            draw.rounded_rectangle((dx0, int(h * 0.21), dx0 + int(w * 0.24), int(h * 0.50)), radius=10, fill=_mix(win, pal["top"], 0.45), outline=ink, width=5)
            for r in range(3):
                ry = int(h * (0.28 + r * 0.075))
                draw.line((dx0 + 8, ry, dx0 + int(w * 0.24) - 8, ry), fill=ink, width=3)
                draw.rectangle((dx0 + 18, ry - 18, dx0 + 34, ry - 2), fill=(52, 211, 153))
                draw.rectangle((dx0 + 44, ry - 22, dx0 + 60, ry - 2), fill=(96, 165, 250))
        draw.rectangle((int(w * 0.08), int(h * 0.52), int(w * 0.92), horizon), fill=(51, 65, 85), outline=ink, width=4)
    elif lid == "shopping_mall":
        draw.arc((int(w * 0.14), int(h * 0.11), int(w * 0.86), int(h * 0.44)), 180, 360, fill=_mix(win, pal["top"], 0.35), width=12)
        for lv in (0.31, 0.45):
            draw.rectangle((0, int(h * lv), w, int(h * (lv + 0.04))), fill=_mix(pal["top"], (203, 213, 225), 0.30), outline=ink, width=4)
        draw.line((int(w * 0.22), horizon, int(w * 0.72), int(h * 0.33)), fill=acc, width=12)
    elif lid == "bank":
        for px in (0.14, 0.36, 0.64, 0.86):
            draw.rectangle((int(w * px) - 18, int(h * 0.12), int(w * px) + 18, horizon), fill=_mix(pal["top"], (203, 213, 225), 0.35), outline=ink, width=4)
        draw.rounded_rectangle((int(w * 0.12), int(h * 0.40), int(w * 0.88), horizon), radius=12, fill=_mix(acc, (15, 23, 42), 0.5), outline=ink, width=5)
        draw.rectangle((int(w * 0.22), int(h * 0.22), int(w * 0.78), int(h * 0.38)), fill=_mix(win, acc, 0.3), outline=ink, width=4)
    elif lid == "atm_booth":
        draw.rounded_rectangle((int(w * 0.20), int(h * 0.14), int(w * 0.80), horizon), radius=24, fill=_mix(pal["top"], (51, 65, 85), 0.5), outline=ink, width=6)
        draw.rounded_rectangle((int(w * 0.28), int(h * 0.20), int(w * 0.72), int(h * 0.38)), radius=14, fill=(56, 189, 248), outline=ink, width=4)
        for r in range(3):
            for c in range(3):
                bx = int(w * (0.35 + c * 0.11))
                by = int(h * (0.43 + r * 0.04))
                draw.rectangle((bx, by, bx + int(w * 0.08), by + int(h * 0.028)), fill=(203, 213, 225), outline=ink, width=2)
    elif lid == "trading_desk":
        # Dual monitors with glowing candlestick chart
        draw.rounded_rectangle((int(w * 0.08), int(h * 0.18), int(w * 0.92), int(h * 0.46)), radius=16, fill=(10, 18, 30), outline=acc, width=5)
        candles = [(0.16, 0.36, 0.28, True), (0.27, 0.32, 0.39, False), (0.38, 0.38, 0.26, True),
                   (0.49, 0.30, 0.22, True), (0.60, 0.24, 0.33, False), (0.71, 0.34, 0.21, True), (0.82, 0.25, 0.19, True)]
        for xf, y0f, y1f, up in candles:
            col = (16, 185, 129) if up else (244, 63, 94)
            cx = int(w * xf)
            top_y, bot_y = int(h * min(y0f, y1f)), int(h * max(y0f, y1f))
            draw.line((cx, top_y - 16, cx, bot_y + 16), fill=col, width=3)
            draw.rectangle((cx - 12, top_y, cx + 12, bot_y), fill=col)
        draw.rectangle((int(w * 0.14), int(h * 0.50), int(w * 0.86), horizon), fill=(30, 41, 59), outline=ink, width=4)
    elif lid == "office_open":
        draw.rounded_rectangle((int(w * 0.08) + shift_x, int(h * 0.18), int(w * 0.92) + shift_x, int(h * 0.46)),
                               radius=20, fill=_mix(pal["top"], acc, 0.14), outline=ink, width=5)
        draw.rounded_rectangle((int(w * 0.18), int(h * 0.22), int(w * 0.56), int(h * 0.38)), radius=12, fill=win, outline=ink, width=4)
    elif lid == "meeting_room":
        # Widescreen presentation display with bar chart + wall clock
        draw.rounded_rectangle((int(w * 0.10) + shift_x, int(h * 0.18), int(w * 0.78) + shift_x, int(h * 0.44)), radius=14, fill=(15, 36, 48), outline=acc, width=5)
        for i, hf in enumerate((0.08, 0.15, 0.11, 0.19)):
            bx = int(w * (0.18 + i * 0.14)) + shift_x
            by1 = int(h * 0.40)
            draw.rectangle((bx, by1 - int(h * hf), bx + int(w * 0.08), by1), fill=acc if i % 2 == 0 else (250, 204, 21))
        cx_c, cy_c = int(w * 0.85), int(h * 0.20)
        r_c = int(w * 0.065)
        draw.ellipse((cx_c - r_c, cy_c - r_c, cx_c + r_c, cy_c + r_c), fill=(241, 245, 249), outline=ink, width=4)
        draw.line((cx_c, cy_c, cx_c, cy_c - int(r_c * 0.65)), fill=ink, width=3)
        draw.line((cx_c, cy_c, cx_c + int(r_c * 0.50), cy_c), fill=(220, 38, 38), width=3)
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
        draw.rectangle((int(w * 0.22), int(h * 0.50), int(w * 0.78), horizon), fill=(51, 65, 85), outline=ink, width=4)
    elif lid == "cafe":
        for lx in (0.28, 0.50, 0.72):
            draw.line((int(w * lx), int(h * 0.10), int(w * lx), int(h * 0.18)), fill=ink, width=4)
            draw.pieslice((int(w * lx) - 34, int(h * 0.16), int(w * lx) + 34, int(h * 0.24)), 180, 360, fill=(250, 204, 21), outline=ink, width=3)
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.27), int(w * 0.84), int(h * 0.42)), radius=14, fill=(17, 24, 39), outline=acc, width=5)
        for i in range(3):
            draw.line((int(w * 0.24), int(h * (0.31 + i * 0.038)), int(w * (0.64 + (i % 2) * 0.10)), int(h * (0.31 + i * 0.038))), fill=(226, 232, 240), width=5)
        draw.rectangle((int(w * 0.08), int(h * 0.48), int(w * 0.92), horizon), fill=(92, 64, 51), outline=ink, width=5)
    elif lid == "restaurant":
        for wx in (0.14, 0.56):
            draw.rounded_rectangle((int(w * wx), int(h * 0.16), int(w * (wx + 0.30)), int(h * 0.46)), radius=80, fill=win, outline=ink, width=5)
        for lx in (0.29, 0.71):
            draw.ellipse((int(w * lx) - 22, int(h * 0.20), int(w * lx) + 22, int(h * 0.26)), fill=(254, 240, 138))
    elif lid == "street_eatery":
        for i in range(6):
            ax0 = int(w * (i / 6.0))
            col_a = (20, 184, 166) if i % 2 == 0 else (240, 253, 250)
            draw.rectangle((ax0, int(h * 0.14), ax0 + int(w / 6.0) + 2, int(h * 0.25)), fill=col_a, outline=ink, width=3)
        for lx in (0.22, 0.50, 0.78):
            draw.ellipse((int(w * lx) - 20, int(h * 0.29), int(w * lx) + 20, int(h * 0.35)), fill=(250, 204, 21), outline=ink, width=3)
    elif lid == "living_room":
        draw.rounded_rectangle((int(w * 0.10), int(h * 0.14), int(w * 0.50), int(h * 0.38)), radius=14, fill=win, outline=ink, width=5)
        draw.rounded_rectangle((int(w * 0.58), int(h * 0.16), int(w * 0.88), int(h * 0.32)), radius=10, fill=_mix(acc, (15, 23, 42), 0.35), outline=ink, width=4)
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.45), int(w * 0.84), horizon), radius=24, fill=(45, 78, 108), outline=ink, width=5)
    elif lid == "bedroom":
        draw.rounded_rectangle((int(w * 0.10), int(h * 0.32), int(w * 0.90), horizon + 40), radius=24, fill=_mix(acc, (30, 41, 59), 0.65), outline=ink, width=6)
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.34), int(w * 0.42), int(h * 0.42)), radius=14, fill=(226, 232, 240), outline=ink, width=4)
    elif lid == "kitchen":
        for cx_f in (0.08, 0.36, 0.64):
            draw.rounded_rectangle((int(w * cx_f), int(h * 0.12), int(w * (cx_f + 0.26)), int(h * 0.28)), radius=8, fill=_mix(pal["top"], (203, 213, 225), 0.28), outline=ink, width=4)
        draw.polygon([(int(w * 0.40), int(h * 0.28)), (int(w * 0.60), int(h * 0.28)), (int(w * 0.68), int(h * 0.36)), (int(w * 0.32), int(h * 0.36))], fill=(100, 116, 139), outline=ink)
        draw.rectangle((int(w * 0.06), int(h * 0.48), int(w * 0.94), horizon), fill=_mix(pal["floor"], acc, 0.25), outline=ink, width=5)
    elif lid == "city_street":
        for i in range(6):
            bh = int(h * (0.20 + (i * 19) % 24 / 100.0))
            bx0 = int(w * (0.04 + i * 0.16))
            draw.rectangle((bx0, horizon - bh, bx0 + int(w * 0.14), horizon), fill=_mix(pal["top"], (30, 58, 92), 0.55), outline=ink, width=3)
        for lx in (0.18, 0.82):
            draw.line((int(w * lx), int(h * 0.24), int(w * lx), horizon), fill=ink, width=7)
            draw.ellipse((int(w * lx) - 22, int(h * 0.21), int(w * lx) + 22, int(h * 0.26)), fill=(250, 204, 21))
    elif lid == "car_interior":
        draw.polygon([(int(w * 0.08), int(h * 0.44)), (int(w * 0.20), int(h * 0.15)), (int(w * 0.80), int(h * 0.15)), (int(w * 0.92), int(h * 0.44))], fill=win, outline=ink)
        draw.rounded_rectangle((int(w * 0.04), int(h * 0.44), int(w * 0.96), horizon), radius=28, fill=(24, 34, 48), outline=ink, width=6)
        draw.ellipse((int(w * 0.18), int(h * 0.40), int(w * 0.44), int(h * 0.56)), outline=(148, 163, 184), width=12)
    elif lid == "bus_interior":
        draw.line((0, int(h * 0.15), w, int(h * 0.15)), fill=(148, 163, 184), width=8)
        for hx in (0.20, 0.40, 0.60, 0.80):
            draw.line((int(w * hx), int(h * 0.15), int(w * hx), int(h * 0.23)), fill=ink, width=4)
            draw.ellipse((int(w * hx) - 12, int(h * 0.23), int(w * hx) + 12, int(h * 0.27)), outline=(250, 204, 21), width=4)
        for wx in (0.06, 0.37, 0.68):
            draw.rounded_rectangle((int(w * wx), int(h * 0.29), int(w * (wx + 0.26)), int(h * 0.52)), radius=14, fill=win, outline=ink, width=5)
    elif lid == "airport":
        draw.arc((int(-w * 0.05), int(h * 0.11), int(w * 1.05), int(h * 0.34)), 180, 360, fill=_mix(pal["top"], (148, 163, 184), 0.45), width=8)
        draw.rounded_rectangle((int(w * 0.14), int(h * 0.22), int(w * 0.86), int(h * 0.42)), radius=14, fill=(15, 23, 42), outline=acc, width=5)
        for r in range(4):
            draw.line((int(w * 0.20), int(h * (0.26 + r * 0.04)), int(w * 0.62), int(h * (0.26 + r * 0.04))), fill=(250, 204, 21), width=6)
            draw.line((int(w * 0.68), int(h * (0.26 + r * 0.04)), int(w * 0.80), int(h * (0.26 + r * 0.04))), fill=(56, 189, 248), width=6)
    elif lid == "computer_room":
        # PC monitor + stand + tower unit + keyboard bar
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.19), int(w * 0.68), int(h * 0.42)), radius=14, fill=(15, 23, 42), outline=acc, width=5)
        draw.rectangle((int(w * 0.20), int(h * 0.23), int(w * 0.64), int(h * 0.38)), fill=(56, 189, 248))
        draw.rectangle((int(w * 0.38), int(h * 0.42), int(w * 0.46), int(h * 0.48)), fill=(100, 116, 139))
        draw.rounded_rectangle((int(w * 0.72), int(h * 0.20), int(w * 0.90), int(h * 0.49)), radius=10, fill=(30, 41, 59), outline=ink, width=4)
        draw.ellipse((int(w * 0.79), int(h * 0.24), int(w * 0.83), int(h * 0.265)), fill=(16, 185, 129))
        draw.rectangle((int(w * 0.10), int(h * 0.48), int(w * 0.92), horizon), fill=(51, 65, 85), outline=ink, width=4)
    elif lid == "data_center":
        for col in range(4):
            rx = int(w * (0.10 + col * 0.21))
            draw.rounded_rectangle((rx, int(h * 0.14), rx + int(w * 0.16), horizon), radius=10, fill=_mix(pal["top"], (15, 23, 42), 0.45), outline=ink, width=4)
            for r in range(8):
                ly = int(h * (0.18 + r * 0.048))
                draw.ellipse((rx + 18, ly, rx + 34, ly + 14), fill=acc if (r + col) % 2 == 0 else (56, 189, 248))
                draw.line((rx + 46, ly + 7, rx + int(w * 0.13), ly + 7), fill=_mix(pal["floor"], acc, 0.35), width=4)
    elif lid == "classroom":
        # Dark green chalkboard + chalk tray + wall clock + wooden desk
        draw.rounded_rectangle((int(w * 0.08), int(h * 0.17), int(w * 0.92), int(h * 0.44)), radius=12, fill=(20, 83, 65), outline=(120, 80, 50), width=8)
        for i in range(3):
            draw.line((int(w * 0.16), int(h * (0.24 + i * 0.055)), int(w * (0.62 + (i % 2) * 0.14)), int(h * (0.24 + i * 0.055))), fill=(226, 232, 240), width=5)
        draw.rectangle((int(w * 0.22), int(h * 0.50), int(w * 0.78), horizon), fill=(120, 80, 50), outline=ink, width=4)
    elif lid == "library":
        # Tall wooden bookcases with varied book spines + reading lamp glow
        for col in range(3):
            bx0 = int(w * (0.08 + col * 0.30))
            draw.rounded_rectangle((bx0, int(h * 0.14), bx0 + int(w * 0.24), horizon), radius=8, fill=(58, 48, 46), outline=ink, width=4)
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
        draw.rounded_rectangle((int(w * 0.12), int(h * 0.44), int(w * 0.88), horizon), radius=12, fill=(203, 213, 225), outline=ink, width=4)
    elif lid == "hospital_hall":
        draw.rectangle((0, int(h * 0.46), w, int(h * 0.50)), fill=acc)
        draw.rounded_rectangle((int(w * 0.28), int(h * 0.22), int(w * 0.72), horizon), radius=10, fill=(203, 213, 225), outline=ink, width=6)
        draw.line((w // 2, int(h * 0.22), w // 2, horizon), fill=ink, width=6)
        for dx in (0.36, 0.56):
            draw.rounded_rectangle((int(w * dx), int(h * 0.28), int(w * (dx + 0.08)), int(h * 0.40)), radius=8, fill=win, outline=ink, width=3)
    elif lid == "mind_void":
        # Floating neural network nodes + glowing synaptic lines
        nodes = [(0.22, 0.22), (0.50, 0.17), (0.78, 0.26), (0.30, 0.40), (0.64, 0.36), (0.50, 0.50)]
        edges = [(0, 1), (1, 2), (0, 3), (1, 4), (3, 4), (3, 5), (4, 5), (2, 4)]
        for a, b in edges:
            draw.line((int(w * nodes[a][0]), int(h * nodes[a][1]), int(w * nodes[b][0]), int(h * nodes[b][1])), fill=_mix(pal["top"], acc, 0.55), width=4)
        for xf, yf in nodes:
            nx, ny = int(w * xf), int(h * yf)
            nr = int(w * 0.036)
            draw.ellipse((nx - nr, ny - nr, nx + nr, ny + nr), fill=acc, outline=(224, 242, 254), width=3)
    elif lid == "inner_stage":
        # Theatre curtains + dramatic overhead spotlight cone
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
        # Overhead gantry beam + diagonal caution stripe + conveyor rollers
        draw.rectangle((int(w * 0.06), int(h * 0.15), int(w * 0.94), int(h * 0.20)), fill=(51, 65, 85), outline=ink, width=4)
        for i in range(7):
            sx = int(w * (0.06 + i * 0.13))
            draw.polygon([(sx, int(h * 0.20)), (sx + 26, int(h * 0.20)), (sx + 10, int(h * 0.23)), (sx - 16, int(h * 0.23))], fill=(250, 204, 21) if i % 2 == 0 else ink)
        draw.rectangle((int(w * 0.06), int(h * 0.46), int(w * 0.94), int(h * 0.51)), fill=(71, 85, 105), outline=ink, width=4)
        for rx in range(7):
            cx = int(w * (0.14 + rx * 0.12))
            draw.ellipse((cx - 14, int(h * 0.475), cx + 14, int(h * 0.50)), fill=(203, 213, 225), outline=ink, width=2)
    else:  # city_park
        for i in range(5):
            tx = int(w * (0.10 + i * 0.20)) + shift_x // 2
            tr = int(w * (0.11 + (i % 2) * 0.02))
            draw.rectangle((tx - 16, horizon - int(h * 0.16), tx + 16, horizon), fill=(64, 52, 48))
            draw.ellipse((tx - tr, horizon - int(h * 0.28), tx + tr, horizon - int(h * 0.10)), fill=_mix(acc, (22, 101, 52), 0.45), outline=ink, width=4)


def render_location_bg(
    location_id: str,
    view: str = "wide",
    lighting: str = "cool_studio",
    width: int = CANVAS_WIDTH,
    height: int = CANVAS_HEIGHT,
    *,
    blur_radius: float = 4.0,
) -> Image.Image:
    """Render a full-bleed layered 2D background with depth-of-field blur (0 letterbox)."""
    spec = LOCATIONS_BY_ID.get(location_id, LOCATIONS_30[0])
    v = view if view in VIEWS_6 else "wide"
    lt = lighting if lighting in LIGHTINGS_3 else "cool_studio"
    pal = _lighting_palette(spec, lt)

    img = _gradient_canvas(width, height, pal["top"], pal["bot"])
    bg_layer = img.copy()
    bd = ImageDraw.Draw(bg_layer)
    _draw_motif(bd, spec, v, pal, width, height)

    if blur_radius > 0:
        bg_layer = bg_layer.filter(ImageFilter.GaussianBlur(radius=blur_radius))

    horizon = int(height * (0.64 if v != "top_down" else 0.72))
    draw = ImageDraw.Draw(bg_layer)
    if v != "top_down":
        draw.rectangle((0, horizon, width, height), fill=pal["floor"])
        draw.line((0, horizon, width, horizon), fill=_mix(pal["floor"], pal["accent"], 0.45), width=5)
        line_c = _mix(pal["floor"], (15, 23, 42), 0.32)
        for i in range(-2, 10):
            tx = int(width * i / 7.0)
            bx = int(width * 0.5 + (tx - width * 0.5) * 2.1)
            draw.line((tx, horizon, bx, height), fill=line_c, width=3)

    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    acc = pal["accent"]
    gd.ellipse((int(-width * 0.2), int(height * 0.05), int(width * 0.6), int(height * 0.55)),
               fill=(acc[0], acc[1], acc[2], 26))
    gd.ellipse((int(width * 0.48), int(height * 0.28), int(width * 1.15), int(height * 0.72)),
               fill=(acc[0], acc[1], acc[2], 18))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=42))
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
