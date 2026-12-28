"""30fps animated 2D Infographic renderer & Vietnamese card spellchecker ($0 local, Pillow + FFmpeg pipe)."""
from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT_PATH = ROOT / "assets" / "fonts" / "BeVietnamPro-ExtraBold.ttf"
INK = (24, 24, 34, 255)

# Targeted high-precision Vietnamese infographic typo map (tone/diacritic slips seen in production).
_INFOGRAPHIC_TYPOS: dict[str, str] = {
    "PHÁT LẬP": "PHÁT LẶP",
    "LẬP LẠI": "LẶP LẠI",
    "LẬP ĐI LẬP LẠI": "LẶP ĐI LẶP LẠI",
    "XÓA NHANH KHỎI ĐẨU": "XÓA NHANH KHỎI ĐẦU",
    "KÝ ỨC XẨU HỔ": "KÝ ỨC XẤU HỔ",
    "HIỆU ỨNG ĐÈN RỘI": "HIỆU ỨNG ĐÈN RỌI",
    "CHẾ ĐỘ CHẠY NGẨM": "CHẾ ĐỘ CHẠY NGẦM",
    "QUÊ ĐỔ": "QUÊ ĐỘ",
}


def check_infographic_spelling(texts: list[str]) -> list[dict[str, str]]:
    """Return list of {original, found, suggestion} for known Vietnamese infographic typos."""
    issues: list[dict[str, str]] = []
    for raw in texts:
        s = str(raw or "")
        up = s.upper()
        for bad, good in _INFOGRAPHIC_TYPOS.items():
            if bad in up:
                issues.append({"original": s, "found": bad, "suggestion": good})
    return issues


def _font(sz: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_PATH), sz) if FONT_PATH.is_file() else ImageFont.load_default()


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def _ease_out_cubic(t: float) -> float:
    u = _clamp01(t)
    return 1.0 - (1.0 - u) ** 3


def _ease_out_back(t: float, s: float = 1.45) -> float:
    u = _clamp01(t) - 1.0
    return 1.0 + u * u * ((s + 1.0) * u + s)


def _draw_cinema_stage_base(w: int, h: int) -> Image.Image:
    img = Image.new("RGBA", (w, h), (15, 23, 42, 255))
    d = ImageDraw.Draw(img)
    for i in range(48):
        t = i / 47
        d.rectangle((0, int(h * i / 48), w, int(h * (i + 1) / 48) + 1), fill=(int(11 + 15 * t), int(18 + 18 * t), int(36 + 26 * t), 255))
    for ox, col in ((0, (127, 29, 29, 255)), (48, (153, 27, 27, 255))):
        d.rounded_rectangle((-80 + ox, -40, 145 + ox, int(h * 0.71)), radius=90, fill=col, outline=INK, width=7)
        d.rounded_rectangle((w - 145 - ox, -40, w + 80 - ox, int(h * 0.71)), radius=90, fill=col, outline=INK, width=7)
    for cx in range(90, 1080, 180):
        d.ellipse((cx - 125, -110, cx + 125, 120), fill=(185, 28, 28, 255), outline=INK, width=7)
    fy = int(h * 0.71)
    d.rectangle((0, fy, w, h), fill=(51, 36, 46, 255))
    d.rectangle((0, fy - 24, w, fy + 6), fill=(120, 53, 15, 255), outline=INK, width=6)
    return img


def _draw_spinning_reel(d: ImageDraw.ImageDraw, rx: int, ry: int, rad: int, angle_rad: float) -> None:
    d.ellipse((rx - rad, ry - rad, rx + rad, ry + rad), fill=(250, 204, 21, 255), outline=INK, width=8)
    d.ellipse((rx - rad + 26, ry - rad + 26, rx + rad - 26, ry + rad - 26), fill=(30, 41, 59, 255), outline=INK, width=5)
    for k in range(6):
        a = angle_rad + k * math.pi / 3.0
        hx = int(round(rx + math.cos(a) * (rad * 0.50)))
        hy = int(round(ry + math.sin(a) * (rad * 0.50)))
        d.ellipse((hx - 20, hy - 20, hx + 20, hy + 20), fill=(250, 204, 21, 255), outline=INK, width=4)
    d.ellipse((rx - 22, ry - 22, rx + 22, ry + 22), fill=(220, 38, 38, 255), outline=INK, width=5)


