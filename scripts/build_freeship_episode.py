"""Rebuild 'Bẫy Freeship' (phan_1_thong_tin_chung_color_preset_fb55) to viral 10/10 Clean 2D Flat Vector standard.

Generates:
- Updated project.json (strict 6 guardrails, pure-VI narration, ALL CAPS subtitles, fixed y=0.19, cast lock)
- 8 unique full-bleed 1080x1920 2D flat vector backgrounds (scenes/scene_XX_bg.png) — zero letterbox, $0 cost
- 8 animated 30fps scene clips (scenes/scene_XX.mp4) timed to the exact TTS voice durations from render_short
- Final H.264/AAC MP4 exported via render_short.py -> output_vi_freeship_final.mp4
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

PROJECT_DIR = ROOT / "projects" / "phan_1_thong_tin_chung_color_preset_fb55"
SCENES_DIR = PROJECT_DIR / "scenes"
FONT_PATH = ROOT / "assets" / "fonts" / "BeVietnamPro-ExtraBold.ttf"
W, H = 1080, 1920
FPS = 30
INK = (20, 24, 38, 255)
WHITE = (255, 255, 255, 255)
NAVY_DARK = (12, 22, 46, 255)
NAVY_MID = (22, 38, 72, 255)
TEAL = (13, 148, 136, 255)
TEAL_BRIGHT = (20, 184, 166, 255)
CYAN = (34, 211, 238, 255)
EMERALD = (16, 185, 129, 255)
GREEN_DARK = (5, 150, 105, 255)
GOLD = (250, 204, 21, 255)
AMBER = (245, 158, 11, 255)
CRIMSON = (185, 28, 28, 255)
RED = (239, 68, 68, 255)
ORANGE_HOODY = "#F97316"
PINK_BRAIN = "#F472B6"

from stickman_compositor import (
    avoid_subtitle_overlap,
    clamp_prop_box,
    deduplicate_props,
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


def _gradient_bg(top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int], grain: float = 2.0) -> Image.Image:
    y = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    t = np.array(top_rgb, dtype=np.float32)[None, None, :]
    b = np.array(bot_rgb, dtype=np.float32)[None, None, :]
    arr = t * (1.0 - y) + b * y
    arr = np.broadcast_to(arr, (H, W, 3)).copy()
    if grain > 0:
        rng = np.random.default_rng(42)
        arr += rng.normal(0.0, grain, (H, W, 1)).astype(np.float32)
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB").convert("RGBA")


def _draw_shadow_oval(canvas: Image.Image, cx: int, cy: int, rx: int, ry: int, alpha: int = 85) -> None:
    ov = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(ov).ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(8, 12, 24, alpha))
    ov = ov.filter(ImageFilter.GaussianBlur(radius=12))
    canvas.alpha_composite(ov)


def _paste_centered(canvas: Image.Image, sprite: Image.Image, cx: float, cy: float, scale: float = 1.0) -> None:
    sc = max(0.05, float(scale))
    if abs(sc - 1.0) > 0.01:
        nw = max(4, int(round(sprite.width * sc)))
        nh = max(4, int(round(sprite.height * sc)))
        sp = sprite.resize((nw, nh), Image.Resampling.BILINEAR)
    else:
        sp = sprite
    canvas.alpha_composite(sp, (int(round(cx - sp.width / 2)), int(round(cy - sp.height / 2))))


def _draw_round_x(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, width: int = 12, color=RED) -> None:
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color, outline=INK, width=max(3, width // 2))
    k = r * 0.44
    d.line((cx - k, cy - k, cx + k, cy + k), fill=WHITE, width=width)
    d.line((cx - k, cy + k, cx + k, cy - k), fill=WHITE, width=width)


def _draw_check_badge(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, width: int = 14) -> None:
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=EMERALD, outline=INK, width=6)
    d.line([(cx - r * 0.42, cy + r * 0.04), (cx - r * 0.12, cy + r * 0.34), (cx + r * 0.44, cy - r * 0.32)], fill=WHITE, width=width, joint="curve")


def _draw_exclamation_badge(size: int = 136) -> Image.Image:
    ss = 3
    s = size * ss
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pad = int(s * 0.08)
    d.ellipse((pad, pad, s - pad, s - pad), fill=RED, outline=INK, width=int(s * 0.055))
    d.ellipse((pad + 12, pad + 12, s - pad - 12, s - pad - 12), outline=(255, 190, 190, 190), width=int(s * 0.02))
    cx = s / 2
    d.rounded_rectangle((cx - s * 0.07, s * 0.22, cx + s * 0.07, s * 0.60), radius=int(s * 0.05), fill=WHITE)
    d.ellipse((cx - s * 0.075, s * 0.66, cx + s * 0.075, s * 0.81), fill=WHITE)
    return im.resize((size, size), Image.Resampling.LANCZOS)


def _draw_rubber_duck(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float, crown: bool = False) -> None:
    # Body
    d.ellipse((cx - s * 0.58, cy - s * 0.12, cx + s * 0.58, cy + s * 0.50), fill=GOLD, outline=INK, width=5)
    # Wing
    d.arc((cx - s * 0.30, cy + s * 0.02, cx + s * 0.24, cy + s * 0.38), 10, 190, fill=(217, 119, 6, 255), width=5)
    # Head
    hx, hy, hr = cx + s * 0.24, cy - s * 0.26, s * 0.30
    d.ellipse((hx - hr, hy - hr, hx + hr, hy + hr), fill=GOLD, outline=INK, width=5)
    # Beak
    d.polygon([(hx + hr * 0.72, hy - hr * 0.08), (hx + hr * 1.38, hy + hr * 0.08), (hx + hr * 0.72, hy + hr * 0.28)], fill=(249, 115, 22, 255), outline=INK, width=4)
    # Eye
    d.ellipse((hx + hr * 0.10, hy - hr * 0.30, hx + hr * 0.34, hy - hr * 0.06), fill=INK)
    d.ellipse((hx + hr * 0.18, hy - hr * 0.26, hx + hr * 0.26, hy - hr * 0.18), fill=WHITE)
    if crown:
        pts = [
            (hx - hr * 0.56, hy - hr * 0.82),
            (hx - hr * 0.62, hy - hr * 1.48),
            (hx - hr * 0.22, hy - hr * 1.08),
            (hx, hy - hr * 1.62),
            (hx + hr * 0.22, hy - hr * 1.08),
            (hx + hr * 0.62, hy - hr * 1.48),
            (hx + hr * 0.56, hy - hr * 0.82),
        ]
        d.polygon(pts, fill=(253, 224, 71, 255), outline=INK, width=4)
        d.ellipse((hx - 6, hy - hr * 1.06, hx + 6, hy - hr * 0.94), fill=RED)


def _draw_parcel_box(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float, fill=(217, 155, 88, 255)) -> None:
    x0, y0, x1, y1 = cx - s * 0.5, cy - s * 0.42, cx + s * 0.5, cy + s * 0.42
    d.rounded_rectangle((x0, y0, x1, y1), radius=10, fill=fill, outline=INK, width=5)
    d.rectangle((cx - s * 0.12, y0, cx + s * 0.12, y1), fill=(254, 243, 199, 255), outline=INK, width=3)
    d.line((x0, y0 + s * 0.20, x1, y0 + s * 0.20), fill=INK, width=4)


def _draw_coiled_cable(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float) -> None:
    for ox in (-s * 0.22, 0.0, s * 0.22):
        d.ellipse((cx + ox - s * 0.18, cy - s * 0.26, cx + ox + s * 0.18, cy + s * 0.26), outline=INK, width=10)
        d.ellipse((cx + ox - s * 0.18, cy - s * 0.26, cx + ox + s * 0.18, cy + s * 0.26), outline=(241, 245, 249, 255), width=5)
    d.rounded_rectangle((cx + s * 0.30, cy - s * 0.12, cx + s * 0.52, cy + s * 0.12), radius=5, fill=(71, 85, 105, 255), outline=INK, width=3)


def _draw_wallet(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float, *, plump: bool = True, upside_down: bool = False) -> None:
    brown = (146, 64, 14, 255)
    brown_dark = (120, 53, 15, 255)
    if plump:
        # Crisp bills peeking out the top
        for ox, col in ((-0.26, (52, 211, 153, 255)), (-0.06, (16, 185, 129, 255)), (0.14, (110, 231, 183, 255))):
            d.rounded_rectangle((cx + ox * s - s * 0.18, cy - s * 0.58, cx + ox * s + s * 0.22, cy - s * 0.10), radius=8, fill=col, outline=INK, width=4)
        w, h = s * 0.54, s * 0.38
        d.rounded_rectangle((cx - w, cy - h * 0.72, cx + w, cy + h * 1.05), radius=20, fill=brown, outline=INK, width=6)
        d.rounded_rectangle((cx + w * 0.24, cy - h * 0.10, cx + w * 1.06, cy + h * 0.44), radius=12, fill=brown_dark, outline=INK, width=5)
        d.ellipse((cx + w * 0.42, cy + h * 0.06, cx + w * 0.64, cy + h * 0.28), fill=GOLD, outline=INK, width=3)
    else:
        # Flat empty wallet (upside down V flap open)
        if upside_down:
            d.polygon([(cx - s * 0.50, cy - s * 0.12), (cx + s * 0.50, cy - s * 0.12), (cx + s * 0.36, cy + s * 0.26), (cx - s * 0.36, cy + s * 0.26)], fill=(51, 30, 18, 255), outline=INK, width=5)
            d.rounded_rectangle((cx - s * 0.52, cy - s * 0.34, cx + s * 0.52, cy - s * 0.04), radius=14, fill=brown, outline=INK, width=5)
        else:
            d.rounded_rectangle((cx - s * 0.50, cy - s * 0.22, cx + s * 0.50, cy + s * 0.24), radius=14, fill=brown, outline=INK, width=5)
            d.line((cx - s * 0.38, cy, cx + s * 0.38, cy), fill=INK, width=4)


def _draw_butterfly(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float, flap: float) -> None:
    fw = s * (0.45 + 0.55 * abs(math.cos(flap)))
    for side in (-1, 1):
        d.ellipse((cx + side * fw * 0.5 - fw * 0.55, cy - s * 0.46, cx + side * fw * 0.5 + fw * 0.55, cy + s * 0.10), fill=WHITE, outline=(148, 163, 184, 255), width=2)
        d.ellipse((cx + side * fw * 0.35 - fw * 0.38, cy - s * 0.02, cx + side * fw * 0.35 + fw * 0.38, cy + s * 0.40), fill=(226, 232, 240, 255), outline=(148, 163, 184, 255), width=2)
    d.line((cx, cy - s * 0.32, cx, cy + s * 0.36), fill=(71, 85, 105, 255), width=3)


def _draw_bill_100k(size_w: int = 190, size_h: int = 96) -> Image.Image:
    im = Image.new("RGBA", (size_w, size_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((4, 4, size_w - 4, size_h - 4), radius=14, fill=(16, 185, 129, 255), outline=INK, width=5)
    d.rounded_rectangle((14, 14, size_w - 14, size_h - 14), radius=8, outline=(167, 243, 208, 255), width=3)
    d.text((size_w // 2, size_h // 2), "100K", fill=WHITE, font=_font(38), anchor="mm")
    return im


def _draw_pill_label(d: ImageDraw.ImageDraw, cx: float, cy: float, text: str, fill, text_fill=WHITE, font_size: int = 34, pad_x: int = 32, pad_y: int = 16, border_w: int = 5) -> tuple[int, int, int, int]:
    f = _font(font_size)
    bb = d.textbbox((0, 0), text, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x0 = int(round(cx - tw / 2 - pad_x))
    y0 = int(round(cy - th / 2 - pad_y))
    x1 = int(round(cx + tw / 2 + pad_x))
    y1 = int(round(cy + th / 2 + pad_y))
    d.rounded_rectangle((x0, y0, x1, y1), radius=(y1 - y0) // 2, fill=fill, outline=INK, width=border_w)
    d.text((cx, cy), text, fill=text_fill, font=f, anchor="mm")
    return x0, y0, x1, y1


def _draw_cart(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float) -> None:
    # Handle + basket
    d.line([(cx - s * 0.62, cy - s * 0.34), (cx - s * 0.42, cy - s * 0.34), (cx - s * 0.26, cy + s * 0.24), (cx + s * 0.48, cy + s * 0.24), (cx + s * 0.62, cy - s * 0.20), (cx - s * 0.36, cy - s * 0.20)], fill=WHITE, width=10, joint="curve")
    d.polygon([(cx - s * 0.36, cy - s * 0.20), (cx + s * 0.62, cy - s * 0.20), (cx + s * 0.48, cy + s * 0.24), (cx - s * 0.26, cy + s * 0.24)], fill=(203, 250, 243, 220), outline=INK, width=5)
    for gx in (-0.12, 0.12, 0.34):
        d.line((cx + s * gx, cy - s * 0.18, cx + s * (gx - 0.04), cy + s * 0.22), fill=INK, width=3)
    for wx in (-0.16, 0.38):
        d.ellipse((cx + s * wx - s * 0.10, cy + s * 0.28, cx + s * wx + s * 0.10, cy + s * 0.48), fill=GOLD, outline=INK, width=4)


def _draw_angel_wing(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float, side: int = 1) -> None:
    pts = [
        (cx, cy),
        (cx + side * s * 0.45, cy - s * 0.55),
        (cx + side * s * 1.05, cy - s * 0.48),
        (cx + side * s * 0.72, cy - s * 0.16),
        (cx + side * s * 0.92, cy + s * 0.02),
        (cx + side * s * 0.56, cy + s * 0.18),
        (cx + side * s * 0.20, cy + s * 0.22),
    ]
    d.polygon(pts, fill=WHITE, outline=(148, 163, 184, 255), width=4)


def _draw_gold_shield(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float) -> None:
    pts = [
        (cx, cy - s * 0.58),
        (cx + s * 0.48, cy - s * 0.40),
        (cx + s * 0.44, cy + s * 0.08),
        (cx, cy + s * 0.56),
        (cx - s * 0.44, cy + s * 0.08),
        (cx - s * 0.48, cy - s * 0.40),
    ]
    d.polygon(pts, fill=(250, 204, 21, 235), outline=INK, width=7)
    inner = [(cx + (x - cx) * 0.76, cy + (y - cy) * 0.76) for x, y in pts]
    d.polygon(inner, fill=(254, 240, 138, 220), outline=(217, 119, 6, 255), width=4)


def _draw_ground_strip(d: ImageDraw.ImageDraw, y_top: int, color_top, color_line=(56, 189, 248, 70)) -> None:
    d.rectangle((0, y_top, W, H), fill=color_top)
    d.line((0, y_top, W, y_top), fill=color_line, width=5)


def _make_bg_scene_01() -> Image.Image:
    im = _gradient_bg((34, 56, 98), (28, 46, 82), grain=1.6)
    # Upper split panel drawn strictly on an isolated clipped layer (no red glow bleed below split_y!)
    split_y = 940
    top_layer = Image.new("RGBA", (W, split_y), (0, 0, 0, 0))
    td = ImageDraw.Draw(top_layer)
    td.rectangle((0, 0, W // 2, split_y), fill=(127, 29, 29, 255))
    td.rectangle((W // 2, 0, W, split_y), fill=(15, 118, 110, 255))
    glow = Image.new("RGBA", (W, split_y), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((-100, 420, 500, 960), fill=(220, 38, 38, 105))
    gd.ellipse((580, 420, 1180, 960), fill=(45, 212, 191, 105))
    top_layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=56)))
    td = ImageDraw.Draw(top_layer)
    td.line((W // 2, 0, W // 2, split_y), fill=GOLD, width=8)
    td.line((0, split_y - 3, W, split_y - 3), fill=GOLD, width=5)
    im.alpha_composite(top_layer, (0, 0))
    d = ImageDraw.Draw(im)
    # Crisp lighter slate-blue studio floor so black stick limbs pop clearly!
    _draw_ground_strip(d, 1490, (56, 84, 134, 255), (125, 211, 252, 140))
    return im


def _make_bg_scene_02() -> Image.Image:
    im = _gradient_bg((186, 230, 253), (224, 242, 254), grain=1.2)
    d = ImageDraw.Draw(im)
    # Cool sky window on upper-left edge
    d.rounded_rectangle((-30, 360, 240, 960), radius=24, fill=(125, 211, 252, 255), outline=(14, 116, 144, 255), width=7)
    d.line((105, 360, 105, 960), fill=WHITE, width=10)
    d.line((-30, 660, 240, 660), fill=WHITE, width=10)
    # Soft wall wainscot
    d.rectangle((0, 1140, W, 1475), fill=(191, 219, 254, 255))
    d.line((0, 1140, W, 1140), fill=(147, 197, 253, 255), width=5)
    # Cream-wood desk floor plane
    _draw_ground_strip(d, 1475, (203, 213, 225, 255), (100, 116, 139, 160))
    # Potted plant on far-right edge (clear of head)
    d.polygon([(925, 1320), (1035, 1320), (1015, 1475), (945, 1475)], fill=(13, 148, 136, 255), outline=INK, width=5)
    for dx, dy, rx, ry in ((-35, -70, 34, 65), (10, -100, 34, 78), (45, -62, 30, 56)):
        d.ellipse((980 + dx - rx, 1320 + dy - ry, 980 + dx + rx, 1320 + dy + ry), fill=(16, 185, 129, 255), outline=INK, width=4)
    # Coffee mug on far-left edge of desk
    d.rounded_rectangle((50, 1378, 146, 1475), radius=14, fill=(248, 250, 252, 255), outline=INK, width=5)
    d.arc((128, 1398, 174, 1450), 270, 90, fill=INK, width=6)
    return im


def _make_bg_scene_03() -> Image.Image:
    im = _gradient_bg((15, 28, 62), (10, 20, 44), grain=1.2)
    d = ImageDraw.Draw(im)
    # Clean cyan blueprint grid across entire 1080x1920
    for x in range(0, W + 1, 90):
        d.line((x, 0, x, H), fill=(56, 189, 248, 32), width=2)
    for y in range(0, H + 1, 90):
        d.line((0, y, W, y), fill=(56, 189, 248, 32), width=2)
    # Clean navy blueprint floor strip so black stick limbs pop!
    _draw_ground_strip(d, 1490, (42, 66, 112, 255), (56, 189, 248, 165))
    return im


def _make_bg_brain_room(festival: bool = False) -> Image.Image:
    if festival:
        im = _gradient_bg((6, 78, 75), (8, 52, 62), grain=1.4)
    else:
        im = _gradient_bg((22, 42, 74), (15, 28, 54), grain=1.4)
    d = ImageDraw.Draw(im)
    # Steel panel seams
    for x in (180, 900):
        d.line((x, 0, x, 1490), fill=(148, 163, 184, 38), width=4)
    if festival:
        # Warm golden stage spotlight beams
        beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        bd = ImageDraw.Draw(beam)
        bd.polygon([(140, 0), (310, 0), (740, 1490), (240, 1490)], fill=(250, 204, 21, 36))
        bd.polygon([(770, 0), (940, 0), (840, 1490), (340, 1490)], fill=(52, 211, 153, 38))
        im.alpha_composite(beam)
        d = ImageDraw.Draw(im)
    # Control console desk (lighter cool steel floor so pink brain legs pop cleanly!)
    _draw_ground_strip(d, 1490, (44, 68, 104, 255) if not festival else (22, 92, 90, 255), (56, 189, 248, 145) if not festival else (94, 234, 212, 175))
    # Main control monitor frame (clean upper-center y=475..920)
    mx0, my0, mx1, my1 = 135, 475, 945, 920
    d.rounded_rectangle((mx0 - 12, my0 - 12, mx1 + 12, my1 + 12), radius=34, fill=(30, 41, 59, 255), outline=INK, width=7)
    scr_fill = (8, 51, 68, 255) if not festival else (17, 94, 89, 255)
    d.rounded_rectangle((mx0, my0, mx1, my1), radius=24, fill=scr_fill, outline=(34, 211, 238, 255) if not festival else (52, 211, 153, 255), width=5)
    # Right console table for red alarm button (Scene 04)
    if not festival:
        d.rounded_rectangle((745, 1185, 1020, 1490), radius=20, fill=(51, 65, 85, 255), outline=INK, width=6)
        d.rectangle((765, 1235, 995, 1295), fill=(30, 41, 59, 255), outline=INK, width=3)
    return im


def _make_bg_scene_06() -> Image.Image:
    im = _gradient_bg((26, 38, 72), (34, 34, 66), grain=1.4)
    d = ImageDraw.Draw(im)
    # Dramatic red & gold comic shockburst rays radiating from center (540, 960)
    cx, cy = W // 2, 920
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for k in range(18):
        a0 = k * (2 * math.pi / 18.0)
        a1 = a0 + 0.14
        col = (239, 68, 68, 58) if k % 2 == 0 else (250, 204, 21, 40)
        od.polygon([
            (cx, cy),
            (cx + math.cos(a0) * 1400, cy + math.sin(a0) * 1400),
            (cx + math.cos(a1) * 1400, cy + math.sin(a1) * 1400),
        ], fill=col)
    im.alpha_composite(ov)
    d = ImageDraw.Draw(im)
    # Lighter slate floor strip so black legs stay razor-sharp
    _draw_ground_strip(d, 1500, (54, 66, 108, 255), (248, 113, 113, 175))
    return im


def _make_bg_scene_07() -> Image.Image:
    # Fresh mint daylight minimalist room — completely distinct from Scene 02!
    im = _gradient_bg((209, 250, 229), (236, 253, 245), grain=1.0)
    d = ImageDraw.Draw(im)
    # Subtle architectural vertical trim & soft arch
    d.rounded_rectangle((85, 420, 995, 1495), radius=42, fill=(240, 253, 250, 255), outline=(167, 243, 208, 255), width=6)
    _draw_ground_strip(d, 1485, (167, 243, 208, 255), (16, 185, 129, 160))
    # Subtle potted leaf silhouette on far bottom-left
    d.ellipse((18, 1380, 128, 1490), fill=(110, 231, 183, 255), outline=(5, 150, 105, 255), width=4)
    return im


def _make_bg_scene_08() -> Image.Image:
    # Deep navy to warm gold bokeh night studio — seamless loop bridge to Scene 01
    im = _gradient_bg((12, 22, 50), (24, 30, 56), grain=1.5)
    bokeh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bokeh)
    rng = random.Random(2026)
    for _ in range(28):
        bx = rng.randint(20, W - 20)
        by = rng.randint(40, 1420)
        # Keep behind head (x=340..740, y=560..1120) extra clean & dark
        if 310 < bx < 770 and 500 < by < 1180:
            continue
        r = rng.randint(36, 115)
        col = rng.choice([(250, 204, 21, 34), (245, 158, 11, 26), (56, 189, 248, 26), (45, 212, 191, 28)])
        bd.ellipse((bx - r, by - r, bx + r, by + r), fill=col)
    bokeh = bokeh.filter(ImageFilter.GaussianBlur(radius=18))
    im.alpha_composite(bokeh)
    d = ImageDraw.Draw(im)
    # Soft blurred golden coin & shopping bag icons tucked cleanly in far upper corners (loop bridge to Scene 01)
    d.ellipse((68, 98, 152, 182), fill=(250, 204, 21, 95), outline=(253, 224, 71, 145), width=5)
    d.text((110, 140), "₫", fill=(120, 53, 15, 190), font=_font(44), anchor="mm")
    d.arc((938, 72, 992, 118), 180, 360, fill=(94, 234, 212, 155), width=6)
    d.rounded_rectangle((916, 102, 1014, 194), radius=16, fill=(20, 184, 166, 95), outline=(94, 234, 212, 145), width=5)
    _draw_ground_strip(d, 1495, (42, 62, 102, 255), (250, 204, 21, 120))
    return im


def _open_ffmpeg(out_mp4: Path) -> subprocess.Popen:
    from render_short import find_binary

    ff = find_binary("ffmpeg")
    cmd = [
        ff, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
        "-pix_fmt", "yuv420p", "-an", str(out_mp4),
    ]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def _encode_scene(out_mp4: Path, out_png: Path, frames: int, frame_fn) -> None:
    proc = _open_ffmpeg(out_mp4)
    mid_idx = max(0, min(frames - 1, frames // 2))
    assert proc.stdin is not None
    try:
        for i in range(frames):
            fr = frame_fn(i, frames).convert("RGB")
            if i == mid_idx:
                fr.save(out_png, "PNG")
            proc.stdin.write(fr.tobytes())
    finally:
        proc.stdin.close()
        err = proc.stderr.read() if proc.stderr else b""
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"FFmpeg encode failed for {out_mp4.name}: {err.decode('utf-8', 'replace')[-600:]}")


def _make_que(expression: str, pose: str, *, facing: str = "front", prop: str = "none", h_px: int = 720, talk: bool = False, blink: bool = False) -> Image.Image:
    return render_stickman_rgba(
        {
            "id": "nguoi_que_giai_ma",
            "outfit_type": "hoodie",
            "outfit_color": ORANGE_HOODY,
            "headgear": "glasses",
            "expression": expression,
            "pose": pose,
            "facing": facing,
            "prop": prop,
        },
        target_height=h_px,
        supersample=3,
        talk_open=talk,
        blink=blink,
    )


def _make_brain(expression: str, pose: str, *, sunglasses: bool = False, h_px: int = 670, talk: bool = False, blink: bool = False) -> Image.Image:
    return render_stickman_rgba(
        {
            "id": "brain_staff",
            "character_archetype": "brain_staff",
            "outfit_type": "tshirt",
            "outfit_color": PINK_BRAIN,
            "headgear": "brain",
            "chest_icon": "brain",
            "expression": expression,
            "pose": pose,
            "facing": "front",
            "sunglasses": sunglasses,
        },
        target_height=h_px,
        supersample=3,
        talk_open=talk,
        blink=blink,
    )


def _build_scene_clips(durations_sec: list[float]) -> None:
    exclam_badge = _draw_exclamation_badge(132)
    bill_100k = _draw_bill_100k(196, 98)

    # Pre-build backgrounds & verify ZERO letterbox edges (Rule 1)
    bgs = [
        _make_bg_scene_01(),
        _make_bg_scene_02(),
        _make_bg_scene_03(),
        _make_bg_brain_room(festival=False),
        _make_bg_brain_room(festival=True),
        _make_bg_scene_06(),
        _make_bg_scene_07(),
        _make_bg_scene_08(),
    ]
    for idx, bg in enumerate(bgs, 1):
        bg_path = SCENES_DIR / f"scene_{idx:02d}_bg.png"
        bg.convert("RGB").save(bg_path, "PNG")
        bad = detect_letterbox_edges(bg_path, border_px=20)
        if bad:
            raise RuntimeError(f"Full-bleed violation in {bg_path.name}: {bad}")

    # Pre-render character sprite caches (fast, razor-sharp 3x supersampled)
    s1_q_a = _make_que("sweating", "standing", facing="left", prop="none", h_px=730)
    s1_q_a_t = _make_que("sweating", "standing", facing="left", prop="none", h_px=730, talk=True)
    s1_q_b = _make_que("happy", "celebrating", facing="right", prop="none", h_px=730)
    s1_q_b_t = _make_que("happy", "celebrating", facing="right", prop="none", h_px=730, talk=True)

    s2_q = _make_que("smug", "pointing_side", facing="right", prop="phone", h_px=730)
    s2_q_t = _make_que("smug", "pointing_side", facing="right", prop="phone", h_px=730, talk=True)

    s3_q = _make_que("neutral", "pointing_up", facing="right", prop="pointer_stick", h_px=720)
    s3_q_t = _make_que("neutral", "pointing_up", facing="right", prop="pointer_stick", h_px=720, talk=True)

    s4_b = _make_brain("shocked", "panicking", h_px=680)
    s4_b_t = _make_brain("shocked", "panicking", h_px=680, talk=True)

    s5_b = _make_brain("bliss_smile", "celebrating", sunglasses=True, h_px=680)
    s5_b_t = _make_brain("bliss_smile", "celebrating", sunglasses=True, h_px=680, talk=True)

    s6_q = _make_que("angry_purple", "panicking", facing="front", prop="none", h_px=710)
    s6_q_t = _make_que("angry_purple", "panicking", facing="front", prop="none", h_px=710, talk=True)

    s7_q_a = _make_que("happy", "pointing_side", facing="right", prop="phone", h_px=720)
    s7_q_b = _make_que("bliss_smile", "pointing_up", facing="front", prop="none", h_px=720)

    s8_q = _make_que("wink", "pointing_side", facing="front", prop="none", h_px=760)
    s8_q_t = _make_que("wink", "pointing_side", facing="front", prop="none", h_px=760, talk=True)

    # SCENE 01 — Hook Split Screen
    def render_s1(i: int, n: int) -> Image.Image:
        t = i / FPS
        fr = bgs[0].copy()
        d = ImageDraw.Draw(fr)
        p_l = _ease_out_back(t / 0.35)
        p_r = _ease_out_back((t - 0.12) / 0.35)
        # Left: smoking coin + X + PHÍ SHIP: 15K
        if p_l > 0.01:
            lx, ly = 270, 690
            smoke_lift = (t * 45) % 90
            for k in range(3):
                sx = lx - 24 + k * 24 + math.sin(t * 5 + k) * 8
                sy = ly - 105 - ((smoke_lift + k * 30) % 90)
                sr = int(18 + 10 * ((ly - 105 - sy) / 90.0))
                d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(203, 213, 225, 165))
            d.ellipse((lx - 86, ly - 86, lx + 86, ly + 86), fill=GOLD, outline=INK, width=7)
            d.text((lx, ly), "15K", fill=INK, font=_font(50), anchor="mm")
            _draw_round_x(d, lx + 78, ly + 66, 38, width=10)
            _draw_pill_label(d, lx, 845, "PHÍ SHIP: 15K", CRIMSON, WHITE, font_size=34, pad_x=26, pad_y=14)
        # Right: sparkling cart overflowing with boxes/duck/cable + FREESHIP 0Đ!
        if p_r > 0.01:
            rx, ry = 810, 695
            glow_a = int(65 + 35 * math.sin(t * 6))
            d.ellipse((rx - 145, ry - 135, rx + 145, ry + 115), fill=(254, 240, 138, glow_a))
            _draw_parcel_box(d, rx - 48, ry - 68, 92)
            _draw_coiled_cable(d, rx + 52, ry - 70, 82)
            _draw_rubber_duck(d, rx + 8, ry - 102, 74)
            _draw_cart(d, rx, ry + 26, 155)
            _draw_pill_label(d, rx, 845, "FREESHIP 0Đ!", GREEN_DARK, WHITE, font_size=34, pad_x=26, pad_y=14)
        _draw_shadow_oval(fr, 540, 1510, 155, 28)
        talk = (i // 5) % 2 == 0
        if t < 1.45:
            sp = s1_q_a_t if talk else s1_q_a
            _paste_centered(fr, sp, 540, 1185 + math.sin(t * 7) * 5, 1.0)
        else:
            sp = s1_q_b_t if talk else s1_q_b
            pop = 1.0 + 0.05 * math.sin((t - 1.45) * 14) * max(0.0, 1.0 - (t - 1.45) * 2.0)
            _paste_centered(fr, sp, 540, 1180, pop)
            _paste_centered(fr, bill_100k.rotate(14, resample=Image.Resampling.BICUBIC, expand=True), 720, 995 + math.sin(t * 9) * 10, 1.0)
        # Reaction '!' badge strictly below subtitle box!
        bx, by = avoid_subtitle_overlap(740, 1020, exclam_badge.width, exclam_badge.height, SUBTITLE_BOX_TOP, W, H, min_gap_px=24)
        if t >= 0.15 and t < 1.45:
            fr.alpha_composite(exclam_badge, (bx, by))
        return fr

    # SCENE 02 — Desk + Animated Progress Bar 60% -> 95%
    def render_s2(i: int, n: int) -> Image.Image:
        t = i / FPS
        u = _clamp01(i / max(1, n - 1))
        fr = bgs[1].copy()
        d = ImageDraw.Draw(fr)
        # Floating green progress bar card (y=505..670)
        d.rounded_rectangle((120, 505, 960, 680), radius=30, fill=WHITE, outline=INK, width=7)
        # Crisp vector header with real triangle arrow (BeVietnamPro lacks '→' glyph)
        d.text((405, 550), "MUA THÊM 100K", fill=NAVY_DARK, font=_font(33), anchor="mm")
        d.polygon([(588, 536), (618, 550), (588, 564)], fill=GREEN_DARK)
        d.text((735, 550), "FREESHIP", fill=GREEN_DARK, font=_font(33), anchor="mm")
        pct = 0.60 + 0.35 * _ease_out_cubic(u)
        bx0, by0, bx1, by1 = 165, 595, 915, 645
        d.rounded_rectangle((bx0, by0, bx1, by1), radius=24, fill=(226, 232, 240, 255), outline=INK, width=4)
        fw = int((bx1 - bx0) * pct)
        d.rounded_rectangle((bx0, by0, bx0 + fw, by1), radius=24, fill=EMERALD)
        d.text((bx0 + fw - 46, (by0 + by1) // 2), f"{int(pct * 100)}%", fill=WHITE, font=_font(26), anchor="mm")
        # Flying items curving smoothly BELOW the progress card into mini cart at (855, 845)
        for k, kind in enumerate(("box", "cable", "duck")):
            ph = ((t * 0.72 + k * 0.33) % 1.0)
            ix = 210 + ph * 610
            iy = 835 - math.sin(ph * math.pi) * 82
            if kind == "box":
                _draw_parcel_box(d, ix, iy, 62)
            elif kind == "cable":
                _draw_coiled_cable(d, ix, iy, 58)
            else:
                _draw_rubber_duck(d, ix, iy, 56)
        _draw_cart(d, 855, 815, 118)
        _draw_shadow_oval(fr, 470, 1500, 155, 28)
        sp = s2_q_t if (i // 5) % 2 == 0 else s2_q
        _paste_centered(fr, sp, 470, 1175 + math.sin(t * 4) * 3, 1.0)
        return fr

    # SCENE 03 — Blueprint + SINGLE Tilted Scale (deduplicated & clamped)
    def render_s3(i: int, n: int) -> Image.Image:
        t = i / FPS
        fr = bgs[2].copy()
        d = ImageDraw.Draw(fr)
        props = deduplicate_props([{"prop_id": "balance_scale"}, {"prop_id": "balance_scale"}])
        assert len(props) == 1
        # Crisp title badge pushed comfortably clear of 2-line subtitle
        _draw_pill_label(d, 590, 558, "HIỆU ỨNG GIÁ 0 ĐỒNG", (14, 116, 144, 255), GOLD, font_size=34, pad_x=34, pad_y=15)
        # Single tilted scale clamped cleanly inside x: 6%..94%, y: 12%..88%
        sx, sy = 585, 790
        tilt = math.radians(-16.0 - 5.0 * _ease_out_back(t / 0.7) + 1.5 * math.sin(t * 3.5))
        arm = 250
        # Pillar
        d.rounded_rectangle((sx - 16, sy, sx + 16, sy + 185), radius=8, fill=(148, 163, 184, 255), outline=INK, width=5)
        d.rounded_rectangle((sx - 92, sy + 165, sx + 92, sy + 195), radius=10, fill=(100, 116, 139, 255), outline=INK, width=5)
        # Beam (negative tilt -> left pan heavy/down, right pan light/up)
        lx = max(W * 0.14, sx - math.cos(tilt) * arm)
        rx = min(W * 0.88, sx + math.cos(tilt) * arm)
        ly = sy - math.sin(tilt) * arm
        ry = sy + math.sin(tilt) * arm
        d.line((lx, ly, rx, ry), fill=(226, 232, 240, 255), width=16)
        d.line((lx, ly, rx, ry), fill=INK, width=4)
        d.ellipse((sx - 20, sy - 20, sx + 20, sy + 20), fill=GOLD, outline=INK, width=5)
        # Left HEAVY pan (15K SHIP + red X)
        px_l, py_l = lx, ly + 88
        d.line((lx, ly, px_l - 48, py_l), fill=WHITE, width=4)
        d.line((lx, ly, px_l + 48, py_l), fill=WHITE, width=4)
        d.rounded_rectangle((px_l - 78, py_l, px_l + 78, py_l + 22), radius=8, fill=(148, 163, 184, 255), outline=INK, width=4)
        _draw_pill_label(d, px_l, py_l - 34, "15K SHIP", CRIMSON, WHITE, font_size=28, pad_x=18, pad_y=10, border_w=4)
        _draw_round_x(d, px_l + 68, py_l - 64, 22, width=6)
        # Right LIGHT floating pan (FREESHIP 0Đ + angel wings + golden rays)
        px_r, py_r = rx, ry + 78
        d.ellipse((px_r - 92, py_r - 98, px_r + 92, py_r + 22), fill=(250, 204, 21, 55))
        _draw_angel_wing(d, px_r - 58, py_r - 40, 62, side=-1)
        _draw_angel_wing(d, px_r + 58, py_r - 40, 62, side=1)
        d.line((rx, ry, px_r - 48, py_r), fill=WHITE, width=4)
        d.line((rx, ry, px_r + 48, py_r), fill=WHITE, width=4)
        d.rounded_rectangle((px_r - 78, py_r, px_r + 78, py_r + 22), radius=8, fill=(148, 163, 184, 255), outline=INK, width=4)
        _draw_pill_label(d, px_r, py_r - 34, "FREESHIP 0Đ", GREEN_DARK, WHITE, font_size=26, pad_x=16, pad_y=10, border_w=4)
        _draw_shadow_oval(fr, 250, 1510, 145, 26)
        sp = s3_q_t if (i // 5) % 2 == 0 else s3_q
        _paste_centered(fr, sp, 250, 1185, 1.0)
        return fr

    # SCENE 04 — Brain Control Room (pink brain mascot + -15K smoke + red beacons + alarm button)
    def render_s4(i: int, n: int) -> Image.Image:
        t = i / FPS
        fr = bgs[3].copy()
        d = ImageDraw.Draw(fr)
        # Flashing red beacons at top corners
        pulse = 0.5 + 0.5 * math.sin(t * 14)
        glow_a = int(50 + 90 * pulse)
        for bx in (120, 960):
            d.ellipse((bx - 64, 52, bx + 64, 180), fill=(239, 68, 68, glow_a))
            d.rounded_rectangle((bx - 30, 74, bx + 30, 142), radius=24, fill=RED, outline=INK, width=5)
            d.rectangle((bx - 38, 134, bx + 38, 156), fill=(71, 85, 105, 255), outline=INK, width=4)
        # Inside cyan monitor: evaporating -15K coin + grey smoke + empty wallet + X
        mx, my = 395, 705
        lift = (t * 48) % 90
        for k in range(3):
            sx = mx - 26 + k * 26 + math.sin(t * 6 + k) * 9
            sy = my - 102 - ((lift + k * 30) % 90)
            r = int(20 + 10 * ((my - 102 - sy) / 90.0))
            d.ellipse((sx - r, sy - r, sx + r, sy + r), fill=(203, 213, 225, 155))
        d.ellipse((mx - 88, my - 88, mx + 88, my + 88), fill=GOLD, outline=INK, width=7)
        d.text((mx, my), "-15K", fill=CRIMSON, font=_font(48), anchor="mm")
        _draw_round_x(d, mx + 78, my + 62, 34, width=9)
        _draw_wallet(d, 745, 725, 150, plump=False, upside_down=False)
        _draw_pill_label(d, 745, 840, "ĐAU VÍ!", CRIMSON, WHITE, font_size=30, pad_x=22, pad_y=10)
        # Big red alarm button on right console
        press = 14 if (i // 8) % 2 == 1 else 0
        d.rounded_rectangle((815, 1140 + press, 955, 1192), radius=22, fill=RED, outline=INK, width=6)
        _draw_pill_label(d, 885, 1265, "BÁO ĐỘNG", CRIMSON, WHITE, font_size=22, pad_x=14, pad_y=8, border_w=3)
        _draw_shadow_oval(fr, 480, 1515, 145, 26)
        sp = s4_b_t if (i // 5) % 2 == 0 else s4_b
        _paste_centered(fr, sp, 480 + int(math.sin(t * 22) * 3), 1205, 1.0)
        return fr

    # SCENE 05 — Brain Control Room Festival Emerald-Teal (pink brain + sunglasses + confetti + crown duck)
    rng_c = random.Random(99)
    confetti = [
        (rng_c.randint(40, W - 40), rng_c.randint(0, H), rng_c.uniform(180, 340), rng_c.choice([GOLD, CYAN, (244, 114, 182, 255), WHITE, EMERALD]), rng_c.randint(12, 22))
        for _ in range(42)
    ]

    def render_s5(i: int, n: int) -> Image.Image:
        t = i / FPS
        fr = bgs[4].copy()
        d = ImageDraw.Draw(fr)
        # Inside monitor: parcel box + spare cable + rubber duck wearing golden crown
        _draw_parcel_box(d, 315, 690, 130)
        _draw_coiled_cable(d, 765, 700, 120)
        _draw_rubber_duck(d, 540, 685, 155, crown=True)
        _draw_pill_label(d, 540, 845, "+1 MÓN ĐỒ THỪA", (245, 158, 11, 255), INK, font_size=30, pad_x=36, pad_y=14)
        # Dynamic falling confetti
        for x0, y0, spd, col, sz in confetti:
            cy = (y0 + t * spd) % H
            cx = x0 + math.sin(t * 4 + y0) * 18
            d.rectangle((cx, cy, cx + sz, cy + sz * 0.55), fill=col)
        _draw_shadow_oval(fr, 540, 1515, 145, 26)
        sp = s5_b_t if (i // 5) % 2 == 0 else s5_b
        _paste_centered(fr, sp, 540, 1200 - abs(math.sin(t * 7)) * 18, 1.0)
        return fr

    # SCENE 06 — Twist (2-column Infographic + jaw-dropped que + upside-down wallet + 2 butterflies + low '!')
    def render_s6(i: int, n: int) -> Image.Image:
        t = i / FPS
        fr = bgs[5].copy()
        d = ImageDraw.Draw(fr)
        # Left card: TƯỞNG LỜI +15K
        p1 = _ease_out_back(t / 0.30)
        if p1 > 0.01:
            d.rounded_rectangle((78, 505, 518, 860), radius=30, fill=(6, 95, 70, 255), outline=EMERALD, width=7)
            d.text((298, 575), "TƯỞNG LỜI", fill=(167, 243, 208, 255), font=_font(38), anchor="mm")
            d.text((298, 695), "+15K", fill=WHITE, font=_font(96), anchor="mm")
            _draw_pill_label(d, 298, 800, "FREESHIP 0Đ", EMERALD, INK, font_size=26, pad_x=18, pad_y=8, border_w=4)
        # Right card: THỰC TẾ LỖ -85K! popping in at 0.55s + plunging arrow
        p2 = _ease_out_back((t - 0.55) / 0.32)
        if p2 > 0.01:
            stamp_sc = 1.0 + 0.08 * math.sin((t - 0.55) * 18) * max(0.0, 1.0 - (t - 0.55) * 1.8)
            card = Image.new("RGBA", (470, 385), (0, 0, 0, 0))
            cd = ImageDraw.Draw(card)
            cd.rounded_rectangle((12, 12, 458, 370), radius=30, fill=(153, 27, 27, 255), outline=GOLD, width=8)
            cd.text((235, 78), "THỰC TẾ", fill=(254, 226, 226, 255), font=_font(38), anchor="mm")
            cd.text((235, 196), "LỖ -85K!", fill=GOLD, font=_font(82), anchor="mm")
            # Plunging red chart arrow
            cd.line([(70, 265), (185, 295), (275, 275), (375, 338)], fill=WHITE, width=9, joint="curve")
            cd.polygon([(392, 348), (350, 346), (376, 310)], fill=WHITE)
            _paste_centered(fr, card, 780, 682, stamp_sc)
        _draw_shadow_oval(fr, 470, 1520, 155, 28)
        sp = s6_q_t if (i // 5) % 2 == 0 else s6_q
        _paste_centered(fr, sp, 470, 1210, 1.0)
        # Deflated upside-down wallet beside hand + 2 fluttering white butterflies
        wx, wy = 720, 1255
        _draw_wallet(d, wx, wy, 130, plump=False, upside_down=True)
        for k in range(2):
            bt = t * 1.1 + k * 0.55
            bx_f = wx - 22 + k * 48 + math.sin(bt * 4.5) * 26
            by_f = wy - 10 - (bt % 1.6) * 95
            _draw_butterfly(d, bx_f, by_f, 26, bt * 14.0)
        # Red '!' circle strictly LOW beside que's right shoulder (y >= 1030px, > 500px clear of subtitle!)
        bx, by = avoid_subtitle_overlap(745, 1020, exclam_badge.width, exclam_badge.height, SUBTITLE_BOX_TOP, W, H, min_gap_px=24)
        fr.alpha_composite(exclam_badge, (bx, by))
        return fr

    # SCENE 07 — Fresh Mint Daylight Room (TRẢ SHIP 15K + plump wallet + gold shield + green check)
    def render_s7(i: int, n: int) -> Image.Image:
        t = i / FPS
        fr = bgs[6].copy()
        d = ImageDraw.Draw(fr)
        # Button TRẢ SHIP 15K
        _draw_pill_label(d, 540, 545, "TRẢ SHIP 15K", (14, 116, 144, 255), WHITE, font_size=40, pad_x=44, pad_y=18)
        # Plump wallet protected behind golden shield
        _draw_gold_shield(d, 560, 725, 210)
        _draw_wallet(d, 560, 735, 145, plump=True)
        # Glowing green check badge + BẢO TOÀN +85K!
        pop = _ease_out_back((t - 0.35) / 0.35)
        if pop > 0.01:
            _draw_check_badge(d, 745, 650, int(52 * min(1.08, pop)))
            _draw_pill_label(d, 540, 882, "BẢO TOÀN +85K!", GREEN_DARK, WHITE, font_size=34, pad_x=30, pad_y=14)
        _draw_shadow_oval(fr, 490, 1510, 155, 28)
        sp = s7_q_a if t < 1.25 else s7_q_b
        _paste_centered(fr, sp, 490, 1195, 1.0)
        return fr

    # SCENE 08 — Bokeh Night Loop Ending (thick plump wallet in hand, winking!)
    def render_s8(i: int, n: int) -> Image.Image:
        t = i / FPS
        fr = bgs[7].copy()
        d = ImageDraw.Draw(fr)
        _draw_shadow_oval(fr, 505, 1515, 165, 30)
        sp = s8_q_t if (i // 5) % 2 == 0 else s8_q
        _paste_centered(fr, sp, 505, 1185 + math.sin(t * 4) * 4, 1.0)
        # Thick plump wallet resting cleanly on que's right hand
        _draw_wallet(d, 742, 1088 + math.sin(t * 5) * 5, 150, plump=True)
        return fr

    renderers = [render_s1, render_s2, render_s3, render_s4, render_s5, render_s6, render_s7, render_s8]
    for idx, (fn, dur) in enumerate(zip(renderers, durations_sec), 1):
        frames = max(1, int(round(dur * FPS)))
        out_mp4 = SCENES_DIR / f"scene_{idx:02d}.mp4"
        out_png = SCENES_DIR / f"scene_{idx:02d}.png"
        print(f"[BUILD] scene_{idx:02d}.mp4 ({frames} frames, {dur:.3f}s)", flush=True)
        _encode_scene(out_mp4, out_png, frames, fn)


def update_project_json() -> dict[str, Any]:
    p_path = PROJECT_DIR / "project.json"
    proj = json.loads(p_path.read_text(encoding="utf-8"))

    # Audio & global config
    proj["audio"] = {
        "bgm_intro": "bgm/upbeat_quirky.mp3",
        "bgm_twist": "bgm/emotional_warm.mp3",
        "bgm_volume_db": -25,
    }
    proj["meta"]["voice"] = "vieneu:Thiện Minh"
    proj["meta"]["voiceRate"] = "+12%"
    proj["meta"]["targetDurationSec"] = 27
    proj["stickman_cast"] = [
        {
            "id": "nguoi_que_giai_ma",
            "character_archetype": "host_cam",
            "outfit_type": "hoodie",
            "outfit_color": ORANGE_HOODY,
            "headgear": "glasses",
        },
        {
            "id": "brain_staff",
            "character_archetype": "brain_staff",
            "outfit_type": "tshirt",
            "outfit_color": PINK_BRAIN,
            "headgear": "brain",
            "chest_icon": "brain",
            "facial_hair": "none",
        },
    ]

    scene_updates = [
        {
            "beat": "hook", "phase": "hook_horror", "location_id": "split_red_teal", "location_key": "split_red_teal",
            "narration": "Thà chi thêm trăm nghìn mua đồ vô dụng, chứ nhất quyết không trả mười lăm nghìn tiền ship?!",
            "subtitle_text": "CHI THÊM 100K | MUA ĐỒ VÔ DỤNG | NÉ 15K TIỀN SHIP?!",
            "highlight_words": {"CHI THÊM 100K": "#00F0FF", "NÉ 15K TIỀN SHIP?!": "#FFD020"},
            "pause_after_ms": 250, "bgm_mode": "normal",
            "sfx": "shock_hit",
            "sfx_cues": [{"type": "entry", "sfx": "shock_hit"}, {"type": "beat", "sfx": "coin_money", "anchor_word": "trăm"}],
            "required_props": ["coin_15k_smoke", "cart_freeship_0d"],
            "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "expression": "sweating", "pose": "celebrating", "position": "center", "facing": "front", "prop": "none"}],
        },
        {
            "beat": "setup", "phase": "tension", "location_id": "ban_trua_xanh_kem", "location_key": "ban_trua_xanh_kem",
            "narration": "Hễ thấy báo thiếu chút nữa được miễn phí vận chuyển, tay lại tự động nhặt đại thêm đồ.",
            "subtitle_text": "THIẾU CHÚT NỮA | ĐƯỢC FREESHIP | TAY TỰ NHẶT ĐỒ!",
            "highlight_words": {"FREESHIP": "#00F0FF", "TAY TỰ NHẶT ĐỒ!": "#FFD020"},
            "pause_after_ms": 120, "bgm_mode": "normal",
            "sfx": "ui_click",
            "sfx_cues": [{"type": "entry", "sfx": "ui_click"}, {"type": "beat", "sfx": "pop", "anchor_word": "nhặt"}],
            "required_props": ["progress_bar_freeship", "cart_mini"],
            "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "expression": "smug", "pose": "pointing_side", "position": "center", "facing": "right", "prop": "phone"}],
        },
        {
            "beat": "rising_tension", "phase": "tension", "location_id": "blueprint_navy_clean", "location_key": "blueprint_navy_clean",
            "narration": "Tâm lý học gọi đây là Hiệu ứng Giá Không Đồng — cái bẫy khiến não tính sai bét.",
            "subtitle_text": "HIỆU ỨNG | GIÁ 0 ĐỒNG | NÃO TÍNH SAI BÉT!",
            "highlight_words": {"GIÁ 0 ĐỒNG": "#00F0FF", "TÍNH SAI BÉT!": "#FFD020"},
            "pause_after_ms": 120, "bgm_mode": "normal",
            "sfx": "ding_idea",
            "sfx_cues": [{"type": "entry", "sfx": "ding_idea"}, {"type": "beat", "sfx": "ui_click", "anchor_word": "Đồng"}],
            "required_props": ["balance_scale"],
            "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "expression": "neutral", "pose": "pointing_up", "position": "left", "facing": "right", "prop": "pointer_stick"}],
        },
        {
            "beat": "rising_tension", "phase": "tension", "location_id": "phong_nao_thep_xanh", "location_key": "phong_nao_thep_xanh",
            "narration": "Với não, tiền ship là khoản mất trắng chẳng cầm được gì nên cực kỳ đau ví.",
            "subtitle_text": "TIỀN SHIP | LÀ MẤT TRẮNG | CỰC KỲ ĐAU VÍ!",
            "highlight_words": {"MẤT TRẮNG": "#FFD020", "ĐAU VÍ!": "#FF4D6D"},
            "pause_after_ms": 120, "bgm_mode": "build_tension",
            "sfx": "alarm_alert",
            "sfx_cues": [{"type": "entry", "sfx": "alarm_alert"}, {"type": "beat", "sfx": "whoosh_soft", "anchor_word": "trắng"}],
            "required_props": ["nut_bao_dong", "coin_evaporate_15k"],
            "stickman_overlay": [{"character_id": "brain_staff", "character_archetype": "brain_staff", "expression": "shocked", "pose": "panicking", "position": "center", "facing": "front", "headgear": "brain", "chest_icon": "brain"}],
        },
        {
            "beat": "rising_tension", "phase": "tension", "location_id": "phong_nao_le_hoi_teal", "location_key": "phong_nao_le_hoi_teal",
            "narration": "Còn mua thêm món trăm nghìn lại tạo ảo giác mình đang săn được kèo hời.",
            "subtitle_text": "MUA THÊM 100K | TẠO ẢO GIÁC | SĂN ĐƯỢC KÈO HỜI!",
            "highlight_words": {"MUA THÊM 100K": "#00F0FF", "KÈO HỜI!": "#FFD020"},
            "pause_after_ms": 120, "bgm_mode": "normal",
            "sfx": "sparkle",
            "sfx_cues": [{"type": "entry", "sfx": "sparkle"}, {"type": "beat", "sfx": "pop", "anchor_word": "hời"}],
            "required_props": ["confetti", "crown_duck"],
            "stickman_overlay": [{"character_id": "brain_staff", "character_archetype": "brain_staff", "expression": "bliss_smile", "pose": "celebrating", "position": "center", "facing": "front", "headgear": "brain", "chest_icon": "brain", "sunglasses": True}],
        },
        {
            "beat": "twist", "phase": "twist", "location_id": "comic_shockburst_navy", "location_key": "comic_shockburst_navy",
            "narration": "Sàn tặng mười lăm nghìn để moi thêm trăm nghìn — tính ra bạn lỗ tám mươi lăm nghìn!",
            "subtitle_text": "TẶNG 15K MOI 100K | TÍNH RA BẠN | LỖ 85.000Đ!",
            "highlight_words": {"MOI 100K": "#FFD020", "LỖ 85.000Đ!": "#FF4D4D"},
            "pause_after_ms": 350, "bgm_mode": "comedy_silence",
            "comedy_silence_anchor_word": "lỗ",
            "sfx": "heavy_stomp",
            "sfx_cues": [{"type": "entry", "sfx": "heavy_stomp"}, {"type": "beat", "sfx": "comic_cut", "anchor_word": "lỗ"}],
            "required_props": ["infographic_loss_85k", "empty_wallet_butterflies"],
            "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "expression": "angry_purple", "pose": "panicking", "position": "center", "facing": "front", "prop": "none"}],
        },
        {
            "beat": "tip", "phase": "twist", "location_id": "phong_bac_ha_sang", "location_key": "phong_bac_ha_sang",
            "narration": "Mẹo cực dễ: cứ trả thẳng mười lăm nghìn tiền ship — thực ra bạn vừa lãi tám mươi lăm nghìn!",
            "subtitle_text": "CỨ TRẢ SHIP 15K | THỰC RA BẠN | VỪA LÃI 85K!",
            "highlight_words": {"TRẢ SHIP 15K": "#00F0FF", "VỪA LÃI 85K!": "#FFD020"},
            "pause_after_ms": 120, "bgm_mode": "normal",
            "sfx": "ui_click",
            "sfx_cues": [{"type": "entry", "sfx": "ui_click"}, {"type": "beat", "sfx": "success_chime", "anchor_word": "lãi"}],
            "required_props": ["shield_wallet_85k", "btn_tra_ship_15k"],
            "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "expression": "bliss_smile", "pose": "pointing_up", "position": "center", "facing": "front", "prop": "none"}],
        },
        {
            "beat": "loop_ending", "phase": "twist", "location_id": "bokeh_navy_gold", "location_key": "bokeh_navy_gold",
            "narration": "Nhớ nhìn lại ví trước khi bấm mua, kẻo lại tự hỏi sao mình...",
            "subtitle_text": "NHÌN LẠI VÍ | TRƯỚC KHI MUA | TỰ HỎI SAO MÌNH...",
            "highlight_words": {"NHÌN LẠI VÍ": "#00F0FF", "SAO MÌNH...": "#FFD020"},
            "pause_after_ms": 400, "bgm_mode": "normal",
            "sfx": "whoosh_fast",
            "sfx_cues": [{"type": "beat", "sfx": "whoosh_fast", "anchor_word": "mình"}],
            "required_props": ["plump_wallet"],
            "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "expression": "wink", "pose": "pointing_side", "position": "center", "facing": "front", "prop": "none"}],
        },
    ]

    vi_scenes_text = proj.setdefault("localizations", {}).setdefault("vi", {}).setdefault("scenes_text", {})
    for sc, upd in zip(proj["scenes"], scene_updates):
        sc.pop("reuse_bg_from", None)
        sc.pop("style_override", None)
        sc.update(upd)
        sc["transition"] = "cut"
        sc["subtitle_y_ratio"] = 0.19
        sc["subtitle_force_caps"] = True
        sc["layout_type"] = "standard"
        sc["shot_type"] = "medium_scene"
        sc["camera_angle"] = "medium"
        sc["character_ids"] = [c["character_id"] for c in upd["stickman_overlay"]]
        sc["cast_ids"] = list(sc["character_ids"])
        sc["active_speaker_id"] = sc["character_ids"][0]
        sc["ground_level_ratio"] = 0.805
        sc.setdefault("visual", {})["mode"] = "camera"
        sc["visual"]["motion"] = "static"
        sc["visual"]["apply_motion"] = False
        sc["motion"] = "static"
        vi_scenes_text[sc["id"]] = {
            "narration": upd["narration"],
            "subtitle_text": upd["subtitle_text"],
            "highlight_words": upd["highlight_words"],
        }

    p_path.write_text(json.dumps(proj, ensure_ascii=False, indent=2), encoding="utf-8")
    return proj


def main() -> None:
    proj = update_project_json()
    from audio_pipeline import resolve_timeline
    import render_short

    work_dir = PROJECT_DIR / ".build_tmp" / "vi"
    work_dir.mkdir(parents=True, exist_ok=True)
    ff = render_short.find_binary("ffmpeg")
    fp = render_short.find_binary("ffprobe")

    # 1. Generate/measure TTS voices first so animated clips match EXACT frame counts!
    print("[STEP 1] Resolving TTS voices & timeline...", flush=True)
    timeline, _ = resolve_timeline(proj, work_dir, ff, fp, fps=FPS, save_timeline=False)
    durations_sec = [(s["end_frame"] - s["start_frame"]) / float(FPS) for s in timeline["scenes"]]
    print("Scene durations (s):", [round(d, 3) for d in durations_sec], "Total:", round(sum(durations_sec), 3), flush=True)

    # 2. Build all 8 clean 2D flat vector backgrounds & 30fps animated clips
    print("[STEP 2] Rendering 8 clean 2D vector scenes...", flush=True)
    _build_scene_clips(durations_sec)

    # 3. Render final video via render_short.py (handles BGM, comedy_silence, SFX, ASS subs, QA!)
    print("[STEP 3] Running render_short.py -> output_vi.mp4...", flush=True)
    p_path = PROJECT_DIR / "project.json"
    render_short.render_project(p_path, lang="vi", subtitle="ass")

    src_mp4 = PROJECT_DIR / "output_vi.mp4"
    dst_mp4 = PROJECT_DIR / "output_vi_freeship_final.mp4"
    shutil.copy2(src_mp4, dst_mp4)
    print(f"[DONE] Final video saved to: {dst_mp4}", flush=True)


if __name__ == "__main__":
    main()
