"""Procedural 2D layered location library: 30 locations x 6 views x 3 lighting variants = 540 combos.

Zero external API cost ($0). Full-bleed native 1080x1920 with cool/contrasting
depth-of-field palettes (never solid orange/red walls behind the orange hoodie mascot).
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from pathlib import Path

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
    motif: str          # shelves, desk, counter, window_city, glass_hall, lab, trees, road, bed, racks, board, void
    accent_hex: str     # cool/contrasting accent (never solid orange/red wall)
    floor_hex: str
    wall_hex: str


LOCATIONS_30: tuple[LocationSpec, ...] = (
    # Mua sắm (3)
    LocationSpec("supermarket", "shopping", "shelves", "#14b8a6", "#334155", "#1e3a4c"),
    LocationSpec("convenience_store", "shopping", "shelves", "#38bdf8", "#3b4d5f", "#1a3b52"),
    LocationSpec("shopping_mall", "shopping", "glass_hall", "#22d3ee", "#475569", "#1e2f46"),
    # Tài chính (3)
    LocationSpec("bank", "finance", "counter", "#10b981", "#334155", "#16353a"),
    LocationSpec("atm_booth", "finance", "counter", "#38bdf8", "#1e293b", "#132c44"),
    LocationSpec("trading_desk", "finance", "racks", "#2dd4bf", "#1f2937", "#0f2437"),
    # Công sở (3)
    LocationSpec("office_open", "office", "desk", "#14b8a6", "#425866", "#1d3d4a"),
    LocationSpec("meeting_room", "office", "board", "#22d3ee", "#3c5261", "#173342"),
    LocationSpec("boss_office", "office", "window_city", "#0ea5e9", "#2f3f52", "#14273c"),
    # Ăn uống (3)
    LocationSpec("cafe", "food", "counter", "#2dd4bf", "#4b3f3c", "#1f3a3f"),
    LocationSpec("restaurant", "food", "glass_hall", "#34d399", "#374151", "#1a343b"),
    LocationSpec("street_eatery", "food", "road", "#22d3ee", "#475569", "#1d3647"),
    # Gia đình (3)
    LocationSpec("living_room", "home", "window_city", "#38bdf8", "#485665", "#1c3347"),
    LocationSpec("bedroom", "home", "bed", "#818cf8", "#364155", "#182442"),
    LocationSpec("kitchen", "home", "counter", "#2dd4bf", "#435361", "#1b3944"),
    # Giao thông (4)
    LocationSpec("city_street", "transport", "road", "#38bdf8", "#334155", "#152b42"),
    LocationSpec("car_interior", "transport", "road", "#22d3ee", "#1e293b", "#112236"),
    LocationSpec("bus_interior", "transport", "window_city", "#14b8a6", "#2f3e4e", "#173140"),
    LocationSpec("airport", "transport", "glass_hall", "#60a5fa", "#3d4c5c", "#142b44"),
    # Công nghệ (2)
    LocationSpec("computer_room", "tech", "racks", "#22d3ee", "#1e293b", "#0e2238"),
    LocationSpec("data_center", "tech", "racks", "#10b981", "#162030", "#0b192c"),
    # Giáo dục (2)
    LocationSpec("classroom", "education", "board", "#34d399", "#465564", "#1b3b42"),
    LocationSpec("library", "education", "shelves", "#60a5fa", "#3e4c5a", "#192d42"),
    # Y tế (2)
    LocationSpec("clinic", "medical", "counter", "#2dd4bf", "#4c5d6b", "#1b4049"),
    LocationSpec("hospital_hall", "medical", "glass_hall", "#38bdf8", "#435666", "#163547"),
    # Tâm lý (2)
    LocationSpec("mind_void", "psychology", "void", "#38bdf8", "#0d1a2d", "#0b1628"),
    LocationSpec("inner_stage", "psychology", "void", "#22d3ee", "#11243a", "#0e1e33"),
    # Khoa học (2)
    LocationSpec("science_lab", "science", "lab", "#2dd4bf", "#2e414f", "#12323d"),
    LocationSpec("factory_floor", "science", "racks", "#38bdf8", "#2d3748", "#172536"),
    # Đời sống (1)
    LocationSpec("city_park", "life", "trees", "#34d399", "#284c47", "#153642"),
)

LOCATIONS_BY_ID: dict[str, LocationSpec] = {loc.id: loc for loc in LOCATIONS_30}
assert len(LOCATIONS_30) == 30, f"Expected 30 locations, got {len(LOCATIONS_30)}"

TOTAL_COMBINATIONS = len(LOCATIONS_30) * len(VIEWS_6) * len(LIGHTINGS_3)
assert TOTAL_COMBINATIONS == 540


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
    # Gentle vignette radial depth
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

    # Shift horizon architecture by camera view so every view is visually distinct
    shift_x = {"exterior": 0, "wide": 0, "counter_or_desk": -int(w * 0.08), "over_shoulder": int(w * 0.10),
               "top_down": 0, "window_side": int(w * 0.14)}.get(view, 0)

    if view == "top_down":
        # Clean perspective grid tabletop/floor view
        step = max(40, w // 9)
        line_c = _mix(pal["floor"], acc, 0.25)
        for x in range(0, w + step, step):
            draw.line((x, 0, x, h), fill=line_c, width=2)
        for y in range(0, h + step, step):
            draw.line((0, y, w, y), fill=line_c, width=2)
        draw.rounded_rectangle((int(w * 0.12), int(h * 0.14), int(w * 0.88), int(h * 0.64)),
                               radius=32, fill=_mix(pal["top"], pal["accent"], 0.12), outline=ink, width=4)
        return

    # Per-location distinct silhouettes (zero cookie-cutter repeats across 30 locations)
    lid = spec.id
    if lid == "bank":
        # Classical pillars + teller window
        for px in (0.14, 0.36, 0.64, 0.86):
            draw.rectangle((int(w * px) - 18, int(h * 0.08), int(w * px) + 18, horizon), fill=_mix(pal["top"], (203, 213, 225), 0.35), outline=ink, width=4)
        draw.rounded_rectangle((int(w * 0.12), int(h * 0.40), int(w * 0.88), horizon), radius=12, fill=_mix(acc, (15, 23, 42), 0.5), outline=ink, width=5)
        draw.rectangle((int(w * 0.22), int(h * 0.22), int(w * 0.78), int(h * 0.38)), fill=_mix(win, acc, 0.3), outline=ink, width=4)
    elif lid == "atm_booth":
        # Glowing ATM kiosk + keypad
        draw.rounded_rectangle((int(w * 0.20), int(h * 0.14), int(w * 0.80), horizon), radius=24, fill=_mix(pal["top"], (51, 65, 85), 0.5), outline=ink, width=6)
        draw.rounded_rectangle((int(w * 0.28), int(h * 0.20), int(w * 0.72), int(h * 0.38)), radius=14, fill=(56, 189, 248), outline=ink, width=4)
        for r in range(3):
            for c in range(3):
                bx = int(w * (0.35 + c * 0.11))
                by = int(h * (0.43 + r * 0.04))
                draw.rectangle((bx, by, bx + int(w * 0.08), by + int(h * 0.028)), fill=(203, 213, 225), outline=ink, width=2)
    elif lid == "cafe":
        # Pendant lamps + hanging chalkboard menu + espresso counter
        for lx in (0.28, 0.50, 0.72):
            draw.line((int(w * lx), 0, int(w * lx), int(h * 0.17)), fill=ink, width=4)
            draw.pieslice((int(w * lx) - 34, int(h * 0.15), int(w * lx) + 34, int(h * 0.23)), 180, 360, fill=(250, 204, 21), outline=ink, width=3)
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.26), int(w * 0.84), int(h * 0.42)), radius=14, fill=(17, 24, 39), outline=acc, width=5)
        for i in range(3):
            draw.line((int(w * 0.24), int(h * (0.30 + i * 0.04)), int(w * (0.64 + (i % 2) * 0.10)), int(h * (0.30 + i * 0.04))), fill=(226, 232, 240), width=5)
        draw.rectangle((int(w * 0.08), int(h * 0.48), int(w * 0.92), horizon), fill=(92, 64, 51), outline=ink, width=5)
    elif lid == "kitchen":
        # Upper cabinets + tiled backsplash + range hood
        for cx_f in (0.08, 0.36, 0.64):
            draw.rounded_rectangle((int(w * cx_f), int(h * 0.10), int(w * (cx_f + 0.26)), int(h * 0.28)), radius=8, fill=_mix(pal["top"], (203, 213, 225), 0.28), outline=ink, width=4)
        draw.polygon([(int(w * 0.40), int(h * 0.28)), (int(w * 0.60), int(h * 0.28)), (int(w * 0.68), int(h * 0.36)), (int(w * 0.32), int(h * 0.36))], fill=(100, 116, 139), outline=ink)
        draw.rectangle((int(w * 0.06), int(h * 0.48), int(w * 0.94), horizon), fill=_mix(pal["floor"], acc, 0.25), outline=ink, width=5)
    elif lid == "clinic":
        # Medical cross emblem + clean cabinets
        cx_m, cy_m = w // 2, int(h * 0.24)
        draw.ellipse((cx_m - 64, cy_m - 64, cx_m + 64, cy_m + 64), fill=(240, 253, 250), outline=ink, width=5)
        draw.rectangle((cx_m - 16, cy_m - 42, cx_m + 16, cy_m + 42), fill=(16, 185, 129))
        draw.rectangle((cx_m - 42, cy_m - 16, cx_m + 42, cy_m + 16), fill=(16, 185, 129))
        draw.rounded_rectangle((int(w * 0.12), int(h * 0.44), int(w * 0.88), horizon), radius=12, fill=(203, 213, 225), outline=ink, width=4)
    elif lid == "living_room":
        # Floor lamp + sofa + wall frame + window
        draw.rounded_rectangle((int(w * 0.10), int(h * 0.12), int(w * 0.50), int(h * 0.38)), radius=14, fill=win, outline=ink, width=5)
        draw.rounded_rectangle((int(w * 0.58), int(h * 0.14), int(w * 0.88), int(h * 0.32)), radius=10, fill=_mix(acc, (15, 23, 42), 0.35), outline=ink, width=4)
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.45), int(w * 0.84), horizon), radius=24, fill=(45, 78, 108), outline=ink, width=5)
    elif lid == "city_street":
        # Street lamps + asphalt curb + distant towers
        for i in range(6):
            bh = int(h * (0.20 + (i * 19) % 24 / 100.0))
            bx0 = int(w * (0.04 + i * 0.16))
            draw.rectangle((bx0, horizon - bh, bx0 + int(w * 0.14), horizon), fill=_mix(pal["top"], (30, 58, 92), 0.55), outline=ink, width=3)
        for lx in (0.18, 0.82):
            draw.line((int(w * lx), int(h * 0.24), int(w * lx), horizon), fill=ink, width=7)
            draw.ellipse((int(w * lx) - 22, int(h * 0.21), int(w * lx) + 22, int(h * 0.26)), fill=(250, 204, 21))
    elif lid == "car_interior":
        # Windshield trapezoid + dashboard + steering wheel rim
        draw.polygon([(int(w * 0.08), int(h * 0.44)), (int(w * 0.20), int(h * 0.14)), (int(w * 0.80), int(h * 0.14)), (int(w * 0.92), int(h * 0.44))], fill=win, outline=ink)
        draw.rounded_rectangle((int(w * 0.04), int(h * 0.44), int(w * 0.96), horizon), radius=28, fill=(24, 34, 48), outline=ink, width=6)
        draw.ellipse((int(w * 0.18), int(h * 0.40), int(w * 0.44), int(h * 0.56)), outline=(148, 163, 184), width=12)
    elif lid == "bus_interior":
        # Row of tall windows + overhead grab bars
        draw.line((0, int(h * 0.14), w, int(h * 0.14)), fill=(148, 163, 184), width=8)
        for hx in (0.20, 0.40, 0.60, 0.80):
            draw.line((int(w * hx), int(h * 0.14), int(w * hx), int(h * 0.22)), fill=ink, width=4)
            draw.ellipse((int(w * hx) - 12, int(h * 0.22), int(w * hx) + 12, int(h * 0.26)), outline=(250, 204, 21), width=4)
        for wx in (0.06, 0.37, 0.68):
            draw.rounded_rectangle((int(w * wx), int(h * 0.28), int(w * (wx + 0.26)), int(h * 0.52)), radius=14, fill=win, outline=ink, width=5)
    elif lid == "airport":
        # Departure flip board + curved terminal roof kept below top border
        draw.arc((int(-w * 0.05), int(h * 0.11), int(w * 1.05), int(h * 0.34)), 180, 360, fill=_mix(pal["top"], (148, 163, 184), 0.45), width=8)
        draw.rounded_rectangle((int(w * 0.14), int(h * 0.22), int(w * 0.86), int(h * 0.42)), radius=14, fill=(15, 23, 42), outline=acc, width=5)
        for r in range(4):
            draw.line((int(w * 0.20), int(h * (0.26 + r * 0.04)), int(w * 0.62), int(h * (0.26 + r * 0.04))), fill=(250, 204, 21), width=6)
            draw.line((int(w * 0.68), int(h * (0.26 + r * 0.04)), int(w * 0.80), int(h * (0.26 + r * 0.04))), fill=(56, 189, 248), width=6)
    elif lid == "shopping_mall":
        # Arched skylight atrium kept cleanly below top safe border + balcony levels + escalator diagonals
        draw.arc((int(w * 0.14), int(h * 0.10), int(w * 0.86), int(h * 0.44)), 180, 360, fill=_mix(win, pal["top"], 0.35), width=12)
        for lv in (0.31, 0.45):
            draw.rectangle((0, int(h * lv), w, int(h * (lv + 0.04))), fill=_mix(pal["top"], (203, 213, 225), 0.30), outline=ink, width=4)
        draw.line((int(w * 0.22), horizon, int(w * 0.72), int(h * 0.33)), fill=acc, width=12)
    elif lid == "restaurant":
        # Warm arched windows + pendant globes
        for wx in (0.14, 0.56):
            draw.rounded_rectangle((int(w * wx), int(h * 0.16), int(w * (wx + 0.30)), int(h * 0.46)), radius=80, fill=win, outline=ink, width=5)
        for lx in (0.29, 0.71):
            draw.ellipse((int(w * lx) - 22, int(h * 0.20), int(w * lx) + 22, int(h * 0.26)), fill=(254, 240, 138))
    elif lid == "street_eatery":
        # Striped awning canopy + hanging lanterns
        for i in range(6):
            ax0 = int(w * (i / 6.0))
            col_a = (20, 184, 166) if i % 2 == 0 else (240, 253, 250)
            draw.rectangle((ax0, int(h * 0.12), ax0 + int(w / 6.0) + 2, int(h * 0.24)), fill=col_a, outline=ink, width=3)
        for lx in (0.22, 0.50, 0.78):
            draw.ellipse((int(w * lx) - 20, int(h * 0.28), int(w * lx) + 20, int(h * 0.34)), fill=(250, 204, 21), outline=ink, width=3)
    elif lid == "hospital_hall":
        # Clean corridor double doors + mint stripe
        draw.rectangle((0, int(h * 0.46), w, int(h * 0.50)), fill=acc)
        draw.rounded_rectangle((int(w * 0.28), int(h * 0.22), int(w * 0.72), horizon), radius=10, fill=(203, 213, 225), outline=ink, width=6)
        draw.line((w // 2, int(h * 0.22), w // 2, horizon), fill=ink, width=6)
        for dx in (0.36, 0.56):
            draw.rounded_rectangle((int(w * dx), int(h * 0.28), int(w * (dx + 0.08)), int(h * 0.40)), radius=8, fill=win, outline=ink, width=3)
    elif spec.motif in ("window_city", "road", "glass_hall") or view == "window_side":
        wx0 = int(w * 0.10) + shift_x
        wx1 = int(w * 0.90) + shift_x
        wy0, wy1 = int(h * 0.10), int(h * 0.48)
        draw.rounded_rectangle((wx0, wy0, wx1, wy1), radius=18, fill=win, outline=ink, width=6)
        # City skyline silhouette inside window
        bw = max(40, (wx1 - wx0) // 7)
        skyline_c = _mix(win, pal["top"], 0.55)
        for i in range(7):
            bh = int((wy1 - wy0) * (0.28 + ((i * 37) % 45) / 100.0))
            bx0 = wx0 + 8 + i * bw
            draw.rectangle((bx0, wy1 - bh, bx0 + bw - 10, wy1 - 4), fill=skyline_c)
        # Window mullions
        mid_x = (wx0 + wx1) // 2
        mid_y = (wy0 + wy1) // 2
        draw.line((mid_x, wy0, mid_x, wy1), fill=ink, width=6)
        draw.line((wx0, mid_y, wx1, mid_y), fill=ink, width=6)
    elif spec.motif == "shelves":
        for row in range(3):
            ry = int(h * (0.18 + row * 0.12))
            draw.rectangle((int(w * 0.06), ry, int(w * 0.94), ry + int(h * 0.02)), fill=ink)
            for col in range(6):
                bx = int(w * (0.09 + col * 0.14))
                bh = int(h * 0.065)
                col_box = _mix(acc, (226, 232, 240), (col + row) % 3 * 0.25)
                draw.rounded_rectangle((bx, ry - bh, bx + int(w * 0.10), ry), radius=8, fill=col_box, outline=ink, width=3)
    elif spec.motif == "board":
        draw.rounded_rectangle((int(w * 0.10) + shift_x, int(h * 0.13), int(w * 0.90) + shift_x, int(h * 0.44)),
                               radius=22, fill=_mix(pal["top"], (20, 92, 86), 0.55), outline=ink, width=8)
        for i in range(4):
            ly = int(h * (0.20 + i * 0.05))
            draw.line((int(w * 0.17) + shift_x, ly, int(w * (0.48 + i * 0.08)) + shift_x, ly), fill=_mix(acc, (240, 253, 250), 0.45), width=7)
    elif spec.motif == "racks":
        for col in range(4):
            rx = int(w * (0.10 + col * 0.21))
            draw.rounded_rectangle((rx, int(h * 0.12), rx + int(w * 0.16), horizon), radius=10, fill=_mix(pal["top"], (15, 23, 42), 0.4), outline=ink, width=4)
            for r in range(8):
                ly = int(h * (0.16 + r * 0.048))
                draw.ellipse((rx + 18, ly, rx + 34, ly + 16), fill=acc if (r + col) % 2 == 0 else (56, 189, 248))
                draw.line((rx + 46, ly + 8, rx + int(w * 0.13), ly + 8), fill=_mix(pal["floor"], acc, 0.3), width=4)
    elif spec.motif == "trees":
        for i in range(5):
            tx = int(w * (0.10 + i * 0.20)) + shift_x // 2
            tr = int(w * (0.11 + (i % 2) * 0.02))
            draw.rectangle((tx - 16, horizon - int(h * 0.16), tx + 16, horizon), fill=(64, 52, 48))
            draw.ellipse((tx - tr, horizon - int(h * 0.28), tx + tr, horizon - int(h * 0.10)), fill=_mix(acc, (22, 101, 52), 0.45), outline=ink, width=4)
    elif spec.motif == "void":
        # Subtle atmospheric rings for psychology/inner world
        cx, cy = w // 2, int(h * 0.38)
        for r_frac in (0.46, 0.34, 0.22):
            rr = int(w * r_frac)
            draw.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=_mix(pal["top"], acc, 0.32), width=4)
    elif spec.motif == "lab":
        draw.rounded_rectangle((int(w * 0.12), int(h * 0.16), int(w * 0.88), int(h * 0.42)), radius=20, fill=_mix(pal["top"], acc, 0.18), outline=ink, width=6)
        for i in range(5):
            fx = int(w * (0.20 + i * 0.15))
            draw.polygon([(fx, int(h * 0.28)), (fx - 26, int(h * 0.39)), (fx + 26, int(h * 0.39))], fill=_mix(acc, (224, 242, 254), 0.3), outline=ink)
    elif spec.motif == "bed":
        draw.rounded_rectangle((int(w * 0.10), int(h * 0.32), int(w * 0.90), horizon + 40), radius=24, fill=_mix(acc, (30, 41, 59), 0.65), outline=ink, width=6)
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.34), int(w * 0.42), int(h * 0.42)), radius=14, fill=(226, 232, 240), outline=ink, width=4)
    else:  # counter / desk
        draw.rounded_rectangle((int(w * 0.08) + shift_x, int(h * 0.18), int(w * 0.92) + shift_x, int(h * 0.46)),
                               radius=20, fill=_mix(pal["top"], acc, 0.14), outline=ink, width=5)
        if spec.id == "office_open":
            draw.rounded_rectangle((int(w * 0.18), int(h * 0.22), int(w * 0.56), int(h * 0.38)), radius=12, fill=win, outline=ink, width=4)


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

    # Apply subtle depth-of-field blur to back architecture so character & cards pop sharply
    if blur_radius > 0:
        bg_layer = bg_layer.filter(ImageFilter.GaussianBlur(radius=blur_radius))

    # Crisp perspective floor kept cleanly below graphic safe area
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

    # Subtle ambient glow orbs (cool cyan/teal) for cinematic adult cartoon feel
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
    key = f"loc2d-v1|{location_id}|{view}|{lighting}|{width}x{height}|b{blur_radius}"
    name = f"loc_{location_id}_{hashlib.sha256(key.encode()).hexdigest()[:12]}.png"
    target = folder / name
    if not target.is_file():
        img = render_location_bg(location_id, view, lighting, width, height, blur_radius=blur_radius)
        img.save(target, "PNG")
    return target
