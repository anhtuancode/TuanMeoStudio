"""Cast presets for sprite overlays. Old projects retain their saved appearance."""
from __future__ import annotations

from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageOps


@dataclass(frozen=True)
class ArchetypeSpec:
    outfit_type: str
    outfit_color: str
    headgear: str
    scale: float


ARCHETYPES = {
    # Core 7 legacy archetypes (unchanged for backward compatibility)
    "host_cam": ArchetypeSpec("hoodie", "#F97316", "glasses", 1.0),
    "friend_blue": ArchetypeSpec("tshirt", "#2563EB", "none", 0.98),
    "mai_pastel": ArchetypeSpec("tshirt", "#F4A6B8", "ponytail", 0.90),
    "boss_suit": ArchetypeSpec("suit", "#1E3A8A", "none", 1.06),
    "expert_coat": ArchetypeSpec("lab_coat", "#F8FAFC", "glasses", 1.03),
    "villain_dark": ArchetypeSpec("hoodie", "#1F2937", "none", 1.02),
    "crowd_npc": ArchetypeSpec("tshirt", "#64748B", "none", 0.82),
    "brain_staff": ArchetypeSpec("tshirt", "#F472B6", "brain", 0.96),
    # Expanded recurring cast (total 14 archetypes; covers 12 distinct Que Xuong Phim characters)
    "colleague_showoff": ArchetypeSpec("vest", "#0F766E", "none", 1.01),
    "cashier_calm": ArchetypeSpec("apron", "#0284C7", "none", 0.96),
    "shipper_fast": ArchetypeSpec("uniform", "#059669", "none", 0.97),
    "seller_slick": ArchetypeSpec("open_jacket", "#7C3AED", "none", 1.00),
    "rich_guy": ArchetypeSpec("fancy_vest", "#B45309", "top_hat", 1.07),
    "guard_strict": ArchetypeSpec("uniform", "#334155", "security_cap", 1.05),
    "bank_teller": ArchetypeSpec("suit", "#0E7490", "glasses", 0.99),
}

CAST_12_ROLES: tuple[str, ...] = (
    "host_cam",
    "colleague_showoff",
    "boss_suit",
    "cashier_calm",
    "shipper_fast",
    "seller_slick",
    "rich_guy",
    "friend_blue",
    "guard_strict",
    "bank_teller",
    "expert_coat",
    "villain_dark",
)


def resolve_archetype(name: str | None) -> ArchetypeSpec:
    return ARCHETYPES.get(name or "", ARCHETYPES["host_cam"])


def resolve_archetype_strict(name: str | None) -> ArchetypeSpec | None:
    """Strict lookup with ZERO silent fallback: logs [MISSING_ASSET] and returns None when unknown."""
    key = str(name or "").strip()
    if not key:
        return None
    spec = ARCHETYPES.get(key)
    if spec is None:
        print(f"[MISSING_ASSET] cast_id={key!r} not found in ARCHETYPES — returning None (no silent fallback).", flush=True)
    return spec


