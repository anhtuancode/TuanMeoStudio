"""Rebuild 'Bẫy Siêu Thị' (chu_de_bay_tam_ly_bo_cuc_sieu_thi_4b8a) to >9/10 Clean 2D Flat Vector standard.

- 8 unique full-bleed 1080x1920 2D flat vector cartoon scenes ($0, cool/contrast palettes — zero orange walls!)
- Single locked subtitle Y-axis (0.19 = 365px), ALL CAPS, zero '|', zero compound splits, 100% parity
- Fixed non-smiling panic expression & attached hands/arms (zero floating fists, zero stray blue cylinder)
- comedy_silence -60dB (0.4s) anchored at 'chẳng hề' (Scene 06), 400ms loop tail with NO BGM fade-out
- Final export: output_vi_sieuthi_v2.mp4 (1080x1920, 24fps, 100% Hard Cut)
"""
from __future__ import annotations

import json
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

PROJECT_DIR = ROOT / "projects" / "chu_de_bay_tam_ly_bo_cuc_sieu_thi_4b8a"
SCENES_DIR = PROJECT_DIR / "scenes"
FONT_PATH = ROOT / "assets" / "fonts" / "BeVietnamPro-ExtraBold.ttf"
W, H = 1080, 1920
FPS = 30  # Internal render_short timeline fps; final output_vi_sieuthi_v2.mp4 is cleanly encoded at 24fps.
INK = (20, 24, 38, 255)
WHITE = (255, 255, 255, 255)
NAVY_DARK = (14, 24, 52, 255)
TEAL = (13, 148, 136, 255)
CYAN = (34, 211, 238, 255)
EMERALD = (16, 185, 129, 255)
GREEN_DARK = (5, 150, 105, 255)
GOLD = (250, 204, 21, 255)
RED = (239, 68, 68, 255)
CRIMSON = (185, 28, 28, 255)
SKY = (56, 189, 248, 255)
ORANGE_HOODY = "#F97316"

from stickman_compositor import (
    avoid_subtitle_overlap,
    detect_letterbox_edges,
    render_stickman_rgba,
)

SUBTITLE_BOX_TOP = (int(W * 0.08), int(H * 0.14), int(W * 0.92), int(H * 0.25))


def _font(size: int) -> ImageFont.FreeTypeFont:
    if FONT_PATH.is_file():
        return ImageFont.truetype(str(FONT_PATH), max(12, int(size)))
    return ImageFont.load_default()


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def _ease_out_back(u: float, s: float = 1.45) -> float:
    t = _clamp01(u) - 1.0
    return 1.0 + t * t * ((s + 1.0) * t + s)


def _ease_out_cubic(u: float) -> float:
    t = _clamp01(u)
    return 1.0 - (1.0 - t) ** 3


def _gradient_bg(top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int], grain: float = 1.4) -> Image.Image:
    y = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    t = np.array(top_rgb, dtype=np.float32)[None, None, :]
    b = np.array(bot_rgb, dtype=np.float32)[None, None, :]
    arr = np.broadcast_to(t * (1.0 - y) + b * y, (H, W, 3)).copy()
    if grain > 0:
        arr += np.random.default_rng(77).normal(0.0, grain, (H, W, 1)).astype(np.float32)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")


def _draw_shadow_oval(canvas: Image.Image, cx: int, cy: int, rx: int, ry: int, alpha: int = 85) -> None:
    ov = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(ov).ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(8, 12, 24, alpha))
    canvas.alpha_composite(ov.filter(ImageFilter.GaussianBlur(radius=12)))


def _paste_centered(canvas: Image.Image, sprite: Image.Image, cx: float, cy: float, scale: float = 1.0) -> None:
    sc = max(0.05, float(scale))
    sp = sprite.resize((max(4, int(round(sprite.width * sc))), max(4, int(round(sprite.height * sc)))), Image.Resampling.BILINEAR) if abs(sc - 1.0) > 0.01 else sprite
    canvas.alpha_composite(sp, (int(round(cx - sp.width / 2)), int(round(cy - sp.height / 2))))


