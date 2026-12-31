"""60 canonical reusable 2D rigged actions across 9 behavioral groups + 18 cel-shaded props.

Provides parametric arm/leg/torso offsets, line-of-action lean angles, motion cues
(speed lines, gloom lines), and upgraded cel-shaded handheld prop rendering (+22% larger
for instant 9:16 mobile readability).
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class ActionSpec:
    name: str
    group: str
    left_arm: tuple[float, float] = (-0.16, 0.69)
    right_arm: tuple[float, float] = (0.16, 0.69)
    bob: float = 0.0
    stride_speed: float = 0.0
    sit_weight: float = 0.0
    held_prop: str | None = None
    pulse_hz: float = 0.0
    pulse_amp: float = 0.0
    lean_deg: float = 0.0
    motion_cue: str = "none"  # none | speed_lines | gloom_lines


ACTIONS_BY_GROUP: dict[str, tuple[str, ...]] = {
    "movement": ("idle", "walk", "run", "sprint", "stop", "turn_around", "slide_in"),
    "daily": ("sit_down", "stand_up", "lie_down", "chin_rest", "stretch", "jump", "slump_collapse"),
    "food": ("hold_cup", "drink", "chew", "choke", "set_cup", "spill_drink"),
    "shopping": ("pick_item", "drop_in_cart", "scan_qr", "tap_pay", "carry_bags", "open_box", "return_item"),
    "tech": ("use_phone", "tap_phone", "scroll_phone", "type_laptop", "stare_screen", "drop_phone"),
    "finance": ("pull_wallet", "count_money", "hand_cash", "receive_bill", "check_empty_wallet", "swipe_card", "clutch_wallet"),
    "vehicle": ("open_car_door", "sit_in_car", "drive_car", "brake_hard", "exit_car"),
    "dialogue": ("point", "cross_arms", "nod", "shake_head", "shrug", "wave", "check_watch"),
    "reaction": ("shock", "step_back", "facepalm", "hands_on_head", "fall_back", "flee", "grab", "release"),
}

ACTIONS_60: tuple[str, ...] = tuple(
    name for names in ACTIONS_BY_GROUP.values() for name in names
)

assert len(ACTIONS_60) == 60, f"Expected 60 canonical actions, got {len(ACTIONS_60)}"

PROPS_18: tuple[str, ...] = (
    # 10 legacy props (upgraded with cel-shading + specular sheen + +22% scale)
    "coffee", "phone", "wallet", "money", "receipt", "box", "bag", "card", "laptop", "watch",
    # 8 new high-frequency Que Xuong Phim storytelling props
    "cup_sml", "price_tag", "stamp_red", "magnifying_glass", "megaphone", "stopwatch", "brain_bulb", "calendar_alert",
)

ACTION_SPECS: dict[str, ActionSpec] = {
    # Movement (7)
    "idle": ActionSpec("idle", "movement", (-0.16, 0.69), (0.16, 0.69), bob=0.004, pulse_hz=1.2, pulse_amp=0.004),
    "walk": ActionSpec("walk", "movement", (-0.16, 0.69), (0.16, 0.69), stride_speed=0.28, lean_deg=5.5),
    "run": ActionSpec("run", "movement", (-0.23, 0.58), (0.24, 0.56), stride_speed=0.52, lean_deg=16.0, motion_cue="speed_lines"),
    "sprint": ActionSpec("sprint", "movement", (-0.27, 0.52), (0.28, 0.50), stride_speed=0.68, lean_deg=21.0, motion_cue="speed_lines"),
    "stop": ActionSpec("stop", "movement", (-0.20, 0.66), (0.26, 0.50), lean_deg=-4.0),
    "turn_around": ActionSpec("turn_around", "movement", (-0.18, 0.66), (0.18, 0.66), pulse_hz=2.0, pulse_amp=0.02),
    "slide_in": ActionSpec("slide_in", "movement", (-0.24, 0.58), (0.26, 0.58), stride_speed=0.35, lean_deg=-12.0, motion_cue="speed_lines"),
    # Daily (7)
    "sit_down": ActionSpec("sit_down", "daily", (-0.14, 0.66), (0.14, 0.66), sit_weight=1.0),
    "stand_up": ActionSpec("stand_up", "daily", (-0.16, 0.69), (0.16, 0.69), sit_weight=0.0),
    "lie_down": ActionSpec("lie_down", "daily", (-0.22, 0.64), (0.22, 0.64), sit_weight=0.5),
    "chin_rest": ActionSpec("chin_rest", "daily", (-0.14, 0.68), (0.06, 0.45)),
    "stretch": ActionSpec("stretch", "daily", (-0.19, 0.34), (0.19, 0.34), bob=-0.01),
    "jump": ActionSpec("jump", "daily", (-0.23, 0.33), (0.23, 0.33)),
    "slump_collapse": ActionSpec("slump_collapse", "daily", (-0.15, 0.76), (0.15, 0.76), bob=0.055, lean_deg=10.0, motion_cue="gloom_lines"),
    # Food (6)
    "hold_cup": ActionSpec("hold_cup", "food", (-0.14, 0.69), (0.19, 0.57), held_prop="coffee"),
    "drink": ActionSpec("drink", "food", (-0.14, 0.69), (0.09, 0.46), held_prop="coffee"),
    "chew": ActionSpec("chew", "food", (-0.14, 0.68), (0.15, 0.56), pulse_hz=4.0, pulse_amp=0.012),
    "choke": ActionSpec("choke", "food", (-0.07, 0.47), (0.07, 0.47), pulse_hz=8.0, pulse_amp=0.025),
    "set_cup": ActionSpec("set_cup", "food", (-0.14, 0.69), (0.24, 0.64), held_prop="coffee"),
    "spill_drink": ActionSpec("spill_drink", "food", (-0.20, 0.56), (0.25, 0.53), held_prop="coffee", pulse_hz=6.0, pulse_amp=0.03),
    # Shopping (7)
    "pick_item": ActionSpec("pick_item", "shopping", (-0.14, 0.69), (0.25, 0.53), held_prop="box"),
    "drop_in_cart": ActionSpec("drop_in_cart", "shopping", (-0.14, 0.68), (0.24, 0.60), held_prop="box"),
    "scan_qr": ActionSpec("scan_qr", "shopping", (-0.14, 0.69), (0.25, 0.50), held_prop="phone"),
    "tap_pay": ActionSpec("tap_pay", "shopping", (-0.14, 0.69), (0.23, 0.52), held_prop="card"),
    "carry_bags": ActionSpec("carry_bags", "shopping", (-0.19, 0.72), (0.19, 0.72), held_prop="bag"),
    "open_box": ActionSpec("open_box", "shopping", (-0.13, 0.57), (0.19, 0.53), held_prop="box", pulse_hz=3.5, pulse_amp=0.02),
    "return_item": ActionSpec("return_item", "shopping", (-0.13, 0.60), (0.25, 0.56), held_prop="box"),
    # Tech (6)
    "use_phone": ActionSpec("use_phone", "tech", (-0.13, 0.69), (0.16, 0.52), held_prop="phone"),
    "tap_phone": ActionSpec("tap_phone", "tech", (0.04, 0.55), (0.16, 0.52), held_prop="phone", pulse_hz=5.0, pulse_amp=0.012),
    "scroll_phone": ActionSpec("scroll_phone", "tech", (-0.01, 0.55), (0.15, 0.52), held_prop="phone", pulse_hz=2.8, pulse_amp=0.015),
    "type_laptop": ActionSpec("type_laptop", "tech", (-0.09, 0.61), (0.15, 0.61), held_prop="laptop", pulse_hz=7.0, pulse_amp=0.010),
    "stare_screen": ActionSpec("stare_screen", "tech", (-0.13, 0.68), (0.16, 0.53), held_prop="phone"),
    "drop_phone": ActionSpec("drop_phone", "tech", (-0.21, 0.48), (0.23, 0.72), held_prop="phone"),
    # Finance (7)
    "pull_wallet": ActionSpec("pull_wallet", "finance", (-0.14, 0.69), (0.19, 0.58), held_prop="wallet"),
    "count_money": ActionSpec("count_money", "finance", (-0.10, 0.55), (0.18, 0.53), held_prop="money", pulse_hz=4.5, pulse_amp=0.02),
    "hand_cash": ActionSpec("hand_cash", "finance", (-0.14, 0.69), (0.27, 0.54), held_prop="money"),
    "receive_bill": ActionSpec("receive_bill", "finance", (-0.14, 0.64), (0.22, 0.52), held_prop="receipt"),
    "check_empty_wallet": ActionSpec("check_empty_wallet", "finance", (-0.10, 0.54), (0.18, 0.50), held_prop="wallet", pulse_hz=2.5, pulse_amp=0.015),
    "swipe_card": ActionSpec("swipe_card", "finance", (-0.14, 0.69), (0.25, 0.52), held_prop="card", pulse_hz=3.0, pulse_amp=0.03),
    "clutch_wallet": ActionSpec("clutch_wallet", "finance", (-0.06, 0.56), (0.08, 0.56), held_prop="wallet"),
    # Vehicle (5)
    "open_car_door": ActionSpec("open_car_door", "vehicle", (-0.17, 0.68), (0.27, 0.55)),
    "sit_in_car": ActionSpec("sit_in_car", "vehicle", (-0.12, 0.56), (0.18, 0.56), sit_weight=1.0),
    "drive_car": ActionSpec("drive_car", "vehicle", (-0.06, 0.58), (0.24, 0.56), sit_weight=1.0, pulse_hz=2.0, pulse_amp=0.01),
    "brake_hard": ActionSpec("brake_hard", "vehicle", (-0.21, 0.44), (0.26, 0.46), sit_weight=1.0, lean_deg=10.0),
    "exit_car": ActionSpec("exit_car", "vehicle", (-0.18, 0.62), (0.21, 0.62)),
    # Dialogue (7)
    "point": ActionSpec("point", "dialogue", (-0.135, 0.70), (0.25, 0.51)),
    "cross_arms": ActionSpec("cross_arms", "dialogue", (0.08, 0.59), (-0.08, 0.59)),
    "nod": ActionSpec("nod", "dialogue", (-0.135, 0.70), (0.135, 0.70), bob=0.012, pulse_hz=3.2, pulse_amp=0.015),
    "shake_head": ActionSpec("shake_head", "dialogue", (-0.145, 0.69), (0.145, 0.69), pulse_hz=5.0, pulse_amp=0.012),
    "shrug": ActionSpec("shrug", "dialogue", (-0.21, 0.53), (0.21, 0.53)),
    "wave": ActionSpec("wave", "dialogue", (-0.14, 0.69), (0.22, 0.37), pulse_hz=5.5, pulse_amp=0.038),
    "check_watch": ActionSpec("check_watch", "dialogue", (-0.135, 0.70), (0.11, 0.56), held_prop="watch"),
    # Reaction (8)
    "shock": ActionSpec("shock", "reaction", (-0.23, 0.34), (0.23, 0.34)),
    "step_back": ActionSpec("step_back", "reaction", (-0.22, 0.53), (0.22, 0.53), stride_speed=-0.16, lean_deg=-7.0),
    "facepalm": ActionSpec("facepalm", "reaction", (-0.135, 0.69), (0.04, 0.38)),
    "hands_on_head": ActionSpec("hands_on_head", "reaction", (-0.16, 0.30), (0.16, 0.30)),
    "fall_back": ActionSpec("fall_back", "reaction", (-0.24, 0.38), (0.24, 0.38), bob=0.07, lean_deg=-15.0),
    "flee": ActionSpec("flee", "reaction", (-0.24, 0.36), (0.24, 0.36), stride_speed=0.62, lean_deg=20.0, motion_cue="speed_lines"),
    "grab": ActionSpec("grab", "reaction", (-0.14, 0.69), (0.22, 0.53), held_prop="coffee"),
    "release": ActionSpec("release", "reaction", (-0.14, 0.69), (0.22, 0.55), held_prop="coffee"),
}

assert set(ACTION_SPECS) == set(ACTIONS_60)


def action_pose_offsets(action: str, u: float, seconds: float) -> dict[str, object]:
    """Return eased left/right hand target offsets, bob, lean angle, motion cue, and held prop."""
    spec = ACTION_SPECS.get(action, ACTION_SPECS["idle"])
    ease = min(1.0, 4.0 * u, 4.0 * (1.0 - u)) if action not in {"idle", "walk", "run", "sprint", "flee", "slump_collapse"} else 1.0
    osc = math.sin(seconds * math.tau * spec.pulse_hz) * spec.pulse_amp if spec.pulse_hz > 0 else 0.0
    lx = -0.16 + (spec.left_arm[0] + 0.16) * ease
    ly = 0.69 + (spec.left_arm[1] - 0.69) * ease + osc
    rx = 0.16 + (spec.right_arm[0] - 0.16) * ease + (osc if action == "wave" else 0.0)
    ry = 0.69 + (spec.right_arm[1] - 0.69) * ease + osc
    return {
        "left": (lx, ly),
        "right": (rx, ry),
        "bob": spec.bob * ease + (osc * 0.6 if spec.bob else 0.0),
        "prop": spec.held_prop,
        "lean_deg": spec.lean_deg * ease,
        "motion_cue": spec.motion_cue,
    }


def draw_readable_prop(draw, prop: str, hx: float, hy: float, h: float, sign: int, ink: str, stroke: int) -> None:
    """Draw 18 crisp cel-shaded props (+22% enlarged for clear 9:16 mobile visibility)."""
    pw = max(2, stroke)
    # +22% scale boost over baseline for crisp mobile legibility
    hs = h * 1.22

    if prop == "watch":
        r = max(12.0, hs * 0.036)
        wx, wy = hx + sign * r * 0.22, hy - r * 0.10
        draw.rectangle((wx - r * 0.38, wy - r * 1.48, wx + r * 0.38, wy + r * 1.48), "#1e293b", ink, max(2, pw // 2))
        draw.line((wx - r * 0.18, wy - r * 1.22, wx + r * 0.18, wy - r * 1.22), "#475569", 2)
        draw.line((wx - r * 0.18, wy + r * 1.22, wx + r * 0.18, wy + r * 1.22), "#475569", 2)
        draw.ellipse((wx - r * 1.08, wy - r * 1.08, wx + r * 1.08, wy + r * 1.08), "#cbd5e1", ink, pw)
        draw.ellipse((wx - r * 0.86, wy - r * 0.86, wx + r * 0.86, wy + r * 0.86), "#fff8e3", ink, max(1, pw // 2))
        for ang in (0, 90, 180, 270):
            rad = math.radians(ang)
            draw.line((wx + math.cos(rad) * r * 0.62, wy + math.sin(rad) * r * 0.62,
                       wx + math.cos(rad) * r * 0.80, wy + math.sin(rad) * r * 0.80), ink, 2)
        draw.line((wx, wy - r * 0.64, wx, wy, wx + r * 0.52, wy + r * 0.14), "#dc2626", max(2, pw // 2 + 1))
        draw.ellipse((wx - r * 0.12, wy - r * 0.12, wx + r * 0.12, wy + r * 0.12), ink)
    elif prop == "phone":
        w, hh = max(17.0, hs * 0.052), max(30.0, hs * 0.098)
        px = hx + sign * w * 0.28
        x0, y0, x1, y1 = px - w, hy - hh * 0.78, px + w, hy + hh * 0.30
        draw.rounded_rectangle((x0, y0, x1, y1), 8, "#1e293b", ink, pw)
        # Shaded right bevel
        draw.rounded_rectangle((x0 + w * 1.45, y0 + 2, x1 - 2, y1 - 2), 6, "#0f172a")
        draw.rounded_rectangle((x0 + w * 0.20, y0 + hh * 0.14, x1 - w * 0.20, y1 - hh * 0.14), 5, "#38bdf8")
        # Camera notch + diagonal glass sheen
        draw.rounded_rectangle((px - w * 0.26, y0 + hh * 0.16, px + w * 0.26, y0 + hh * 0.24), 3, "#0f172a")
        draw.polygon([(x0 + w * 0.30, y0 + hh * 0.26), (x0 + w * 0.72, y0 + hh * 0.26),
                      (x0 + w * 0.30, y0 + hh * 0.72)], fill="#bae6fd")
        draw.rounded_rectangle((x0, y0, x1, y1), 8, outline=ink, width=pw)
    elif prop == "wallet":
        w, hh = max(21.0, hs * 0.068), max(15.0, hs * 0.046)
        # Peeking emerald banknote inside wallet
        draw.rectangle((hx - w * 0.65, hy - hh * 1.45, hx + w * 0.55, hy - hh * 0.55), "#10b981", ink, max(2, pw // 2))
        draw.rounded_rectangle((hx - w, hy - hh, hx + w, hy + hh), 7, "#92400e", ink, pw)
        draw.rounded_rectangle((hx - w, hy + hh * 0.25, hx + w, hy + hh), 6, "#78350f")
        draw.line((hx - w * 0.85, hy - hh * 0.72, hx + w * 0.85, hy - hh * 0.72), "#fde68a", 2)
        draw.rounded_rectangle((hx + w * 0.14, hy - hh * 0.32, hx + w * 1.02, hy + hh * 0.32), 5, "#b45309", ink, max(2, pw // 2))
        draw.ellipse((hx + w * 0.30, hy - hh * 0.12, hx + w * 0.54, hy + hh * 0.12), "#facc15")
        draw.rounded_rectangle((hx - w, hy - hh, hx + w, hy + hh), 7, outline=ink, width=pw)
    elif prop == "money":
        w, hh = max(24.0, hs * 0.076), max(13.0, hs * 0.038)
        # Stacked shadow bill behind
        draw.rounded_rectangle((hx - w + 4, hy - hh - 6, hx + w + 4, hy + hh - 6), 5, "#047857", ink, max(2, pw // 2))
        draw.rounded_rectangle((hx - w, hy - hh, hx + w, hy + hh), 5, "#10b981", ink, pw)
        draw.rectangle((hx - w * 0.18, hy - hh + 2, hx + w * 0.18, hy + hh - 2), "#f8fafc", ink, 1)
        draw.ellipse((hx - hh * 0.52, hy - hh * 0.52, hx + hh * 0.52, hy + hh * 0.52), "#a7f3d0", ink, max(1, pw // 2))
        draw.line((hx - w * 0.72, hy - hh * 0.52, hx - w * 0.42, hy - hh * 0.52), "#d1fae5", 2)
    elif prop == "receipt":
        w, hh = max(18.0, hs * 0.058), max(28.0, hs * 0.092)
        x0, y0, x1, y1 = hx - w, hy - hh * 0.90, hx + w, hy + hh * 0.28
        # Serrated zigzag torn top & bottom paper edges
        teeth = 5
        pts = [(x0 + i * (2 * w / teeth), y0 + (5 if i % 2 else 0)) for i in range(teeth + 1)]
        pts += [(x1 - i * (2 * w / teeth), y1 - (5 if i % 2 else 0)) for i in range(teeth + 1)]
        draw.polygon(pts, fill="#fefce8", outline=ink, width=pw)
        draw.rectangle((x1 - w * 0.26, y0 + 6, x1 - 2, y1 - 6), "#fef3c7")
        for ry in (0.68, 0.48, 0.28):
            draw.line((x0 + w * 0.26, hy - hh * ry, x1 - w * 0.30, hy - hh * ry), "#64748b", max(2, pw // 2))
        # Highlighted TOTAL row
        draw.rounded_rectangle((x0 + w * 0.22, y1 - hh * 0.28, x1 - w * 0.22, y1 - hh * 0.12), 3, "#f97316")
        draw.polygon(pts, outline=ink, width=pw)
    elif prop == "box":
        w, hh = max(25.0, hs * 0.086), max(21.0, hs * 0.070)
        # Top lighter flap + shaded right side (2.5D parcel box)
        draw.polygon([(hx - w, hy - hh), (hx - w * 0.60, hy - hh * 1.42), (hx + w * 1.18, hy - hh * 1.42), (hx + w * 0.80, hy - hh)],
                     fill="#f59e0b", outline=ink, width=pw)
        draw.rectangle((hx - w, hy - hh, hx + w * 0.80, hy + hh * 0.85), "#d97706", ink, pw)
        draw.polygon([(hx + w * 0.80, hy - hh), (hx + w * 1.18, hy - hh * 1.42), (hx + w * 1.18, hy + hh * 0.44), (hx + w * 0.80, hy + hh * 0.85)],
                     fill="#b45309", outline=ink, width=pw)
        draw.rectangle((hx - w * 0.24, hy - hh, hx + w * 0.06, hy + hh * 0.85), "#fde68a", ink, max(1, pw // 2))
        draw.rectangle((hx + w * 0.22, hy + hh * 0.24, hx + w * 0.64, hy + hh * 0.58), "#f8fafc", ink, 1)
    elif prop == "bag":
        w, hh = max(21.0, hs * 0.070), max(23.0, hs * 0.076)
        draw.arc((hx - w * 0.52, hy - hh * 0.36, hx + w * 0.52, hy + hh * 0.38), 180, 360, ink, max(5, pw + 2))
        draw.arc((hx - w * 0.52, hy - hh * 0.36, hx + w * 0.52, hy + hh * 0.38), 180, 360, "#cbd5e1", max(2, pw // 2 + 1))
        draw.rounded_rectangle((hx - w, hy + hh * 0.02, hx + w, hy + hh * 1.15), 7, "#0d9488", ink, pw)
        draw.rectangle((hx + w * 0.45, hy + hh * 0.06, hx + w - 2, hy + hh * 1.12), "#0f766e")
        draw.line((hx - w * 0.72, hy + hh * 0.28, hx - w * 0.72, hy + hh * 0.88), "#5eead4", 3)
        draw.rounded_rectangle((hx - w, hy + hh * 0.02, hx + w, hy + hh * 1.15), 7, outline=ink, width=pw)
    elif prop == "card":
        w, hh = max(22.0, hs * 0.070), max(13.0, hs * 0.044)
        draw.rounded_rectangle((hx - w, hy - hh, hx + w, hy + hh), 6, "#facc15", ink, pw)
        draw.polygon([(hx - w * 0.20, hy + hh), (hx + w * 0.40, hy - hh), (hx + w * 0.78, hy - hh), (hx + w * 0.18, hy + hh)], fill="#fef08a")
        draw.rectangle((hx - w + 2, hy - hh * 0.52, hx + w - 2, hy - hh * 0.18), "#0f172a")
        draw.rounded_rectangle((hx - w * 0.72, hy + hh * 0.06, hx - w * 0.24, hy + hh * 0.58), 3, "#cbd5e1", ink, 1)
        draw.rounded_rectangle((hx - w, hy - hh, hx + w, hy + hh), 6, outline=ink, width=pw)
    elif prop == "laptop":
        w, hh = max(32.0, hs * 0.112), max(19.0, hs * 0.070)
        draw.rounded_rectangle((hx - w, hy - hh * 1.12, hx + w, hy), 6, "#334155", ink, pw)
        draw.rectangle((hx - w * 0.84, hy - hh * 0.96, hx + w * 0.84, hy - hh * 0.14), "#60a5fa")
        draw.polygon([(hx - w * 0.78, hy - hh * 0.92), (hx - w * 0.18, hy - hh * 0.92),
                      (hx - w * 0.78, hy - hh * 0.24)], fill="#bfdbfe")
        draw.polygon([(hx - w * 1.18, hy), (hx + w * 1.18, hy), (hx + w * 1.02, hy + hh * 0.24), (hx - w * 1.02, hy + hh * 0.24)],
                     fill="#94a3b8", outline=ink, width=max(2, pw // 2))
    elif prop == "coffee":
        r = max(14.0, hs * 0.056)
        cx = hx - sign * r * 0.35
        # Curling steam wisps above lid
        for sx in (-0.36, 0.22):
            draw.arc((cx + r * (sx - 0.18), hy - r * 1.95, cx + r * (sx + 0.18), hy - r * 1.12), 110, 270, "#e2e8f0", max(2, pw // 2))
            draw.arc((cx + r * (sx - 0.16), hy - r * 2.28, cx + r * (sx + 0.20), hy - r * 1.65), 290, 90, "#cbd5e1", max(2, pw // 2))
        # Tapered cup body + cel shadow + orange sleeve + domed lid
        pts = [(cx - r * 0.88, hy - r * 0.82), (cx + r * 0.88, hy - r * 0.82), (cx + r * 0.68, hy + r * 0.98), (cx - r * 0.68, hy + r * 0.98)]
        draw.polygon(pts, fill="#fffdf2", outline=ink, width=pw)
        draw.polygon([(cx + r * 0.26, hy - r * 0.80), (cx + r * 0.84, hy - r * 0.80), (cx + r * 0.66, hy + r * 0.96), (cx + r * 0.20, hy + r * 0.96)], fill="#e2e8f0")
        sleeve = [(cx - r * 0.82, hy - r * 0.22), (cx + r * 0.82, hy - r * 0.22), (cx + r * 0.74, hy + r * 0.50), (cx - r * 0.74, hy + r * 0.50)]
        draw.polygon(sleeve, fill="#f97316", outline=ink, width=max(2, pw // 2))
        draw.rounded_rectangle((cx - r * 1.02, hy - r * 1.08, cx + r * 1.02, hy - r * 0.72), 6, "#64748b", ink, pw)
        draw.polygon(pts, outline=ink, width=pw)
    # --- 8 NEW HIGH-IMPACT PROPS ---
    elif prop == "cup_sml":
        base_y = hy + hs * 0.055
        cw = max(11.0, hs * 0.036)
        specs = [(-cw * 1.45, hs * 0.068, "#e2e8f0"), (0.0, hs * 0.095, "#f97316"), (cw * 1.45, hs * 0.118, "#38bdf8")]
        for dx, ch, col in specs:
            cx = hx + dx
            pts = [(cx - cw * 0.62, base_y - ch), (cx + cw * 0.62, base_y - ch), (cx + cw * 0.44, base_y), (cx - cw * 0.44, base_y)]
            draw.polygon(pts, fill=col, outline=ink, width=max(2, pw - 1))
            draw.rounded_rectangle((cx - cw * 0.72, base_y - ch - 6, cx + cw * 0.72, base_y - ch + 2), 3, "#f8fafc", ink, max(1, pw // 2))
            draw.line((cx - cw * 0.34, base_y - ch * 0.82, cx - cw * 0.26, base_y - ch * 0.20), "#ffffff", 2)
    elif prop == "price_tag":
        w, hh = max(24.0, hs * 0.072), max(16.0, hs * 0.048)
        draw.arc((hx - w * 1.25, hy - hh * 1.2, hx - w * 0.55, hy - hh * 0.2), 180, 360, "#cbd5e1", max(2, pw // 2))
        pts = [(hx - w * 0.85, hy), (hx - w * 0.28, hy - hh), (hx + w, hy - hh), (hx + w, hy + hh), (hx - w * 0.28, hy + hh)]
        draw.polygon(pts, fill="#ef4444", outline=ink, width=pw)
        draw.rectangle((hx + w * 0.42, hy - hh + 2, hx + w - 2, hy + hh - 2), "#dc2626")
        draw.ellipse((hx - w * 0.52, hy - hh * 0.28, hx - w * 0.22, hy + hh * 0.28), "#fef9c3", ink, max(1, pw // 2))
        draw.rectangle((hx - w * 0.04, hy - hh * 0.30, hx + w * 0.72, hy + hh * 0.30), "#fde047")
        draw.polygon(pts, outline=ink, width=pw)
    elif prop == "stamp_red":
        r = max(18.0, hs * 0.056)
        draw.rounded_rectangle((hx - r, hy + r * 0.06, hx + r, hy + r * 0.62), 6, "#dc2626", ink, pw)
        draw.rectangle((hx - r * 0.86, hy + r * 0.48, hx + r * 0.86, hy + r * 0.74), "#7f1d1d", ink, max(1, pw // 2))
        draw.polygon([(hx - r * 0.36, hy + r * 0.06), (hx + r * 0.36, hy + r * 0.06), (hx + r * 0.24, hy - r * 0.52), (hx - r * 0.24, hy - r * 0.52)],
                     fill="#b91c1c", outline=ink, width=pw)
        draw.ellipse((hx - r * 0.42, hy - r * 1.15, hx + r * 0.42, hy - r * 0.36), "#ef4444", ink, pw)
        draw.ellipse((hx - r * 0.22, hy - r * 0.98, hx - r * 0.02, hy - r * 0.78), "#fca5a5")
    elif prop == "magnifying_glass":
        r = max(18.0, hs * 0.056)
        draw.line((hx - r * 0.22, hy + r * 0.22, hx + r * 0.78, hy + r * 1.22), "#92400e", max(6, pw * 2))
        draw.line((hx - r * 0.22, hy + r * 0.22, hx + r * 0.78, hy + r * 1.22), "#f59e0b", max(3, pw))
        lx, ly = hx - r * 0.24, hy - r * 0.32
        draw.ellipse((lx - r * 0.98, ly - r * 0.98, lx + r * 0.98, ly + r * 0.98), "#bae6fd", ink, pw + 1)
        draw.arc((lx - r * 0.66, ly - r * 0.66, lx + r * 0.66, ly + r * 0.66), 195, 265, "#ffffff", max(3, pw // 2 + 1))
    elif prop == "megaphone":
        r = max(20.0, hs * 0.060)
        draw.polygon([(hx - r * 0.52, hy + r * 0.14), (hx - r * 0.12, hy + r * 0.14), (hx - r * 0.22, hy + r * 0.92), (hx - r * 0.56, hy + r * 0.92)],
                     fill="#334155", outline=ink, width=pw)
        cone = [(hx - r * 0.95, hy - r * 0.24), (hx + r * 0.62, hy - r * 0.92), (hx + r * 0.62, hy + r * 0.52), (hx - r * 0.95, hy + r * 0.16)]
        draw.polygon(cone, fill="#f8fafc", outline=ink, width=pw)
        draw.polygon([(hx + r * 0.34, hy - r * 0.80), (hx + r * 0.62, hy - r * 0.92), (hx + r * 0.62, hy + r * 0.52), (hx + r * 0.34, hy + r * 0.40)],
                     fill="#ef4444", outline=ink, width=max(2, pw // 2))
        for sr in (0.95, 1.28, 1.60):
            draw.arc((hx + r * (0.62 - sr * 0.32), hy - r * (0.20 + sr * 0.48), hx + r * (0.62 + sr * 0.45), hy - r * (0.20 - sr * 0.48)), 310, 50, "#facc15", max(2, pw))
    elif prop == "stopwatch":
        r = max(20.0, hs * 0.062)
        draw.rounded_rectangle((hx - r * 0.28, hy - r * 1.38, hx + r * 0.28, hy - r * 0.98), 4, "#94a3b8", ink, max(2, pw // 2))
        draw.ellipse((hx - r, hy - r, hx + r, hy + r), "#e2e8f0", ink, pw)
        draw.ellipse((hx - r * 0.80, hy - r * 0.80, hx + r * 0.80, hy + r * 0.80), "#ffffff", ink, max(1, pw // 2))
        draw.pieslice((hx - r * 0.72, hy - r * 0.72, hx + r * 0.72, hy + r * 0.72), 270, 355, fill="#fca5a5")
        draw.line((hx, hy - r * 0.62, hx, hy, hx + r * 0.50, hy - r * 0.14), "#dc2626", max(2, pw))
        draw.ellipse((hx - r * 0.11, hy - r * 0.11, hx + r * 0.11, hy + r * 0.11), ink)
    elif prop == "brain_bulb":
        r = max(18.0, hs * 0.056)
        for ang in (-145, -110, -70, -35, 0, 180):
            rad = math.radians(ang)
            draw.line((hx + math.cos(rad) * r * 1.18, hy - r * 0.22 + math.sin(rad) * r * 1.18,
                       hx + math.cos(rad) * r * 1.56, hy - r * 0.22 + math.sin(rad) * r * 1.56), "#facc15", max(2, pw))
        draw.ellipse((hx - r, hy - r * 1.18, hx + r, hy + r * 0.74), "#fef08a", ink, pw)
        # Pink brain-fold filament inside glowing bulb
        draw.ellipse((hx - r * 0.56, hy - r * 0.66, hx + r * 0.05, hy - r * 0.02), "#f9a8d4", "#ec4899", 2)
        draw.ellipse((hx - r * 0.05, hy - r * 0.66, hx + r * 0.56, hy - r * 0.02), "#f9a8d4", "#ec4899", 2)
        draw.rounded_rectangle((hx - r * 0.48, hy + r * 0.56, hx + r * 0.48, hy + r * 1.08), 5, "#94a3b8", ink, pw)
    elif prop == "calendar_alert":
        w, hh = max(24.0, hs * 0.072), max(24.0, hs * 0.070)
        draw.rounded_rectangle((hx - w, hy - hh * 0.85, hx + w, hy + hh * 0.92), 7, "#f8fafc", ink, pw)
        draw.rounded_rectangle((hx - w, hy - hh * 0.85, hx + w, hy - hh * 0.26), 6, "#ef4444", ink, pw)
        for rx in (-w * 0.48, w * 0.48):
            draw.rounded_rectangle((hx + rx - 4, hy - hh * 1.08, hx + rx + 4, hy - hh * 0.60), 3, "#cbd5e1", ink, max(1, pw // 2))
        for r_i in range(2):
            for c_i in range(3):
                gx = hx - w * 0.68 + c_i * w * 0.48
                gy = hy - hh * 0.06 + r_i * hh * 0.40
                draw.rectangle((gx, gy, gx + w * 0.32, gy + hh * 0.24), "#cbd5e1")
        # Red alert "!" badge on bottom-right corner
        br = w * 0.44
        bx, by = hx + w * 0.78, hy + hh * 0.68
        draw.ellipse((bx - br, by - br, bx + br, by + br), "#dc2626", ink, max(2, pw // 2))
        draw.line((bx, by - br * 0.52, bx, by + br * 0.14), "#ffffff", max(3, pw))
        draw.ellipse((bx - 2, by + br * 0.32, bx + 2, by + br * 0.54), "#ffffff")