def draw_coat(draw, cx, top, width, height, stroke, ink):
    collar = [(cx - width * .24, top), (cx, top + height * .47), (cx + width * .24, top)]
    draw.polygon(collar, fill="#BAE6FD", outline=ink, width=max(1, stroke // 2))
    draw.line((cx, top + height * .47, cx, top + height * .94), fill="#94A3B8", width=max(1, stroke // 2))
    draw.rectangle((cx + width * .12, top + height * .56, cx + width * .35, top + height * .74),
                   outline="#64748B", width=max(1, stroke // 2))


def draw_eyewear(draw, name, cx, cy, radius, facing, stroke, ink):
    if name not in ("boss_suit", "villain_dark"):
        return
    f = str(facing or "front").strip().lower()
    if f == "back":
        return
    half_w = radius * .22
    half_h = radius * .19
    is_dark = name == "villain_dark"
    fill = ink if is_dark else None
    if f == "top_down":
        y = cy + radius * .14
    elif f == "low_angle":
        y = cy - radius * .15
    else:
        y = cy - radius * .06

    # True 90-degree profile view: 1 main foreshortened lens + temple arm + subtle far rim peek
    if f in ("profile", "side", "side_left", "side_right"):
        eye_x = cx + radius * .50
        pw = half_w * .78
        arm_y = y - radius * .04
        draw.line((cx - radius * .08, arm_y, eye_x - pw, y), fill=ink, width=stroke)
        if is_dark:
            draw.rounded_rectangle(
                (eye_x - pw - 2, y - half_h - 2, eye_x + pw + 2, y + half_h + 2),
                radius=radius * .055, outline=(203, 213, 225, 62), width=max(2, stroke // 2),
            )
        draw.rounded_rectangle(
            (eye_x - pw, y - half_h, eye_x + pw, y + half_h),
            radius=radius * .055, outline=ink, width=stroke, fill=fill,
        )
        # Subtle peeking edge of far lens past the nose bridge
        peek_x0 = eye_x + pw
        peek_x1 = min(cx + radius * .98, peek_x0 + radius * .12)
        if peek_x1 > peek_x0 + 1:
            draw.line((peek_x0, y, peek_x1, y), fill=ink, width=stroke)
            draw.arc((peek_x1 - radius * .08, y - half_h * .85, peek_x1 + radius * .06, y + half_h * .85),
                     280, 80, fill=ink, width=max(2, stroke - 1))
        return

    if f == "three_quarter_right":
        shift = radius * .195
    elif f == "three_quarter_left":
        shift = -radius * .195
    elif f == "right":
        shift = radius * .11
    elif f == "left":
        shift = -radius * .11
    else:
        shift = 0.0
    bridge = max(4.0, radius * .10)
    spacing = max(radius * .58, 2.0 * half_w + bridge)
    max_shift = max(0.0, radius * .96 - spacing * 0.5 - half_w)
    shift = max(-max_shift, min(max_shift, shift))
    lx, rx = cx + shift - spacing * 0.5, cx + shift + spacing * 0.5
    for x in (lx, rx):
        if is_dark:
            draw.rounded_rectangle(
                (x - half_w - 2, y - half_h - 2, x + half_w + 2, y + half_h + 2),
                radius=radius * .055, outline=(203, 213, 225, 62), width=max(2, stroke // 2),
            )
        draw.rounded_rectangle((x - half_w, y - half_h, x + half_w, y + half_h),
                               radius=radius * .055, outline=ink, width=stroke, fill=fill)
    draw.line((lx + half_w, y, rx - half_w, y), fill=ink, width=stroke)


def crowd_layer(sprite: Image.Image) -> Image.Image:
    """Compact two-figure background crowd with clean left/right margins (never clipped)."""
    # Trim excess transparent side padding before composing so two figures fit comfortably.
    bbox = sprite.getbbox()
    cropped = sprite.crop(bbox) if bbox else sprite
    gray = ImageOps.grayscale(cropped).convert("RGBA")
    # Subtle brightness lift + rim separation so crowd silhouettes stay readable on dark navy.
    rgb = gray.convert("RGB").point(lambda v: min(255, int(v * 0.96 + 18)))
    gray = rgb.convert("RGBA")
    base_alpha = cropped.getchannel("A")

    scale = 0.86
    sw = max(1, int(round(cropped.width * scale)))
    sh = max(1, int(round(cropped.height * scale)))
    fig_back = gray.resize((sw, sh), Image.Resampling.LANCZOS)
    fig_back.putalpha(base_alpha.resize((sw, sh), Image.Resampling.LANCZOS).point(lambda a: int(a * 0.68)))
    fig_front = ImageOps.mirror(gray.resize((sw, sh), Image.Resampling.LANCZOS))
    fig_front.putalpha(ImageOps.mirror(base_alpha.resize((sw, sh), Image.Resampling.LANCZOS)).point(lambda a: int(a * 0.82)))

    out_h = sprite.height
    min_side_pad = max(10, int(round(sprite.width * 0.05)))
    # Ensure figures overlap slightly as a natural duo while staying within <= 1.32x single width.
    target_w = max(int(round(sprite.width * 1.24)), sw + min_side_pad * 2)
    layer = Image.new("RGBA", (target_w, out_h), (0, 0, 0, 0))
    x_left = min_side_pad
    x_right = target_w - sw - min_side_pad
    y_front = max(0, out_h - sh - int(round(out_h * 0.04)))
    y_back = max(0, y_front - int(round(out_h * 0.03)))
    layer.alpha_composite(fig_back, (x_left, y_back))
    layer.alpha_composite(fig_front, (x_right, y_front))
    return layer
