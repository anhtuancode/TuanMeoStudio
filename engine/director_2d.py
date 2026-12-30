"""Opt-in multi-topic 2D Shorts director ($0 local, 1080x1920 full-bleed).

Enforces all Que Xuong Phim 2D rendering standards automatically:
- Fixed subtitle axis at y=0.74 (SUBTITLE_SAFE_ZONE y=71%..77%), zero graphic collision.
- Step-by-step animated cards strictly inside GRAPHIC_SAFE_BOX (y=12%..66%).
- Zero double text (compact labels/numbers only on graphic cards).
- Frame 0.0 dynamic hook (punch_in + shock_hit / whoosh_fast + animated visual).
- Expression beat lock (setup/question -> neutral/hopeful/pleading; twist/payoff -> angry_purple/slumped).
- Mandatory close_reaction payoff (1.5–2.2s) + comedy_silence (-60dB) + seamless loop ending.
- 100% hard cut transitions & BGM -23.5dB default (no fade-out on loop).
"""
from __future__ import annotations

import math
import re
import struct
import wave
from pathlib import Path
from typing import Any

from expressions_2d import validate_expression_for_beat
from locations_2d import cached_location_png
from shots import validate_shots
from stickman_layout import CANVAS_HEIGHT, CANVAS_WIDTH, SUBTITLE_FIXED_Y_RATIO, is_duplicate_graphic_text

INK = "#152b42"
PAPER = "#fff9ec"
GOLD = "#ffba48"
TEAL = "#127674"
RED = "#c43d3c"

LOOP_CONNECTORS = (
    "rồi", "để", "và", "đúng kiểu", "lại", "thế là", "cuối cùng", "vẫn", "nhưng",
    "mà", "thành ra", "vì", "nên", "chính là", "ngay cả", "tất cả đều",
)

_HIGHLIGHT_PATTERNS = (
    r"\b(?:một trăm chín mươi chín|hai trăm chín mươi chín|hai trăm mười bốn|tám mươi lăm|một trăm|mười lăm|sáu mươi|mười hai|năm)\s*(?:nghìn|phút|người|tiếng|dòng)\b",
    r"\b\d+[kKđ₫%]?\b",
    r"\b(?:freeship|miễn phí|đặt lịch|cả tiếng|một dòng|vô dụng|ví trống|đúng kiểu|vòng lặp|lỗ thêm)\b",
)


def extract_highlight_words(text: str) -> dict[str, str]:
    """Return compact cyan/yellow ASS highlight map for numbers and key punchline terms."""
    out: dict[str, str] = {}
    low = str(text or "").casefold()
    for pat in _HIGHLIGHT_PATTERNS:
        for m in re.finditer(pat, low):
            tok = m.group(0).strip()
            if tok and tok not in out:
                is_num = bool(re.search(r"\d|nghìn|phút|người|tiếng|một trăm|sáu mươi|mười hai|mười lăm|tám mươi", tok))
                out[tok] = "#22D3EE" if is_num else "#FACC15"
            if len(out) >= 3:
                return out
    return out


def detect_topic(lines: list[str]) -> str:
    joined = " ".join(lines).casefold()
    if any(k in joined for k in ("freeship", "miễn phí vận chuyển", "giỏ hàng", "shipper", "phí ship", "hóa đơn", "đơn hàng")):
        return "freeship"
    if any(k in joined for k in ("họp", "sếp", "đặt lịch", "phòng họp", "đồng nghiệp", "văn phòng")):
        return "office"
    if any(k in joined for k in ("cà phê", "cafe", "quán", "mua hai tặng một", "ly")):
        return "cafe"
    if any(k in joined for k in ("ngân hàng", "thẻ tín dụng", "lãi suất", "atm", "trả góp")):
        return "finance"
    return "general"


