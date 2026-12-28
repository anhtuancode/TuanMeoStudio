"""Director-Grade 5-Part Google Flow Pro Prompt Builder & 2-Layer Flow Helpers ($0)."""
from __future__ import annotations

from typing import Any

_CAMERA_DIRECTIVES: dict[str, str] = {
    "punch_in": "crisp dynamic 12% dolly push-in toward the focal subject on the key beat, steady horizon",
    "slow_zoom_in": "smooth, subtle 8% forward dolly push-in, locked steady horizon",
    "zoom_in": "gentle 8% push-in keeping composition centered and clean",
    "zoom_out": "smooth 10% pull-back reveal widening the environment cleanly",
    "pan_left": "slow horizontal pan from right to left across the scene",
    "pan_right": "slow horizontal pan from left to right across the scene",
    "arc_dolly_in": "subtle 3D parallax push-in with slight depth separation",
    "punch_shake": "quick micro camera impact shake (0.15s) on the reveal beat, then steady",
    "shake": "subtle handheld tension tremor without blurring details",
    "static": "locked tripod framing with subtle ambient environment motion only",
}

_FLOW_HARD_NEGATIVES = (
    "Strictly NO morphing limbs, NO realistic human fingers or photorealistic faces on 2D stick figures, "
    "NO extra characters entering frame, NO floating subtitles, NO gibberish text, NO watermarks, "
    "NO letterbox or aspect ratio bars."
)

_FLOW_BG_ONLY_NEGATIVES = (
    "EMPTY BACKGROUND STAGE ONLY — strictly NO people, NO humans, NO stick figures, NO faces, NO hands, "
    "NO readable text, NO gibberish signage, NO watermarks, NO letterbox bars."
)


def build_flow_pro_prompt(
    scene: dict[str, Any],
    *,
    mode: str = "full_scene",
    duration_sec: float | None = None,
) -> str:
    """Build a structured 5-part time-coded English prompt optimized for Google Flow (Veo 3.1 / Omni Flash).

    Modes:
      - "full_scene": animates full uploaded scene_XX.png (ideal for explosive Hook / full-body action).
      - "bg_only": animates empty scene_XX_bg.png so Studio composites crisp 2D lip-synced stickmen on top.
    """
    eff_mode = "bg_only" if str(mode or "").strip().lower() == "bg_only" else "full_scene"
    dur = max(2.0, min(8.0, float(duration_sec or scene.get("durationSec") or 3.5)))
    mid = round(dur * 0.48, 1)

    base_desc = str(
        (scene.get("image_prompt_context") or {}).get("description")
        or scene.get("video_prompt")
        or scene.get("image_prompt")
        or ""
    ).strip()
    # Strip boilerplate prefixes if already wrapped
    for prefix in (
        "Generate a strictly vertical 9:16 portrait video (aspect ratio 9:16, DO NOT switch to 16:9 landscape).",
        "Animate directly from the uploaded image as the exact first frame, keeping all characters fully inside the vertical frame.",
    ):
        base_desc = base_desc.replace(prefix, "").strip()
    if len(base_desc) > 260:
        base_desc = base_desc[:260].rsplit(" ", 1)[0].rstrip(" ,.;")

    motion = str(scene.get("motion") or "slow_zoom_in").strip().lower()
    cam_line = _CAMERA_DIRECTIVES.get(motion, _CAMERA_DIRECTIVES["slow_zoom_in"])
    props = [str(p).strip() for p in (scene.get("required_props") or []) if str(p).strip()]
    prop_clause = f"Focus physical motion on: {', '.join(props[:3])}." if props else "Keep foreground props crisp and physically grounded."
    beat = str(scene.get("beat") or scene.get("phase") or "setup").strip().lower()
    mood = str(scene.get("scene_mood_light") or "warm_indoor").strip().lower()

    if eff_mode == "bg_only":
        return (
            "1) FIRST-FRAME LOCK: Vertical 9:16 2D flat cel-shaded cartoon background animation, locked strictly to the uploaded empty background first frame (exact palette, lighting, and flat vector art style). "
            f"2) TIMED ENVIRONMENT MOTION ({dur:.1f}s): 0.0s–{mid:.1f}s subtle atmospheric life (gentle light flicker, floating dust motes, natural ambient depth); "
            f"{mid:.1f}s–{dur:.1f}s key visual reveal/prop motion matching the '{beat}' beat. "
            f"3) PROPS & SETTING: {base_desc or 'Clean cartoon background environment'}. {prop_clause} Mood: {mood}. "
            f"4) CAMERA: {cam_line}. "
            f"5) CONSTRAINTS: {_FLOW_BG_ONLY_NEGATIVES}"
        )

    return (
        "1) FIRST-FRAME LOCK: Vertical 9:16 2D flat bold cel-shaded cartoon animation, locked strictly to the uploaded first frame (preserve exact round white bald stickman head, thick black outline, round black glasses, bright orange hoodie proportions). "
        f"2) TIMED MICRO-ACTING ({dur:.1f}s): 0.0s–{mid:.1f}s expressive anticipation pose holding clear eye contact and body silhouette; "
        f"{mid:.1f}s–{dur:.1f}s snappy cartoon reaction and gesture peak on the '{beat}' beat. "
        f"3) PROPS & ACTION: {base_desc or 'Expressive 2D cartoon scene'}. {prop_clause} Mood: {mood}. "
        f"4) CAMERA: {cam_line}. "
        f"5) CONSTRAINTS: {_FLOW_HARD_NEGATIVES}"
    )