def _paste_scaled_card(canvas: Image.Image, card: Image.Image, cx: int, cy: int, scale: float, y_offset: int = 0) -> None:
    sc = max(0.05, float(scale))
    if abs(sc - 1.0) > 0.01:
        nw = max(8, int(round(card.width * sc)))
        nh = max(8, int(round(card.height * sc)))
        drawn = card.resize((nw, nh), Image.Resampling.BILINEAR)
    else:
        drawn = card
    canvas.alpha_composite(drawn, (int(round(cx - drawn.width / 2)), int(round(cy - drawn.height / 2 + y_offset))))


def _render_spinning_reel_frames(frames: int, fps: int, w: int, h: int):
    base = _draw_cinema_stage_base(w, h)
    bd = ImageDraw.Draw(base)
    bd.rounded_rectangle((170, 240, 910, 350), radius=55, fill=(249, 115, 22, 255), outline=INK, width=7)
    bd.text((540, 295), "CHẾ ĐỘ CHẠY NGẦM", fill=(255, 255, 255, 255), font=_font(50), anchor="mm")

    # Lower card pre-rendered for smooth pop-in at start
    card = Image.new("RGBA", (860, 310), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((10, 10, 850, 300), radius=32, fill=(254, 243, 199, 255), outline=INK, width=8)
    for x in range(45, 810, 68):
        cd.rounded_rectangle((x, 28, x + 34, 56), radius=6, fill=(30, 41, 59, 255))
        cd.rounded_rectangle((x, 254, x + 34, 282), radius=6, fill=(30, 41, 59, 255))
    # Fixed spelling: PHÁT LẶP LÚC 01:00 SÁNG
    cd.text((430, 120), "CUỘN BĂNG LỖI", fill=(185, 28, 28, 255), font=_font(56), anchor="mm")
    cd.text((430, 198), "PHÁT LẶP LÚC 01:00 SÁNG", fill=(30, 41, 59, 255), font=_font(36), anchor="mm")

    for i in range(frames):
        t = i / float(fps)
        fr = base.copy()
        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        pulse = 44 + int(round(18 * math.sin(t * math.pi * 2.4)))
        ImageDraw.Draw(glow).polygon([(310, 920), (770, 920), (960, 1280), (120, 1280)], fill=(254, 240, 138, pulse))
        fr = Image.alpha_composite(fr, glow)
        d = ImageDraw.Draw(fr)

        # Continuously spinning golden film reels
        _draw_spinning_reel(d, 395, 585, 138, t * 2.0)
        _draw_spinning_reel(d, 685, 595, 124, -t * 2.2)

        # Projector body
        d.rounded_rectangle((310, 700, 770, 965), radius=34, fill=(71, 85, 105, 255), outline=INK, width=8)
        d.ellipse((460, 755, 620, 915), fill=(254, 240, 138, 255), outline=INK, width=8)
        lens_r = 44 + int(round(5 * math.sin(t * math.pi * 3.0)))
        d.ellipse((540 - lens_r, 835 - lens_r, 540 + lens_r, 835 + lens_r), fill=(255, 255, 255, 255), outline=INK, width=4)

        # Card slides up & pops in first 0.28s
        p = _ease_out_back(t / 0.28, s=1.15) if t < 0.28 else 1.0
        y_off = int(round((1.0 - _ease_out_cubic(t / 0.28)) * 60)) if t < 0.28 else 0
        _paste_scaled_card(fr, card, 540, 1175, p, y_off)
        yield fr


def _render_memory_priority_frames(frames: int, fps: int, w: int, h: int):
    base = _draw_cinema_stage_base(w, h)
    bd = ImageDraw.Draw(base)
    bd.rounded_rectangle((145, 240, 935, 350), radius=55, fill=(56, 189, 248, 255), outline=INK, width=7)
    bd.text((540, 295), "CÁCH NÃO LƯU KÝ ỨC", fill=(15, 23, 42, 255), font=_font(50), anchor="mm")

    top_card = Image.new("RGBA", (860, 345), (0, 0, 0, 0))
    td = ImageDraw.Draw(top_card)
    td.rounded_rectangle((10, 10, 850, 335), radius=38, fill=(226, 232, 240, 255), outline=INK, width=8)
    td.ellipse((65, 95, 220, 250), fill=(148, 163, 184, 255), outline=INK, width=7)
    td.text((142, 172), "OK", fill=(255, 255, 255, 255), font=_font(50), anchor="mm")
    td.text((515, 125), "CHUYỆN BÌNH THƯỜNG", fill=(51, 65, 85, 255), font=_font(44), anchor="mm")
    td.rounded_rectangle((300, 183, 730, 263), radius=24, fill=(148, 163, 184, 255), outline=INK, width=5)
    td.text((515, 223), "XÓA NHANH KHỎI ĐẦU", fill=(255, 255, 255, 255), font=_font(32), anchor="mm")

    arrow = Image.new("RGBA", (180, 120), (0, 0, 0, 0))
    ImageDraw.Draw(arrow).polygon(
        [(55, 10), (125, 10), (125, 55), (165, 55), (90, 110), (15, 55), (55, 55)],
        fill=(250, 204, 21, 255), outline=INK,
    )

    bot_card = Image.new("RGBA", (860, 375), (0, 0, 0, 0))
    rd = ImageDraw.Draw(bot_card)
    rd.rounded_rectangle((10, 10, 850, 365), radius=38, fill=(254, 243, 199, 255), outline=(220, 38, 38, 255), width=10)
    rd.ellipse((65, 110, 220, 265), fill=(220, 38, 38, 255), outline=INK, width=7)
    rd.text((142, 187), "!", fill=(255, 255, 255, 255), font=_font(92), anchor="mm")
    rd.text((515, 133), "LỖI QUÊ ĐỘ XÃ HỘI", fill=(185, 28, 28, 255), font=_font(46), anchor="mm")
    rd.rounded_rectangle((290, 195, 740, 280), radius=24, fill=(220, 38, 38, 255), outline=INK, width=6)
    rd.text((515, 237), "GHIM ƯU TIÊN SỐ 1", fill=(255, 255, 255, 255), font=_font(34), anchor="mm")

    total_s = max(1.0, frames / float(fps))
    t_arrow = min(0.75, total_s * 0.25)
    t_bot = min(1.25, total_s * 0.40)

    for i in range(frames):
        t = i / float(fps)
        fr = base.copy()
        # Top card pops in immediately
        p1 = _ease_out_back(t / 0.25, s=1.2) if t < 0.25 else 1.0
        _paste_scaled_card(fr, top_card, 540, 617, p1, int((1.0 - _ease_out_cubic(t / 0.25)) * 45))

        # Arrow pops in at t_arrow and gently bounces
        if t >= t_arrow:
            dt = t - t_arrow
            pa = _ease_out_back(dt / 0.22, s=1.6) if dt < 0.22 else 1.0
            bob = int(round(math.sin(dt * math.pi * 3.0) * 8))
            _paste_scaled_card(fr, arrow, 540, 862, pa, bob)

        # Bottom priority card pops in at t_bot with slight punch pulse
        if t >= t_bot:
            dt = t - t_bot
            pb = _ease_out_back(dt / 0.26, s=1.35) if dt < 0.26 else (1.0 + 0.015 * math.sin(dt * math.pi * 2.5))
            _paste_scaled_card(fr, bot_card, 540, 1122, pb, int((1.0 - _ease_out_cubic(dt / 0.26)) * 55))
        yield fr


def _render_spotlight_split_frames(frames: int, fps: int, w: int, h: int):
    base = _draw_cinema_stage_base(w, h)
    bd = ImageDraw.Draw(base)
    bd.rounded_rectangle((155, 240, 925, 350), radius=55, fill=(250, 204, 21, 255), outline=INK, width=7)
    bd.text((540, 295), "HIỆU ỨNG ĐÈN RỌI", fill=(15, 23, 42, 255), font=_font(52), anchor="mm")

    left_card = Image.new("RGBA", (450, 800), (0, 0, 0, 0))
    ld = ImageDraw.Draw(left_card)
    ld.rounded_rectangle((10, 10, 440, 790), radius=36, fill=(30, 41, 59, 255), outline=(250, 204, 21, 255), width=8)
    ld.text((225, 680), "BẠN NGHĨ:", fill=(250, 204, 21, 255), font=_font(38), anchor="mm")
    ld.text((225, 735), "AI CŨNG SOI!", fill=(255, 255, 255, 255), font=_font(34), anchor="mm")

    right_card = Image.new("RGBA", (450, 800), (0, 0, 0, 0))
    rd = ImageDraw.Draw(right_card)
    rd.rounded_rectangle((10, 10, 440, 790), radius=36, fill=(224, 242, 254, 255), outline=(2, 132, 199, 255), width=8)
    for row_y in (155, 330):
        for cx in (95, 225, 355):
            rd.ellipse((cx - 34, row_y - 34, cx + 34, row_y + 34), fill=(255, 255, 255, 255), outline=INK, width=5)
            rd.rounded_rectangle((cx - 16, row_y + 38, cx + 16, row_y + 82), radius=8, fill=(56, 189, 248, 255), outline=INK, width=4)
    rd.ellipse((170, 495, 280, 605), fill=(34, 197, 94, 255), outline=INK, width=6)
    rd.line((199, 552, 219, 574, 253, 528), fill=(255, 255, 255, 255), width=10, joint="curve")
    rd.text((225, 680), "THỰC TẾ:", fill=(2, 132, 199, 255), font=_font(38), anchor="mm")
    rd.text((225, 735), "AI CŨNG BẬN!", fill=(15, 23, 42, 255), font=_font(34), anchor="mm")

    total_s = max(1.0, frames / float(fps))
    t_right = min(1.35, total_s * 0.42)

    for i in range(frames):
        t = i / float(fps)
        fr = base.copy()

        # Left spotlight card pops in immediately with pulsing golden beam
        pl = _ease_out_back(t / 0.25, s=1.2) if t < 0.25 else 1.0
        lc = left_card.copy()
        beam = Image.new("RGBA", lc.size, (0, 0, 0, 0))
        alpha_beam = 105 + int(round(35 * math.sin(t * math.pi * 2.8)))
        ImageDraw.Draw(beam).polygon([(225, 80), (50, 620), (400, 620)], fill=(254, 240, 138, alpha_beam))
        lc = Image.alpha_composite(lc, beam)
        lcd = ImageDraw.Draw(lc)
        lcd.ellipse((175, 45, 275, 115), fill=(250, 204, 21, 255), outline=INK, width=6)
        lcd.ellipse((165, 395, 285, 515), fill=(255, 255, 255, 255), outline=INK, width=7)
        lcd.ellipse((189, 435, 217, 463), outline=INK, width=4)
        lcd.ellipse((233, 435, 261, 463), outline=INK, width=4)
        _paste_scaled_card(fr, lc, 300, 860, pl, int((1.0 - _ease_out_cubic(t / 0.25)) * 50))

        # Right reality card pops in synced to second half of narration
        if t >= t_right:
            dt = t - t_right
            pr = _ease_out_back(dt / 0.26, s=1.3) if dt < 0.26 else 1.0
            _paste_scaled_card(fr, right_card, 780, 860, pr, int((1.0 - _ease_out_cubic(dt / 0.26)) * 55))
        yield fr


INFOGRAPHIC_ANIMS = (
    "spinning_reel",
    "memory_priority_cards",
    "spotlight_split",
    "key_template_mismatch",
    "eye_filter_mask",
    "key_hack_steps",
)


def _draw_key_icon(d: ImageDraw.ImageDraw, cx: int, cy: int, scale: float = 1.0, fill=(250, 204, 21, 255)) -> None:
    r = int(round(46 * scale))
    d.ellipse((cx - r - int(55 * scale), cy - r, cx + r - int(55 * scale), cy + r), fill=fill, outline=INK, width=max(4, int(7 * scale)))
    ir = int(round(18 * scale))
    d.ellipse((cx - ir - int(55 * scale), cy - ir, cx + ir - int(55 * scale), cy + ir), fill=(30, 41, 59, 255), outline=INK, width=max(3, int(4 * scale)))
    bx0, by0 = cx - int(12 * scale), cy - int(16 * scale)
    bx1, by1 = cx + int(102 * scale), cy + int(16 * scale)
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=int(8 * scale), fill=fill, outline=INK, width=max(4, int(6 * scale)))
    # Key teeth
    for tx, th in ((52, 40), (80, 32)):
        d.rectangle((cx + int(tx * scale), cy + int(12 * scale), cx + int((tx + 18) * scale), cy + int((12 + th) * scale)), fill=fill, outline=INK, width=max(3, int(5 * scale)))