def validate_loop_grammar(loop_ending_text: str, hook_text: str) -> bool:
    """Verify loop_ending + hook reads as a connected Vietnamese phrase without stuttered word repeats."""
    tail = re.sub(r"[\s.…]+$", "", str(loop_ending_text or "").strip())
    head = re.sub(r"^[\s.…]+", "", str(hook_text or "").strip())
    if not tail or not head:
        return False
    tail_words = re.findall(r"\w+", tail.casefold())
    head_words = re.findall(r"\w+", head.casefold())
    if not tail_words or not head_words:
        return False
    # Reject identical final and opening word stutter (e.g. "...họp" + "họp...")
    if tail_words[-1] == head_words[0]:
        return False
    # Accept when ending uses an open connector or trailing ellipsis from script flow
    raw_ends_open = str(loop_ending_text or "").strip().endswith(("...", "…", "—", ","))
    tail_low = tail.casefold()
    has_connector = any(tail_low.endswith(c) for c in LOOP_CONNECTORS) or ("—" in tail)
    return raw_ends_open or has_connector or (len(tail_words) >= 3 and len(head_words) >= 3)


def beats(line: str, first: bool = False, *, topic: str = "office") -> list[tuple[str, str]]:
    """Return shot view/phrase plan for a line across office, freeship, and general topics."""
    text = line.casefold()
    if topic == "freeship":
        if first:
            return [("freeship_hook", "")]
        if any(k in text for k in ("giỏ hàng", "199", "một trăm chín mươi chín", "phí ship", "phí vận chuyển")):
            return [("cart", "")]
        if any(k in text for k in ("mua thêm", "một trăm nghìn", "100 nghìn", "bấm mua")):
            return [("living_buy", "")]
        if any(k in text for k in ("hóa đơn", "214", "299", "hai trăm", "tám mươi lăm", "85 nghìn")):
            return [("bill_compare", "")]
        if any(k in text for k in ("shipper", "giao", "hộp", "đống hàng")):
            return [("delivery_stack", "")]
        if any(k in text for k in ("ví", "trống", "hết tiền", "trả lại")):
            return [("empty_wallet", "")]
        if "?" in text or "hỏi" in text:
            return [("living_ask", "")]
        return [("living_host", "")]

    # Office & general cues
    if first and len(line) <= 46 and re.search(r"phút|giờ|tiếng", text) and re.search(r"mất|tốn|hết", text):
        return [("hook", "")]
    if "đặt lịch" in text:
        return [("boss", ""), ("calendar", "đặt lịch")]
    if "nhắn" in text and "sếp" in text and len(line) <= 52:
        return [("phone", "")]
    if "đồng hồ" in text and "năm phút" in text:
        return [("look", ""), ("clock", "đúng" if "đúng" in text else "đồng hồ")]
    if "sáu mươi" in text and "năm phút" in text and "mười hai người" in text:
        return [("math", "")]
    if re.search(r"\b12 người|mười hai người", text):
        return [("people", "")]
    if "hỏi" in text or "?" in text:
        return [("pair", ""), ("reply", "một dòng" if "một dòng" in text else "")]
    if "sếp" in text:
        return [("boss", "")]
    return [("wide" if first else "host", "")]


def plan(lines: list[str], topic: str | None = None) -> list[list[tuple[str, str]]]:
    eff_topic = topic or detect_topic(lines)
    return [beats(line, i == 0, topic=eff_topic) for i, line in enumerate(lines)]


