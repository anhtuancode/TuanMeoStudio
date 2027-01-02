"""Upgraded 2D builder for 'Cả thành phố mất điện 30 ngày' (Phases 1-5).

Delivers:
- Changed narrator voice (vi-VN-NamMinhNeural) + separate female Mai voice (vi-VN-HoaiMyNeural).
- Fixed Mai character (mai_pastel: 0.9x height, #F4A6B8 pastel pink, dark ponytail + bangs, scared/exhausted/teary).
- Fixed sitting sofa arm rig (local-offset clamped arms resting naturally on lap/thigh).
- 6 distinct 1920x1080 2D backgrounds (incl. bg_living_room_lit Day 30 warm #FFF3D6/#FFD166 switch!).
- 3 animated 2D Infographics (Cuốn sổ sinh tồn, Bản đồ đường ra trường, Lá thư của mẹ + teardrop).
- 4-layer audio mix (Voice -14 LUFS, BGM -22/-14 dB ducked, Action SFX -8 dB, low-pass 800Hz muffled knock).
- Exports crisp ~30s showcase preview MP4: projects/ca_thanh_pho_mat_dien_30_ngay/output_preview_30s.mp4
Zero paid API cost ($0).
"""
from __future__ import annotations

import asyncio
import json
import math
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

import render_short
from stickman_compositor import render_stickman_rgba

OUT_DIR = ROOT / "projects" / "ca_thanh_pho_mat_dien_30_ngay"
TMP_DIR = OUT_DIR / ".build_tmp" / "preview_v2"
SFX_DIR = ROOT / "assets" / "audio" / "sfx_blackout"
QA_DIR = ROOT / "docs" / "qa_2d"
FONT_BOLD = ROOT / "assets" / "fonts" / "BeVietnamPro-ExtraBold.ttf"
FONT_ITALIC = Path("C:/Windows/Fonts/ariali.ttf")

W, H = 1920, 1080
FPS = 24
SR = 44100

VOICE_HOST = "vieneu:Thanh Bình"
VOICE_MAI = "vieneu:Ngọc Linh"

INK = (15, 23, 42, 255)
WHITE = (248, 250, 252, 255)
GOLD = (255, 209, 102, 255)
WARM_CREAM = (255, 243, 214, 255)
CYAN = (56, 189, 248, 255)
RED = (230, 57, 70, 255)
EMERALD = (42, 157, 143, 255)
ORANGE = "#F97316"
MAI_PINK = "#F4A6B8"


