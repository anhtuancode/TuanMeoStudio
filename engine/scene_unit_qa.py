"""Pre-Stitch Scene Unit Verifier & Local Auto-Healer ($0, zero heavy ML deps)."""
from __future__ import annotations

from typing import Any

# Maps Vietnamese visual_action keywords / required_props cues -> canonical stickman_compositor PROP
_ACTION_PROP_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("bản đồ", "map", "blueprint", "bản vẽ", "cuộn giấy"), "blueprint"),
    (("hóa đơn", "invoice", "document", "giấy tờ", "hồ sơ", "tờ giấy"), "invoice"),
    (("đóng mộc", "con dấu", "stamp", "dấu đỏ"), "stamp"),
    (("kính lúp", "magnifier", "soi kỹ"), "magnifier"),
    (("điện thoại", "phone", "smartphone", "nhắn tin"), "phone"),
    (("bóng đèn", "lightbulb", "ý tưởng", "nảy ra"), "bulb"),
    (("cuốn sách", "quyển sách", "book", "đọc sách"), "book"),
    (("cà phê", "coffee", "cốc nước", "ly trà"), "coffee"),
    (("chảo", "frying pan", "rán trứng"), "frying_pan"),
    (("chìa khóa", "car key", "khóa xe"), "car_key"),
    (("điều khiển", "remote"), "remote"),
)


def infer_required_prop_for_scene(scene: dict[str, Any]) -> str | None:
    """Infer a canonical 2D stickman prop when visual_action or required_props calls for a held object."""
    action = str(scene.get("visual_action") or "").casefold()
    req_props = " ".join(str(p) for p in (scene.get("required_props") or [])).casefold()
    combined = f"{action} {req_props}"
    if not combined.strip():
        return None
    has_hold_verb = any(
        v in action
        for v in ("cầm", "giơ", "đập", "đóng mộc", "cuộn", "soi", "đọc", "uống", "bấm", "chỉ bằng")
    )
    if not has_hold_verb and not req_props.strip():
        return None
    for keywords, prop_name in _ACTION_PROP_RULES:
        if any(kw in combined for kw in keywords):
            return prop_name
    return None


def verify_and_heal_scene_unit(
    scene: dict[str, Any],
    timing: dict[str, Any] | None = None,
    *,
    is_first: bool = False,
    next_scene: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate and non-destructively heal a single scene BEFORE stitching into the full MP4.

    Returns a summary dict: {"healed": bool, "actions": [...], "warnings": [...]}.
    Mutates `scene` in-memory only when a deterministic local improvement is safe.
    """
    actions: list[str] = []
    warnings: list[str] = []

    # 1. Prop Unit Check: auto-attach missing canonical prop onto active speaker when visual_action demands it
    actors = scene.get("stickman_overlay")
    if isinstance(actors, list) and actors and str(scene.get("shot_type") or "") != "macro_object_only":
        all_none = all(
            isinstance(a, dict) and str(a.get("prop") or "none").strip().lower() in {"", "none"}
            for a in actors
        )
        if all_none:
            inferred = infer_required_prop_for_scene(scene)
            if inferred:
                active_id = str(scene.get("active_speaker_id") or "").strip()
                target_actor = next(
                    (a for a in actors if isinstance(a, dict) and str(a.get("character_id") or "") == active_id),
                    actors[0] if isinstance(actors[0], dict) else None,
                )
                if target_actor is not None:
                    # Never combine prop='bulb' with reaction_icon='bulb'
                    if not (inferred == "bulb" and str(scene.get("reaction_icon") or "").lower() == "bulb"):
                        target_actor["prop"] = inferred
                        actions.append(f"auto_prop:{inferred}")

    # 2. Subtitle Safe-Zone Check: prevent lower captions from overlapping hands/props on single-actor medium/close shots
    if (
        isinstance(actors, list)
        and len(actors) == 1
        and scene.get("subtitle_y_ratio") is None
        and str(scene.get("layout_type") or "standard") == "standard"
    ):
        shot = str(scene.get("shot_type") or "").strip().lower()
        has_prop = str((actors[0] or {}).get("prop") or "none").strip().lower() not in {"", "none"}
        if shot == "close_reaction" or (shot == "medium_scene" and has_prop and not is_first):
            scene["subtitle_y_ratio"] = 0.24
            actions.append("subtitle_safe_zone:0.24")

    # 3. Audio Unit Check: speech rate & section-transition breathing room
    if isinstance(timing, dict):
        nar = str(scene.get("narration") or "").strip()
        words_cnt = len(nar.split())
        dur_ms = float(timing.get("duration_ms") or 0.0)
        pause_ms = float(timing.get("pause_after_ms") or 0.0)
        speech_s = max(0.0, (dur_ms - pause_ms) / 1000.0)
        if speech_s > 0.2 and words_cnt / speech_s > 7.8:
            warnings.append(f"fast_speech:{words_cnt / speech_s:.1f}wps")
            if pause_ms < 180 and next_scene is not None:
                scene["pause_after_ms"] = max(int(scene.get("pause_after_ms") or 0), 180)
                actions.append("pause_pad:180ms")

    # 4. Whiteboard Empty Guard (pre-stitch fallback)
    if str(scene.get("layout_type") or "").strip().lower() == "whiteboard_side":
        from stickman_compositor import has_valid_whiteboard_content

        if not has_valid_whiteboard_content(scene):
            scene["layout_type"] = "standard"
            actions.append("fallback_empty_whiteboard:standard")

    return {"healed": bool(actions), "actions": actions, "warnings": warnings}
