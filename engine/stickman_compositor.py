"""2D Flat Cutout Stickman renderer & 3D background compositor (Pillow 4x supersampling)."""
from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from expressions_2d import EXPRESSIONS_32, draw_extended_expression, resolve_expression
from stickman_archetypes import crowd_layer, draw_coat, draw_eyewear, resolve_archetype
from stickman_layout import placements as actor_placements
from stickman_lighting import BgLighting, apply_character_lighting, scene_lighting

OUTFIT_TYPES = ("lab_coat", "hoodie", "vest", "uniform", "suit", "tshirt", "open_jacket", "apron", "fancy_vest")
HEADGEARS = (
    "none",
    "security_cap",
    "antenna",
    "glasses",
    "engineer_hat",
    "top_hat",
    "cowboy_hat",
    "bowler_hat",
    "chef_hat",
    "captain_cap",
    "pirate_hat",
    "bandana",
    "short_hair",
    "ponytail",
    "headphones",
    "iron_helmet",
    "brain",
)
FACIAL_HAIRS = ("none", "mustache", "handlebar", "beard", "stubble")
PROPS = ("none", "magnifier", "bulb", "phone", "pointer_stick", "book", "coffee", "stamp", "invoice", "blueprint", "car_key", "frying_pan", "remote", "map")
AIRBORNE_POSES = ("falling", "jumping", "floating_space")

PROP_ALIASES: dict[str, str] = {
    "frying_pan": "frying_pan",
    "pan": "frying_pan",
    "chao": "frying_pan",
    "chao_ran": "frying_pan",
    "chao_trung": "frying_pan",
    "fried_egg": "frying_pan",
    "blueprint": "blueprint",
    "ban_ve": "blueprint",
    "cuon_ban_ve": "blueprint",
    "scroll": "blueprint",
    "car_key": "car_key",
    "key": "car_key",
    "chia_khoa": "car_key",
    "stamp": "stamp",
    "red_stamp": "stamp",
    "rubber_stamp": "stamp",
    "con_dau": "stamp",
    "con_dau_do": "stamp",
    "dau_do": "stamp",
    "invoice": "invoice",
    "fake_invoice": "invoice",
    "paper": "invoice",
    "document": "invoice",
    "bill": "invoice",
    "receipt": "invoice",
    "hoa_don": "invoice",
    "to_hoa_don_gia": "invoice",
    "hoa_don_gia": "invoice",
    "giay": "invoice",
    "magnifying_glass": "magnifier",
    "kinh_lup": "magnifier",
    "lightbulb": "bulb",
    "bong_den": "bulb",
    "smartphone": "phone",
    "dien_thoai": "phone",
    "pointer": "pointer_stick",
    "que_chi": "pointer_stick",
    "sach": "book",
    "cuon_sach": "book",
    "ca_phe": "coffee",
    "coffee_cup": "coffee",
    "mug": "coffee",
    "remote_control": "remote",
    "dieu_khien": "remote",
    "repeat_remote": "remote",
}


def resolve_prop_name(raw: Any) -> str:
    val = str(raw or "").strip().lower().replace("-", "_").replace(" ", "_")
    if val in PROPS:
        return val
    return PROP_ALIASES.get(val, "none")


POSE_ALIASES: dict[str, str] = {
    "hands_on_head": "panicking",
    "om_dau": "panicking",
}


def resolve_pose_name(raw: Any) -> str:
    val = str(raw or "").strip().lower().replace("-", "_").replace(" ", "_")
    if val in POSES:
        return val
    return POSE_ALIASES.get(val, "standing")
EXPRESSIONS = tuple(dict.fromkeys((*EXPRESSIONS_32, "cold_bot")))
CHARACTER_VIEWS_8 = (
    "front",
    "three_quarter_left",
    "three_quarter_right",
    "side_left",
    "side_right",
    "back",
    "top_down",
    "low_angle",
)
POSES = (
    "standing",
    "shrug",
    "sitting",
    "pointing_up",
    "pointing_side",
    "pushing",
    "celebrating",
    "panicking",
    "leaning",
    "lying_down",
    "faceplant",
)
FACINGS = ("left", "right", "front")
POSITIONS = ("left", "center", "right")
SHOT_TYPES = ("wide_world", "medium_scene", "close_reaction", "macro_object_only")
SCENE_MOOD_LIGHTS = ("daylight", "warm_indoor", "cool_tech_clean", "dramatic_dusk", "night_blue")
CAMERA_ANGLES = ("wide", "medium", "close_up", "low_angle", "over_shoulder", "window_frame", "dutch_tilt")

# (min_height_ratio, default_height_ratio, max_height_ratio, default_y_anchor)
SHOT_LAYOUT_RULES: dict[str, tuple[float, float, float, float]] = {
    "wide_world": (0.26, 0.29, 0.32, 0.800),
    "medium_scene": (0.35, 0.385, 0.42, 0.805),
    "close_reaction": (0.48, 0.515, 0.55, 0.785),
}
# Keep feet strictly above ASS MarginV=360 (1920 - 360 = 1560px; 0.810 * 1920 = 1555px)
SUBTITLE_SAFE_MAX_Y_RATIO = 0.810

# YouTube Shorts overlay safe zone (UI buttons / title / header clear area)
SAFE_ZONE_X_MIN_RATIO = 0.10
SAFE_ZONE_X_MAX_RATIO = 0.82
SAFE_ZONE_Y_MIN_RATIO = 0.12
SAFE_ZONE_Y_MAX_RATIO = 0.78


def clamp_box_to_safe_zone(
    bx: int,
    by: int,
    bw: int,
    bh: int,
    width: int = 1080,
    height: int = 1920,
) -> tuple[int, int]:
    """Clamp an overlay icon/badge bounding box fully inside X in [10%, 82%], Y in [12%, 78%]."""
    min_x = int(math.ceil(width * SAFE_ZONE_X_MIN_RATIO))
    max_x = max(min_x, int(math.floor(width * SAFE_ZONE_X_MAX_RATIO)) - int(bw))
    min_y = int(math.ceil(height * SAFE_ZONE_Y_MIN_RATIO))
    max_y = max(min_y, int(math.floor(height * SAFE_ZONE_Y_MAX_RATIO)) - int(bh))
    return max(min_x, min(max_x, int(bx))), max(min_y, min(max_y, int(by)))


def avoid_subtitle_overlap(
    bx: int,
    by: int,
    bw: int,
    bh: int,
    subtitle_box: tuple[int, int, int, int] | None,
    width: int = 1080,
    height: int = 1920,
    min_gap_px: int = 24,
) -> tuple[int, int]:
    """Push an overlay icon/badge box cleanly outside subtitle_box (zero overlap)."""
    cx, cy = clamp_box_to_safe_zone(bx, by, bw, bh, width, height)
    if not subtitle_box:
        return cx, cy
    sx0, sy0, sx1, sy1 = subtitle_box
    overlaps = not (cx + bw <= sx0 - min_gap_px or cx >= sx1 + min_gap_px or cy + bh <= sy0 - min_gap_px or cy >= sy1 + min_gap_px)
    if not overlaps:
        return cx, cy
    # Upper subtitle -> shift badge strictly below subtitle_box; lower subtitle -> shift above.
    if (sy0 + sy1) * 0.5 < height * 0.5:
        new_y = sy1 + min_gap_px
    else:
        new_y = sy0 - min_gap_px - bh
    return clamp_box_to_safe_zone(cx, new_y, bw, bh, width, height)


def deduplicate_props(props: list[Any], *, allow_duplicates: tuple[str, ...] = ("confetti", "phao_giay", "sparkle", "particles")) -> list[Any]:
    """Keep at most 1 instance per non-particle prop_id (dict or string) preserving order."""
    seen: set[str] = set()
    out: list[Any] = []
    allowed = {a.lower() for a in allow_duplicates}
    for item in props or []:
        if isinstance(item, dict):
            key = str(item.get("prop_id") or item.get("id") or item.get("type") or "").strip().lower()
            is_particle = bool(item.get("is_particle")) or key in allowed
        else:
            key = str(item or "").strip().lower()
            is_particle = key in allowed
        if not key or is_particle or key not in seen:
            if key and not is_particle:
                seen.add(key)
            out.append(item)
    return out


def clamp_prop_box(
    px: int,
    py: int,
    pw: int,
    ph: int,
    width: int = 1080,
    height: int = 1920,
) -> tuple[int, int]:
    """Clamp vector prop bounding box cleanly within x: 6%..94%, y: 12%..88%."""
    min_x = int(math.ceil(width * 0.06))
    max_x = max(min_x, int(math.floor(width * 0.94)) - int(pw))
    min_y = int(math.ceil(height * 0.12))
    max_y = max(min_y, int(math.floor(height * 0.88)) - int(ph))
    return max(min_x, min(max_x, int(px))), max(min_y, min(max_y, int(py)))


def detect_letterbox_edges(
    img_or_path: Any,
    border_px: int = 20,
    std_thresh: float = 20.0,
    delta_thresh: float = 48.0,
) -> list[str]:
    """Detect flat contrasting letterbox/edge bars on top/bottom/left/right strips."""
    import numpy as np

    img = Image.open(img_or_path) if not isinstance(img_or_path, Image.Image) else img_or_path
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    h, w, _ = arr.shape
    bp = max(4, min(int(border_px), min(h, w) // 6))
    if h < bp * 4 or w < bp * 4:
        return []
    edges: list[str] = []
    checks = [
        ("top", arr[:bp, :, :], arr[bp * 2 : bp * 4, :, :]),
        ("bottom", arr[-bp:, :, :], arr[-bp * 4 : -bp * 2, :, :]),
        ("left", arr[:, :bp, :], arr[:, bp * 2 : bp * 4, :]),
        ("right", arr[:, -bp:, :], arr[:, -bp * 4 : -bp * 2, :]),
    ]
    for name, strip, inner in checks:
        strip_std = float(strip.std(axis=(0, 1)).mean())
        delta = float(np.linalg.norm(strip.mean(axis=(0, 1)) - inner.mean(axis=(0, 1))))
        if strip_std < std_thresh and delta > delta_thresh:
            edges.append(name)
    return edges


def extract_whiteboard_content(scene: dict[str, Any] | None) -> tuple[list[str], list[str]]:
    """Return (diagram_nodes, bullet_items) from whiteboard_side fields (board_*/diagram_steps/whiteboard_items)."""
    if not isinstance(scene, dict):
        return [], []
    raw_diag = scene.get("board_diagram")
    if not isinstance(raw_diag, list) or not raw_diag:
        raw_diag = scene.get("diagram_steps")
    diagram_nodes = [str(n).strip() for n in (raw_diag if isinstance(raw_diag, list) else []) if str(n).strip()]

    bullet_items: list[str] = []
    if not scene.get("board_hide_bullets"):
        raw_bullets = scene.get("board_bullets")
        if not isinstance(raw_bullets, list) or not raw_bullets:
            raw_bullets = scene.get("whiteboard_items")
        for item in (raw_bullets if isinstance(raw_bullets, list) else []):
            txt = str(item.get("label") if isinstance(item, dict) else item or "").strip()
            if txt:
                bullet_items.append(txt)
    return diagram_nodes, bullet_items


def has_valid_whiteboard_content(scene: dict[str, Any] | None) -> bool:
    """Return True iff a whiteboard_side scene has at least 2 concrete body items (diagram steps or bullets)."""
    diagram_nodes, bullet_items = extract_whiteboard_content(scene)
    return len(diagram_nodes) >= 2 or len(bullet_items) >= 2 or (len(diagram_nodes) + len(bullet_items)) >= 2

MOOD_TINTS: dict[str, tuple[tuple[int, int, int], float]] = {
    "daylight": ((255, 250, 235), 0.05),
    "warm_indoor": ((255, 214, 165), 0.07),
    "cool_tech_clean": ((186, 230, 253), 0.06),
    "dramatic_dusk": ((251, 146, 60), 0.08),
    "night_blue": ((59, 130, 246), 0.10),
}

# Ricks Clips cardshade-style rim light & cel-shadow colors per mood
MOOD_RIM_COLORS: dict[str, tuple[int, int, int, int]] = {
    "daylight": (255, 253, 235, 190),
    "warm_indoor": (255, 224, 160, 200),
    "cool_tech_clean": (165, 235, 255, 205),
    "dramatic_dusk": (255, 174, 92, 215),
    "night_blue": (147, 197, 253, 220),
}
MOOD_SHADOW_TINTS: dict[str, tuple[int, int, int, int]] = {
    "daylight": (71, 85, 105, 34),
    "warm_indoor": (92, 64, 48, 38),
    "cool_tech_clean": (30, 58, 95, 42),
    "dramatic_dusk": (49, 46, 95, 48),
    "night_blue": (15, 23, 68, 56),
}

MOOD_PROMPT_CLAUSES: dict[str, str] = {
    "daylight": "crisp bright natural daylight, clean flat 2D vector cartoon animation background",
    "warm_indoor": "warm cozy sunlit indoor lighting, clean flat 2D vector cartoon interior",
    "cool_tech_clean": "clean bright modern flat 2D vector cartoon studio, soft cyan accents, no cyberpunk neon",
    "dramatic_dusk": "atmospheric warm amber dusk sky or twilight room with warm desk lamp, flat 2D cartoon, no magenta neon",
    "night_blue": "moody deep indigo night scene with one warm glowing amber lamp or lantern accent, clean flat 2D cartoon, no magenta neon",
}

HARD_EMPTY_BG_NEGATIVE = (
    "empty background stage only, strictly NO people, NO humans, NO characters, "
    "NO faces, NO silhouettes, NO text, NO letters, NO readable signage, "
    "NO gibberish words, NO watermark"
)

EMPTY_BG_SUFFIX = (
    "clean flat 2D vector cartoon animation background only, zero people, no characters, no humans, "
    "no stick figures, open clear flat foreground floor in the lower third, no signage or storefront lettering, "
    "vertical 9:16 portrait."
)

CHARACTER_BG_LOCK_SUFFIX = (
    "eye-level straight-on camera perspective, clear flat horizontal ground plane in the lower 20% to 30% "
    "of the frame, uncluttered foreground floor space for character compositing, clean flat 2D vector cartoon "
    "animation background, empty background only, zero people, no characters, no humans, no stick figures, "
    "no signage, no readable text, vertical 9:16 portrait."
)

CLOSE_REACTION_BG_LOCK_SUFFIX = (
    "eye-level clean flat 2D cartoon background, soft blurred depth matching the scene setting, uncluttered center "
    "frame, empty background only, zero people, no characters, no humans, no stick figures, vertical 9:16 portrait."
)

MACRO_BG_LOCK_SUFFIX = (
    "clean flat 2D vector cartoon close-up illustration, empty background only, zero people, no characters, "
    "no humans, no stick figures, no readable text, vertical 9:16 portrait."
)

_CHARACTER_FORBIDDEN_REWRITES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:extreme\s+)?macro\s+close[- ]?up\b", re.IGNORECASE), "eye-level medium view"),
    (
        re.compile(r"\b(?:dramatic\s+)?(?:top[- ]?down|bird'?s[- ]?eye|aerial)\s*(?:shot|angle|view)?\b", re.IGNORECASE),
        "eye-level straight-on view",
    ),
    (
        re.compile(r"\bgiant\s+(?:glowing\s+)?(?:smartphone|phone|microphone|keyboard)\b", re.IGNORECASE),
        "human-scale modern room display",
    ),
    (
        re.compile(
            r"\b(?:cyberpunk\s+neon|neon\s+cyberpunk|heavy\s+magenta(?:\s+pink)?|magenta\s+glow|neon\s+pink|sleek\s+neon|glowing\s+neon)\b",
            re.IGNORECASE,
        ),
        "clean bright natural",
    ),
    (
        re.compile(r"\b(?:abstract\s+void|floating\s+background)\b", re.IGNORECASE),
        "clean stylized 3D room",
    ),
)

