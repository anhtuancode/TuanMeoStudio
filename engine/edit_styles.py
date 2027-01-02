"""AI Director — 5 coherent edit style presets synchronized across color, camera, transitions, subtitles & audio."""
from __future__ import annotations

import re
from typing import Any

DEFAULT_EDIT_STYLE = "science_explainer"

EDIT_STYLES: dict[str, dict[str, Any]] = {
    "comedy_fast": {
        "id": "comedy_fast",
        "label_vi": "Hài hước nhịp nhanh",
        "color_filter": "eq=saturation=1.12:contrast=1.04",
        "vignette": None,  # Only apply vignette when scene_mood_light is dramatic_dusk/hook_horror
        "default_transition": "cut",
        "xfade_duration": 0.15,
        "allowed_motions": ["punch_in", "punch_shake", "slow_zoom_in", "zoom_out"],
        "subtitle_highlight_bgr": "&H0000D7FF&",  # Warm gold-orange (#FFD700)
        "subtitle_pop_ms": 110,
        "subtitle_highlight_scale": 122,
        "bgm_mood": "upbeat_quirky",
        "sfx_intensity": "high",
        "use_counter_badge": False,
    },
    "mystery_thriller": {
        "id": "mystery_thriller",
        "label_vi": "Bí ẩn / Tâm lý giật gân",
        "color_filter": "colorbalance=rs=-0.06:gs=-0.02:bs=0.08",
        "vignette": "PI/4",
        "default_transition": "cut",
        "xfade_duration": 0.0,
        "allowed_motions": ["slow_zoom_in", "arc_dolly_in", "shake", "zoom_out"],
        "subtitle_highlight_bgr": "&H003BD4FF&",  # Vivid yellow (#FFD43B) for dark mobile contrast
        "subtitle_pop_ms": 180,
        "subtitle_highlight_scale": 120,
        "bgm_mood": "dark_suspense",
        "sfx_intensity": "tense",
        "use_counter_badge": False,
    },
    "science_explainer": {
        "id": "science_explainer",
        "label_vi": "Khoa học / Giải thích hiện đại",
        "color_filter": "eq=contrast=1.05:brightness=0.02",
        "vignette": None,
        "default_transition": "cut",
        "xfade_duration": 0.0,
        "allowed_motions": ["arc_dolly_in", "slow_zoom_in", "zoom_out", "punch_in"],
        "subtitle_highlight_bgr": "&H00FFF000&",  # Crisp cyan (#00F0FF)
        "subtitle_pop_ms": 140,
        "subtitle_highlight_scale": 122,
        "bgm_mood": "upbeat_quirky",
        "sfx_intensity": "balanced",
        "use_counter_badge": True,
    },
    "debunk_shock": {
        "id": "debunk_shock",
        "label_vi": "Bóc phốt / Cú lừa gây sốc",
        "color_filter": "eq=contrast=1.10:saturation=1.08:brightness=0.02",
        "vignette": "PI/6",
        "default_transition": "cut",
        "xfade_duration": 0.15,
        "allowed_motions": ["punch_shake", "punch_in", "zoom_out", "arc_dolly_in"],
        "subtitle_highlight_bgr": "&H003BD4FF&",  # Vivid yellow (#FFD43B) for dark mobile contrast
        "subtitle_pop_ms": 120,
        "subtitle_highlight_scale": 125,
        "bgm_mood": "dark_suspense",
        "sfx_intensity": "high",
        "use_counter_badge": True,
    },
    "story_emotional": {
        "id": "story_emotional",
        "label_vi": "Kể chuyện cảm xúc / Sâu lắng",
        "color_filter": "colorbalance=rs=0.05:gs=0.02:bs=-0.04",
        "vignette": "PI/5",
        "default_transition": "cut",
        "xfade_duration": 0.0,
        "allowed_motions": ["arc_dolly_in", "slow_zoom_in", "zoom_out"],
        "subtitle_highlight_bgr": "&H0080E5FF&",  # Warm amber-gold (#FFE580)
        "subtitle_pop_ms": 170,
        "subtitle_highlight_scale": 118,
        "bgm_mood": "emotional_warm",
        "sfx_intensity": "soft",
        "use_counter_badge": False,
    },
}

EDIT_STYLE_IDS: tuple[str, ...] = tuple(EDIT_STYLES.keys())


def resolve_style_name(project: dict[str, Any] | None, scene: dict[str, Any] | None = None) -> str:
    """Resolve active edit style: scene.style_override -> project.edit_style -> science_explainer."""
    raw_override = str((scene or {}).get("style_override") or "").strip().lower()
    if raw_override in EDIT_STYLES:
        return raw_override
    raw_root = str((project or {}).get("edit_style") or "").strip().lower()
    if raw_root in EDIT_STYLES:
        return raw_root
    return DEFAULT_EDIT_STYLE


