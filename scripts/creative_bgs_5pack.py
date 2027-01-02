"""30 creative, story-specific 1080x1920 2D flat vector backgrounds for 5 Shorts episodes.

Each background:
- Directly illustrates its scene's exact story content (zero generic blank walls).
- Uses cool/high-contrast palettes so the orange (#F97316) hoodie mascot always pops.
- Aligns floor plane at GROUND_Y = 1258px (0.655), safely above subtitle_safe_box (1363..1478px).
- Archives itself into the Studio 2D bank: data/library/<sha256>.png (+ .thumb.png)
  and registers an approved row in data/studio.db -> library_assets.
Zero paid API cost ($0).
"""
from __future__ import annotations

import hashlib
import math
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
LIBRARY_DIR = ROOT / "data" / "library"
DB_PATH = ROOT / "data" / "studio.db"
FONT_BOLD = ROOT / "assets" / "fonts" / "BeVietnamPro-ExtraBold.ttf"

W, H = 1080, 1920
GROUND_Y = int(round(H * 0.655))  # 1258px

INK = (15, 23, 42, 255)
INK_SOFT = (30, 41, 59, 255)
WHITE = (248, 250, 252, 255)
SLATE = (71, 85, 105, 255)
NAVY = (15, 29, 52, 255)
NAVY_DEEP = (9, 19, 36, 255)
CYAN = (34, 211, 238, 255)
SKY = (56, 189, 248, 255)
BLUE = (37, 99, 235, 255)
TEAL = (20, 184, 166, 255)
EMERALD = (16, 185, 129, 255)
MINT = (167, 243, 208, 255)
GOLD = (250, 204, 21, 255)
AMBER = (245, 158, 11, 255)
RED = (239, 68, 68, 255)
CRIMSON = (185, 28, 28, 255)
INDIGO = (99, 102, 241, 255)
VIOLET = (139, 92, 246, 255)
WOOD = (120, 74, 46, 255)
WOOD_DARK = (74, 44, 26, 255)
CREAM = (241, 245, 249, 255)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if FONT_BOLD.is_file():
        return ImageFont.truetype(str(FONT_BOLD), max(12, int(size)))
    return ImageFont.load_default()


def _grad(top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int], *, seed: int = 11, grain: float = 1.6) -> Image.Image:
    y = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    t = np.array(top_rgb, dtype=np.float32)[None, None, :]
    b = np.array(bot_rgb, dtype=np.float32)[None, None, :]
    arr = np.broadcast_to(t * (1.0 - y) + b * y, (H, W, 3)).copy()
    if grain > 0:
        arr += np.random.default_rng(seed).normal(0.0, grain, (H, W, 1)).astype(np.float32)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")


def _soft_glow(canvas: Image.Image, cx: int, cy: int, rx: int, ry: int, rgb: tuple[int, int, int], alpha: int = 58) -> None:
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(ov).ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(*rgb, alpha))
    canvas.alpha_composite(ov.filter(ImageFilter.GaussianBlur(radius=42)))


