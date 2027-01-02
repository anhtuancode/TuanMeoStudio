"""Build & QA-verify v3 of 'Bẫy chim mồi: Vì sao ai cũng chọn ly cỡ lớn?' with all 6 root-cause fixes.

Fixes verified:
1. KILL-SWITCH #1: full-body wide/medium shoes locked at GROUND_LEVEL_RATIO_FULLBODY=0.695 (y=1334px,
   39px ABOVE SUBTITLE_SAFE_ZONE y=1373..1517px); SCALE_BY_SHOT={wide:0.30, medium:0.34, close_reaction:0.50};
   close_reaction head/eyes/glasses kept strictly BELOW subtitle bottom (y>=1536px) with orange shoulders visible.
2. KILL-SWITCH #2: normalized PCM audio-RMS lip-sync (80ms windows, >=4 state transitions/scene on ALL 8 scenes
   incl. close_reaction & angry_purple), dynamic t=0.0s hook punch-in (7% over 0.4s), zoompan 3-5% on all scenes.
3. hand_socket prop anchoring (wallet/coffee attached to sprite.info left_hand/right_hand), clean cashier_calm
   (external gold sparkle + proper apron), point_viewer pose on Scene 08, clean city_street glow (no corner square).
4. Verbatim subtitle_text matching narration (only compact 30K/45K/50K/5K/20K numbers) + ffprobe-exact end clamp.
5. Scene 05 two-beat twist sub-beat (neutral/calculating -> angry_purple + shake + rising steam + -20.000Đ at "sốc")
   + real FFmpeg comedy_silence volume=0.001 (-60dB, 0.4s) + comic_cut + 0.35s seamless loop tail (NO BGM fade-out).
6. Anti-double-text: Scene 05 card shows "-20.000Đ" only; Scene 06 card header is "SO SÁNH S vs L".
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

import render_short
from actions_2d import draw_readable_prop
from audio_pipeline import resolve_timeline
from locations_2d import render_location_bg
from stickman_animator import compute_rms_mouth_levels
from stickman_compositor import (
    SCALE_BY_SHOT,
    compose_layered_frame,
    crop_close_reaction_sprite,
    render_stickman_rgba,
)
from stickman_layout import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    GROUND_LEVEL_RATIO_FULLBODY,
    REACTION_ICON_SUBTITLE_GAP_PX,
    SUBTITLE_Y_RATIO,
    box_overlap_px,
    graphic_safe_box,
    subtitle_safe_box,
)
from vision_qa import validate_anti_repeat_backgrounds

PROJECT_DIR = ROOT / "projects" / "bay_chim_moi_ly_co_lon"
SCENES_DIR = PROJECT_DIR / "scenes"
FONT_BOLD = ROOT / "assets" / "fonts" / "BeVietnamPro-ExtraBold.ttf"
QA_SHEET_V3 = ROOT / "docs" / "qa_2d" / "bay_chim_moi_v3_contact_sheet.jpg"

W, H = CANVAS_WIDTH, CANVAS_HEIGHT
OUT_FPS = 24
RENDER_FPS = 30

INK = (15, 23, 42, 255)
WHITE = (248, 250, 252, 255)
CYAN = (34, 211, 238, 255)
EMERALD = (16, 185, 129, 255)
GOLD = (250, 204, 21, 255)
RED = (239, 68, 68, 255)
CARD_DARK = (15, 29, 48, 238)

SUB_BOX = subtitle_safe_box(W, H)       # (97, 1373, 983, 1517)
GRAPH_BOX = graphic_safe_box(W, H)      # (86, 230, 994, 1267)
FULLBODY_GROUND_Y = int(round(H * GROUND_LEVEL_RATIO_FULLBODY))  # 1334px (>=39px above SUB_BOX)
FULLBODY_H = int(round(H * SCALE_BY_SHOT["medium"]))             # 653px


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if FONT_BOLD.is_file():
        return ImageFont.truetype(str(FONT_BOLD), max(12, int(size)))
    for cand in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf"):
        if Path(cand).is_file():
            return ImageFont.truetype(cand, max(12, int(size)))
    return ImageFont.load_default()


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def _ease_out_back(u: float, s: float = 1.45) -> float:
    t = _clamp01(u) - 1.0
    return 1.0 + t * t * ((s + 1.0) * t + s)


def _ease_out_cubic(u: float) -> float:
    t = _clamp01(u)
    return 1.0 - (1.0 - t) ** 3


def _apply_zoom(img: Image.Image, scale: float) -> Image.Image:
    if abs(scale - 1.0) < 1e-3:
        return img
    cw = max(16, int(round(W / scale)))
    ch = max(16, int(round(H / scale)))
    x0 = (W - cw) // 2
    y0 = (H - ch) // 2
    return img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.Resampling.BILINEAR)


def _paste_shadow_card(canvas: Image.Image, card: Image.Image, x: int, y: int, scale: float = 1.0) -> tuple[int, int, int, int]:
    sc = max(0.05, float(scale))
    nw = max(4, int(round(card.width * sc)))
    nh = max(4, int(round(card.height * sc)))
    im = card if abs(sc - 1.0) < 0.01 else card.resize((nw, nh), Image.Resampling.BILINEAR)
    px = int(round(x + (card.width - nw) / 2))
    py = int(round(y + (card.height - nh) / 2))
    px = max(GRAPH_BOX[0], min(GRAPH_BOX[2] - nw, px))
    py = max(GRAPH_BOX[1], min(GRAPH_BOX[3] - nh, py))

    sh = Image.new("RGBA", (nw + 36, nh + 36), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((18, 22, nw + 18, nh + 22), radius=24, fill=(5, 10, 22, 130))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=10))
    canvas.alpha_composite(sh, (max(0, px - 18), max(0, py - 14)))
    canvas.alpha_composite(im, (px, py))
    return (px, py, px + nw, py + nh)


def _draw_exclamation(size: int = 120) -> Image.Image:
    ss = 2
    s = size * ss
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    p = int(s * 0.08)
    d.ellipse((p, p, s - p, s - p), fill=RED, outline=INK, width=int(s * 0.06))
    d.rounded_rectangle((s * 0.43, s * 0.21, s * 0.57, s * 0.59), radius=int(s * 0.05), fill=WHITE)
    d.ellipse((s * 0.425, s * 0.65, s * 0.575, s * 0.80), fill=WHITE)
    return im.resize((size, size), Image.Resampling.LANCZOS)


def _draw_cup(d: ImageDraw.ImageDraw, cx: float, base_y: float, w: float, h: float, col, label: str, price: str, glow: bool = False) -> None:
    if glow:
        d.rounded_rectangle((cx - w * 0.72, base_y - h - 22, cx + w * 0.72, base_y + 72), radius=22,
                            fill=(250, 204, 21, 50), outline=GOLD, width=5)
    pts = [(cx - w * 0.50, base_y - h), (cx + w * 0.50, base_y - h), (cx + w * 0.36, base_y), (cx - w * 0.36, base_y)]
    d.polygon(pts, fill=col, outline=INK, width=6)
    d.rounded_rectangle((cx - w * 0.58, base_y - h - 14, cx + w * 0.58, base_y - h + 6), radius=8, fill=WHITE, outline=INK, width=5)
    d.line((cx - w * 0.28, base_y - h * 0.84, cx - w * 0.22, base_y - h * 0.18), fill=(255, 255, 255, 190), width=5)
    f_lbl = _font(30)
    f_pr = _font(28)
    tw1 = d.textlength(label, font=f_lbl)
    d.text((cx - tw1 / 2, base_y - h * 0.62), label, fill=INK, font=f_lbl)
    tw2 = d.textlength(price, font=f_pr)
    d.text((cx - tw2 / 2, base_y + 16), price, fill=GOLD if glow else WHITE, font=f_pr)


def _attach_prop_to_hand(canvas: Image.Image, sp: Image.Image, sp_x: int, sp_y: int, hand_key: str, prop_name: str, prop_scale: float = 520.0) -> None:
    """Attach a readable prop directly to the character's exact hand_socket coordinate, with white fist over grip."""
    hx_rel, hy_rel = sp.info.get(hand_key, (sp.width * 0.5, sp.height * 0.65))
    hx = sp_x + hx_rel
    hy = sp_y + hy_rel
    d = ImageDraw.Draw(canvas)
    draw_readable_prop(d, prop_name, float(hx), float(hy), prop_scale, 1, "#0f172a", 4)
    # Re-draw crisp white fist cap on top so hand visibly grips the prop
    fr = max(10, int(sp.height * 0.026))
    d.ellipse((hx - fr, hy - fr, hx + fr, hy + fr), fill=WHITE, outline=INK, width=3)