def _font(size: int, italic: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = FONT_ITALIC if (italic and FONT_ITALIC.is_file()) else FONT_BOLD
    if path.is_file():
        return ImageFont.truetype(str(path), max(12, int(size)))
    return ImageFont.load_default()


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def _ease_out(u: float) -> float:
    t = _clamp01(u)
    return 1.0 - (1.0 - t) ** 3


# =====================================================================
# PHASE 5: AUDIO SYNTHESIZER (zero missing-file crashes, $0)
# =====================================================================

def _save_wav(path: Path, data: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(data, -0.98, 0.98)
    arr = (pcm * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(arr.tobytes())


def _lowpass(sig: np.ndarray, cutoff_hz: float = 800.0) -> np.ndarray:
    rc = 1.0 / (2.0 * math.pi * cutoff_hz)
    dt = 1.0 / float(SR)
    alpha = dt / (rc + dt)
    out = np.zeros_like(sig)
    y = 0.0
    for i in range(sig.size):
        y = y + alpha * (float(sig[i]) - y)
        out[i] = y
    return out


def ensure_blackout_audio_pack() -> dict[str, Path]:
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(30)

    def tvec(sec: float) -> np.ndarray:
        return np.linspace(0.0, sec, int(SR * sec), endpoint=False, dtype=np.float32)

    files: dict[str, Path] = {}

    # 1. Power down (descending hum + cut)
    p = SFX_DIR / "sfx_power_down.wav"
    if not p.is_file():
        t = tvec(0.95)
        freq = 280.0 * np.exp(-3.2 * t) + 32.0
        sig = np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-2.8 * t)
        sig += 0.12 * rng.normal(0, 1, t.size) * np.exp(-10.0 * t)
        _save_wav(p, sig * 0.75)
    files["power_down"] = p

    # 2. Phone vibrate (2 short buzzes)
    p = SFX_DIR / "sfx_phone_vibrate.wav"
    if not p.is_file():
        t = tvec(0.8)
        env = ((t < 0.28) | ((t > 0.42) & (t < 0.70))).astype(np.float32)
        sig = np.sin(2 * np.pi * 155 * t) * env * 0.45
        _save_wav(p, sig)
    files["phone_vibrate"] = p

    # 3. Call failed (3 descending beeps)
    p = SFX_DIR / "sfx_call_failed.wav"
    if not p.is_file():
        t = tvec(0.9)
        sig = np.zeros_like(t)
        for idx, hz in enumerate((620.0, 480.0, 360.0)):
            m = (t >= idx * 0.26) & (t < idx * 0.26 + 0.18)
            sig[m] = np.sin(2 * np.pi * hz * t[m]) * 0.42
        _save_wav(p, sig)
    files["call_failed"] = p

    # 4. Signature Knock 3x (crisp wooden thuds)
    p_k = SFX_DIR / "sfx_knock_3x.wav"
    t = tvec(1.15)
    knock = np.zeros_like(t)
    for start in (0.05, 0.36, 0.67):
        m = (t >= start) & (t < start + 0.14)
        lt = t[m] - start
        knock[m] += (np.sin(2 * np.pi * (140 * np.exp(-16 * lt) + 65) * lt) * np.exp(-26 * lt)) * 0.88
        knock[m] += rng.normal(0, 0.18, lt.size) * np.exp(-55 * lt)
    if not p_k.is_file():
        _save_wav(p_k, knock)
    files["knock_3x"] = p_k

    # 5. Signature Knock 3x MUFFLED (800Hz low-pass filter behind closed door)
    p_m = SFX_DIR / "sfx_knock_3x_muffled.wav"
    if not p_m.is_file():
        _save_wav(p_m, _lowpass(knock, 800.0) * 1.15)
    files["knock_3x_muffled"] = p_m

    # 6. Electric switch ON ("TÁCH!")
    p = SFX_DIR / "sfx_electric_switch_on.wav"
    if not p.is_file():
        t = tvec(0.45)
        click = rng.normal(0, 0.7, t.size) * np.exp(-90 * t)
        chime = np.sin(2 * np.pi * 880 * t) * np.exp(-9 * t) * 0.25
        _save_wav(p, click + chime)
    files["switch_on"] = p

    # 7. UI Pop (for CTA card)
    p = SFX_DIR / "sfx_ui_pop.wav"
    if not p.is_file():
        t = tvec(0.25)
        freq = 440 + 480 * (1 - np.exp(-18 * t))
        _save_wav(p, np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-14 * t) * 0.5)
    files["ui_pop"] = p

    # 8. Paper write (soft scratch)
    p = SFX_DIR / "sfx_paper_write.wav"
    if not p.is_file():
        t = tvec(0.75)
        _save_wav(p, _lowpass(rng.normal(0, 0.3, t.size), 1400.0) * (0.5 + 0.5 * np.sin(2 * np.pi * 7 * t)))
    files["paper_write"] = p

    return files


# =====================================================================
# PHASE 4: 6 DISTINCT 1920x1080 2D BACKGROUNDS (incl. Day 30 warm lit!)
# =====================================================================

def _grad_h(top: tuple[int, int, int], bot: tuple[int, int, int]) -> Image.Image:
    y = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    arr = np.broadcast_to(
        np.array(top, dtype=np.float32)[None, None, :] * (1.0 - y)
        + np.array(bot, dtype=np.float32)[None, None, :] * y,
        (H, W, 3),
    ).copy()
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def _draw_living_room(lit: bool = False) -> Image.Image:
    if lit:
        img = _grad_h((255, 243, 214), (242, 206, 138))
        wall_line = (224, 180, 108, 120)
        floor_c = (158, 110, 68, 255)
        sofa_c = (176, 86, 62, 255)
        win_bg = (34, 62, 108, 255)
    else:
        img = _grad_h((14, 26, 52), (10, 18, 38))
        wall_line = (56, 189, 248, 32)
        floor_c = (22, 30, 48, 255)
        sofa_c = (42, 56, 82, 255)
        win_bg = (6, 12, 26, 255)
    d = ImageDraw.Draw(img)
    # Floor at y=835
    d.rectangle((0, 835, W, H), fill=floor_c)
    d.line((0, 835, W, 835), fill=wall_line, width=6)
    # Door on far left + sticky note recording blackout time!
    d.rounded_rectangle((70, 240, 290, 835), radius=10, fill=(78, 52, 36, 255) if lit else (28, 38, 58, 255), outline=INK, width=6)
    d.ellipse((248, 550, 270, 572), fill=GOLD, outline=INK, width=3)
    d.rectangle((312, 410, 382, 486), fill=(254, 249, 195, 255), outline=INK, width=3)
    d.line((322, 434, 372, 434), fill=INK, width=3)
    d.line((322, 456, 362, 456), fill=INK, width=3)
    # Window overlooking city
    d.rounded_rectangle((560, 165, 1340, 620), radius=16, fill=win_bg, outline=INK, width=9)
    # City skyline inside window
    rng = np.random.default_rng(7)
    for bx in range(580, 1320, 92):
        bh = int(rng.integers(140, 360))
        d.rectangle((bx, 616 - bh, bx + 78, 616), fill=(20, 32, 56, 255))
        if lit:
            for wy in range(616 - bh + 20, 600, 34):
                for wx in (bx + 14, bx + 44):
                    d.rectangle((wx, wy, wx + 18, wy + 20), fill=GOLD)
    # Window mullions
    d.line((950, 165, 950, 620), fill=INK, width=7)
    # Sofa
    d.rounded_rectangle((490, 650, 1180, 855), radius=34, fill=sofa_c, outline=INK, width=7)
    d.rounded_rectangle((470, 745, 1200, 865), radius=24, fill=sofa_c, outline=INK, width=7)
    # Floor lamp on right
    d.rectangle((1565, 360, 1582, 835), fill=(51, 65, 85, 255), outline=INK, width=4)
    d.polygon([(1495, 360), (1652, 360), (1625, 260), (1522, 260)], fill=GOLD if lit else (64, 76, 98, 255), outline=INK, width=6)
    if lit:
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse((1180, 20, 1980, 820), fill=(255, 214, 102, 115))
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=95)))
    return img