_MACRO_NEON_REWRITES: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"\b(?:cyberpunk\s+neon|neon\s+cyberpunk|heavy\s+magenta(?:\s+pink)?|magenta\s+glow|neon\s+pink)\b",
            re.IGNORECASE,
        ),
        "clean bright natural",
    ),
)

INK = (15, 23, 42, 255)
WHITE = (255, 255, 255, 255)
PURPLE_HEAD = (216, 180, 254, 255)
SWEAT_CYAN = (56, 189, 248, 255)
SWEAT_GLINT = (224, 242, 254, 255)
STEAM_WHITE = (248, 250, 252, 235)
GOLD_BADGE = (250, 204, 21, 255)
TIE_RED = (239, 68, 68, 255)
SHIRT_WHITE = (248, 250, 252, 255)
HAT_BLUE = (30, 64, 175, 255)
HAT_DARK = (15, 23, 42, 255)
ANTENNA_GREY = (148, 163, 184, 255)
ANTENNA_TIP = (239, 68, 68, 255)

_HEX_RE = re.compile(r"^#?[0-9a-fA-F]{6}$")


def _parse_hex(color: str | None, fallback: tuple[int, int, int, int] = (20, 184, 166, 255)) -> tuple[int, int, int, int]:
    raw = str(color or "").strip()
    if not _HEX_RE.match(raw):
        return fallback
    h = raw.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)


def _darken(rgba: tuple[int, int, int, int], factor: float = 0.78) -> tuple[int, int, int, int]:
    return (
        max(0, int(rgba[0] * factor)),
        max(0, int(rgba[1] * factor)),
        max(0, int(rgba[2] * factor)),
        rgba[3],
    )


def _apply_ambient_tint(
    rgba: tuple[int, int, int, int],
    mood_light: str | None,
) -> tuple[int, int, int, int]:
    """Blend outfit color subtly (5%-8%) toward ambient scene light while keeping pure flat 2D look."""
    key = str(mood_light or "").strip().lower()
    if key not in MOOD_TINTS:
        return rgba
    tint_rgb, weight = MOOD_TINTS[key]
    return (
        max(0, min(255, int(round(rgba[0] * (1.0 - weight) + tint_rgb[0] * weight)))),
        max(0, min(255, int(round(rgba[1] * (1.0 - weight) + tint_rgb[1] * weight)))),
        max(0, min(255, int(round(rgba[2] * (1.0 - weight) + tint_rgb[2] * weight)))),
        rgba[3],
    )


