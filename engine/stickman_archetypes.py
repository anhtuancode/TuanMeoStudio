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


def draw_coat(draw, cx, top, width, height, stroke, ink):
    collar = [(cx - width * .24, top), (cx, top + height * .47), (cx + width * .24, top)]
    draw.polygon(collar, fill="#BAE6FD", outline=ink, width=max(1, stroke // 2))
    draw.line((cx, top + height * .47, cx, top + height * .94), fill="#94A3B8", width=max(1, stroke // 2))
    draw.rectangle((cx + width * .12, top + height * .56, cx + width * .35, top + height * .74),
                   outline="#64748B", width=max(1, stroke // 2))


def draw_eyewear(draw, name, cx, cy, radius, facing, stroke, ink):
    if name not in ("boss_suit", "villain_dark"):
        return
    shift = radius * (.11 if facing not in ("front", "back", "top_down", "low_angle") else 0)
    if facing in ("left", "three_quarter_left", "side_left"):
        shift = -shift
    if facing == "back":
        return
    y = cy - radius * .06
    half_w = radius * .22
    bridge = max(4.0, radius * .10)
    spacing = max(radius * .58, 2.0 * half_w + bridge)
    lx, rx = cx + shift - spacing * 0.5, cx + shift + spacing * 0.5
    for x in (lx, rx):
        draw.rounded_rectangle((x - half_w, y - radius * .19, x + half_w, y + radius * .19),
                               radius=radius * .055, outline=ink, width=stroke,
                               fill=ink if name == "villain_dark" else None)
    draw.line((lx + half_w, y, rx - half_w, y), fill=ink, width=stroke)


def crowd_layer(sprite: Image.Image) -> Image.Image:
    """One background layer, so the crowd never consumes the speaker slot."""
    small = ImageOps.grayscale(sprite).convert("RGBA")
    small.putalpha(sprite.getchannel("A").point(lambda a: a * .75))
    layer = Image.new("RGBA", (sprite.width * 2, sprite.height))
    layer.alpha_composite(small, (0, 0))
    layer.alpha_composite(ImageOps.mirror(small), (sprite.width, 0))
    return layer
