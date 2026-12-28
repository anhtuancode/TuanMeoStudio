"""Scene lighting sampled once, applied to the pre-rendered sprite variants."""
from __future__ import annotations

import os
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageFilter, ImageStat


@dataclass(frozen=True)
class BgLighting:
    ambient_rgb: tuple[int, int, int]
    luma: float
    light_from_left: bool
    rim_rgb: tuple[int, int, int]
    direction_strength: float = 1.0


def analyze_bg_lighting(bg_img: Image.Image) -> BgLighting:
    bg = bg_img.resize((128, 228), Image.Resampling.BILINEAR).convert("RGB")
    gray = bg.convert("L", (.2126, .7152, .0722, 0))
    left = ImageStat.Stat(gray.crop((0, 0, 64, 228))).mean[0]
    right = ImageStat.Stat(gray.crop((64, 0, 128, 228))).mean[0]
    count = 0
    histogram = gray.histogram()
    for threshold in range(255, -1, -1):
        count += histogram[threshold]
        if count >= .15 * 128 * 228:
            break
    bright = gray.point(lambda v: 255 if v >= threshold else 0)
    rim = tuple(min(255, round(c * 1.1 + 10)) for c in ImageStat.Stat(bg, bright).mean)
    return BgLighting(tuple(round(c) for c in ImageStat.Stat(bg).mean), (left + right) / 510,
                      left >= right, rim, min(1.0, abs(left - right) / 45))


def scene_lighting(bg: Image.Image, chars: list[dict]) -> BgLighting | None:
    if not any(c.get("character_archetype") or c.get("dialogue") for c in chars):
        return None
    if os.getenv("ENABLE_AUTO_RIM_LIGHT", "true").strip().lower() in ("0", "false", "off", "no"):
        return None
    return analyze_bg_lighting(bg)


def apply_character_lighting(sprite_rgba: Image.Image, lighting: BgLighting, is_speaking: bool = True) -> Image.Image:
    alpha = sprite_rgba.getchannel("A")
    rgb = sprite_rgba.convert("RGB")
    ambient = Image.new("RGB", rgb.size, lighting.ambient_rgb)
    rgb = Image.blend(rgb, ambient, .05 + .06 * (1 - lighting.luma))
    dx = max(1, round(7 * rgb.height / 720)) * (1 if lighting.light_from_left else -1)
    shifted = Image.new("L", alpha.size)
    shifted.paste(alpha, (dx, 0))
    edge = ImageChops.subtract(alpha, shifted).filter(ImageFilter.GaussianBlur(abs(dx) / 2))
    strength = (.36 - .18 * lighting.luma) * lighting.direction_strength
    edge = ImageChops.multiply(alpha, edge.point(lambda v: v * strength))
    rgb.paste(lighting.rim_rgb, mask=edge)
    if not is_speaking:
        rgb = rgb.point(lambda v: v * .85)
    rgb.putalpha(alpha)
    return rgb