def _draw_paper_stage_base(w: int, h: int) -> Image.Image:
    img = Image.new("RGBA", (w, h), (15, 23, 42, 255))
    d = ImageDraw.Draw(img)
    for i in range(48):
        t = i / 47
        d.rectangle((0, int(h * i / 48), w, int(h * (i + 1) / 48) + 1), fill=(int(15 + 16 * t), int(23 + 22 * t), int(42 + 28 * t), 255))
    for y in range(60, int(h * 0.72), 90):
        for x in range(60, w, 90):
            d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(148, 163, 184, 34))
    fy = int(h * 0.71)
    d.rectangle((0, fy, w, h), fill=(24, 32, 52, 255))
    d.rectangle((0, fy - 12, w, fy + 4), fill=(56, 189, 248, 255), outline=INK, width=4)
    return img


def _render_key_template_mismatch_frames(frames: int, fps: int, w: int, h: int):
    base = _draw_paper_stage_base(w, h)
    bd = ImageDraw.Draw(base)
    bd.rounded_rectangle((145, 220, 935, 330), radius=55, fill=(56, 189, 248, 255), outline=INK, width=7)
    bd.text((540, 275), "MÙ VÔ Ý: LỆCH ẢNH MẪU", fill=(15, 23, 42, 255), font=_font(46), anchor="mm")

    top_card = Image.new("RGBA", (860, 380), (0, 0, 0, 0))
    td = ImageDraw.Draw(top_card)
    td.rounded_rectangle((10, 10, 850, 370), radius=36, fill=(220, 252, 231, 255), outline=(22, 163, 74, 255), width=9)
    td.rounded_rectangle((48, 38, 495, 102), radius=24, fill=(22, 163, 74, 255))
    td.text((271, 70), "ẢNH MẪU TRONG NÃO", fill=(255, 255, 255, 255), font=_font(32), anchor="mm")
    # Neat shelf with key clearly visible
    td.rounded_rectangle((130, 265, 730, 295), radius=10, fill=(146, 98, 60, 255), outline=INK, width=5)
    _draw_key_icon(td, 430, 195, scale=1.15)
    td.text((430, 330), "KỆ GỌN GÀNG, LỘ RÕ", fill=(20, 83, 45, 255), font=_font(32), anchor="mm")

    bot_card = Image.new("RGBA", (860, 395), (0, 0, 0, 0))
    rd = ImageDraw.Draw(bot_card)
    rd.rounded_rectangle((10, 10, 850, 385), radius=36, fill=(254, 226, 226, 255), outline=(220, 38, 38, 255), width=9)
    rd.rounded_rectangle((48, 38, 495, 102), radius=24, fill=(220, 38, 38, 255))
    rd.text((271, 70), "THỰC TẾ TRÊN BÀN", fill=(255, 255, 255, 255), font=_font(32), anchor="mm")
    # Book overlapping half of the key!
    _draw_key_icon(rd, 505, 215, scale=1.10)
    rd.rounded_rectangle((155, 130, 480, 295), radius=18, fill=(59, 130, 246, 255), outline=INK, width=7)
    rd.rounded_rectangle((176, 152, 460, 272), radius=10, fill=(96, 165, 250, 255))
    rd.text((318, 212), "SÁCH", fill=(255, 255, 255, 255), font=_font(44), anchor="mm")
    rd.text((430, 342), "LỆCH CHỖ: NÃO BỎ QUA!", fill=(153, 27, 27, 255), font=_font(32), anchor="mm")

    total_s = max(1.0, frames / float(fps))
    t_bot = min(1.05, total_s * 0.36)
    for i in range(frames):
        t = i / float(fps)
        fr = base.copy()
        p1 = _ease_out_back(t / 0.25, s=1.2) if t < 0.25 else 1.0
        _paste_scaled_card(fr, top_card, 540, 585, p1, int((1.0 - _ease_out_cubic(t / 0.25)) * 45))
        if t >= t_bot:
            dt = t - t_bot
            pb = _ease_out_back(dt / 0.25, s=1.35) if dt < 0.25 else (1.0 + 0.015 * math.sin(dt * math.pi * 2.5))
            _paste_scaled_card(fr, bot_card, 540, 1085, pb, int((1.0 - _ease_out_cubic(dt / 0.25)) * 55))
        yield fr