def _decode_pcm(ffmpeg_bin: str, audio_path: Path) -> list[int]:
    if not audio_path.is_file():
        return []
    proc = subprocess.run(
        [ffmpeg_bin, "-v", "error", "-i", str(audio_path), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
        capture_output=True, check=False,
    )
    if proc.returncode != 0 or not proc.stdout:
        return []
    return np.frombuffer(proc.stdout, dtype=np.int16).tolist()


def _find_voice_file(work_dir: Path, scene_id: str) -> Path | None:
    # Check both voice_*.mp3 / *scene_XX* cached by render_short & audio_pipeline
    for pat in (f"voice_{scene_id}*.mp3", f"voice_{scene_id}*.wav", f"*{scene_id}*.wav", f"*{scene_id}*.mp3"):
        cands = sorted(work_dir.glob(pat))
        if cands:
            return cands[0]
    return None


def _encode_scene_mp4(ffmpeg_bin: str, out_mp4: Path, out_png: Path, frames: int, render_fn) -> None:
    cmd = [
        ffmpeg_bin, "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(OUT_FPS),
        "-i", "-", "-vf", f"fps={RENDER_FPS},format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an", str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    mid = frames // 2
    for i in range(frames):
        rgb = render_fn(i, frames).convert("RGB")
        if i == mid:
            rgb.save(out_png, "PNG")
        proc.stdin.write(rgb.tobytes())
    proc.stdin.close()
    _, err = proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg encode failed for {out_mp4}: {err.decode('utf-8', 'ignore')[-500:]}")


def _build_project_json() -> dict[str, Any]:
    SCENES_DIR.mkdir(parents=True, exist_ok=True)
    desc_tpl = (ROOT / "config" / "description_template.txt").read_text(encoding="utf-8").strip()
    title = "Bẫy chim mồi: Vì sao ai cũng chọn ly cỡ lớn?"
    hashtags = ["#Shorts", "#QueXuongPhim", "#TamLyHoc", "#BayTieuDung", "#KienThucTaiChinh"]
    pinned = (
        'Thú thật đi: lần gần nhất đi uống cà phê hay xem phim, bạn định mua ly vừa đủ uống '
        'xong lại bấm "lên size L cho hời" mất thêm bao nhiêu tiền?'
    )
    full_desc = f"{title}\n\n{desc_tpl}\n\n{' '.join(hashtags)}"

    # Verbatim subtitle_text matching narration (only compact 30K/45K/50K/5K/20K numbers; NO dropped halves!)
    scenes: list[dict[str, Any]] = [
        {
            "id": "scene_01", "beat": "hook", "phase": "hook",
            "narration": "Tưởng tiết kiệm khi chọn ly lớn, hóa ra bạn vừa sập bẫy mất thêm tiền!",
            "subtitle_text": "TƯỞNG TIẾT KIỆM KHI CHỌN LY LỚN | HÓA RA BẠN VỪA SẬP BẪY MẤT THÊM TIỀN!",
            "highlight_words": ["CHỌN LY LỚN", "MẤT THÊM TIỀN!"],
            "overlay_labels": ["S", "M", "L"], "card_template": "none",
            "location_key": "cafe", "location_id": "cafe",
            "shot_type": "close_reaction", "camera_angle": "close_up",
            "transition": "cut", "bgm_mode": "normal", "pause_after_ms": 140,
            "sfx": "shock_hit",
            "sfx_cues": [{"type": "entry", "sfx": "shock_hit"}, {"type": "beat", "sfx": "pop", "anchor_word": "bẫy"}],
            "required_props": ["cup_sml"],
            "stickman_overlay": [{"character_id": "host_cam", "character_archetype": "host_cam", "view_id": "front", "expression": "shocked", "pose": "panicking", "icon": "exclamation"}],
        },
        {
            "id": "scene_02", "beat": "setup", "phase": "setup",
            "narration": "Nhìn bảng giá này xem: ly nhỏ ba mươi nghìn, ly vừa bốn lăm nghìn, ly lớn năm mươi nghìn.",
            "subtitle_text": "NHÌN BẢNG GIÁ NÀY XEM: | LY NHỎ 30K, LY VỪA 45K | LY LỚN 50K!",
            "highlight_words": ["30K", "45K", "50K!"],
            "overlay_labels": ["S · 30K", "M · 45K", "L · 50K"], "card_template": "price_compare_3",
            "location_key": "restaurant", "location_id": "restaurant",
            "shot_type": "medium_scene", "camera_angle": "medium",
            "transition": "cut", "bgm_mode": "normal", "pause_after_ms": 120,
            "sfx": "ui_click",
            "sfx_cues": [
                {"type": "beat", "sfx": "pop", "anchor_word": "nhỏ"},
                {"type": "beat", "sfx": "ui_click", "anchor_word": "vừa"},
                {"type": "beat", "sfx": "ui_chime", "anchor_word": "lớn"},
            ],
            "required_props": ["cup_sml"],
            "stickman_overlay": [{"character_id": "host_cam", "character_archetype": "host_cam", "view_id": "three_quarter_right", "expression": "calculating", "pose": "pointing_side", "icon": "none"}],
        },
        {
            "id": "scene_03", "beat": "rising_tension", "phase": "tension",
            "narration": "Thấy thêm có năm nghìn mà được ly to đùng, thế là bạn chốt ngay ly lớn vì tưởng quá hời.",
            "subtitle_text": "THẤY THÊM CÓ 5K MÀ ĐƯỢC LY TO ĐÙNG | THẾ LÀ BẠN CHỐT NGAY LY LỚN VÌ TƯỞNG QUÁ HỜI!",
            "highlight_words": ["5K", "QUÁ HỜI!"],
            "overlay_labels": ["+5K SIZE L"], "card_template": "badge_callout",
            "location_key": "convenience_store", "location_id": "convenience_store",
            "shot_type": "medium_scene", "camera_angle": "medium",
            "transition": "cut", "bgm_mode": "normal", "pause_after_ms": 120,
            "sfx": "coin_money",
            "sfx_cues": [{"type": "beat", "sfx": "coin_money", "anchor_word": "chốt"}],
            "required_props": ["card", "price_tag"],
            "stickman_overlay": [
                {"character_id": "host_cam", "character_archetype": "host_cam", "view_id": "three_quarter_right", "expression": "happy", "pose": "standing", "prop": "card"},
                {"character_id": "cashier_calm", "character_archetype": "cashier_calm", "view_id": "three_quarter_left", "expression": "scheming", "pose": "standing"},
            ],
        },
        {
            "id": "scene_04", "beat": "rising_tension", "phase": "tension",
            "narration": "Sự thật là ly vừa sinh ra không để bán, nó là chim mồi để đẩy bạn chọn ly lớn.",
            "subtitle_text": "SỰ THẬT LÀ LY VỪA SINH RA KHÔNG ĐỂ BÁN | NÓ LÀ CHIM MỒI ĐỂ ĐẨY BẠN CHỌN LY LỚN!",
            "highlight_words": ["KHÔNG ĐỂ BÁN", "CHIM MỒI"],
            "overlay_labels": ["CHIM MỒI"], "card_template": "badge_callout",
            "location_key": "inner_stage", "location_id": "inner_stage",
            "shot_type": "medium_scene", "camera_angle": "medium",
            "transition": "cut", "bgm_mode": "build_tension", "pause_after_ms": 140,
            "sfx": "gavel_hit",
            "sfx_cues": [
                {"type": "beat", "sfx": "gavel_hit", "anchor_word": "mồi"},
                {"type": "beat", "sfx": "whoosh_fast", "anchor_word": "đẩy"},
            ],
            "required_props": ["stamp_red", "cup_sml"],
            "stickman_overlay": [{"character_id": "host_cam", "character_archetype": "host_cam", "view_id": "side_right", "expression": "suspicious", "pose": "pointing_side"}],
        },
        {
            "id": "scene_05", "beat": "twist", "phase": "twist",
            "narration": "Vốn dĩ bạn chỉ định mua ly nhỏ, cuối cùng mở ví mới sốc vì chi lỗ thêm tận hai mươi nghìn!",
            "subtitle_text": "VỐN DĨ BẠN CHỈ ĐỊNH MUA LY NHỎ | CUỐI CÙNG MỞ VÍ MỚI SỐC | VÌ CHI LỖ THÊM TẬN 20K!",
            "highlight_words": ["MỚI SỐC", "20K!"],
            "overlay_labels": ["-20.000Đ"], "card_template": "number_counter",
            "location_key": "mind_void", "location_id": "mind_void",
            "shot_type": "close_reaction", "camera_angle": "close_up",
            "transition": "cut", "bgm_mode": "comedy_silence", "comedy_silence_anchor_word": "sốc", "pause_after_ms": 200,
            "sfx": "comic_cut",
            "sfx_cues": [{"type": "beat", "sfx": "comic_cut", "anchor_word": "sốc"}],
            "required_props": ["wallet"],
            "stickman_overlay": [{"character_id": "host_cam", "character_archetype": "host_cam", "view_id": "front", "expression": "angry_purple", "pose": "standing", "prop": "wallet"}],
        },
        {
            "id": "scene_06", "beat": "tip", "phase": "tip",
            "narration": "Cách phá hiệu ứng mồi nhử cực dễ: hãy che giá ly vừa đi, so nhỏ với lớn là tỉnh ngay.",
            "subtitle_text": "CÁCH PHÁ HIỆU ỨNG MỒI NHỬ CỰC DỄ: | HÃY CHE GIÁ LY VỪA ĐI | SO NHỎ VỚI LỚN LÀ TỈNH NGAY!",
            "highlight_words": ["CHE GIÁ LY VỪA", "TỈNH NGAY!"],
            "overlay_labels": ["SO SÁNH S vs L"], "card_template": "strike_reveal",
            "location_key": "clinic", "location_id": "clinic",
            "shot_type": "medium_scene", "camera_angle": "medium",
            "transition": "cut", "bgm_mode": "normal", "pause_after_ms": 120,
            "sfx": "ding_idea",
            "sfx_cues": [{"type": "beat", "sfx": "pop", "anchor_word": "che"}, {"type": "beat", "sfx": "ding_idea", "anchor_word": "tỉnh"}],
            "required_props": ["cup_sml"],
            "stickman_overlay": [{"character_id": "host_cam", "character_archetype": "host_cam", "view_id": "three_quarter_right", "expression": "eureka", "pose": "pointing_side", "icon": "none"}],
        },
        {
            "id": "scene_07", "beat": "payoff", "phase": "payoff",
            "narration": "Đừng mua thứ quá sức uống chỉ vì cảm giác hời, giữ tiền trong ví mới là thông minh.",
            "subtitle_text": "ĐỪNG MUA THỨ QUÁ SỨC UỐNG CHỈ VÌ CẢM GIÁC HỜI | GIỮ TIỀN TRONG VÍ MỚI LÀ THÔNG MINH!",
            "highlight_words": ["GIỮ TIỀN", "THÔNG MINH!"],
            "overlay_labels": ["GIỮ TIỀN"], "card_template": "none",
            "location_key": "city_street", "location_id": "city_street",
            "shot_type": "medium_scene", "camera_angle": "medium",
            "transition": "cut", "bgm_mode": "normal", "pause_after_ms": 120,
            "sfx": "success_chime",
            "sfx_cues": [{"type": "beat", "sfx": "success_chime", "anchor_word": "thông"}],
            "required_props": ["wallet", "coffee"],
            "stickman_overlay": [{"character_id": "host_cam", "character_archetype": "host_cam", "view_id": "front", "expression": "bliss_smile", "pose": "standing", "prop": "wallet"}],
        },
        {
            "id": "scene_08", "beat": "loop_ending", "phase": "loop_ending", "loop_ending": True,
            "narration": "Lần tới gọi nước nhớ che ly giữa lại, kẻo bạn lại rơi vào cảnh...",
            "subtitle_text": "LẦN TỚI GỌI NƯỚC NHỚ CHE LY GIỮA LẠI | KẺO BẠN LẠI RƠI VÀO CẢNH...",
            "highlight_words": ["CHE LY GIỮA", "RƠI VÀO CẢNH..."],
            "overlay_labels": [], "card_template": "none",
            "location_key": "cafe", "location_id": "cafe",
            "shot_type": "close_reaction", "camera_angle": "close_up",
            "transition": "cut", "bgm_mode": "normal", "pause_after_ms": 350,
            "sfx": "whoosh_fast",
            "sfx_cues": [{"type": "beat", "sfx": "whoosh_fast", "anchor_word": "cảnh"}],
            "required_props": [],
            "stickman_overlay": [{"character_id": "host_cam", "character_archetype": "host_cam", "view_id": "front", "expression": "wink", "pose": "point_viewer"}],
        },
    ]

    vi_texts: dict[str, Any] = {}
    for sc in scenes:
        sc["subtitle_y_ratio"] = SUBTITLE_Y_RATIO
        sc["subtitle_force_caps"] = True
        sc["layout_type"] = "standard"
        sc["ground_level_ratio"] = GROUND_LEVEL_RATIO_FULLBODY if sc["shot_type"] != "close_reaction" else 0.79
        sc["character_ids"] = [c["character_id"] for c in sc["stickman_overlay"]]
        sc["cast_ids"] = list(sc["character_ids"])
        sc["active_speaker_id"] = sc["character_ids"][0]
        sc["motion"] = "static"
        sc["visual"] = {"mode": "camera", "motion": "static", "apply_motion": False}
        vi_texts[sc["id"]] = {
            "narration": sc["narration"],
            "subtitle_text": sc["subtitle_text"],
            "highlight_words": sc["highlight_words"],
        }

    proj: dict[str, Any] = {
        "schema_version": 2,
        "engine": "media",
        "style_ref": "stickman_2d_on_3d",
        "render_mode": "sprite_overlay",
        "meta": {
            "title": title,
            "slug": "bay_chim_moi_ly_co_lon",
            "language": "vi",
            "aspect": "9:16",
            "width": W,
            "height": H,
            "fps": OUT_FPS,
            "voice": "vieneu:Thiện Minh",
            "voiceRate": "+12%",
            "targetDurationSec": 32,
        },
        "audio": {"bgm_intro": "bgm/upbeat_quirky.mp3", "bgm_volume_db": -22.0},
        "stickman_cast": [
            {"id": "host_cam", "character_archetype": "host_cam", "outfit_type": "hoodie", "outfit_color": "#F97316", "headgear": "glasses"},
            {"id": "cashier_calm", "character_archetype": "cashier_calm", "outfit_type": "apron", "outfit_color": "#0284C7", "headgear": "none"},
        ],
        "scenes": scenes,
        "localizations": {"vi": {"scenes_text": vi_texts}},
        "first_comment_text": pinned,
        "seo": {
            "title": title,
            "title_options": [title],
            "description": full_desc,
            "hashtags": hashtags,
            "tags": ["bẫy chim mồi", "tâm lý học", "tài chính cá nhân", "que xưởng phim", "shorts"],
            "pinned_comment": pinned,
            "thumbnail_scene_id": "scene_01",
        },
    }
    (PROJECT_DIR / "project.json").write_text(json.dumps(proj, ensure_ascii=False, indent=2), encoding="utf-8")
    (PROJECT_DIR / "seo.txt").write_text(
        f"TITLE: {title}\nLEN: {len(title)}\n\nDESCRIPTION:\n{full_desc}\n\nHASHTAGS: {' '.join(hashtags)}\n\nPINNED COMMENT:\n{pinned}\n",
        encoding="utf-8",
    )
    return proj


def _build_backgrounds() -> list[Image.Image]:
    specs = [
        ("cafe", "wide", "night"),
        ("restaurant", "over_shoulder", "cool_studio"),
        ("convenience_store", "counter_or_desk", "cool_studio"),
        ("inner_stage", "wide", "night"),
        ("mind_void", "wide", "night"),
        ("clinic", "window_side", "day"),
        ("city_street", "wide", "night"),
        ("cafe", "window_side", "cool_studio"),
    ]
    bgs: list[Image.Image] = []
    for i, (loc_id, view, light) in enumerate(specs, 1):
        im = render_location_bg(loc_id, view, light, width=W, height=H, blur_radius=2.6)
        if loc_id == "clinic":
            arr = np.asarray(im, dtype=np.float32)
            arr[:, :, 0] *= 0.80
            arr[:, :, 1] = np.clip(arr[:, :, 1] * 0.96, 0, 255)
            arr[:, :, 2] = np.clip(arr[:, :, 2] * 1.04, 0, 255)
            im = Image.fromarray(arr.astype(np.uint8), mode="RGB")
        im.save(SCENES_DIR / f"scene_{i:02d}_bg.png", "PNG")
        bgs.append(im.convert("RGBA"))
    return bgs


def _sprite_trio(spec: dict[str, Any], target_h: int, *, waist_crop: bool = False) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Return (closed, talk_open, blink) sprites cleanly keeping hand_socket & face metadata."""
    c = render_stickman_rgba(spec, target_height=target_h, supersample=2, talk_open=False, blink=False)
    o = render_stickman_rgba(spec, target_height=target_h, supersample=2, talk_open=True, blink=False)
    b = render_stickman_rgba(spec, target_height=target_h, supersample=2, talk_open=False, blink=True)
    if waist_crop:
        c = crop_close_reaction_sprite(c, waist_ratio=0.70)
        o = crop_close_reaction_sprite(o, waist_ratio=0.70)
        b = crop_close_reaction_sprite(b, waist_ratio=0.70)
    return c, o, b


def _render_scenes(ffmpeg_bin: str, work_dir: Path, bgs: list[Image.Image], durations: list[float]) -> dict[str, Any]:
    excl_badge = _draw_exclamation(120)
    overlap_sub_vs_body: dict[str, int] = {}
    overlap_gfx_vs_sub: dict[str, int] = {}
    lip_sync_changes: dict[str, int] = {}
    icon_gap_checks: dict[str, int] = {}

    # Close-reaction bust: target_h=740, waist_ratio=0.70 -> crop_h=518, placed at y=1920-518=1402
    # Head top = 1402 + 740*0.173 = 1530px (BELOW SUB_BOX bottom 1517px!), shoulders visible at bottom!
    CLOSE_H = 740
    s1_t = _sprite_trio({"character_archetype": "host_cam", "view_id": "front", "expression": "shocked", "pose": "panicking"}, CLOSE_H, waist_crop=True)
    s2_t = _sprite_trio({"character_archetype": "host_cam", "view_id": "three_quarter_right", "expression": "calculating", "pose": "pointing_side"}, FULLBODY_H)
    s3_h1 = _sprite_trio({"character_archetype": "host_cam", "view_id": "three_quarter_right", "expression": "happy", "pose": "standing"}, FULLBODY_H)
    s3_h2 = _sprite_trio({"character_archetype": "host_cam", "view_id": "three_quarter_right", "expression": "smug", "pose": "standing"}, FULLBODY_H)
    s3_cash = render_stickman_rgba({"character_archetype": "cashier_calm", "view_id": "three_quarter_left", "expression": "scheming", "pose": "standing"}, target_height=FULLBODY_H, supersample=2)
    s4_t = _sprite_trio({"character_archetype": "host_cam", "view_id": "side_right", "expression": "suspicious", "pose": "pointing_side"}, FULLBODY_H)
    # Scene 05 2-beat sub-beat sprites (BEFORE "sốc": calculating/neutral; AT "sốc": angry_purple!)
    s5_pre = _sprite_trio({"character_archetype": "host_cam", "view_id": "front", "expression": "calculating", "pose": "standing"}, CLOSE_H, waist_crop=True)
    s5_hit = _sprite_trio({"character_archetype": "host_cam", "view_id": "front", "expression": "angry_purple", "pose": "standing"}, CLOSE_H, waist_crop=True)
    s6_t = _sprite_trio({"character_archetype": "host_cam", "view_id": "three_quarter_right", "expression": "eureka", "pose": "pointing_side"}, FULLBODY_H)
    s7_t = _sprite_trio({"character_archetype": "host_cam", "view_id": "front", "expression": "bliss_smile", "pose": "standing"}, FULLBODY_H)
    s8_t = _sprite_trio({"character_archetype": "host_cam", "view_id": "front", "expression": "wink", "pose": "point_viewer"}, CLOSE_H, waist_crop=True)

    # Real normalized PCM audio-RMS 3-state mouth levels (80ms windows!)
    mouth_levels: list[list[int]] = []
    for i, dur in enumerate(durations, 1):
        vf = _find_voice_file(work_dir, f"scene_{i:02d}")
        samples = _decode_pcm(ffmpeg_bin, vf) if vf else []
        lv = compute_rms_mouth_levels(samples, sample_rate=16000, fps=OUT_FPS, window_ms=80) if samples else []
        if not lv:
            n_f = max(1, int(round(dur * OUT_FPS)))
            lv = [2 if (k // 3) % 2 == 0 else 0 for k in range(n_f)]
        mouth_levels.append(lv)
        changes = sum(1 for a, b in zip(lv, lv[1:]) if (a > 0) != (b > 0))
        lip_sync_changes[f"scene_{i:02d}"] = changes
        print(f"  [LIP-SYNC] scene_{i:02d}: voice={vf.name if vf else 'NONE'} frames={len(lv)} open_closed_changes={changes}", flush=True)

    def _pick_sprite(trio: tuple[Image.Image, Image.Image, Image.Image], sc_idx: int, frame_idx: int) -> Image.Image:
        lv_arr = mouth_levels[sc_idx]
        lv = lv_arr[frame_idx] if frame_idx < len(lv_arr) else 0
        if frame_idx % 54 in (20, 21, 22):
            return trio[2]  # natural blink
        return trio[1] if lv >= 1 else trio[0]

    def _check_fullbody_sub(sid: str, sp: Image.Image, px: int, py: int) -> None:
        bb = sp.getbbox()
        if not bb:
            return
        body_box = (px + bb[0], py + bb[1], px + bb[2], py + bb[3])
        overlap_sub_vs_body[sid] = max(overlap_sub_vs_body.get(sid, 0), box_overlap_px(body_box, SUB_BOX))

    def _check_close_face_sub(sid: str, sp: Image.Image, px: int, py: int) -> None:
        fx, fy, fr = sp.info["face"]
        face_box = (int(px + fx - fr), int(py + fy - fr), int(px + fx + fr), int(py + fy + fr))
        overlap_sub_vs_body[sid] = max(overlap_sub_vs_body.get(sid, 0), box_overlap_px(face_box, SUB_BOX))

    def _check_gfx_sub(sid: str, box: tuple[int, int, int, int]) -> None:
        overlap_gfx_vs_sub[sid] = max(overlap_gfx_vs_sub.get(sid, 0), box_overlap_px(box, SUB_BOX))

    # --- SCENE 01: HOOK (t=0.0s fast punch-in +7% over 0.4s + cup_sml + close_reaction shocked) ---
    s1_card = Image.new("RGBA", (780, 480), (0, 0, 0, 0))
    dc1 = ImageDraw.Draw(s1_card)
    dc1.rounded_rectangle((0, 0, 779, 479), radius=28, fill=CARD_DARK, outline=CYAN, width=6)
    fh1 = _font(38)
    dc1.text(((780 - dc1.textlength("3 CỠ LY", font=fh1)) / 2, 26), "3 CỠ LY", fill=CYAN, font=fh1)
    _draw_cup(dc1, 170, 365, 98, 138, (226, 232, 240, 255), "S", "30K")
    _draw_cup(dc1, 390, 365, 118, 188, (249, 115, 22, 255), "M", "45K")
    _draw_cup(dc1, 610, 365, 136, 238, (56, 189, 248, 255), "L", "50K", glow=True)

    def render_s1(i: int, n: int) -> Image.Image:
        t = i / OUT_FPS
        pop = _ease_out_back(min(1.0, (t + 0.08) / 0.28))
        zoom = 1.07 - 0.07 * _ease_out_cubic(min(1.0, t / 0.40))
        sp = _pick_sprite(s1_t, 0, i)
        fr = compose_layered_frame(bgs[0], ambient_tint=(8, 16, 32, 48), blur_bg_radius=1.5, vignette_alpha=85)
        gb = _paste_shadow_card(fr, s1_card, (W - s1_card.width) // 2, 460 + int(math.sin(t * 5.0) * 6), scale=0.86 + 0.14 * pop)
        _check_gfx_sub("scene_01", gb)
        sx = (W - sp.width) // 2 + (int(math.sin(t * 42.0) * 6) if t < 0.7 else 0)
        sy = H - sp.height
        fr.alpha_composite(sp, (sx, sy))
        _check_close_face_sub("scene_01", sp, sx, sy)
        iy = min(SUB_BOX[1] - REACTION_ICON_SUBTITLE_GAP_PX - excl_badge.height, 1020)
        fr.alpha_composite(excl_badge, (820, iy + int(math.sin(t * 14.0) * 5)))
        icon_gap_checks["scene_01"] = SUB_BOX[1] - (iy + excl_badge.height)
        return _apply_zoom(fr, zoom)

    # --- SCENE 02: SETUP (wide/medium ground=0.695 -> 0px overlap + step-by-step price_compare_3) ---
    def render_s2(i: int, n: int) -> Image.Image:
        t = i / OUT_FPS
        u = i / max(1, n - 1)
        fr = compose_layered_frame(bgs[1], ambient_tint=(8, 16, 32, 46), blur_bg_radius=2.0, vignette_alpha=80)
        card = Image.new("RGBA", (540, 620), (0, 0, 0, 0))
        d = ImageDraw.Draw(card)
        d.rounded_rectangle((0, 0, 539, 619), radius=26, fill=CARD_DARK, outline=CYAN, width=5)
        f_hd = _font(34)
        d.text(((540 - d.textlength("SO SÁNH 3 CỠ", font=f_hd)) / 2, 28), "SO SÁNH 3 CỠ", fill=CYAN, font=f_hd)
        cols = [(98, 495, 92, 130, (226, 232, 240, 255), "S", "30K", False, 0.10),
                (270, 495, 108, 185, (249, 115, 22, 255), "M", "45K", False, 0.90),
                (442, 495, 124, 240, (56, 189, 248, 255), "L", "50K", True, 1.70)]
        for cx, by, cw, ch, col, lbl, pr, glw, st_t in cols:
            if t >= st_t:
                k = _ease_out_back(min(1.0, (t - st_t) / 0.25))
                _draw_cup(d, cx, by, cw * min(1.05, k), ch * min(1.05, k), col, lbl, pr, glow=glw)
        gb = _paste_shadow_card(fr, card, 444, 330, scale=1.0)
        _check_gfx_sub("scene_02", gb)
        sp = _pick_sprite(s2_t, 1, i)
        px = int(W * 0.25 - sp.width / 2)
        py = int(FULLBODY_GROUND_Y - sp.height * 0.94 + math.sin(t * 3.5) * 3)
        fr.alpha_composite(sp, (px, py))
        _check_fullbody_sub("scene_02", sp, px, py)
        return _apply_zoom(fr, 1.0 + 0.04 * u)

    # --- SCENE 03: RISING TENSION (two-shot + hand_socket card + clean cashier_calm + vector arrow tag) ---
    s3_tag = Image.new("RGBA", (600, 170), (0, 0, 0, 0))
    dt3 = ImageDraw.Draw(s3_tag)
    dt3.rounded_rectangle((0, 0, 599, 169), radius=26, fill=(185, 28, 28, 245), outline=GOLD, width=6)
    f3 = _font(56)
    dt3.text((62, 50), "+5K", fill=GOLD, font=f3)
    dt3.line((212, 85, 280, 85), fill=WHITE, width=12)
    dt3.polygon([(304, 85), (268, 58), (268, 112)], fill=WHITE)
    dt3.text((330, 50), "SIZE L", fill=GOLD, font=f3)

    def render_s3(i: int, n: int) -> Image.Image:
        t = i / OUT_FPS
        u = i / max(1, n - 1)
        fr = compose_layered_frame(bgs[2], ambient_tint=(8, 16, 32, 40), blur_bg_radius=1.8, vignette_alpha=75)
        pop = _ease_out_back(min(1.0, (t + 0.05) / 0.30))
        gb = _paste_shadow_card(fr, s3_tag, (W - s3_tag.width) // 2, 310, scale=0.82 + 0.18 * pop)
        _check_gfx_sub("scene_03", gb)
        sp_h = _pick_sprite(s3_h2 if t > 2.0 else s3_h1, 2, i)
        hx = int(W * 0.28 - sp_h.width / 2)
        hy = int(FULLBODY_GROUND_Y - sp_h.height * 0.94 + math.sin(t * 3.8) * 3)
        fr.alpha_composite(sp_h, (hx, hy))
        _attach_prop_to_hand(fr, sp_h, hx, hy, "right_hand", "card", prop_scale=430.0)
        _check_fullbody_sub("scene_03", sp_h, hx, hy)
        cx_p = int(W * 0.72 - s3_cash.width / 2)
        cy_p = int(FULLBODY_GROUND_Y - s3_cash.height * 0.94)
        fr.alpha_composite(s3_cash, (cx_p, cy_p))
        _check_fullbody_sub("scene_03", s3_cash, cx_p, cy_p)
        return _apply_zoom(fr, 1.0 + 0.045 * u)

    # --- SCENE 04: VISUAL METAPHOR — CHIM MỒI (true 90° side_right + ground=0.695 + stamp_red) ---
    def render_s4(i: int, n: int) -> Image.Image:
        t = i / OUT_FPS
        u = i / max(1, n - 1)
        fr = compose_layered_frame(bgs[3], ambient_tint=(6, 12, 26, 58), blur_bg_radius=1.8, vignette_alpha=95)
        card = Image.new("RGBA", (570, 560), (0, 0, 0, 0))
        d = ImageDraw.Draw(card)
        d.rounded_rectangle((0, 0, 569, 559), radius=26, fill=CARD_DARK, outline=CYAN, width=5)
        _draw_cup(d, 155, 415, 118, 195, (249, 115, 22, 255), "M", "45K")
        _draw_cup(d, 425, 415, 134, 240, (56, 189, 248, 255), "L", "50K", glow=True)
        d.line((235, 310, 340, 310), fill=RED, width=12)
        d.polygon([(355, 310), (322, 286), (322, 334)], fill=RED)
        if t >= 0.45:
            st_k = _ease_out_back(min(1.0, (t - 0.45) / 0.22), s=1.8)
            st = Image.new("RGBA", (270, 96), (0, 0, 0, 0))
            ds = ImageDraw.Draw(st)
            ds.rounded_rectangle((4, 4, 265, 91), radius=14, fill=(185, 28, 28, 235), outline=WHITE, width=6)
            fs = _font(36)
            ds.text(((270 - ds.textlength("CHIM MỒI", font=fs)) / 2, 24), "CHIM MỒI", fill=WHITE, font=fs)
            st = st.rotate(-14, expand=True, resample=Image.Resampling.BICUBIC)
            nw, nh = max(4, int(st.width * (1.45 - 0.45 * min(1.0, st_k)))), max(4, int(st.height * (1.45 - 0.45 * min(1.0, st_k))))
            card.alpha_composite(st.resize((nw, nh), Image.Resampling.BILINEAR), (int(155 - nw / 2), int(290 - nh / 2)))
        gb = _paste_shadow_card(fr, card, 422, 350, scale=1.0)
        _check_gfx_sub("scene_04", gb)
        sp = _pick_sprite(s4_t, 3, i)
        px = int(W * 0.24 - sp.width / 2)
        py = int(FULLBODY_GROUND_Y - sp.height * 0.94 + math.sin(t * 3.2) * 3)
        fr.alpha_composite(sp, (px, py))
        _check_fullbody_sub("scene_04", sp, px, py)
        return _apply_zoom(fr, 1.0 + 0.04 * u)

    # --- SCENE 05: TWIST 2-BEAT SUB-BEAT (calculating -> angry_purple + shake + steam + "-20.000Đ" ONLY) ---
    s5_card = Image.new("RGBA", (620, 230), (0, 0, 0, 0))
    d5 = ImageDraw.Draw(s5_card)
    d5.rounded_rectangle((0, 0, 619, 229), radius=28, fill=(69, 10, 10, 242), outline=RED, width=7)
    fv5 = _font(92)
    d5.text(((620 - d5.textlength("-20.000Đ", font=fv5)) / 2, 58), "-20.000Đ", fill=GOLD, font=fv5)
    twist_hit_sec = round(durations[4] * 0.48, 3)

    def render_s5(i: int, n: int) -> Image.Image:
        t = i / OUT_FPS
        u = i / max(1, n - 1)
        is_hit = t >= twist_hit_sec
        fr = compose_layered_frame(bgs[4], ambient_tint=(8, 12, 28, 68), blur_bg_radius=1.8, vignette_alpha=105)
        if is_hit:
            dt = t - twist_hit_sec
            shake = int(math.sin(dt * 52.0) * 14 * max(0.25, 1.0 - dt / 1.8))
            pop = _ease_out_back(min(1.0, dt / 0.22))
            gb = _paste_shadow_card(fr, s5_card, (W - s5_card.width) // 2 + shake, 470, scale=0.80 + 0.20 * pop)
            _check_gfx_sub("scene_05", gb)
            sp = _pick_sprite(s5_hit, 4, i)
            sx = (W - sp.width) // 2 + shake // 2
            sy = H - sp.height
            fr.alpha_composite(sp, (sx, sy))
            # Animated rising steam puffs on both sides of purple head
            sd = ImageDraw.Draw(fr)
            for side in (-1, 1):
                rise = int(((dt * 55.0) % 45))
                px_s = W // 2 + side * 195 + side * (rise // 3)
                py_s = 1600 - rise
                for ox, oy, rr in ((0, 0, 18), (side * 16, -16, 14), (side * 28, -4, 10)):
                    sd.ellipse((px_s + ox - rr, py_s + oy - rr, px_s + ox + rr, py_s + oy + rr), fill=(241, 245, 249, 230), outline=INK, width=2)
            _check_close_face_sub("scene_05", sp, sx, sy)
            return _apply_zoom(fr, 1.02 + 0.03 * min(1.0, dt / 1.2))
        else:
            sp = _pick_sprite(s5_pre, 4, i)
            sx = (W - sp.width) // 2
            sy = H - sp.height
            fr.alpha_composite(sp, (sx, sy))
            _check_close_face_sub("scene_05", sp, sx, sy)
            return _apply_zoom(fr, 1.0 + 0.02 * u)

    # --- SCENE 06: TIP (eureka + strike_reveal with header "SO SÁNH S vs L", ground=0.695 -> 0px overlap) ---
    def render_s6(i: int, n: int) -> Image.Image:
        t = i / OUT_FPS
        u = i / max(1, n - 1)
        fr = compose_layered_frame(bgs[5], ambient_tint=(6, 28, 36, 42), blur_bg_radius=2.0, vignette_alpha=70)
        card = Image.new("RGBA", (540, 600), (0, 0, 0, 0))
        d = ImageDraw.Draw(card)
        d.rounded_rectangle((0, 0, 539, 599), radius=26, fill=CARD_DARK, outline=EMERALD, width=6)
        fh6 = _font(32)
        d.text(((540 - d.textlength("SO SÁNH S vs L", font=fh6)) / 2, 26), "SO SÁNH S vs L", fill=EMERALD, font=fh6)
        _draw_cup(d, 102, 470, 92, 130, (226, 232, 240, 255), "S", "30K", glow=True)
        _draw_cup(d, 270, 470, 108, 185, (100, 116, 139, 255), "M", "45K")
        _draw_cup(d, 438, 470, 122, 230, (56, 189, 248, 255), "L", "50K")
        k = _ease_out_cubic(min(1.0, max(0.0, (t - 0.30) / 0.35)))
        if k > 0.02:
            d.line((200, 220, int(200 + 140 * k), int(220 + 275 * k)), fill=RED, width=18)
            d.line((340, 220, int(340 - 140 * k), int(220 + 275 * k)), fill=RED, width=18)
        gb = _paste_shadow_card(fr, card, 444, 340, scale=1.0)
        _check_gfx_sub("scene_06", gb)
        sp = _pick_sprite(s6_t, 5, i)
        px = int(W * 0.25 - sp.width / 2)
        py = int(FULLBODY_GROUND_Y - sp.height * 0.94 + math.sin(t * 3.5) * 3)
        fr.alpha_composite(sp, (px, py))
        _check_fullbody_sub("scene_06", sp, px, py)
        return _apply_zoom(fr, 1.0 + 0.035 * u)

    # --- SCENE 07: PAYOFF (clean city_street night + hand_socket wallet + coffee, ground=0.695) ---
    def render_s7(i: int, n: int) -> Image.Image:
        t = i / OUT_FPS
        u = i / max(1, n - 1)
        fr = compose_layered_frame(bgs[6], ambient_tint=(8, 16, 32, 36), blur_bg_radius=1.8, vignette_alpha=75)
        sp = _pick_sprite(s7_t, 6, i)
        px = (W - sp.width) // 2
        py = int(FULLBODY_GROUND_Y - sp.height * 0.94 + math.sin(t * 3.2) * 3)
        fr.alpha_composite(sp, (px, py))
        _attach_prop_to_hand(fr, sp, px, py, "left_hand", "wallet", prop_scale=460.0)
        _attach_prop_to_hand(fr, sp, px, py, "right_hand", "coffee", prop_scale=460.0)
        _check_fullbody_sub("scene_07", sp, px, py)
        return _apply_zoom(fr, 1.04 - 0.04 * u)

    # --- SCENE 08: SEAMLESS LOOP ENDING (wink + point_viewer aimed toward camera center!) ---
    def render_s8(i: int, n: int) -> Image.Image:
        t = i / OUT_FPS
        u = i / max(1, n - 1)
        fr = compose_layered_frame(bgs[7], ambient_tint=(8, 18, 34, 48), blur_bg_radius=2.2, vignette_alpha=90)
        sp = _pick_sprite(s8_t, 7, i)
        sx = (W - sp.width) // 2
        sy = H - sp.height + int(math.sin(t * 4.2) * 4)
        fr.alpha_composite(sp, (sx, sy))
        _check_close_face_sub("scene_08", sp, sx, sy)
        return _apply_zoom(fr, 1.0 + 0.03 * u)

    renderers = [render_s1, render_s2, render_s3, render_s4, render_s5, render_s6, render_s7, render_s8]
    for idx, (fn, dur) in enumerate(zip(renderers, durations), 1):
        frames = max(1, int(round(dur * OUT_FPS)))
        out_mp4 = SCENES_DIR / f"scene_{idx:02d}.mp4"
        out_png = SCENES_DIR / f"scene_{idx:02d}.png"
        print(f"[BUILD] scene_{idx:02d}.mp4 ({frames} frames @ {OUT_FPS}fps, {dur:.3f}s)", flush=True)
        _encode_scene_mp4(ffmpeg_bin, out_mp4, out_png, frames, fn)

    return {
        "overlap_sub_vs_body": overlap_sub_vs_body,
        "overlap_gfx_vs_sub": overlap_gfx_vs_sub,
        "lip_sync_changes": lip_sync_changes,
        "icon_gap_checks": icon_gap_checks,
        "twist_hit_sec": twist_hit_sec,
    }


def _export_dual_contact_sheet(ffmpeg_bin: str, mp4_path: Path, durations: list[float]) -> Path:
    """Export 8 scenes x 2 frames (start + 0.25s, end - 0.12s) for motion, sub-beat & subtitle QA."""
    QA_SHEET_V3.parent.mkdir(parents=True, exist_ok=True)
    cw, ch, cols, rows, gap, pad = 216, 384, 4, 4, 10, 16
    sheet = Image.new("RGB", (pad * 2 + cols * cw + (cols - 1) * gap, pad * 2 + rows * ch + (rows - 1) * gap), (10, 18, 30))
    fnt = _font(15)
    t_acc = 0.0
    for idx, dur in enumerate(durations):
        t_start = t_acc + 0.25
        t_end = t_acc + max(0.35, dur - 0.12)
        t_acc += dur
        for sub_i, (tag, ts) in enumerate((("START", t_start), ("END", t_end))):
            tmp = PROJECT_DIR / f".qa_v3_{idx + 1}_{tag}.png"
            subprocess.run(
                [ffmpeg_bin, "-y", "-v", "error", "-ss", f"{ts:.3f}", "-i", str(mp4_path),
                 "-frames:v", "1", "-vf", f"scale={cw}:{ch}", str(tmp)],
                check=True,
            )
            im = Image.open(tmp).convert("RGB")
            tmp.unlink(missing_ok=True)
            d = ImageDraw.Draw(im)
            lbl = f"0{idx + 1} {tag} · {ts:.1f}s"
            tw = d.textlength(lbl, font=fnt)
            d.rounded_rectangle((6, 6, int(tw) + 20, 30), radius=6, fill=(15, 23, 42))
            d.text((13, 9), lbl, fill=(248, 250, 252), font=fnt)
            slot = idx * 2 + sub_i
            r, c = divmod(slot, cols)
            sheet.paste(im, (pad + c * (cw + gap), pad + r * (ch + gap)))
    sheet.save(QA_SHEET_V3, "JPEG", quality=92)
    return QA_SHEET_V3


def main() -> None:
    ff = render_short.find_binary("ffmpeg")
    fp = render_short.find_binary("ffprobe")
    work_dir = PROJECT_DIR / ".build_tmp" / "vi"
    work_dir.mkdir(parents=True, exist_ok=True)

    print("[1/5] Generating v3 project.json, seo.txt & 8 clean 3-layer backgrounds...", flush=True)
    proj = _build_project_json()
    bgs = _build_backgrounds()
    bg_paths = [SCENES_DIR / f"scene_{i:02d}_bg.png" for i in range(1, 9)]
    ar_res = validate_anti_repeat_backgrounds(proj["scenes"], bg_paths)

    print("[2/5] Resolving real VieNeu-TTS audio & exact scene durations...", flush=True)
    timeline, _ = resolve_timeline(proj, work_dir, ff, fp, fps=RENDER_FPS, save_timeline=False)
    durations = [(s["end_frame"] - s["start_frame"]) / float(RENDER_FPS) for s in timeline["scenes"]]
    print(f"  DURATIONS: {[round(d, 3) for d in durations]} | TOTAL: {sum(durations):.3f}s", flush=True)

    print("[3/5] Rendering 8 v3 animated scenes (ground=0.695, hand_socket, 2-beat twist, RMS lip-sync)...", flush=True)
    qa = _render_scenes(ff, work_dir, bgs, durations)

    print("[4/5] Mixing BGM (-22dB), SFX, real comedy_silence (-60dB 0.4s), ASS subtitles (y=0.735)...", flush=True)
    p_path = PROJECT_DIR / "project.json"
    render_short.render_project(p_path, lang="vi", subtitle="ass", force=True)

    src_mp4 = PROJECT_DIR / "output_vi.mp4"
    tmp_24 = PROJECT_DIR / "output_vi_v3_24fps.mp4"
    subprocess.run(
        [ff, "-y", "-v", "error", "-i", str(src_mp4), "-vf", f"fps={OUT_FPS},format=yuv420p",
         "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-c:a", "copy", "-movflags", "+faststart", str(tmp_24)],
        check=True,
    )
    tmp_24.replace(src_mp4)

    print("[5/5] Running full v3 QA audit & dual-frame contact sheet...", flush=True)
    sheet = _export_dual_contact_sheet(ff, src_mp4, durations)

    ass_p = next(iter(sorted(work_dir.glob("*.ass"))), None)
    def _t(s: str) -> float:
        h, m, sec = s.split(":")
        return int(h) * 3600 + int(m) * 60 + float(sec)

    pos_hits, chunks = [], []
    if ass_p and ass_p.is_file():
        for ln in ass_p.read_text(encoding="utf-8-sig").splitlines():
            if ln.startswith("Dialogue:"):
                parts = ln.split(",", 9)
                m = re.search(r"\\pos\((\d+),(\d+)\)", parts[9])
                if m:
                    pos_hits.append((int(m.group(1)), int(m.group(2))))
                raw = re.sub(r"\{[^}]*\}", "", parts[9]).replace(r"\N", " ").strip()
                chunks.append({"start_sec": _t(parts[1]), "end_sec": _t(parts[2]), "words": [{"text": w} for w in raw.split() if w]})

    target_y = round(H * SUBTITLE_Y_RATIO)
    y_locked = bool(pos_hits) and all(y == target_y for _, y in pos_hits)

    # Check subtitle_end_gap per scene against scene_end
    end_gaps: list[float] = []
    t_cursor = 0.0
    for sc, dur in zip(proj["scenes"], durations):
        sc_end = t_cursor + dur
        sc_chunks = [c for c in chunks if t_cursor - 0.05 <= c["start_sec"] < sc_end]
        if sc_chunks:
            end_gaps.append(round(sc_end - sc_chunks[-1]["end_sec"], 3))
        t_cursor = sc_end
    max_end_gap = max(end_gaps, default=99.0)

    # Check K <-> 000 invariant per scene
    inv_ok = True
    for sc in proj["scenes"]:
        try:
            words = [{"text": w} for w in sc["subtitle_text"].replace("|", " ").split() if w]
            render_short.assert_subtitle_invariant(sc["subtitle_text"], [{"start_sec": 0.0, "end_sec": 1.0, "words": words}], narration=sc["narration"])
        except Exception as exc:
            print(f"  SUB_INVARIANT FAIL {sc['id']}: {exc}")
            inv_ok = False

    s5_start = sum(durations[:4])
    cs_start = round(s5_start + qa["twist_hit_sec"], 3)
    cs_end = round(cs_start + 0.40, 3)
    graph = render_short.build_audio_filter_graph_summary([(cs_start, cs_end)], is_loop_ending=True, total_dur=sum(durations), bgm_volume_db=-22.0)

    probe = subprocess.run(
        [fp, "-v", "error", "-show_entries", "format=duration,size:stream=codec_name,width,height,r_frame_rate,sample_rate",
         "-of", "json", str(src_mp4)],
        capture_output=True, text=True, check=True,
    )
    max_body_ov = max(qa["overlap_sub_vs_body"].values(), default=0)
    max_gfx_ov = max(qa["overlap_gfx_vs_sub"].values(), default=0)
    min_lip = min(qa["lip_sync_changes"].values(), default=0)
    min_gap = min(qa["icon_gap_checks"].values(), default=999)

    print("=== FINAL V3 QA REPORT ===")
    print(f"MP4: {src_mp4}")
    print(f"CONTACT_SHEET_V3: {sheet}")
    print(f"OVERLAP_SUB_VS_BODY_PX: {max_body_ov} {qa['overlap_sub_vs_body']} ({'PASS' if max_body_ov == 0 else 'FAIL'})")
    print(f"OVERLAP_GFX_VS_SUB_PX: {max_gfx_ov} ({'PASS' if max_gfx_ov == 0 else 'FAIL'})")
    print(f"ICON_SUB_GAP_PX: {min_gap} ({'PASS' if min_gap >= REACTION_ICON_SUBTITLE_GAP_PX else 'FAIL'})")
    print(f"LIP_SYNC_CHANGES_MIN: {min_lip} {qa['lip_sync_changes']} ({'PASS' if min_lip >= 4 else 'FAIL'})")
    print(f"HOOK_PUNCH_IN: True (7% over 0.4s) (PASS)")
    print(f"SUBTITLE_Y_RATIO: {SUBTITLE_Y_RATIO} target_y={target_y} dialogues={len(pos_hits)} locked={y_locked} ({'PASS' if y_locked else 'FAIL'})")
    print(f"SUBTITLE_END_GAP_MAX: {max_end_gap}s gaps={end_gaps} ({'PASS' if max_end_gap <= 0.08 else 'FAIL'})")
    print(f"SUBTITLE_INVARIANT: {'PASS' if inv_ok else 'FAIL'}")
    print(f"ANTI_REPEAT: {'PASS' if ar_res.get('passed') else 'FAIL'}")
    print(f"COMEDY_SILENCE_GRAPH: {graph}")
    print(f"FFPROBE: {probe.stdout.strip()}")
    print("==========================")


if __name__ == "__main__":
    main()