def _draw_pill(d: ImageDraw.ImageDraw, cx: float, cy: float, text: str, fill, text_fill=WHITE, font_size: int = 32, pad_x: int = 28, pad_y: int = 12, border_w: int = 5) -> None:
    f = _font(font_size)
    bb = d.textbbox((0, 0), text, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x0, y0 = int(cx - tw / 2 - pad_x), int(cy - th / 2 - pad_y)
    x1, y1 = int(cx + tw / 2 + pad_x), int(cy + th / 2 + pad_y)
    d.rounded_rectangle((x0, y0, x1, y1), radius=(y1 - y0) // 2, fill=fill, outline=INK, width=border_w)
    d.text((cx, cy), text, fill=text_fill, font=f, anchor="mm")


def _draw_ground(d: ImageDraw.ImageDraw, y_top: int, col, line_col=(125, 211, 252, 150)) -> None:
    d.rectangle((0, y_top, W, H), fill=col)
    d.line((0, y_top, W, y_top), fill=line_col, width=5)


def _draw_milk_carton(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float) -> None:
    bw, bh = s * 0.48, s * 0.62
    # Main body
    d.rounded_rectangle((cx - bw / 2, cy - bh * 0.30, cx + bw / 2, cy + bh * 0.70), radius=8, fill=WHITE, outline=INK, width=5)
    # Blue label band
    d.rectangle((cx - bw / 2 + 3, cy + bh * 0.06, cx + bw / 2 - 3, cy + bh * 0.42), fill=(56, 189, 248, 255))
    # Milk drop icon
    d.ellipse((cx - bw * 0.14, cy + bh * 0.16, cx + bw * 0.14, cy + bh * 0.34), fill=WHITE)
    # Gable roof top
    d.polygon([(cx - bw / 2, cy - bh * 0.30), (cx - bw * 0.32, cy - bh * 0.62), (cx + bw * 0.32, cy - bh * 0.62), (cx + bw / 2, cy - bh * 0.30)], fill=(186, 230, 253, 255), outline=INK, width=5)
    # Blue cap
    cap_x0, cap_y0 = int(round(cx + bw * 0.02)), int(round(cy - bh * 0.74))
    cap_x1, cap_y1 = max(cap_x0 + 4, int(round(cx + bw * 0.32))), max(cap_y0 + 4, int(round(cy - bh * 0.56)))
    cap_r = max(1, min(5, (cap_x1 - cap_x0) // 2, (cap_y1 - cap_y0) // 2))
    d.rounded_rectangle((cap_x0, cap_y0, cap_x1, cap_y1), radius=cap_r, fill=(14, 116, 144, 255), outline=INK, width=max(2, min(4, int(s * 0.03))))


def _draw_egg_tray(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float) -> None:
    d.rounded_rectangle((cx - s * 0.46, cy - s * 0.10, cx + s * 0.46, cy + s * 0.24), radius=10, fill=(217, 194, 160, 255), outline=INK, width=4)
    for ox in (-0.28, 0.0, 0.28):
        d.ellipse((cx + ox * s - s * 0.12, cy - s * 0.32, cx + ox * s + s * 0.12, cy - s * 0.02), fill=(254, 249, 195, 255), outline=INK, width=4)


def _draw_snack_bag(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float, fill) -> None:
    d.rounded_rectangle((cx - s * 0.34, cy - s * 0.44, cx + s * 0.34, cy + s * 0.44), radius=10, fill=fill, outline=INK, width=5)
    d.line((cx - s * 0.34, cy - s * 0.32, cx + s * 0.34, cy - s * 0.32), fill=INK, width=4)
    d.line((cx - s * 0.34, cy + s * 0.32, cx + s * 0.34, cy + s * 0.32), fill=INK, width=4)
    d.ellipse((cx - s * 0.18, cy - s * 0.14, cx + s * 0.18, cy + s * 0.16), fill=GOLD, outline=INK, width=3)


def _draw_soda_can(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float, fill=(239, 68, 68, 255)) -> None:
    d.rounded_rectangle((cx - s * 0.22, cy - s * 0.38, cx + s * 0.22, cy + s * 0.38), radius=10, fill=fill, outline=INK, width=4)
    d.line((cx - s * 0.20, cy - s * 0.24, cx + s * 0.20, cy - s * 0.24), fill=WHITE, width=5)
    d.ellipse((cx - s * 0.10, cy - s * 0.04, cx + s * 0.10, cy + s * 0.14), fill=WHITE)


def _draw_choco_bar(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float) -> None:
    d.rounded_rectangle((cx - s * 0.40, cy - s * 0.20, cx + s * 0.40, cy + s * 0.20), radius=7, fill=(120, 53, 15, 255), outline=INK, width=4)
    d.rectangle((cx - s * 0.40, cy - s * 0.20, cx - s * 0.05, cy + s * 0.20), fill=(239, 68, 68, 255), outline=INK, width=4)


def _draw_big_wire_cart(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float, *, fill_snacks: bool = False, tiny_milk: bool = False, two_tier: bool = False) -> None:
    # Basket polygon
    pts = [(cx - s * 0.56, cy - s * 0.28), (cx + s * 0.58, cy - s * 0.28), (cx + s * 0.42, cy + s * 0.34), (cx - s * 0.38, cy + s * 0.34)]
    if fill_snacks:
        _draw_snack_bag(d, cx - s * 0.26, cy - s * 0.50, s * 0.48, (250, 204, 21, 255))
        _draw_snack_bag(d, cx + s * 0.22, cy - s * 0.54, s * 0.52, (244, 114, 182, 255))
        _draw_snack_bag(d, cx - s * 0.02, cy - s * 0.72, s * 0.46, (52, 211, 153, 255))
        _draw_soda_can(d, cx + s * 0.40, cy - s * 0.40, s * 0.38, SKY)
        _draw_choco_bar(d, cx - s * 0.34, cy - s * 0.24, s * 0.38)
    if two_tier:
        # Giant crimson warning pile above dashed cut line
        d.ellipse((cx - s * 0.62, cy - s * 1.10, cx + s * 0.62, cy - s * 0.08), fill=(220, 38, 38, 170))
        _draw_snack_bag(d, cx - s * 0.28, cy - s * 0.56, s * 0.54, (250, 204, 21, 255))
        _draw_snack_bag(d, cx + s * 0.24, cy - s * 0.60, s * 0.56, (244, 114, 182, 255))
        _draw_snack_bag(d, cx + s * 0.02, cy - s * 0.88, s * 0.50, (52, 211, 153, 255))
        _draw_soda_can(d, cx - s * 0.42, cy - s * 0.42, s * 0.42, (239, 68, 68, 255))
        _draw_soda_can(d, cx + s * 0.42, cy - s * 0.36, s * 0.40, SKY)
        _draw_choco_bar(d, cx - s * 0.06, cy - s * 0.36, s * 0.44)
    # Basket fill
    d.polygon(pts, fill=(226, 232, 240, 120) if not two_tier else (16, 185, 129, 130), outline=INK, width=7)
    if tiny_milk or two_tier:
        _draw_milk_carton(d, cx - s * 0.14, cy + s * 0.08, s * 0.40 if tiny_milk else s * 0.36)
    if two_tier:
        _draw_egg_tray(d, cx + s * 0.18, cy + s * 0.18, s * 0.38)
    # Wire grid lines
    for gx in (-0.28, -0.06, 0.16, 0.36):
        d.line((cx + s * gx, cy - s * 0.26, cx + s * (gx - 0.05), cy + s * 0.32), fill=(71, 85, 105, 220), width=4)
    for gy in (-0.08, 0.12):
        d.line((cx - s * 0.50, cy + s * gy, cx + s * 0.52, cy + s * gy), fill=(71, 85, 105, 220), width=4)
    # Handle + lower frame + wheels
    d.line([(cx - s * 0.78, cy - s * 0.44), (cx - s * 0.58, cy - s * 0.44), (cx - s * 0.38, cy + s * 0.34), (cx - s * 0.32, cy + s * 0.52), (cx + s * 0.38, cy + s * 0.52)], fill=(203, 213, 225, 255), width=11, joint="curve")
    d.line([(cx - s * 0.78, cy - s * 0.44), (cx - s * 0.58, cy - s * 0.44)], fill=RED, width=14)
    for wx in (-0.26, 0.32):
        d.ellipse((cx + s * wx - s * 0.11, cy + s * 0.48, cx + s * wx + s * 0.11, cy + s * 0.70), fill=(30, 41, 59, 255), outline=WHITE, width=4)
    if two_tier:
        # Glowing white dashed horizontal divider line
        for dx in range(int(cx - s * 0.68), int(cx + s * 0.68), 34):
            d.line((dx, cy - s * 0.16, dx + 20, cy - s * 0.16), fill=WHITE, width=7)


def _draw_receipt(d: ImageDraw.ImageDraw, cx: float, y_top: float, w: float, h: float, total_txt: str) -> None:
    d.rounded_rectangle((cx - w / 2, y_top, cx + w / 2, y_top + h), radius=8, fill=WHITE, outline=INK, width=5)
    yy = y_top + 28
    while yy < y_top + h - 70:
        d.line((cx - w * 0.36, yy, cx + w * 0.36, yy), fill=(148, 163, 184, 255), width=5)
        yy += 24
    if h >= 130:
        d.line((cx - w * 0.40, y_top + h - 54, cx + w * 0.40, y_top + h - 54), fill=CRIMSON, width=4)
        d.text((cx, y_top + h - 28), total_txt, fill=CRIMSON, font=_font(24), anchor="mm")


def _draw_red_x(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, width: int = 16) -> None:
    d.line((cx - r, cy - r, cx + r, cy + r), fill=INK, width=width + 8)
    d.line((cx - r, cy + r, cx + r, cy - r), fill=INK, width=width + 8)
    d.line((cx - r, cy - r, cx + r, cy + r), fill=RED, width=width)
    d.line((cx - r, cy + r, cx + r, cy - r), fill=RED, width=width)


def _draw_exclam_badge(size: int = 128) -> Image.Image:
    ss = 3
    s = size * ss
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    p = int(s * 0.08)
    d.ellipse((p, p, s - p, s - p), fill=RED, outline=INK, width=int(s * 0.06))
    cx = s / 2
    d.rounded_rectangle((cx - s * 0.07, s * 0.22, cx + s * 0.07, s * 0.60), radius=int(s * 0.05), fill=WHITE)
    d.ellipse((cx - s * 0.075, s * 0.66, cx + s * 0.075, s * 0.81), fill=WHITE)
    return im.resize((size, size), Image.Resampling.LANCZOS)


def _draw_bulb_badge(size: int = 112) -> Image.Image:
    ss = 3
    s = size * ss
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = s / 2
    d.ellipse((s * 0.20, s * 0.12, s * 0.80, s * 0.68), fill=GOLD, outline=INK, width=int(s * 0.05))
    d.rounded_rectangle((s * 0.36, s * 0.64, s * 0.64, s * 0.84), radius=14, fill=(148, 163, 184, 255), outline=INK, width=int(s * 0.04))
    for ang in (-145, -110, -70, -35):
        a = math.radians(ang)
        d.line((cx + math.cos(a) * s * 0.34, s * 0.40 + math.sin(a) * s * 0.34, cx + math.cos(a) * s * 0.46, s * 0.40 + math.sin(a) * s * 0.46), fill=GOLD, width=int(s * 0.035))
    return im.resize((size, size), Image.Resampling.LANCZOS)


def _draw_hand_basket(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float) -> None:
    _draw_milk_carton(d, cx - s * 0.20, cy - s * 0.26, s * 0.56)
    _draw_egg_tray(d, cx + s * 0.22, cy - s * 0.14, s * 0.52)
    pts = [(cx - s * 0.56, cy - s * 0.08), (cx + s * 0.56, cy - s * 0.08), (cx + s * 0.42, cy + s * 0.46), (cx - s * 0.42, cy + s * 0.46)]
    d.polygon(pts, fill=(20, 184, 166, 255), outline=INK, width=6)
    for gx in (-0.24, 0.0, 0.24):
        d.line((cx + s * gx, cy + s * 0.04, cx + s * (gx * 0.8), cy + s * 0.36), fill=(15, 118, 110, 255), width=6)
    d.arc((cx - s * 0.36, cy - s * 0.62, cx + s * 0.36, cy + s * 0.04), 180, 360, fill=INK, width=10)
    d.arc((cx - s * 0.36, cy - s * 0.62, cx + s * 0.36, cy + s * 0.04), 180, 360, fill=WHITE, width=4)


def _draw_butterfly(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float, flap: float) -> None:
    fw = s * (0.45 + 0.55 * abs(math.cos(flap)))
    for side in (-1, 1):
        d.ellipse((cx + side * fw * 0.5 - fw * 0.55, cy - s * 0.46, cx + side * fw * 0.5 + fw * 0.55, cy + s * 0.10), fill=WHITE, outline=(148, 163, 184, 255), width=2)
        d.ellipse((cx + side * fw * 0.35 - fw * 0.38, cy - s * 0.02, cx + side * fw * 0.35 + fw * 0.38, cy + s * 0.40), fill=(226, 232, 240, 255), outline=(148, 163, 184, 255), width=2)
    d.line((cx, cy - s * 0.32, cx, cy + s * 0.36), fill=(71, 85, 105, 255), width=3)


def _draw_wallet_empty(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float) -> None:
    d.polygon([(cx - s * 0.50, cy - s * 0.12), (cx + s * 0.50, cy - s * 0.12), (cx + s * 0.36, cy + s * 0.28), (cx - s * 0.36, cy + s * 0.28)], fill=(51, 30, 18, 255), outline=INK, width=5)
    d.rounded_rectangle((cx - s * 0.52, cy - s * 0.34, cx + s * 0.52, cy - s * 0.04), radius=14, fill=(146, 64, 14, 255), outline=INK, width=5)


def _make_bgs() -> list[Image.Image]:
    # 1. Diagonal split sky-blue vs crimson on cool slate-navy lower stage
    bg1 = _gradient_bg((34, 56, 98), (28, 46, 82))
    split = Image.new("RGBA", (W, 960), (0, 0, 0, 0))
    sd = ImageDraw.Draw(split)
    sd.polygon([(0, 0), (590, 0), (490, 960), (0, 960)], fill=(14, 116, 144, 255))
    sd.polygon([(590, 0), (W, 0), (W, 960), (490, 960)], fill=(153, 27, 27, 255))
    sd.line((590, 0, 490, 960), fill=GOLD, width=9)
    sd.line((0, 956, W, 956), fill=GOLD, width=6)
    bg1.alpha_composite(split, (0, 0))
    _draw_ground(ImageDraw.Draw(bg1), 1495, (56, 84, 134, 255))

    # 2. Cool icy-white / pale mint-green / sky-blue perspective supermarket aisle
    bg2 = _gradient_bg((186, 230, 253), (236, 253, 245))
    d2 = ImageDraw.Draw(bg2)
    # Perspective side walls/shelves converging to (540, 740)
    d2.polygon([(0, 360), (350, 620), (350, 980), (0, 1480)], fill=(167, 243, 208, 255), outline=(13, 148, 136, 255), width=6)
    d2.polygon([(W, 360), (730, 620), (730, 980), (W, 1480)], fill=(186, 230, 253, 255), outline=(14, 116, 144, 255), width=6)
    # Glowing cyan distant dairy refrigerator at vanishing point!
    d2.rounded_rectangle((395, 580, 685, 920), radius=18, fill=(207, 250, 254, 255), outline=(6, 182, 212, 255), width=9)
    for sx in (492, 588):
        d2.line((sx, 588, sx, 912), fill=(14, 116, 144, 255), width=5)
    for r_y in (665, 760, 845):
        d2.line((405, r_y, 675, r_y), fill=(103, 232, 249, 255), width=6)
    for mx in (428, 464, 524, 560, 622, 656):
        d2.rectangle((mx - 12, 624, mx + 12, 661), fill=WHITE, outline=(14, 116, 144, 255), width=2)
        d2.rectangle((mx - 12, 718, mx + 12, 756), fill=(254, 249, 195, 255), outline=(161, 98, 7, 255), width=2)
    # Fresh veggies (left) & apples (right) on near edges
    for rx, ry in ((75, 1390), (130, 1420), (92, 1345)):
        d2.ellipse((rx - 32, ry - 32, rx + 32, ry + 32), fill=(22, 163, 74, 255), outline=INK, width=4)
    for rx, ry in ((990, 1395), (945, 1428), (975, 1348)):
        d2.ellipse((rx - 28, ry - 28, rx + 28, ry + 28), fill=RED, outline=INK, width=4)
    _draw_ground(d2, 1480, (203, 213, 225, 255), (100, 116, 139, 160))

    # 3. Deep navy Blueprint Z-maze floorplan
    bg3 = _gradient_bg((16, 30, 64), (24, 42, 82))
    d3 = ImageDraw.Draw(bg3)
    for x in range(0, W + 1, 90):
        d3.line((x, 0, x, H), fill=(56, 189, 248, 30), width=2)
    for y in range(0, H + 1, 90):
        d3.line((0, y, W, y), fill=(56, 189, 248, 30), width=2)
    # Map card (lowered slightly to keep crisp gap below 2-line subtitle)
    d3.rounded_rectangle((110, 515, 970, 995), radius=28, fill=(22, 46, 86, 255), outline=CYAN, width=6)
    # Z-shaped rectangular shelving aisles
    for rx0, ry0, rx1, ry1 in ((180, 602, 740, 665), (340, 735, 900, 798), (180, 862, 740, 922)):
        d3.rounded_rectangle((rx0, ry0, rx1, ry1), radius=12, fill=(51, 88, 132, 255), outline=(125, 211, 252, 255), width=4)
    _draw_ground(d3, 1495, (44, 68, 114, 255), (56, 189, 248, 165))

    # 4. Bright cool sky-blue & crisp white snack aisle (NO orange walls!)
    bg4 = _gradient_bg((186, 230, 253), (240, 249, 255))
    d4 = ImageDraw.Draw(bg4)
    # Left & right tall metal shelf racks packed at eye level
    for sx0, sx1 in ((0, 300), (780, W)):
        d4.rectangle((sx0, 420, sx1, 1480), fill=(226, 232, 240, 255), outline=(71, 85, 105, 255), width=6)
        for ry in (560, 760, 960, 1160):
            d4.line((sx0, ry, sx1, ry), fill=(51, 65, 85, 255), width=10)
            for k, col in enumerate(((250, 204, 21, 255), (52, 211, 153, 255), (244, 114, 182, 255))):
                px = sx0 + 55 + k * 90
                _draw_snack_bag(d4, px, ry - 52, 86, col)
    # Glossy red starburst promo tags (blank base for vector SALE!)
    for tx, ty in ((245, 590), (835, 790)):
        d4.ellipse((tx - 66, ty - 42, tx + 66, ty + 42), fill=RED, outline=INK, width=5)
        d4.text((tx, ty), "SALE!", fill=GOLD, font=_font(28), anchor="mm")
    _draw_ground(d4, 1480, (191, 219, 254, 255), (56, 189, 248, 170))

    # 5. Deep navy 2-spotlight cart comparison Infographic stage
    bg5 = _gradient_bg((18, 32, 66), (26, 42, 78))
    sp_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    spd = ImageDraw.Draw(sp_ov)
    spd.ellipse((45, 480, 515, 920), fill=(56, 189, 248, 52))
    spd.ellipse((565, 480, 1035, 920), fill=(250, 204, 21, 56))
    bg5.alpha_composite(sp_ov.filter(ImageFilter.GaussianBlur(radius=30)))
    _draw_ground(ImageDraw.Draw(bg5), 1495, (48, 72, 118, 255), (56, 189, 248, 150))

    # 6. Midnight navy + crimson/gold comic shockburst rays (Twist — clean slate floor!)
    bg6 = _gradient_bg((26, 38, 72), (34, 34, 66))
    cx, cy = W // 2, 760
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for k in range(18):
        a0 = k * (2 * math.pi / 18.0)
        a1 = a0 + 0.14
        od.polygon([(cx, cy), (cx + math.cos(a0) * 1400, cy + math.sin(a0) * 1400), (cx + math.cos(a1) * 1400, cy + math.sin(a1) * 1400)], fill=(239, 68, 68, 58) if k % 2 == 0 else (250, 204, 21, 40))
    bg6.alpha_composite(ov)
    _draw_ground(ImageDraw.Draw(bg6), 1500, (58, 72, 116, 255), (248, 113, 113, 180))

    # 7. Fresh pale mint-green & icy-white minimalist supermarket room (card pushed cleanly below 2-line subtitle)
    bg7 = _gradient_bg((209, 250, 229), (240, 253, 250))
    d7 = ImageDraw.Draw(bg7)
    d7.rounded_rectangle((70, 505, 1010, 975), radius=34, fill=WHITE, outline=(110, 231, 183, 255), width=6)
    _draw_ground(d7, 1485, (167, 243, 208, 255), (16, 185, 129, 175))

    # 8. Twilight navy + warm gold bokeh close-up loop ending
    bg8 = _gradient_bg((14, 24, 54), (24, 32, 62))
    bk = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bkd = ImageDraw.Draw(bk)
    rng = random.Random(707)
    for _ in range(26):
        bx, by = rng.randint(20, W - 20), rng.randint(40, 1420)
        if 300 < bx < 780 and 480 < by < 1200:
            continue
        r = rng.randint(38, 110)
        bkd.ellipse((bx - r, by - r, bx + r, by + r), fill=rng.choice([(250, 204, 21, 36), (245, 158, 11, 28), (56, 189, 248, 28), (45, 212, 191, 28)]))
    bg8.alpha_composite(bk.filter(ImageFilter.GaussianBlur(radius=18)))
    d8 = ImageDraw.Draw(bg8)
    # Faint corner milk + receipt hints bridging to Scene 01
    _draw_milk_carton(d8, 112, 148, 92)
    _draw_receipt(d8, 958, 98, 72, 106, "500K")
    _draw_ground(d8, 1500, (44, 66, 108, 255), (250, 204, 21, 130))

    return [bg1, bg2, bg3, bg4, bg5, bg6, bg7, bg8]


def _make_que(expr: str, pose: str, *, facing: str = "front", prop: str = "none", h_px: int = 720, talk: bool = False) -> Image.Image:
    return render_stickman_rgba(
        {"id": "nguoi_que_giai_ma", "outfit_type": "hoodie", "outfit_color": ORANGE_HOODY, "headgear": "glasses", "expression": expr, "pose": pose, "facing": facing, "prop": prop},
        target_height=h_px, supersample=3, talk_open=talk,
    )


def _open_ffmpeg(out_mp4: Path) -> subprocess.Popen:
    from render_short import find_binary
    return subprocess.Popen(
        [find_binary("ffmpeg"), "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", "-an", str(out_mp4)],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )


def _encode_scene(out_mp4: Path, out_png: Path, frames: int, fn) -> None:
    proc = _open_ffmpeg(out_mp4)
    mid = max(0, min(frames - 1, frames // 2))
    assert proc.stdin is not None
    try:
        for i in range(frames):
            fr = fn(i, frames).convert("RGB")
            if i == mid:
                fr.save(out_png, "PNG")
            proc.stdin.write(fr.tobytes())
    finally:
        proc.stdin.close()
        err = proc.stderr.read() if proc.stderr else b""
        if proc.wait() != 0:
            raise RuntimeError(f"FFmpeg encode failed {out_mp4.name}: {err.decode('utf-8', 'replace')[-500:]}")


def _build_scenes(durations_sec: list[float]) -> None:
    bgs = _make_bgs()
    for idx, bg in enumerate(bgs, 1):
        p = SCENES_DIR / f"scene_{idx:02d}_bg.png"
        bg.convert("RGB").save(p, "PNG")
        bad = detect_letterbox_edges(p, border_px=20)
        if bad:
            raise RuntimeError(f"Full-bleed fail on {p.name}: {bad}")

    exclam = _draw_exclam_badge(126)
    bulb = _draw_bulb_badge(110)

    s1_a, s1_at = _make_que("happy", "standing", facing="left", h_px=720), _make_que("happy", "standing", facing="left", h_px=720, talk=True)
    s1_b, s1_bt = _make_que("shocked", "panicking", facing="front", h_px=720), _make_que("shocked", "panicking", facing="front", h_px=720, talk=True)
    s2_q, s2_qt = _make_que("suspicious", "pointing_side", facing="right", h_px=700), _make_que("suspicious", "pointing_side", facing="right", h_px=700, talk=True)
    s3_q, s3_qt = _make_que("neutral", "pointing_up", facing="right", h_px=690), _make_que("neutral", "pointing_up", facing="right", h_px=690, talk=True)
    s4_q, s4_qt = _make_que("sweating", "standing", facing="right", h_px=710), _make_que("sweating", "standing", facing="right", h_px=710, talk=True)
    s5_q, s5_qt = _make_que("suspicious", "leaning", facing="right", h_px=700), _make_que("suspicious", "leaning", facing="right", h_px=700, talk=True)
    s6_q, s6_qt = _make_que("angry_purple", "panicking", facing="front", h_px=700), _make_que("angry_purple", "panicking", facing="front", h_px=700, talk=True)
    s7_q, s7_qt = _make_que("happy", "pointing_side", facing="right", h_px=700), _make_que("happy", "pointing_side", facing="right", h_px=700, talk=True)
    s8_q, s8_qt = _make_que("wink", "pointing_side", facing="front", h_px=860), _make_que("wink", "pointing_side", facing="front", h_px=860, talk=True)

    # SCENE 01: Diagonal Split (30K milk vs overflowing cart + curling receipt -> 500.000Đ?!)
    def r1(i: int, n: int) -> Image.Image:
        t = i / FPS
        fr = bgs[0].copy()
        d = ImageDraw.Draw(fr)
        _draw_milk_carton(d, 255, 680, 210)
        _draw_pill(d, 255, 865, "30K", (14, 116, 144, 255), GOLD, font_size=40, pad_x=34)
        _draw_big_wire_cart(d, 745, 725, 195, fill_snacks=True)
        rec_h = 110 + 185 * _ease_out_cubic(max(0.0, t - 0.5) / 1.2)
        _draw_receipt(d, 938, 495, 128, rec_h, "500K" if t >= 1.4 else "30K")
        if t >= 1.35:
            _draw_pill(d, 785, 875, "500.000Đ?!", CRIMSON, GOLD, font_size=36, pad_x=26)
        _draw_shadow_oval(fr, 515, 1510, 155, 28)
        talk = (i // 5) % 2 == 0
        if t < 1.35:
            _paste_centered(fr, s1_at if talk else s1_a, 515, 1190, 1.0)
        else:
            _paste_centered(fr, s1_bt if talk else s1_b, 515, 1190 + math.sin(t * 16) * 4, 1.0)
            bx, by = avoid_subtitle_overlap(745, 1020, exclam.width, exclam.height, SUBTITLE_BOX_TOP, W, H, min_gap_px=24)
            fr.alpha_composite(exclam, (bx, by))
        return fr

    # SCENE 02: Cool perspective aisle + glowing fridge + target circle + SỮA & TRỨNG
    def r2(i: int, n: int) -> Image.Image:
        t = i / FPS
        u = _clamp01(i / max(1, n - 1))
        base = bgs[1]
        z = 1.0 + 0.10 * _ease_out_cubic(u)
        zw, zh = int(W * z), int(H * z)
        fr = base.resize((zw, zh), Image.Resampling.BILINEAR).crop(((zw - W) // 2, int((zh - H) * 0.35), (zw - W) // 2 + W, int((zh - H) * 0.35) + H))
        d = ImageDraw.Draw(fr)
        if t >= 0.7:
            p = _ease_out_back((t - 0.7) / 0.32)
            rad = int(165 * min(1.06, p))
            d.ellipse((540 - rad, 765 - rad, 540 + rad, 765 + rad), outline=RED, width=10)
            _draw_pill(d, 540, 560, "SỮA & TRỨNG", CRIMSON, WHITE, font_size=34, pad_x=28)
        _draw_shadow_oval(fr, 275, 1495, 145, 26)
        _paste_centered(fr, s2_qt if (i // 5) % 2 == 0 else s2_q, 275, 1185, 1.0)
        return fr

    # SCENE 03: Blueprint Z-maze + animated golden dashed path + lightbulb (ZERO blue cylinder!)
    path_pts = [(195, 955), (880, 955), (880, 830), (200, 830), (200, 700), (880, 700), (880, 568)]

    def r3(i: int, n: int) -> Image.Image:
        u = _clamp01(i / max(1, n - 1))
        fr = bgs[2].copy()
        d = ImageDraw.Draw(fr)
        _draw_pill(d, 235, 965, "CỬA VÀO", GREEN_DARK, WHITE, font_size=26, pad_x=18, pad_y=8, border_w=4)
        _draw_pill(d, 805, 558, "SỮA & TRỨNG", CRIMSON, WHITE, font_size=26, pad_x=18, pad_y=8, border_w=4)
        # Progressive animated golden path across Z-maze
        segs = [(path_pts[k], path_pts[k + 1]) for k in range(len(path_pts) - 1)]
        tot_len = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in segs)
        rem = tot_len * min(1.0, u * 1.25)
        for a, b in segs:
            if rem <= 0:
                break
            slen = math.hypot(b[0] - a[0], b[1] - a[1])
            f_end = min(1.0, rem / max(1.0, slen))
            steps = max(1, int(slen * f_end / 28))
            for s_i in range(0, steps, 2):
                p0 = (a[0] + (b[0] - a[0]) * (s_i / max(1, slen / 28)), a[1] + (b[1] - a[1]) * (s_i / max(1, slen / 28)))
                p1 = (a[0] + (b[0] - a[0]) * min(f_end, (s_i + 1) / max(1, slen / 28)), a[1] + (b[1] - a[1]) * min(f_end, (s_i + 1) / max(1, slen / 28)))
                d.line((p0, p1), fill=GOLD, width=10)
            rem -= slen
        _draw_shadow_oval(fr, 275, 1505, 145, 26)
        _paste_centered(fr, s3_qt if (i // 5) % 2 == 0 else s3_q, 275, 1195, 1.0)
        bx, by = avoid_subtitle_overlap(465, 985, bulb.width, bulb.height, SUBTITLE_BOX_TOP, W, H, min_gap_px=24)
        fr.alpha_composite(bulb, (bx, by))
        return fr

    # SCENE 04: Cool sky-blue snack aisle + 3 snacks flying into cart
    def r4(i: int, n: int) -> Image.Image:
        t = i / FPS
        fr = bgs[3].copy()
        d = ImageDraw.Draw(fr)
        _draw_big_wire_cart(d, 700, 1290, 150, fill_snacks=t > 1.4)
        for k, (sx0, sy0, kind) in enumerate(((260, 620, "snack"), (820, 640, "soda"), (280, 820, "choco"))):
            ph = _clamp01((t - k * 0.45) / 0.85)
            if 0.0 < ph < 1.0:
                ix = sx0 + (700 - sx0) * ph
                iy = sy0 + (1230 - sy0) * ph - math.sin(ph * math.pi) * 110
                if kind == "snack":
                    _draw_snack_bag(d, ix, iy, 92, GOLD)
                elif kind == "soda":
                    _draw_soda_can(d, ix, iy, 82, SKY)
                else:
                    _draw_choco_bar(d, ix, iy, 92)
        _draw_shadow_oval(fr, 340, 1500, 145, 26)
        _paste_centered(fr, s4_qt if (i // 5) % 2 == 0 else s4_q, 340, 1185, 1.0)
        return fr

    # SCENE 05: 2-spotlight Infographic — oversized empty cart -> overflowing cart
    def r5(i: int, n: int) -> Image.Image:
        t = i / FPS
        fr = bgs[4].copy()
        d = ImageDraw.Draw(fr)
        _draw_big_wire_cart(d, 285, 675, 160, tiny_milk=True)
        _draw_pill(d, 285, 865, "TRỐNG HOÁC", CRIMSON, WHITE, font_size=30, pad_x=22)
        if t >= 0.45:
            d.line([(425, 610), (540, 560), (645, 610)], fill=GOLD, width=12, joint="curve")
            d.polygon([(666, 624), (620, 624), (646, 586)], fill=GOLD)
        if t >= 0.65:
            _draw_big_wire_cart(d, 795, 695, 160, fill_snacks=True)
            _draw_pill(d, 795, 865, "NHẶT ĐẦY Ú!", (245, 158, 11, 255), INK, font_size=30, pad_x=22)
        _draw_shadow_oval(fr, 300, 1505, 145, 26)
        _paste_centered(fr, s5_qt if (i // 5) % 2 == 0 else s5_q, 300, 1195, 1.0)
        return fr

    # SCENE 06: Twist — 2-tier sliced cart + slamming BỐC ĐỒNG >50%! + attached arm wallet w/ 2 butterflies
    def r6(i: int, n: int) -> Image.Image:
        t = i / FPS
        fr = bgs[5].copy()
        # 4-frame micro shake right when stamp slams
        dx, dy = (int(math.sin(i * 2.7) * 10), int(math.cos(i * 3.1) * 8)) if 1.6 <= t < 1.8 else (0, 0)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        _draw_big_wire_cart(d, 540, 745, 200, two_tier=True)
        _draw_pill(d, 305, 875, "ĐỊNH MUA: SỮA", GREEN_DARK, WHITE, font_size=28, pad_x=20)
        if t >= 1.1:
            sc = 1.0 + 0.10 * math.sin((t - 1.1) * 18) * max(0.0, 1.0 - (t - 1.1) * 2.0)
            st = Image.new("RGBA", (470, 112), (0, 0, 0, 0))
            sd = ImageDraw.Draw(st)
            sd.rounded_rectangle((8, 8, 462, 104), radius=18, fill=CRIMSON, outline=GOLD, width=8)
            sd.text((235, 56), "BỐC ĐỒNG: >50%!", fill=GOLD, font=_font(38), anchor="mm")
            _paste_centered(layer, st.rotate(-6, resample=Image.Resampling.BICUBIC, expand=True), 725, 545, sc)
        fr.alpha_composite(layer, (dx, dy))
        d = ImageDraw.Draw(fr)
        _draw_shadow_oval(fr, 470, 1515, 155, 28)
        _paste_centered(fr, s6_qt if (i // 5) % 2 == 0 else s6_q, 470, 1200, 1.0)
        # Empty upside-down wallet beside right hand with 2 fluttering white butterflies
        wx, wy = 755, 1245
        _draw_wallet_empty(d, wx, wy, 128)
        for k in range(2):
            bt = t * 1.15 + k * 0.6
            _draw_butterfly(d, wx - 22 + k * 46 + math.sin(bt * 4.5) * 24, wy - 12 - (bt % 1.5) * 92, 26, bt * 14.0)
        return fr

    # SCENE 07: Fresh mint room — X cart + outer-wall green map + que holding teal hand basket
    def r7(i: int, n: int) -> Image.Image:
        t = i / FPS
        fr = bgs[6].copy()
        d = ImageDraw.Draw(fr)
        # Upper-left: giant cart crossed out
        _draw_big_wire_cart(d, 305, 710, 125)
        _draw_red_x(d, 305, 710, 102, width=16)
        _draw_pill(d, 305, 895, "BỎ XE TO", CRIMSON, WHITE, font_size=30, pad_x=24)
        # Upper-right: mini perimeter map + glowing green arrow straight to milk
        d.rounded_rectangle((610, 550, 950, 825), radius=20, fill=(236, 253, 245, 255), outline=GREEN_DARK, width=6)
        d.rectangle((695, 625, 855, 745), fill=(203, 213, 225, 255), outline=(100, 116, 139, 255), width=4)
        d.line([(650, 792), (650, 590), (882, 590)], fill=EMERALD, width=12, joint="curve")
        d.polygon([(908, 590), (872, 570), (872, 610)], fill=EMERALD)
        _draw_milk_carton(d, 908, 648, 72)
        d.ellipse((900, 522, 976, 598), fill=EMERALD, outline=INK, width=5)
        d.line([(920, 562), (934, 576), (958, 546)], fill=WHITE, width=8, joint="curve")
        _draw_pill(d, 780, 895, "ĐI VIỀN NGOÀI", GREEN_DARK, WHITE, font_size=28, pad_x=20)
        _draw_shadow_oval(fr, 415, 1505, 155, 28)
        _paste_centered(fr, s7_qt if (i // 5) % 2 == 0 else s7_q, 415, 1190, 1.0)
        # Teal hand basket hanging directly from que's outstretched white hand!
        _draw_hand_basket(d, 690, 1295 + math.sin(t * 4) * 3, 155)
        return fr

    # SCENE 08: Twilight navy bokeh close-up — winking que holding milk carton resting in hand
    def r8(i: int, n: int) -> Image.Image:
        t = i / FPS
        fr = bgs[7].copy()
        d = ImageDraw.Draw(fr)
        _paste_centered(fr, s8_qt if (i // 5) % 2 == 0 else s8_q, 495, 1320 + math.sin(t * 3.5) * 5, 1.0)
        _draw_milk_carton(d, 795, 1272 + math.sin(t * 4.5) * 5, 195)
        return fr

    for idx, (fn, dur) in enumerate(zip([r1, r2, r3, r4, r5, r6, r7, r8], durations_sec), 1):
        frames = max(1, int(round(dur * FPS)))
        print(f"[BUILD] scene_{idx:02d}.mp4 ({frames} frames, {dur:.3f}s)", flush=True)
        _encode_scene(SCENES_DIR / f"scene_{idx:02d}.mp4", SCENES_DIR / f"scene_{idx:02d}.png", frames, fn)


def update_project_json() -> dict[str, Any]:
    p_path = PROJECT_DIR / "project.json"
    proj = json.loads(p_path.read_text(encoding="utf-8"))
    proj["audio"] = {
        "bgm_intro": "bgm/upbeat_quirky.mp3",
        "bgm_twist": "bgm/emotional_warm.mp3",
        "bgm_volume_db": -25,
    }
    proj["meta"]["voice"] = "vieneu:Thiện Minh"
    proj["meta"]["voiceRate"] = "+12%"
    proj["meta"]["targetDurationSec"] = 27
    proj["stickman_cast"] = [
        {"id": "nguoi_que_giai_ma", "character_archetype": "host_cam", "outfit_type": "hoodie", "outfit_color": ORANGE_HOODY, "headgear": "glasses"}
    ]

    updates = [
        {
            "beat": "hook", "phase": "hook_horror", "location_id": "split_milk_vs_cart", "location_key": "split_milk_vs_cart",
            "narration": "Vào mua hộp sữa ba mươi nghìn, sao ra quầy hóa đơn nhảy lên năm trăm nghìn?!",
            "subtitle_text": "MUA SỮA 30K | RA QUẦY NHẢY LÊN | 500.000Đ?!",
            "highlight_words": {"MUA SỮA 30K": "#00F0FF", "500.000Đ?!": "#FFD020"},
            "pause_after_ms": 250, "bgm_mode": "normal", "sfx": "whoosh_fast",
            "sfx_cues": [{"type": "entry", "sfx": "whoosh_fast"}, {"type": "beat", "sfx": "coin_money", "anchor_word": "năm trăm"}],
            "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "expression": "shocked", "pose": "panicking", "position": "center", "facing": "front", "prop": "none"}],
        },
        {
            "beat": "setup", "phase": "tension", "location_id": "aisle_icy_mint_fridge", "location_key": "aisle_icy_mint_fridge",
            "narration": "Để ý xem: siêu thị nào cũng giấu sữa và trứng tít tận góc xa cửa nhất!",
            "subtitle_text": "SIÊU THỊ NÀO | CŨNG GIẤU SỮA TRỨNG | GÓC XA NHẤT!",
            "highlight_words": {"GIẤU SỮA TRỨNG": "#00F0FF", "GÓC XA NHẤT!": "#FFD020"},
            "pause_after_ms": 100, "bgm_mode": "normal", "sfx": "whoosh_fast",
            "sfx_cues": [{"type": "entry", "sfx": "whoosh_fast"}, {"type": "beat", "sfx": "pop", "anchor_word": "góc xa"}],
            "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "expression": "suspicious", "pose": "pointing_side", "position": "left", "facing": "right", "prop": "none"}],
        },
        {
            "beat": "rising_tension", "phase": "tension", "location_id": "blueprint_zmaze_navy", "location_key": "blueprint_zmaze_navy",
            "narration": "Không phải xếp bừa đâu, họ cố tình dựng mê cung để rút ví bạn!",
            "subtitle_text": "KHÔNG XẾP BỪA | CỐ TÌNH DỰNG MÊ CUNG | ĐỂ RÚT VÍ!",
            "highlight_words": {"DỰNG MÊ CUNG": "#00F0FF", "RÚT VÍ!": "#FFD020"},
            "pause_after_ms": 100, "bgm_mode": "build_tension", "sfx": "ding_idea",
            "sfx_cues": [{"type": "entry", "sfx": "ding_idea"}, {"type": "beat", "sfx": "pencil_tick", "anchor_word": "mê cung"}],
            "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "expression": "neutral", "pose": "pointing_up", "position": "left", "facing": "right", "prop": "none"}],
        },
        {
            "beat": "rising_tension", "phase": "tension", "location_id": "snack_aisle_skyblue", "location_key": "snack_aisle_skyblue",
            "narration": "Muốn lấy hộp sữa, bạn buộc phải xuyên qua chục kệ bánh kẹo bày ngang tầm mắt.",
            "subtitle_text": "ĐI XUYÊN QUA | CHỤC KỆ BÁNH KẸO | NGANG TẦM MẮT",
            "highlight_words": {"CHỤC KỆ BÁNH KẸO": "#00F0FF", "NGANG TẦM MẮT": "#FFD020"},
            "pause_after_ms": 100, "bgm_mode": "build_tension", "sfx": "pop",
            "sfx_cues": [{"type": "entry", "sfx": "pop"}, {"type": "beat", "sfx": "sparkle", "anchor_word": "tầm mắt"}],
            "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "expression": "sweating", "pose": "standing", "position": "left", "facing": "right", "prop": "none"}],
        },
        {
            "beat": "rising_tension", "phase": "tension", "location_id": "cart_compare_navy", "location_key": "cart_compare_navy",
            "narration": "Thêm chiếc xe đẩy siêu to khiến giỏ luôn trống hoác, ép tay bạn nhặt thêm!",
            "subtitle_text": "XE ĐẨY SIÊU TO | GIỎ LUÔN TRỐNG HOÁC | ÉP NHẶT THÊM!",
            "highlight_words": {"XE ĐẨY SIÊU TO": "#00F0FF", "TRỐNG HOÁC": "#FFD020"},
            "pause_after_ms": 100, "bgm_mode": "build_tension", "sfx": "ui_click",
            "sfx_cues": [{"type": "entry", "sfx": "ui_click"}, {"type": "beat", "sfx": "pop", "anchor_word": "nhặt thêm"}],
            "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "expression": "suspicious", "pose": "leaning", "position": "left", "facing": "right", "prop": "none"}],
        },
        {
            "beat": "twist", "phase": "twist", "location_id": "shockburst_two_tier_cart", "location_key": "shockburst_two_tier_cart",
            "narration": "Thống kê chỉ ra: hơn nửa xe hàng toàn món bạn chẳng hề định mua ở nhà!",
            "subtitle_text": "HƠN NỬA XE HÀNG | TOÀN MÓN KHÔNG HỀ | ĐỊNH MUA Ở NHÀ!",
            "highlight_words": {"HƠN NỬA XE HÀNG": "#FFD020", "KHÔNG HỀ": "#FF4D4D"},
            "pause_after_ms": 350, "bgm_mode": "comedy_silence",
            "comedy_silence_anchor_word": "chẳng hề",
            "sfx": "heavy_stomp",
            "sfx_cues": [{"type": "entry", "sfx": "heavy_stomp"}, {"type": "beat", "sfx": "comic_cut", "anchor_word": "chẳng hề"}],
            "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "expression": "angry_purple", "pose": "panicking", "position": "center", "facing": "front", "prop": "none"}],
        },
        {
            "beat": "twist_tip", "phase": "twist", "location_id": "fresh_mint_tip_room", "location_key": "fresh_mint_tip_room",
            "narration": "Mẹo phá bẫy cực dễ: bỏ xe đẩy to, cầm giỏ xách tay và đi sát mép tường!",
            "subtitle_text": "BỎ XE ĐẨY TO | CẦM GIỎ XÁCH TAY | ĐI SÁT MÉP TƯỜNG!",
            "highlight_words": {"GIỎ XÁCH TAY": "#00F0FF", "SÁT MÉP TƯỜNG!": "#FFD020"},
            "pause_after_ms": 100, "bgm_mode": "normal", "sfx": "ui_click",
            "sfx_cues": [{"type": "entry", "sfx": "ui_click"}, {"type": "beat", "sfx": "success_chime", "anchor_word": "mép tường"}],
            "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "expression": "happy", "pose": "pointing_up", "position": "left", "facing": "front", "prop": "none"}],
        },
        {
            "beat": "loop_ending", "phase": "twist", "location_id": "bokeh_navy_milk_loop", "location_key": "bokeh_navy_milk_loop",
            "narration": "Nhớ áp dụng ngay cuối tuần này, kẻo lại rơi vào cảnh...",
            "subtitle_text": "ÁP DỤNG NGAY | CUỐI TUẦN NÀY | KẺO RƠI VÀO CẢNH...",
            "highlight_words": {"ÁP DỤNG NGAY": "#00F0FF", "RƠI VÀO CẢNH...": "#FFD020"},
            "pause_after_ms": 400, "bgm_mode": "normal", "sfx": "whoosh_fast",
            "sfx_cues": [{"type": "beat", "sfx": "whoosh_fast", "anchor_word": "cảnh"}],
            "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "expression": "wink", "pose": "pointing_side", "position": "center", "facing": "front", "prop": "none"}],
        },
    ]

    vi_map = proj.setdefault("localizations", {}).setdefault("vi", {}).setdefault("scenes_text", {})
    for sc, upd in zip(proj["scenes"], updates):
        sc.pop("reuse_bg_from", None)
        sc.pop("style_override", None)
        sc.update(upd)
        sc["transition"] = "cut"
        sc["subtitle_y_ratio"] = 0.19
        sc["subtitle_force_caps"] = True
        sc["layout_type"] = "standard"
        sc["shot_type"] = "medium_scene"
        sc["camera_angle"] = "medium"
        sc["character_ids"] = ["nguoi_que_giai_ma"]
        sc["cast_ids"] = ["nguoi_que_giai_ma"]
        sc["active_speaker_id"] = "nguoi_que_giai_ma"
        sc["ground_level_ratio"] = 0.805
        sc.setdefault("visual", {})["mode"] = "camera"
        sc["visual"]["motion"] = "static"
        sc["visual"]["apply_motion"] = False
        sc["motion"] = "static"
        vi_map[sc["id"]] = {"narration": upd["narration"], "subtitle_text": upd["subtitle_text"], "highlight_words": upd["highlight_words"]}

    p_path.write_text(json.dumps(proj, ensure_ascii=False, indent=2), encoding="utf-8")
    return proj


def main() -> None:
    proj = update_project_json()
    from audio_pipeline import resolve_timeline
    import quality_check
    import render_short

    # Pre-render static guard checks
    parity = quality_check.check_audio_subtitle_parity(proj["scenes"])
    anti_rep = quality_check.check_background_anti_repeat(proj["scenes"])
    rig_err = quality_check.validate_expression_rig(proj["scenes"])
    print(f"[PRECHECK] parity={parity} | anti_repeat={anti_rep} | rig_err={rig_err}", flush=True)
    assert not parity, f"Audio-subtitle parity failed: {parity}"
    assert not anti_rep, f"Background anti-repeat failed: {anti_rep}"
    assert not rig_err, f"Expression rig check failed: {rig_err}"

    work_dir = PROJECT_DIR / ".build_tmp" / "vi"
    work_dir.mkdir(parents=True, exist_ok=True)
    ff = render_short.find_binary("ffmpeg")
    fp = render_short.find_binary("ffprobe")

    print("[STEP 1] Resolving TTS voices & timeline...", flush=True)
    timeline, _ = resolve_timeline(proj, work_dir, ff, fp, fps=FPS, save_timeline=False)
    durations_sec = [(s["end_frame"] - s["start_frame"]) / float(FPS) for s in timeline["scenes"]]
    print("Scene durations (s):", [round(d, 3) for d in durations_sec], "Total:", round(sum(durations_sec), 3), flush=True)

    print("[STEP 2] Rendering 8 clean 2D vector scenes...", flush=True)
    _build_scenes(durations_sec)

    print("[STEP 3] Running render_short.py -> output_vi.mp4...", flush=True)
    render_short.render_project(PROJECT_DIR / "project.json", lang="vi", subtitle="ass")

    src = PROJECT_DIR / "output_vi.mp4"
    dst = PROJECT_DIR / "output_vi_sieuthi_v2.mp4"
    print("[STEP 4] Exporting final 1080x1920 @ 24fps -> output_vi_sieuthi_v2.mp4...", flush=True)
    subprocess.run(
        [ff, "-y", "-i", str(src), "-r", "24", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
         "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(dst)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"[DONE] Final video saved to: {dst}", flush=True)


if __name__ == "__main__":
    main()