def _render_eye_filter_mask_frames(frames: int, fps: int, w: int, h: int):
    base = _draw_paper_stage_base(w, h)
    bd = ImageDraw.Draw(base)
    bd.rounded_rectangle((155, 220, 925, 330), radius=55, fill=(250, 204, 21, 255), outline=INK, width=7)
    bd.text((540, 275), "CƠ CHẾ BỘ LỌC NÃO", fill=(15, 23, 42, 255), font=_font(48), anchor="mm")

    # Eye + desk key static base elements
    bd.ellipse((110, 560, 320, 720), fill=(255, 255, 255, 255), outline=INK, width=9)
    bd.ellipse((205, 595, 295, 685), fill=(15, 23, 42, 255))
    bd.ellipse((238, 610, 264, 636), fill=(255, 255, 255, 255))
    bd.text((215, 765), "MẮT QUÉT", fill=(226, 232, 240, 255), font=_font(32), anchor="mm")
    # Desk + golden key on right
    bd.rounded_rectangle((650, 735, 995, 785), radius=14, fill=(146, 98, 60, 255), outline=INK, width=6)
    _draw_key_icon(bd, 825, 650, scale=1.15)
    bd.text((825, 835), "CHÌA KHÓA THẬT", fill=(250, 204, 21, 255), font=_font(30), anchor="mm")

    filter_card = Image.new("RGBA", (320, 460), (0, 0, 0, 0))
    fd = ImageDraw.Draw(filter_card)
    fd.rounded_rectangle((10, 10, 310, 450), radius=30, fill=(15, 23, 42, 246), outline=(239, 68, 68, 255), width=10)
    fd.ellipse((100, 115, 220, 235), fill=(239, 68, 68, 255), outline=INK, width=6)
    fd.line((132, 147, 188, 203), fill=(255, 255, 255, 255), width=14)
    fd.line((188, 147, 132, 203), fill=(255, 255, 255, 255), width=14)
    fd.text((160, 295), "BỘ LỌC", fill=(255, 255, 255, 255), font=_font(40), anchor="mm")
    fd.text((160, 355), "XÓA SẠCH!", fill=(248, 113, 113, 255), font=_font(38), anchor="mm")

    for i in range(frames):
        t = i / float(fps)
        fr = base.copy()
        # Pulsing sight cone from eye toward key
        cone = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        alpha_c = 70 + int(round(28 * math.sin(t * math.pi * 3.0)))
        ImageDraw.Draw(cone).polygon([(315, 640), (740, 520), (740, 760)], fill=(254, 240, 138, alpha_c))
        fr = Image.alpha_composite(fr, cone)

        # Black paper filter physically slides RIGHT across the key starting at 0.55s!
        slide_u = _ease_out_cubic((t - 0.45) / 0.55)
        cx_filter = int(round(505 + slide_u * 320))
        bob_y = int(round(math.sin(t * math.pi * 2.5) * 8))
        _paste_scaled_card(fr, filter_card, cx_filter, 650 + bob_y, 1.0)

        # Status banner near bottom of diagram (above subtitle safe zone)
        sd = ImageDraw.Draw(fr)
        sd.rounded_rectangle((170, 1020, 910, 1125), radius=34, fill=(30, 41, 59, 255), outline=(239, 68, 68, 255) if slide_u > 0.6 else (250, 204, 21, 255), width=7)
        msg = "KẾT QUẢ: MẮT THẤY NHƯNG NÃO XÓA!" if slide_u > 0.5 else "ĐANG QUÉT BẰNG ẢNH MẪU CŨ..."
        sd.text((540, 1072), msg, fill=(255, 255, 255, 255), font=_font(33), anchor="mm")
        yield fr