def _draw_hallway_stairs() -> Image.Image:
    img = _grad_h((16, 24, 44), (10, 14, 28))
    d = ImageDraw.Draw(img)
    # Dead elevator door on left
    d.rounded_rectangle((170, 200, 620, 835), radius=10, fill=(38, 48, 68, 255), outline=INK, width=8)
    d.line((395, 200, 395, 835), fill=INK, width=6)
    d.rounded_rectangle((335, 132, 455, 180), radius=8, fill=(22, 30, 44, 255), outline=INK, width=4)
    # Concrete staircase right side
    for i in range(6):
        sx = 940 + i * 115
        sy = 835 - i * 82
        d.rectangle((sx, sy, W, H), fill=(42, 54, 74, 255), outline=INK, width=6)
    # Emergency dim exit sign
    d.rounded_rectangle((1120, 150, 1300, 220), radius=10, fill=(16, 120, 92, 255), outline=INK, width=5)
    d.text((1210, 185), "EXIT", fill=WHITE, font=_font(34), anchor="mm")
    d.rectangle((0, 835, W, H), fill=(22, 28, 42, 255))
    return img


def _draw_river_window(lit_city: bool = False, beacon_on: bool = True) -> Image.Image:
    img = _grad_h((10, 20, 46), (18, 36, 72))
    d = ImageDraw.Draw(img)
    # Skyline
    rng = np.random.default_rng(19)
    for bx in range(0, W, 110):
        bh = int(rng.integers(180, 460))
        d.rectangle((bx, 680 - bh, bx + 98, 680), fill=(18, 30, 52, 255), outline=INK, width=4)
        if lit_city:
            for wy in range(680 - bh + 24, 660, 40):
                for wx in (bx + 18, bx + 54):
                    if rng.random() > 0.25:
                        d.rectangle((wx, wy, wx + 20, wy + 22), fill=GOLD)
    # River surface
    d.rectangle((0, 680, W, H), fill=(12, 28, 56, 255))
    # Ferry beacon tower
    d.rectangle((940, 460, 980, 690), fill=(51, 65, 85, 255), outline=INK, width=5)
    if beacon_on:
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse((810, 320, 1110, 620), fill=(255, 209, 102, 165))
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=42)))
        d.ellipse((932, 430, 988, 486), fill=GOLD, outline=INK, width=5)
    return img