def _sample_ground_shadow_color(
    bg_img: Image.Image,
    foot_cx: int,
    foot_y: int,
    sw: int,
    sh: int,
) -> tuple[tuple[int, int, int, int], tuple[int, int, int, int]]:
    """Sample average ground color around feet to tint soft contact shadow organically."""
    w, h = bg_img.size
    x0 = max(0, foot_cx - max(12, sw // 2))
    x1 = min(w, foot_cx + max(12, sw // 2))
    y0 = max(0, foot_y - max(6, sh // 2))
    y1 = min(h, foot_y + max(10, sh))
    if x1 <= x0 or y1 <= y0:
        return (15, 23, 42, 130), (10, 15, 28, 170)
    patch = bg_img.crop((x0, y0, x1, y1)).convert("RGB")
    avg_img = patch.resize((1, 1), Image.Resampling.BOX)
    r, g, b = avg_img.getpixel((0, 0))
    outer = (int(r * 0.28), int(g * 0.28), int(b * 0.28), 145)
    core = (int(r * 0.18), int(g * 0.18), int(b * 0.18), 185)
    return outer, core


def _norm_enum(val: Any, allowed: tuple[str, ...], default: str) -> str:
    s = str(val or "").strip().lower().replace("-", "_").replace(" ", "_")
    return s if s in allowed else default


def _draw_round_stroke(
    draw: ImageDraw.ImageDraw,
    pts: list[tuple[float, float]],
    width: int,
    fill: tuple[int, int, int, int] = INK,
) -> None:
    if len(pts) < 2:
        return
    draw.line(pts, fill=fill, width=width, joint="curve")
    r = width / 2.0
    for x, y in pts:
        draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)


def _draw_hand(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, stroke: int) -> None:
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=WHITE, outline=INK, width=stroke)


def _draw_bean_torso(
    draw: ImageDraw.ImageDraw,
    cx: float,
    top_y: float,
    tw: float,
    th: float,
    outfit_type: str,
    outfit_color: tuple[int, int, int, int],
    stroke: int,
    img: Image.Image | None = None,
    mood_light: str | None = None,
) -> None:
    x0, x1 = cx - tw / 2, cx + tw / 2
    y0, y1 = top_y, top_y + th
    rad = tw * 0.42
    draw.rounded_rectangle((x0, y0, x1, y1), radius=rad, fill=outfit_color, outline=INK, width=stroke)

    # Flat outfit accents (strictly 2D, no 3D gradients)
    accent = _darken(outfit_color, 0.72)
    if outfit_type == "lab_coat":
        draw_coat(draw, cx, top_y, tw, th, stroke, INK)
    elif outfit_type == "hoodie":
        # Hood rim + drawstrings + kangaroo pocket
        draw.arc((x0 + tw * 0.16, y0 - th * 0.08, x1 - tw * 0.16, y0 + th * 0.26), 10, 170, fill=INK, width=max(2, stroke - 2))
        s_len = th * 0.27
        sx_l = cx - tw * 0.13
        sx_r = cx + tw * 0.13
        draw.line((sx_l, y0 + th * 0.12, sx_l, y0 + th * 0.12 + s_len), fill=WHITE, width=max(2, int(stroke * 0.65)))
        draw.line((sx_r, y0 + th * 0.12, sx_r, y0 + th * 0.12 + s_len * 0.9), fill=WHITE, width=max(2, int(stroke * 0.65)))
        draw.rounded_rectangle(
            (cx - tw * 0.30, y0 + th * 0.62, cx + tw * 0.30, y0 + th * 0.88),
            radius=tw * 0.08,
            fill=accent,
            outline=INK,
            width=max(2, stroke - 3),
        )
    elif outfit_type == "vest":
        # White shirt V + 3 flat buttons
        draw.polygon(
            [(cx - tw * 0.22, y0 + stroke * 0.4), (cx + tw * 0.22, y0 + stroke * 0.4), (cx, y0 + th * 0.36)],
            fill=SHIRT_WHITE,
            outline=INK,
            width=max(2, stroke - 3),
        )
        for bi in range(3):
            by = y0 + th * (0.48 + bi * 0.15)
            br = max(3, int(tw * 0.045))
            draw.ellipse((cx - br, by - br, cx + br, by + br), fill=INK)
    elif outfit_type == "uniform":
        # Collar + shoulder epaulettes + flat gold shield badge
        draw.polygon(
            [(cx - tw * 0.28, y0 + stroke * 0.4), (cx, y0 + th * 0.22), (cx - tw * 0.08, y0 + th * 0.30)],
            fill=accent,
            outline=INK,
            width=max(2, stroke - 4),
        )
        draw.polygon(
            [(cx + tw * 0.28, y0 + stroke * 0.4), (cx, y0 + th * 0.22), (cx + tw * 0.08, y0 + th * 0.30)],
            fill=accent,
            outline=INK,
            width=max(2, stroke - 4),
        )
        # Small flat tie
        draw.polygon(
            [(cx - tw * 0.05, y0 + th * 0.20), (cx + tw * 0.05, y0 + th * 0.20), (cx + tw * 0.08, y0 + th * 0.56), (cx, y0 + th * 0.65), (cx - tw * 0.08, y0 + th * 0.56)],
            fill=INK,
        )
        # Flat badge
        bx, by = cx + tw * 0.24, y0 + th * 0.42
        br = tw * 0.10
        draw.polygon(
            [(bx - br, by - br * 0.7), (bx + br, by - br * 0.7), (bx + br * 0.8, by + br * 0.4), (bx, by + br), (bx - br * 0.8, by + br * 0.4)],
            fill=GOLD_BADGE,
            outline=INK,
            width=max(2, stroke - 4),
        )
    elif outfit_type == "suit":
        # White shirt V + red tie + flat lapels
        draw.polygon(
            [(cx - tw * 0.25, y0 + stroke * 0.4), (cx + tw * 0.25, y0 + stroke * 0.4), (cx, y0 + th * 0.58)],
            fill=SHIRT_WHITE,
            outline=INK,
            width=max(2, stroke - 3),
        )
        draw.polygon(
            [(cx - tw * 0.07, y0 + th * 0.10), (cx + tw * 0.07, y0 + th * 0.10), (cx + tw * 0.10, y0 + th * 0.52), (cx, y0 + th * 0.66), (cx - tw * 0.10, y0 + th * 0.52)],
            fill=TIE_RED,
            outline=INK,
            width=max(2, stroke - 4),
        )
    elif outfit_type == "open_jacket":
        # Open coat revealing contrasting teal/white inner shirt + brass belt buckle (cowboy/detective vibe)
        draw.rectangle((cx - tw * 0.22, y0 + stroke * 0.3, cx + tw * 0.22, y1 - stroke * 0.3), fill=(20, 184, 166, 255), outline=INK, width=max(2, stroke - 3))
        by_belt = y1 - th * 0.18
        draw.rectangle((x0 + stroke * 0.3, by_belt, x1 - stroke * 0.3, by_belt + th * 0.11), fill=(68, 44, 24, 255), outline=INK, width=max(2, stroke - 4))
        br_x = tw * 0.11
        draw.ellipse((cx - br_x, by_belt - th * 0.02, cx + br_x, by_belt + th * 0.13), fill=GOLD_BADGE, outline=INK, width=max(2, stroke - 4))
    elif outfit_type == "apron":
        # Clean white chef/barista apron over shirt
        draw.rounded_rectangle((cx - tw * 0.34, y0 + th * 0.28, cx + tw * 0.34, y1 - stroke * 0.2), radius=tw * 0.08, fill=SHIRT_WHITE, outline=INK, width=max(2, stroke - 3))
        draw.line((cx - tw * 0.20, y0 + stroke * 0.3, cx - tw * 0.20, y0 + th * 0.28), fill=SHIRT_WHITE, width=max(3, stroke - 2))
        draw.line((cx + tw * 0.20, y0 + stroke * 0.3, cx + tw * 0.20, y0 + th * 0.28), fill=SHIRT_WHITE, width=max(3, stroke - 2))
        draw.line((x0 + stroke * 0.3, y0 + th * 0.44, x1 - stroke * 0.3, y0 + th * 0.44), fill=INK, width=max(2, stroke - 4))
    elif outfit_type == "fancy_vest":
        # White aristocrat vest with black buttons & red lapel flower (Mine Salting rich guy)
        draw.rounded_rectangle((x0 + stroke * 0.2, y0 + stroke * 0.2, x1 - stroke * 0.2, y1 - stroke * 0.2), radius=rad * 0.9, fill=SHIRT_WHITE, outline=INK, width=max(2, stroke - 3))
        for bi in range(4):
            by = y0 + th * (0.28 + bi * 0.16)
            br = max(3, int(tw * 0.045))
            draw.ellipse((cx - br, by - br, cx + br, by + br), fill=INK)
        rx_f, ry_f = cx + tw * 0.24, y0 + th * 0.26
        fr = max(4, tw * 0.09)
        draw.ellipse((rx_f - fr, ry_f - fr, rx_f + fr, ry_f + fr), fill=TIE_RED, outline=INK, width=max(2, stroke - 4))
    else:  # tshirt
        draw.arc(
            (cx - tw * 0.22, y0 - th * 0.06, cx + tw * 0.22, y0 + th * 0.18),
            10,
            170,
            fill=INK,
            width=max(2, stroke - 2),
        )

    # Draw clipped directional cel-shadow + rim light on bean torso (cardshade style)
    if mood_light:
        sh_col = MOOD_SHADOW_TINTS.get(mood_light, (15, 23, 42, 36))
        rim_col = MOOD_RIM_COLORS.get(mood_light, (255, 255, 255, 175))
        t_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        td = ImageDraw.Draw(t_layer)
        # Shadow band along back/bottom side (opposite top-right key light)
        td.rounded_rectangle((x0, y0, x1 - tw * 0.48, y1 + th * 0.04), radius=rad * 0.9, fill=sh_col)
        td.ellipse((x0 - tw * 0.08, y1 - th * 0.36, x1 + tw * 0.08, y1 + th * 0.25), fill=sh_col)
        # Rim light highlight along lit top-right edge
        rim_w = max(3, int(stroke * 0.72))
        td.arc((x0 + rim_w, y0 + rim_w, x1 - rim_w, y1 - rim_w), 270, 358, fill=rim_col, width=rim_w)
        # Clip cleanly inside torso shape
        mask = Image.new("L", img.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((x0 + stroke * 0.35, y0 + stroke * 0.35, x1 - stroke * 0.35, y1 - stroke * 0.35), radius=max(1, rad - stroke * 0.3), fill=255)
        img.paste(Image.alpha_composite(img, t_layer), (0, 0), mask)

    # Re-stroke torso rim cleanly with variable bottom weight (hand-inked pen look)
    draw.rounded_rectangle((x0, y0, x1, y1), radius=rad, outline=INK, width=stroke)
    draw.arc((x0, y1 - rad * 2.0, x1, y1), 15, 165, fill=INK, width=int(round(stroke * 1.28)))


def _draw_prop(
    draw: ImageDraw.ImageDraw,
    prop: str,
    hx: float,
    hy: float,
    hr: float,
    stroke: int,
) -> None:
    """Draw a crisp flat-2D hand-held prop attached to the character's right hand."""
    key = resolve_prop_name(prop)
    if key == "none":
        return
    sw = max(3, int(stroke * 0.78))
    if key == "magnifier":
        # Classic detective magnifying glass for "Người Que Giải Mã"
        handle_end = (hx + hr * 0.38, hy - hr * 0.38)
        _draw_round_stroke(draw, [(hx - hr * 0.04, hy + hr * 0.04), handle_end], max(4, int(stroke * 1.05)), fill=(180, 83, 9, 255))
        _draw_round_stroke(draw, [(hx - hr * 0.04, hy + hr * 0.04), handle_end], max(2, int(stroke * 0.45)), fill=INK)
        lcx, lcy = hx + hr * 0.54, hy - hr * 0.58
        lr = hr * 0.34
        draw.ellipse((lcx - lr, lcy - lr, lcx + lr, lcy + lr), fill=(186, 230, 253, 215), outline=INK, width=sw + 1)
        draw.arc((lcx - lr * 0.65, lcy - lr * 0.65, lcx + lr * 0.65, lcy + lr * 0.65), 195, 255, fill=WHITE, width=max(2, int(stroke * 0.5)))
    elif key == "bulb":
        # Glowing yellow idea bulb with rays
        bcx, bcy = hx + hr * 0.08, hy - hr * 0.52
        br = hr * 0.30
        for ang in (-140, -90, -40, 10, 170):
            rad_a = math.radians(ang)
            r0, r1 = br * 1.25, br * 1.72
            draw.line((bcx + math.cos(rad_a) * r0, bcy + math.sin(rad_a) * r0, bcx + math.cos(rad_a) * r1, bcy + math.sin(rad_a) * r1), fill=(245, 158, 11, 255), width=max(3, int(stroke * 0.65)))
        draw.ellipse((bcx - br, bcy - br, bcx + br, bcy + br), fill=(254, 240, 138, 255), outline=INK, width=sw)
        draw.rounded_rectangle((bcx - br * 0.46, bcy + br * 0.72, bcx + br * 0.46, bcy + br * 1.22), radius=br * 0.16, fill=(148, 163, 184, 255), outline=INK, width=max(2, sw - 1))
        draw.arc((bcx - br * 0.55, bcy - br * 0.55, bcx + br * 0.55, bcy + br * 0.55), 195, 260, fill=WHITE, width=max(2, int(stroke * 0.45)))
    elif key == "phone":
        pw, ph = hr * 0.38, hr * 0.66
        px0, py0 = hx - pw * 0.32, hy - ph * 0.74
        draw.rounded_rectangle((px0, py0, px0 + pw, py0 + ph), radius=pw * 0.20, fill=(30, 41, 59, 255), outline=INK, width=sw)
        draw.rounded_rectangle((px0 + pw * 0.14, py0 + ph * 0.12, px0 + pw * 0.86, py0 + ph * 0.82), radius=pw * 0.08, fill=(56, 189, 248, 255))
        draw.line((px0 + pw * 0.28, py0 + ph * 0.30, px0 + pw * 0.72, py0 + ph * 0.30), fill=WHITE, width=max(2, int(stroke * 0.38)))
        draw.line((px0 + pw * 0.28, py0 + ph * 0.48, px0 + pw * 0.62, py0 + ph * 0.48), fill=WHITE, width=max(2, int(stroke * 0.38)))
    elif key == "pointer_stick":
        end_p = (hx + hr * 1.05, hy - hr * 0.95)
        _draw_round_stroke(draw, [(hx - hr * 0.10, hy + hr * 0.10), end_p], max(4, int(stroke * 0.88)), fill=INK)
        tr = hr * 0.10
        draw.ellipse((end_p[0] - tr, end_p[1] - tr, end_p[0] + tr, end_p[1] + tr), fill=(239, 68, 68, 255), outline=INK, width=max(2, sw - 2))
    elif key == "book":
        bw, bh = hr * 0.56, hr * 0.66
        bx0, by0 = hx - bw * 0.22, hy - bh * 0.62
        draw.rounded_rectangle((bx0, by0, bx0 + bw, by0 + bh), radius=bw * 0.10, fill=(37, 99, 235, 255), outline=INK, width=sw)
        draw.rectangle((bx0 + bw * 0.12, by0 + bh * 0.10, bx0 + bw * 0.22, by0 + bh * 0.90), fill=(191, 219, 254, 255))
        draw.line((bx0 + bw * 0.36, by0 + bh * 0.30, bx0 + bw * 0.80, by0 + bh * 0.30), fill=WHITE, width=max(2, int(stroke * 0.42)))
        draw.line((bx0 + bw * 0.36, by0 + bh * 0.48, bx0 + bw * 0.72, by0 + bh * 0.48), fill=WHITE, width=max(2, int(stroke * 0.42)))
    elif key == "coffee":
        cw_p, ch_p = hr * 0.38, hr * 0.44
        cx0, cy0 = hx - cw_p * 0.42, hy - ch_p * 0.52
        draw.polygon(
            [(cx0, cy0), (cx0 + cw_p, cy0), (cx0 + cw_p * 0.86, cy0 + ch_p), (cx0 + cw_p * 0.14, cy0 + ch_p)],
            fill=WHITE,
            outline=INK,
            width=sw,
        )
        draw.polygon(
            [(cx0 + cw_p * 0.05, cy0 + ch_p * 0.34), (cx0 + cw_p * 0.95, cy0 + ch_p * 0.34), (cx0 + cw_p * 0.90, cy0 + ch_p * 0.72), (cx0 + cw_p * 0.10, cy0 + ch_p * 0.72)],
            fill=(249, 115, 22, 255),
            outline=INK,
            width=max(2, sw - 2),
        )
        draw.rounded_rectangle((cx0 - cw_p * 0.08, cy0 - ch_p * 0.14, cx0 + cw_p * 1.08, cy0 + ch_p * 0.06), radius=ch_p * 0.06, fill=(100, 116, 139, 255), outline=INK, width=max(2, sw - 2))
    elif key == "stamp":
        # Classic red rubber stamp held upright/ready
        base_w, base_h = hr * 0.62, hr * 0.22
        bx0, by0 = hx - base_w * 0.50, hy - hr * 0.08
        # Stamp pad base (dark red rubber + bright red housing)
        draw.rounded_rectangle((bx0, by0, bx0 + base_w, by0 + base_h), radius=hr * 0.06, fill=(220, 38, 38, 255), outline=INK, width=sw)
        draw.rectangle((bx0 + base_w * 0.08, by0 + base_h * 0.72, bx0 + base_w * 0.92, by0 + base_h * 1.05), fill=(127, 29, 29, 255), outline=INK, width=max(2, sw - 2))
        # Tapered wooden/red handle & knob
        draw.polygon(
            [(hx - hr * 0.14, by0), (hx + hr * 0.14, by0), (hx + hr * 0.10, by0 - hr * 0.34), (hx - hr * 0.10, by0 - hr * 0.34)],
            fill=(185, 28, 28, 255),
            outline=INK,
            width=sw,
        )
        kr = hr * 0.16
        draw.ellipse((hx - kr, by0 - hr * 0.54 - kr * 0.4, hx + kr, by0 - hr * 0.54 + kr * 1.6), fill=(239, 68, 68, 255), outline=INK, width=sw)
    elif key == "invoice":
        # Crisp white paper invoice sheet with folded corner, lines, and red seal circle (zero text)
        pw, ph = hr * 0.64, hr * 0.82
        px0, py0 = hx - pw * 0.36, hy - ph * 0.72
        fold = pw * 0.24
        draw.polygon(
            [(px0, py0), (px0 + pw - fold, py0), (px0 + pw, py0 + fold), (px0 + pw, py0 + ph), (px0, py0 + ph)],
            fill=(248, 250, 252, 255),
            outline=INK,
            width=sw,
        )
        draw.polygon(
            [(px0 + pw - fold, py0), (px0 + pw - fold, py0 + fold), (px0 + pw, py0 + fold)],
            fill=(203, 213, 225, 255),
            outline=INK,
            width=max(2, sw - 2),
        )
        # Abstract header bar + invoice rows (no readable words)
        draw.rectangle((px0 + pw * 0.14, py0 + ph * 0.14, px0 + pw * 0.62, py0 + ph * 0.21), fill=(249, 115, 22, 255))
        for ry in (0.34, 0.46, 0.58):
            draw.line((px0 + pw * 0.14, py0 + ph * ry, px0 + pw * 0.84, py0 + ph * ry), fill=(100, 116, 139, 255), width=max(2, int(stroke * 0.40)))
        # Red approval stamp seal circle
        sr = pw * 0.15
        scx, scy = px0 + pw * 0.68, py0 + ph * 0.76
        draw.ellipse((scx - sr, scy - sr, scx + sr, scy + sr), outline=(220, 38, 38, 255), width=max(2, int(stroke * 0.52)))
    elif key == "map":
        # The hand grips the lower-left fold of the map.
        x, y = hx - .12 * hr, hy - .94 * hr
        for i, color in enumerate(("#ffedbc", "#edd79b", "#ffedbc")):
            a = x + i * .44 * hr
            b = a + .44 * hr
            z = y + (i % 2) * .12 * hr
            top = y + (1 - i % 2) * .12 * hr
            draw.polygon([(a, z), (b, top), (b, top + .95*hr), (a, z + .95*hr)],
                         fill=color, outline=INK, width=sw)
        _draw_round_stroke(draw, [(x + .12*hr, y + .75*hr), (x + .52*hr, y + .55*hr),
                                  (x + .78*hr, y + .71*hr), (x + hr, y + .36*hr)], sw, fill=(57, 124, 91, 255))
        draw.ellipse((x+.90*hr, y+.24*hr, x+1.10*hr, y+.44*hr), fill="#dc2626", outline=INK, width=sw)
    elif key == "blueprint":
        # Rolled architectural blueprint tube (blue cylinder with white grid stripe)
        tw, th = hr * 0.24, hr * 0.92
        bx0, by0 = hx - tw * 0.5, hy - th * 0.72
        draw.rounded_rectangle((bx0, by0, bx0 + tw, by0 + th), radius=tw * 0.35, fill=(37, 99, 235, 255), outline=INK, width=sw)
        draw.ellipse((bx0, by0 - tw * 0.15, bx0 + tw, by0 + tw * 0.35), fill=(191, 219, 254, 255), outline=INK, width=max(2, sw - 2))
        draw.rectangle((bx0, by0 + th * 0.44, bx0 + tw, by0 + th * 0.52), fill=(248, 250, 252, 255))
    elif key == "car_key":
        # Sleek modern car key fob with metallic ring
        draw.ellipse((hx - hr * 0.10, hy - hr * 0.42, hx + hr * 0.10, hy - hr * 0.22), outline=(148, 163, 184, 255), width=max(2, int(stroke * 0.55)))
        fw, fh = hr * 0.28, hr * 0.44
        draw.rounded_rectangle((hx - fw * 0.5, hy - hr * 0.26, hx + fw * 0.5, hy - hr * 0.26 + fh), radius=fw * 0.30, fill=(30, 41, 59, 255), outline=INK, width=sw)
        draw.ellipse((hx - fw * 0.18, hy - hr * 0.14, hx + fw * 0.18, hy - hr * 0.02), fill=(56, 189, 248, 255))
    elif key == "remote":
        # Compact black TV/memory remote with glowing red REPEAT button
        rw, rh = hr * 0.50, hr * 0.88
        rx0, ry0 = hx - rw * 0.35, hy - rh * 0.72
        draw.rounded_rectangle((rx0, ry0, rx0 + rw, ry0 + rh), radius=max(6, int(hr * 0.14)), fill=(30, 41, 59, 255), outline=INK, width=max(3, int(stroke * 0.72)))
        draw.ellipse((rx0 + rw * 0.28, ry0 + rh * 0.14, rx0 + rw * 0.72, ry0 + rh * 0.42), fill=(220, 38, 38, 255), outline=INK, width=max(2, int(stroke * 0.50)))
        for by_f in (0.54, 0.70, 0.84):
            draw.rounded_rectangle((rx0 + rw * 0.22, ry0 + rh * by_f, rx0 + rw * 0.78, ry0 + rh * (by_f + 0.08)), radius=3, fill=(148, 163, 184, 255))
    elif key == "frying_pan":
        # Black non-stick frying pan with sunny-side-up fried egg held in hand
        _draw_round_stroke(draw, [(hx - hr * 0.06, hy + hr * 0.04), (hx + hr * 0.34, hy - hr * 0.24)], max(5, int(stroke * 1.15)), fill=(30, 41, 59, 255))
        pcx, pcy = hx + hr * 0.62, hy - hr * 0.42
        prx, pry = hr * 0.44, hr * 0.36
        draw.ellipse((pcx - prx, pcy - pry, pcx + prx, pcy + pry), fill=(15, 23, 42, 255), outline=INK, width=sw)
        draw.ellipse((pcx - prx * 0.84, pcy - pry * 0.80, pcx + prx * 0.84, pcy + pry * 0.80), fill=(30, 41, 59, 255))
        # Crispy white egg + bright golden yolk
        draw.ellipse((pcx - prx * 0.62, pcy - pry * 0.56, pcx + prx * 0.58, pcy + pry * 0.56), fill=(255, 255, 255, 255), outline=(226, 232, 240, 255), width=max(2, sw - 2))
        yr = pry * 0.32
        draw.ellipse((pcx - yr, pcy - yr, pcx + yr, pcy + yr), fill=(250, 204, 21, 255), outline=(217, 119, 6, 255), width=max(2, sw - 2))


def _draw_headgear(
    draw: ImageDraw.ImageDraw,
    hcx: float,
    hcy: float,
    hr: float,
    headgear: str,
    stroke: int,
) -> None:
    if headgear == "none":
        return
    if headgear == "antenna":
        base_x = hcx
        base_y = hcy - hr * 0.96
        tip_x = hcx + hr * 0.10
        tip_y = base_y - hr * 0.56
        draw.rounded_rectangle(
            (base_x - hr * 0.13, base_y - hr * 0.12, base_x + hr * 0.13, base_y + hr * 0.06),
            radius=hr * 0.05,
            fill=ANTENNA_GREY,
            outline=INK,
            width=max(2, stroke - 3),
        )
        _draw_round_stroke(draw, [(base_x, base_y - hr * 0.06), (tip_x, tip_y)], max(4, int(stroke * 0.85)), INK)
        _draw_round_stroke(draw, [(base_x, base_y - hr * 0.06), (tip_x, tip_y)], max(2, int(stroke * 0.4)), ANTENNA_GREY)
        br = hr * 0.16
        draw.ellipse((tip_x - br, tip_y - br, tip_x + br, tip_y + br), fill=ANTENNA_TIP, outline=INK, width=max(2, stroke - 2))
    elif headgear == "security_cap":
        # Flat blue cap crown + forward brim
        crown = (hcx - hr * 0.92, hcy - hr * 1.24, hcx + hr * 0.90, hcy - hr * 0.34)
        draw.pieslice(crown, 180, 360, fill=HAT_BLUE, outline=INK, width=stroke)
        draw.rectangle((hcx - hr * 0.90, hcy - hr * 0.82, hcx + hr * 0.88, hcy - hr * 0.58), fill=HAT_BLUE, outline=INK, width=stroke)
        # Forward visor pointing right
        draw.polygon(
            [(hcx - hr * 0.10, hcy - hr * 0.62), (hcx + hr * 1.26, hcy - hr * 0.54), (hcx + hr * 1.18, hcy - hr * 0.40), (hcx - hr * 0.10, hcy - hr * 0.48)],
            fill=HAT_DARK,
            outline=INK,
            width=stroke,
        )
        # Gold shield emblem
        ex, ey = hcx + hr * 0.28, hcy - hr * 0.84
        er = hr * 0.14
        draw.polygon(
            [(ex - er, ey - er * 0.7), (ex + er, ey - er * 0.7), (ex + er * 0.7, ey + er * 0.5), (ex, ey + er), (ex - er * 0.7, ey + er * 0.5)],
            fill=GOLD_BADGE,
            outline=INK,
            width=max(2, stroke - 3),
        )
    elif headgear == "engineer_hat":
        # Rounded striped cap
        draw.pieslice(
            (hcx - hr * 0.90, hcy - hr * 1.32, hcx + hr * 0.90, hcy - hr * 0.32),
            180,
            360,
            fill=HAT_BLUE,
            outline=INK,
            width=stroke,
        )
        for sx in (-0.42, -0.14, 0.14, 0.42):
            draw.line(
                (hcx + hr * sx, hcy - hr * 1.26, hcx + hr * sx, hcy - hr * 0.62),
                fill=WHITE,
                width=max(3, int(stroke * 0.75)),
            )
        draw.pieslice(
            (hcx - hr * 0.90, hcy - hr * 1.32, hcx + hr * 0.90, hcy - hr * 0.32),
            180,
            360,
            outline=INK,
            width=stroke,
        )
        draw.rounded_rectangle(
            (hcx - hr * 0.96, hcy - hr * 0.70, hcx + hr * 1.18, hcy - hr * 0.52),
            radius=hr * 0.08,
            fill=HAT_BLUE,
            outline=INK,
            width=stroke,
        )
    elif headgear == "top_hat":
        draw.rounded_rectangle(
            (hcx - hr * 1.02, hcy - hr * 0.76, hcx + hr * 1.02, hcy - hr * 0.58),
            radius=hr * 0.08,
            fill=HAT_DARK,
            outline=INK,
            width=stroke,
        )
        draw.rounded_rectangle(
            (hcx - hr * 0.62, hcy - hr * 1.62, hcx + hr * 0.62, hcy - hr * 0.68),
            radius=hr * 0.06,
            fill=HAT_DARK,
            outline=INK,
            width=stroke,
        )
        draw.rectangle(
            (hcx - hr * 0.62, hcy - hr * 0.98, hcx + hr * 0.62, hcy - hr * 0.80),
            fill=TIE_RED,
            outline=INK,
            width=max(2, stroke - 2),
        )
    elif headgear == "cowboy_hat":
        tan = (212, 163, 115, 255)
        band = (120, 74, 42, 255)
        draw.pieslice((hcx - hr * 0.72, hcy - hr * 1.48, hcx + hr * 0.72, hcy - hr * 0.44), 180, 360, fill=tan, outline=INK, width=stroke)
        draw.rectangle((hcx - hr * 0.70, hcy - hr * 0.92, hcx + hr * 0.70, hcy - hr * 0.76), fill=band, outline=INK, width=max(2, stroke - 3))
        draw.rounded_rectangle((hcx - hr * 1.28, hcy - hr * 0.78, hcx + hr * 1.28, hcy - hr * 0.56), radius=hr * 0.12, fill=tan, outline=INK, width=stroke)
    elif headgear == "bowler_hat":
        dark = (30, 41, 59, 255)
        draw.pieslice((hcx - hr * 0.78, hcy - hr * 1.46, hcx + hr * 0.78, hcy - hr * 0.42), 180, 360, fill=dark, outline=INK, width=stroke)
        draw.rounded_rectangle((hcx - hr * 1.08, hcy - hr * 0.78, hcx + hr * 1.08, hcy - hr * 0.58), radius=hr * 0.10, fill=dark, outline=INK, width=stroke)
    elif headgear == "chef_hat":
        for ox, oy, rr in ((-0.46, -1.16, 0.42), (0.0, -1.32, 0.48), (0.46, -1.16, 0.42)):
            draw.ellipse((hcx + hr * (ox - rr), hcy + hr * (oy - rr), hcx + hr * (ox + rr), hcy + hr * (oy + rr)), fill=WHITE, outline=INK, width=stroke)
        draw.rectangle((hcx - hr * 0.66, hcy - hr * 1.08, hcx + hr * 0.66, hcy - hr * 0.58), fill=WHITE, outline=INK, width=stroke)
    elif headgear == "captain_cap":
        navy = (30, 58, 138, 255)
        draw.pieslice((hcx - hr * 0.96, hcy - hr * 1.32, hcx + hr * 0.96, hcy - hr * 0.42), 180, 360, fill=navy, outline=INK, width=stroke)
        draw.rectangle((hcx - hr * 0.88, hcy - hr * 0.82, hcx + hr * 0.88, hcy - hr * 0.58), fill=navy, outline=INK, width=stroke)
        draw.polygon([(hcx - hr * 0.15, hcy - hr * 0.60), (hcx + hr * 1.22, hcy - hr * 0.50), (hcx + hr * 1.10, hcy - hr * 0.36), (hcx - hr * 0.15, hcy - hr * 0.46)], fill=INK)
        draw.ellipse((hcx - hr * 0.16, hcy - hr * 1.08, hcx + hr * 0.16, hcy - hr * 0.78), fill=TIE_RED, outline=GOLD_BADGE, width=max(2, stroke - 2))
    elif headgear == "pirate_hat":
        dark = (23, 23, 35, 255)
        draw.polygon([(hcx - hr * 1.24, hcy - hr * 0.62), (hcx - hr * 0.30, hcy - hr * 1.38), (hcx + hr * 0.35, hcy - hr * 1.42), (hcx + hr * 1.24, hcy - hr * 0.62)], fill=dark, outline=INK, width=stroke)
        draw.line((hcx - hr * 1.16, hcy - hr * 0.68, hcx + hr * 1.16, hcy - hr * 0.68), fill=GOLD_BADGE, width=max(3, stroke - 2))
        draw.ellipse((hcx - hr * 0.16, hcy - hr * 1.12, hcx + hr * 0.16, hcy - hr * 0.82), fill=WHITE, outline=INK, width=max(2, stroke - 3))
    elif headgear == "bandana":
        teal = (13, 148, 136, 255)
        draw.pieslice((hcx - hr * 0.96, hcy - hr * 1.04, hcx + hr * 0.96, hcy + hr * 0.10), 180, 360, fill=teal, outline=INK, width=stroke)
        draw.line((hcx - hr * 0.96, hcy - hr * 0.48, hcx + hr * 0.96, hcy - hr * 0.48), fill=WHITE, width=max(3, int(stroke * 0.7)))
        for dx in (-0.45, 0.0, 0.45):
            draw.ellipse((hcx + hr * (dx - 0.06), hcy - hr * 0.78, hcx + hr * (dx + 0.06), hcy - hr * 0.66), fill=WHITE)
    elif headgear == "short_hair":
        brown = (84, 56, 38, 255)
        draw.pieslice((hcx - hr * 1.02, hcy - hr * 1.06, hcx + hr * 1.02, hcy - hr * 0.04), 180, 360, fill=brown, outline=INK, width=stroke)
    elif headgear == "ponytail":
        hair = (72, 46, 34, 255)
        draw.ellipse((hcx - hr * 1.38, hcy - hr * 0.56, hcx - hr * 0.76, hcy + hr * 0.24), fill=hair, outline=INK, width=stroke)
        draw.pieslice((hcx - hr * 1.02, hcy - hr * 1.04, hcx + hr * 1.02, hcy - hr * 0.06), 180, 360, fill=hair, outline=INK, width=stroke)
        draw.ellipse((hcx - hr * 1.00, hcy - hr * 0.52, hcx - hr * 0.78, hcy - hr * 0.30), fill=TIE_RED, outline=INK, width=max(2, stroke - 3))
    elif headgear == "headphones":
        cup = (51, 65, 85, 255)
        draw.arc((hcx - hr * 1.06, hcy - hr * 1.14, hcx + hr * 1.06, hcy + hr * 0.40), 180, 360, fill=cup, width=max(5, int(stroke * 1.5)))
        for sx in (-1, 1):
            draw.rounded_rectangle((hcx + sx * hr * 0.96 - hr * 0.16, hcy - hr * 0.30, hcx + sx * hr * 0.96 + hr * 0.16, hcy + hr * 0.24), radius=hr * 0.10, fill=cup, outline=INK, width=max(2, stroke - 2))
    elif headgear == "iron_helmet":
        steel = (148, 163, 184, 255)
        draw.pieslice((hcx - hr * 1.04, hcy - hr * 1.18, hcx + hr * 1.04, hcy - hr * 0.14), 180, 360, fill=steel, outline=INK, width=stroke)
        draw.polygon([(hcx - hr * 0.14, hcy - hr * 1.16), (hcx, hcy - hr * 1.52), (hcx + hr * 0.14, hcy - hr * 1.16)], fill=steel, outline=INK, width=max(2, stroke - 2))
        draw.line((hcx - hr * 1.04, hcy - hr * 0.62, hcx + hr * 1.04, hcy - hr * 0.62), fill=INK, width=stroke)
    elif headgear == "glasses":
        # Drawn cleanly around eyes (slightly shifted right unless front)
        pass


def _draw_facial_hair(
    draw: ImageDraw.ImageDraw,
    hcx: float,
    hcy: float,
    hr: float,
    facing: str,
    facial_hair: str,
    stroke: int,
) -> None:
    key = _norm_enum(facial_hair, FACIAL_HAIRS, "none")
    if key == "none":
        return
    fx_shift = 0.0 if facing == "front" else hr * (.43 if facing == "profile" else .14)
    mx = hcx + fx_shift
    my = hcy + hr * 0.20
    hair = (62, 42, 30, 255)
    if key == "mustache":
        draw.polygon([(mx - hr * 0.34, my + hr * 0.08), (mx - hr * 0.16, my - hr * 0.04), (mx, my + hr * 0.02), (mx + hr * 0.16, my - hr * 0.04), (mx + hr * 0.34, my + hr * 0.08), (mx, my + hr * 0.10)], fill=hair, outline=INK, width=max(2, stroke - 3))
    elif key == "handlebar":
        pts = [(mx - hr * 0.44, my - hr * 0.04), (mx - hr * 0.22, my + hr * 0.10), (mx, my + hr * 0.02), (mx + hr * 0.22, my + hr * 0.10), (mx + hr * 0.44, my - hr * 0.04)]
        _draw_round_stroke(draw, pts, max(4, int(stroke * 1.2)), fill=INK)
    elif key == "beard":
        draw.pieslice((mx - hr * 0.62, hcy + hr * 0.08, mx + hr * 0.62, hcy + hr * 1.06), 0, 180, fill=hair, outline=INK, width=max(2, stroke - 2))
    elif key == "stubble":
        for ox, oy in ((-0.26, 0.42), (-0.12, 0.50), (0.0, 0.54), (0.14, 0.50), (0.28, 0.42), (-0.18, 0.34), (0.20, 0.34)):
            rr = max(2, hr * 0.026)
            draw.ellipse((mx + hr * ox - rr, hcy + hr * oy - rr, mx + hr * ox + rr, hcy + hr * oy + rr), fill=hair)


def compute_glasses_geometry(
    hcx: float,
    hcy: float,
    hr: float,
    facing: str,
    stroke: int = 5,
    *,
    supersample: int = 1,
) -> dict[str, float]:
    """Guarantee non-overlapping circular lenses with a visible bridge across ALL head turns.

    Invariant: eye_spacing >= 2 * lens_radius + bridge_width and bridge_width >= 4px * supersample.
    """
    ss = max(1, int(supersample))
    f = str(facing or "front").strip().lower()
    lens_radius = hr * 0.215
    bridge_width = max(4.0 * ss, hr * 0.095)
    eye_spacing = max(hr * 0.56, 2.0 * lens_radius + bridge_width)
    raw_shift_map = {
        "front": 0.0,
        "top_down": 0.0,
        "low_angle": 0.0,
        "closeup_face": 0.0,
        "right": hr * 0.11,
        "three_quarter_right": hr * 0.11,
        "profile": hr * 0.14,
        "side": hr * 0.14,
        "side_right": hr * 0.14,
        "left": -hr * 0.11,
        "three_quarter_left": -hr * 0.11,
        "side_left": -hr * 0.14,
    }
    raw_shift = raw_shift_map.get(f, hr * 0.10)
    max_shift = max(0.0, hr * 0.92 - eye_spacing * 0.5 - lens_radius)
    fx_shift = max(-max_shift, min(max_shift, raw_shift))
    eye_y = hcy + (hr * 0.10 if f == "top_down" else (-hr * 0.10 if f == "low_angle" else -hr * 0.04))
    lx = hcx + fx_shift - eye_spacing * 0.5
    rx = hcx + fx_shift + eye_spacing * 0.5
    return {
        "fx_shift": fx_shift,
        "eye_y": eye_y,
        "lx": lx,
        "rx": rx,
        "lens_radius": lens_radius,
        "bridge_width": bridge_width,
        "eye_spacing": eye_spacing,
        "gw": float(max(3, int(stroke * 0.85))),
    }


def _draw_round_glasses(
    draw: ImageDraw.ImageDraw,
    hcx: float,
    hr: float,
    facing: str,
    geom: dict[str, float],
) -> None:
    lx, rx = geom["lx"], geom["rx"]
    eye_y = geom["eye_y"]
    gr = geom["lens_radius"]
    gw = max(3, int(round(geom["gw"])))
    arm_y = eye_y - hr * 0.06
    f = str(facing or "front").strip().lower()
    if f in {"front", "top_down", "low_angle", "closeup_face"}:
        draw.line((max(hcx - hr * 0.96, lx - gr - hr * 0.16), arm_y, lx - gr, eye_y), fill=INK, width=gw)
        draw.line((rx + gr, eye_y, min(hcx + hr * 0.96, rx + gr + hr * 0.16), arm_y), fill=INK, width=gw)
    elif f in {"left", "three_quarter_left", "side_left"}:
        draw.line((rx + gr, eye_y, min(hcx + hr * 0.96, rx + gr + hr * 0.22), arm_y), fill=INK, width=gw)
    else:
        draw.line((max(hcx - hr * 0.96, lx - gr - hr * 0.22), arm_y, lx - gr, eye_y), fill=INK, width=gw)
    draw.ellipse((lx - gr, eye_y - gr, lx + gr, eye_y + gr), outline=INK, width=gw)
    draw.ellipse((rx - gr, eye_y - gr, rx + gr, eye_y + gr), outline=INK, width=gw)
    # Crisp horizontal bridge connecting the two circular rims with guaranteed non-zero gap
    draw.line((lx + gr, eye_y, rx - gr, eye_y), fill=INK, width=gw)


def _draw_face(
    draw: ImageDraw.ImageDraw,
    hcx: float,
    hcy: float,
    hr: float,
    expression: str,
    facing: str,
    headgear: str,
    stroke: int,
    blink: bool = False,
    talk_open: bool = False,
    facial_hair: str = "none",
    intensity: float = 1.0,
) -> None:
    if str(facing or "").strip().lower() == "back":
        return
    geom = compute_glasses_geometry(hcx, hcy, hr, facing, stroke, supersample=max(1, round(hr / 100)))
    fx_shift = geom["fx_shift"]
    eye_y = geom["eye_y"]
    lx, rx = geom["lx"], geom["rx"]
    brow_y = eye_y - hr * 0.25
    brow_w = max(3, int(stroke * 0.92))
    mouth_x = hcx + fx_shift
    mouth_y = eye_y + hr * 0.36

    if blink and expression not in ("happy", "wink", "bliss_smile", "slumped", "sighing"):
        # Natural closed-eye blink line (drawn over clean head)
        for ex in (lx, rx):
            _draw_round_stroke(draw, [(ex - hr * 0.13, eye_y + hr * 0.02), (ex + hr * 0.13, eye_y + hr * 0.02)], max(3, int(stroke * 0.85)))
        if expression == "shocked":
            mr_x, mr_y = hr * 0.18, hr * 0.22
            draw.ellipse((mouth_x - mr_x, mouth_y - mr_y * 0.7, mouth_x + mr_x, mouth_y + mr_y), fill=(30, 41, 59, 255), outline=INK, width=stroke)
        elif expression == "angry_purple":
            _draw_round_stroke(draw, [(lx - hr * 0.22, brow_y - hr * 0.10), (lx + hr * 0.18, brow_y + hr * 0.10)], brow_w + 2)
            _draw_round_stroke(draw, [(rx - hr * 0.18, brow_y + hr * 0.10), (rx + hr * 0.22, brow_y - hr * 0.10)], brow_w + 2)
            pts = [
                (mouth_x - hr * 0.28, mouth_y + hr * 0.06),
                (mouth_x - hr * 0.14, mouth_y - hr * 0.06),
                (mouth_x, mouth_y + hr * 0.06),
                (mouth_x + hr * 0.14, mouth_y - hr * 0.06),
                (mouth_x + hr * 0.28, mouth_y + hr * 0.06),
            ]
            _draw_round_stroke(draw, pts, max(3, int(stroke * 0.85)))
        else:
            _draw_round_stroke(draw, [(lx - hr * 0.14, brow_y), (lx + hr * 0.14, brow_y - hr * 0.03)], brow_w)
            _draw_round_stroke(draw, [(rx - hr * 0.14, brow_y - hr * 0.03), (rx + hr * 0.14, brow_y)], brow_w)
            draw.arc((mouth_x - hr * 0.18, mouth_y - hr * 0.12, mouth_x + hr * 0.18, mouth_y + hr * 0.12), 20, 160, fill=INK, width=max(3, int(stroke * 0.8)))
        _draw_facial_hair(draw, hcx, hcy, hr, facing, facial_hair, stroke)
        if headgear == "glasses":
            _draw_round_glasses(draw, hcx, hr, facing, geom)
        return

    drew_ext = draw_extended_expression(
        draw, hcx, hcy, hr, expression, lx, rx, eye_y, brow_y, mouth_x, mouth_y,
        stroke, INK, WHITE, SWEAT_CYAN, SWEAT_GLINT, STEAM_WHITE, intensity=intensity,
    )
    if drew_ext:
        pass
    elif expression == "shocked":
        er = hr * 0.16
        for ex in (lx, rx):
            draw.ellipse((ex - er, eye_y - er, ex + er, eye_y + er), fill=WHITE, outline=INK, width=stroke)
            pr = er * 0.36
            draw.ellipse((ex - pr, eye_y - pr, ex + pr, eye_y + pr), fill=INK)
        # Raised startled brows
        _draw_round_stroke(draw, [(lx - hr * 0.18, brow_y - hr * 0.12), (lx + hr * 0.12, brow_y - hr * 0.22)], brow_w)
        _draw_round_stroke(draw, [(rx - hr * 0.12, brow_y - hr * 0.22), (rx + hr * 0.18, brow_y - hr * 0.12)], brow_w)
        # Open O mouth
        mr_x, mr_y = hr * 0.18, hr * 0.22
        draw.ellipse((mouth_x - mr_x, mouth_y - mr_y * 0.7, mouth_x + mr_x, mouth_y + mr_y), fill=(30, 41, 59, 255), outline=INK, width=stroke)
    elif expression == "angry_purple":
        # Intense dot eyes + heavy V brows
        for ex in (lx, rx):
            er = hr * 0.095
            draw.ellipse((ex - er, eye_y - er, ex + er, eye_y + er), fill=INK)
        _draw_round_stroke(draw, [(lx - hr * 0.22, brow_y - hr * 0.10), (lx + hr * 0.18, brow_y + hr * 0.10)], brow_w + 2)
        _draw_round_stroke(draw, [(rx - hr * 0.18, brow_y + hr * 0.10), (rx + hr * 0.22, brow_y - hr * 0.10)], brow_w + 2)
        # Gritting zigzag mouth
        pts = [
            (mouth_x - hr * 0.28, mouth_y + hr * 0.06),
            (mouth_x - hr * 0.14, mouth_y - hr * 0.06),
            (mouth_x, mouth_y + hr * 0.06),
            (mouth_x + hr * 0.14, mouth_y - hr * 0.06),
            (mouth_x + hr * 0.28, mouth_y + hr * 0.06),
        ]
        _draw_round_stroke(draw, pts, max(3, int(stroke * 0.85)))
        # Comic white steam puffs pushed high/outer above ears so they never merge with panicking fists
        for side in (-1, 1):
            px = hcx + side * hr * 1.32
            py = hcy - hr * 0.72
            for ox, oy, rr in ((0, 0, hr * 0.16), (side * hr * 0.16, -hr * 0.14, hr * 0.13), (side * hr * 0.28, -hr * 0.02, hr * 0.10)):
                draw.ellipse((px + ox - rr, py + oy - rr, px + ox + rr, py + oy + rr), fill=STEAM_WHITE, outline=INK, width=max(2, stroke - 4))
    elif expression == "smug":
        for ex in (lx, rx):
            draw.ellipse((ex - hr * 0.085, eye_y - hr * 0.06, ex + hr * 0.085, eye_y + hr * 0.06), fill=INK)
        # One brow flat, one raised high
        _draw_round_stroke(draw, [(lx - hr * 0.18, brow_y + hr * 0.02), (lx + hr * 0.14, brow_y + hr * 0.06)], brow_w)
        _draw_round_stroke(draw, [(rx - hr * 0.14, brow_y - hr * 0.10), (rx + hr * 0.18, brow_y - hr * 0.16)], brow_w)
        # Asymmetric smug smirk
        draw.arc((mouth_x - hr * 0.24, mouth_y - hr * 0.16, mouth_x + hr * 0.32, mouth_y + hr * 0.18), 15, 145, fill=INK, width=max(3, int(stroke * 0.85)))
    elif expression == "suspicious":
        # Squinting narrow eyes
        for ex in (lx, rx):
            draw.line((ex - hr * 0.13, eye_y, ex + hr * 0.13, eye_y), fill=INK, width=brow_w + 2)
            draw.ellipse((ex - hr * 0.06, eye_y, ex + hr * 0.06, eye_y + hr * 0.10), fill=INK)
        _draw_round_stroke(draw, [(lx - hr * 0.18, brow_y - hr * 0.02), (lx + hr * 0.16, brow_y + hr * 0.08)], brow_w)
        _draw_round_stroke(draw, [(rx - hr * 0.16, brow_y + hr * 0.06), (rx + hr * 0.18, brow_y - hr * 0.06)], brow_w)
        draw.line((mouth_x - hr * 0.18, mouth_y + hr * 0.04, mouth_x + hr * 0.22, mouth_y - hr * 0.02), fill=INK, width=max(3, int(stroke * 0.82)))
    elif expression == "sweating":
        for ex in (lx, rx):
            draw.ellipse((ex - hr * 0.08, eye_y - hr * 0.11, ex + hr * 0.08, eye_y + hr * 0.11), fill=INK)
        _draw_round_stroke(draw, [(lx - hr * 0.18, brow_y + hr * 0.04), (lx + hr * 0.14, brow_y - hr * 0.08)], brow_w)
        _draw_round_stroke(draw, [(rx - hr * 0.14, brow_y - hr * 0.08), (rx + hr * 0.18, brow_y + hr * 0.04)], brow_w)
        draw.arc((mouth_x - hr * 0.24, mouth_y, mouth_x + hr * 0.24, mouth_y + hr * 0.28), 200, 340, fill=INK, width=max(3, int(stroke * 0.85)))
        # Giant cyan sweat drop near forehead
        sx, sy = hcx - hr * 0.62, hcy - hr * 0.42
        draw.polygon([(sx, sy - hr * 0.26), (sx - hr * 0.14, sy + hr * 0.02), (sx + hr * 0.14, sy + hr * 0.02)], fill=SWEAT_CYAN, outline=INK, width=max(2, stroke - 3))
        draw.ellipse((sx - hr * 0.14, sy - hr * 0.06, sx + hr * 0.14, sy + hr * 0.18), fill=SWEAT_CYAN, outline=INK, width=max(2, stroke - 3))
        draw.ellipse((sx - hr * 0.06, sy + hr * 0.00, sx + hr * 0.01, sy + hr * 0.09), fill=SWEAT_GLINT)
    elif expression == "happy":
        for ex in (lx, rx):
            draw.arc((ex - hr * 0.13, eye_y - hr * 0.12, ex + hr * 0.13, eye_y + hr * 0.10), 190, 350, fill=INK, width=brow_w + 1)
        # Cheerful open mouth matching brand mascot (dark cavity + warm coral tongue + black outline)
        m_box = (mouth_x - hr * 0.29, mouth_y - hr * 0.16, mouth_x + hr * 0.29, mouth_y + hr * 0.30)
        draw.pieslice(m_box, 0, 180, fill=(30, 41, 59, 255), outline=INK, width=stroke)
        draw.ellipse((mouth_x - hr * 0.16, mouth_y + hr * 0.08, mouth_x + hr * 0.16, mouth_y + hr * 0.27), fill=(244, 114, 114, 255))
        draw.arc(m_box, 0, 180, fill=INK, width=stroke)
    elif expression == "wink":
        # Left eye open dot, right eye wink chevron
        draw.ellipse((lx - hr * 0.09, eye_y - hr * 0.12, lx + hr * 0.09, eye_y + hr * 0.12), fill=INK)
        _draw_round_stroke(draw, [(rx - hr * 0.14, eye_y - hr * 0.06), (rx + hr * 0.06, eye_y), (rx - hr * 0.14, eye_y + hr * 0.08)], brow_w)
        _draw_round_stroke(draw, [(lx - hr * 0.16, brow_y - hr * 0.04), (lx + hr * 0.14, brow_y - hr * 0.08)], brow_w)
        draw.arc((mouth_x - hr * 0.22, mouth_y - hr * 0.16, mouth_x + hr * 0.28, mouth_y + hr * 0.18), 10, 165, fill=INK, width=max(3, int(stroke * 0.85)))
    elif expression == "cold_bot":
        for ex in (lx, rx):
            draw.ellipse((ex - hr * 0.08, eye_y - hr * 0.08, ex + hr * 0.08, eye_y + hr * 0.08), fill=INK)
        draw.line((mouth_x - hr * 0.20, mouth_y + hr * 0.02, mouth_x + hr * 0.20, mouth_y + hr * 0.02), fill=INK, width=max(3, int(stroke * 0.85)))
    elif expression == "grit_teeth":
        # Wide panicked eyes + clenched white teeth grid (Ricks Clips signature panic)
        er = hr * 0.16
        for ex in (lx, rx):
            draw.ellipse((ex - er, eye_y - er, ex + er, eye_y + er), fill=WHITE, outline=INK, width=stroke)
            pr = er * 0.34
            draw.ellipse((ex - pr, eye_y - pr, ex + pr, eye_y + pr), fill=INK)
        _draw_round_stroke(draw, [(lx - hr * 0.20, brow_y - hr * 0.08), (lx + hr * 0.16, brow_y + hr * 0.06)], brow_w)
        _draw_round_stroke(draw, [(rx - hr * 0.16, brow_y + hr * 0.06), (rx + hr * 0.20, brow_y - hr * 0.08)], brow_w)
        tx0, ty0, tx1, ty1 = mouth_x - hr * 0.30, mouth_y - hr * 0.11, mouth_x + hr * 0.30, mouth_y + hr * 0.15
        draw.rounded_rectangle((tx0, ty0, tx1, ty1), radius=hr * 0.08, fill=WHITE, outline=INK, width=stroke)
        draw.line((tx0, (ty0 + ty1) / 2, tx1, (ty0 + ty1) / 2), fill=INK, width=max(2, int(stroke * 0.55)))
        for frac in (0.25, 0.50, 0.75):
            vx = tx0 + (tx1 - tx0) * frac
            draw.line((vx, ty0, vx, ty1), fill=INK, width=max(2, int(stroke * 0.5)))
    elif expression == "bliss_smile":
        # Happy ^ eyes + serene gentle smile (victory / twist ending)
        for ex in (lx, rx):
            _draw_round_stroke(draw, [(ex - hr * 0.14, eye_y + hr * 0.04), (ex, eye_y - hr * 0.10), (ex + hr * 0.14, eye_y + hr * 0.04)], brow_w + 1)
        draw.arc((mouth_x - hr * 0.24, mouth_y - hr * 0.12, mouth_x + hr * 0.24, mouth_y + hr * 0.18), 10, 170, fill=INK, width=max(3, int(stroke * 0.85)))
    else:  # neutral
        for ex in (lx, rx):
            draw.ellipse((ex - hr * 0.085, eye_y - hr * 0.11, ex + hr * 0.085, eye_y + hr * 0.11), fill=INK)
        _draw_round_stroke(draw, [(lx - hr * 0.14, brow_y), (lx + hr * 0.14, brow_y - hr * 0.03)], brow_w)
        _draw_round_stroke(draw, [(rx - hr * 0.14, brow_y - hr * 0.03), (rx + hr * 0.14, brow_y)], brow_w)
        draw.arc((mouth_x - hr * 0.18, mouth_y - hr * 0.12, mouth_x + hr * 0.18, mouth_y + hr * 0.12), 20, 160, fill=INK, width=max(3, int(stroke * 0.8)))

    if talk_open and not blink:
        if expression in ("shocked", "grit_teeth", "angry_purple", "sweating"):
            # Panicked / angry talk mouth: tall alarmed oval or yelling D-shape (NEVER a happy smile!)
            cover_fill = PURPLE_HEAD if expression == "angry_purple" else WHITE
            draw.ellipse((mouth_x - hr * 0.34, mouth_y - hr * 0.24, mouth_x + hr * 0.34, mouth_y + hr * 0.34), fill=cover_fill)
            mr_x, mr_y = hr * 0.20, hr * 0.24
            draw.ellipse((mouth_x - mr_x, mouth_y - mr_y * 0.75, mouth_x + mr_x, mouth_y + mr_y * 1.05), fill=(30, 41, 59, 255), outline=INK, width=max(3, int(stroke * 0.90)))
            # Small lower teeth/tongue hint for alarmed shout (no upbeat grin arc)
            draw.rounded_rectangle((mouth_x - mr_x * 0.62, mouth_y - mr_y * 0.62, mouth_x + mr_x * 0.62, mouth_y - mr_y * 0.22), radius=max(2, int(hr * 0.04)), fill=WHITE)
        else:
            if expression == "happy":
                draw.ellipse((mouth_x - hr * .34, mouth_y - hr * .23, mouth_x + hr * .34, mouth_y + hr * .33), fill=WHITE)
            t_box = (mouth_x - hr * 0.21, mouth_y - hr * 0.10, mouth_x + hr * 0.21, mouth_y + hr * 0.22)
            draw.ellipse((mouth_x - hr * 0.24, mouth_y - hr * 0.14, mouth_x + hr * 0.24, mouth_y + hr * 0.25), fill=WHITE)
            draw.pieslice(t_box, 0, 180, fill=(30, 41, 59, 255), outline=INK, width=max(3, int(stroke * 0.88)))
            draw.ellipse((mouth_x - hr * 0.11, mouth_y + hr * 0.07, mouth_x + hr * 0.11, mouth_y + hr * 0.20), fill=(244, 114, 114, 255))
            draw.arc(t_box, 0, 180, fill=INK, width=max(3, int(stroke * 0.88)))
            draw.line((t_box[0], (t_box[1] + t_box[3]) / 2, t_box[2], (t_box[1] + t_box[3]) / 2), fill=INK, width=max(3, int(stroke * 0.82)))

    _draw_facial_hair(draw, hcx, hcy, hr, facing, facial_hair, stroke)
    if headgear == "glasses":
        _draw_round_glasses(draw, hcx, hr, facing, geom)


def _draw_chest_icon(
    draw: ImageDraw.ImageDraw,
    chest_icon: str,
    cx: float,
    cy: float,
    tw: float,
    stroke: int,
) -> None:
    """Draw a crisp small role-identifying vector icon ('eye' or 'brain') centered on a character's chest."""
    icon = str(chest_icon or "").strip().lower()
    if icon == "eye":
        ew = tw * 0.34
        eh = tw * 0.21
        pts_top = [
            (cx - ew, cy),
            (cx - ew * 0.45, cy - eh),
            (cx + ew * 0.45, cy - eh),
            (cx + ew, cy),
            (cx + ew * 0.45, cy + eh),
            (cx - ew * 0.45, cy + eh),
        ]
        draw.polygon(pts_top, fill=(255, 255, 255, 255), outline=INK, width=max(2, stroke - 4))
        ir = tw * 0.135
        draw.ellipse((cx - ir, cy - ir, cx + ir, cy + ir), fill=(14, 165, 233, 255), outline=INK, width=max(2, stroke - 5))
        pr = tw * 0.068
        draw.ellipse((cx - pr, cy - pr, cx + pr, cy + pr), fill=INK)
        dr = max(2.0, tw * 0.032)
        draw.ellipse((cx + pr * 0.2, cy - pr * 0.9, cx + pr * 0.2 + dr * 2, cy - pr * 0.9 + dr * 2), fill=(255, 255, 255, 255))
    elif icon == "brain":
        bw = tw * 0.29
        bh = tw * 0.22
        pink = (249, 168, 212, 255)
        ow = max(2, int(round(stroke * 0.52)))
        draw.ellipse((cx - bw, cy - bh * 0.82, cx + bw * 0.10, cy + bh * 0.82), fill=pink, outline=INK, width=ow)
        draw.ellipse((cx - bw * 0.10, cy - bh * 0.82, cx + bw, cy + bh * 0.82), fill=pink, outline=INK, width=ow)
        # Clean inner center fill + thin delicate sulci folds
        draw.ellipse((cx - bw * 0.52, cy - bh * 0.65, cx + bw * 0.52, cy + bh * 0.65), fill=pink)
        draw.line((cx, cy - bh * 0.62, cx, cy + bh * 0.62), fill=INK, width=max(2, ow - 1))
        thin = max(2, int(round(ow * 0.65)))
        draw.arc((cx - bw * 0.72, cy - bh * 0.42, cx - bw * 0.14, cy + bh * 0.10), 170, 340, fill=INK, width=thin)
        draw.arc((cx + bw * 0.14, cy - bh * 0.42, cx + bw * 0.72, cy + bh * 0.10), 200, 10, fill=INK, width=thin)


def render_stickman_rgba(
    spec: dict[str, Any],
    *,
    target_height: int = 720,
    supersample: int = 4,
    mood_light: str | None = None,
    blink: bool = False,
    talk_open: bool = False,
    lighting: BgLighting | None = None,
) -> Image.Image:
    """Render a crisp flat-2D stickman character on transparent RGBA using 4x supersampling."""
    archetype = spec.get("character_archetype")
    if archetype:
        preset = resolve_archetype(archetype)
        spec = {"outfit_type": preset.outfit_type, "outfit_color": preset.outfit_color,
                "headgear": preset.headgear, **spec}
    outfit_type = _norm_enum(spec.get("outfit_type"), OUTFIT_TYPES, "hoodie")
    raw_outfit_color = _parse_hex(spec.get("outfit_color"), (14, 165, 233, 255))
    effective_mood = mood_light if mood_light is not None else spec.get("scene_mood_light")
    mood_key = str(effective_mood).strip().lower() if effective_mood else None
    if mood_key not in MOOD_RIM_COLORS:
        mood_key = "daylight"
    outfit_color = _apply_ambient_tint(raw_outfit_color, mood_key)
    headgear = _norm_enum(spec.get("headgear"), HEADGEARS, "none")
    facial_hair = _norm_enum(spec.get("facial_hair"), FACIAL_HAIRS, "none")
    prop = _norm_enum(spec.get("prop"), PROPS, "none")
    raw_expr = spec.get("expression")
    expression = resolve_expression(raw_expr)
    if expression not in EXPRESSIONS:
        expression = "neutral"
    expr_intensity = float(spec.get("expression_intensity") or 1.0)
    pose = _norm_enum(spec.get("pose"), POSES, "standing")
    # Expression Lock: never render a happy/smiling face on a panicking pose.
    if pose == "panicking" and expression in ("happy", "bliss_smile", "wink", "smug"):
        expression = "shocked"
    raw_view = str(spec.get("view_id") or "").strip().lower()
    facing = _norm_enum(spec.get("facing"), FACINGS, "right")
    if raw_view in ("back", "top_down", "low_angle", "three_quarter_left", "three_quarter_right", "side_left", "side_right"):
        if raw_view in ("three_quarter_left", "side_left"):
            facing = "left"
        elif raw_view in ("three_quarter_right", "side_right"):
            facing = "right"
        elif raw_view in ("front", "back", "top_down", "low_angle"):
            facing = "front"

    ss = max(1, int(supersample))
    base_h = max(180, int(target_height))
    if pose == "faceplant":
        w_ratio = 1.05
    elif pose == "sitting":
        w_ratio = 0.96 if prop != "none" else 0.90
    elif prop == "map" or (prop != "none" and pose in ("pointing_side", "pushing")):
        w_ratio = 1.18
    elif prop != "none":
        w_ratio = 0.96
    else:
        w_ratio = 0.78
    base_w = int(round(base_h * w_ratio))
    cw, ch = base_w * ss, base_h * ss

    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    cx = cw * (0.44 if pose == "sitting" else 0.50)
    hr = ch * 0.175
    head_shift = -cw * 0.04 if pose == "leaning" else 0.0
    hcx = cx + head_shift
    hcy = ch * (0.42 if pose == "sitting" else 0.345)

    stroke = max(4, int(round(ch * 0.0145)))
    limb_w = max(5, int(round(ch * 0.019)))
    hand_r = ch * 0.024

    torso_top = hcy + hr * (0.86 if pose == "sitting" else 0.88)
    torso_w = hr * 1.18
    torso_h = ch * (0.21 if pose == "sitting" else 0.22)
    hip_y = torso_top + torso_h * (0.88 if pose == "sitting" else 0.90)
    foot_y = ch * 0.94

    # 1. Stick legs & flat shoes
    if pose == "sitting":
        knee_y = hip_y - ch * 0.015
        l_pts = [
            (cx - torso_w * 0.16, hip_y),
            (cx + hr * 0.74, knee_y),
            (cx + hr * 0.88, foot_y),
        ]
        r_pts = [
            (cx + torso_w * 0.20, hip_y + ch * 0.01),
            (cx + hr * 1.06, knee_y + ch * 0.015),
            (cx + hr * 1.24, foot_y),
        ]
    elif pose == "leaning":
        l_pts = [(cx - torso_w * 0.22, hip_y), (cx - torso_w * 0.42, hip_y + (foot_y - hip_y) * 0.52), (cx - torso_w * 0.36, foot_y)]
        r_pts = [(cx + torso_w * 0.22, hip_y), (cx + torso_w * 0.34, hip_y + (foot_y - hip_y) * 0.55), (cx + torso_w * 0.48, foot_y)]
    elif pose == "panicking":
        l_pts = [(cx - torso_w * 0.22, hip_y), (cx - torso_w * 0.50, hip_y + (foot_y - hip_y) * 0.48), (cx - torso_w * 0.34, foot_y - ch * 0.03)]
        r_pts = [(cx + torso_w * 0.22, hip_y), (cx + torso_w * 0.52, hip_y + (foot_y - hip_y) * 0.50), (cx + torso_w * 0.44, foot_y)]
    else:
        l_pts = [(cx - torso_w * 0.22, hip_y), (cx - torso_w * 0.28, hip_y + (foot_y - hip_y) * 0.52), (cx - torso_w * 0.32, foot_y)]
        r_pts = [(cx + torso_w * 0.22, hip_y), (cx + torso_w * 0.30, hip_y + (foot_y - hip_y) * 0.52), (cx + torso_w * 0.36, foot_y)]

    if not spec.get("_rig_body"):
        _draw_round_stroke(draw, l_pts, limb_w)
        _draw_round_stroke(draw, r_pts, limb_w)
    for fx, fy in (() if spec.get("_rig_body") else (l_pts[-1], r_pts[-1])):
        draw.ellipse((fx - hr * 0.14, fy - hr * 0.11, fx + hr * 0.24, fy + hr * 0.09), fill=INK)

    # 2. Arms behind/around torso depending on pose
    ls = (cx - torso_w * 0.46, torso_top + torso_h * 0.20)
    rs = (cx + torso_w * 0.46, torso_top + torso_h * 0.20)
    if pose == "sitting":
        la = [ls, (ls[0] - hr * 0.36, ls[1] + hr * 0.52), (ls[0] - hr * 0.46, foot_y - ch * 0.025)]
        ra = [rs, (rs[0] + hr * 0.30, rs[1] + hr * 0.40), (cx + hr * 0.80, hip_y - ch * 0.03)]
    elif pose == "pointing_up":
        la = [ls, (ls[0] - hr * 0.36, ls[1] + hr * 0.48), (ls[0] - hr * 0.26, ls[1] + hr * 0.90)]
        ra = [rs, (rs[0] + hr * 0.54, rs[1] - hr * 0.26), (rs[0] + hr * 0.62, hcy - hr * 0.55)]
    elif pose == "pointing_side":
        la = [ls, (ls[0] - hr * 0.40, ls[1] + hr * 0.42), (ls[0] - hr * 0.18, ls[1] + hr * 0.80)]
        ra = [rs, (rs[0] + hr * 0.62, rs[1] - hr * 0.08), (rs[0] + hr * 1.18, rs[1] - hr * 0.18)]
    elif pose == "pushing":
        # Avoid crossing left arm straight across the torso when facing front
        if facing == "front":
            la = [ls, (ls[0] - hr * 0.42, ls[1] + hr * 0.16), (ls[0] - hr * 0.66, ls[1] + hr * 0.04)]
            ra = [rs, (rs[0] + hr * 0.42, rs[1] + hr * 0.16), (rs[0] + hr * 0.66, rs[1] + hr * 0.04)]
        else:
            la = [ls, (ls[0] + hr * 0.32, ls[1] + hr * 0.18), (rs[0] + hr * 0.72, ls[1] + hr * 0.05)]
            ra = [rs, (rs[0] + hr * 0.58, rs[1] - hr * 0.06), (rs[0] + hr * 1.05, rs[1] - hr * 0.04)]
    elif pose == "shrug":
        la = [ls, (ls[0] - hr * .55, ls[1] + hr * .38), (ls[0] - hr * 1.08, ls[1] - hr * .10)]
        ra = [rs, (rs[0] + hr * .55, rs[1] + hr * .38), (rs[0] + hr * 1.08, rs[1] - hr * .10)]
    elif pose == "celebrating":
        la = [ls, (ls[0] - hr * 0.46, ls[1] - hr * 0.40), (ls[0] - hr * 0.56, hcy - hr * 0.92)]
        ra = [rs, (rs[0] + hr * 0.46, rs[1] - hr * 0.40), (rs[0] + hr * 0.56, hcy - hr * 0.92)]
    elif pose == "panicking":
        la = [ls, (ls[0] - hr * 0.56, hcy + hr * 0.18), (hcx - hr * 0.96, hcy - hr * 0.36)]
        ra = [rs, (rs[0] + hr * 0.56, hcy + hr * 0.18), (hcx + hr * 0.96, hcy - hr * 0.36)]
        # Comic panic lines near hands
        for sx in (-1, 1):
            px = hcx + sx * hr * 1.24
            draw.line((px, hcy - hr * 0.54, px + sx * hr * 0.22, hcy - hr * 0.74), fill=INK, width=max(2, stroke - 3))
            draw.line((px + sx * hr * 0.05, hcy - hr * 0.26, px + sx * hr * 0.28, hcy - hr * 0.34), fill=INK, width=max(2, stroke - 3))
    elif pose == "leaning":
        la = [ls, (ls[0] - hr * 0.46, ls[1] + hr * 0.46), (ls[0] - hr * 0.06, ls[1] + hr * 0.86)]
        ra = [rs, (rs[0] + hr * 0.50, rs[1] + hr * 0.38), (rs[0] + hr * 0.10, rs[1] + hr * 0.76)]
    else:  # standing
        la = [ls, (ls[0] - hr * 0.34, ls[1] + hr * 0.46), (ls[0] - hr * 0.26, ls[1] + hr * 0.92)]
        ra = [rs, (rs[0] + hr * 0.34, rs[1] + hr * 0.46), (rs[0] + hr * 0.26, rs[1] + hr * 0.92)]

    # 3. Bean-shaped flat torso (with clipped cel-shading + rim light)
    _draw_bean_torso(draw, cx, torso_top, torso_w, torso_h, outfit_type, outfit_color, stroke, img=img, mood_light=mood_key)
    chest_icon = str(spec.get("chest_icon") or "").strip().lower()
    if chest_icon in {"eye", "brain"}:
        _draw_chest_icon(draw, chest_icon, cx, torso_top + torso_h * 0.44, torso_w, stroke)

    # 4. Draw arms, optional hand-held prop & round white cartoon hands cleanly over torso edges
    if not spec.get("_rig_body"):
        _draw_round_stroke(draw, la, limb_w)
        _draw_round_stroke(draw, ra, limb_w)
        _draw_hand(draw, la[-1][0], la[-1][1], hand_r, max(2, stroke - 3))
        _draw_prop(draw, prop, ra[-1][0], ra[-1][1], hr, stroke)
        _draw_hand(draw, ra[-1][0], ra[-1][1], hand_r, max(2, stroke - 3))

    # 5. Oversized flat round head (pure white, angry_purple, or pink brain mascot)
    is_brain_mascot = headgear == "brain" or str(spec.get("character_archetype") or "").strip().lower() == "brain_staff"
    if is_brain_mascot:
        brain_pink = (249, 168, 212, 255)
        brain_deep = (236, 72, 153, 255)
        # Cute lobed brain silhouette with thick black outline
        lobes = [
            (-0.56, -0.34, 0.62), (0.56, -0.34, 0.62),
            (-0.26, -0.58, 0.56), (0.26, -0.58, 0.56),
            (-0.52, 0.16, 0.58), (0.52, 0.16, 0.58),
            (0.0, -0.02, 0.88),
        ]
        for ox, oy, rr in lobes:
            lx0, ly0 = hcx + hr * (ox - rr), hcy + hr * (oy - rr)
            lx1, ly1 = hcx + hr * (ox + rr), hcy + hr * (oy + rr)
            draw.ellipse((lx0, ly0, lx1, ly1), fill=brain_pink, outline=INK, width=stroke)
        for ox, oy, rr in lobes:
            lx0, ly0 = hcx + hr * (ox - rr) + stroke * 0.6, hcy + hr * (oy - rr) + stroke * 0.6
            lx1, ly1 = hcx + hr * (ox + rr) - stroke * 0.6, hcy + hr * (oy + rr) - stroke * 0.6
            draw.ellipse((lx0, ly0, lx1, ly1), fill=brain_pink)
        # Delicate brain sulci folds (top/side only so face stays clean)
        fold_w = max(3, int(round(stroke * 0.62)))
        draw.line((hcx, hcy - hr * 0.98, hcx, hcy - hr * 0.50), fill=brain_deep, width=fold_w)
        draw.arc((hcx - hr * 0.86, hcy - hr * 0.72, hcx - hr * 0.16, hcy - hr * 0.20), 170, 350, fill=brain_deep, width=fold_w)
        draw.arc((hcx + hr * 0.16, hcy - hr * 0.72, hcx + hr * 0.86, hcy - hr * 0.20), 190, 10, fill=brain_deep, width=fold_w)
        draw.arc((hcx - hr * 0.92, hcy - hr * 0.08, hcx - hr * 0.56, hcy + hr * 0.42), 110, 250, fill=brain_deep, width=fold_w)
        draw.arc((hcx + hr * 0.56, hcy - hr * 0.08, hcx + hr * 0.92, hcy + hr * 0.42), 290, 70, fill=brain_deep, width=fold_w)
    else:
        head_fill = PURPLE_HEAD if expression == "angry_purple" else WHITE
        draw.ellipse((hcx - hr, hcy - hr, hcx + hr, hcy + hr), fill=head_fill)
        # Clipped soft crescent shadow on bottom-back + rim highlight on top-front
        h_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        hd = ImageDraw.Draw(h_layer)
        sh_col = MOOD_SHADOW_TINTS[mood_key]
        rim_col = MOOD_RIM_COLORS[mood_key]
        hd.ellipse((hcx - hr, hcy - hr, hcx + hr, hcy + hr), fill=sh_col)
        hd.ellipse((hcx - hr * 0.84, hcy - hr * 1.12, hcx + hr * 1.24, hcy + hr * 0.90), fill=(0, 0, 0, 0))
        rim_w = max(4, int(round(stroke * 0.85)))
        hd.arc((hcx - hr + rim_w, hcy - hr + rim_w, hcx + hr - rim_w, hcy + hr - rim_w), 275, 355, fill=rim_col, width=rim_w)
        h_mask = Image.new("L", img.size, 0)
        ImageDraw.Draw(h_mask).ellipse((hcx - hr + stroke * 0.3, hcy - hr + stroke * 0.3, hcx + hr - stroke * 0.3, hcy + hr - stroke * 0.3), fill=255)
        img.paste(Image.alpha_composite(img, h_layer), (0, 0), h_mask)
        # Variable-weight ink outline (slightly thicker bottom arc like hand-inked pen)
        draw.ellipse((hcx - hr, hcy - hr, hcx + hr, hcy + hr), outline=INK, width=stroke)
        draw.arc((hcx - hr, hcy - hr, hcx + hr, hcy + hr), 18, 162, fill=INK, width=int(round(stroke * 1.28)))

    # 6. Headgear + Face (with facial_hair + lip-sync talk_open + 8 canonical views)
    if not is_brain_mascot:
        _draw_headgear(draw, hcx, hcy, hr, headgear, stroke)
    if raw_view == "back":
        face_direction = "back"
        # Clean hood/collar back seam on bald white head
        draw.arc((hcx - hr * 0.78, hcy + hr * 0.42, hcx + hr * 0.78, hcy + hr * 1.15), 205, 335, fill=INK, width=max(2, stroke // 2))
    elif raw_view in ("top_down", "low_angle"):
        face_direction = raw_view
    elif raw_view in ("side_left", "side_right") or spec.get("_profile"):
        face_direction = "profile"
    else:
        face_direction = facing
    _draw_face(
        draw, hcx, hcy, hr, expression, face_direction,
        "none" if is_brain_mascot else headgear, stroke,
        blink=blink, talk_open=talk_open, facial_hair=facial_hair, intensity=expr_intensity,
    )
    if spec.get("sunglasses"):
        sy_g = hcy - hr * 0.08
        for ox in (-0.34, 0.34):
            draw.rounded_rectangle(
                (hcx + hr * (ox - 0.28), sy_g - hr * 0.20, hcx + hr * (ox + 0.28), sy_g + hr * 0.16),
                radius=hr * 0.07, fill=(15, 23, 42, 255), outline=INK, width=max(3, stroke - 2),
            )
            draw.line((hcx + hr * (ox - 0.16), sy_g - hr * 0.08, hcx + hr * (ox + 0.02), sy_g - hr * 0.14),
                      fill=(148, 163, 184, 255), width=max(2, stroke // 3))
        draw.line((hcx - hr * 0.08, sy_g - hr * 0.05, hcx + hr * 0.08, sy_g - hr * 0.05), fill=INK, width=max(3, stroke - 2))

    draw_eyewear(draw, archetype, hcx, hcy, hr, facing, stroke, INK)

    # Rotation is strictly forbidden (rotation=0) unless pose is explicitly in AIRBORNE_POSES
    if pose in AIRBORNE_POSES:
        img = img.rotate(-18, expand=False, resample=Image.Resampling.BICUBIC)
    elif pose == "faceplant":
        turned = img.transpose(Image.Transpose.ROTATE_270)
        bounds = turned.getbbox()
        left = (cw - ch) // 2
        top = round(ch * .94) - bounds[3]
        img = Image.new("RGBA", (cw, ch))
        img.paste(turned, (left, top))
    elif pose == "lying_down":
        turned = img.transpose(Image.Transpose.ROTATE_90)
        bounds = turned.getbbox()
        turned = turned.crop(bounds)
        scale = min(1., cw * .98 / turned.width)
        turned = turned.resize((round(turned.width * scale), round(turned.height * scale)), Image.Resampling.LANCZOS)
        left = (cw - turned.width) // 2
        top = round(ch * .94) - turned.height
        img = Image.new("RGBA", (cw, ch))
        img.paste(turned, (left, top))

    # Mirror cleanly when facing left
    if facing == "left":
        img = ImageOps.mirror(img)

    sprite = img.resize((base_w, base_h), Image.Resampling.LANCZOS)
    if lighting:
        sprite = apply_character_lighting(sprite, lighting, spec.get("is_speaking", True))
    elif spec.get("dialogue") and not spec.get("is_speaking"):
        rgb = sprite.convert("RGB").point(lambda v: v * .85)
        rgb.putalpha(sprite.getchannel("A"))
        sprite = rgb
    if archetype == "crowd_npc":
        return crowd_layer(sprite)
    head_x = hcx / ss if facing != "left" else base_w - hcx / ss
    head_y = hcy / ss
    if pose == "faceplant":
        head_x, head_y = (left + ch - hcy) / ss, (top + hcx) / ss
        if facing == "left":
            head_x = base_w - head_x
    elif pose == "lying_down":
        head_x = (left + (hcy - bounds[0]) * scale) / ss
        head_y = (top + (cw - hcx - bounds[1]) * scale) / ss
        hr *= scale
        if facing == "left":
            head_x = base_w - head_x
    sprite.info["face"] = (head_x, head_y, hr / ss)
    return sprite


def fit_cover_rgba(img: Image.Image, width: int = 1080, height: int = 1920) -> Image.Image:
    """Scale and center-crop any image to exact full-bleed width x height RGBA (no black bars)."""
    return ImageOps.fit(img.convert("RGBA"), (width, height), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))


def _split_avoid_tail(prompt: str) -> tuple[str, str]:
    cleaned = str(prompt or "").strip().rstrip(".")
    m = re.search(r"\bAvoid:\s*(.*)$", cleaned, flags=re.IGNORECASE | re.DOTALL)
    if not m:
        return cleaned, ""
    avoid_tail = " Avoid: " + m.group(1).strip().rstrip(".") + "."
    return cleaned[: m.start()].strip().rstrip("."), avoid_tail


_BG_CHAR_ACTION_RE = re.compile(
    r"\b(?:close[- ]?up of\s+)?(?:a\s+|the\s+)?"
    r"(?:shop\s+owner|store\s+owner|man|woman|boss|villain|host|person|people|"
    r"character|stickman|stick\s+figure|worker|customer|judge|crowd)"
    r"\s+(?:holding|pointing|standing|sitting|waving|running|smiling|looking|talking|"
    r"slamming|sneaking|celebrating|crying|shouting|drawing|writing)\b"
    r"(?:(?!\b(?:in\s+front\s+of|inside|outside|behind|beside|near)\b)[^,.;])*",
    re.IGNORECASE,
)
_BG_SIGN_RE = re.compile(r"\b(?:rustic|wooden|storefront|shop|street)\s+sign(?:board)?\b", re.IGNORECASE)
_BG_WITH_SIGN_RE = re.compile(r"\bwith\s+a\s+sign\b", re.IGNORECASE)


def sanitize_background_prompt(prompt: str) -> str:
    """Strip character actions and readable signage wording from empty background prompts."""
    cleaned = str(prompt or "")
    if not cleaned:
        return ""
    cleaned = _BG_CHAR_ACTION_RE.sub("empty background stage", cleaned)
    cleaned = _BG_WITH_SIGN_RE.sub("with a blank unpainted wooden board", cleaned)
    cleaned = _BG_SIGN_RE.sub("blank unpainted wooden board with no text", cleaned)
    cleaned = re.sub(r"\s*,\s*,+", ", ", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned.strip(" ,.")


def merge_hard_bg_negative(negative_prompt: str | None) -> str:
    """Always prepend HARD_EMPTY_BG_NEGATIVE to background negative prompts (deduplicated)."""
    existing = str(negative_prompt or "").strip()
    if not existing:
        return HARD_EMPTY_BG_NEGATIVE
    low = existing.lower()
    if "no gibberish words" in low and "strictly no people" in low:
        return existing
    return f"{HARD_EMPTY_BG_NEGATIVE}, {existing}"


def _join_prompt_with_avoid(body: str, avoid_tail: str, max_len: int, *, ensure_hard_neg: bool = False) -> str:
    body_clean = body.strip().rstrip(".") + "."
    tail_raw = avoid_tail.strip()
    if ensure_hard_neg:
        neg_body = re.sub(r"^Avoid:\s*", "", tail_raw, flags=re.IGNORECASE).strip().rstrip(".")
        merged_neg = merge_hard_bg_negative(neg_body).rstrip(".")
        required_prefix = f" Avoid: {HARD_EMPTY_BG_NEGATIVE}."
        tail_raw = f" Avoid: {merged_neg}."
        if len(body_clean) + len(required_prefix) > max_len:
            keep = max(80, max_len - len(required_prefix) - 1)
            trimmed_body = body_clean[:keep]
            for sep in (". ", ", ", " "):
                pos = trimmed_body.rfind(sep)
                if pos > keep // 2:
                    trimmed_body = trimmed_body[:pos]
                    break
            body_clean = trimmed_body.strip(" ,.") + "."
            return body_clean + required_prefix
    full = body_clean + tail_raw
    if len(full) <= max_len:
        return full
    room = max_len - len(body_clean) - 10
    if room > 20 and tail_raw:
        trimmed = tail_raw[:room].rsplit(",", 1)[0].strip().rstrip(",") + "."
        return body_clean + trimmed
    return body_clean[:max_len]


def _lookup_location(location_bible: Any, location_id: str | None) -> dict[str, Any] | None:
    if not location_id:
        return None
    lid = str(location_id).strip()
    if not lid:
        return None
    if isinstance(location_bible, list):
        for entry in location_bible:
            if isinstance(entry, dict) and str(entry.get("id") or "").strip() == lid:
                return entry
    elif isinstance(location_bible, dict):
        entry = location_bible.get(lid)
        if isinstance(entry, dict):
            return entry
    return None


def enforce_stickman_bg_prompt(
    scene: dict[str, Any],
    location_bible: Any = None,
    prompt_override: str | None = None,
    max_len: int = 2048,
    bg_style_prompt: str | None = None,
) -> str:
    """Enforce Ricks Clips 4 golden rules on a 3D background prompt before image generation."""
    raw_prompt = prompt_override if prompt_override is not None else str(scene.get("image_prompt") or "")
    body, avoid_tail = _split_avoid_tail(raw_prompt)
    body = sanitize_background_prompt(body)

    raw_shot = str(scene.get("shot_type") or "").strip().lower()
    shot_type = raw_shot if raw_shot in SHOT_TYPES else ""
    if "stickman_overlay" in scene:
        has_characters = shot_type != "macro_object_only" and bool(scene.get("stickman_overlay"))
    else:
        has_characters = shot_type != "macro_object_only" and bool(scene.get("character_ids"))

    mood_raw = str(scene.get("scene_mood_light") or "").strip().lower()
    mood_key = mood_raw if mood_raw in SCENE_MOOD_LIGHTS else ""

    if has_characters:
        for pat, repl in _CHARACTER_FORBIDDEN_REWRITES:
            body = pat.sub(repl, body)
        body = re.sub(r"\s{2,}", " ", body).strip(" ,.")

        loc = _lookup_location(location_bible, scene.get("location_id"))
        if loc:
            loc_env = str(loc.get("environment") or "").strip().rstrip(".")
            if loc_env and loc_env[:28].lower() not in body.lower():
                body = f"Setting: {loc_env}. {body}" if body else f"Setting: {loc_env}"

        mood_clause = MOOD_PROMPT_CLAUSES.get(mood_key, "")
        cam_raw = str(scene.get("camera_angle") or "").strip().lower()
        cam_clause = {
            "window_frame": "framed looking through an indoor window or archway for layered depth",
            "low_angle": "subtle low-angle perspective looking slightly upward",
            "over_shoulder": "over-the-shoulder composition with soft foreground edge",
            "close_up": "tight close-up framing with soft blurred background",
            "dutch_tilt": "subtle tilted dutch-angle perspective for psychological tension",
        }.get(cam_raw, "")
        if cam_clause:
            mood_clause = f"{mood_clause}, {cam_clause}" if mood_clause else cam_clause
        if mood_clause and mood_clause[:20].lower() not in body.lower():
            body = f"{body}, {mood_clause}" if body else mood_clause

        if shot_type != "close_reaction":
            low_b = body.lower()
            if "3-zone" not in low_b and "darker lower floor" not in low_b:
                overlay = scene.get("stickman_overlay")
                first_pos = ""
                if isinstance(overlay, list) and overlay and isinstance(overlay[0], dict):
                    first_pos = str(overlay[0].get("position") or "").strip().lower()
                opposite_side = "left" if first_pos == "right" else "right"
                body = (
                    f"{body}, 3-zone vertical composition: atmospheric upper header, "
                    f"story focal prop on the {opposite_side}, slightly darker grounded lower floor for subtitle contrast"
                    if body
                    else f"3-zone vertical composition: atmospheric upper header, story focal prop on the {opposite_side}, slightly darker grounded lower floor for subtitle contrast"
                )

        lock_suffix = CLOSE_REACTION_BG_LOCK_SUFFIX if shot_type == "close_reaction" else CHARACTER_BG_LOCK_SUFFIX
        lower_body = body.lower()
        if shot_type == "close_reaction":
            if "bokeh" not in lower_body or "zero people" not in lower_body:
                body = f"{body}. {lock_suffix}" if body else lock_suffix
            elif "vertical 9:16" not in lower_body:
                body = f"{body}, vertical 9:16 portrait"
        else:
            if "ground plane" not in lower_body or "zero people" not in lower_body or "eye-level" not in lower_body:
                body = f"{body}. {lock_suffix}" if body else lock_suffix
            elif "vertical 9:16" not in lower_body:
                body = f"{body}, vertical 9:16 portrait"
    else:
        for pat, repl in _MACRO_NEON_REWRITES:
            body = pat.sub(repl, body)
        body = re.sub(r"\s{2,}", " ", body).strip(" ,.")
        lower_body = body.lower()
        if "zero people" not in lower_body and "no characters" not in lower_body:
            body = f"{body}. {MACRO_BG_LOCK_SUFFIX}" if body else MACRO_BG_LOCK_SUFFIX
        elif "vertical 9:16" not in lower_body:
            body = f"{body}, vertical 9:16 portrait"

    extra_style = str(bg_style_prompt or "").strip().rstrip(".")
    if extra_style and extra_style[:28].lower() not in body.lower():
        body = f"{body}. Style lock: {extra_style}" if body else extra_style

    return _join_prompt_with_avoid(body, avoid_tail, max_len, ensure_hard_neg=True)


def ensure_empty_bg_prompt(prompt: str, max_len: int = 2048) -> str:
    """Ensure AI background prompt describes an empty 3D scene with no characters."""
    body, avoid_tail = _split_avoid_tail(prompt)
    lower = body.lower()
    if "zero people" not in lower and "no characters" not in lower:
        body = f"{body}. {EMPTY_BG_SUFFIX}" if body else EMPTY_BG_SUFFIX
    elif "vertical 9:16" not in lower:
        body = f"{body}, vertical 9:16 portrait"
    return _join_prompt_with_avoid(body, avoid_tail, max_len, ensure_hard_neg=True)


def resolve_scene_characters(project: dict[str, Any], scene: dict[str, Any]) -> list[dict[str, Any]]:
    """Resolve final character render specs for a scene from stickman_cast + stickman_overlay."""
    raw_shot = str(scene.get("shot_type") or "").strip().lower()
    if raw_shot == "macro_object_only":
        return []  # Hard rule: never paste stickmen on macro object close-ups

    cast_raw = project.get("stickman_cast")
    cast_map: dict[str, dict[str, Any]] = {}
    if isinstance(cast_raw, list):
        for entry in cast_raw:
            if isinstance(entry, dict) and entry.get("id"):
                cast_map[str(entry["id"])] = entry
    elif isinstance(cast_raw, dict):
        for k, v in cast_raw.items():
            if isinstance(v, dict):
                cast_map[str(k)] = {"id": str(k), **v}

    overlay = scene.get("stickman_overlay")
    if isinstance(overlay, list):
        if not overlay:
            return []  # Explicitly empty: pure 3D object close-up
        raw_items = [x for x in overlay if isinstance(x, dict)]
    else:
        # Fallback if overlay omitted: use scene.character_ids
        char_ids = [str(cid) for cid in (scene.get("character_ids") or []) if str(cid).strip()]
        if not char_ids:
            return []
        default_positions = ["center"] if len(char_ids) == 1 else ["left", "right"]
        raw_items = [
            {
                "character_id": cid,
                "position": default_positions[i],
                "facing": "right" if default_positions[i] == "left" else ("left" if default_positions[i] == "right" else "front"),
            }
            for i, cid in enumerate(char_ids[:2])
        ]

    scene_mood = str(scene.get("scene_mood_light") or "").strip().lower() or None
    scene_ground = scene.get("ground_level_ratio")
    resolved: list[dict[str, Any]] = []
    leads = []
    crowd = []
    for item in raw_items:
        base = cast_map.get(str(item.get("character_id") or item.get("id") or ""), {})
        if (item.get("character_archetype") or base.get("character_archetype")) == "crowd_npc":
            crowd.append(item)
        else:
            leads.append(item)
    leads = leads[:2]
    speaker = scene.get("active_speaker_id")
    dialogue = speaker is not None
    if dialogue and speaker and not any((o.get("character_id") or o.get("id")) == speaker for o in leads):
        dialogue = False
    for item in crowd[:1] + leads:
        cid = str(item.get("character_id") or item.get("id") or "")
        base = cast_map.get(cid, {})
        archetype = item.get("character_archetype") or base.get("character_archetype")
        preset = resolve_archetype(archetype) if archetype else None
        is_crowd = archetype == "crowd_npc"
        if preset:
            saved = {} if item.get("character_archetype") else base
            base = {"outfit_type": preset.outfit_type, "outfit_color": preset.outfit_color,
                    "headgear": preset.headgear, **saved}
        default_scale = .86 if len(leads) == 1 else .74
        if preset:
            default_scale *= preset.scale
        eff_chest = str(item.get("chest_icon") or base.get("chest_icon") or "").strip().lower()
        eff_headgear = _norm_enum(item.get("headgear") or base.get("headgear"), HEADGEARS, "none")
        eff_outfit_color = str(item.get("outfit_color") or base.get("outfit_color") or "#0EA5E9")
        # Character Cast Lock: never allow brain_staff to appear as an anonymous blue stickman.
        if cid == "brain_staff" or "brain" in cid.lower():
            if not eff_chest:
                eff_chest = "brain"
            if eff_headgear == "none":
                eff_headgear = "brain"
            if eff_outfit_color.upper() == "#2563EB":
                eff_outfit_color = "#F472B6"
        resolved.append(
            {
                "id": cid or f"char_{len(resolved) + 1}",
                "outfit_type": _norm_enum(item.get("outfit_type") or base.get("outfit_type"), OUTFIT_TYPES, "hoodie"),
                "outfit_color": eff_outfit_color,
                "headgear": eff_headgear,
                "facial_hair": _norm_enum(item.get("facial_hair") or base.get("facial_hair"), FACIAL_HAIRS, "none"),
                "prop": resolve_prop_name(item.get("prop") or base.get("prop")),
                "chest_icon": eff_chest,
                **({"sunglasses": True} if item.get("sunglasses") or base.get("sunglasses") else {}),
                "expression": _norm_enum(resolve_expression(item.get("expression")), EXPRESSIONS, "neutral"),
                **({"expression_intensity": float(item["expression_intensity"])} if item.get("expression_intensity") is not None else {}),
                **({"view_id": str(item["view_id"]).strip().lower()} if item.get("view_id") else {}),
                "pose": resolve_pose_name(item.get("pose")),
                **({"opening_pose": resolve_pose_name(item.get("opening_pose") or item.get("setup_pose"))}
                   if item.get("opening_pose") or item.get("setup_pose") else {}),
                "position": _norm_enum(item.get("position"), POSITIONS, "center"),
                "facing": _norm_enum(item.get("facing"), FACINGS, "right"),
                "scale": float(item.get("scale") or default_scale),
                "character_archetype": archetype,
                "crowd": is_crowd,
                "dialogue": dialogue and not is_crowd and bool(speaker),
                "is_speaking": not is_crowd and (cid == speaker if dialogue else item is leads[0]),
                "y_anchor": float(item.get("y_anchor") or scene_ground or 0.665),
                **({"scene_mood_light": scene_mood} if scene_mood in SCENE_MOOD_LIGHTS else {}),
            }
        )
    if dialogue and speaker and len(leads) == 2:
        left, right = resolved[-2:]
        if left["position"] == "right" or right["position"] == "left":
            left, right = right, left
        if not leads[0].get("facing") and not leads[1].get("facing"):
            left["facing"], right["facing"] = "right", "left"
    return resolved


def actor_cache_key(project: dict, scene: dict) -> list:
    import os

    chars = resolve_scene_characters(project, scene)
    if scene.get("active_speaker_id") is None and not any(c.get("character_archetype") for c in chars):
        return []
    return [chars, os.getenv("ENABLE_AUTO_RIM_LIGHT", "true")]


def _resolve_char_height(
    spec: dict[str, Any],
    height: int,
    shot_type: str | None,
    char_count: int,
) -> int:
    raw_scale = max(0.55, min(1.05, float(spec.get("scale") or (0.86 if char_count == 1 else 0.74))))
    if shot_type in SHOT_LAYOUT_RULES:
        min_r, def_r, max_r, _ = SHOT_LAYOUT_RULES[shot_type]
        # Map scale 0.55..1.05 smoothly inside the shot-type's allowed height ratio band
        t = (raw_scale - 0.55) / 0.50
        ratio = min_r + t * (max_r - min_r)
        if char_count == 2:
            ratio = max(min_r, min(max_r, ratio * 0.92))
        return int(round(height * max(min_r, min(max_r, ratio))))
    return int(round(height * 0.42 * raw_scale))


def composite_scene(
    bg_path: Path,
    out_path: Path,
    characters: list[dict[str, Any]],
    *,
    fg_path: Path | None = None,
    width: int = 1080,
    height: int = 1920,
    shot_type: str | None = None,
    ground_level_ratio: float | None = None,
    scene_mood_light: str | None = None,
) -> dict[str, Any]:
    """Composite up to 2 crisp 2D stickmen with ground-sampled shadows onto a 3D background."""
    from phase2_common import safe_replace_file

    bg_img = fit_cover_rgba(Image.open(bg_path), width, height)
    raw_shot = str(shot_type or "").strip().lower()
    eff_shot = raw_shot if raw_shot in SHOT_LAYOUT_RULES else (raw_shot if raw_shot == "macro_object_only" else None)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if eff_shot == "macro_object_only" or not characters:
        if fg_path is not None:
            fg_path.unlink(missing_ok=True)
        out_tmp = out_path.with_suffix(".comp.tmp.png")
        bg_img.convert("RGB").save(out_tmp, format="PNG")
        safe_replace_file(out_tmp, out_path)
        return {"width": width, "height": height, "characters_rendered": 0, "placements": []}

    # Depth-of-field separation: soft background blur on close_reaction shots
    if eff_shot == "close_reaction":
        bg_img = bg_img.filter(ImageFilter.GaussianBlur(radius=6))

    fg_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    chars = list(characters)[:3] if any(c.get("crowd") for c in characters) else list(characters)[:2]
    lighting = scene_lighting(bg_img, chars)
    placements: list[dict[str, Any]] = []
    for spec, placement in zip(chars, actor_placements(chars, eff_shot, ground_level_ratio, width, height)):
        char_h = placement.height
        foot_cx, foot_y = placement.x, placement.foot_y
        eff_mood = scene_mood_light or spec.get("scene_mood_light")
        sprite = render_stickman_rgba(spec, target_height=char_h, supersample=4, mood_light=eff_mood, lighting=lighting)
        paste_x = foot_cx - sprite.width // 2
        paste_y = placement.top(sprite.height, height)

        # Smart directional ground-sampled ambient contact shadow (skip on waist-up close_reaction)
        if not placement.close_up and not spec.get("crowd"):
            sw = int(round(sprite.height * 0.38))
            sh = max(14, int(round(sprite.height * 0.045)))
            sh_shift = int(round(sprite.width * (0.04 if _norm_enum(spec.get("facing"), FACINGS, "right") == "left" else -0.04)))
            outer_col, core_col = _sample_ground_shadow_color(bg_img, foot_cx + sh_shift, foot_y, sw, sh)

            outer_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            ImageDraw.Draw(outer_layer).ellipse(
                (foot_cx + sh_shift - sw // 2, foot_y - sh // 2, foot_cx + sh_shift + sw // 2, foot_y + sh // 2),
                fill=outer_col,
            )
            outer_layer = outer_layer.filter(ImageFilter.GaussianBlur(radius=max(8, sh // 2)))
            fg_layer = Image.alpha_composite(fg_layer, outer_layer)

            core_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            cw_s = max(10, int(round(sw * 0.62)))
            ch_s = max(6, int(round(sh * 0.50)))
            ImageDraw.Draw(core_layer).ellipse(
                (foot_cx + sh_shift - cw_s // 2, foot_y - ch_s // 2, foot_cx + sh_shift + cw_s // 2, foot_y + ch_s // 2),
                fill=core_col,
            )
            core_layer = core_layer.filter(ImageFilter.GaussianBlur(radius=max(3, sh // 5)))
            fg_layer = Image.alpha_composite(fg_layer, core_layer)

        # Paste character sprite onto transparent foreground layer
        fg_layer.alpha_composite(sprite, (paste_x, paste_y))
        placements.append(
            {
                "foot_x": foot_cx,
                "foot_y": foot_y,
                "paste_y": paste_y,
                "char_height": char_h,
                "height_ratio": round(char_h / height, 4),
                "shot_type": eff_shot or "legacy",
            }
        )

    if fg_path is not None:
        fg_path.parent.mkdir(parents=True, exist_ok=True)
        fg_tmp = fg_path.with_suffix(".fg.tmp.png")
        fg_layer.save(fg_tmp, format="PNG")
        safe_replace_file(fg_tmp, fg_path)

    composed = Image.alpha_composite(bg_img, fg_layer).convert("RGB")
    out_tmp = out_path.with_suffix(".comp.tmp.png")
    composed.save(out_tmp, format="PNG")
    safe_replace_file(out_tmp, out_path)
    return {"width": width, "height": height, "characters_rendered": len(chars), "placements": placements}