def _cast_for_view(view: str, beat: str, topic: str) -> list[dict[str, Any]]:
    host_expr = validate_expression_for_beat(beat, {
        "look": "focused",
        "reply": "hopeful",
        "pair": "pleading",
        "living_buy": "happy",
        "living_ask": "hopeful",
        "payoff": "angry_purple" if topic == "office" else "slumped",
        "living_host": "neutral",
    }.get(view, "neutral"))
    boss_expr = validate_expression_for_beat(beat, "smug")
    host = {
        "character_id": "host",
        "pose": "panicking" if view == "payoff" and topic == "office" else "standing",
        "facing": "right",
        "position": "center",
        "expression": host_expr,
    }
    if view == "payoff":
        # Upper-body close reaction anchored cleanly so head/glasses sit strictly above y=0.66
        host.update(facing="front", view_id="front", scale=1.08, y_anchor=0.66)
        return [host]
    if view == "pair":
        boss = {"character_id": "boss", "pose": "standing", "facing": "left", "position": "right", "expression": boss_expr}
        host.update(position="left", facing="right", view_id="three_quarter_right", expression="pleading")
        return [host, boss]
    if view == "boss":
        return [{"character_id": "boss", "pose": "standing", "facing": "left", "position": "center", "expression": boss_expr}]
    if view == "look":
        host.update(facing="right", view_id="side_right")
        return [host]
    if view == "reply":
        host.update(facing="front", view_id="front", scale=1.02, y_anchor=0.64)
        return [host]
    if view == "living_buy":
        host.update(facing="front", view_id="front", expression="happy", y_anchor=0.64)
        return [host]
    return [host]


def _card_cfg_for_view(view: str, line: str, topic: str) -> dict[str, Any] | None:
    loc = "living_room" if topic == "freeship" else "meeting_room"
    if view == "hook":
        return {"kind": "hook_clock_burst", "location": "meeting_room", "lighting": "night", "label_top": "5 PHÚT?", "label_bottom": "→ 60 PHÚT!"}
    if view == "phone":
        return {"kind": "chat_mockup", "location": "office_open", "lighting": "night", "header": "SẾP", "message": "HỌP 5'"}
    if view == "clock":
        return {"kind": "clock_dial", "location": "meeting_room", "lighting": "cool_studio", "minute": 5, "label": "5 PHÚT"}
    if view == "people":
        return {"kind": "people_grid", "location": "meeting_room", "lighting": "cool_studio", "label": "12"}
    if view == "math":
        return {"kind": "math_steps", "location": "meeting_room", "lighting": "night",
                "steps": [("12 NGƯỜI", (255, 255, 255, 255)), ("× 5 PHÚT", (34, 211, 238, 255)), ("= 60 PHÚT", (250, 204, 21, 255))]}
    if view == "calendar":
        return {"kind": "calendar_alert", "location": "office_open", "lighting": "night", "label": "LỊCH MỚI", "badge": "TING! +1"}
    if view == "freeship_hook":
        return {"kind": "freeship_hook_wallet", "location": "living_room", "lighting": "night", "label_top": "FREESHIP 15K", "label_bottom": "BAY 100K!"}
    if view == "cart":
        return {"kind": "cart_mockup", "location": loc, "lighting": "cool_studio", "header": "GIỎ HÀNG",
                "rows": [("ĐỒ CẦN MUA", "199K"), ("PHÍ SHIP", "+15K"), ("MUA THÊM", "+100K")], "badge": "FREESHIP 0Đ"}
    if view == "bill_compare":
        return {"kind": "bill_compare", "location": loc, "lighting": "night"}
    if view == "delivery_stack":
        return {"kind": "delivery_stack", "location": "city_street", "lighting": "cool_studio"}
    if view == "empty_wallet":
        return {"kind": "empty_wallet", "location": loc, "lighting": "night"}
    return None


def _ensure_tap_wav(root: Path, view: str) -> str:
    frequency = {"phone": 880, "calendar": 660, "clock": 440, "cart": 780, "bill_compare": 520}.get(view, 440)
    name = f"office_tap_{frequency}.wav"
    folder = root / "audio"
    folder.mkdir(exist_ok=True)
    path = folder / name
    if not path.exists():
        with wave.open(str(path), "wb") as audio:
            audio.setparams((1, 2, 24000, 0, "NONE", ""))
            audio.writeframes(
                b"".join(
                    struct.pack("<h", round(16000 * math.sin(math.tau * frequency * i / 24000) * math.exp(-i / 850)))
                    for i in range(3600)
                )
            )
    return name


def cue(root: Path, view: str, phrase: str) -> dict[str, Any]:
    return {"type": "beat" if phrase else "entry", "anchor_word": phrase, "sfx": _ensure_tap_wav(root, view)}


