"""Shared actor anchors for the compositor, animation and Shorts preview."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Placement:
    x: int
    foot_y: int
    height: int
    close_up: bool

    def top(self, sprite_height: int, frame_height: int) -> int:
        if self.close_up:
            return round(frame_height - sprite_height * .62)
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
    default_y = (.86 if is_landscape else SHOT_LAYOUT_RULES.get(shot, (0, 0, 0, .665))[3])
    lead_index = 0
    for spec in chars:
        raw_y = ground if ground is not None else spec.get("y_anchor") or default_y
        y = float(raw_y)
        if is_landscape:
            y = max(.72, min(.90, y))
        else:
            y = max(.58, min(SUBTITLE_SAFE_MAX_Y_RATIO, y))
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
            size = round(height * .80) if close else _resolve_char_height(spec, height, shot, count)
            if angle == "low_angle" and not close:
                size = round(size * 1.12)
                y = min(SUBTITLE_SAFE_MAX_Y_RATIO + 0.06, y + 0.05)
            if count == 2:
                if close and any(c.get("dialogue") for c in leads):
                    size = round(height * .58)
                elif not close and idx == 1:
                    size = round(size * .88)
        yield Placement(round(width * xs[idx]), round(height * y), size, close)


def face_box(sprite, x: int, y: int) -> tuple[int, int, int, int]:
    cx, cy, radius = sprite.info["face"]
    return round(x + cx - radius), round(y + cy - radius), round(x + cx + radius), round(y + cy + radius)