def _render_key_hack_steps_frames(frames: int, fps: int, w: int, h: int):
    base = _draw_paper_stage_base(w, h)
    bd = ImageDraw.Draw(base)
    bd.rounded_rectangle((150, 220, 930, 330), radius=55, fill=(34, 197, 94, 255), outline=INK, width=7)
    bd.text((540, 275), "MẸO PHÁ BÙA 2 BƯỚC", fill=(255, 255, 255, 255), font=_font(48), anchor="mm")

    step1 = Image.new("RGBA", (880, 340), (0, 0, 0, 0))
    s1 = ImageDraw.Draw(step1)
    s1.rounded_rectangle((10, 10, 870, 330), radius=40, fill=(254, 243, 199, 255), outline=(249, 115, 22, 255), width=10)
    s1.ellipse((55, 95, 205, 245), fill=(249, 115, 22, 255), outline=INK, width=7)
    s1.text((130, 170), "1", fill=(255, 255, 255, 255), font=_font(76), anchor="mm")
    s1.text((535, 128), "ĐỌC TO TÊN MÓN ĐỒ", fill=(154, 52, 18, 255), font=_font(42), anchor="mm")
    s1.rounded_rectangle((280, 185, 790, 265), radius=24, fill=(249, 115, 22, 255), outline=INK, width=5)
    s1.text((535, 225), "\"CHÌA KHÓA, CHÌA KHÓA!\"", fill=(255, 255, 255, 255), font=_font(33), anchor="mm")

    step2 = Image.new("RGBA", (880, 340), (0, 0, 0, 0))
    s2 = ImageDraw.Draw(step2)
    s2.rounded_rectangle((10, 10, 870, 330), radius=40, fill=(224, 242, 254, 255), outline=(2, 132, 199, 255), width=10)
    s2.ellipse((55, 95, 205, 245), fill=(2, 132, 199, 255), outline=INK, width=7)
    s2.text((130, 170), "2", fill=(255, 255, 255, 255), font=_font(76), anchor="mm")
    s2.text((535, 128), "QUÉT NGƯỢC HƯỚNG MẮT", fill=(7, 89, 133, 255), font=_font(42), anchor="mm")
    s2.rounded_rectangle((280, 185, 790, 265), radius=24, fill=(2, 132, 199, 255), outline=INK, width=5)
    s2.text((535, 225), "PHẢI  <——  TRÁI", fill=(255, 255, 255, 255), font=_font(36), anchor="mm")

    total_s = max(1.0, frames / float(fps))
    t_s2 = min(1.25, total_s * 0.42)
    for i in range(frames):
        t = i / float(fps)
        fr = base.copy()
        p1 = _ease_out_back(t / 0.25, s=1.2) if t < 0.25 else 1.0
        _paste_scaled_card(fr, step1, 540, 585, p1, int((1.0 - _ease_out_cubic(t / 0.25)) * 45))
        if t >= t_s2:
            dt = t - t_s2
            p2 = _ease_out_back(dt / 0.25, s=1.35) if dt < 0.25 else 1.0
            _paste_scaled_card(fr, step2, 540, 1020, p2, int((1.0 - _ease_out_cubic(dt / 0.25)) * 55))
            # Sweeping golden dot moving right-to-left under Step 2!
            sweep_u = (dt * 0.9) % 1.0
            sx = int(round(810 - sweep_u * 480))
            sd = ImageDraw.Draw(fr)
            sd.ellipse((sx - 18, 1215, sx + 18, 1251), fill=(250, 204, 21, 255), outline=INK, width=4)
            sd.line((320, 1233, 820, 1233), fill=(56, 189, 248, 180), width=6)
        yield fr


