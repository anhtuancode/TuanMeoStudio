"""30fps step-by-step animated 2D infographic / mockup cards ($0 local, Pillow + FFmpeg pipe).

Every card enforces:
1. Full-bleed 1080x1920 layered gradient + depth-of-field location backdrop (never plain navy).
2. Soft Gaussian drop shadow beneath every phone, clock, math card, calendar, and bill.
3. Foreground bounding boxes strictly inside GRAPHIC_SAFE_BOX (x: 8%..92%, y: 12%..66%),
   guaranteeing 0px overlap with SUBTITLE_SAFE_ZONE (y: 71%..77%).
4. Compact labels/numbers only — ZERO verbatim narration duplication.
5. Continuous motion + step-by-step ease-out pop-in (0.20–0.25s) so NO frame stays static > 1.2s.
6. Frame 0.0 dynamic hook punch-in (6–8% over first 0.4s) + animated visual cue.
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from locations_2d import render_location_bg
from stickman_layout import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    fit_box_in_graphic_safe_zone,
    graphic_safe_box,
)

ROOT = Path(__file__).resolve().parent.parent
FONT_PATH = ROOT / "assets" / "fonts" / "BeVietnamPro-ExtraBold.ttf"

INK = (15, 23, 42, 255)
PAPER = (255, 250, 240, 255)
TEAL = (13, 148, 136, 255)
CYAN = (34, 211, 238, 255)
GOLD = (250, 204, 21, 255)
RED = (220, 38, 38, 255)
EMERALD = (16, 185, 129, 255)
SLATE = (30, 41, 59, 255)


def _font(size: int) -> ImageFont.FreeTypeFont:
    for candidate in (FONT_PATH, Path("arialbd.ttf"), Path("DejaVuSans-Bold.ttf")):
        try:
            if isinstance(candidate, Path) and candidate.is_file():
                return ImageFont.truetype(str(candidate), max(14, int(size)))
            if not candidate.is_absolute():
                return ImageFont.truetype(str(candidate), max(14, int(size)))
        except OSError:
            continue
    return ImageFont.load_default()


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def _ease_out_cubic(t: float) -> float:
    u = _clamp01(t)
    return 1.0 - (1.0 - u) ** 3


def _ease_out_back(t: float, s: float = 1.4) -> float:
    u = _clamp01(t) - 1.0
    return 1.0 + u * u * ((s + 1.0) * u + s)


def _fit_text(draw: ImageDraw.ImageDraw, text: str, max_w: float, start_size: int) -> ImageFont.FreeTypeFont:
    sz = int(start_size)
    while sz > 18:
        fnt = _font(sz)
        if draw.textlength(text, font=fnt) <= max_w:
            return fnt
        sz -= 2
    return _font(18)


def _shadow_card(canvas: Image.Image, box: tuple[int, int, int, int], radius: int = 34, offset_y: int = 18) -> None:
    x0, y0, x1, y1 = box
    ov = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(ov).rounded_rectangle((x0 + 6, y0 + offset_y, x1 + 6, y1 + offset_y), radius=radius, fill=(2, 6, 23, 145))
    ov = ov.filter(ImageFilter.GaussianBlur(radius=16))
    canvas.alpha_composite(ov)


def _draw_clock(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, minute: float) -> None:
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=PAPER, outline=INK, width=max(6, int(r * 0.05)))
    for i in range(12):
        a = math.tau * i / 12.0
        dx, dy = math.sin(a), -math.cos(a)
        lw = max(4, int(r * 0.032)) if i % 3 == 0 else max(2, int(r * 0.018))
        draw.line((cx + dx * r * 0.74, cy + dy * r * 0.74, cx + dx * r * 0.89, cy + dy * r * 0.89), fill=INK, width=lw)
    # Hour hand
    ha = math.tau * (9.0 + minute / 60.0) / 12.0
    draw.line((cx, cy, cx + r * 0.44 * math.sin(ha), cy - r * 0.44 * math.cos(ha)), fill=INK, width=max(8, int(r * 0.058)))
    # Minute hand
    ma = math.tau * (minute / 60.0)
    draw.line((cx, cy, cx + r * 0.70 * math.sin(ma), cy - r * 0.70 * math.cos(ma)), fill=RED, width=max(6, int(r * 0.042)))
    cr = max(8, r * 0.065)
    draw.ellipse((cx - cr, cy - cr, cx + cr, cy + cr), fill=INK)


def _render_backdrop(location: str, w: int, h: int, lighting: str = "night") -> Image.Image:
    base = render_location_bg(location, "wide", lighting, w, h, blur_radius=12.0).convert("RGBA")
    # Darken slightly for crisp adult-cartoon infographic contrast while keeping depth visible
    tint = Image.new("RGBA", (w, h), (8, 18, 34, 96))
    return Image.alpha_composite(base, tint)


def card_content_box(kind: str, width: int = CANVAS_WIDTH, height: int = CANVAS_HEIGHT) -> tuple[int, int, int, int]:
    """Return the guaranteed GRAPHIC_SAFE_BOX bounds for any animated card type."""
    sizes = {
        "hook_clock_burst": (820, 900),
        "chat_mockup": (660, 960),
        "clock_dial": (720, 880),
        "people_grid": (840, 920),
        "math_steps": (820, 840),
        "calendar_alert": (680, 920),
        "freeship_hook_wallet": (840, 900),
        "cart_mockup": (740, 940),
        "bill_compare": (840, 860),
        "delivery_stack": (820, 880),
        "empty_wallet": (780, 840),
        "qr_scan": (720, 920),
        "cafe_promo": (820, 860),
        "price_trap": (840, 840),
        "stat_callout": (820, 820),
        "price_compare_3": (880, 860),
        "badge_callout": (780, 740),
        "strike_reveal": (820, 820),
        "number_counter": (820, 820),
        "calendar_card": (680, 920),
        "waveform_compare": (880, 860),
        "loading_race": (880, 860),
        "thermostat_race": (880, 860),
        "axis_flip_diagram": (880, 860),
        "countdown_challenge": (860, 820),
    }
    sw, sh = sizes.get(kind, (780, 860))
    return fit_box_in_graphic_safe_zone(sw * (width / 1080.0), sh * (height / 1920.0), width, height, center_y_ratio=0.39)


def render_card_frame(
    backdrop: Image.Image,
    card_cfg: dict[str, Any],
    frame_idx: int,
    total_frames: int,
    fps: int = 30,
) -> Image.Image:
    """Render one animated 1080x1920 card frame strictly inside GRAPHIC_SAFE_BOX."""
    w, h = backdrop.size
    t = frame_idx / float(max(1, fps))
    dur = max(0.2, total_frames / float(max(1, fps)))
    u = _clamp01(t / dur)
    kind = str(card_cfg.get("kind") or "math_steps")
    if kind.startswith("az_"):
        from az_graphics import frame
        return frame(backdrop, card_cfg, frame_idx, total_frames, fps)
    box = card_content_box(kind, w, h)
    gx0, gy0, gx1, gy1 = graphic_safe_box(w, h)
    cx = (box[0] + box[2]) * 0.5
    cy = (box[1] + box[3]) * 0.5
    bw = box[2] - box[0]
    bh = box[3] - box[1]
    scale_u = w / 1080.0

    # Subtle dolly-in (3-5%) on backdrop for continuous motion; fast punch-in on hooks
    zoom = (1.0 + 0.08 * _ease_out_cubic(min(1.0, t / 0.40))) if kind in {"hook_clock_burst", "freeship_hook_wallet"} else (1.0 + 0.04 * u)
    zw, zh = max(w, round(w * zoom)), max(h, round(h * zoom))
    fr = backdrop.convert("RGBA").resize((zw, zh), Image.Resampling.BILINEAR).crop(((zw - w) // 2, (zh - h) // 2, (zw - w) // 2 + w, (zh - h) // 2 + h))

    # Draw card on dedicated layer clamped strictly to GRAPHIC_SAFE_BOX
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pop = _ease_out_back(min(1.0, t / 0.24))

    if kind == "hook_clock_burst":
        # Dynamic spinning clock + badge popping from frame 0.0 (compact labels only, no sentence echo)
        _shadow_card(fr, box, radius=int(48 * scale_u))
        d.rounded_rectangle(box, radius=int(46 * scale_u), fill=(15, 31, 52, 238), outline=CYAN, width=max(4, int(7 * scale_u)))
        badge_txt = str(card_cfg.get("label_top") or "5 PHÚT?")
        bot_txt = str(card_cfg.get("label_bottom") or "→ 60 PHÚT!")
        r = min(bw * 0.34, bh * 0.27) * (0.94 + 0.06 * pop)
        clock_y = box[1] + bh * 0.47
        _draw_clock(d, cx, clock_y, r, 5.0 + 55.0 * _ease_out_cubic(min(1.0, t / max(0.7, dur * 0.75))))
        f_top = _fit_text(d, badge_txt, bw * 0.86, int(74 * scale_u))
        f_bot = _fit_text(d, bot_txt, bw * 0.88, int(82 * scale_u))
        d.text((cx, box[1] + bh * 0.13), badge_txt, fill=(255, 255, 255, 255), font=f_top, anchor="mm")
        pill_w = bw * 0.80
        pill_y0 = box[1] + bh * 0.79
        d.rounded_rectangle((cx - pill_w / 2, pill_y0, cx + pill_w / 2, pill_y0 + bh * 0.14), radius=int(24 * scale_u), fill=RED, outline=INK, width=max(3, int(5 * scale_u)))
        d.text((cx, pill_y0 + bh * 0.07), bot_txt, fill=GOLD, font=f_bot, anchor="mm")

    elif kind == "chat_mockup":
        # Phone frame strictly inside GRAPHIC_SAFE_BOX with animated typing -> message pop-in
        jitter = math.sin(t * 28.0) * 6.0 * max(0.0, 1.0 - t / 0.35) * scale_u
        px0, py0, px1, py1 = int(box[0] + jitter), box[1], int(box[2] + jitter), box[3]
        _shadow_card(fr, (px0, py0, px1, py1), radius=int(56 * scale_u))
        d.rounded_rectangle((px0, py0, px1, py1), radius=int(54 * scale_u), fill=(10, 22, 38, 255), outline=CYAN, width=max(4, int(7 * scale_u)))
        pad = int(20 * scale_u)
        d.rounded_rectangle((px0 + pad, py0 + pad, px1 - pad, py1 - pad), radius=int(40 * scale_u), fill=PAPER)
        d.rounded_rectangle((cx - 72 * scale_u, py0 + pad + 10 * scale_u, cx + 72 * scale_u, py0 + pad + 32 * scale_u), radius=int(11 * scale_u), fill=INK)
        header = str(card_cfg.get("header") or "TIN NHẮN MỚI")
        d.text((cx + jitter, py0 + bh * 0.17), header, fill=TEAL, font=_fit_text(d, header, bw * 0.78, int(44 * scale_u)), anchor="mm")
        bubble_txt = str(card_cfg.get("message") or "HỌP 5 PHÚT NHÉ")
        b_prog = _ease_out_back(min(1.0, max(0.0, (t - 0.15) / 0.25)))
        if b_prog > 0.05:
            bh_cur = bh * 0.28 * b_prog
            by0 = py0 + bh * 0.30
            d.rounded_rectangle((px0 + pad * 2.2, by0, px1 - pad * 2.2, by0 + bh_cur), radius=int(32 * scale_u), fill=TEAL, outline=INK, width=max(2, int(4 * scale_u)))
            if b_prog > 0.55:
                d.text((cx + jitter, by0 + bh_cur * 0.5), bubble_txt, fill=(255, 255, 255, 255), font=_fit_text(d, bubble_txt, bw * 0.72, int(54 * scale_u)), anchor="mm")
        # Animated typing dots below bubble
        dot_y = py0 + bh * 0.72
        for i in range(3):
            bounce = abs(math.sin(t * 7.5 + i * 0.9)) * 10.0 * scale_u
            dx = cx + jitter + (i - 1) * 44 * scale_u
            dr = 13 * scale_u
            d.ellipse((dx - dr, dot_y - dr - bounce, dx + dr, dot_y + dr - bounce), fill=SLATE)

    elif kind == "clock_dial":
        _shadow_card(fr, box, radius=int(48 * scale_u))
        d.rounded_rectangle(box, radius=int(46 * scale_u), fill=(15, 31, 52, 238), outline=GOLD, width=max(4, int(6 * scale_u)))
        r = min(bw * 0.36, bh * 0.31)
        minute = float(card_cfg.get("minute") or 5.0)
        sweep = minute + (1.5 * math.sin(t * 6.0) if t > 0.25 else (1.0 - _ease_out_cubic(t / 0.25)) * 15.0)
        _draw_clock(d, cx, box[1] + bh * 0.43, r, sweep)
        lbl = str(card_cfg.get("label") or "5 PHÚT")
        d.text((cx, box[1] + bh * 0.85), lbl, fill=GOLD, font=_fit_text(d, lbl, bw * 0.84, int(86 * scale_u)), anchor="mm")

    elif kind == "people_grid":
        _shadow_card(fr, box, radius=int(44 * scale_u))
        d.rounded_rectangle(box, radius=int(42 * scale_u), fill=(15, 31, 52, 236), outline=CYAN, width=max(4, int(6 * scale_u)))
        # Meeting table strictly inside card box
        tx0, ty0, tx1, ty1 = int(cx - bw * 0.14), int(box[1] + bh * 0.14), int(cx + bw * 0.14), int(box[3] - bh * 0.14)
        d.rounded_rectangle((tx0, ty0, tx1, ty1), radius=int(40 * scale_u), fill=(216, 173, 112, 255), outline=INK, width=max(3, int(5 * scale_u)))
        lit_count = int(min(12, math.ceil(12 * _ease_out_cubic(min(1.0, t / max(0.6, dur * 0.72))))))
        for i in range(12):
            side = 0 if i < 6 else 1
            row = i % 6
            sx = cx - bw * 0.30 if side == 0 else cx + bw * 0.30
            sy = box[1] + bh * (0.19 + row * 0.125)
            sr = min(bw * 0.068, bh * 0.048)
            col = TEAL if i < lit_count else (71, 85, 105, 255)
            d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=col, outline=INK, width=max(2, int(4 * scale_u)))
            hr = sr * 0.54
            d.ellipse((sx - hr, sy - hr, sx + hr, sy + hr), fill=PAPER if i < lit_count else (148, 163, 184, 255), outline=INK, width=max(2, int(3 * scale_u)))
        lbl = str(card_cfg.get("label") or f"{lit_count} NGƯỜI")
        d.ellipse((cx - 72 * scale_u, cy - 72 * scale_u, cx + 72 * scale_u, cy + 72 * scale_u), fill=GOLD, outline=INK, width=max(3, int(5 * scale_u)))
        d.text((cx, cy), str(lit_count), fill=INK, font=_font(int(76 * scale_u)), anchor="mm")
        d.text((cx, box[1] + bh * 0.07), "PHÒNG HỌP", fill=CYAN, font=_fit_text(d, "PHÒNG HỌP", bw * 0.6, int(40 * scale_u)), anchor="mm")

    elif kind == "math_steps":
        # Step-by-step pop-in animation (0.22s ease-out per step) synced across scene duration
        steps = card_cfg.get("steps") or [
            ("12 NGƯỜI", (255, 255, 255, 255)),
            ("× 5 PHÚT", CYAN),
            ("= 60 PHÚT", GOLD),
        ]
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(15, 31, 52, 240), outline=CYAN, width=max(4, int(7 * scale_u)))
        step_span = dur / float(max(1, len(steps) + 0.6))
        for si, item in enumerate(steps):
            txt, col = (item[0], item[1]) if isinstance(item, (list, tuple)) else (str(item), GOLD)
            if isinstance(col, list):
                col = tuple(col)
            st_t = t - si * step_span * 0.45
            if st_t < 0:
                continue
            p = _ease_out_back(min(1.0, st_t / 0.22))
            sy = box[1] + bh * (0.22 + si * 0.28)
            fnt = _fit_text(d, str(txt), bw * 0.84, int((84 if si == len(steps) - 1 else 72) * scale_u * (0.75 + 0.25 * p)))
            if si == len(steps) - 1:
                d.line((box[0] + bw * 0.12, sy - bh * 0.14, box[2] - bw * 0.12, sy - bh * 0.14), fill=PAPER, width=max(4, int(6 * scale_u)))
                d.rounded_rectangle((cx - bw * 0.42, sy - bh * 0.09, cx + bw * 0.42, sy + bh * 0.10), radius=int(20 * scale_u), fill=RED, outline=INK, width=max(3, int(5 * scale_u)))
            d.text((cx, sy), str(txt), fill=col, font=fnt, anchor="mm")

    elif kind == "calendar_alert":
        # Shake gently on arrival + popping date highlight
        shake = math.sin(t * 36.0) * 10.0 * max(0.0, 1.0 - t / 0.40) * scale_u
        cx0, cy0, cx1, cy1 = int(box[0] + shake), box[1], int(box[2] + shake), box[3]
        _shadow_card(fr, (cx0, cy0, cx1, cy1), radius=int(48 * scale_u))
        d.rounded_rectangle((cx0, cy0, cx1, cy1), radius=int(46 * scale_u), fill=PAPER)
        hdr_h = bh * 0.22
        d.rounded_rectangle((cx0, cy0, cx1, cy0 + hdr_h), radius=int(46 * scale_u), fill=RED)
        d.rectangle((cx0, cy0 + hdr_h * 0.55, cx1, cy0 + hdr_h), fill=RED)
        d.rounded_rectangle((cx0, cy0, cx1, cy1), radius=int(46 * scale_u), outline=INK, width=max(4, int(7 * scale_u)))
        title = str(card_cfg.get("label") or "LỊCH HỌP MỚI")
        d.text((cx + shake, cy0 + hdr_h * 0.52), title, fill=(255, 255, 255, 255), font=_fit_text(d, title, bw * 0.86, int(56 * scale_u)), anchor="mm")
        # Animated calendar dots grid
        for r in range(3):
            for c in range(5):
                dx = cx0 + bw * (0.16 + c * 0.17)
                dy = cy0 + hdr_h + bh * (0.15 + r * 0.16)
                active = (r == 1 and c == 2)
                rr = (34 if active else 22) * scale_u * (0.85 + 0.15 * math.sin(t * 8.0) if active else 1.0)
                d.ellipse((dx - rr, dy - rr, dx + rr, dy + rr), fill=TEAL if active else (203, 213, 225, 255), outline=INK if active else None, width=max(2, int(4 * scale_u)))
        pill_txt = str(card_cfg.get("badge") or "TING! +1 HỌP")
        d.rounded_rectangle((cx0 + bw * 0.12, cy1 - bh * 0.18, cx1 - bw * 0.12, cy1 - bh * 0.05), radius=int(20 * scale_u), fill=GOLD, outline=INK, width=max(3, int(4 * scale_u)))
        d.text((cx + shake, cy1 - bh * 0.115), pill_txt, fill=INK, font=_fit_text(d, pill_txt, bw * 0.72, int(48 * scale_u)), anchor="mm")

    elif kind == "freeship_hook_wallet":
        _shadow_card(fr, box, radius=int(48 * scale_u))
        d.rounded_rectangle(box, radius=int(46 * scale_u), fill=(15, 31, 52, 238), outline=GOLD, width=max(4, int(7 * scale_u)))
        top_lbl = str(card_cfg.get("label_top") or "FREESHIP 15K")
        bot_lbl = str(card_cfg.get("label_bottom") or "BAY 100K!")
        d.text((cx, box[1] + bh * 0.14), top_lbl, fill=EMERALD, font=_fit_text(d, top_lbl, bw * 0.84, int(68 * scale_u)), anchor="mm")
        # Wallet base + animated bill pulled upward continuously
        wy = box[1] + bh * 0.54
        ww, wh = bw * 0.44, bh * 0.24
        d.rounded_rectangle((cx - ww / 2, wy, cx + ww / 2, wy + wh), radius=int(24 * scale_u), fill=(120, 53, 15, 255), outline=INK, width=max(4, int(6 * scale_u)))
        pull = _ease_out_cubic(min(1.0, (t * 1.1) % 1.3))
        by_off = -bh * (0.04 + 0.17 * pull)
        bw_b, bh_b = bw * 0.34, bh * 0.14
        d.rounded_rectangle((cx - bw_b / 2, wy + by_off, cx + bw_b / 2, wy + by_off + bh_b), radius=int(14 * scale_u), fill=EMERALD, outline=INK, width=max(3, int(5 * scale_u)))
        bill = str(card_cfg.get("bill") or "-100K")
        d.text((cx, wy + by_off + bh_b * 0.5), bill, fill=(255, 255, 255, 255), font=_fit_text(d, bill, bw_b * 0.8, int(56 * scale_u)), anchor="mm")
        d.rounded_rectangle((cx - bw * 0.38, box[1] + bh * 0.81, cx + bw * 0.38, box[1] + bh * 0.94), radius=int(22 * scale_u), fill=RED, outline=INK, width=max(3, int(5 * scale_u)))
        d.text((cx, box[1] + bh * 0.875), bot_lbl, fill=GOLD, font=_fit_text(d, bot_lbl, bw * 0.72, int(64 * scale_u)), anchor="mm")

    elif kind == "cart_mockup":
        _shadow_card(fr, box, radius=int(48 * scale_u))
        d.rounded_rectangle(box, radius=int(46 * scale_u), fill=PAPER, outline=CYAN, width=max(4, int(7 * scale_u)))
        hdr = str(card_cfg.get("header") or "GIỎ HÀNG")
        d.rounded_rectangle((box[0], box[1], box[2], box[1] + bh * 0.16), radius=int(44 * scale_u), fill=TEAL)
        d.rectangle((box[0], box[1] + bh * 0.08, box[2], box[1] + bh * 0.16), fill=TEAL)
        d.text((cx, box[1] + bh * 0.08), hdr, fill=(255, 255, 255, 255), font=_fit_text(d, hdr, bw * 0.8, int(54 * scale_u)), anchor="mm")
        rows = card_cfg.get("rows") or [("MÓN CẦN MUA", "199K"), ("PHÍ SHIP", "+15K"), ("MUA THÊM", "+100K")]
        for i, (k_txt, v_txt) in enumerate(rows):
            rt = t - i * 0.25
            if rt < 0:
                continue
            rp = _ease_out_back(min(1.0, rt / 0.22))
            ry = box[1] + bh * (0.29 + i * 0.20)
            col = RED if i == 2 else SLATE
            d.rounded_rectangle((box[0] + bw * 0.07, ry - bh * 0.065 * rp, box[2] - bw * 0.07, ry + bh * 0.065 * rp), radius=int(18 * scale_u), fill=(226, 232, 240, 255), outline=col, width=max(2, int(4 * scale_u)))
            d.text((box[0] + bw * 0.12, ry), str(k_txt), fill=INK, font=_fit_text(d, str(k_txt), bw * 0.48, int(38 * scale_u)), anchor="lm")
            d.text((box[2] - bw * 0.12, ry), str(v_txt), fill=col, font=_fit_text(d, str(v_txt), bw * 0.30, int(46 * scale_u)), anchor="rm")
        badge = str(card_cfg.get("badge") or "FREESHIP 0Đ!")
        d.rounded_rectangle((cx - bw * 0.36, box[1] + bh * 0.81, cx + bw * 0.36, box[1] + bh * 0.93), radius=int(22 * scale_u), fill=EMERALD, outline=INK, width=max(3, int(5 * scale_u)))
        d.text((cx, box[1] + bh * 0.87), badge, fill=(255, 255, 255, 255), font=_fit_text(d, badge, bw * 0.66, int(52 * scale_u)), anchor="mm")

    elif kind == "bill_compare":
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(15, 31, 52, 240), outline=CYAN, width=max(4, int(7 * scale_u)))
        half_w = bw * 0.42
        gap = bw * 0.04
        left_box = (int(cx - half_w - gap / 2), int(box[1] + bh * 0.16), int(cx - gap / 2), int(box[1] + bh * 0.72))
        right_box = (int(cx + gap / 2), int(box[1] + bh * 0.16), int(cx + half_w + gap / 2), int(box[1] + bh * 0.72))
        d.rounded_rectangle(left_box, radius=int(24 * scale_u), fill=PAPER, outline=EMERALD, width=max(4, int(6 * scale_u)))
        d.text(((left_box[0] + left_box[2]) / 2, left_box[1] + bh * 0.12), "TRẢ SHIP", fill=TEAL, font=_font(int(36 * scale_u)), anchor="mm")
        d.text(((left_box[0] + left_box[2]) / 2, left_box[1] + bh * 0.30), "214K", fill=EMERALD, font=_font(int(72 * scale_u)), anchor="mm")
        if t > 0.22:
            d.rounded_rectangle(right_box, radius=int(24 * scale_u), fill=PAPER, outline=RED, width=max(4, int(6 * scale_u)))
            d.text(((right_box[0] + right_box[2]) / 2, right_box[1] + bh * 0.12), "FREESHIP", fill=RED, font=_font(int(36 * scale_u)), anchor="mm")
            d.text(((right_box[0] + right_box[2]) / 2, right_box[1] + bh * 0.30), "299K", fill=RED, font=_font(int(72 * scale_u)), anchor="mm")
        if t > 0.45:
            d.rounded_rectangle((cx - bw * 0.40, box[1] + bh * 0.79, cx + bw * 0.40, box[1] + bh * 0.93), radius=int(22 * scale_u), fill=RED, outline=INK, width=max(3, int(5 * scale_u)))
            d.text((cx, box[1] + bh * 0.86), "LỖ THÊM 85K", fill=GOLD, font=_fit_text(d, "LỖ THÊM 85K", bw * 0.72, int(62 * scale_u)), anchor="mm")

    elif kind == "delivery_stack":
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(15, 31, 52, 236), outline=CYAN, width=max(4, int(6 * scale_u)))
        d.text((cx, box[1] + bh * 0.12), "GIAO HÀNG!", fill=GOLD, font=_font(int(64 * scale_u)), anchor="mm")
        base_y = box[1] + bh * 0.82
        for bi in range(4):
            bt = t - bi * 0.18
            if bt < 0:
                continue
            drop = (1.0 - _ease_out_back(min(1.0, bt / 0.22))) * 160.0 * scale_u
            bw_c = bw * (0.62 - bi * 0.08)
            bh_c = bh * 0.15
            y1 = base_y - bi * bh_c * 0.96 - drop
            y0 = y1 - bh_c
            d.rounded_rectangle((cx - bw_c / 2, y0, cx + bw_c / 2, y1), radius=int(14 * scale_u), fill=(217, 119, 6, 255), outline=INK, width=max(3, int(5 * scale_u)))
            d.rectangle((cx - bw_c * 0.08, y0, cx + bw_c * 0.08, y1), fill=(253, 230, 138, 255))

    elif kind == "price_compare_3":
        cols = card_cfg.get("items") or [("S", "35K", False), ("M", "45K", True), ("L", "49K", False)]
        _shadow_card(fr, box, radius=int(44 * scale_u))
        d.rounded_rectangle(box, radius=int(42 * scale_u), fill=(15, 31, 52, 240), outline=CYAN, width=max(4, int(7 * scale_u)))
        hdr = str(card_cfg.get("header") or "SO SÁNH 3 LỰA CHỌN")
        d.text((cx, box[1] + bh * 0.13), hdr, fill=CYAN, font=_fit_text(d, hdr, bw * 0.86, int(48 * scale_u)), anchor="mm")
        col_w = bw * 0.27
        gap = bw * 0.04
        start_x = cx - (col_w * 3 + gap * 2) * 0.5
        for ci, item in enumerate(cols[:3]):
            ct = t - ci * 0.16
            if ct < 0:
                continue
            cp = _ease_out_back(min(1.0, ct / 0.22))
            lbl, price, featured = item[0], item[1], bool(item[2]) if len(item) > 2 else (ci == 1)
            x0 = start_x + ci * (col_w + gap)
            x1 = x0 + col_w
            top_f = 0.24 if featured else 0.30
            y0 = box[1] + bh * top_f
            y1 = box[1] + bh * 0.84
            cur_h = (y1 - y0) * cp
            fill_c = (250, 204, 21, 255) if featured else PAPER
            out_c = RED if featured else INK
            d.rounded_rectangle((x0, y1 - cur_h, x1, y1), radius=int(22 * scale_u), fill=fill_c, outline=out_c, width=max(3, int((7 if featured else 5) * scale_u)))
            if cp > 0.5:
                d.text(((x0 + x1) * 0.5, y1 - cur_h * 0.68), str(lbl), fill=INK, font=_fit_text(d, str(lbl), col_w * 0.84, int(56 * scale_u)), anchor="mm")
                d.text(((x0 + x1) * 0.5, y1 - cur_h * 0.32), str(price), fill=RED if featured else TEAL, font=_fit_text(d, str(price), col_w * 0.84, int(52 * scale_u)), anchor="mm")

    elif kind == "badge_callout":
        _shadow_card(fr, box, radius=int(48 * scale_u))
        d.rounded_rectangle(box, radius=int(46 * scale_u), fill=(15, 31, 52, 238), outline=GOLD, width=max(4, int(7 * scale_u)))
        badge = str(card_cfg.get("label") or "ĐIỂM MẤU CHỐT")
        val = str(card_cfg.get("value") or "CHÚ Ý!")
        pill_w = bw * 0.80 * (0.85 + 0.15 * pop)
        d.rounded_rectangle((cx - pill_w / 2, box[1] + bh * 0.18, cx + pill_w / 2, box[1] + bh * 0.48), radius=int(26 * scale_u), fill=RED, outline=INK, width=max(3, int(5 * scale_u)))
        d.text((cx, box[1] + bh * 0.33), val, fill=GOLD, font=_fit_text(d, val, pill_w * 0.86, int(72 * scale_u)), anchor="mm")
        # Clean directional arrow pointing down to callout label
        ay0, ay1 = box[1] + bh * 0.54, box[1] + bh * 0.69
        d.line((cx, ay0, cx, ay1), fill=CYAN, width=max(6, int(10 * scale_u)))
        d.polygon([(cx, ay1 + 18 * scale_u), (cx - 22 * scale_u, ay1 - 4 * scale_u), (cx + 22 * scale_u, ay1 - 4 * scale_u)], fill=CYAN)
        d.text((cx, box[1] + bh * 0.83), badge, fill=(255, 255, 255, 255), font=_fit_text(d, badge, bw * 0.86, int(54 * scale_u)), anchor="mm")

    elif kind == "strike_reveal":
        _shadow_card(fr, box, radius=int(44 * scale_u))
        d.rounded_rectangle(box, radius=int(42 * scale_u), fill=(15, 31, 52, 240), outline=CYAN, width=max(4, int(7 * scale_u)))
        top_txt = str(card_cfg.get("strike_text") or "LỰA CHỌN CŨ")
        rev_txt = str(card_cfg.get("reveal_text") or "LỰA CHỌN THẬT")
        d.rounded_rectangle((box[0] + bw * 0.10, box[1] + bh * 0.18, box[2] - bw * 0.10, box[1] + bh * 0.42), radius=int(20 * scale_u), fill=(226, 232, 240, 255), outline=INK, width=max(3, int(5 * scale_u)))
        d.text((cx, box[1] + bh * 0.30), top_txt, fill=(71, 85, 105, 255), font=_fit_text(d, top_txt, bw * 0.72, int(58 * scale_u)), anchor="mm")
        lp = _ease_out_cubic(min(1.0, t / 0.25))
        d.line((box[0] + bw * 0.12, box[1] + bh * 0.38, box[0] + bw * 0.12 + bw * 0.76 * lp, box[1] + bh * 0.22), fill=RED, width=max(8, int(12 * scale_u)))
        if t > 0.22:
            rp = _ease_out_back(min(1.0, (t - 0.22) / 0.24))
            rh = bh * 0.28 * rp
            ry0 = box[1] + bh * 0.56
            d.rounded_rectangle((box[0] + bw * 0.08, ry0, box[2] - bw * 0.08, ry0 + rh), radius=int(22 * scale_u), fill=EMERALD, outline=INK, width=max(3, int(5 * scale_u)))
            if rp > 0.55:
                d.text((cx, ry0 + rh * 0.5), rev_txt, fill=INK, font=_fit_text(d, rev_txt, bw * 0.76, int(62 * scale_u)), anchor="mm")

    elif kind == "number_counter":
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(15, 31, 52, 240), outline=GOLD, width=max(4, int(7 * scale_u)))
        lbl = str(card_cfg.get("label") or "TỔNG CỘNG")
        target_val = float(card_cfg.get("end_value") if card_cfg.get("end_value") is not None else 60)
        suffix = str(card_cfg.get("suffix") or "")
        cur_val = int(round(target_val * _ease_out_cubic(min(1.0, t / max(0.45, dur * 0.72)))))
        d.text((cx, box[1] + bh * 0.22), lbl, fill=CYAN, font=_fit_text(d, lbl, bw * 0.84, int(54 * scale_u)), anchor="mm")
        d.text((cx, box[1] + bh * 0.56), f"{cur_val:,}{suffix}", fill=GOLD, font=_fit_text(d, f"{int(target_val):,}{suffix}", bw * 0.86, int(124 * scale_u)), anchor="mm")

    elif kind == "calendar_card":
        # Reuse calendar_alert layout cleanly
        return render_card_frame(backdrop, {**card_cfg, "kind": "calendar_alert"}, frame_idx, total_frames, fps=fps)

    elif kind == "qr_scan":
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=PAPER, outline=CYAN, width=max(4, int(7 * scale_u)))
        hdr = str(card_cfg.get("header") or "QUÉT MÃ QR")
        d.text((cx, box[1] + bh * 0.13), hdr, fill=TEAL, font=_fit_text(d, hdr, bw * 0.80, int(52 * scale_u)), anchor="mm")
        qr_sz = min(bw * 0.56, bh * 0.46)
        qx0, qy0 = cx - qr_sz / 2, box[1] + bh * 0.23
        d.rounded_rectangle((qx0, qy0, qx0 + qr_sz, qy0 + qr_sz), radius=int(18 * scale_u), fill=(255, 255, 255, 255), outline=INK, width=max(3, int(5 * scale_u)))
        cell = qr_sz / 7.0
        for rr in range(7):
            for cc in range(7):
                corner = (rr < 2 and cc < 2) or (rr < 2 and cc > 4) or (rr > 4 and cc < 2)
                if corner or ((rr * 5 + cc * 3) % 3 == 0):
                    d.rectangle((qx0 + cc * cell + 3, qy0 + rr * cell + 3, qx0 + (cc + 1) * cell - 3, qy0 + (rr + 1) * cell - 3), fill=INK)
        # Sweeping cyan laser scan line
        scan_y = qy0 + qr_sz * (0.10 + 0.80 * (0.5 + 0.5 * math.sin(t * 5.0)))
        d.line((qx0 - 12 * scale_u, scan_y, qx0 + qr_sz + 12 * scale_u, scan_y), fill=CYAN, width=max(4, int(8 * scale_u)))
        badge = str(card_cfg.get("badge") or "-500K!")
        d.rounded_rectangle((cx - bw * 0.36, box[1] + bh * 0.78, cx + bw * 0.36, box[1] + bh * 0.92), radius=int(22 * scale_u), fill=RED, outline=INK, width=max(3, int(5 * scale_u)))
        d.text((cx, box[1] + bh * 0.85), badge, fill=GOLD, font=_fit_text(d, badge, bw * 0.64, int(62 * scale_u)), anchor="mm")

    elif kind == "cafe_promo":
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(15, 31, 52, 238), outline=GOLD, width=max(4, int(7 * scale_u)))
        top_lbl = str(card_cfg.get("label_top") or "MUA 2 TẶNG 1")
        d.text((cx, box[1] + bh * 0.14), top_lbl, fill=GOLD, font=_fit_text(d, top_lbl, bw * 0.84, int(62 * scale_u)), anchor="mm")
        for ci in range(3):
            ct = t - ci * 0.18
            if ct < 0:
                continue
            cp = _ease_out_back(min(1.0, ct / 0.22))
            cup_x = cx + (ci - 1) * bw * 0.27
            cup_y = box[1] + bh * 0.48
            cw, ch_c = bw * 0.14 * cp, bh * 0.22 * cp
            col = EMERALD if ci == 2 else PAPER
            d.rounded_rectangle((cup_x - cw / 2, cup_y - ch_c / 2, cup_x + cw / 2, cup_y + ch_c / 2), radius=int(16 * scale_u), fill=col, outline=INK, width=max(3, int(5 * scale_u)))
            amount = "0Đ" if ci == 2 else str(card_cfg.get("cup_price") or "45K")
            d.text((cup_x, cup_y), amount, fill=INK, font=_fit_text(d, amount, cw * 0.85, int(36 * scale_u)), anchor="mm")
        badge = str(card_cfg.get("label_bottom") or "THỰC TRẢ 90K")
        d.rounded_rectangle((cx - bw * 0.40, box[1] + bh * 0.78, cx + bw * 0.40, box[1] + bh * 0.92), radius=int(22 * scale_u), fill=TEAL, outline=INK, width=max(3, int(5 * scale_u)))
        d.text((cx, box[1] + bh * 0.85), badge, fill=(255, 255, 255, 255), font=_fit_text(d, badge, bw * 0.72, int(54 * scale_u)), anchor="mm")

    elif kind == "price_trap":
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(15, 31, 52, 240), outline=RED, width=max(4, int(7 * scale_u)))
        old_p = str(card_cfg.get("old_price") or "—")
        new_p = str(card_cfg.get("new_price") or "—")
        top_lbl = str(card_cfg.get("label_top") or "ƯU ĐÃI?")
        d.text((cx, box[1] + bh * 0.14), top_lbl, fill=CYAN, font=_fit_text(d, top_lbl, bw * 0.80, int(58 * scale_u)), anchor="mm")
        d.text((cx, box[1] + bh * 0.36), old_p, fill=(148, 163, 184, 255), font=_fit_text(d, old_p, bw * 0.60, int(76 * scale_u)), anchor="mm")
        if t > 0.12:
            lp = _ease_out_cubic(min(1.0, (t - 0.12) / 0.20))
            d.line((cx - bw * 0.28, box[1] + bh * 0.40, cx - bw * 0.28 + bw * 0.56 * lp, box[1] + bh * 0.32), fill=RED, width=max(6, int(10 * scale_u)))
        if t > 0.28:
            np_scale = _ease_out_back(min(1.0, (t - 0.28) / 0.22))
            d.text((cx, box[1] + bh * 0.60), new_p, fill=GOLD, font=_fit_text(d, new_p, bw * 0.78, int(92 * scale_u * (0.75 + 0.25 * np_scale))), anchor="mm")
        badge = str(card_cfg.get("label_bottom") or "BẪY NEO GIÁ")
        d.rounded_rectangle((cx - bw * 0.38, box[1] + bh * 0.79, cx + bw * 0.38, box[1] + bh * 0.92), radius=int(22 * scale_u), fill=RED, outline=INK, width=max(3, int(5 * scale_u)))
        d.text((cx, box[1] + bh * 0.855), badge, fill=(255, 255, 255, 255), font=_fit_text(d, badge, bw * 0.70, int(52 * scale_u)), anchor="mm")

    elif kind == "stat_callout":
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(15, 31, 52, 238), outline=CYAN, width=max(4, int(7 * scale_u)))
        top_lbl = str(card_cfg.get("label_top") or "SỐ LIỆU THẬT")
        big_val = str(card_cfg.get("value") or "80%")
        bot_lbl = str(card_cfg.get("label_bottom") or "CẦN BIẾT")
        d.text((cx, box[1] + bh * 0.16), top_lbl, fill=CYAN, font=_fit_text(d, top_lbl, bw * 0.82, int(54 * scale_u)), anchor="mm")
        d.text((cx, box[1] + bh * 0.44), big_val, fill=GOLD, font=_fit_text(d, big_val, bw * 0.82, int(112 * scale_u * (0.78 + 0.22 * pop))), anchor="mm")
        bar_x0, bar_x1 = box[0] + bw * 0.12, box[2] - bw * 0.12
        bar_y0, bar_y1 = box[1] + bh * 0.65, box[1] + bh * 0.71
        d.rounded_rectangle((bar_x0, bar_y0, bar_x1, bar_y1), radius=int(16 * scale_u), fill=(51, 65, 85, 255))
        pct = max(0.15, min(1.0, float(card_cfg.get("pct") or 0.78))) * _ease_out_cubic(min(1.0, t / max(0.5, dur * 0.65)))
        d.rounded_rectangle((bar_x0, bar_y0, bar_x0 + (bar_x1 - bar_x0) * pct, bar_y1), radius=int(16 * scale_u), fill=EMERALD)
        d.text((cx, box[1] + bh * 0.84), bot_lbl, fill=(255, 255, 255, 255), font=_fit_text(d, bot_lbl, bw * 0.82, int(50 * scale_u)), anchor="mm")

    elif kind == "compare":
        # Two-column cool high-contrast comparison card with sequential slide/pop-in (ZERO glow rings!)
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(15, 28, 48, 242), outline=CYAN, width=max(4, int(7 * scale_u)))
        hdr = str(card_cfg.get("header") or "SO SÁNH NHANH")
        d.text((cx, box[1] + bh * 0.11), hdr, fill=GOLD, font=_fit_text(d, hdr, bw * 0.86, int(52 * scale_u)), anchor="mm")
        gap = bw * 0.04
        cw = (bw * 0.86 - gap) * 0.5
        cy0, cy1 = box[1] + bh * 0.21, box[1] + bh * 0.80
        l_box = (int(box[0] + bw * 0.07), int(cy0), int(box[0] + bw * 0.07 + cw), int(cy1))
        r_box = (int(l_box[2] + gap), int(cy0), int(l_box[2] + gap + cw), int(cy1))
        l_p = _ease_out_back(min(1.0, max(0.0, t / 0.22)))
        if l_p > 0.05:
            d.rounded_rectangle(l_box, radius=int(26 * scale_u), fill=(241, 245, 249, 255), outline=EMERALD, width=max(4, int(6 * scale_u)))
            lt = str(card_cfg.get("left_title") or "THÂN MÁY")
            lb = str(card_cfg.get("left_badge") or "RẺ BẤT NGỜ")
            lx_c = (l_box[0] + l_box[2]) * 0.5
            d.text((lx_c, cy0 + (cy1 - cy0) * 0.30), lt, fill=INK, font=_fit_text(d, lt, cw * 0.84, int(44 * scale_u)), anchor="mm")
            d.rounded_rectangle((l_box[0] + 18, cy1 - (cy1 - cy0) * 0.28, l_box[2] - 18, cy1 - (cy1 - cy0) * 0.10), radius=int(18 * scale_u), fill=EMERALD, outline=INK, width=max(2, int(4 * scale_u)))
            d.text((lx_c, cy1 - (cy1 - cy0) * 0.19), lb, fill=(255, 255, 255, 255), font=_fit_text(d, lb, cw * 0.78, int(36 * scale_u)), anchor="mm")
        r_p = _ease_out_back(min(1.0, max(0.0, (t - 0.24) / 0.22)))
        if r_p > 0.05:
            d.rounded_rectangle(r_box, radius=int(26 * scale_u), fill=(241, 245, 249, 255), outline=RED, width=max(4, int(6 * scale_u)))
            rt = str(card_cfg.get("right_title") or "RUỘT THAY")
            rb = str(card_cfg.get("right_badge") or "ĐẮT ĐỊNH KỲ")
            rx_c = (r_box[0] + r_box[2]) * 0.5
            d.text((rx_c, cy0 + (cy1 - cy0) * 0.30), rt, fill=RED, font=_fit_text(d, rt, cw * 0.84, int(44 * scale_u)), anchor="mm")
            d.rounded_rectangle((r_box[0] + 18, cy1 - (cy1 - cy0) * 0.28, r_box[2] - 18, cy1 - (cy1 - cy0) * 0.10), radius=int(18 * scale_u), fill=RED, outline=INK, width=max(2, int(4 * scale_u)))
            d.text((rx_c, cy1 - (cy1 - cy0) * 0.19), rb, fill=GOLD, font=_fit_text(d, rb, cw * 0.78, int(36 * scale_u)), anchor="mm")
        foot = str(card_cfg.get("badge") or "BẪY PHỤ KIỆN")
        d.rounded_rectangle((cx - bw * 0.36, box[1] + bh * 0.84, cx + bw * 0.36, box[1] + bh * 0.94), radius=int(18 * scale_u), fill=GOLD, outline=INK, width=max(3, int(4 * scale_u)))
        d.text((cx, box[1] + bh * 0.89), foot, fill=INK, font=_fit_text(d, foot, bw * 0.66, int(40 * scale_u)), anchor="mm")

    elif kind == "bar_chart":
        # Strictly sequential pop-in/grow bar chart (0.45s stagger) + delayed footer reveal + subtle breathing
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(15, 28, 48, 242), outline=CYAN, width=max(4, int(7 * scale_u)))
        hdr = str(card_cfg.get("header") or "CỘNG DỒN THEO THÁNG")
        d.text((cx, box[1] + bh * 0.11), hdr, fill=GOLD, font=_fit_text(d, hdr, bw * 0.86, int(48 * scale_u)), anchor="mm")
        bars = card_cfg.get("bars") or [
            ("1P", 0.92, "emerald"), ("5P", 0.64, "emerald"), ("10P", 0.36, "red"), ("15P", 0.14, "red")
        ]
        base_y = box[1] + bh * 0.74
        max_h = bh * 0.48
        n = max(1, len(bars))
        slot_w = (bw * 0.82) / n
        start_x = box[0] + bw * 0.09
        d.line((start_x - 8, base_y, box[2] - bw * 0.09 + 8, base_y), fill=(226, 232, 240, 255), width=max(4, int(6 * scale_u)))
        stagger = float(card_cfg.get("stagger_sec") or 0.45)
        for bi, (lbl, val, tone) in enumerate(bars):
            bt = max(0.0, t - bi * stagger)
            bp = _ease_out_back(min(1.0, bt / 0.36)) if bt > 0 else 0.0
            breathe = 1.0 + (0.018 * math.sin((t - bi * stagger) * 3.8) if bt > 0.36 else 0.0)
            cur_h = max(0.0, max_h * float(val) * bp * breathe)
            bx0 = start_x + bi * slot_w + slot_w * 0.14
            bx1 = start_x + (bi + 1) * slot_w - slot_w * 0.14
            col = EMERALD if tone == "emerald" else (RED if tone == "red" else CYAN)
            if cur_h > 4:
                d.rounded_rectangle((bx0, base_y - cur_h, bx1, base_y), radius=int(12 * scale_u), fill=col, outline=INK, width=max(2, int(4 * scale_u)))
            d.text(((bx0 + bx1) * 0.5, base_y + bh * 0.055), str(lbl), fill=(255, 255, 255, 255), font=_fit_text(d, str(lbl), slot_w * 0.82, int(34 * scale_u)), anchor="mm")
        badge = str(card_cfg.get("badge") or "KHÔNG THAY = NGỪNG DÙNG")
        badge_start = max(0.0, (n - 1) * stagger + 0.32)
        if t >= badge_start:
            fp = _ease_out_back(min(1.0, (t - badge_start) / 0.28))
            fw_b = bw * 0.84 * min(1.05, max(0.2, fp))
            d.rounded_rectangle((cx - fw_b * 0.5, box[1] + bh * 0.84, cx + fw_b * 0.5, box[1] + bh * 0.94), radius=int(18 * scale_u), fill=RED, outline=INK, width=max(3, int(4 * scale_u)))
            if fp > 0.45:
                d.text((cx, box[1] + bh * 0.89), badge, fill=(255, 255, 255, 255), font=_fit_text(d, badge, bw * 0.78, int(36 * scale_u)), anchor="mm")

    elif kind == "checklist":
        # Duration-aware sequential pop-in checklist 1 -> 2 -> 3 -> bottom pill with glowing active border
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(241, 245, 249, 255), outline=TEAL, width=max(4, int(7 * scale_u)))
        hdr = str(card_cfg.get("header") or "CHECKLIST TRƯỚC KHI MUA")
        d.rounded_rectangle((box[0], box[1], box[2], box[1] + bh * 0.16), radius=int(42 * scale_u), fill=TEAL)
        d.rectangle((box[0], box[1] + bh * 0.09, box[2], box[1] + bh * 0.16), fill=TEAL)
        d.text((cx, box[1] + bh * 0.085), hdr, fill=(255, 255, 255, 255), font=_fit_text(d, hdr, bw * 0.86, int(44 * scale_u)), anchor="mm")
        items = (card_cfg.get("items") or [
            ("1", "GIÁ THÂN MÁY"),
            ("2", "PHÍ THAY 1 NĂM"),
            ("3", "CÓ ĐỘC QUYỀN?"),
        ])[:3]
        n_items = max(1, len(items))
        stagger = float(card_cfg.get("stagger_sec") or max(0.32, min(0.95, (dur - 1.15) / float(n_items + 0.5))))
        all_shown_t = n_items * stagger
        active_idx = int(t // stagger) if t < all_shown_t else int(((t - all_shown_t) / 0.85) % n_items)
        for ii, (num, label) in enumerate(items):
            it_t = t - ii * stagger
            if it_t < 0:
                continue
            ip = _ease_out_back(min(1.0, it_t / 0.28))
            if ip <= 0.05:
                continue
            is_active = (ii == active_idx)
            pulse = 1.0 + (0.032 * (0.5 + 0.5 * math.sin(t * 7.5)) if is_active else 0.0)
            iy = box[1] + bh * (0.29 + ii * 0.20)
            rh = bh * 0.145 * min(1.0, ip) * pulse
            x_off = (1.0 - min(1.0, ip)) * bw * 0.14
            row_fill = (255, 251, 235, 255) if is_active else (255, 255, 255, 255)
            row_out = (245, 158, 11, 255) if is_active else INK
            row_w = max(4, int(7 * scale_u)) if is_active else max(2, int(4 * scale_u))
            d.rounded_rectangle((box[0] + bw * 0.07 + x_off, iy - rh * 0.5, box[2] - bw * 0.07 + x_off, iy + rh * 0.5), radius=int(20 * scale_u), fill=row_fill, outline=row_out, width=row_w)
            rr = int(min(rh * 0.36, 36 * scale_u))
            nx = box[0] + bw * 0.16 + x_off
            d.ellipse((nx - rr, iy - rr, nx + rr, iy + rr), fill=GOLD if is_active else CYAN, outline=INK, width=max(2, int(4 * scale_u)))
            d.text((nx, iy), str(num), fill=INK, font=_font(int(38 * scale_u)), anchor="mm")
            d.text((nx + rr + 24 * scale_u, iy), str(label), fill=INK, font=_fit_text(d, str(label), bw * 0.62, int(42 * scale_u)), anchor="lm")
        foot = str(card_cfg.get("badge") or "CỘNG ĐỦ RỒI HÃY MUA!")
        foot_t = t - (n_items * stagger * 0.92)
        if foot_t >= 0:
            fp = _ease_out_back(min(1.0, foot_t / 0.28))
            fw_b = bw * 0.82 * min(1.04, max(0.25, fp))
            d.rounded_rectangle((cx - fw_b * 0.5, box[1] + bh * 0.84, cx + fw_b * 0.5, box[1] + bh * 0.94), radius=int(18 * scale_u), fill=INK, outline=GOLD, width=max(2, int(4 * scale_u)))
            if fp > 0.45:
                d.text((cx, box[1] + bh * 0.89), foot, fill=GOLD, font=_fit_text(d, foot, bw * 0.74, int(38 * scale_u)), anchor="mm")

    elif kind == "diagram":
        # Vietnamese sequential flow diagram (finishes in ~0.56s for longer reading hold)
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(15, 28, 48, 242), outline=CYAN, width=max(4, int(7 * scale_u)))
        top_txt = str(card_cfg.get("top") or "DAO CẠO & LƯỠI DAO")
        bot_txt = str(card_cfg.get("bottom") or "KHÓA HỆ SINH THÁI")
        tp = _ease_out_back(min(1.0, t / 0.22))
        d.rounded_rectangle((box[0] + bw * 0.08, box[1] + bh * 0.16, box[2] - bw * 0.08, box[1] + bh * (0.16 + 0.26 * tp)), radius=int(24 * scale_u), fill=RED, outline=INK, width=max(3, int(5 * scale_u)))
        if tp > 0.5:
            d.text((cx, box[1] + bh * 0.29), top_txt, fill=GOLD, font=_fit_text(d, top_txt, bw * 0.76, int(54 * scale_u)), anchor="mm")
        if t > 0.20:
            ap = _ease_out_cubic(min(1.0, (t - 0.20) / 0.18))
            ay0, ay1 = box[1] + bh * 0.46, box[1] + bh * (0.46 + 0.14 * ap)
            d.line((cx, ay0, cx, ay1), fill=CYAN, width=max(8, int(12 * scale_u)))
            d.polygon([(cx, ay1 + 20 * scale_u), (cx - 26 * scale_u, ay1 - 4 * scale_u), (cx + 26 * scale_u, ay1 - 4 * scale_u)], fill=CYAN)
        if t > 0.34:
            bp = _ease_out_back(min(1.0, (t - 0.34) / 0.22))
            d.rounded_rectangle((box[0] + bw * 0.08, box[1] + bh * 0.65, box[2] - bw * 0.08, box[1] + bh * (0.65 + 0.24 * bp)), radius=int(24 * scale_u), fill=EMERALD, outline=INK, width=max(3, int(5 * scale_u)))
            if bp > 0.5:
                d.text((cx, box[1] + bh * 0.77), bot_txt, fill=INK, font=_fit_text(d, bot_txt, bw * 0.76, int(50 * scale_u)), anchor="mm")

    elif kind == "waveform_compare":
        # Reusable 30fps audio truth vs fake .wav oscilloscope comparison card (ZERO yellow glow rings!)
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(11, 23, 42, 244), outline=CYAN, width=max(4, int(7 * scale_u)))
        hdr = str(card_cfg.get("header") or "THẬT HAY GIẢ?")
        d.text((cx, box[1] + bh * 0.105), hdr, fill=GOLD, font=_fit_text(d, hdr, bw * 0.86, int(52 * scale_u)), anchor="mm")

        pad_x = bw * 0.07
        track_w = bw - 2.0 * pad_x
        tx0, tx1 = box[0] + pad_x, box[2] - pad_x
        inner_x0, inner_x1 = tx0 + track_w * 0.06, tx1 - track_w * 0.06
        inner_w = inner_x1 - inner_x0

        # Top track: TRUE hardware (flat silent 0 dB line with calm moving scanner dot)
        top_p = _ease_out_back(min(1.0, max(0.0, t / 0.22)))
        if top_p > 0.05:
            ty0, ty1 = box[1] + bh * 0.19, box[1] + bh * 0.47
            d.rounded_rectangle((tx0, ty0, tx1, ty1), radius=int(24 * scale_u), fill=(18, 36, 56, 255), outline=EMERALD, width=max(3, int(5 * scale_u)))
            t_lbl = str(card_cfg.get("top_label") or "THẬT: IM LẶNG 100%")
            t_badge = str(card_cfg.get("top_badge") or "0 dB")
            d.text((inner_x0, ty0 + (ty1 - ty0) * 0.23), t_lbl, fill=EMERALD, font=_fit_text(d, t_lbl, inner_w * 0.72, int(36 * scale_u)), anchor="lm")
            bx_w = track_w * 0.20
            d.rounded_rectangle((inner_x1 - bx_w, ty0 + (ty1 - ty0) * 0.11, inner_x1, ty0 + (ty1 - ty0) * 0.35), radius=int(12 * scale_u), fill=EMERALD)
            d.text((inner_x1 - bx_w * 0.5, ty0 + (ty1 - ty0) * 0.23), t_badge, fill=INK, font=_fit_text(d, t_badge, bx_w * 0.86, int(28 * scale_u)), anchor="mm")
            mid_y = ty0 + (ty1 - ty0) * 0.66
            d.line((inner_x0, mid_y, inner_x1, mid_y), fill=(71, 85, 105, 255), width=max(3, int(4 * scale_u)))
            d.line((inner_x0, mid_y, inner_x1, mid_y), fill=EMERALD, width=max(2, int(3 * scale_u)))
            scan_x = inner_x0 + inner_w * ((t * 0.55) % 1.0)
            rr = 9 * scale_u
            d.ellipse((scan_x - rr, mid_y - rr, scan_x + rr, mid_y + rr), fill=(209, 250, 229, 255), outline=EMERALD, width=max(2, int(3 * scale_u)))

        # Bottom track: FAKE engineered audio (animated multi-frequency oscilloscope bars + polyline)
        bot_p = _ease_out_back(min(1.0, max(0.0, (t - 0.18) / 0.24)))
        if bot_p > 0.05:
            by0, by1 = box[1] + bh * 0.51, box[1] + bh * 0.80
            d.rounded_rectangle((tx0, by0, tx1, by1), radius=int(24 * scale_u), fill=(20, 32, 54, 255), outline=RED, width=max(3, int(5 * scale_u)))
            b_lbl = str(card_cfg.get("bot_label") or "GIẢ: PHÁT FILE .WAV")
            b_badge = str(card_cfg.get("bot_badge") or "LOA GIẢ")
            d.text((inner_x0, by0 + (by1 - by0) * 0.22), b_lbl, fill=(248, 113, 113, 255), font=_fit_text(d, b_lbl, inner_w * 0.70, int(36 * scale_u)), anchor="lm")
            bx_w = track_w * 0.24
            d.rounded_rectangle((inner_x1 - bx_w, by0 + (by1 - by0) * 0.10, inner_x1, by0 + (by1 - by0) * 0.34), radius=int(12 * scale_u), fill=RED)
            d.text((inner_x1 - bx_w * 0.5, by0 + (by1 - by0) * 0.22), b_badge, fill=(255, 255, 255, 255), font=_fit_text(d, b_badge, bx_w * 0.86, int(28 * scale_u)), anchor="mm")
            mid_y = by0 + (by1 - by0) * 0.67
            max_amp = (by1 - by0) * 0.23 * min(1.0, bot_p)
            n_bars = 26
            bar_step = inner_w / n_bars
            pts: list[tuple[float, float]] = []
            for bi in range(n_bars):
                ph = bi * 0.62 - t * 11.5
                env = 0.52 + 0.48 * math.sin((bi / float(n_bars - 1)) * math.pi)
                raw = abs(math.sin(ph) * 0.65 + math.sin(ph * 1.9 + 1.1) * 0.35)
                amp = max(6.0 * scale_u, max_amp * env * raw)
                bx = inner_x0 + (bi + 0.5) * bar_step
                col = CYAN if raw < 0.62 else (GOLD if raw < 0.82 else (248, 113, 113, 255))
                bw_bar = max(4.0 * scale_u, bar_step * 0.48)
                d.rounded_rectangle((bx - bw_bar * 0.5, mid_y - amp, bx + bw_bar * 0.5, mid_y + amp), radius=int(5 * scale_u), fill=col)
                pts.append((bx, mid_y + math.sin(ph * 1.3) * amp * 0.85))
            if len(pts) > 1:
                d.line(pts, fill=(224, 242, 254, 220), width=max(2, int(3 * scale_u)))

        foot = str(card_cfg.get("badge") or "ÂM THANH ĐƯỢC CỐ TÌNH GIẢ LẬP")
        foot_start = 0.42
        if t >= foot_start:
            fp = _ease_out_back(min(1.0, (t - foot_start) / 0.26))
            fw_b = bw * 0.86 * min(1.03, max(0.25, fp))
            d.rounded_rectangle((cx - fw_b * 0.5, box[1] + bh * 0.84, cx + fw_b * 0.5, box[1] + bh * 0.94), radius=int(18 * scale_u), fill=GOLD, outline=INK, width=max(3, int(4 * scale_u)))
            if fp > 0.45:
                d.text((cx, box[1] + bh * 0.89), foot, fill=INK, font=_fit_text(d, foot, bw * 0.78, int(34 * scale_u)), anchor="mm")

    elif kind == "loading_race":
        # Reusable dual progress race: instant 0.2s (distrusted) vs staged 99% bar (trusted!)
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(11, 23, 42, 244), outline=CYAN, width=max(4, int(7 * scale_u)))
        hdr = str(card_cfg.get("header") or "SO SÁNH CẢM GIÁC CHỜ")
        d.text((cx, box[1] + bh * 0.105), hdr, fill=GOLD, font=_fit_text(d, hdr, bw * 0.86, int(48 * scale_u)), anchor="mm")
        pad_x = bw * 0.07
        tx0, tx1 = box[0] + pad_x, box[2] - pad_x
        in_x0, in_x1 = tx0 + (tx1 - tx0) * 0.06, tx1 - (tx1 - tx0) * 0.06
        in_w = in_x1 - in_x0

        # Top track: Instant 0.2s finish -> user suspects bug ("?")
        ty0, ty1 = box[1] + bh * 0.19, box[1] + bh * 0.46
        d.rounded_rectangle((tx0, ty0, tx1, ty1), radius=int(24 * scale_u), fill=(18, 34, 54, 255), outline=RED, width=max(3, int(5 * scale_u)))
        t_lbl = str(card_cfg.get("top_label") or "THỰC TẾ: 0.2 GIÂY XONG")
        d.text((in_x0, ty0 + (ty1 - ty0) * 0.26), t_lbl, fill=(248, 113, 113, 255), font=_fit_text(d, t_lbl, in_w * 0.72, int(34 * scale_u)), anchor="lm")
        d.rounded_rectangle((in_x1 - in_w * 0.28, ty0 + (ty1 - ty0) * 0.12, in_x1, ty0 + (ty1 - ty0) * 0.40), radius=int(12 * scale_u), fill=RED)
        d.text((in_x1 - in_w * 0.14, ty0 + (ty1 - ty0) * 0.26), "NGHI LỖI?", fill=(255, 255, 255, 255), font=_fit_text(d, "NGHI LỖI?", in_w * 0.24, int(24 * scale_u)), anchor="mm")
        bar_y0, bar_y1 = ty0 + (ty1 - ty0) * 0.56, ty0 + (ty1 - ty0) * 0.78
        d.rounded_rectangle((in_x0, bar_y0, in_x1, bar_y1), radius=int(14 * scale_u), fill=(40, 56, 78, 255))
        p_fast = min(1.0, t / 0.22)
        d.rounded_rectangle((in_x0, bar_y0, in_x0 + max(24 * scale_u, in_w * p_fast), bar_y1), radius=int(14 * scale_u), fill=RED)

        # Bottom track: Fake staged 99% loader -> user trusts it!
        by0, by1 = box[1] + bh * 0.50, box[1] + bh * 0.79
        d.rounded_rectangle((tx0, by0, tx1, by1), radius=int(24 * scale_u), fill=(18, 36, 58, 255), outline=EMERALD, width=max(3, int(5 * scale_u)))
        b_lbl = str(card_cfg.get("bot_label") or "GIẢ LẬP: ĐANG KIỂM TRA...")
        d.text((in_x0, by0 + (by1 - by0) * 0.25), b_lbl, fill=EMERALD, font=_fit_text(d, b_lbl, in_w * 0.72, int(34 * scale_u)), anchor="lm")
        # Stalls intentionally at 99% then snaps to 100%
        p_slow = min(0.99, _ease_out_cubic(t / max(0.8, dur * 0.58)) * 0.99)
        if t > dur * 0.74:
            p_slow = 1.0
        pct_txt = f"{int(round(p_slow * 100))}%"
        d.rounded_rectangle((in_x1 - in_w * 0.22, by0 + (by1 - by0) * 0.11, in_x1, by0 + (by1 - by0) * 0.39), radius=int(12 * scale_u), fill=EMERALD if p_slow >= 1.0 else CYAN)
        d.text((in_x1 - in_w * 0.11, by0 + (by1 - by0) * 0.25), pct_txt, fill=INK, font=_fit_text(d, pct_txt, in_w * 0.20, int(28 * scale_u)), anchor="mm")
        bb_y0, bb_y1 = by0 + (by1 - by0) * 0.56, by0 + (by1 - by0) * 0.78
        d.rounded_rectangle((in_x0, bb_y0, in_x1, bb_y1), radius=int(14 * scale_u), fill=(40, 56, 78, 255))
        d.rounded_rectangle((in_x0, bb_y0, in_x0 + max(24 * scale_u, in_w * p_slow), bb_y1), radius=int(14 * scale_u), fill=EMERALD if p_slow >= 1.0 else CYAN)
        # Moving sheen dot along active bar
        sx = in_x0 + in_w * p_slow
        rr = 8 * scale_u
        d.ellipse((sx - rr, (bb_y0 + bb_y1) * 0.5 - rr, sx + rr, (bb_y0 + bb_y1) * 0.5 + rr), fill=(255, 255, 255, 255))

        foot = str(card_cfg.get("badge") or "CHỜ LÂU = CẢM GIÁC AN TÂM HƠN")
        if t >= 0.45:
            fp = _ease_out_back(min(1.0, (t - 0.45) / 0.26))
            fw_b = bw * 0.86 * min(1.03, max(0.25, fp))
            d.rounded_rectangle((cx - fw_b * 0.5, box[1] + bh * 0.84, cx + fw_b * 0.5, box[1] + bh * 0.94), radius=int(18 * scale_u), fill=GOLD, outline=INK, width=max(3, int(4 * scale_u)))
            if fp > 0.45:
                d.text((cx, box[1] + bh * 0.89), foot, fill=INK, font=_fit_text(d, foot, bw * 0.78, int(34 * scale_u)), anchor="mm")

    elif kind == "thermostat_race":
        # Twin AC cooling race: 25°C and 16°C drop from 34°C -> 25°C at IDENTICAL speed, but 16°C spikes kWh!
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(11, 24, 42, 244), outline=CYAN, width=max(4, int(7 * scale_u)))
        hdr = str(card_cfg.get("header") or "TỐC ĐỘ LÀM LẠNH: 34°C -> 25°C")
        d.text((cx, box[1] + bh * 0.105), hdr, fill=GOLD, font=_fit_text(d, hdr, bw * 0.88, int(44 * scale_u)), anchor="mm")
        gap = bw * 0.05
        cw = (bw * 0.86 - gap) * 0.5
        cy0, cy1 = box[1] + bh * 0.19, box[1] + bh * 0.80
        race_u = _clamp01(t / max(1.0, dur * 0.62))
        cur_temp = 34.0 - 9.0 * race_u  # IDENTICAL cooling rate for BOTH!
        kwh_25 = int(round(100 * race_u))
        kwh_16 = int(round(100 * race_u + max(0.0, (t - dur * 0.48) / max(0.5, dur * 0.52)) * 85))
        cols = [
            (box[0] + bw * 0.07, "ĐẶT 25°C", EMERALD, f"{cur_temp:.0f}°C", f"ĐIỆN: {kwh_25}%", "ĐỦ MÁT - DỪNG"),
            (box[0] + bw * 0.07 + cw + gap, "ĐẶT 16°C", RED, f"{cur_temp:.0f}°C", f"ĐIỆN: {kwh_16}%", "CHẠY QUÁ TẢI!"),
        ]
        for x0, title, col, temp_txt, kwh_txt, note in cols:
            x1 = x0 + cw
            xc = (x0 + x1) * 0.5
            d.rounded_rectangle((x0, cy0, x1, cy1), radius=int(26 * scale_u), fill=(18, 36, 56, 255), outline=col, width=max(4, int(6 * scale_u)))
            d.text((xc, cy0 + (cy1 - cy0) * 0.12), title, fill=col, font=_fit_text(d, title, cw * 0.84, int(40 * scale_u)), anchor="mm")
            d.text((xc, cy0 + (cy1 - cy0) * 0.34), temp_txt, fill=(255, 255, 255, 255), font=_fit_text(d, temp_txt, cw * 0.80, int(74 * scale_u)), anchor="mm")
            # Live cooling thermometer bar (EXACT same height on both sides!)
            bx0, bx1 = x0 + cw * 0.14, x1 - cw * 0.14
            by0, by1 = cy0 + (cy1 - cy0) * 0.51, cy0 + (cy1 - cy0) * 0.60
            d.rounded_rectangle((bx0, by0, bx1, by1), radius=int(12 * scale_u), fill=(44, 62, 82, 255))
            d.rounded_rectangle((bx0, by0, bx0 + max(18 * scale_u, (bx1 - bx0) * (1.0 - 0.55 * race_u)), by1), radius=int(12 * scale_u), fill=CYAN)
            d.text((xc, cy0 + (cy1 - cy0) * 0.72), kwh_txt, fill=GOLD if col == RED else EMERALD, font=_fit_text(d, kwh_txt, cw * 0.82, int(34 * scale_u)), anchor="mm")
            d.rounded_rectangle((x0 + 16, cy1 - (cy1 - cy0) * 0.17, x1 - 16, cy1 - (cy1 - cy0) * 0.04), radius=int(14 * scale_u), fill=col)
            d.text((xc, cy1 - (cy1 - cy0) * 0.105), note, fill=(255, 255, 255, 255) if col == RED else INK, font=_fit_text(d, note, cw * 0.78, int(26 * scale_u)), anchor="mm")
        foot = str(card_cfg.get("badge") or "HAI MÁY HẠ NHIỆT BẰNG HỆT NHAU")
        d.rounded_rectangle((cx - bw * 0.43, box[1] + bh * 0.84, cx + bw * 0.43, box[1] + bh * 0.94), radius=int(18 * scale_u), fill=GOLD, outline=INK, width=max(3, int(4 * scale_u)))
        d.text((cx, box[1] + bh * 0.89), foot, fill=INK, font=_fit_text(d, foot, bw * 0.78, int(34 * scale_u)), anchor="mm")

    elif kind == "axis_flip_diagram":
        # 3-axis mirror inversion diagram: X/Y stay intact, only Z (front/back) flips 180°!
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(10, 22, 40, 244), outline=CYAN, width=max(4, int(7 * scale_u)))
        hdr = str(card_cfg.get("header") or "GƯƠNG THỰC SỰ LẬT TRỤC NÀO?")
        d.text((cx, box[1] + bh * 0.105), hdr, fill=GOLD, font=_fit_text(d, hdr, bw * 0.88, int(44 * scale_u)), anchor="mm")
        rows = [
            ("TRÊN / DƯỚI", "GIỮ NGUYÊN", EMERALD, "Y"),
            ("TRÁI / PHẢI", "GIỮ NGUYÊN", CYAN, "X"),
            ("TRƯỚC / SAU", "LẬT 180°!", RED, "Z"),
        ]
        stagger = max(0.32, min(0.75, (dur - 1.0) / 3.5))
        for ri, (axis_lbl, state_lbl, col, code) in enumerate(rows):
            rt = t - ri * stagger
            if rt < 0:
                continue
            rp = _ease_out_back(min(1.0, rt / 0.28))
            ry = box[1] + bh * (0.28 + ri * 0.20)
            rh = bh * 0.155 * min(1.0, rp)
            is_z = (code == "Z")
            wob = math.sin(t * 7.0) * 10.0 * scale_u if is_z else 0.0
            d.rounded_rectangle((box[0] + bw * 0.07, ry - rh * 0.5, box[2] - bw * 0.07, ry + rh * 0.5), radius=int(22 * scale_u), fill=(22, 40, 62, 255) if not is_z else (58, 22, 34, 255), outline=col, width=max(4, int((7 if is_z else 5) * scale_u)))
            rr = int(min(rh * 0.36, 36 * scale_u))
            nx = box[0] + bw * 0.16
            d.ellipse((nx - rr, ry - rr, nx + rr, ry + rr), fill=col, outline=INK, width=max(2, int(4 * scale_u)))
            d.text((nx, ry), code, fill=INK if not is_z else (255, 255, 255, 255), font=_font(int(38 * scale_u)), anchor="mm")
            d.text((nx + rr + 24 * scale_u, ry), axis_lbl, fill=(255, 255, 255, 255), font=_fit_text(d, axis_lbl, bw * 0.38, int(38 * scale_u)), anchor="lm")
            badge_x0, badge_x1 = box[2] - bw * 0.37 + wob, box[2] - bw * 0.10 + wob
            d.rounded_rectangle((badge_x0, ry - rh * 0.30, badge_x1, ry + rh * 0.30), radius=int(14 * scale_u), fill=col)
            d.text(((badge_x0 + badge_x1) * 0.5, ry), state_lbl, fill=(255, 255, 255, 255) if is_z else INK, font=_fit_text(d, state_lbl, (badge_x1 - badge_x0) * 0.88, int(30 * scale_u)), anchor="mm")
        foot = str(card_cfg.get("badge") or "NÃO BẠN TỰ XOAY NGƯỜI NGANG!")
        if t >= 2.2 * stagger:
            d.rounded_rectangle((cx - bw * 0.43, box[1] + bh * 0.84, cx + bw * 0.43, box[1] + bh * 0.94), radius=int(18 * scale_u), fill=GOLD, outline=INK, width=max(3, int(4 * scale_u)))
            d.text((cx, box[1] + bh * 0.89), foot, fill=INK, font=_fit_text(d, foot, bw * 0.78, int(34 * scale_u)), anchor="mm")

    elif kind == "countdown_challenge":
        # Clean interactive challenge timer (ZERO yellow concentric target rings — cool cyan/emerald bar!)
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(10, 24, 42, 244), outline=CYAN, width=max(4, int(7 * scale_u)))
        hdr = str(card_cfg.get("header") or "THỬ THÁCH NHỊN NGÁP")
        d.text((cx, box[1] + bh * 0.14), hdr, fill=CYAN, font=_fit_text(d, hdr, bw * 0.84, int(48 * scale_u)), anchor="mm")
        target_s = int(card_cfg.get("seconds") or 30)
        start_s = int(card_cfg.get("start_seconds") or 0)
        cur_s = min(target_s, int(round(start_s + (target_s - start_s) * _clamp01(t / max(0.5, dur * 0.92)))))
        pulse = 1.0 + 0.04 * math.sin(t * 6.5)
        d.text((cx, box[1] + bh * 0.44), f"{cur_s:02d} / {target_s:02d}s", fill=GOLD, font=_fit_text(d, f"{target_s:02d} / {target_s:02d}s", bw * 0.82, int(112 * scale_u * pulse)), anchor="mm")
        # Cool horizontal cyan-to-emerald countdown progress bar
        bx0, bx1 = box[0] + bw * 0.10, box[2] - bw * 0.10
        by0, by1 = box[1] + bh * 0.64, box[1] + bh * 0.72
        d.rounded_rectangle((bx0, by0, bx1, by1), radius=int(20 * scale_u), fill=(32, 50, 74, 255), outline=INK, width=max(2, int(4 * scale_u)))
        fill_u = _clamp01(cur_s / float(max(1, target_s)))
        d.rounded_rectangle((bx0, by0, bx0 + max(28 * scale_u, (bx1 - bx0) * fill_u), by1), radius=int(20 * scale_u), fill=EMERALD if fill_u > 0.72 else CYAN)
        foot = str(card_cfg.get("badge") or "BẠN VẪN ĐANG TRỤ ĐƯỢC CHỨ?")
        d.rounded_rectangle((cx - bw * 0.42, box[1] + bh * 0.81, cx + bw * 0.42, box[1] + bh * 0.92), radius=int(18 * scale_u), fill=RED, outline=INK, width=max(3, int(4 * scale_u)))
        d.text((cx, box[1] + bh * 0.865), foot, fill=(255, 255, 255, 255), font=_fit_text(d, foot, bw * 0.76, int(34 * scale_u)), anchor="mm")

    else:  # empty_wallet
        _shadow_card(fr, box, radius=int(46 * scale_u))
        d.rounded_rectangle(box, radius=int(44 * scale_u), fill=(15, 31, 52, 236), outline=RED, width=max(4, int(6 * scale_u)))
        wy = box[1] + bh * 0.44
        ww, wh = bw * 0.62, bh * 0.36
        wobble = math.sin(t * 14.0) * 6.0 * scale_u
        d.rounded_rectangle((cx - ww / 2 + wobble, wy - wh / 2, cx + ww / 2 + wobble, wy + wh / 2), radius=int(30 * scale_u), fill=(120, 53, 15, 255), outline=INK, width=max(4, int(6 * scale_u)))
        # Floating little moth/dust puff showing empty wallet
        mx = cx + math.sin(t * 5.0) * 90.0 * scale_u
        my = box[1] + bh * 0.24 - abs(math.cos(t * 3.0)) * 30.0 * scale_u
        d.ellipse((mx - 16 * scale_u, my - 10 * scale_u, mx + 16 * scale_u, my + 10 * scale_u), fill=(226, 232, 240, 220))
        d.text((cx, box[1] + bh * 0.80), "VÍ: 0Đ", fill=GOLD, font=_font(int(88 * scale_u)), anchor="mm")

    # Hard clamp: ensure composite layer never bleeds outside GRAPHIC_SAFE_BOX
    clipped = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    clipped.paste(layer.crop((gx0, gy0, gx1, gy1)), (gx0, gy0))
    return Image.alpha_composite(fr, clipped).convert("RGB")


def render_card_template(
    template: str,
    cfg: dict[str, Any],
    backdrop: Image.Image,
    frame_idx: int,
    total_frames: int,
    fps: int = 30,
) -> Image.Image:
    """Canonical dispatcher for all 6 reusable UI card templates inside GRAPHIC_SAFE_BOX."""
    tpl = str(template or "").strip().lower()
    mapping = {
        "price_compare_3": "price_compare_3",
        "badge_callout": "badge_callout",
        "strike_reveal": "strike_reveal",
        "number_counter": "number_counter",
        "chat_mockup": "chat_mockup",
        "calendar_card": "calendar_card",
        "compare": "compare",
        "bar_chart": "bar_chart",
        "checklist": "checklist",
        "diagram": "diagram",
        "waveform_compare": "waveform_compare",
        "loading_race": "loading_race",
        "thermostat_race": "thermostat_race",
        "axis_flip_diagram": "axis_flip_diagram",
        "countdown_challenge": "countdown_challenge",
    }
    kind = mapping.get(tpl)
    if not kind:
        raise ValueError(f"Unsupported card_template: {template!r}")
    return render_card_frame(backdrop, {**cfg, "kind": kind}, frame_idx, total_frames, fps=fps)


def render_animated_card_clip(
    ffmpeg_bin: str,
    card_cfg: dict[str, Any],
    out_mp4: Path,
    frames: int,
    *,
    width: int = CANVAS_WIDTH,
    height: int = CANVAS_HEIGHT,
    fps: int = 30,
) -> Path:
    """Pipe 30fps dynamic card frames directly into H.264 MP4 with gentle 4% zoompan ($0 local)."""
    location = str(card_cfg.get("location") or "office_open")
    lighting = str(card_cfg.get("lighting") or "cool_studio")
    backdrop = _render_backdrop(location, width, height, lighting)
    if str(card_cfg.get("kind","")).startswith("az_"):
        # Compose at the logical canvas size and scale once in FFmpeg.
        backdrop = backdrop.resize((540,960), Image.Resampling.LANCZOS)
    total = max(1, int(frames))
    zp_expr = f"zoompan=z='1+0.04*on/{total}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={width}x{height}:fps={fps}"
    cmd = [
        ffmpeg_bin, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{backdrop.width}x{backdrop.height}", "-r", str(fps), "-i", "pipe:0",
        "-vf", f"scale={width}:{height}:flags=bicubic,{zp_expr}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-an", str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        assert proc.stdin is not None
        for fi in range(max(1, frames)):
            frame = render_card_frame(backdrop, card_cfg, fi, frames, fps=fps)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        stderr = proc.stderr.read() if proc.stderr else b""
        rc = proc.wait()
    except BaseException:
        proc.kill()
        raise
    if rc != 0:
        raise RuntimeError(f"card_animator_2d encode failed: {stderr.decode('utf-8', errors='replace')[-600:]}")
    return out_mp4
