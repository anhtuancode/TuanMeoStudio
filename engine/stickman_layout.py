"""Shared actor anchors and canonical 9:16 safe-zone layout constants."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

CANVAS_WIDTH = 1080
CANVAS_HEIGHT = 1920
TOP_SAFE_MARGIN_RATIO = (0.0, 0.10)
GRAPHIC_SAFE_BOX_RATIO = (0.08, 0.12, 0.92, 0.66)  # x: 8%..92%, y: 12%..66% (max 54% height)
SUBTITLE_SAFE_ZONE_RATIO = (0.09, 0.71, 0.91, 0.77)  # fixed y: 71%..77%, x margin >= 9%
SUBTITLE_Y_RATIO = 0.735
SUBTITLE_FIXED_Y_RATIO = SUBTITLE_Y_RATIO
GROUND_LEVEL_RATIO_FULLBODY = 0.655  # full-body shoes stay >= 115px above SUBTITLE_SAFE_ZONE (1373px)
REACTION_ICON_SUBTITLE_GAP_PX = 60
CLOSE_REACTION_MAX_Y_RATIO = 0.65  # Strict waist/torso fade cutoff well above subtitle safe zone (0.71)


def clip_close_reaction_above_subtitle(
    sprite,
    paste_y: int,
    frame_height: int = CANVAS_HEIGHT,
    *,
    max_y_ratio: float = CLOSE_REACTION_MAX_Y_RATIO,
    fade_px: int = 28,
):
    """Zero mascot alpha pixels at/below max_y_ratio so close_reaction never overlaps subtitles."""
    cutoff_y = int(round(frame_height * max_y_ratio))
    sprite_bot = paste_y + sprite.height
    if sprite_bot <= cutoff_y:
        return sprite
    out = sprite.copy()
    alpha = out.getchannel("A")
    px = alpha.load()
    w, h = out.size
    rel_cut = max(0, min(h, cutoff_y - paste_y))
    rel_fade = max(0, rel_cut - max(0, fade_px))
    for y in range(rel_fade, h):
        if y >= rel_cut:
            for x in range(w):
                px[x, y] = 0
        else:
            factor = max(0.0, (rel_cut - y) / float(max(1, rel_cut - rel_fade)))
            for x in range(w):
                val = px[x, y]
                if val:
                    px[x, y] = int(round(val * factor))
    out.putalpha(alpha)
    return out


def graphic_safe_box(width: int = CANVAS_WIDTH, height: int = CANVAS_HEIGHT) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = GRAPHIC_SAFE_BOX_RATIO
    return (round(width * x0), round(height * y0), round(width * x1), round(height * y1))


def subtitle_safe_box(width: int = CANVAS_WIDTH, height: int = CANVAS_HEIGHT) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = SUBTITLE_SAFE_ZONE_RATIO
    return (round(width * x0), round(height * y0), round(width * x1), round(height * y1))


def box_overlap_px(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> int:
    ow = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    oh = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return ow * oh


def boxes_overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    return box_overlap_px(a, b) > 0


def fit_box_in_graphic_safe_zone(
    w: float,
    h: float,
    canvas_w: int = CANVAS_WIDTH,
    canvas_h: int = CANVAS_HEIGHT,
    *,
    center_y_ratio: float | None = None,
) -> tuple[int, int, int, int]:
    """Auto-scale a graphic box to fit strictly inside GRAPHIC_SAFE_BOX with 0px subtitle overlap."""
    gx0, gy0, gx1, gy1 = graphic_safe_box(canvas_w, canvas_h)
    max_w = max(1, gx1 - gx0)
    max_h = max(1, gy1 - gy0)
    src_w = max(1.0, float(w))
    src_h = max(1.0, float(h))
    scale = min(1.0, max_w / src_w, max_h / src_h)
    fw = max(1, int(round(src_w * scale)))
    fh = max(1, int(round(src_h * scale)))
    cx = (gx0 + gx1) * 0.5
    cy = (canvas_h * center_y_ratio) if center_y_ratio is not None else (gy0 + gy1) * 0.5
    x0 = max(gx0, min(gx1 - fw, int(round(cx - fw * 0.5))))
    y0 = max(gy0, min(gy1 - fh, int(round(cy - fh * 0.5))))
    return (x0, y0, x0 + fw, y0 + fh)


def is_duplicate_graphic_text(graphic_texts: list[str], narration: str, threshold: float = 0.65) -> bool:
    """Return True when graphic overlay text echoes a large share of the narration sentence."""
    def _tokens(s: str) -> list[str]:
        norm = unicodedata.normalize("NFC", str(s or "").casefold())
        return [t for t in re.findall(r"\w+", norm) if len(t) >= 2]

    nar_tokens = _tokens(narration)
    if len(nar_tokens) < 4:
        return False
    gfx_joined = " ".join(str(t or "") for t in (graphic_texts or []))
    gfx_tokens = _tokens(gfx_joined)
    if len(gfx_tokens) < 4:
        return False
    nar_set = set(nar_tokens)
    gfx_set = set(gfx_tokens)
    overlap_nar = len(nar_set & gfx_set) / float(len(nar_set))
    overlap_gfx = len(nar_set & gfx_set) / float(len(gfx_set))
    return overlap_nar >= threshold or (len(gfx_tokens) >= 6 and overlap_gfx >= 0.85)


@dataclass(frozen=True)
class Placement:
    x: int
    foot_y: int
    height: int
    close_up: bool

    def top(self, sprite_height: int, frame_height: int, *, waist_cropped: bool = False) -> int:
        if self.close_up:
            # Keep waist-cropped close_reaction bust strictly ABOVE SUBTITLE_SAFE_ZONE (y >= 0.71)
            # with clean soft bottom edge at y = 0.675 (0px overlap on ALL mascot alpha pixels).
            close_bottom = round(frame_height * 0.675)
            return close_bottom - sprite_height if waist_cropped else round(close_bottom - sprite_height * .82)
        return self.foot_y - round(sprite_height * .94)


def placements(
    chars: list[dict],
    shot: str | None,
    ground: float | None,
    width: int,
    height: int,
    camera_angle: str | None = None,
):
    from stickman_compositor import SHOT_LAYOUT_RULES, SUBTITLE_SAFE_MAX_Y_RATIO, _resolve_char_height

    angle = str(camera_angle or "").strip().lower()
    if shot != "macro_object_only":
        shot = {"wide": "wide_world", "medium": "medium_scene", "close_up": "close_reaction"}.get(angle, shot)
    is_landscape = width > height
    positions = (
        {"left": .24, "center": .50, "right": .76}
        if is_landscape
        else {"left": .28, "center": .50, "right": .72}
    )
    leads = [c for c in chars if not c.get("crowd")]
    count = len(leads)
    if count == 2 and leads[0].get("position") == leads[1].get("position"):
        xs = [.30, .70] if is_landscape else [.28, .72]
    else:
        xs = [positions.get(c.get("position"), .50) for c in leads]
    if angle == "over_shoulder" and count == 1 and xs[0] == .50:
        xs = [.62 if leads[0].get("facing") == "left" else .38]
    default_y = (.86 if is_landscape else SHOT_LAYOUT_RULES.get(shot, (0, 0, 0, GROUND_LEVEL_RATIO_FULLBODY))[3])
    lead_index = 0
    for spec in chars:
        raw_y = ground if ground is not None else spec.get("y_anchor") or default_y
        y = float(raw_y)
        if is_landscape:
            y = max(.72, min(.90, y))
        else:
            y = max(.54, min(GROUND_LEVEL_RATIO_FULLBODY, y))
        if spec.get("crowd"):
            crowd_h = round(height * (.42 if is_landscape else .25))
            yield Placement(round(width * .5), round(height * (y - .09)), crowd_h, False)
            continue
        idx = lead_index
        lead_index += 1
        close = shot == "close_reaction"
        if is_landscape:
            land_ratio = {"wide_world": .50, "medium_scene": .62, "close_reaction": .95}.get(shot or "", .62)
            size = round(height * land_ratio)
            if count == 2:
                size = round(size * (.92 if not close else .84))
        else:
            # Close-reaction bust anchored flush to bottom y=1920:
            # 0.46 * 1920 = 883px keeps existing scale-band contract (0.40..0.48),
            # head & shoulders sit cleanly in y~48%..69% (0px overlap with SUBTITLE_SAFE_ZONE y=71%..77%),
            # lower waist/torso extended smoothly down to y=1920.
            size = round(height * .46) if close else _resolve_char_height(spec, height, shot, count)
            if angle == "low_angle" and not close:
                size = round(size * 1.12)
                y = min(SUBTITLE_SAFE_MAX_Y_RATIO + 0.06, y + 0.05)
            if count == 2:
                if close and any(c.get("dialogue") for c in leads):
                    size = round(height * .54)
                elif not close and idx == 1:
                    size = round(size * .88)
        yield Placement(round(width * xs[idx]), round(height * y), size, close)


def face_box(sprite, x: int, y: int) -> tuple[int, int, int, int]:
    cx, cy, radius = sprite.info["face"]
    return round(x + cx - radius), round(y + cy - radius), round(x + cx + radius), round(y + cy + radius)
