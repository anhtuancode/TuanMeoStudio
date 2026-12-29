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
    "host_cam": ArchetypeSpec("hoodie", "#F97316", "glasses", 1.0),
    "friend_blue": ArchetypeSpec("tshirt", "#2563EB", "none", 0.98),
    "boss_suit": ArchetypeSpec("suit", "#1E3A8A", "none", 1.06),
    "expert_coat": ArchetypeSpec("lab_coat", "#F8FAFC", "glasses", 1.03),
    "villain_dark": ArchetypeSpec("hoodie", "#1F2937", "none", 1.02),
    "crowd_npc": ArchetypeSpec("tshirt", "#64748B", "none", 0.82),
    "brain_staff": ArchetypeSpec("tshirt", "#F472B6", "brain", 0.96),
}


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
    shift = radius * (.14 if facing != "front" else 0)
    y = cy - radius * .07
    for x in (cx + shift - radius * .32, cx + shift + radius * .32):
        draw.rounded_rectangle((x - radius * .28, y - radius * .21, x + radius * .28, y + radius * .21),
                               radius=radius * .055, outline=ink, width=stroke,
                               fill=ink if name == "villain_dark" else None)
    draw.line((cx + shift - radius * .09, y, cx + shift + radius * .09, y), fill=ink, width=stroke)


def crowd_layer(sprite: Image.Image) -> Image.Image:
    """One background layer, so the crowd never consumes the speaker slot."""
    small = ImageOps.grayscale(sprite).convert("RGBA")
    small.putalpha(sprite.getchannel("A").point(lambda a: a * .75))
    layer = Image.new("RGBA", (sprite.width * 2, sprite.height))
    layer.alpha_composite(small, (0, 0))
    layer.alpha_composite(ImageOps.mirror(small), (sprite.width, 0))
    return layer