def get_edit_style(style_name: str | None) -> dict[str, Any]:
    key = str(style_name or "").strip().lower()
    return dict(EDIT_STYLES.get(key) or EDIT_STYLES[DEFAULT_EDIT_STYLE])


def resolve_edit_style(project: dict[str, Any] | None, scene: dict[str, Any] | None = None) -> dict[str, Any]:
    return get_edit_style(resolve_style_name(project, scene))


def normalize_ass_bgr(raw_bgr: str | None, fallback: str = "&H0000D7FF&") -> str:
    """Ensure ASS BGR color uses exact &H00BBGGRR& 8-hex syntax (accepts 6-hex &HBBGGRR& too)."""
    s = str(raw_bgr or "").strip().upper()
    if len(s) == 9 and s.startswith("&H") and s.endswith("&"):
        return f"&H00{s[2:8]}&"
    if len(s) == 11 and s.startswith("&H") and s.endswith("&"):
        return s
    return fallback


def normalize_counter_badge_spec(raw: Any) -> dict[str, Any] | None:
    """Accept numeric counter dict or simple top-pill label string/dict."""
    if not raw:
        return None
    if isinstance(raw, str):
        label = raw.strip()
        return {"label": label, "start_value": 0, "end_value": 0, "suffix": "", "color": "#FACC15"} if label else None
    if not isinstance(raw, dict):
        return None
    label = str(raw.get("label") or "").strip()
    start_val = int(raw.get("start_value") or 0)
    end_val = int(raw.get("end_value") if raw.get("end_value") is not None else (raw.get("target") or 0))
    suffix = str(raw.get("suffix") or "").strip()
    color = str(raw.get("color") or "#FACC15").strip() or "#FACC15"
    if not label and end_val <= 0:
        return None
    return {
        "label": label,
        "start_value": start_val,
        "end_value": end_val,
        "suffix": suffix,
        "color": color,
    }


def speech_anchors(words: list[dict], phrases) -> list[float]:
    """Match whole spoken phrases, including punctuation and multi-word TTS tokens."""
    spoken = [(token, word["startSec"]) for word in words
              for token in re.findall(r"\w+", str(word["text"]).casefold())]
    tokens = [token for token, _ in spoken]
    marks = set()
    for phrase in phrases or []:
        target = re.findall(r"\w+", str(phrase).casefold())
        if target:
            for i in range(len(tokens) - len(target) + 1):
                if tokens[i:i + len(target)] == target:
                    marks.add(spoken[i][1])
    return sorted(marks)


def phrase_boundaries(words: list[dict], fps: int) -> list[int]:
    return [round(word["startSec"] * fps) for prev, word in zip(words, words[1:])
            if prev.get("chunk_break") or prev["text"].rstrip().endswith((",", ".", "!", "?", "…", ":", ";"))
            or word["startSec"] - prev.get("endSec", word["startSec"]) >= .18]


def apply_anti_monotony_motions(scenes: list[dict[str, Any]], edit_style: str | None = None) -> list[dict[str, Any]]:
    """Ensure no motion repeats >2 consecutive scenes, rotating inside the active style's allowed motions."""
    style = get_edit_style(edit_style)
    allowed = list(style.get("allowed_motions") or ["arc_dolly_in", "slow_zoom_in", "zoom_out"])
    run_motion = ""
    run_len = 0
    for idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        cur = str(sc.get("motion") or "zoom_in").strip()
        if cur == run_motion:
            run_len += 1
        else:
            run_motion = cur
            run_len = 1
        if run_len >= 3:
            local_style = get_edit_style(sc.get("style_override") or edit_style)
            pool = list(local_style.get("allowed_motions") or allowed)
            beat = sc.get("beat") or sc.get("phase")
            preferred = "punch_in" if beat == "twist" and sc.get("highlight_words") else (
                "zoom_out" if beat in ("setup", "loop_ending") else "slow_zoom_in")
            alt = next((m for m in [preferred, *pool] if m != cur and m in pool), "zoom_out" if cur != "zoom_out" else "slow_zoom_in")
            sc["motion"] = alt
            run_motion = alt
            run_len = 1
        # Enforce debunk_shock hook punch
        if idx == 0 and str(edit_style or "").strip().lower() == "debunk_shock":
            sc["flash_in"] = True
            if str(sc.get("motion") or "") in {"", "static", "slow_zoom_in"}:
                sc["motion"] = "punch_shake"
    return scenes