def _floor(d: ImageDraw.ImageDraw, col, line_col=(148, 163, 184, 110), *, y: int = GROUND_Y, perspective: bool = True, grid_col=None) -> None:
    d.rectangle((0, y - 18, W, y), fill=(col[0] // 2 + 12, col[1] // 2 + 18, col[2] // 2 + 28, 255))
    d.rectangle((0, y, W, H), fill=col)
    d.line((0, y, W, y), fill=line_col, width=5)
    # ambient occlusion strip
    for i in range(28):
        a = int(68 * (1.0 - i / 28.0))
        d.line((0, y + 3 + i, W, y + 3 + i), fill=(6, 10, 20, a), width=1)
    if perspective:
        gc = grid_col or (15, 23, 42, 75)
        for i in range(-3, 11):
            tx = int(W * i / 7.0)
            bx = int(W * 0.5 + (tx - W * 0.5) * 2.2)
            d.line((tx, y + 3, bx, H), fill=gc, width=3)


def _badge(d: ImageDraw.ImageDraw, cx: int, cy: int, text: str, bg, fg=WHITE, size: int = 38, pad_x: int = 28, pad_y: int = 12, border=INK) -> None:
    f = _font(size)
    bb = d.textbbox((0, 0), text, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    d.rounded_rectangle((cx - tw // 2 - pad_x, cy - th // 2 - pad_y, cx + tw // 2 + pad_x, cy + th // 2 + pad_y),
                        radius=22, fill=bg, outline=border, width=5)
    d.text((cx, cy), text, fill=fg, font=f, anchor="mm")


def _draw_jet(d: ImageDraw.ImageDraw, cx: int, cy: int, scale: float = 1.0, flip: bool = False) -> None:
    s = scale
    sgn = -1.0 if flip else 1.0
    def pt(dx: float, dy: float) -> tuple[float, float]:
        return (cx + sgn * dx * s, cy + dy * s)
    # Contrail
    d.polygon([pt(-340, -10), pt(-140, -6), pt(-140, 14), pt(-340, 26)], fill=(224, 242, 254, 150))
    # Back wing & tail fin
    d.polygon([pt(-75, -18), pt(-175, -110), pt(-115, -18)], fill=(51, 65, 85, 255), outline=INK, width=5)
    # Main fuselage
    body = [pt(-170, 2), pt(-60, -34), pt(115, -24), pt(220, 6), pt(110, 32), pt(-140, 32)]
    d.polygon(body, fill=(100, 116, 139, 255), outline=INK, width=6)
    # Cockpit glass
    d.polygon([pt(30, -24), pt(92, -46), pt(136, -12), pt(48, -6)], fill=(56, 189, 248, 255), outline=INK, width=5)
    # Stripe
    d.line([pt(-120, 10), pt(150, 10)], fill=CYAN, width=max(3, int(7 * s)))
    # Lower delta wing
    d.polygon([pt(-45, 6), pt(-105, 88), pt(35, 32)], fill=(71, 85, 105, 255), outline=INK, width=5)
    # Exhaust flame
    d.polygon([pt(-168, 2), pt(-220, 10), pt(-168, 26)], fill=GOLD, outline=INK, width=3)


def _draw_cloud(d: ImageDraw.ImageDraw, cx: int, cy: int, s: float = 1.0, col=(226, 232, 240, 210)) -> None:
    for ox, oy, r in ((-55, 12, 34), (-16, -10, 44), (30, -4, 38), (66, 14, 28)):
        d.ellipse((cx + (ox - r) * s, cy + (oy - r) * s, cx + (ox + r) * s, cy + (oy + r) * s), fill=col)


# =====================================================================
# EPISODE 1: PEPSI HARRIER 700K (6 unique backgrounds)
# =====================================================================

def bg_pepsi_01_sky_jet() -> Image.Image:
    """High-altitude blue sky with Harrier fighter jet silhouette & soaring bank check motif."""
    img = _grad((12, 54, 128), (30, 122, 198), seed=101)
    _soft_glow(img, 540, 460, 420, 260, (125, 211, 252), 70)
    d = ImageDraw.Draw(img)
    _draw_cloud(d, 190, 310, 1.4, (224, 242, 254, 180))
    _draw_cloud(d, 870, 520, 1.25, (224, 242, 254, 150))
    _draw_cloud(d, 260, 740, 1.1, (186, 230, 253, 130))
    # Giant speed rings
    for r in (210, 290, 370):
        d.ellipse((540 - r, 520 - r, 540 + r, 520 + r), outline=(224, 242, 254, 52), width=4)
    # Runway horizon & checkered tarmac
    _floor(d, (30, 41, 59, 255), (56, 189, 248, 170), grid_col=(148, 163, 184, 55))
    # Runway center dashes
    for y0 in range(GROUND_Y + 40, H - 100, 120):
        d.polygon([(526, y0), (554, y0), (560, y0 + 65), (520, y0 + 65)], fill=(250, 204, 21, 180))
    # Harrier jet hero silhouette
    _draw_jet(d, 560, 500, scale=1.85)
    # Blue soda can silhouette far left
    d.rounded_rectangle((95, 860, 225, 1105), radius=24, fill=(29, 78, 216, 255), outline=INK, width=6)
    d.rectangle((95, 955, 225, 1005), fill=WHITE, outline=INK, width=4)
    d.ellipse((125, 945, 195, 1015), fill=SKY, outline=INK, width=4)
    return img


def bg_pepsi_02_tv_ad_room() -> Image.Image:
    """Retro 1996 living room with glowing blue CRT TV displaying commercial point counter."""
    img = _grad((15, 28, 56), (26, 48, 84), seed=102)
    _soft_glow(img, 540, 580, 430, 320, (56, 189, 248), 64)
    d = ImageDraw.Draw(img)
    # Wall subtle wallpaper stripes
    for x in range(0, W, 90):
        d.line((x, 0, x, GROUND_Y), fill=(255, 255, 255, 10), width=2)
    # Floating soda cans & stars halo
    for cx, cy in ((190, 340), (880, 330), (140, 760), (930, 790)):
        d.ellipse((cx - 18, cy - 18, cx + 18, cy + 18), fill=(250, 204, 21, 150))
    # Retro TV stand
    d.rounded_rectangle((220, 960, 860, GROUND_Y), radius=16, fill=WOOD_DARK, outline=INK, width=6)
    d.rectangle((260, 1015, 520, GROUND_Y - 25), fill=WOOD, outline=INK, width=4)
    d.rectangle((560, 1015, 820, GROUND_Y - 25), fill=WOOD, outline=INK, width=4)
    # CRT TV outer shell
    d.rounded_rectangle((170, 380, 910, 975), radius=42, fill=(51, 65, 85, 255), outline=INK, width=8)
    # Rabbit ears antenna
    d.line((450, 380, 330, 240), fill=SLATE, width=10)
    d.line((630, 380, 760, 235), fill=SLATE, width=10)
    d.ellipse((318, 228, 342, 252), fill=CYAN, outline=INK, width=4)
    d.ellipse((748, 223, 772, 247), fill=CYAN, outline=INK, width=4)
    # Glowing screen
    d.rounded_rectangle((220, 430, 775, 920), radius=30, fill=(14, 116, 144, 255), outline=INK, width=6)
    # Scanlines
    for sy in range(445, 915, 16):
        d.line((228, sy, 767, sy), fill=(255, 255, 255, 20), width=2)
    _draw_jet(d, 500, 625, scale=1.05)
    _badge(d, 565, 725, "7.000.000 PTS", GOLD, INK, size=36)
    # TV dials on right side
    for ky in (510, 610):
        d.ellipse((805, ky, 875, ky + 70), fill=(100, 116, 139, 255), outline=INK, width=5)
        d.line((840, ky + 35, 862, ky + 15), fill=WHITE, width=4)
    for ly in range(730, 880, 20):
        d.line((802, ly, 878, ly), fill=INK, width=5)
    _floor(d, (35, 49, 69, 255), (56, 189, 248, 120))
    return img


def bg_pepsi_03_fine_print_macro() -> Image.Image:
    """Macro overhead view of giant blue-tinted contract/catalog page with magnifying glass highlight."""
    img = _grad((13, 30, 56), (17, 50, 82), seed=103)
    _soft_glow(img, 540, 680, 420, 390, (34, 211, 238), 55)
    d = ImageDraw.Draw(img)
    # Desk wood border subtly visible
    d.rectangle((0, 0, W, H), outline=(30, 58, 95, 255), width=36)
    # Giant stacked catalog paper
    d.rounded_rectangle((115, 250, 985, 1220), radius=24, fill=(148, 163, 184, 255), outline=INK, width=6)
    d.rounded_rectangle((95, 230, 965, 1200), radius=24, fill=(241, 245, 249, 255), outline=INK, width=8)
    # Blue header bar
    d.rounded_rectangle((130, 268, 930, 385), radius=14, fill=(29, 78, 216, 255), outline=INK, width=5)
    d.text((530, 326), "ORDER CATALOG", fill=WHITE, font=_font(48), anchor="mm")
    # Fake fine-print lines
    for i in range(14):
        ly = 430 + i * 44
        wline = 680 if i % 3 else 520
        d.rounded_rectangle((150, ly, 150 + wline, ly + 16), radius=8, fill=(148, 163, 184, 185))
    # Highlighted clause strip
    d.rounded_rectangle((138, 725, 922, 835), radius=16, fill=(254, 240, 138, 255), outline=AMBER, width=6)
    d.text((530, 780), "10¢ / POINT  •  NO LIMIT", fill=INK, font=_font(40), anchor="mm")
    # Huge magnifying glass offset right so "10¢ / POINT" stays crisp & readable
    d.line((760, 935, 935, 1145), fill=WOOD_DARK, width=38)
    d.line((760, 935, 935, 1145), fill=INK, width=8)
    d.ellipse((460, 625, 845, 1010), fill=(186, 230, 253, 28), outline=INK, width=16)
    d.ellipse((478, 643, 827, 992), outline=CYAN, width=7)
    _floor(d, (20, 38, 62, 255), (34, 211, 238, 90), perspective=False)
    return img


def bg_pepsi_04_checkbook_desk() -> Image.Image:
    """Clean study desk with calculator, towering coin stacks, and giant $700,000 check."""
    img = _grad((15, 42, 62), (18, 74, 92), seed=104)
    _soft_glow(img, 540, 620, 440, 280, (16, 185, 129), 58)
    d = ImageDraw.Draw(img)
    # Wall grid blueprint lines
    for x in range(0, W, 72):
        d.line((x, 0, x, GROUND_Y), fill=(255, 255, 255, 16), width=2)
    for y in range(0, GROUND_Y, 72):
        d.line((0, y, W, y), fill=(255, 255, 255, 16), width=2)
    # Giant check tilted visually on wall/board
    d.rounded_rectangle((110, 320, 970, 745), radius=24, fill=(220, 252, 231, 255), outline=INK, width=8)
    d.rounded_rectangle((140, 350, 940, 715), radius=16, outline=(16, 185, 129, 255), width=4)
    d.text((225, 405), "CHECK #001", fill=(6, 95, 70, 255), font=_font(30), anchor="lm")
    d.text((870, 405), "1996", fill=(6, 95, 70, 255), font=_font(30), anchor="rm")
    d.line((180, 520, 660, 520), fill=SLATE, width=4)
    d.rounded_rectangle((650, 470, 915, 560), radius=12, fill=WHITE, outline=INK, width=5)
    d.text((782, 515), "$700,000", fill=(6, 95, 70, 255), font=_font(40), anchor="mm")
    d.line((180, 625, 890, 625), fill=SLATE, width=4)
    # Coin stacks on desk surface
    for sx, count in ((190, 8), (295, 12), (785, 6), (890, 10)):
        for i in range(count):
            cy = GROUND_Y - 12 - i * 24
            d.ellipse((sx - 44, cy - 16, sx + 44, cy + 16), fill=GOLD, outline=INK, width=4)
            d.arc((sx - 34, cy - 10, sx + 34, cy + 10), 190, 350, fill=AMBER, width=3)
    # Giant calculator in middle-left background
    d.rounded_rectangle((435, 830, 645, GROUND_Y), radius=20, fill=(30, 41, 59, 255), outline=INK, width=6)
    d.rounded_rectangle((460, 860, 620, 935), radius=10, fill=(167, 243, 208, 255), outline=INK, width=4)
    for r in range(3):
        for c in range(3):
            bx = 462 + c * 54
            by = 965 + r * 68
            d.rounded_rectangle((bx, by, bx + 42, by + 50), radius=8, fill=SLATE, outline=INK, width=3)
    _floor(d, (26, 48, 56, 255), (52, 211, 153, 140))
    return img


def bg_pepsi_05_courtroom() -> Image.Image:
    """Dramatic federal courtroom with columns, wooden bench, gavel, and red DENIED seal."""
    img = _grad((22, 28, 54), (39, 48, 86), seed=105)
    _soft_glow(img, 540, 480, 390, 300, (129, 140, 248), 55)
    d = ImageDraw.Draw(img)
    # Classical pillars
    for px in (75, 255, 765, 945):
        d.rectangle((px, 160, px + 68, GROUND_Y), fill=(51, 65, 85, 255), outline=INK, width=5)
        d.rectangle((px - 14, 150, px + 82, 195), fill=(71, 85, 105, 255), outline=INK, width=5)
        for fl in (18, 34, 50):
            d.line((px + fl, 198, px + fl, GROUND_Y), fill=(30, 41, 59, 150), width=3)
    # Scales of justice crest
    d.line((540, 250, 540, 455), fill=GOLD, width=10)
    d.line((395, 315, 685, 315), fill=GOLD, width=10)
    for sx in (395, 685):
        d.line((sx, 315, sx - 42, 415), fill=GOLD, width=4)
        d.line((sx, 315, sx + 42, 415), fill=GOLD, width=4)
        d.pieslice((sx - 56, 395, sx + 56, 445), 0, 180, fill=GOLD, outline=INK, width=4)
    # Judge bench
    d.rounded_rectangle((220, 790, 860, GROUND_Y), radius=18, fill=WOOD_DARK, outline=INK, width=7)
    d.rectangle((195, 760, 885, 815), fill=WOOD, outline=INK, width=6)
    # Gavel resting
    d.rounded_rectangle((435, 690, 545, 745), radius=14, fill=WOOD, outline=INK, width=5)
    d.line((490, 718, 650, 760), fill=WOOD_DARK, width=18)
    # Big dramatic red stamp cleanly ABOVE the mascot head
    d.ellipse((395, 365, 685, 520), outline=(239, 68, 68, 225), width=10)
    d.text((540, 442), "JOKE!", fill=(252, 165, 165, 255), font=_font(56), anchor="mm")
    _floor(d, (28, 36, 62, 255), (148, 163, 184, 120))
    return img


def bg_pepsi_06_disclaimer_sky() -> Image.Image:
    """Clean dusk sky with giant jet flying away and glowing disclaimer shield badge."""
    img = _grad((15, 23, 42), (30, 64, 124), seed=106)
    _soft_glow(img, 540, 520, 400, 260, (56, 189, 248), 62)
    d = ImageDraw.Draw(img)
    # Stars
    rng = np.random.default_rng(106)
    for _ in range(42):
        sx, sy = int(rng.integers(40, W - 40)), int(rng.integers(60, GROUND_Y - 180))
        r = int(rng.integers(2, 5))
        d.ellipse((sx - r, sy - r, sx + r, sy + r), fill=(224, 242, 254, 190))
    _draw_jet(d, 740, 390, scale=1.15)
    # Legal shield emblem
    shield = [(540, 540), (720, 600), (690, 815), (540, 910), (390, 815), (360, 600)]
    d.polygon(shield, fill=(14, 116, 144, 255), outline=INK, width=8)
    d.text((540, 695), "700M", fill=GOLD, font=_font(62), anchor="mm")
    d.text((540, 760), "PTS", fill=WHITE, font=_font(38), anchor="mm")
    _floor(d, (20, 32, 58, 255), (56, 189, 248, 150))
    return img


# =====================================================================
# EPISODE 2: SIEU THI GACH NHO (6 unique backgrounds)
# =====================================================================

def bg_tile_01_windowless_store() -> Image.Image:
    """Supermarket entrance atrium with crossed-out clock & crossed-out window icons on cool teal walls."""
    img = _grad((15, 48, 66), (22, 86, 102), seed=201)
    _soft_glow(img, 540, 520, 420, 260, (45, 212, 191), 58)
    d = ImageDraw.Draw(img)
    # Ceiling fluorescent lights
    for lx in (140, 540, 940):
        d.rounded_rectangle((lx - 110, 120, lx + 110, 158), radius=12, fill=(224, 242, 254, 255), outline=INK, width=4)
    # Left crossed-out window
    d.rounded_rectangle((130, 330, 455, 650), radius=18, fill=(56, 189, 248, 140), outline=INK, width=7)
    d.line((292, 330, 292, 650), fill=INK, width=6)
    d.line((130, 490, 455, 490), fill=INK, width=6)
    d.line((120, 320, 465, 660), fill=RED, width=18)
    d.line((465, 320, 120, 660), fill=RED, width=18)
    # Right crossed-out clock
    d.ellipse((620, 330, 945, 655), fill=WHITE, outline=INK, width=8)
    d.line((782, 492, 782, 390), fill=INK, width=10)
    d.line((782, 492, 860, 510), fill=INK, width=10)
    d.line((610, 320, 955, 665), fill=RED, width=18)
    d.line((955, 320, 610, 665), fill=RED, width=18)
    # Clean supermarket shelves silhouette behind ground
    for sx in (70, 745):
        d.rounded_rectangle((sx, 780, sx + 265, GROUND_Y), radius=12, fill=(30, 64, 82, 255), outline=INK, width=6)
        for ry in (865, 965, 1065, 1165):
            d.line((sx + 10, ry, sx + 255, ry), fill=INK, width=5)
            for bx in range(sx + 28, sx + 230, 48):
                col = CYAN if (bx + ry) % 2 == 0 else GOLD
                d.rounded_rectangle((bx, ry - 48, bx + 34, ry - 6), radius=6, fill=col, outline=INK, width=3)
    _floor(d, (51, 65, 85, 255), (45, 212, 191, 160))
    return img


def bg_tile_02_big_tiles_lane() -> Image.Image:
    """Bright wide supermarket aisle with extra-large calm floor tiles leading straight ahead."""
    img = _grad((17, 56, 78), (28, 98, 122), seed=202)
    _soft_glow(img, 540, 600, 360, 280, (56, 189, 248), 52)
    d = ImageDraw.Draw(img)
    # Perspective aisles left and right
    d.polygon([(0, 280), (295, 580), (295, GROUND_Y), (0, GROUND_Y)], fill=(25, 72, 98, 255), outline=INK, width=6)
    d.polygon([(W, 280), (785, 580), (785, GROUND_Y), (W, GROUND_Y)], fill=(25, 72, 98, 255), outline=INK, width=6)
    # Shelf horizontal stripes
    for frac in (0.25, 0.5, 0.75):
        y1 = int(280 + (GROUND_Y - 280) * frac)
        y2 = int(580 + (GROUND_Y - 580) * frac)
        d.line((0, y1, 295, y2), fill=CYAN, width=5)
        d.line((W, y1, 785, y2), fill=CYAN, width=5)
    # Big tile floor (wide spacing!)
    _floor(d, (71, 85, 105, 255), (125, 211, 252, 170), perspective=False)
    for x in range(0, W + 240, 270):
        d.line((x, GROUND_Y, x + (x - 540) * 0.5, H), fill=(30, 41, 59, 150), width=5)
    for y in (GROUND_Y + 180, GROUND_Y + 410):
        d.line((0, y, W, y), fill=(30, 41, 59, 150), width=5)
    _badge(d, 540, 360, "GẠCH TO  •  VÈO VÈO", TEAL, WHITE, size=38)
    return img


def bg_tile_03_small_tiles_macro() -> Image.Image:
    """Macro split comparison: giant tiles left (quiet) vs dense tiny luxury tiles right (clack-clack!)."""
    img = _grad((13, 28, 48), (20, 48, 74), seed=203)
    d = ImageDraw.Draw(img)
    # Split panels
    d.rounded_rectangle((55, 250, 515, 1185), radius=28, fill=(30, 64, 88, 255), outline=INK, width=7)
    d.rounded_rectangle((565, 250, 1025, 1185), radius=28, fill=(44, 38, 72, 255), outline=INK, width=7)
    # Left: huge tiles
    for x in range(95, 510, 195):
        d.line((x, 380, x, 1160), fill=(186, 230, 253, 180), width=6)
    for y in range(420, 1160, 220):
        d.line((75, y, 495, y), fill=(186, 230, 253, 180), width=6)
    _badge(d, 285, 325, "KHU THƯỜNG", SKY, INK, size=34)
    # Right: dense tiny tiles
    for x in range(590, 1015, 48):
        d.line((x, 380, x, 1160), fill=(250, 204, 21, 175), width=4)
    for y in range(385, 1160, 48):
        d.line((580, y, 1010, y), fill=(250, 204, 21, 175), width=4)
    _badge(d, 795, 325, "KHU ĐẮT TIỀN", GOLD, INK, size=34)
    # Rolling cart wheel icons
    for wx, col in ((285, CYAN), (795, RED)):
        d.ellipse((wx - 70, 810, wx + 70, 950), fill=(30, 41, 59, 255), outline=INK, width=8)
        d.ellipse((wx - 28, 852, wx + 28, 908), fill=col, outline=INK, width=5)
    # Sound ripples on right wheel
    for r in (96, 128, 160):
        d.arc((795 - r, 880 - r, 795 + r, 880 + r), 200, 340, fill=GOLD, width=6)
    _floor(d, (24, 34, 52, 255), (250, 204, 21, 120), perspective=False)
    return img


def bg_tile_04_sound_wave_floor() -> Image.Image:
    """Rhythmic cyan/gold soundwave clack-clack radiating from micro-tile perspective floor."""
    img = _grad((12, 24, 48), (18, 42, 76), seed=204)
    _soft_glow(img, 540, 880, 440, 260, (250, 204, 21), 50)
    d = ImageDraw.Draw(img)
    # High-frequency equalizer bars representing tile clicks
    bar_heights = [120, 360, 110, 420, 140, 390, 125, 450, 145, 405, 120, 370, 115, 410]
    for i, bh in enumerate(bar_heights):
        bx = 78 + i * 68
        col = GOLD if bh > 300 else CYAN
        d.rounded_rectangle((bx, GROUND_Y - 120 - bh, bx + 42, GROUND_Y - 120), radius=12, fill=col, outline=INK, width=4)
    _badge(d, 540, 355, "CỌC!  CỌC!  CỌC!  CỌC!", GOLD, INK, size=40)
    # Tight grid floor
    _floor(d, (30, 41, 59, 255), (250, 204, 21, 160), perspective=False)
    for x in range(0, W + 60, 54):
        d.line((x, GROUND_Y, x + (x - 540) * 0.9, H), fill=(15, 23, 42, 180), width=3)
    for y in range(GROUND_Y + 42, H, 54):
        d.line((0, y, W, y), fill=(15, 23, 42, 180), width=3)
    return img


def bg_tile_05_luxury_shelf() -> Image.Image:
    """Boutique supermarket wine/chocolate shelf glowing warmly while floor stays cool tiled slate."""
    img = _grad((16, 36, 58), (22, 62, 82), seed=205)
    _soft_glow(img, 540, 620, 420, 320, (250, 204, 21), 46)
    d = ImageDraw.Draw(img)
    # Boutique display cabinet
    d.rounded_rectangle((115, 260, 965, GROUND_Y), radius=24, fill=(30, 41, 59, 255), outline=INK, width=8)
    for sy in (470, 710, 950):
        d.rectangle((140, sy, 940, sy + 24), fill=WOOD, outline=INK, width=4)
        for bx in range(185, 895, 115):
            # Premium bottles/boxes
            d.rounded_rectangle((bx, sy - 140, bx + 62, sy), radius=14, fill=TEAL if (bx // 115) % 2 else INDIGO, outline=INK, width=5)
            d.rounded_rectangle((bx + 18, sy - 175, bx + 44, sy - 135), radius=6, fill=SLATE, outline=INK, width=4)
            d.rectangle((bx + 6, sy - 85, bx + 56, sy - 35), fill=GOLD, outline=INK, width=3)
    _floor(d, (45, 55, 72, 255), (250, 204, 21, 150))
    return img


def bg_tile_06_checkout_exit() -> Image.Image:
    """Clean bright mint-teal checkout lane with receipt tape & smart shopper vibe."""
    img = _grad((13, 62, 68), (20, 108, 102), seed=206)
    _soft_glow(img, 540, 500, 400, 260, (167, 243, 208), 64)
    d = ImageDraw.Draw(img)
    # Register counter
    d.rounded_rectangle((150, 880, 930, GROUND_Y), radius=22, fill=(30, 58, 72, 255), outline=INK, width=7)
    d.rounded_rectangle((175, 920, 540, 995), radius=12, fill=(15, 23, 42, 255), outline=INK, width=4)
    # Giant monitor screen on counter
    d.rounded_rectangle((635, 650, 865, 855), radius=18, fill=(15, 23, 42, 255), outline=INK, width=6)
    d.rounded_rectangle((655, 670, 845, 815), radius=10, fill=EMERALD, outline=INK, width=3)
    d.text((750, 742), "STOP!", fill=WHITE, font=_font(44), anchor="mm")
    d.rectangle((730, 850, 770, 885), fill=SLATE, outline=INK, width=4)
    # Floating eye / awareness icon
    d.ellipse((350, 355, 730, 555), fill=WHITE, outline=INK, width=8)
    d.ellipse((475, 390, 605, 520), fill=TEAL, outline=INK, width=6)
    d.ellipse((518, 433, 562, 477), fill=INK)
    _floor(d, (30, 60, 66, 255), (167, 243, 208, 150))
    return img


# =====================================================================
# EPISODE 3: HANG BEN CANH NHANH (6 unique backgrounds)
# =====================================================================

def bg_queue_01_three_lanes() -> Image.Image:
    """Overhead perspective of 3 parallel checkout queues with glowing arrows."""
    img = _grad((15, 32, 64), (24, 58, 98), seed=301)
    _soft_glow(img, 540, 480, 430, 260, (56, 189, 248), 55)
    d = ImageDraw.Draw(img)
    lanes = [(185, "LANE 1", CYAN), (540, "LANE 2", RED), (895, "LANE 3", EMERALD)]
    for cx, label, col in lanes:
        d.rounded_rectangle((cx - 125, 340, cx + 125, GROUND_Y), radius=24, fill=(30, 41, 59, 220), outline=INK, width=6)
        # Register booth top
        d.rounded_rectangle((cx - 95, 385, cx + 95, 505), radius=16, fill=col, outline=INK, width=6)
        d.text((cx, 445), label, fill=INK, font=_font(34), anchor="mm")
        # Queue floor dashes
        for qy in range(565, GROUND_Y - 40, 110):
            d.rounded_rectangle((cx - 60, qy, cx + 60, qy + 24), radius=12, fill=(148, 163, 184, 110))
    _floor(d, (30, 44, 68, 255), (56, 189, 248, 150))
    return img


def bg_queue_02_probability_board() -> Image.Image:
    """Clean chalkboard/glassboard showing 1/3 vs 2/3 probability split cleanly."""
    img = _grad((11, 36, 52), (16, 68, 84), seed=302)
    _soft_glow(img, 540, 560, 420, 300, (34, 211, 238), 52)
    d = ImageDraw.Draw(img)
    # Glassboard frame
    d.rounded_rectangle((85, 255, 995, 1020), radius=30, fill=(15, 29, 46, 245), outline=CYAN, width=7)
    # Pie chart left
    box = (175, 420, 535, 780)
    d.pieslice(box, -90, 30, fill=EMERALD, outline=INK, width=7)
    d.pieslice(box, 30, 270, fill=RED, outline=INK, width=7)
    d.text((355, 865), "1/3 THẮNG", fill=EMERALD, font=_font(38), anchor="mm")
    # Big 67% bar right
    d.rounded_rectangle((625, 410, 915, 790), radius=24, fill=(30, 41, 59, 255), outline=INK, width=6)
    d.rounded_rectangle((640, 520, 900, 775), radius=18, fill=RED, outline=INK, width=4)
    d.text((770, 645), "67%", fill=WHITE, font=_font(72), anchor="mm")
    d.text((770, 865), "CHỌN CHẬM", fill=(252, 165, 165, 255), font=_font(38), anchor="mm")
    _floor(d, (22, 42, 58, 255), (34, 211, 238, 120))
    return img


def bg_queue_03_snail_vs_rocket() -> Image.Image:
    """Macro race track comparing blazing fast neighboring lane vs frozen slow lane."""
    img = _grad((15, 28, 52), (26, 46, 78), seed=303)
    d = ImageDraw.Draw(img)
    # Top fast lane
    d.rounded_rectangle((85, 310, 995, 620), radius=30, fill=(6, 78, 59, 255), outline=INK, width=8)
    for sx in range(130, 900, 110):
        d.polygon([(sx, 405), (sx + 65, 465), (sx, 525)], fill=EMERALD)
    _badge(d, 540, 465, "HÀNG BÊN  •  VÈO VÈO", GOLD, INK, size=40)
    # Bottom frozen lane
    d.rounded_rectangle((85, 725, 995, 1035), radius=30, fill=(69, 26, 36, 255), outline=INK, width=8)
    for bx in (260, 440, 620, 800):
        d.rounded_rectangle((bx - 26, 825, bx + 26, 935), radius=10, fill=RED, outline=INK, width=5)
    _badge(d, 540, 880, "HÀNG MÌNH  •  ĐỨNG IM", WHITE, INK, size=40)
    _floor(d, (28, 38, 58, 255), (148, 163, 184, 120))
    return img


def bg_queue_04_switching_maze() -> Image.Image:
    """Zig-zag lane-switching arrow diagram showing jumping straight into another jammed queue."""
    img = _grad((22, 27, 58), (36, 44, 88), seed=304)
    _soft_glow(img, 540, 640, 420, 320, (245, 158, 11), 46)
    d = ImageDraw.Draw(img)
    # 3 vertical lanes with red bottleneck gates
    for lx, gate_y in ((230, 800), (540, 560), (850, 920)):
        d.rounded_rectangle((lx - 90, 290, lx + 90, GROUND_Y - 30), radius=20, fill=(30, 41, 59, 220), outline=INK, width=6)
        d.rounded_rectangle((lx - 98, gate_y, lx + 98, gate_y + 42), radius=10, fill=RED, outline=INK, width=5)
    # Zig-zag dashed path
    pts = [(230, 960), (540, 740), (850, 1020), (540, 440)]
    d.line(pts, fill=GOLD, width=14, joint="curve")
    for px, py in pts:
        d.ellipse((px - 22, py - 22, px + 22, py + 22), fill=GOLD, outline=INK, width=5)
    _floor(d, (28, 36, 62, 255), (250, 204, 21, 130))
    return img


def bg_queue_05_stopwatch_cafe() -> Image.Image:
    """Calm bubble-tea / coffee counter with giant floating stopwatch showing illusion vs reality."""
    img = _grad((15, 52, 64), (24, 92, 106), seed=305)
    _soft_glow(img, 540, 520, 380, 280, (45, 212, 191), 58)
    d = ImageDraw.Draw(img)
    # Giant stopwatch
    d.rounded_rectangle((490, 225, 590, 285), radius=12, fill=GOLD, outline=INK, width=6)
    d.ellipse((280, 275, 800, 795), fill=WHITE, outline=INK, width=12)
    d.ellipse((325, 320, 755, 750), fill=(241, 245, 249, 255), outline=TEAL, width=6)
    d.pieslice((325, 320, 755, 750), -90, 150, fill=(254, 240, 138, 170))
    d.line((540, 535, 540, 375), fill=INK, width=12)
    d.line((540, 535, 675, 600), fill=RED, width=10)
    d.ellipse((518, 513, 562, 557), fill=INK)
    # Counter silhouette
    d.rounded_rectangle((120, 960, 960, GROUND_Y), radius=20, fill=WOOD_DARK, outline=INK, width=7)
    _floor(d, (28, 54, 64, 255), (45, 212, 191, 140))
    return img


def bg_queue_06_zen_lane() -> Image.Image:
    """Peaceful emerald & sky gradient hall with single bright straight path and smiley trophy."""
    img = _grad((12, 54, 62), (16, 112, 98), seed=306)
    _soft_glow(img, 540, 480, 420, 280, (52, 211, 153), 68)
    d = ImageDraw.Draw(img)
    # Sunburst subtle rays
    for a in range(0, 360, 30):
        rad = math.radians(a)
        x2, y2 = 540 + int(math.cos(rad) * 520), 480 + int(math.sin(rad) * 520)
        d.line((540, 480, x2, y2), fill=(255, 255, 255, 20), width=18)
    # Clean single glowing carpet
    d.polygon([(400, GROUND_Y), (680, GROUND_Y), (860, H), (220, H)], fill=(16, 185, 129, 220), outline=INK, width=6)
    _badge(d, 540, 420, "ĐỨNG IM = THẮNG!", GOLD, INK, size=44)
    _floor(d, (16, 62, 58, 255), (167, 243, 208, 160), perspective=False)
    return img


# =====================================================================
# EPISODE 4: BAY GHE QUAN AN NHANH (6 unique backgrounds)
# =====================================================================

def bg_chair_01_split_restaurants() -> Image.Image:
    """Split scene: harsh bright fast-food stool on left vs cozy warm cafe sofa on right."""
    img = _grad((24, 34, 58), (30, 44, 68), seed=401)
    d = ImageDraw.Draw(img)
    # Left harsh zone (cool stark white/crimson accent)
    d.rectangle((0, 0, W // 2, GROUND_Y), fill=(195, 215, 232, 255))
    d.rectangle((0, 0, W // 2, 130), fill=RED)
    d.text((W // 4, 65), "ĂN NHANH", fill=WHITE, font=_font(44), anchor="mm")
    # Hard tilted stool
    d.polygon([(140, 860), (410, 915), (400, 960), (130, 905)], fill=RED, outline=INK, width=7)
    d.line((170, 915, 150, GROUND_Y), fill=SLATE, width=18)
    d.line((375, 955, 395, GROUND_Y), fill=SLATE, width=18)
    # Right cozy zone (deep teal/wood accent)
    d.rectangle((W // 2, 0, W, GROUND_Y), fill=(20, 56, 68, 255))
    d.rectangle((W // 2, 0, W, 130), fill=TEAL)
    d.text((W * 3 // 4, 65), "CÀ PHÊ", fill=WHITE, font=_font(44), anchor="mm")
    # Plush armchair
    d.rounded_rectangle((635, 760, 965, 1080), radius=48, fill=(180, 130, 92, 255), outline=INK, width=7)
    d.rounded_rectangle((610, 915, 990, 1140), radius=36, fill=(214, 158, 112, 255), outline=INK, width=7)
    d.rounded_rectangle((655, 1135, 705, GROUND_Y), radius=8, fill=WOOD_DARK, outline=INK, width=5)
    d.rounded_rectangle((895, 1135, 945, GROUND_Y), radius=8, fill=WOOD_DARK, outline=INK, width=5)
    # Divider line
    d.line((W // 2, 0, W // 2, GROUND_Y), fill=INK, width=12)
    _floor(d, (38, 48, 66, 255), (250, 204, 21, 140))
    return img


def bg_chair_02_tilted_geometry() -> Image.Image:
    """Blueprint macro showing 13° downward tilted seat angle pushing customers forward."""
    img = _grad((12, 34, 62), (16, 56, 92), seed=402)
    _soft_glow(img, 540, 680, 400, 280, (56, 189, 248), 52)
    d = ImageDraw.Draw(img)
    for x in range(0, W, 64):
        d.line((x, 0, x, GROUND_Y), fill=(255, 255, 255, 20), width=2)
    for y in range(0, GROUND_Y, 64):
        d.line((0, y, W, y), fill=(255, 255, 255, 20), width=2)
    # Huge blueprint chair profile
    d.line((250, 420, 285, 840), fill=WHITE, width=28)
    d.line((285, 840, 760, 955), fill=CYAN, width=32)  # visibly tilted down!
    d.line((320, 860, 280, GROUND_Y), fill=WHITE, width=24)
    d.line((690, 945, 730, GROUND_Y), fill=WHITE, width=24)
    # Horizontal dashed reference + angle arc
    d.line((285, 840, 820, 840), fill=(250, 204, 21, 200), width=5)
    d.arc((640, 740, 860, 960), 0, 18, fill=GOLD, width=8)
    _badge(d, 790, 780, "NGHIÊNG 13°", GOLD, INK, size=38)
    _floor(d, (20, 38, 64, 255), (56, 189, 248, 140), perspective=False)
    return img


def bg_chair_03_turnover_timer() -> Image.Image:
    """Fast-food dining table with glowing 12-minute countdown ring and conveyor belt arrow."""
    img = _grad((38, 22, 48), (64, 30, 56), seed=403)
    _soft_glow(img, 540, 490, 380, 280, (239, 68, 68), 55)
    d = ImageDraw.Draw(img)
    # Circular stopwatch
    d.ellipse((325, 275, 755, 705), fill=(15, 23, 42, 245), outline=RED, width=16)
    d.pieslice((345, 295, 735, 685), -90, 10, fill=(239, 68, 68, 150))
    d.text((540, 490), "12'", fill=WHITE, font=_font(118), anchor="mm")
    # Conveyor arrows underneath
    for cx in (220, 430, 640, 850):
        d.polygon([(cx - 45, 825), (cx + 25, 875), (cx - 45, 925)], fill=GOLD)
    # Bright ceiling glare lights
    for lx in (200, 540, 880):
        d.polygon([(lx - 40, 80), (lx + 40, 80), (lx + 110, 220), (lx - 110, 220)], fill=(254, 249, 195, 45))
    _floor(d, (46, 32, 52, 255), (239, 68, 68, 140))
    return img


def bg_chair_04_cozy_cafe_interior() -> Image.Image:
    """Deep teal-walled cafe with hanging warm pendant lamps, sofa, and gentle coffee steam."""
    img = _grad((16, 46, 54), (24, 72, 78), seed=404)
    _soft_glow(img, 540, 560, 420, 320, (245, 158, 11), 54)
    d = ImageDraw.Draw(img)
    # Hanging pendant lights
    for lx, cord_h in ((240, 270), (540, 220), (840, 270)):
        d.line((lx, 0, lx, cord_h), fill=INK, width=6)
        d.pieslice((lx - 72, cord_h - 10, lx + 72, cord_h + 110), 180, 360, fill=(217, 155, 67, 255), outline=INK, width=6)
        d.ellipse((lx - 26, cord_h + 38, lx + 26, cord_h + 76), fill=(254, 240, 138, 255))
    # Huge cozy couch
    d.rounded_rectangle((140, 860, 940, GROUND_Y), radius=46, fill=(146, 98, 66, 255), outline=INK, width=7)
    d.rounded_rectangle((180, 790, 900, 980), radius=36, fill=(180, 126, 86, 255), outline=INK, width=7)
    # Window with soft evening city silhouette
    d.rounded_rectangle((310, 380, 770, 690), radius=24, fill=(15, 29, 52, 255), outline=WOOD, width=10)
    d.ellipse((640, 425, 705, 490), fill=(254, 240, 138, 230))
    _floor(d, (58, 42, 34, 255), (245, 158, 11, 120))
    return img


def bg_chair_05_cup_multiplier() -> Image.Image:
    """Macro dark-teal cafe wall showing 1 coffee cup multiplying into 2nd cup with revenue arrow."""
    img = _grad((15, 38, 54), (20, 64, 80), seed=405)
    _soft_glow(img, 540, 560, 400, 280, (16, 185, 129), 52)
    d = ImageDraw.Draw(img)
    # Cup 1 & Cup 2
    for cx, tag in ((305, "LY 1"), (775, "LY 2")):
        d.rounded_rectangle((cx - 95, 560, cx + 95, 895), radius=26, fill=WHITE, outline=INK, width=8)
        d.rectangle((cx - 95, 650, cx + 95, 770), fill=TEAL, outline=INK, width=5)
        d.rounded_rectangle((cx - 110, 510, cx + 110, 565), radius=14, fill=(203, 213, 225, 255), outline=INK, width=6)
        _badge(d, cx, 970, tag, GOLD if cx > 540 else CYAN, INK, size=38)
    # Plus arrow between cups
    d.polygon([(450, 695), (565, 695), (565, 650), (635, 725), (565, 800), (565, 755), (450, 755)], fill=EMERALD, outline=INK, width=6)
    _badge(d, 540, 345, "NGỒI LÂU = GỌI THÊM", GOLD, INK, size=38)
    _floor(d, (26, 46, 56, 255), (52, 211, 153, 140))
    return img


def bg_chair_06_smart_choice_hall() -> Image.Image:
    """Clean studio slate background with balanced clock & golden chair icon."""
    img = _grad((15, 30, 54), (24, 58, 86), seed=406)
    _soft_glow(img, 540, 540, 400, 260, (56, 189, 248), 60)
    d = ImageDraw.Draw(img)
    # Subtle concentric halo
    for r in (210, 315, 420):
        d.ellipse((540 - r, 540 - r, 540 + r, 540 + r), outline=(148, 163, 184, 42), width=4)
    # Two clean icon pills left & right
    _badge(d, 285, 510, "ĂN = 12'", RED, WHITE, size=40)
    _badge(d, 795, 510, "CHILL = 2H", EMERALD, INK, size=40)
    _floor(d, (28, 42, 62, 255), (56, 189, 248, 140))
    return img


# =====================================================================
# EPISODE 5: HIEU UNG CANH CUA (6 unique backgrounds)
# =====================================================================

def bg_door_01_glowing_doorway() -> Image.Image:
    """Cool living room opening into a glowing cyan portal doorway to the kitchen."""
    img = _grad((16, 28, 56), (26, 48, 84), seed=501)
    _soft_glow(img, 540, 680, 390, 420, (34, 211, 238), 72)
    d = ImageDraw.Draw(img)
    # Framed doorway
    d.rounded_rectangle((285, 250, 795, GROUND_Y), radius=18, fill=(14, 116, 144, 255), outline=INK, width=10)
    d.rounded_rectangle((320, 285, 760, GROUND_Y), radius=12, fill=(186, 230, 253, 215), outline=CYAN, width=6)
    # Subtle kitchen silhouette inside doorway
    d.rectangle((360, 860, 720, GROUND_Y), fill=(51, 65, 85, 190))
    d.rounded_rectangle((560, 660, 710, GROUND_Y), radius=10, fill=(226, 232, 240, 220), outline=INK, width=4)
    # Floating question marks around threshold
    for qx, qy, sz in ((205, 420, 74), (860, 395, 82), (185, 680, 56), (890, 710, 60)):
        d.text((qx, qy), "?", fill=GOLD, font=_font(sz), anchor="mm")
    _floor(d, (35, 49, 69, 255), (34, 211, 238, 170))
    return img


def bg_door_02_brain_ram_reset() -> Image.Image:
    """Clean dark-indigo neural studio with glowing brain chip & RAM CLEAR progress bar."""
    img = _grad((13, 20, 46), (22, 34, 74), seed=502)
    _soft_glow(img, 540, 520, 420, 300, (99, 102, 241), 65)
    d = ImageDraw.Draw(img)
    # Circuit traces
    for y in (320, 480, 640, 800):
        d.line((0, y, 260, y), fill=(56, 189, 248, 80), width=5)
        d.line((820, y, W, y), fill=(56, 189, 248, 80), width=5)
    # Brain chip frame
    d.rounded_rectangle((270, 300, 810, 790), radius=36, fill=(30, 41, 59, 255), outline=CYAN, width=10)
    # Inner RAM bar
    d.rounded_rectangle((330, 495, 750, 595), radius=24, fill=(15, 23, 42, 255), outline=WHITE, width=5)
    d.rounded_rectangle((344, 509, 430, 581), radius=16, fill=RED)
    d.text((540, 405), "BỘ NHỚ NGẮN HẠN", fill=CYAN, font=_font(36), anchor="mm")
    d.text((540, 680), "RAM: 0%", fill=GOLD, font=_font(52), anchor="mm")
    _floor(d, (20, 30, 58, 255), (99, 102, 241, 160))
    return img


def bg_door_03_two_rooms_folder() -> Image.Image:
    """Side-by-side rooms rendered as two OS folders with a glowing RESET boundary door."""
    img = _grad((15, 32, 58), (22, 54, 86), seed=503)
    d = ImageDraw.Draw(img)
    # Left folder (Room A)
    d.rounded_rectangle((70, 360, 455, 860), radius=24, fill=(37, 99, 235, 255), outline=INK, width=8)
    d.rounded_rectangle((70, 320, 260, 395), radius=14, fill=(59, 130, 246, 255), outline=INK, width=7)
    d.text((262, 610), "PHÒNG A", fill=WHITE, font=_font(44), anchor="mm")
    # Right folder (Room B)
    d.rounded_rectangle((625, 360, 1010, 860), radius=24, fill=(16, 185, 129, 255), outline=INK, width=8)
    d.rounded_rectangle((625, 320, 815, 395), radius=14, fill=(52, 211, 153, 255), outline=INK, width=7)
    d.text((818, 610), "PHÒNG B", fill=INK, font=_font(44), anchor="mm")
    # Center glowing doorway divider
    d.rounded_rectangle((515, 250, 565, GROUND_Y), radius=12, fill=GOLD, outline=INK, width=6)
    _badge(d, 540, 245, "RESET!", RED, WHITE, size=38)
    _floor(d, (26, 40, 64, 255), (250, 204, 21, 140))
    return img


def bg_door_04_empty_kitchen() -> Image.Image:
    """Clean minimalist midnight-blue kitchen with open glowing fridge & floating blank thought cloud."""
    img = _grad((15, 38, 62), (24, 68, 92), seed=504)
    _soft_glow(img, 320, 680, 320, 360, (186, 230, 253), 68)
    d = ImageDraw.Draw(img)
    # Fridge
    d.rounded_rectangle((120, 390, 440, GROUND_Y), radius=24, fill=(226, 232, 240, 255), outline=INK, width=8)
    d.rounded_rectangle((145, 425, 415, 840), radius=14, fill=(186, 230, 253, 255), outline=INK, width=5)
    d.line((145, 580, 415, 580), fill=WHITE, width=10)
    d.line((145, 710, 415, 710), fill=WHITE, width=10)
    # Cabinets right
    d.rounded_rectangle((620, 380, 965, 595), radius=16, fill=(30, 58, 82, 255), outline=INK, width=6)
    d.rounded_rectangle((620, 925, 965, GROUND_Y), radius=14, fill=(30, 58, 82, 255), outline=INK, width=6)
    # Floating blank thought cloud
    _draw_cloud(d, 745, 735, 1.35, WHITE)
    d.text((745, 735), "...", fill=SLATE, font=_font(64), anchor="mm")
    _floor(d, (35, 52, 70, 255), (186, 230, 253, 140))
    return img


def bg_door_05_rewind_arrow() -> Image.Image:
    """Clever teal/gold hallway with giant curved rewind arrow leading back through the door."""
    img = _grad((14, 48, 64), (19, 86, 98), seed=505)
    _soft_glow(img, 540, 540, 420, 300, (45, 212, 191), 62)
    d = ImageDraw.Draw(img)
    # Door frame on left
    d.rounded_rectangle((140, 320, 460, GROUND_Y), radius=18, fill=(15, 29, 52, 255), outline=CYAN, width=8)
    # Giant curved rewind arc arrow
    d.arc((240, 360, 880, 920), 210, 355, fill=GOLD, width=28)
    d.polygon([(205, 540), (295, 465), (305, 585)], fill=GOLD, outline=INK, width=5)
    _badge(d, 635, 595, "BƯỚC LÙI LẠI!", GOLD, INK, size=40)
    # Lightbulb halo top right
    d.ellipse((740, 260, 890, 410), fill=(254, 240, 138, 220), outline=INK, width=7)
    _floor(d, (26, 54, 66, 255), (250, 204, 21, 150))
    return img


def bg_door_06_memory_restored() -> Image.Image:
    """Bright emerald-accented room with glowing restored memory checkmark & coffee mug cue."""
    img = _grad((12, 52, 60), (18, 98, 90), seed=506)
    _soft_glow(img, 540, 480, 420, 280, (52, 211, 153), 68)
    d = ImageDraw.Draw(img)
    # Huge emerald checkmark circle
    d.ellipse((355, 280, 725, 650), fill=EMERALD, outline=INK, width=10)
    d.line([(450, 470), (520, 540), (645, 395)], fill=WHITE, width=26, joint="curve")
    _badge(d, 540, 745, "NHỚ RA RỒI!", GOLD, INK, size=44)
    _floor(d, (22, 58, 56, 255), (167, 243, 208, 160))
    return img


# =====================================================================
# REGISTRY + 2D BANK ARCHIVER (data/library/ + data/studio.db)
# =====================================================================

BG_REGISTRY: dict[str, tuple[str, str, str, Callable[[], Image.Image]]] = {
    # (name_vi, location, tags_vi, builder_fn)
    "pepsi_01_sky_jet": ("Bầu trời máy bay Harrier · Pepsi 700K", "airport", "pepsi máy bay chiến đấu harrier bầu trời đường băng 2d", bg_pepsi_01_sky_jet),
    "pepsi_02_tv_ad_room": ("Phòng khách TV quảng cáo 1996", "living_room", "tv quảng cáo 7 triệu điểm phòng khách retro pepsi 2d", bg_pepsi_02_tv_ad_room),
    "pepsi_03_fine_print_macro": ("Cận cảnh điều khoản nhỏ kính lúp", "library", "điều khoản catalog kính lúp 10 xu macro 2d", bg_pepsi_03_fine_print_macro),
    "pepsi_04_checkbook_desk": ("Bàn viết tấm séc 700.000 đô", "bank", "séc 700000 đô đồng xu máy tính bàn ngân hàng 2d", bg_pepsi_04_checkbook_desk),
    "pepsi_05_courtroom": ("Phòng xử án vụ kiện Pepsi", "meeting_room", "tòa án búa thẩm phán cán cân công lý vụ kiện 2d", bg_pepsi_05_courtroom),
    "pepsi_06_disclaimer_sky": ("Khiên pháp lý bầu trời đêm", "mind_void", "khiên pháp lý bầu trời đêm máy bay bay đi 2d", bg_pepsi_06_disclaimer_sky),

    "tile_01_windowless_store": ("Siêu thị không cửa sổ không đồng hồ", "supermarket", "siêu thị không cửa sổ đồng hồ gạch chéo kệ hàng 2d", bg_tile_01_windowless_store),
    "tile_02_big_tiles_lane": ("Lối đi siêu thị gạch lớn", "supermarket", "siêu thị lối đi gạch to xe đẩy nhanh 2d", bg_tile_02_big_tiles_lane),
    "tile_03_small_tiles_macro": ("So sánh gạch to vs gạch nhỏ", "supermarket", "cận cảnh gạch to gạch nhỏ bánh xe đẩy siêu thị 2d", bg_tile_03_small_tiles_macro),
    "tile_04_sound_wave_floor": ("Sóng âm cọc cọc sàn gạch nhỏ", "supermarket", "sóng âm equalizer sàn gạch nhỏ siêu thị 2d", bg_tile_04_sound_wave_floor),
    "tile_05_luxury_shelf": ("Kệ hàng đắt tiền siêu thị", "shopping_mall", "kệ hàng cao cấp chai thủy tinh siêu thị ánh vàng 2d", bg_tile_05_luxury_shelf),
    "tile_06_checkout_exit": ("Quầy thanh toán tỉnh thức", "convenience_store", "quầy thanh toán siêu thị mắt cảnh giác tiết kiệm 2d", bg_tile_06_checkout_exit),

    "queue_01_three_lanes": ("3 hàng chờ song song quầy thu ngân", "supermarket", "xếp hàng 3 làn thu ngân chờ đợi 2d", bg_queue_01_three_lanes),
    "queue_02_probability_board": ("Bảng xác suất 1/3 vs 67%", "classroom", "bảng kính xác suất biểu đồ tròn 67% toán học 2d", bg_queue_02_probability_board),
    "queue_03_snail_vs_rocket": ("Đường đua hàng nhanh vs hàng kẹt", "mind_void", "so sánh hàng bên cạnh nhanh hàng mình đứng yên 2d", bg_queue_03_snail_vs_rocket),
    "queue_04_switching_maze": ("Mê cung đổi hàng liên tục", "mind_void", "zíc zắc đổi hàng nút thắt cổ chai kẹt lại 2d", bg_queue_04_switching_maze),
    "queue_05_stopwatch_cafe": ("Đồng hồ bấm giờ quầy trà sữa", "cafe", "đồng hồ bấm giờ trà sữa chờ đợi ảo giác 2d", bg_queue_05_stopwatch_cafe),
    "queue_06_zen_lane": ("Làn đường xanh bình thản", "city_park", "lối đi xanh đứng im thắng tâm lý học 2d", bg_queue_06_zen_lane),

    "chair_01_split_restaurants": ("Đối lập quán ăn nhanh vs quán cà phê", "restaurant", "so sánh ghế cứng ăn nhanh ghế êm cà phê 2d", bg_chair_01_split_restaurants),
    "chair_02_tilted_geometry": ("Bản vẽ kỹ thuật ghế nghiêng 13 độ", "science_lab", "bản vẽ blueprint góc nghiêng ghế ăn nhanh 13 độ 2d", bg_chair_02_tilted_geometry),
    "chair_03_turnover_timer": ("Đồng hồ đếm ngược 12 phút ăn nhanh", "restaurant", "đếm ngược 12 phút xoay vòng bàn quán ăn nhanh 2d", bg_chair_03_turnover_timer),
    "chair_04_cozy_cafe_interior": ("Không gian quán cà phê đèn ấm", "cafe", "quán cà phê ghế sofa đèn treo ấm cúng 2d", bg_chair_04_cozy_cafe_interior),
    "chair_05_cup_multiplier": ("Ly cà phê nhân đôi 1 thành 2", "cafe", "gọi thêm ly thứ hai doanh thu quán cà phê 2d", bg_chair_05_cup_multiplier),
    "chair_06_smart_choice_hall": ("Sân khấu so sánh 12 phút vs 2 giờ", "inner_stage", "so sánh 12 phút 2 giờ tâm lý thiết kế 2d", bg_chair_06_smart_choice_hall),

    "door_01_glowing_doorway": ("Khung cửa phát sáng vào bếp", "living_room", "cánh cửa phát sáng dấu hỏi phòng khách nhà bếp 2d", bg_door_01_glowing_doorway),
    "door_02_brain_ram_reset": ("Chip não bộ xóa RAM về 0%", "mind_void", "não bộ ram 0 phần trăm trí nhớ ngắn hạn 2d", bg_door_02_brain_ram_reset),
    "door_03_two_rooms_folder": ("Hai thư mục phòng A và phòng B", "computer_room", "thư mục phòng a phòng b nút reset hiệu ứng cánh cửa 2d", bg_door_03_two_rooms_folder),
    "door_04_empty_kitchen": ("Nhà bếp tủ lạnh mở đầu trống rỗng", "kitchen", "nhà bếp tủ lạnh đám mây suy nghĩ trống rỗng 2d", bg_door_04_empty_kitchen),
    "door_05_rewind_arrow": ("Hành lang mũi tên bước lùi lại", "living_room", "mũi tên tua ngược bước lùi lại cánh cửa nhớ ra 2d", bg_door_05_rewind_arrow),
    "door_06_memory_restored": ("Phòng xanh lá ký ức phục hồi", "inner_stage", "dấu tích xanh lá nhớ ra rồi mẹo chữa quên 2d", bg_door_06_memory_restored),
}


def build_and_archive_bg(key: str, dest_png: Path, *, source_tag: str) -> dict[str, str]:
    """Generate a creative 2D background, save to scene path, AND archive in data/library + studio.db."""
    name_vi, location, tags_vi, fn = BG_REGISTRY[key]
    img = fn().convert("RGB")
    dest_png = Path(dest_png)
    dest_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest_png, "PNG")

    raw_bytes = dest_png.read_bytes()
    sha = hashlib.sha256(raw_bytes).hexdigest()

    LIBRARY_DIR.mkdir(parents=True, exist_ok=True)
    lib_png = LIBRARY_DIR / f"{sha}.png"
    lib_thumb = LIBRARY_DIR / f"{sha}.thumb.png"
    if not lib_png.is_file():
        lib_png.write_bytes(raw_bytes)
    if not lib_thumb.is_file():
        img.resize((270, 480), Image.Resampling.LANCZOS).save(lib_thumb, "PNG")

    # Upsert into library_assets table in data/studio.db
    conn = sqlite3.connect(str(DB_PATH))
    try:
        exists = conn.execute("SELECT id FROM library_assets WHERE sha256 = ?", (sha,)).fetchone()
        if not exists:
            conn.execute(
                """INSERT INTO library_assets
                   (id, sha256, name, location, view, tags, width, height, state, source, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    uuid.uuid4().hex,
                    sha,
                    name_vi,
                    location,
                    "wide",
                    tags_vi,
                    W,
                    H,
                    "approved",
                    f"custom_2d:{source_tag}:{key}",
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            conn.commit()
    finally:
        conn.close()

    return {"key": key, "sha256": sha, "name": name_vi, "location": location, "library_path": str(lib_png)}


if __name__ == "__main__":
    print(f"Registered {len(BG_REGISTRY)} creative 2D backgrounds.")