def render_animated_infographic_clip(
    ffmpeg_bin: str,
    anim_type: str,
    out_mp4: Path,
    frames: int,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
) -> bool:
    """Pipe 30fps animated 2D infographic frames into FFmpeg. Returns False if anim_type unknown."""
    key = str(anim_type or "").strip().lower()
    if key == "spinning_reel":
        gen = _render_spinning_reel_frames(frames, fps, width, height)
    elif key == "memory_priority_cards":
        gen = _render_memory_priority_frames(frames, fps, width, height)
    elif key == "spotlight_split":
        gen = _render_spotlight_split_frames(frames, fps, width, height)
    elif key == "key_template_mismatch":
        gen = _render_key_template_mismatch_frames(frames, fps, width, height)
    elif key == "eye_filter_mask":
        gen = _render_eye_filter_mask_frames(frames, fps, width, height)
    elif key == "key_hack_steps":
        gen = _render_key_hack_steps_frames(frames, fps, width, height)
    else:
        return False

    cmd = [
        ffmpeg_bin, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-frames:v", str(frames), "-an", str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        assert proc.stdin is not None
        for fr in gen:
            proc.stdin.write(fr.convert("RGB").tobytes())
    finally:
        if proc.stdin is not None:
            proc.stdin.close()
    stderr = proc.stderr.read() if proc.stderr else b""
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"Infographic render failed ({anim_type}): {stderr.decode('utf-8', errors='replace')[-600:]}")
    return True