def direct(
    project: dict[str, Any],
    folder: Path | str,
    *,
    topic: str | None = None,
    add_payoff: bool = False,
) -> None:
    """Create editable 1080x1920 shots in a local 2D project. Preserves already edited scenes & $0 budget."""
    scenes = project.get("scenes") or []
    if not scenes or any(s.get("shots") for s in scenes):
        return

    lines = [str(s.get("narration") or "") for s in scenes]
    eff_topic = topic or detect_topic(lines)
    meta = project.setdefault("meta", {})
    meta.setdefault("width", CANVAS_WIDTH)
    meta.setdefault("height", CANVAS_HEIGHT)
    project.setdefault("audio", {"bgm_intro": "bgm/upbeat_quirky.mp3", "bgm_volume_db": -23.5})
    if project["audio"].get("bgm_volume_db") is None:
        project["audio"]["bgm_volume_db"] = -23.5

    # Ensure recurring secondary cast exists
    cast_ids = {c.get("id") for c in project.setdefault("stickman_cast", [])}
    if eff_topic == "office" and "boss" not in cast_ids:
        project["stickman_cast"].append({"id": "boss", "character_archetype": "boss_suit"})
    elif eff_topic == "freeship" and "shipper" not in cast_ids:
        project["stickman_cast"].append({"id": "shipper", "character_archetype": "shipper_fast"})

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    planned = plan(lines, topic=eff_topic)

    # Pre-generate clean full-bleed layered location PNGs (0 letterbox, cool contrasting tones)
    loc_id = "living_room" if eff_topic == "freeship" else "office_open" if eff_topic == "office" else "cafe" if eff_topic == "cafe" else "city_street"
    bg_wide = cached_location_png(folder, loc_id, "wide", "cool_studio", CANVAS_WIDTH, CANVAS_HEIGHT, blur_radius=4.0).name
    bg_desk = cached_location_png(folder, loc_id, "counter_or_desk", "cool_studio", CANVAS_WIDTH, CANVAS_HEIGHT, blur_radius=5.0).name
    bg_win = cached_location_png(folder, loc_id, "window_side", "day", CANVAS_WIDTH, CANVAS_HEIGHT, blur_radius=5.0).name
    bg_night = cached_location_png(folder, loc_id, "wide", "night", CANVAS_WIDTH, CANVAS_HEIGHT, blur_radius=12.0).name

    for idx, (scene, views) in enumerate(zip(scenes, planned)):
        is_first = idx == 0
        is_last = idx == len(scenes) - 1
        line = str(scene.get("narration") or "")
        beat = scene.get("beat") or (
            "hook" if is_first else
            "loop_ending" if (is_last and (line.strip().endswith(("...", "…")) or scene.get("loop_ending"))) else
            "twist" if any(v in ("calendar", "bill_compare", "empty_wallet") for v, _ in views) else
            "question" if ("?" in line or "hỏi" in line.casefold()) else
            "setup"
        )
        scene.update(
            subtitle_y_ratio=SUBTITLE_FIXED_Y_RATIO,
            lock_subtitle_axis=True,
            transition="cut",
            auto_foley_sfx=False,
            macro_spotlight=False,
            beat=beat,
            suppress_duplicate_subtitle=True,
        )
        if not scene.get("highlight_words"):
            hl = extract_highlight_words(line)
            if hl:
                scene["highlight_words"] = hl
        if scene.get("subtitle_text") == scene.get("narration"):
            scene["subtitle_text"] = re.sub(r"(?<=[,.!?])\s+", " | ", line)

        # Frame 0.0 dynamic hook audio
        if is_first:
            scene.setdefault("sfx_cues", [{"type": "entry", "sfx": "sfx_cc0/shock_hit.ogg", "volume": 0.65}])
        elif any(v in ("calendar", "empty_wallet") for v, _ in views):
            scene["bgm_mode"] = "comedy_silence"
            scene["sfx_cues"] = [{"type": "entry", "sfx": "sfx_cc0/comic_cut.wav", "volume": 0.60}]
        elif any(v == "math" for v, _ in views):
            scene["sfx_cues"] = [{"type": "entry", "sfx": "sfx_cc0/pop.ogg", "volume": 0.50}]

        shots: list[dict[str, Any]] = []
        for view, phrase in views:
            card = _card_cfg_for_view(view, line, eff_topic)
            if view in ("phone", "calendar", "clock", "cart", "bill_compare"):
                scene.setdefault("sfx_cues", []).append(cue(folder.parent, view, phrase))
            if card is not None:
                # Anti double text verification (compact labels only)
                gfx_labels = [str(card.get(k) or "") for k in ("label", "label_top", "label_bottom", "header", "message", "badge") if card.get(k)]
                assert not is_duplicate_graphic_text(gfx_labels, line), f"Double text detected on {view}: {gfx_labels}"
                shot: dict[str, Any] = {
                    "id": view,
                    "image": bg_night,
                    "shot_type": "macro_object_only",
                    "motion": "punch_in" if view in ("hook", "freeship_hook") else "slow_zoom_in",
                    "card_anim": card,
                    "beat": beat,
                }
            else:
                bg_name = bg_win if view in ("look", "reply") else (bg_desk if view in ("boss", "living_buy") else bg_wide)
                is_payoff = is_last and (beat == "loop_ending" or add_payoff)
                eff_view = "payoff" if is_payoff else view
                shot = {
                    "id": view,
                    "image": bg_name,
                    "layered": True,
                    "stickman_overlay": _cast_for_view(eff_view, beat, eff_topic),
                    "shot_type": "close_reaction" if is_payoff else ("wide_world" if view in ("pair", "wide") else "medium_scene"),
                    "motion": "punch_in" if is_payoff else ("slow_zoom_in" if view in ("reply", "boss", "living_buy") else "static"),
                    "view_id": "front" if is_payoff or view in ("boss", "reply", "living_buy") else ("side_right" if view == "look" else "three_quarter_right"),
                    "beat": beat,
                }
                if view in ("look", "pair", "living_buy"):
                    act = "check_watch" if view == "look" else ("tap_phone" if view == "living_buy" else "shrug")
                    scene["action_tracks"] = [{"actor": "host", "action": act, "start": 0, "end": 0.85}]
            if phrase:
                shot["cut_before"] = {"phrase": phrase}
            shots.append(shot)

        # Mandatory close_reaction payoff: never end a video on a static graphic/calendar card.
        if is_last and (beat == "loop_ending" or add_payoff) and shots:
            if shots[-1].get("card_anim") is not None:
                payoff_shot: dict[str, Any] = {
                    "id": "payoff_reaction",
                    "image": bg_win,
                    "layered": True,
                    "stickman_overlay": _cast_for_view("payoff", "payoff", eff_topic),
                    "shot_type": "close_reaction",
                    "motion": "punch_in",
                    "view_id": "front",
                    "beat": "payoff",
                    "acting": {"from": "angry_purple" if eff_topic == "office" else "slumped", "at": 0.0},
                }
                if "đúng kiểu" in line.casefold():
                    payoff_shot["cut_before"] = {"phrase": "đúng kiểu"}
                shots.append(payoff_shot)
            elif shots[-1].get("shot_type") != "close_reaction":
                shots[-1]["shot_type"] = "close_reaction"
                shots[-1]["motion"] = "punch_in"
                shots[-1]["layered"] = True
                shots[-1]["view_id"] = "front"
                shots[-1]["stickman_overlay"] = _cast_for_view("payoff", "payoff", eff_topic)
                shots[-1]["acting"] = {"from": "angry_purple" if eff_topic == "office" else "slumped", "at": 0.0}

        scene["shots"] = validate_shots(shots)
        scene["motion"] = shots[0]["motion"]

    from localization import ensure_localizations
    ensure_localizations(project)