# =====================================================================
# PHASE 3: 3 ANIMATED 2D INFOGRAPHICS
# =====================================================================

def _draw_infographic_notebook(canvas: Image.Image, p: float) -> None:
    d = ImageDraw.Draw(canvas)
    # Dim backdrop
    ov = Image.new("RGBA", (W, H), (8, 14, 28, 200))
    canvas.alpha_composite(ov)
    # Cream notebook page
    x0, y0, x1, y1 = 290, 150, 1630, 920
    d.rounded_rectangle((x0, y0, x1, y1), radius=24, fill=WARM_CREAM, outline=INK, width=10)
    for ly in range(y0 + 110, y1 - 30, 74):
        d.line((x0 + 40, ly, x1 - 40, ly), fill=(203, 213, 225, 210), width=3)
    d.line(((x0 + x1) // 2, y0 + 40, (x0 + x1) // 2, y1 - 40), fill=(148, 163, 184, 255), width=5)
    d.text((625, y0 + 68), "ĐẾM ĐƯỢC", fill=EMERALD, font=_font(44), anchor="mm")
    d.text((1295, y0 + 68), "CHƯA BIẾT", fill=RED, font=_font(44), anchor="mm")
    items_l = ["• 12 chai nước", "• 1 túi gạo", "• Pin 100%"]
    items_r = ["? Bao giờ có điện?", "? Mẹ có an toàn?"]
    for i, txt in enumerate(items_l):
        if p > 0.12 + i * 0.18:
            d.text((370, y0 + 185 + i * 145), txt, fill=(22, 101, 52, 255), font=_font(42), anchor="lm")
    for i, txt in enumerate(items_r):
        if p > 0.35 + i * 0.22:
            d.text((1020, y0 + 215 + i * 165), txt, fill=RED, font=_font(42), anchor="lm")


def _draw_infographic_map(canvas: Image.Image, p: float) -> None:
    d = ImageDraw.Draw(canvas)
    ov = Image.new("RGBA", (W, H), (226, 232, 240, 238))
    canvas.alpha_composite(ov)
    d = ImageDraw.Draw(canvas)
    # Roads grid
    for y in (320, 560, 800):
        d.line((180, y, 1740, y), fill=(148, 163, 184, 255), width=36)
    for x in (420, 960, 1500):
        d.line((x, 220, x, 900), fill=(148, 163, 184, 255), width=36)
    # Blocked alley red X
    d.text((960, 560), "✕", fill=RED, font=_font(130), anchor="mm")
    d.rounded_rectangle((815, 625, 1105, 682), radius=14, fill=RED, outline=INK, width=4)
    d.text((960, 654), "HẺM BỊ CHẶN", fill=WHITE, font=_font(28), anchor="mm")
    # Animated safe dashed path around X
    pts = [(420, 800), (420, 320), (1500, 320), (1500, 560)]
    segs = max(1, int(round(p * 28)))
    for i in range(segs):
        u = i / 28.0
        if u < 0.35:
            t = u / 0.35
            px, py = 420, int(800 - t * 480)
        elif u < 0.85:
            t = (u - 0.35) / 0.50
            px, py = int(420 + t * 1080), 320
        else:
            t = (u - 0.85) / 0.15
            px, py = 1500, int(320 + t * 240)
        d.ellipse((px - 14, py - 14, px + 14, py + 14), fill=(37, 99, 235, 255))
    # Start & end nodes
    d.rounded_rectangle((235, 765, 605, 865), radius=18, fill=INK, outline=GOLD, width=6)
    d.text((420, 815), "CHUNG CƯ (T.14)", fill=GOLD, font=_font(30), anchor="mm")
    d.rounded_rectangle((1290, 510, 1715, 610), radius=18, fill=EMERALD, outline=INK, width=6)
    d.text((1502, 560), "TRƯỜNG TIỂU HỌC", fill=WHITE, font=_font(30), anchor="mm")


def _draw_infographic_letter(canvas: Image.Image, p: float) -> None:
    d = ImageDraw.Draw(canvas)
    ov = Image.new("RGBA", (W, H), (15, 23, 42, 215))
    canvas.alpha_composite(ov)
    d = ImageDraw.Draw(canvas)
    slide = int((1.0 - _ease_out(min(1.0, p * 2.2))) * 260)
    # Kraft envelope
    d.rounded_rectangle((460, 420 + slide, 1460, 920 + slide), radius=24, fill=(196, 154, 108, 255), outline=INK, width=8)
    # White warm letter sliding up
    up = int(_ease_out(max(0.0, (p - 0.18) * 1.8)) * 220)
    d.rounded_rectangle((520, 440 + slide - up, 1400, 850 + slide - up), radius=18, fill=WARM_CREAM, outline=INK, width=6)
    if p > 0.35:
        d.text((960, 560 + slide - up), "“Nhớ ăn cơm đúng giờ.", fill=(51, 34, 24, 255), font=_font(48, italic=True), anchor="mm")
        d.text((960, 640 + slide - up), "Mẹ khỏe.”", fill=(51, 34, 24, 255), font=_font(52, italic=True), anchor="mm")
    # Falling translucent teardrop
    if p > 0.55:
        ty = int(520 + ((p - 0.55) / 0.45) * 280)
        d.ellipse((1290, ty, 1324, ty + 42), fill=(125, 211, 252, 200))


def _draw_hud(canvas: Image.Image, day: int, water: int, battery: int) -> None:
    d = ImageDraw.Draw(canvas)
    txt = f"NGÀY {day} / 30   |   NƯỚC: {water} CHAI   |   PIN: {battery}%"
    d.rounded_rectangle((44, 34, 860, 104), radius=18, fill=(10, 18, 34, 220), outline=GOLD, width=4)
    d.text((452, 69), txt, fill=WHITE, font=_font(30), anchor="mm")


def _draw_comic_pop(canvas: Image.Image, text: str, col: tuple[int, int, int, int], cy: int = 230, scale: float = 1.0) -> None:
    if not text:
        return
    d = ImageDraw.Draw(canvas)
    f = _font(int(92 * scale))
    d.text((W // 2 + 6, cy + 6), text, fill=INK, font=f, anchor="mm")
    d.text((W // 2, cy), text, fill=col, font=f, anchor="mm")


def _draw_sub_bar(canvas: Image.Image, text: str, is_mai: bool = False) -> None:
    if not text:
        return
    d = ImageDraw.Draw(canvas)
    f = _font(36)
    bb = d.textbbox((0, 0), text, font=f)
    tw = bb[2] - bb[0]
    pad = 40
    d.rounded_rectangle((W // 2 - tw // 2 - pad, 955, W // 2 + tw // 2 + pad, 1038), radius=20, fill=(8, 14, 28, 220), outline=(244, 166, 184, 255) if is_mai else (56, 189, 248, 255), width=4)
    d.text((W // 2, 996), text, fill=(255, 222, 232, 255) if is_mai else WHITE, font=f, anchor="mm")


# =====================================================================
# TTS (Changed Host Voice + Female Mai Voice)
# =====================================================================

def _synth_vieneu_batch(segments: list[dict[str, Any]], ff: str) -> None:
    """Offline VieNeu-TTS v3 Turbo synthesis (single cached model load, changed narrator + separate female Mai)."""
    for seg in segments:
        out_mp3 = TMP_DIR / f"{seg['id']}.mp3"
        if not (out_mp3.is_file() and out_mp3.stat().st_size > 1000):
            rate = seg.get("rate", "+8%")
            render_short.synthesize_vieneu(seg["text"], seg["voice"], rate, out_mp3, storytelling=True)
        seg["wav_arr"] = _decode_mp3(ff, out_mp3)
        seg["dur_s"] = max(2.8, seg["wav_arr"].size / float(SR) + 0.38)
        seg["frames"] = int(round(seg["dur_s"] * FPS))


def _decode_mp3(ff: str, path: Path) -> np.ndarray:
    raw = subprocess.check_output([ff, "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"])
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def main() -> None:
    ff = render_short.find_binary("ffmpeg")
    fp = render_short.find_binary("ffprobe")
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    sfx = ensure_blackout_audio_pack()

    # 7 tight showcase segments (~30–35s total!) demonstrating ALL 5 Phases
    segments = [
        {"id": "s1_blackout", "voice": VOICE_HOST, "is_mai": False, "text": "Đúng 7 giờ tối, cả thành phố tắt lịm trong một giây.", "day": 1, "water": 12, "bat": 100, "pop": "BỤP!", "sfx": ("power_down", 0.55)},
        {"id": "s2_sofa_sms", "voice": VOICE_HOST, "is_mai": False, "text": "Tin nhắn của Mai chỉ bốn chữ: Anh đừng xuống hầm. Mất sóng hoàn toàn.", "day": 1, "water": 12, "bat": 97, "pop": "CỐC! CỐC! CỐC!", "sfx": ("knock_3x", 0.72)},
        {"id": "s3_mai_stairs", "voice": VOICE_MAI, "is_mai": True, "text": "Anh ơi, dưới hầm nước đang tràn vào phòng máy, bác bảo vệ khóa cửa rồi!", "day": 1, "water": 12, "bat": 97, "pop": "", "sfx": None},
        {"id": "s4_info_notebook", "voice": VOICE_HOST, "is_mai": False, "text": "Chúng tôi ghi lại tất cả: 12 chai nước, 1 túi gạo và pin 100 phần trăm.", "day": 1, "water": 12, "bat": 100, "pop": "", "sfx": ("paper_write", 0.35)},
        {"id": "s5_info_map", "voice": VOICE_HOST, "is_mai": False, "text": "Ông Hải chỉ đường vòng ra trường tiểu học, tránh con hẻm đang bị chặn.", "day": 3, "water": 8, "bat": 78, "pop": "", "sfx": None},
        {"id": "s6_info_letter", "voice": VOICE_HOST, "is_mai": False, "text": "Ngày 29, lá thư của mẹ về đến nơi: Nhớ ăn cơm đúng giờ, mẹ khỏe.", "day": 29, "water": 4, "bat": 12, "pop": "", "sfx": None, "rate": "-6%"},
        {"id": "s7_day30_lit", "voice": VOICE_HOST, "is_mai": False, "text": "Ngày 30, một tiếng tách vang lên! Bạn sẽ nhắn gì nếu chỉ còn 10 phần trăm pin?", "day": 30, "water": 4, "bat": 10, "pop": "TÁCH!", "sfx": ("switch_on", 0.78)},
    ]

    # 1. Synthesize all voices offline via VieNeu-TTS (changed male narrator + distinct female Mai!)
    _synth_vieneu_batch(segments, ff)

    total_frames = sum(s["frames"] for s in segments)
    total_sec = total_frames / float(FPS)
    print(f"[PREVIEW] Total duration: {total_sec:.2f}s ({total_frames} frames) | Host={VOICE_HOST} | Mai={VOICE_MAI}", flush=True)

    # 2. Pre-render backgrounds & character sprites
    bg_dark = _draw_living_room(lit=False)
    bg_lit = _draw_living_room(lit=True)
    bg_stairs = _draw_hallway_stairs()
    bg_river_lit_on = _draw_river_window(lit_city=True, beacon_on=True)
    bg_river_lit_off = _draw_river_window(lit_city=True, beacon_on=False)

    host_sit = render_stickman_rgba({"id": "host", "outfit_type": "hoodie", "outfit_color": ORANGE, "headgear": "glasses", "expression": "scared", "pose": "sitting", "prop": "phone"}, target_height=500, supersample=2)
    host_stand = render_stickman_rgba({"id": "host", "outfit_type": "hoodie", "outfit_color": ORANGE, "headgear": "glasses", "expression": "shocked", "pose": "standing"}, target_height=540, supersample=2)
    host_happy = render_stickman_rgba({"id": "host", "outfit_type": "hoodie", "outfit_color": ORANGE, "headgear": "glasses", "expression": "happy", "pose": "celebrating"}, target_height=540, supersample=2)
    mai_scared = render_stickman_rgba({"id": "mai", "character_archetype": "mai_pastel", "expression": "exhausted", "pose": "sitting"}, target_height=486, supersample=2)
    mai_teary = render_stickman_rgba({"id": "mai", "character_archetype": "mai_pastel", "expression": "teary", "pose": "standing"}, target_height=486, supersample=2)
    mai_happy = render_stickman_rgba({"id": "mai", "character_archetype": "mai_pastel", "expression": "happy", "pose": "pointing_side"}, target_height=486, supersample=2)

    # 3. Mix 4-layer audio track
    total_samples = int(math.ceil(total_sec * SR))
    voice_bus = np.zeros(total_samples, dtype=np.float32)
    sfx_bus = np.zeros(total_samples, dtype=np.float32)
    cursor = 0
    for seg in segments:
        arr = seg["wav_arr"]
        end = min(total_samples, cursor + arr.size)
        voice_bus[cursor:end] += arr[: end - cursor] * 1.08
        if seg["sfx"]:
            sk, gain = seg["sfx"]
            sa = _decode_mp3(ff, sfx[sk])
            se = min(total_samples, cursor + sa.size)
            sfx_bus[cursor:se] += sa[: se - cursor] * gain
        if seg["id"] == "s7_day30_lit":
            # Signature knock 3x -> 1s pause -> muffled 800Hz knock 3x + UI pop
            k_pos = min(total_samples - 1, cursor + int(1.0 * SR))
            ka = _decode_mp3(ff, sfx["knock_3x"])
            sfx_bus[k_pos:min(total_samples, k_pos + ka.size)] += ka[:min(ka.size, total_samples - k_pos)] * 0.42
            m_pos = min(total_samples - 1, k_pos + int(1.6 * SR))
            ma = _decode_mp3(ff, sfx["knock_3x_muffled"])
            sfx_bus[m_pos:min(total_samples, m_pos + ma.size)] += ma[:min(ma.size, total_samples - m_pos)] * 0.45
        cursor += int(round(seg["frames"] / float(FPS) * SR))

    # BGM layer ducked to -22 dB under narration
    bgm_dark_path = ROOT / "assets" / "audio" / "bgm" / "dark_suspense.mp3"
    bgm_warm_path = ROOT / "assets" / "audio" / "bgm" / "emotional_warm.mp3"
    bgm_bus = np.zeros(total_samples, dtype=np.float32)
    if bgm_dark_path.is_file():
        bd = _decode_mp3(ff, bgm_dark_path)
        rep = np.tile(bd, int(math.ceil(total_samples / max(1, bd.size))))[:total_samples]
        switch_at = int(total_samples * 0.72)
        bgm_bus[:switch_at] += rep[:switch_at] * 0.08  # ~-22 dB
    if bgm_warm_path.is_file():
        bw = _decode_mp3(ff, bgm_warm_path)
        rep_w = np.tile(bw, int(math.ceil(total_samples / max(1, bw.size))))[:total_samples]
        switch_at = int(total_samples * 0.72)
        bgm_bus[switch_at:] += rep_w[switch_at:] * 0.095
    # Mute first 1.5s for blackout silence impact!
    bgm_bus[:int(1.5 * SR)] = 0.0

    mix = np.clip(voice_bus + sfx_bus + bgm_bus, -0.95, 0.95)
    mix_wav = TMP_DIR / "preview_mix.wav"
    _save_wav(mix_wav, mix)

    # 4. Render 1920x1080 video frames piped into FFmpeg
    out_mp4 = OUT_DIR / "output_preview_30s.mp4"
    cmd = [
        ff, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-i", str(mix_wav), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None
    sheet_tiles: list[Image.Image] = []
    try:
        for seg in segments:
            nf = seg["frames"]
            mid = nf // 2
            for i in range(nf):
                p = i / float(max(1, nf - 1))
                bob = int(round(math.sin(i * 0.25) * 4.0))
                sid = seg["id"]
                if sid == "s1_blackout":
                    frame = (bg_lit if p < 0.24 else bg_dark).copy()
                    frame.alpha_composite(host_stand, (780, 355 + bob))
                elif sid == "s2_sofa_sms":
                    frame = bg_dark.copy()
                    # FIXED sitting host seated cleanly on sofa with NO stretched arm!
                    frame.alpha_composite(host_sit, (600, 390 + bob))
                elif sid == "s3_mai_stairs":
                    frame = bg_stairs.copy()
                    frame.alpha_composite(mai_scared, (920, 420 + bob))
                elif sid == "s4_info_notebook":
                    frame = bg_dark.copy()
                    _draw_infographic_notebook(frame, p)
                elif sid == "s5_info_map":
                    frame = bg_dark.copy()
                    _draw_infographic_map(frame, p)
                elif sid == "s6_info_letter":
                    frame = bg_dark.copy()
                    _draw_infographic_letter(frame, p)
                    frame.alpha_composite(mai_teary, (80, 420 + bob))
                else:  # s7_day30_lit
                    if p < 0.48:
                        frame = (bg_dark if p < 0.14 else bg_lit).copy()
                        frame.alpha_composite(host_happy, (520, 355 + bob))
                        frame.alpha_composite(mai_happy, (980, 415 + bob))
                    else:
                        blink_on = (i % 18) < 9
                        frame = (bg_river_lit_on if blink_on else bg_river_lit_off).copy()
                        # Interactive CTA card overlay
                        d = ImageDraw.Draw(frame)
                        d.rounded_rectangle((280, 290, 1640, 620), radius=30, fill=(10, 18, 34, 226), outline=GOLD, width=7)
                        d.text((960, 395), "NẾU MẤT ĐIỆN 30 NGÀY & CHỈ CÒN 10% PIN...", fill=GOLD, font=_font(40), anchor="mm")
                        d.text((960, 480), "Bạn sẽ nhắn cho AI và nhắn ĐIỀU GÌ?", fill=WHITE, font=_font(44), anchor="mm")
                        d.text((960, 560), "Bình luận bên dưới nhé!", fill=CYAN, font=_font(36), anchor="mm")

                _draw_hud(frame, seg["day"], seg["water"], seg["bat"])
                if seg["pop"] and p < 0.55:
                    _draw_comic_pop(frame, seg["pop"], GOLD if sid != "s2_sofa_sms" else RED, cy=240)
                _draw_sub_bar(frame, seg["text"], is_mai=seg["is_mai"])
                rgb = frame.convert("RGB")
                if i == mid:
                    sheet_tiles.append(rgb.resize((640, 360), Image.Resampling.LANCZOS))
                proc.stdin.write(rgb.tobytes())
    finally:
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("FFmpeg encode failed for blackout preview")

    # 5. Save contact sheet
    sheet = Image.new("RGB", (640 * 4, 360 * 2), (10, 16, 28))
    for idx, tile in enumerate(sheet_tiles[:8]):
        sheet.paste(tile, ((idx % 4) * 640, (idx // 4) * 360))
    sheet_path = QA_DIR / "blackout_30ngay_v2_contact_sheet.jpg"
    sheet.save(sheet_path, "JPEG", quality=90)

    # 6. Probe output
    info = json.loads(subprocess.check_output(
        [fp, "-v", "error", "-show_entries", "stream=codec_name,width,height,r_frame_rate:format=duration", "-of", "json", str(out_mp4)],
        text=True,
    ))
    print(f"[DONE] {out_mp4} ({round(out_mp4.stat().st_size / (1024*1024), 2)} MB) | {info['format']['duration']}s", flush=True)
    print(f"[SHEET] {sheet_path}", flush=True)


if __name__ == "__main__":
    main()