def render_macro_spotlight_clip(
    ffmpeg_bin: str,
    bg_path: Path,
    out_mp4: Path,
    frames: int,
    focal_xy_ratio: tuple[float, float] = (0.50, 0.44),
    counter_badge: Any = None,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    pin_frame: int | None = None,
) -> Path:
    """Render macro_object_only cutaway with soft spotlight dimming + pulsing focus ring ($0 Pillow + FFmpeg)."""
    from PIL import ImageFilter
    from camera_motion import nvenc_available
    from stickman_animator import draw_counter_badge_pill
    from stickman_compositor import fit_cover_rgba

    bg_src = fit_cover_rgba(Image.open(bg_path), int(round(width * 1.12)), int(round(height * 1.12)))
    sw, sh = bg_src.size
    fx = int(round(width * max(0.18, min(0.82, float(focal_xy_ratio[0])))))
    fy = int(round(height * max(0.18, min(0.76, float(focal_xy_ratio[1])))))
    base_rad = int(round(min(width, height) * 0.24))

    # Soft dark-navy dimming mask keeping overall brightness high (safe from QA black-frame checks)
    dim_mask = Image.new("RGBA", (width, height), (15, 23, 42, 105))
    clear_alpha = Image.new("L", (width, height), 105)
    ImageDraw.Draw(clear_alpha).ellipse((fx - base_rad, fy - base_rad, fx + base_rad, fy + base_rad), fill=0)
    clear_alpha = clear_alpha.filter(ImageFilter.GaussianBlur(radius=38))
    dim_mask.putalpha(clear_alpha)

    use_nvenc = nvenc_available(ffmpeg_bin)
    codec_args = (
        ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "18"]
        if use_nvenc
        else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18"]
    )
    cmd = [
        ffmpeg_bin, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0",
        *codec_args, "-pix_fmt", "yuv420p", "-frames:v", str(frames), "-an", str(out_mp4),
    ]

    def _run_pipe(force_cpu: bool = False) -> tuple[int, bytes]:
        run_cmd = cmd
        if force_cpu and use_nvenc:
            run_cmd = [
                ffmpeg_bin, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-pix_fmt", "yuv420p", "-frames:v", str(frames), "-an", str(out_mp4),
            ]
        proc = subprocess.Popen(run_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        denom = max(1, frames - 1)
        try:
            assert proc.stdin is not None
            for i in range(frames):
                u = i / float(denom)
                t_sec = i / float(fps)
                ease = u * u * (3.0 - 2.0 * u)
                zoom = 1.0 + 0.09 * ease
                vw = min(float(sw), (sw / 1.08) / zoom)
                vh = vw * (height / float(width))
                if vh > sh:
                    vh = float(sh)
                    vw = vh * (width / float(height))
                x0 = max(0.0, min(sw - vw, (sw - vw) * 0.5))
                y0 = max(0.0, min(sh - vh, (sh - vh) * 0.5))
                frame = bg_src.transform(
                    (width, height),
                    Image.Transform.AFFINE,
                    (vw / width, 0.0, x0, 0.0, vh / height, y0),
                    Image.Resampling.BILINEAR,
                )
                frame.alpha_composite(dim_mask)

                ring = Image.new("RGBA", (width, height), (0, 0, 0, 0))
                rd = ImageDraw.Draw(ring)
                pulse = 1.0 + 0.07 * math.sin(2.0 * math.pi * t_sec * 1.6)
                rr = int(round(base_rad * 0.86 * pulse))
                outer_rr = rr + 14
                rd.ellipse((fx - outer_rr, fy - outer_rr, fx + outer_rr, fy + outer_rr), outline=(249, 115, 22, 165), width=5)
                rd.ellipse((fx - rr, fy - rr, fx + rr, fy + rr), outline=(250, 204, 21, 230), width=7)
                tick = 26
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    p0 = (fx + dx * (rr + 8), fy + dy * (rr + 8))
                    p1 = (fx + dx * (rr + 8 + tick), fy + dy * (rr + 8 + tick))
                    rd.line((p0, p1), fill=(250, 204, 21, 235), width=6)
                frame.alpha_composite(ring)
                if pin_frame is not None and i >= pin_frame - round(.32 * fps):
                    # The pin lands at the spoken cue and stays attached to the focus point.
                    u = _clamp01(1 + (i - pin_frame) / max(1, .32 * fps))
                    radius = round(width * .058)
                    tip = fy - round(.27 * height * (1-u)**2)
                    pin = ImageDraw.Draw(frame)
                    pin.line((fx, tip - radius, fx, tip), fill="#30343a", width=max(2, radius//7))
                    cy = tip - 2 * radius
                    pin.ellipse((fx-radius, cy-radius, fx+radius, cy+radius), fill="#e33530",
                                outline="#77211b", width=max(2, radius//12))
                    pin.ellipse((fx-radius*.54, cy-radius*.55, fx-radius*.18, cy-radius*.20), fill="#fff5de")

                if counter_badge:
                    prog = 1.0 - (1.0 - _clamp01(i / max(1.0, fps * 1.05))) ** 3
                    frame = draw_counter_badge_pill(frame, counter_badge, progress=prog, width=width, height=height)

                try:
                    proc.stdin.write(frame.convert("RGB").tobytes())
                except BrokenPipeError:
                    break
        except BaseException:
            proc.kill()
            raise
        finally:
            if proc.stdin is not None:
                try:
                    proc.stdin.close()
                except OSError:
                    pass
            stderr = proc.stderr.read() if proc.stderr else b""
            if proc.stderr is not None:
                proc.stderr.close()
            rc = proc.wait()
        return rc, stderr

    rc, stderr = _run_pipe(force_cpu=False)
    if rc != 0 and use_nvenc:
        rc, stderr = _run_pipe(force_cpu=True)
    if rc != 0:
        raise RuntimeError(f"Macro spotlight render failed: {stderr.decode('utf-8', errors='replace')[-600:]}")
    return out_mp4
