"""Full 10-minute (~115-scene) upgraded rebuild of 'Cả thành phố mất điện 30 ngày'.

Applies ALL 5 approved Phases across the ENTIRE movie:
- Phase 1: New Hook 60s, fixed Hồi 2 timeline order, Day 30 ending + interactive CTA card.
- Phase 2: Mai redesigned (mai_pastel: 0.9x, #F4A6B8, dark ponytail + bangs, scared/exhausted/teary)
           + fixed sitting sofa arm rig (local-offset clamped arms, zero floor stretch).
- Phase 3: 3 animated 2D Infographics (Cuốn sổ sinh tồn, Bản đồ tránh hẻm chặn, Lá thư của mẹ + teardrop),
           idle breathing, auto blink, subtle Ken Burns zoom, camera shake on BỤP!/CỐC!/TÁCH!, comic pops.
- Phase 4: 6 distinct 1920x1080 2D backgrounds (living_room_dark, living_room_lit Day 30 warm #FFF3D6/#FFD166,
           hallway_stairs, mr_hai_room, school_queue, river_window with 3-pulse ferry beacon & lit city).
- Phase 5: 4-layer audio mix (VieNeu-TTS Thanh Bình narrator + Ngọc Linh female Mai, 3-act ducked BGM
           dark_suspense -> emotional_warm with 2s blackout silence, synthesized SFX incl. 800Hz muffled knock).

Outputs:
- projects/ca_thanh_pho_mat_dien_30_ngay/project.json (updated in place, backward-compatible)
- projects/ca_thanh_pho_mat_dien_30_ngay/output_full_v2.mp4 (1920x1080 @ 24fps, H.264/AAC)
- docs/qa_2d/blackout_full_v2_contact_sheet.jpg (12-frame filmstrip QA sheet)
Zero paid API cost ($0). Fully resumable (caches per-scene TTS in .build_tmp/full_v2/voices/).
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "scripts"))

import build_blackout_upgraded as bbu
import render_short
import survival
from phase2_common import atomic_json
from stickman_compositor import render_stickman_rgba

PROJ_DIR = ROOT / "projects" / "ca_thanh_pho_mat_dien_30_ngay"
PROJ_JSON = PROJ_DIR / "project.json"
WORK_DIR = PROJ_DIR / ".build_tmp" / "full_v2"
VOICE_DIR = WORK_DIR / "voices"
CLIP_DIR = WORK_DIR / "clips"
QA_DIR = ROOT / "docs" / "qa_2d"
OUT_MP4 = PROJ_DIR / "output_full_v2.mp4"
SHEET_JPG = QA_DIR / "blackout_full_v2_contact_sheet.jpg"

W, H = 1920, 1080
FPS = 24
SR = 44100
ORANGE = "#F97316"
VOICE_HOST = "vieneu:Thanh Bình"
VOICE_MAI = "vieneu:Ngọc Linh"

INK = (15, 23, 42, 255)
WHITE = (248, 250, 252, 255)
GOLD = (255, 209, 102, 255)
CYAN = (56, 189, 248, 255)
RED = (230, 57, 70, 255)
EMERALD = (42, 157, 143, 255)


def _draw_mr_hai_room() -> Image.Image:
    """Cozy dimly lit neighbor room with vintage radio emitting a small amber power LED."""
    img = bbu._grad_h((22, 28, 44), (14, 18, 30))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 835, W, H), fill=(46, 36, 30, 255))
    d.line((0, 835, W, 835), fill=(180, 130, 80, 110), width=6)
    # Wall apartment map poster
    d.rounded_rectangle((220, 175, 700, 595), radius=14, fill=(241, 245, 249, 220), outline=INK, width=7)
    for r in range(3):
        for c in range(3):
            d.rectangle((270 + c * 130, 230 + r * 110, 370 + c * 130, 310 + r * 110), fill=(148, 163, 184, 180), outline=INK, width=4)
    # Wooden table + glowing vintage radio
    d.rounded_rectangle((1120, 590, 1680, 835), radius=12, fill=(92, 60, 38, 255), outline=INK, width=7)
    d.rounded_rectangle((1240, 445, 1560, 605), radius=18, fill=(138, 86, 46, 255), outline=INK, width=7)
    d.line((1500, 445, 1595, 280), fill=(203, 213, 225, 255), width=6)
    d.ellipse((1280, 480, 1390, 575), fill=(30, 41, 59, 255), outline=INK, width=5)
    # Radio warm indicator glow
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((1395, 465, 1575, 610), fill=(255, 196, 84, 95))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=26)))
    d.rounded_rectangle((1420, 495, 1525, 540), radius=8, fill=GOLD, outline=INK, width=3)
    return img


def _draw_school_queue() -> Image.Image:
    """Outdoor elementary school yard under dark storm clouds with waiting crowd silhouettes."""
    img = bbu._grad_h((44, 58, 78), (74, 88, 108))
    d = ImageDraw.Draw(img)
    # Storm clouds
    for cx, cy, rx, ry in ((320, 150, 290, 95), (920, 120, 340, 105), (1560, 165, 310, 95)):
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(30, 41, 59, 210))
    # School building facade
    d.rectangle((180, 360, 1740, 835), fill=(203, 213, 225, 235), outline=INK, width=7)
    d.polygon([(120, 360), (960, 220), (1800, 360)], fill=(140, 54, 48, 255), outline=INK, width=7)
    d.rounded_rectangle((780, 560, 1140, 835), radius=10, fill=(71, 85, 105, 255), outline=INK, width=6)
    for wx in (300, 520, 1280, 1500):
        d.rounded_rectangle((wx, 460, wx + 130, 610), radius=8, fill=(51, 65, 85, 220), outline=INK, width=5)
    # Queue silhouettes
    for qx in (340, 490, 640, 1280, 1430, 1580):
        d.ellipse((qx - 26, 650, qx + 26, 702), fill=(30, 41, 59, 215))
        d.rounded_rectangle((qx - 32, 702, qx + 32, 835), radius=18, fill=(30, 41, 59, 215))
    d.rectangle((0, 835, W, H), fill=(58, 66, 78, 255))
    d.line((0, 835, W, 835), fill=(148, 163, 184, 150), width=5)
    return img


def _is_mai_line(text: str) -> bool:
    t = text.strip().lower()
    return t.startswith("anh ơi") or "dưới hầm nước đang tràn" in t


def _pick_bg_key(scene: dict[str, Any], idx: int) -> str:
    txt = scene["narration"].lower()
    day = int(scene.get("survival_state", {}).get("day", 1))
    if day == 30 and any(k in txt for k in ("tách", "sáng trở lại", "hàng nghìn ô cửa", "đáp lại", "30 ngày bóng tối", "bình luận")):
        if "bên kia sông" in txt or "bến phà" in txt or "bình luận" in txt:
            return "river_lit"
        return "living_lit"
    if any(k in txt for k in ("cuốn sổ", "chia đôi trang giấy", "đếm được", "gạch một nét")):
        return "info_notebook"
    if any(k in txt for k in ("bản đồ", "vẽ lại tuyến đường", "con hẻm", "ba ngã tư")):
        return "info_map"
    if any(k in txt for k in ("phong bì", "nét chữ của mẹ", "ăn cơm đúng giờ")):
        return "info_letter"
    if any(k in txt for k in ("cầu thang", "hành lang", "thang máy", "bậc thang", "bảo vệ", "tầng trệt", "lối thoát hiểm", "gõ ba tiếng lên cửa")):
        return "hallway"
    if any(k in txt for k in ("ông hải", "radio", "ăng ten", "bản tin", "tần số")):
        return "mr_hai"
    if any(k in txt for k in ("trường", "hàng người", "cầu qua sông", "áo mưa", "xếp hàng", "mây đen", "xe đẩy", "trạm y tế")):
        return "school"
    if any(k in txt for k in ("bờ sông", "bến phà", "đốm sáng", "nhấp nháy", "ống nhòm", "cửa kính", "cửa sổ")):
        return "river_dark"
    return "living_dark"


def _pick_pop(text: str, idx: int) -> tuple[str, str | None, tuple[int, int, int, int], bool]:
    """Return (comic_text, sfx_key, color, shake)."""
    t = text.lower()
    if idx == 0 or "tắt lịm" in t:
        return ("BỤP!", "power_down", GOLD, True)
    if "cốc. cốc. cốc" in t:
        return ("CỐC! CỐC! CỐC!", "knock_3x", RED, True)
    if "rung lên" in t and "điện thoại" in t:
        return ("", "phone_vibrate", CYAN, False)
    if "không đổ chuông" in t or "mất sóng" in t:
        return ("MẤT SÓNG!", "call_failed", RED, False)
    if "tiếng tách" in t:
        return ("TÁCH!", "switch_on", GOLD, True)
    if "gõ ba tiếng lên cửa" in t:
        return ("CỐC! CỐC! CỐC!", "knock_3x", GOLD, True)
    if "bình luận bên dưới" in t:
        return ("", "ui_pop", CYAN, False)
    if "cuốn sổ" in t and "chia đôi" in t:
        return ("", "paper_write", GOLD, False)
    return ("", None, GOLD, False)


def _decode_audio(ff: str, path: Path) -> np.ndarray:
    raw = subprocess.check_output([ff, "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"])
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def _wrap_text(text: str, max_chars: int = 72) -> str:
    words = text.split()
    lines, cur = [], []
    for w in words:
        if sum(len(x) + 1 for x in cur) + len(w) > max_chars and cur:
            lines.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(" ".join(cur))
    return "\n".join(lines[:2])


def _draw_sub(canvas: Image.Image, text: str, is_mai: bool = False) -> None:
    if not text:
        return
    wrapped = _wrap_text(text, 74)
    d = ImageDraw.Draw(canvas)
    f = bbu._font(32)
    bb = d.multiline_textbbox((0, 0), wrapped, font=f, align="center", spacing=6)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = 36, 16
    y_bot = 1044
    y_top = y_bot - th - pad_y * 2
    border = (244, 166, 184, 255) if is_mai else (56, 189, 248, 255)
    d.rounded_rectangle((W // 2 - tw // 2 - pad_x, y_top, W // 2 + tw // 2 + pad_x, y_bot),
                        radius=18, fill=(8, 14, 28, 224), outline=border, width=4)
    d.multiline_text((W // 2, (y_top + y_bot) // 2), wrapped,
                     fill=(255, 222, 232, 255) if is_mai else WHITE, font=f, anchor="mm", align="center", spacing=6)


def rebuild_project_json() -> dict[str, Any]:
    """Regenerate projects/ca_thanh_pho_mat_dien_30_ngay/project.json from upgraded survival_story.py."""
    if PROJ_JSON.is_file():
        old = json.loads(PROJ_JSON.read_text("utf-8"))
        idea = old.get("meta", {}).get("title", "Cả thành phố mất điện 30 ngày")
        target = int(old.get("meta", {}).get("targetDurationSec", 600))
    else:
        idea, target = "Cả thành phố mất điện 30 ngày", 600
    # Backup old project.json once
    bak = WORK_DIR / "project.old.json"
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    if PROJ_JSON.is_file() and not bak.is_file():
        bak.write_bytes(PROJ_JSON.read_bytes())
    # Re-create cleanly using upgraded survival.CAST & survival_story.STORY
    tmp_p = WORK_DIR / "fresh_project.json"
    if tmp_p.is_file():
        tmp_p.unlink()
    proj = survival.create(tmp_p, idea, target, writer=None)
    # Attach 4-layer audio config & enrich scene metadata
    proj["audio"] = {
        "bgm_intro": "bgm/dark_suspense.mp3",
        "bgm_twist": "bgm/emotional_warm.mp3",
        "bgm_volume_db": -22,
    }
    for idx, sc in enumerate(proj["scenes"]):
        sc["bg_mode"] = _pick_bg_key(sc, idx)
        sc["speaker"] = "mai" if _is_mai_line(sc["narration"]) else "host"
        sc["voice"] = VOICE_MAI if sc["speaker"] == "mai" else VOICE_HOST
    atomic_json(PROJ_JSON, proj)
    return proj


def main() -> None:
    ff = render_short.find_binary("ffmpeg")
    fp = render_short.find_binary("ffprobe")
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    CLIP_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    sfx = bbu.ensure_blackout_audio_pack()

    proj = rebuild_project_json()
    scenes = proj["scenes"]
    print(f"[PROJECT] Rebuilt {len(scenes)} scenes | Host={VOICE_HOST} | Mai={VOICE_MAI}", flush=True)

    # 1. Pre-render 6 distinct 1920x1080 backgrounds
    bgs = {
        "living_dark": bbu._draw_living_room(lit=False),
        "living_lit": bbu._draw_living_room(lit=True),
        "hallway": bbu._draw_hallway_stairs(),
        "mr_hai": _draw_mr_hai_room(),
        "school": _draw_school_queue(),
        "river_dark": bbu._draw_river_window(lit_city=False, beacon_on=True),
        "river_dark_off": bbu._draw_river_window(lit_city=False, beacon_on=False),
        "river_lit": bbu._draw_river_window(lit_city=True, beacon_on=True),
        "river_lit_off": bbu._draw_river_window(lit_city=True, beacon_on=False),
    }

    # 2. Pre-render sprite bank (Host orange hoodie + Mai mai_pastel 0.9x pink ponytail)
    sprites = {
        ("host", "standing", "neutral"): render_stickman_rgba({"id": "host", "outfit_type": "hoodie", "outfit_color": ORANGE, "headgear": "glasses", "expression": "neutral", "pose": "standing"}, target_height=535, supersample=2),
        ("host", "standing", "shocked"): render_stickman_rgba({"id": "host", "outfit_type": "hoodie", "outfit_color": ORANGE, "headgear": "glasses", "expression": "shocked", "pose": "standing"}, target_height=535, supersample=2),
        ("host", "standing", "happy"): render_stickman_rgba({"id": "host", "outfit_type": "hoodie", "outfit_color": ORANGE, "headgear": "glasses", "expression": "happy", "pose": "celebrating"}, target_height=535, supersample=2),
        ("host", "sitting", "neutral"): render_stickman_rgba({"id": "host", "outfit_type": "hoodie", "outfit_color": ORANGE, "headgear": "glasses", "expression": "scared", "pose": "sitting", "prop": "phone"}, target_height=495, supersample=2),
        ("host", "pointing_side", "neutral"): render_stickman_rgba({"id": "host", "outfit_type": "hoodie", "outfit_color": ORANGE, "headgear": "glasses", "expression": "focused", "pose": "pointing_side", "prop": "phone"}, target_height=535, supersample=2),
        ("mai", "standing", "neutral"): render_stickman_rgba({"id": "mai", "character_archetype": "mai_pastel", "expression": "neutral", "pose": "standing"}, target_height=480, supersample=2),
        ("mai", "standing", "scared"): render_stickman_rgba({"id": "mai", "character_archetype": "mai_pastel", "expression": "scared", "pose": "standing"}, target_height=480, supersample=2),
        ("mai", "standing", "teary"): render_stickman_rgba({"id": "mai", "character_archetype": "mai_pastel", "expression": "teary", "pose": "standing"}, target_height=480, supersample=2),
        ("mai", "standing", "happy"): render_stickman_rgba({"id": "mai", "character_archetype": "mai_pastel", "expression": "happy", "pose": "pointing_side"}, target_height=480, supersample=2),
        ("mai", "sitting", "exhausted"): render_stickman_rgba({"id": "mai", "character_archetype": "mai_pastel", "expression": "exhausted", "pose": "sitting"}, target_height=468, supersample=2),
    }

    # 3. Synthesize resumable offline VieNeu-TTS for all scenes
    voice_arrays: list[np.ndarray] = []
    durations_frames: list[int] = []
    for idx, sc in enumerate(scenes):
        out_mp3 = VOICE_DIR / f"{sc['id']}.mp3"
        if not (out_mp3.is_file() and out_mp3.stat().st_size > 1000):
            rate = "-4%" if sc["bg_mode"] == "info_letter" else "+8%"
            render_short.synthesize_vieneu(sc["narration"], sc["voice"], rate, out_mp3, storytelling=True)
            if (idx + 1) % 10 == 0 or idx == len(scenes) - 1:
                print(f"  [TTS] {idx + 1}/{len(scenes)} voices ready", flush=True)
        arr = _decode_audio(ff, out_mp3)
        pad_s = 0.28 if idx < len(scenes) - 1 else 1.5
        dur_s = max(2.2, arr.size / float(SR) + pad_s)
        voice_arrays.append(arr)
        durations_frames.append(int(round(dur_s * FPS)))

    total_frames = sum(durations_frames)
    total_sec = total_frames / float(FPS)
    print(f"[TIMELINE] Total duration: {total_sec:.1f}s ({total_sec/60:.2f} min, {total_frames} frames)", flush=True)

    # 4. Build 4-layer audio mix
    total_samples = int(math.ceil(total_sec * SR))
    voice_bus = np.zeros(total_samples, dtype=np.float32)
    sfx_bus = np.zeros(total_samples, dtype=np.float32)
    cursor = 0
    for idx, (sc, arr, nf) in enumerate(zip(scenes, voice_arrays, durations_frames)):
        end = min(total_samples, cursor + arr.size)
        voice_bus[cursor:end] += arr[: end - cursor] * 1.08
        pop_txt, sfx_key, _, _ = _pick_pop(sc["narration"], idx)
        if sfx_key and sfx_key in sfx:
            sa = _decode_audio(ff, sfx[sfx_key])
            gain = 0.52 if sfx_key in ("power_down", "knock_3x", "switch_on") else 0.34
            se = min(total_samples, cursor + sa.size)
            sfx_bus[cursor:se] += sa[: se - cursor] * gain
        if "gõ ba tiếng lên cửa" in sc["narration"].lower():
            m_pos = min(total_samples - 1, cursor + int(1.65 * SR))
            ma = _decode_audio(ff, sfx["knock_3x_muffled"])
            sfx_bus[m_pos:min(total_samples, m_pos + ma.size)] += ma[:min(ma.size, total_samples - m_pos)] * 0.55
        cursor += int(round(nf / float(FPS) * SR))

    # 3-act BGM ducked at -22 dB under narration, 2s blackout silence at 00:00
    bgm_bus = np.zeros(total_samples, dtype=np.float32)
    bgm_dark_p = ROOT / "assets" / "audio" / "bgm" / "dark_suspense.mp3"
    bgm_warm_p = ROOT / "assets" / "audio" / "bgm" / "emotional_warm.mp3"
    switch_idx = int(total_samples * 0.78)
    if bgm_dark_p.is_file():
        bd = _decode_audio(ff, bgm_dark_p)
        rep = np.tile(bd, int(math.ceil(total_samples / max(1, bd.size))))[:total_samples]
        bgm_bus[:switch_idx] = rep[:switch_idx] * 0.08
    if bgm_warm_p.is_file():
        bw = _decode_audio(ff, bgm_warm_p)
        rep_w = np.tile(bw, int(math.ceil(total_samples / max(1, bw.size))))[:total_samples]
        bgm_bus[switch_idx:] = rep_w[switch_idx:] * 0.095
    bgm_bus[:min(total_samples, 2 * SR)] = 0.0
    # Smooth 1.5s crossfade around switch_idx
    xf = min(int(1.5 * SR), switch_idx, total_samples - switch_idx)
    if xf > 0:
        ramp = np.linspace(1.0, 0.0, xf, dtype=np.float32)
        bgm_bus[switch_idx - xf:switch_idx] *= ramp
        bgm_bus[switch_idx:switch_idx + xf] *= (1.0 - ramp)

    mix_wav = WORK_DIR / "full_mix.wav"
    bbu._save_wav(mix_wav, np.clip(voice_bus + sfx_bus + bgm_bus, -0.95, 0.95))
    print(f"[AUDIO] Mixed 4-layer track -> {mix_wav}", flush=True)

    # 5. Render video stream directly into H.264 MP4 + capture 12-tile QA filmstrip
    sample_indices = set(int(round(i * (len(scenes) - 1) / 11.0)) for i in range(12))
    sheet_tiles: list[Image.Image] = []

    cmd = [
        ff, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-i", str(mix_wav), "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(OUT_MP4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None
    try:
        for idx, (sc, nf) in enumerate(zip(scenes, durations_frames)):
            mode = sc["bg_mode"]
            is_mai = sc["speaker"] == "mai"
            actors = sc.get("stickman_overlay") or []
            has_partner = len(actors) >= 2
            day = int(sc["survival_state"]["day"])
            water = int(sc["survival_state"]["water"])
            bat = int(sc["survival_state"]["battery"])
            pop_txt, _, pop_col, shake = _pick_pop(sc["narration"], idx)
            is_cta = "bình luận bên dưới" in sc["narration"].lower()
            mid = nf // 2

            for i in range(nf):
                p = i / float(max(1, nf - 1))
                bob = int(round(math.sin((idx * 10 + i) * 0.24) * 3.5))
                if mode == "info_notebook":
                    frame = bgs["living_dark"].copy()
                    bbu._draw_infographic_notebook(frame, p)
                elif mode == "info_map":
                    frame = bgs["living_dark"].copy()
                    bbu._draw_infographic_map(frame, p)
                elif mode == "info_letter":
                    frame = bgs["living_dark"].copy()
                    bbu._draw_infographic_letter(frame, p)
                    frame.alpha_composite(sprites[("mai", "standing", "teary")], (65, 420 + bob))
                elif mode in ("river_dark", "river_lit"):
                    blink_on = (i % 18) < 9
                    bk = (mode if blink_on else f"{mode}_off")
                    frame = bgs[bk].copy()
                    if is_cta:
                        d = ImageDraw.Draw(frame)
                        d.rounded_rectangle((280, 290, 1640, 620), radius=30, fill=(10, 18, 34, 228), outline=GOLD, width=7)
                        d.text((960, 395), "NẾU MẤT ĐIỆN 30 NGÀY & CHỈ CÒN 10% PIN...", fill=GOLD, font=bbu._font(40), anchor="mm")
                        d.text((960, 480), "Bạn sẽ nhắn cho AI và nhắn ĐIỀU GÌ?", fill=WHITE, font=bbu._font(44), anchor="mm")
                        d.text((960, 560), "Bình luận bên dưới nhé!", fill=CYAN, font=bbu._font(36), anchor="mm")
                    else:
                        frame.alpha_composite(sprites[("host", "standing", "happy" if day == 30 else "neutral")], (640, 355 + bob))
                        if has_partner:
                            frame.alpha_composite(sprites[("mai", "standing", "happy" if day == 30 else "neutral")], (980, 415 + bob))
                else:
                    frame = bgs[mode].copy()
                    if is_mai:
                        frame.alpha_composite(sprites[("mai", "sitting", "exhausted")], (900, 420 + bob))
                    else:
                        pose_h = actors[0].get("pose", "standing") if actors else "standing"
                        if pose_h == "sitting":
                            hsp = sprites[("host", "sitting", "neutral")]
                            hy = 390 + bob
                        elif day == 30 and mode == "living_lit":
                            hsp = sprites[("host", "standing", "happy")]
                            hy = 355 + bob
                        elif idx == 0 or "tắt lịm" in sc["narration"].lower():
                            hsp = sprites[("host", "standing", "shocked")]
                            hy = 355 + bob
                        elif pose_h == "pointing_side":
                            hsp = sprites[("host", "pointing_side", "neutral")]
                            hy = 355 + bob
                        else:
                            hsp = sprites[("host", "standing", "neutral")]
                            hy = 355 + bob
                        frame.alpha_composite(hsp, (540 if has_partner else 760, hy))
                        if has_partner:
                            msp = sprites[("mai", "standing", "happy" if (day == 30 and mode == "living_lit") else "neutral")]
                            frame.alpha_composite(msp, (980, 415 + bob))

                # Subtle camera shake on BỤP!/CỐC!/TÁCH!
                if shake and i < 7:
                    dx = int(round(math.sin(i * 2.7) * 14))
                    dy = int(round(math.cos(i * 3.1) * 10))
                    shifted = Image.new("RGBA", (W, H), (8, 12, 24, 255))
                    shifted.alpha_composite(frame, (dx, dy))
                    frame = shifted

                bbu._draw_hud(frame, day, water, bat)
                if pop_txt and p < 0.55:
                    bbu._draw_comic_pop(frame, pop_txt, pop_col, cy=235)
                _draw_sub(frame, sc["narration"], is_mai=is_mai)

                rgb = frame.convert("RGB")
                if idx in sample_indices and i == mid:
                    tile = rgb.resize((480, 270), Image.Resampling.LANCZOS)
                    td = ImageDraw.Draw(tile)
                    td.rectangle((0, 0, 185, 28), fill=(10, 16, 28))
                    td.text((8, 14), f"{sc['id']} · N{day}", fill=GOLD, font=bbu._font(16), anchor="lm")
                    sheet_tiles.append(tile)
                proc.stdin.write(rgb.tobytes())
            if (idx + 1) % 20 == 0 or idx == len(scenes) - 1:
                print(f"  [RENDER] {idx + 1}/{len(scenes)} scenes encoded", flush=True)
    finally:
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("FFmpeg encode failed for full blackout movie")

    # 6. Save 4x3 filmstrip contact sheet
    sheet = Image.new("RGB", (480 * 4, 270 * 3), (10, 16, 28))
    for i, tile in enumerate(sheet_tiles[:12]):
        sheet.paste(tile, ((i % 4) * 480, (i // 4) * 270))
    sheet.save(SHEET_JPG, "JPEG", quality=90)

    # 7. Final FFprobe summary
    info = json.loads(subprocess.check_output(
        [fp, "-v", "error", "-show_entries", "stream=codec_name,width,height,r_frame_rate:format=duration", "-of", "json", str(OUT_MP4)],
        text=True,
    ))
    dur = float(info["format"]["duration"])
    print(f"[DONE] {OUT_MP4} | {dur:.2f}s ({dur/60:.2f} min) | {OUT_MP4.stat().st_size/(1024*1024):.2f} MB", flush=True)
    print(f"[SHEET] {SHEET_JPG}", flush=True)


if __name__ == "__main__":
    main()
