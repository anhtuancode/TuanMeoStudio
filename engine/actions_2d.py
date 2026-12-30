"""60 canonical reusable 2D rigged actions across 9 behavioral groups.

Provides parametric arm/leg/torso offsets and readable handheld prop bindings
so `stage_2d.rig_frame` animates all 60 actions cleanly with proper IK elbows
and zero silent fallback to mismatched props.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class ActionSpec:
    name: str
    group: str
    left_arm: tuple[float, float] = (-0.16, 0.69)   # offset from (x, top) scaled by (sign*h, h)
    right_arm: tuple[float, float] = (0.16, 0.69)
    bob: float = 0.0                                # vertical torso bob factor
    stride_speed: float = 0.0                       # horizontal locomotion speed ratio
    sit_weight: float = 0.0
    held_prop: str | None = None                    # phone, coffee, watch, wallet, money, receipt, box, bag, card, laptop
    pulse_hz: float = 0.0
    pulse_amp: float = 0.0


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

ACTION_SPECS: dict[str, ActionSpec] = {
    # Movement (7)
    "idle": ActionSpec("idle", "movement", (-0.16, 0.69), (0.16, 0.69), bob=0.004, pulse_hz=1.2, pulse_amp=0.004),
    "walk": ActionSpec("walk", "movement", (-0.16, 0.69), (0.16, 0.69), stride_speed=0.28),
    "run": ActionSpec("run", "movement", (-0.22, 0.60), (0.22, 0.60), stride_speed=0.52),
    "sprint": ActionSpec("sprint", "movement", (-0.26, 0.54), (0.26, 0.54), stride_speed=0.68),
    "stop": ActionSpec("stop", "movement", (-0.20, 0.66), (0.26, 0.50)),
    "turn_around": ActionSpec("turn_around", "movement", (-0.18, 0.66), (0.18, 0.66), pulse_hz=2.0, pulse_amp=0.02),
    "slide_in": ActionSpec("slide_in", "movement", (-0.24, 0.58), (0.26, 0.58), stride_speed=0.35),
    # Daily (7)
    "sit_down": ActionSpec("sit_down", "daily", (-0.14, 0.66), (0.14, 0.66), sit_weight=1.0),
    "stand_up": ActionSpec("stand_up", "daily", (-0.16, 0.69), (0.16, 0.69), sit_weight=0.0),
    "lie_down": ActionSpec("lie_down", "daily", (-0.22, 0.64), (0.22, 0.64), sit_weight=0.5),
    "chin_rest": ActionSpec("chin_rest", "daily", (-0.14, 0.68), (0.06, 0.45)),
    "stretch": ActionSpec("stretch", "daily", (-0.24, 0.28), (0.24, 0.28), bob=-0.01),
    "jump": ActionSpec("jump", "daily", (-0.27, 0.30), (0.27, 0.30)),
    "slump_collapse": ActionSpec("slump_collapse", "daily", (-0.20, 0.78), (0.20, 0.78), bob=0.055),
    # Food (6)
    "hold_cup": ActionSpec("hold_cup", "food", (-0.16, 0.69), (0.20, 0.57), held_prop="coffee"),
    "drink": ActionSpec("drink", "food", (-0.16, 0.69), (0.09, 0.45), held_prop="coffee"),
    "chew": ActionSpec("chew", "food", (-0.15, 0.68), (0.16, 0.56), pulse_hz=4.0, pulse_amp=0.012),
    "choke": ActionSpec("choke", "food", (-0.07, 0.47), (0.07, 0.47), pulse_hz=8.0, pulse_amp=0.025),
    "set_cup": ActionSpec("set_cup", "food", (-0.16, 0.69), (0.26, 0.64), held_prop="coffee"),
    "spill_drink": ActionSpec("spill_drink", "food", (-0.22, 0.56), (0.28, 0.52), held_prop="coffee", pulse_hz=6.0, pulse_amp=0.03),
    # Shopping (7)
    "pick_item": ActionSpec("pick_item", "shopping", (-0.16, 0.69), (0.28, 0.52), held_prop="box"),
    "drop_in_cart": ActionSpec("drop_in_cart", "shopping", (-0.16, 0.68), (0.26, 0.60), held_prop="box"),
    "scan_qr": ActionSpec("scan_qr", "shopping", (-0.16, 0.69), (0.27, 0.48), held_prop="phone"),
    "tap_pay": ActionSpec("tap_pay", "shopping", (-0.16, 0.69), (0.25, 0.50), held_prop="card"),
    "carry_bags": ActionSpec("carry_bags", "shopping", (-0.22, 0.72), (0.22, 0.72), held_prop="bag"),
    "open_box": ActionSpec("open_box", "shopping", (-0.14, 0.56), (0.20, 0.52), held_prop="box", pulse_hz=3.5, pulse_amp=0.02),
    "return_item": ActionSpec("return_item", "shopping", (-0.14, 0.60), (0.28, 0.56), held_prop="box"),
    # Tech (6)
    "use_phone": ActionSpec("use_phone", "tech", (-0.16, 0.69), (0.21, 0.49), held_prop="phone"),
    "tap_phone": ActionSpec("tap_phone", "tech", (-0.12, 0.52), (0.20, 0.49), held_prop="phone", pulse_hz=5.0, pulse_amp=0.015),
    "scroll_phone": ActionSpec("scroll_phone", "tech", (-0.14, 0.54), (0.21, 0.48), held_prop="phone", pulse_hz=2.8, pulse_amp=0.022),
    "type_laptop": ActionSpec("type_laptop", "tech", (-0.14, 0.60), (0.22, 0.60), held_prop="laptop", pulse_hz=7.0, pulse_amp=0.014),
    "stare_screen": ActionSpec("stare_screen", "tech", (-0.16, 0.68), (0.18, 0.52), held_prop="phone"),
    "drop_phone": ActionSpec("drop_phone", "tech", (-0.24, 0.46), (0.26, 0.74), held_prop="phone"),
    # Finance (7)
    "pull_wallet": ActionSpec("pull_wallet", "finance", (-0.16, 0.69), (0.20, 0.58), held_prop="wallet"),
    "count_money": ActionSpec("count_money", "finance", (-0.10, 0.55), (0.18, 0.53), held_prop="money", pulse_hz=4.5, pulse_amp=0.02),
    "hand_cash": ActionSpec("hand_cash", "finance", (-0.16, 0.69), (0.30, 0.54), held_prop="money"),
    "receive_bill": ActionSpec("receive_bill", "finance", (-0.14, 0.64), (0.22, 0.52), held_prop="receipt"),
    "check_empty_wallet": ActionSpec("check_empty_wallet", "finance", (-0.10, 0.54), (0.18, 0.50), held_prop="wallet", pulse_hz=2.5, pulse_amp=0.015),
    "swipe_card": ActionSpec("swipe_card", "finance", (-0.16, 0.69), (0.26, 0.52), held_prop="card", pulse_hz=3.0, pulse_amp=0.03),
    "clutch_wallet": ActionSpec("clutch_wallet", "finance", (-0.06, 0.56), (0.08, 0.56), held_prop="wallet"),
    # Vehicle (5)
    "open_car_door": ActionSpec("open_car_door", "vehicle", (-0.18, 0.68), (0.29, 0.55)),
    "sit_in_car": ActionSpec("sit_in_car", "vehicle", (-0.12, 0.56), (0.18, 0.56), sit_weight=1.0),
    "drive_car": ActionSpec("drive_car", "vehicle", (-0.10, 0.52), (0.20, 0.52), sit_weight=1.0, pulse_hz=2.0, pulse_amp=0.01),
    "brake_hard": ActionSpec("brake_hard", "vehicle", (-0.22, 0.42), (0.28, 0.44), sit_weight=1.0),
    "exit_car": ActionSpec("exit_car", "vehicle", (-0.20, 0.62), (0.22, 0.62)),
    # Dialogue (7)
    "point": ActionSpec("point", "dialogue", (-0.16, 0.69), (0.29, 0.49)),
    "cross_arms": ActionSpec("cross_arms", "dialogue", (0.06, 0.58), (-0.06, 0.58)),
    "nod": ActionSpec("nod", "dialogue", (-0.16, 0.69), (0.16, 0.69), bob=0.014, pulse_hz=3.2, pulse_amp=0.018),
    "shake_head": ActionSpec("shake_head", "dialogue", (-0.18, 0.68), (0.18, 0.68), pulse_hz=5.0, pulse_amp=0.012),
    "shrug": ActionSpec("shrug", "dialogue", (-0.28, 0.54), (0.28, 0.54)),
    "wave": ActionSpec("wave", "dialogue", (-0.16, 0.69), (0.25, 0.34), pulse_hz=5.5, pulse_amp=0.045),
    "check_watch": ActionSpec("check_watch", "dialogue", (-0.16, 0.69), (0.14, 0.49), held_prop="watch"),
    # Reaction (8)
    "shock": ActionSpec("shock", "reaction", (-0.27, 0.30), (0.27, 0.30)),
    "step_back": ActionSpec("step_back", "reaction", (-0.24, 0.52), (0.24, 0.52), stride_speed=-0.16),
    "facepalm": ActionSpec("facepalm", "reaction", (-0.16, 0.69), (0.04, 0.36)),
    "hands_on_head": ActionSpec("hands_on_head", "reaction", (-0.16, 0.25), (0.16, 0.25)),
    "fall_back": ActionSpec("fall_back", "reaction", (-0.29, 0.34), (0.29, 0.34), bob=0.07),
    "flee": ActionSpec("flee", "reaction", (-0.28, 0.32), (0.28, 0.32), stride_speed=0.62),
    "grab": ActionSpec("grab", "reaction", (-0.16, 0.69), (0.24, 0.52), held_prop="coffee"),
    "release": ActionSpec("release", "reaction", (-0.16, 0.69), (0.24, 0.54), held_prop="coffee"),
}

assert set(ACTION_SPECS) == set(ACTIONS_60)


def action_pose_offsets(action: str, u: float, seconds: float) -> dict[str, object]:
    """Return eased left/right hand target offsets, bob, and held prop name for any of the 60 actions."""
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
    }


def draw_readable_prop(draw, prop: str, hx: float, hy: float, h: float, sign: int, ink: str, stroke: int) -> None:
    """Draw readable, properly sized handheld props (minimum size enforced — never tiny dots)."""
    pw = max(1, stroke)
    if prop == "watch":
        # Enlarged crisp wristwatch dial (radius >= h * 0.052) with navy strap
        r = max(12.0, h * 0.052)
        draw.rectangle((hx - r * 0.36, hy - r * 1.45, hx + r * 0.36, hy + r * 1.45), "#1e293b", ink, max(1, pw // 2))
        draw.ellipse((hx - r, hy - r, hx + r, hy + r), "#fff8e3", ink, max(2, pw))
        draw.line((hx, hy - r * 0.68, hx, hy, hx + r * 0.56, hy + r * 0.12), "#c43d3c", max(2, pw // 2))
        draw.ellipse((hx - r * 0.12, hy - r * 0.12, hx + r * 0.12, hy + r * 0.12), ink)
    elif prop == "phone":
        w, hh = max(16.0, h * 0.055), max(28.0, h * 0.105)
        draw.rounded_rectangle((hx - w, hy - hh * 0.85, hx + w, hy + hh * 0.25), 6, "#0f172a", ink, max(2, pw))
        draw.rounded_rectangle((hx - w * 0.78, hy - hh * 0.70, hx + w * 0.78, hy + hh * 0.10), 4, "#38bdf8", None)
    elif prop == "wallet":
        w, hh = max(18.0, h * 0.068), max(12.0, h * 0.044)
        draw.rounded_rectangle((hx - w, hy - hh, hx + w, hy + hh), 6, "#78350f", ink, max(2, pw))
        draw.rectangle((hx + w * 0.15, hy - hh * 0.3, hx + w, hy + hh * 0.3), "#b45309", ink, max(1, pw // 2))
    elif prop == "money":
        w, hh = max(20.0, h * 0.075), max(11.0, h * 0.036)
        draw.rounded_rectangle((hx - w, hy - hh, hx + w, hy + hh), 4, "#10b981", ink, max(2, pw))
        draw.ellipse((hx - hh * 0.55, hy - hh * 0.55, hx + hh * 0.55, hy + hh * 0.55), "#d1fae5", ink, max(1, pw // 2))
    elif prop == "receipt":
        w, hh = max(16.0, h * 0.055), max(24.0, h * 0.088)
        draw.rectangle((hx - w, hy - hh * 0.9, hx + w, hy + hh * 0.2), "#fefce8", ink, max(2, pw))
        for ry in (0.70, 0.45, 0.20, -0.02):
            draw.line((hx - w * 0.65, hy - hh * ry, hx + w * 0.65, hy - hh * ry), "#64748b", max(2, pw // 2))
    elif prop == "box":
        w, hh = max(22.0, h * 0.085), max(18.0, h * 0.068)
        draw.rectangle((hx - w, hy - hh, hx + w, hy + hh), "#d97706", ink, max(2, pw))
        draw.line((hx - w, hy - hh * 0.2, hx + w, hy - hh * 0.2), "#92400e", max(2, pw // 2))
        draw.rectangle((hx - w * 0.16, hy - hh, hx + w * 0.16, hy + hh), "#fde68a", ink, max(1, pw // 2))
    elif prop == "bag":
        w, hh = max(18.0, h * 0.068), max(20.0, h * 0.075)
        draw.arc((hx - w * 0.55, hy - hh * 0.3, hx + w * 0.55, hy + hh * 0.4), 180, 360, ink, max(2, pw))
        draw.rounded_rectangle((hx - w, hy + hh * 0.05, hx + w, hy + hh * 1.15), 5, "#0d9488", ink, max(2, pw))
    elif prop == "card":
        w, hh = max(18.0, h * 0.068), max(11.0, h * 0.042)
        draw.rounded_rectangle((hx - w, hy - hh, hx + w, hy + hh), 5, "#facc15", ink, max(2, pw))
        draw.rectangle((hx - w, hy - hh * 0.35, hx + w, hy - hh * 0.05), "#0f172a")
    elif prop == "laptop":
        w, hh = max(28.0, h * 0.11), max(16.0, h * 0.068)
        draw.rounded_rectangle((hx - w, hy - hh * 1.1, hx + w, hy), 5, "#334155", ink, max(2, pw))
        draw.rectangle((hx - w * 0.85, hy - hh * 0.95, hx + w * 0.85, hy - hh * 0.14), "#93c5fd")
        draw.line((hx - w * 1.18, hy, hx + w * 1.18, hy), "#475569", max(3, pw))
    elif prop == "coffee":
        r = max(12.0, h * 0.056)
        cx = hx - sign * r * 0.45
        draw.rounded_rectangle((cx - r, hy - r, cx + r, hy + r), max(4, int(r * 0.3)), "#fffdf2", ink, max(2, pw))
        draw.ellipse((cx - r, hy - r, cx + r, hy - r * 0.5), "#814425", ink, 1)
        draw.arc((cx + r * 0.65, hy - r * 0.55, cx + r * 1.45, hy + r * 0.55), 270, 90, ink, max(2, pw // 2))
