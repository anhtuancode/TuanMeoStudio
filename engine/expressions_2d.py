"""32 canonical 2D stickman expressions across 8 emotion groups + beat expression lock.

Preserves all legacy expression names used in existing projects while providing
rich emotional continuity and preventing premature twist reactions during setup.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ExpressionSpec:
    name: str
    group: str
    eye: str           # dot, wide, squint, arc_happy, closed, wink, side, dizzy, tear
    brow: str          # neutral, raised, angry_v, worried, smug, furrow, droop, flat
    mouth: str         # smile, grin, open_o, zigzag, smirk, flat, frown, grit, sigh, jaw_drop, wavy, tongue, pleading
    pupil_dx: float = 0.0
    pupil_dy: float = 0.0
    accent: str = "none"   # none, sweat, steam, blush, purple_head, sparkle, question, anger_vein, sigh_puff, tear_drop, speed_lines
    intensity_scale: float = 1.0


EXPRESSIONS_BY_GROUP: dict[str, tuple[str, ...]] = {
    "normal": ("neutral", "focused", "bored", "impatient"),
    "happy": ("happy", "bliss_smile", "smug", "scheming"),
    "worried": ("suspicious", "confused", "hesitant", "sweating"),
    "surprised": ("startled", "shocked", "jaw_drop", "frozen"),
    "angry": ("frowning", "grit_teeth", "blushing_mad", "angry_purple"),
    "disappointed": ("eyes_down", "pout", "sighing", "slumped"),
    "thinking": ("side_eye", "calculating", "hopeful", "eureka"),
    "comedy": ("awkward_smile", "pleading", "embarrassed", "wink"),
}

EXPRESSIONS_32: tuple[str, ...] = tuple(
    name for group_names in EXPRESSIONS_BY_GROUP.values() for name in group_names
)

EXPRESSION_ALIASES: dict[str, str] = {
    "cold_bot": "neutral",
    "deadpan_camera": "neutral",
    "calm": "neutral",
    "thinking": "calculating",
    "scared": "sweating",
    "panic": "shocked",
    "nervous": "hesitant",
    "smirk": "smug",
    "evil_smile": "scheming",
    "deadpan": "bored",
    "sad": "slumped",
    "angry": "frowning",
    "fury": "angry_purple",
    "cringe": "embarrassed",
    "awkward": "awkward_smile",
    "idea": "eureka",
    "blank": "frozen",
    "surprised": "startled",
    "confident": "smug",
    "explaining": "focused",
    "smart": "eureka",
    "friendly": "bliss_smile",
}

EXPRESSION_FACE_TINTS: dict[str, dict] = {
    "angry_purple": {"mode": "full_purple", "band_rgb": (139, 92, 246, 85), "band_ratio": 0.42},
    "blushing_mad": {"mode": "flush", "band_rgb": (252, 165, 165, 115), "band_ratio": 0.56},
    "embarrassed": {"mode": "cheeks", "band_rgb": (252, 165, 165, 100), "band_ratio": 0.0},
    "frozen": {"mode": "top_wash", "band_rgb": (186, 230, 253, 155), "band_ratio": 0.54},
    "slumped": {"mode": "top_wash", "band_rgb": (100, 116, 139, 100), "band_ratio": 0.40},
}

EXPRESSION_SPECS: dict[str, ExpressionSpec] = {
    # 1. Bình thường
    "neutral": ExpressionSpec("neutral", "normal", "dot", "neutral", "smile"),
    "focused": ExpressionSpec("focused", "normal", "focused_squint", "furrow", "flat", pupil_dx=0.08),
    "bored": ExpressionSpec("bored", "normal", "half_heavy", "flat", "flat_offset", pupil_dy=0.10),
    "impatient": ExpressionSpec("impatient", "normal", "half", "angry_v", "wavy", pupil_dx=-0.12),
    # 2. Vui vẻ
    "happy": ExpressionSpec("happy", "happy", "arc_happy", "raised", "grin"),
    "bliss_smile": ExpressionSpec("bliss_smile", "happy", "arc_happy", "neutral", "smile", accent="sparkle"),
    "smug": ExpressionSpec("smug", "happy", "dot", "smug", "smirk"),
    "scheming": ExpressionSpec("scheming", "happy", "squint", "smug", "grin", pupil_dx=0.14, accent="sparkle"),
    # 3. Lo lắng
    "suspicious": ExpressionSpec("suspicious", "worried", "squint", "furrow", "flat"),
    "confused": ExpressionSpec("confused", "worried", "dot", "smug", "wavy", accent="question"),
    "hesitant": ExpressionSpec("hesitant", "worried", "dot", "worried", "wavy", pupil_dx=-0.12),
    "sweating": ExpressionSpec("sweating", "worried", "dot", "worried", "frown", accent="sweat"),
    # 4. Bất ngờ
    "startled": ExpressionSpec("startled", "surprised", "wide", "raised", "small_o", accent="speed_lines"),
    "shocked": ExpressionSpec("shocked", "surprised", "wide", "raised", "open_o"),
    "jaw_drop": ExpressionSpec("jaw_drop", "surprised", "wide_tiny_pupil", "raised", "jaw_drop", accent="jaw_shock"),
    "frozen": ExpressionSpec("frozen", "surprised", "dot_tiny", "flat", "flat_small", accent="frozen_dread"),
    # 5. Tức giận
    "frowning": ExpressionSpec("frowning", "angry", "dot", "angry_v", "frown"),
    "grit_teeth": ExpressionSpec("grit_teeth", "angry", "wide", "angry_v", "grit"),
    "blushing_mad": ExpressionSpec("blushing_mad", "angry", "squint", "angry_v", "zigzag", accent="anger_vein"),
    "angry_purple": ExpressionSpec("angry_purple", "angry", "dot", "angry_v", "zigzag", accent="purple_head"),
    # 6. Thất vọng
    "eyes_down": ExpressionSpec("eyes_down", "disappointed", "half", "droop", "frown", pupil_dy=0.18),
    "pout": ExpressionSpec("pout", "disappointed", "dot", "worried", "frown", accent="blush"),
    "sighing": ExpressionSpec("sighing", "disappointed", "closed", "droop", "sigh", accent="sigh_puff"),
    "slumped": ExpressionSpec("slumped", "disappointed", "closed", "droop", "wavy", accent="gloom_tear"),
    # 7. Suy nghĩ
    "side_eye": ExpressionSpec("side_eye", "thinking", "side", "flat", "flat", pupil_dx=0.22),
    "calculating": ExpressionSpec("calculating", "thinking", "squint", "furrow", "smirk", pupil_dx=0.12, pupil_dy=-0.10),
    "hopeful": ExpressionSpec("hopeful", "thinking", "dot_big", "raised", "pleading", accent="sparkle"),
    "eureka": ExpressionSpec("eureka", "thinking", "wide", "raised", "grin", accent="sparkle"),
    # 8. Hài hước
    "awkward_smile": ExpressionSpec("awkward_smile", "comedy", "dot", "worried", "grit", accent="sweat"),
    "pleading": ExpressionSpec("pleading", "comedy", "dot_big", "worried", "pleading", accent="sparkle"),
    "embarrassed": ExpressionSpec("embarrassed", "comedy", "side", "worried", "wavy", pupil_dx=-0.18, accent="blush_hatch"),
    "wink": ExpressionSpec("wink", "comedy", "wink", "smug", "smirk"),
}

assert len(EXPRESSIONS_32) == 32, f"Expected 32 canonical expressions, got {len(EXPRESSIONS_32)}"

# Expressions allowed during setup / question beats (never leak twist shock prematurely)
SETUP_SAFE_EXPRESSIONS = frozenset({
    "neutral", "focused", "bored", "impatient", "happy", "bliss_smile",
    "smug", "hopeful", "pleading", "side_eye", "calculating", "confused", "hesitant", "wink", "cold_bot",
})
PREMATURE_TWIST_EXPRESSIONS = frozenset({
    "shocked", "sweating", "angry_purple", "slumped", "jaw_drop", "grit_teeth", "blushing_mad", "frozen",
})


def resolve_expression(raw: str | None) -> str:
    val = str(raw or "").strip().lower().replace("-", "_").replace(" ", "_")
    if val in EXPRESSION_SPECS or val == "cold_bot":
        return val
    return EXPRESSION_ALIASES.get(val, "neutral")


BEAT_EXPRESSION_WHITELIST: dict[str, frozenset[str]] = {
    "hook": frozenset({"shocked", "skeptical", "urgent", "surprised", "suspicious", "startled"}),
    "setup": frozenset({"neutral", "hopeful", "pleading", "thinking", "skeptical", "calculating", "focused"}),
    "question": frozenset({"neutral", "hopeful", "pleading", "thinking", "skeptical", "calculating", "focused"}),
    "rising_tension": frozenset({"thinking", "skeptical", "worried", "pointing_out", "suspicious", "confused", "hesitant"}),
    "tip": frozenset({"explaining", "confident", "smart", "eureka", "bliss_smile"}),
    "twist": frozenset({"shocked", "sweat", "sweating", "angry_purple", "jaw_drop", "grit_teeth"}),
    "payoff": frozenset({"friendly", "wink", "smirk", "smug", "confident", "bliss_smile"}),
    "outro": frozenset({"friendly", "wink", "confident", "bliss_smile"}),
    "loop_ending": frozenset({"friendly", "wink", "confident", "bliss_smile"}),
}

BEAT_ICON_WHITELIST: dict[str, frozenset[str]] = {
    "hook": frozenset({"exclamation", "lightning", "question", "none"}),
    "setup": frozenset({"question", "dots", "none"}),
    "question": frozenset({"question", "dots", "none"}),
    "rising_tension": frozenset({"question", "arrow", "none"}),
    "tip": frozenset({"lightbulb", "check", "none"}),
    "twist": frozenset({"exclamation", "steam", "lightning"}),
    "payoff": frozenset({"none", "sparkle"}),
    "outro": frozenset({"none", "sparkle"}),
    "loop_ending": frozenset({"none", "sparkle"}),
}

_BEAT_EXPR_FALLBACK = {
    "hook": "shocked",
    "setup": "neutral",
    "question": "hopeful",
    "rising_tension": "suspicious",
    "tip": "confident",
    "twist": "angry_purple",
    "payoff": "wink",
    "outro": "wink",
    "loop_ending": "wink",
}


def enforce_beat_expression_and_icon(
    beat: str | None,
    expression: str | None,
    icon: str | None = "none",
    pose: str | None = "standing",
) -> tuple[str, str]:
    """Clamp expression & reaction icon strictly to the story beat whitelist + pose hard guard."""
    b = str(beat or "").strip().lower()
    raw_expr = str(expression or "neutral").strip().lower()
    raw_icon = str(icon or "none").strip().lower() or "none"
    p = str(pose or "standing").strip().lower()

    allowed_exprs = BEAT_EXPRESSION_WHITELIST.get(b)
    if allowed_exprs and raw_expr not in allowed_exprs:
        raw_expr = _BEAT_EXPR_FALLBACK.get(b, "neutral")
    # Hard guard: forbid smiling mouth on panicking / hands_on_head pose
    if p in {"panicking", "hands_on_head"} and raw_expr in {"happy", "bliss_smile", "wink", "smug", "friendly"}:
        raw_expr = "shocked"

    allowed_icons = BEAT_ICON_WHITELIST.get(b)
    if allowed_icons and raw_icon not in allowed_icons:
        raw_icon = "none" if "none" in allowed_icons else next(iter(sorted(allowed_icons)))
    return raw_expr, raw_icon


def validate_expression_for_beat(beat: str | None, expression: str | None, *, fallback: str = "hopeful") -> str:
    """Lock expressions to story beat: setup/question forbid premature shocked/sweat/angry_purple/slumped."""
    expr = resolve_expression(expression)
    b = str(beat or "").strip().lower()
    if b in {"setup", "question", "ask", "intro_setup"} and expr in PREMATURE_TWIST_EXPRESSIONS:
        return fallback if fallback in SETUP_SAFE_EXPRESSIONS else "neutral"
    return expr


def draw_extended_expression(
    draw,
    hcx: float,
    hcy: float,
    hr: float,
    expression: str,
    lx: float,
    rx: float,
    eye_y: float,
    brow_y: float,
    mouth_x: float,
    mouth_y: float,
    stroke: int,
    ink,
    white,
    sweat_cyan,
    sweat_glint,
    steam_white,
    intensity: float = 1.0,
) -> bool:
    """Draw one of the 21 new canonical expressions (returns False for legacy built-in names)."""
    spec = EXPRESSION_SPECS.get(expression)
    if spec is None or expression in {
        "neutral", "smug", "suspicious", "angry_purple", "shocked",
        "sweating", "happy", "wink", "grit_teeth", "bliss_smile",
    }:
        return False

    k = max(0.5, min(1.5, float(intensity or 1.0)))
    bw = max(3, int(round(stroke * 0.92)))
    px_off = spec.pupil_dx * hr * 0.22 * k
    py_off = spec.pupil_dy * hr * 0.22 * k

    # Eyes
    for idx, ex in enumerate((lx, rx)):
        if spec.eye == "focused_squint":
            # Sharp narrowed eyes with crisp horizontal top lid + glinting pupil
            er = hr * 0.115
            draw.ellipse((ex - er, eye_y - er * 0.72, ex + er, eye_y + er * 0.85), fill=white, outline=ink, width=max(2, stroke - 2))
            pr = er * 0.56
            draw.ellipse((ex + px_off - pr, eye_y + py_off - pr * 0.85, ex + px_off + pr, eye_y + py_off + pr * 0.85), fill=ink)
            draw.line((ex - hr * 0.15, eye_y - hr * 0.05, ex + hr * 0.15, eye_y - hr * 0.02), fill=ink, width=bw + 2)
        elif spec.eye == "half_heavy":
            # Heavy drooping upper eyelid covering top 55% of eye for unmistakable bored read
            r = hr * 0.095
            draw.pieslice((ex - r, eye_y - r * 0.65, ex + r, eye_y + r * 1.15), 0, 180, fill=ink)
            draw.line((ex - hr * 0.14, eye_y + hr * 0.01, ex + hr * 0.14, eye_y + hr * 0.01), fill=ink, width=bw + 2)
        elif spec.eye == "wide_tiny_pupil":
            er = hr * 0.175
            draw.ellipse((ex - er, eye_y - er, ex + er, eye_y + er), fill=white, outline=ink, width=max(2, stroke - 1))
            pr = er * 0.22
            draw.ellipse((ex + px_off - pr, eye_y + py_off - pr, ex + px_off + pr, eye_y + py_off + pr), fill=ink)
        elif spec.eye == "dot":
            r = hr * 0.088
            draw.ellipse((ex + px_off - r, eye_y + py_off - r * 1.15, ex + px_off + r, eye_y + py_off + r * 1.15), fill=ink)
        elif spec.eye == "dot_big":
            r = hr * 0.125
            draw.ellipse((ex + px_off - r, eye_y + py_off - r, ex + px_off + r, eye_y + py_off + r), fill=ink)
            gl = r * 0.34
            draw.ellipse((ex + px_off - r * 0.45, eye_y + py_off - r * 0.55, ex + px_off - r * 0.45 + gl * 1.4, eye_y + py_off - r * 0.55 + gl * 1.4), fill=white)
        elif spec.eye == "dot_tiny":
            r = hr * 0.055
            draw.ellipse((ex - r, eye_y - r, ex + r, eye_y + r), fill=ink)
        elif spec.eye == "wide":
            er = hr * 0.155
            draw.ellipse((ex - er, eye_y - er, ex + er, eye_y + er), fill=white, outline=ink, width=max(2, stroke - 1))
            pr = er * 0.36
            draw.ellipse((ex + px_off - pr, eye_y + py_off - pr, ex + px_off + pr, eye_y + py_off + pr), fill=ink)
        elif spec.eye == "squint":
            draw.line((ex - hr * 0.12, eye_y, ex + hr * 0.12, eye_y), fill=ink, width=bw + 1)
            r = hr * 0.055
            draw.ellipse((ex + px_off - r, eye_y + hr * 0.01, ex + px_off + r, eye_y + hr * 0.09), fill=ink)
        elif spec.eye == "half":
            r = hr * 0.085
            draw.pieslice((ex - r, eye_y - r * 0.9, ex + r, eye_y + r * 0.9), 0, 180, fill=ink)
            draw.line((ex - hr * 0.12, eye_y, ex + hr * 0.12, eye_y), fill=ink, width=bw)
        elif spec.eye == "side":
            er = hr * 0.13
            draw.ellipse((ex - er, eye_y - er * 0.85, ex + er, eye_y + er * 0.85), fill=white, outline=ink, width=max(2, stroke - 2))
            pr = er * 0.45
            draw.ellipse((ex + px_off * 0.7 - pr, eye_y - pr, ex + px_off * 0.7 + pr, eye_y + pr), fill=ink)
        elif spec.eye == "closed":
            draw.arc((ex - hr * 0.12, eye_y - hr * 0.08, ex + hr * 0.12, eye_y + hr * 0.10), 10, 170, fill=ink, width=bw)
        elif spec.eye == "arc_happy":
            draw.arc((ex - hr * 0.12, eye_y - hr * 0.10, ex + hr * 0.12, eye_y + hr * 0.10), 190, 350, fill=ink, width=bw + 1)

    # Brows
    if spec.brow == "raised":
        draw.line((lx - hr * 0.14, brow_y - hr * 0.07 * k, lx + hr * 0.12, brow_y - hr * 0.13 * k), fill=ink, width=bw)
        draw.line((rx - hr * 0.12, brow_y - hr * 0.13 * k, rx + hr * 0.14, brow_y - hr * 0.07 * k), fill=ink, width=bw)
    elif spec.brow == "angry_v":
        draw.line((lx - hr * 0.16, brow_y - hr * 0.08 * k, lx + hr * 0.14, brow_y + hr * 0.07 * k), fill=ink, width=bw + 1)
        draw.line((rx - hr * 0.14, brow_y + hr * 0.07 * k, rx + hr * 0.16, brow_y - hr * 0.08 * k), fill=ink, width=bw + 1)
    elif spec.brow in ("worried", "droop"):
        drop = hr * (0.09 if spec.brow == "droop" else 0.06) * k
        draw.line((lx - hr * 0.14, brow_y + drop, lx + hr * 0.12, brow_y - hr * 0.06 * k), fill=ink, width=bw)
        draw.line((rx - hr * 0.12, brow_y - hr * 0.06 * k, rx + hr * 0.14, brow_y + drop), fill=ink, width=bw)
    elif spec.brow == "smug":
        draw.line((lx - hr * 0.14, brow_y + hr * 0.02, lx + hr * 0.12, brow_y + hr * 0.04), fill=ink, width=bw)
        draw.line((rx - hr * 0.12, brow_y - hr * 0.09 * k, rx + hr * 0.14, brow_y - hr * 0.13 * k), fill=ink, width=bw)
    elif spec.brow == "furrow":
        draw.line((lx - hr * 0.14, brow_y + hr * 0.01, lx + hr * 0.12, brow_y + hr * 0.06 * k), fill=ink, width=bw)
        draw.line((rx - hr * 0.12, brow_y + hr * 0.06 * k, rx + hr * 0.14, brow_y + hr * 0.01), fill=ink, width=bw)
    else:  # flat / neutral
        draw.line((lx - hr * 0.13, brow_y, lx + hr * 0.13, brow_y), fill=ink, width=bw)
        draw.line((rx - hr * 0.13, brow_y, rx + hr * 0.13, brow_y), fill=ink, width=bw)

    # Mouth
    mw = max(3, int(round(stroke * 0.82)))
    if spec.mouth == "flat":
        draw.line((mouth_x - hr * 0.18, mouth_y + hr * 0.03, mouth_x + hr * 0.18, mouth_y + hr * 0.03), fill=ink, width=mw)
    elif spec.mouth == "flat_offset":
        draw.line((mouth_x - hr * 0.14, mouth_y + hr * 0.06, mouth_x + hr * 0.22, mouth_y + hr * 0.02), fill=ink, width=mw)
    elif spec.mouth == "flat_small":
        draw.line((mouth_x - hr * 0.11, mouth_y + hr * 0.04, mouth_x + hr * 0.11, mouth_y + hr * 0.04), fill=ink, width=mw)
    elif spec.mouth == "small_o":
        rx_m, ry_m = hr * 0.10, hr * 0.13
        draw.ellipse((mouth_x - rx_m, mouth_y - ry_m * 0.55, mouth_x + rx_m, mouth_y + ry_m), fill=(30, 41, 59, 255), outline=ink, width=max(2, stroke - 1))
    elif spec.mouth == "frown":
        draw.arc((mouth_x - hr * 0.22, mouth_y, mouth_x + hr * 0.22, mouth_y + hr * 0.26), 195, 345, fill=ink, width=mw)
    elif spec.mouth == "wavy":
        pts = [
            (mouth_x - hr * 0.22, mouth_y + hr * 0.04),
            (mouth_x - hr * 0.11, mouth_y - hr * 0.04),
            (mouth_x, mouth_y + hr * 0.04),
            (mouth_x + hr * 0.11, mouth_y - hr * 0.04),
            (mouth_x + hr * 0.22, mouth_y + hr * 0.04),
        ]
        draw.line(pts, fill=ink, width=mw, joint="curve")
    elif spec.mouth == "zigzag":
        pts = [
            (mouth_x - hr * 0.26, mouth_y + hr * 0.05),
            (mouth_x - hr * 0.13, mouth_y - hr * 0.05),
            (mouth_x, mouth_y + hr * 0.05),
            (mouth_x + hr * 0.13, mouth_y - hr * 0.05),
            (mouth_x + hr * 0.26, mouth_y + hr * 0.05),
        ]
        draw.line(pts, fill=ink, width=mw)
    elif spec.mouth == "open_o":
        rx_m, ry_m = hr * 0.15, hr * 0.18
        draw.ellipse((mouth_x - rx_m, mouth_y - ry_m * 0.65, mouth_x + rx_m, mouth_y + ry_m), fill=(30, 41, 59, 255), outline=ink, width=stroke)
    elif spec.mouth == "jaw_drop":
        rx_m, ry_m = hr * 0.19, hr * 0.34
        m_box = (mouth_x - rx_m, mouth_y - hr * 0.10, mouth_x + rx_m, mouth_y + ry_m)
        draw.ellipse(m_box, fill=(30, 41, 59, 255), outline=ink, width=stroke)
        draw.rounded_rectangle((mouth_x - rx_m * 0.62, mouth_y - hr * 0.06, mouth_x + rx_m * 0.62, mouth_y + hr * 0.03), radius=max(2, int(hr * 0.03)), fill=white)
        draw.ellipse((mouth_x - rx_m * 0.58, mouth_y + ry_m * 0.45, mouth_x + rx_m * 0.58, mouth_y + ry_m * 0.90), fill=(244, 114, 114, 255))
        draw.ellipse(m_box, outline=ink, width=stroke)
    elif spec.mouth == "grin":
        m_box = (mouth_x - hr * 0.26, mouth_y - hr * 0.12, mouth_x + hr * 0.26, mouth_y + hr * 0.26)
        draw.pieslice(m_box, 0, 180, fill=(30, 41, 59, 255), outline=ink, width=stroke)
        draw.ellipse((mouth_x - hr * 0.14, mouth_y + hr * 0.08, mouth_x + hr * 0.14, mouth_y + hr * 0.24), fill=(244, 114, 114, 255))
        draw.arc(m_box, 0, 180, fill=ink, width=stroke)
    elif spec.mouth == "smirk":
        draw.arc((mouth_x - hr * 0.20, mouth_y - hr * 0.12, mouth_x + hr * 0.26, mouth_y + hr * 0.16), 15, 145, fill=ink, width=mw)
    elif spec.mouth == "grit":
        tx0, ty0, tx1, ty1 = mouth_x - hr * 0.26, mouth_y - hr * 0.09, mouth_x + hr * 0.26, mouth_y + hr * 0.13
        draw.rounded_rectangle((tx0, ty0, tx1, ty1), radius=hr * 0.06, fill=white, outline=ink, width=max(2, stroke - 1))
        draw.line((tx0, (ty0 + ty1) / 2, tx1, (ty0 + ty1) / 2), fill=ink, width=max(2, stroke // 2))
        for frac in (0.33, 0.67):
            vx = tx0 + (tx1 - tx0) * frac
            draw.line((vx, ty0, vx, ty1), fill=ink, width=max(2, stroke // 2))
    elif spec.mouth == "sigh":
        rx_m, ry_m = hr * 0.12, hr * 0.10
        draw.ellipse((mouth_x - rx_m, mouth_y - ry_m * 0.4, mouth_x + rx_m, mouth_y + ry_m * 1.1), fill=(51, 65, 85, 255), outline=ink, width=max(2, stroke - 1))
    elif spec.mouth == "pleading":
        draw.arc((mouth_x - hr * 0.16, mouth_y - hr * 0.06, mouth_x + hr * 0.16, mouth_y + hr * 0.12), 10, 170, fill=ink, width=mw)
    else:
        draw.arc((mouth_x - hr * 0.18, mouth_y - hr * 0.10, mouth_x + hr * 0.18, mouth_y + hr * 0.12), 15, 165, fill=ink, width=mw)

    # Accents
    if spec.accent == "blush":
        for bx in (lx - hr * 0.08, rx + hr * 0.08):
            draw.ellipse((bx - hr * 0.14, eye_y + hr * 0.18, bx + hr * 0.14, eye_y + hr * 0.30), fill=(252, 165, 165, 180))
    elif spec.accent == "sweat":
        sx, sy = hcx - hr * 0.64, hcy - hr * 0.40
        draw.polygon([(sx, sy - hr * 0.22), (sx - hr * 0.11, sy + hr * 0.02), (sx + hr * 0.11, sy + hr * 0.02)], fill=sweat_cyan, outline=ink, width=max(2, stroke - 3))
        draw.ellipse((sx - hr * 0.11, sy - hr * 0.05, sx + hr * 0.11, sy + hr * 0.15), fill=sweat_cyan, outline=ink, width=max(2, stroke - 3))
    elif spec.accent == "tear_drop":
        tx, ty = rx + hr * 0.06, eye_y + hr * 0.22
        draw.ellipse((tx - hr * 0.06, ty - hr * 0.09, tx + hr * 0.06, ty + hr * 0.10), fill=sweat_cyan, outline=ink, width=max(2, stroke - 3))
    elif spec.accent == "anger_vein":
        vx, vy = hcx + hr * 0.52, hcy - hr * 0.48
        vr = hr * 0.18
        col = (220, 38, 38, 255)
        aw = max(4, stroke)
        draw.arc((vx - vr, vy - vr, vx, vy), 0, 90, fill=col, width=aw)
        draw.arc((vx, vy - vr, vx + vr, vy), 90, 180, fill=col, width=aw)
        draw.arc((vx - vr, vy, vx, vy + vr), 270, 360, fill=col, width=aw)
        draw.arc((vx, vy, vx + vr, vy + vr), 180, 270, fill=col, width=aw)
    elif spec.accent == "sigh_puff":
        px, py = mouth_x + hr * 0.52, mouth_y + hr * 0.06
        draw.ellipse((px - hr * 0.13, py - hr * 0.09, px + hr * 0.13, py + hr * 0.09), fill=steam_white, outline=ink, width=max(2, stroke - 3))
        draw.ellipse((px + hr * 0.12, py - hr * 0.14, px + hr * 0.30, py + hr * 0.02), fill=steam_white, outline=ink, width=max(2, stroke - 3))
    elif spec.accent == "sparkle":
        # Push sparkle cleanly outside head rim so it never looks like a stray dark hair/notch
        sx, sy = hcx + hr * 0.98, hcy - hr * 0.72
        sr = hr * 0.16
        draw.polygon([(sx, sy - sr), (sx + sr * 0.34, sy - sr * 0.34), (sx + sr, sy), (sx + sr * 0.34, sy + sr * 0.34),
                      (sx, sy + sr), (sx - sr * 0.34, sy + sr * 0.34), (sx - sr, sy), (sx - sr * 0.34, sy - sr * 0.34)],
                     fill=(250, 204, 21, 255), outline=(217, 119, 6, 255), width=max(1, stroke // 3))
    elif spec.accent == "question":
        qx, qy = hcx + hr * 0.96, hcy - hr * 0.72
        qr = hr * 0.18
        draw.arc((qx - qr * 0.6, qy - qr, qx + qr * 0.6, qy), 200, 30, fill=(250, 204, 21, 255), width=max(4, stroke))
        draw.line((qx + qr * 0.1, qy, qx, qy + qr * 0.58), fill=(250, 204, 21, 255), width=max(4, stroke))
        draw.ellipse((qx - qr * 0.14, qy + qr * 0.74, qx + qr * 0.14, qy + qr * 1.00), fill=(250, 204, 21, 255))
    elif spec.accent == "blush_hatch":
        for bx in (lx - hr * 0.10, rx + hr * 0.10):
            draw.ellipse((bx - hr * 0.17, eye_y + hr * 0.16, bx + hr * 0.17, eye_y + hr * 0.31), fill=(252, 165, 165, 200))
            for ox in (-0.08, 0.0, 0.08):
                draw.line((bx + hr * (ox - 0.03), eye_y + hr * 0.28, bx + hr * (ox + 0.03), eye_y + hr * 0.19), fill=(220, 38, 38, 220), width=max(2, stroke // 3))
    elif spec.accent == "jaw_shock":
        # Two cyan sweat drops + radiating comic shock ticks around head
        for sx, sy, s in ((hcx - hr * 0.66, hcy - hr * 0.42, 1.0), (hcx + hr * 0.68, hcy - hr * 0.26, 0.78)):
            draw.polygon([(sx, sy - hr * 0.22 * s), (sx - hr * 0.10 * s, sy + hr * 0.02 * s), (sx + hr * 0.10 * s, sy + hr * 0.02 * s)], fill=sweat_cyan, outline=ink, width=max(2, stroke - 3))
            draw.ellipse((sx - hr * 0.10 * s, sy - hr * 0.04 * s, sx + hr * 0.10 * s, sy + hr * 0.15 * s), fill=sweat_cyan, outline=ink, width=max(2, stroke - 3))
        for ang_deg in (-150, -125, -55, -30):
            import math as _m
            ar = _m.radians(ang_deg)
            draw.line((hcx + _m.cos(ar) * hr * 1.05, hcy + _m.sin(ar) * hr * 1.05, hcx + _m.cos(ar) * hr * 1.32, hcy + _m.sin(ar) * hr * 1.32), fill=ink, width=max(3, stroke - 2))
    elif spec.accent == "frozen_dread":
        # Vertical dread lines + icy cyan sweat drop + tiny shiver ticks
        for ox in (-0.52, -0.34, 0.34, 0.52):
            draw.line((hcx + hr * ox, hcy - hr * 0.88, hcx + hr * ox, hcy - hr * 0.48), fill=(56, 189, 248, 220), width=max(2, stroke - 3))
        sx, sy = hcx - hr * 0.64, hcy - hr * 0.36
        draw.polygon([(sx, sy - hr * 0.20), (sx - hr * 0.10, sy + hr * 0.02), (sx + hr * 0.10, sy + hr * 0.02)], fill=sweat_cyan, outline=ink, width=max(2, stroke - 3))
        draw.ellipse((sx - hr * 0.10, sy - hr * 0.04, sx + hr * 0.10, sy + hr * 0.14), fill=sweat_cyan, outline=ink, width=max(2, stroke - 3))
    elif spec.accent == "gloom_tear":
        # Vertical gloom lines on upper brow + teardrop
        for ox in (-0.42, 0.0, 0.42):
            draw.line((hcx + hr * ox, hcy - hr * 0.86, hcx + hr * ox, hcy - hr * 0.54), fill=(71, 85, 105, 220), width=max(2, stroke - 3))
        tx, ty = rx + hr * 0.06, eye_y + hr * 0.22
        draw.ellipse((tx - hr * 0.06, ty - hr * 0.09, tx + hr * 0.06, ty + hr * 0.10), fill=sweat_cyan, outline=ink, width=max(2, stroke - 3))
    elif spec.accent == "speed_lines":
        for dy in (-0.30, 0.0, 0.28):
            ly = hcy + hr * dy
            draw.line((hcx - hr * 1.15, ly, hcx - hr * 0.92, ly), fill=ink, width=max(2, stroke - 3))
            draw.line((hcx + hr * 0.92, ly, hcx + hr * 1.15, ly), fill=ink, width=max(2, stroke - 3))
    return True
