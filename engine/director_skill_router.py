"""Modular Director Skill Router & Layout Helpers (anti-repetition + $0 Pillow/FFmpeg presets)."""
from __future__ import annotations

import json
import math
import re
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

_REVERSED_ARROW_RE = [
    (re.compile(r"(?<!TỪ\s)(?<!từ\s)\bPHẢI\s*(?:<-|←)\s*TRÁI\b", re.IGNORECASE), "TỪ PHẢI → TRÁI"),
    (re.compile(r"(?<!TỪ\s)(?<!từ\s)\bTRÁI\s*(?:<-|←)\s*PHẢI\b", re.IGNORECASE), "TỪ TRÁI → PHẢI"),
]
_LOOP_QUESTION_PHRASES = ("vì sao", "tại sao", "làm sao", "vì đâu", "sao lại", "ra sao")


def normalize_arrow_text(text: str | None) -> str:
    """Normalize raw ASCII arrows (-> / <-) to Unicode (→ / ←) and fix reversed reading direction."""
    s = str(text or "")
    if not s:
        return s
    for pat, repl in _REVERSED_ARROW_RE:
        s = pat.sub(repl, s)
    s = s.replace("->", "→").replace("<-", "←")
    return s


def check_hook_subtitle_gaps(
    chunks: list[dict[str, Any]],
    hook_end_sec: float = 3.5,
    max_gap_sec: float = 0.30,
) -> list[dict[str, float]]:
    """Return any subtitle gaps > max_gap_sec inside the critical 0..hook_end_sec Hook window."""
    if hook_end_sec <= 0:
        return []
    wins: list[tuple[float, float]] = []
    for c in chunks or []:
        st = float(c.get("start_sec") or 0.0)
        en = float(c.get("end_sec") or 0.0)
        if en > 0.0 and st < hook_end_sec:
            wins.append((max(0.0, st), min(hook_end_sec, en)))
    wins.sort()
    gaps: list[dict[str, float]] = []
    cursor = 0.0
    for st, en in wins:
        if st - cursor > max_gap_sec:
            gaps.append({"start": round(cursor, 3), "end": round(st, 3), "gap": round(st - cursor, 3)})
        cursor = max(cursor, en)
    if hook_end_sec - cursor > max_gap_sec:
        gaps.append({"start": round(cursor, 3), "end": round(hook_end_sec, 3), "gap": round(hook_end_sec - cursor, 3)})
    return gaps


def check_loop_word_repeat(hook_narration: str | None, loop_narration: str | None) -> list[str]:
    """Warn if the last 3 words of loop_ending repeat question keywords already present in the hook."""
    hook_low = str(hook_narration or "").strip().lower()
    loop_clean = re.sub(r"[^\w\sÀ-ỹ]", " ", str(loop_narration or "").lower())
    tail_words = [w for w in loop_clean.split() if w][-3:]
    tail_str = " ".join(tail_words)
    issues: list[str] = []
    for phrase in _LOOP_QUESTION_PHRASES:
        if phrase in tail_str and phrase in hook_low:
            issues.append(f"Lặp từ khóa '{phrase}' giữa cuối câu loop ('{tail_str}') và câu mở đầu hook.")
    return issues

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "config" / "director_skills"

DEFAULT_DIRECTOR_SKILL = "skill_whiteboard_explainer"
MAX_INFOGRAPHIC_SLIDES = 1

HOOK_TYPES: tuple[str, ...] = (
    "interactive_challenge",
    "split_screen_pov",
    "retro_flashback",
    "dramatic_action",
)
LAYOUT_TYPES: tuple[str, ...] = (
    "standard",
    "split_screen",
    "whiteboard_side",
    "retro_tv",
)

# Soft default flow hook prompts per hook template (used when recommend_flow_hook=true)
_FLOW_HOOK_TEMPLATES: dict[str, str] = {
    "interactive_challenge": (
        "Vertical 9:16 2D flat cartoon hook, crisp studio background, dynamic quick camera push-in toward "
        "a puzzling everyday object with a clean pulsing spotlight ring, zero text, no watermark"
    ),
    "split_screen_pov": (
        "Vertical 9:16 split-screen 2D pastel cartoon hook divided horizontally by a clean white line, "
        "top half calm ideal expectation, bottom half chaotic hilarious reality burst, zero text, no watermark"
    ),
    "retro_flashback": (
        "Vertical 9:16 moody midnight navy and warm amber lamp cartoon hook, subtle vintage CRT TV vignette "
        "and soft dust motes drifting into a memory frame, zero text, no watermark"
    ),
    "dramatic_action": (
        "Vertical 9:16 high-contrast 3D layered kraft paper diorama hook, sudden spotlight flash revealing "
        "a dramatic flying prop in crisp stop-motion energy, zero text, no watermark"
    ),
}

_FALLBACK_SKILL: dict[str, Any] = {
    "id": DEFAULT_DIRECTOR_SKILL,
    "label_vi": "Giải thích Khoa học / Bảng trắng",
    "suitable_topics": ["khoa học", "não bộ", "cơ chế", "tâm lý học", "mẹo đời sống"],
    "allowed_hooks": ["interactive_challenge", "split_screen_pov", "dramatic_action"],
    "bg_image_style_prompt": (
        "clean bright minimalist 2D hand-drawn whiteboard sketchbook studio background, crisp white and warm cream "
        "board surfaces, soft even daylight studio illumination, clean empty floor space for character overlay, "
        "no text, no letters, no watermark"
    ),
    "ffmpeg_color_vfx": "eq=contrast=1.05:brightness=0.02",
    "vignette": None,
    "default_transition": "smoothleft",
    "xfade_duration": 0.18,
    "allowed_motions": ["arc_dolly_in", "slow_zoom_in", "zoom_out"],
    "subtitle_highlight_bgr": "&H00FFF000&",
    "subtitle_pop_ms": 140,
    "subtitle_highlight_scale": 122,
    "bgm_mood": "upbeat_quirky",
    "sfx_intensity": "balanced",
    "use_counter_badge": True,
    "use_paper_stop_motion": False,
    "retro_scanlines": False,
    "layout_rules": {"preferred_layouts": ["whiteboard_side", "standard"]},
    "max_infographic_slides": MAX_INFOGRAPHIC_SLIDES,
}


DIRECTOR_SKILLS = {
    "psych_explainer": {
        **_FALLBACK_SKILL, "id": "psych_explainer", "label_vi": "Tâm lý và đời sống",
        "suitable_topics": ["soi gương", "tâm lý", "thói quen", "đời sống", "não bộ"],
        "bg_image_style_prompt": "Warm bright everyday room, clean empty cartoon background, no text",
        "direction": "Ưu tiên host_cam, friend_blue, expert_coat. Dùng cận cảnh phản ứng, sơ đồ hoặc so sánh hai cột. Đặt comedy_silence ở điểm bất ngờ.",
    },
    "mystery_case": {
        **_FALLBACK_SKILL, "id": "mystery_case", "label_vi": "Điều tra bí ẩn",
        "suitable_topics": ["vụ án", "lừa đảo", "deepfake", "bí ẩn", "vụ việc", "lịch sử", "công nghệ"],
        "bg_image_style_prompt": "Dark navy cartoon room, high contrast desk lamp, clean foreground, no text",
        "allowed_motions": ["slow_zoom_in", "punch_in"], "default_transition": "cut",
        "ffmpeg_color_vfx": "eq=contrast=1.10:brightness=-0.025", "bgm_mood": "build_tension",
        "direction": "Ưu tiên host_cam, villain_dark, boss_suit. Cắt sang bằng chứng, dùng punch_in ở chi tiết then chốt và tension_riser nếu có trong danh mục.",
    },
    "fast_mythbuster": {
        **_FALLBACK_SKILL, "id": "fast_mythbuster", "label_vi": "Giải mã lầm tưởng",
        "suitable_topics": ["lầm tưởng", "sự thật bất ngờ", "tiết kiệm", "tài chính", "số liệu"],
        "bg_image_style_prompt": "Clean modern cartoon backdrop, high contrast, large empty area for charts, no text",
        "allowed_motions": ["punch_in", "static"], "default_transition": "cut",
        "direction": "Ưu tiên host_cam, expert_coat, crowd_npc. Nhắm 2,5–3,5 giây mỗi cảnh nếu lời thoại cho phép. Dùng counter_badge, so sánh đúng sai và punch_in vào số liệu.",
    },
}


def load_director_skills(skills_dir: Path | None = None) -> dict[str, dict[str, Any]]:
    """Load all JSON director skill configs from config/director_skills/ (safe fallback)."""
    folder = Path(skills_dir) if skills_dir is not None else SKILLS_DIR
    loaded: dict[str, dict[str, Any]] = {}
    if folder.is_dir():
        for path in sorted(folder.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                continue
            if not isinstance(data, dict):
                continue
            sid = str(data.get("id") or path.stem).strip().lower()
            if sid:
                data["id"] = sid
                data["max_infographic_slides"] = int(data.get("max_infographic_slides") or MAX_INFOGRAPHIC_SLIDES)
                loaded[sid] = data
    if not loaded:
        loaded[DEFAULT_DIRECTOR_SKILL] = dict(_FALLBACK_SKILL)
    return loaded


def director_catalog() -> dict[str, dict[str, Any]]:
    return {**load_director_skills(), **DIRECTOR_SKILLS}


def get_director_skill(skill_id: str | None, skills: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    pool = skills if skills is not None else director_catalog()
    key = str(skill_id or "").strip().lower()
    if key in pool:
        return dict(pool[key])
    return dict(pool.get(DEFAULT_DIRECTOR_SKILL) or _FALLBACK_SKILL)


def resolve_active_skill_id(project: dict[str, Any] | None, scene: dict[str, Any] | None = None) -> str:
    """Resolve active director skill ID: scene.skill_override -> project.director_skill -> default."""
    pool = director_catalog()
    raw_override = str((scene or {}).get("skill_override") or "").strip().lower()
    if raw_override in pool:
        return raw_override
    raw_root = str((project or {}).get("director_skill") or "").strip().lower()
    if raw_root in pool:
        return raw_root
    return DEFAULT_DIRECTOR_SKILL


def has_explicit_director_skill(project: dict[str, Any] | None, scene: dict[str, Any] | None = None) -> bool:
    pool = director_catalog()
    sc_ov = str((scene or {}).get("skill_override") or "").strip().lower()
    pj_sk = str((project or {}).get("director_skill") or "").strip().lower()
    return (sc_ov in pool) or (pj_sk in pool)


def direct_scene(scene: dict, words: list[dict], frames: int, fps: int) -> dict:
    """Resolve one visual emphasis and safe cut points on the local speech timeline."""
    from edit_styles import phrase_boundaries, speech_anchors

    beat = scene.get("beat") or scene.get("phase")
    text = str(scene.get("narration") or " ".join(w["text"] for w in words)).strip()
    kind = "reveal" if beat == "twist" else "question" if text.endswith("?") else "explain"
    if beat == "loop_ending" or scene.get("calm_story"):
        kind = "hold"
    marks = [round(t * fps) for t in speech_anchors(words, scene.get("speech_highlights") or scene.get("highlight_words"))]
    cuts = phrase_boundaries(words, fps)
    turns = [round(t * fps) for t in speech_anchors(words, ("nhưng", "hóa ra", "thật ra", "thế mà", "bỗng"))]
    if turns and kind == "explain":
        kind = "reveal"
    if not marks and kind == "reveal":
        marks = turns
    if not marks and kind == "question":
        marks = [round(w["startSec"] * fps) for w in words if w["text"].rstrip().endswith("?")]
    if not marks and cuts:
        marks = [min(cuts, key=lambda f: abs(f - frames * .48))]
    marks = [f for f in marks if 0 <= f < frames]
    return {"kind": kind, "marks": marks, "cuts": cuts}


def resolve_active_skill(project: dict[str, Any] | None, scene: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return active director skill dict, seamlessly honoring legacy edit_style when director_skill is absent."""
    if has_explicit_director_skill(project, scene):
        return get_director_skill(resolve_active_skill_id(project, scene))
    # Backward compatibility for legacy project.json with only edit_style
    from edit_styles import resolve_edit_style

    es = resolve_edit_style(project, scene)
    base = get_director_skill(DEFAULT_DIRECTOR_SKILL)
    return {
        **base,
        "id": es.get("id") or DEFAULT_DIRECTOR_SKILL,
        "ffmpeg_color_vfx": es.get("color_filter") or base.get("ffmpeg_color_vfx", ""),
        "vignette": es.get("vignette"),
        "default_transition": es.get("default_transition") or "cut",
        "xfade_duration": float(es.get("xfade_duration") or 0.0),
        "allowed_motions": list(es.get("allowed_motions") or base.get("allowed_motions") or []),
        "subtitle_highlight_bgr": es.get("subtitle_highlight_bgr") or base.get("subtitle_highlight_bgr"),
        "subtitle_pop_ms": int(es.get("subtitle_pop_ms") or base.get("subtitle_pop_ms") or 140),
        "subtitle_highlight_scale": int(es.get("subtitle_highlight_scale") or base.get("subtitle_highlight_scale") or 122),
        "bgm_mood": es.get("bgm_mood") or base.get("bgm_mood"),
        "use_counter_badge": bool(es.get("use_counter_badge", True)),
        "use_paper_stop_motion": False,
        "retro_scanlines": False,
        "_legacy_edit_style": True,
    }


def load_recent_projects_from_db(limit: int = 2, *, retention: bool = False) -> list[dict]:
    """Best-effort read of the last N episode director skills from SQLite jobs table."""
    try:
        import sys

        api_dir = str(ROOT / "api")
        if api_dir not in sys.path:
            sys.path.insert(0, api_dir)
        from db import JobDB
        from paths import get_db_path

        db_path = get_db_path()
        if not db_path.is_file():
            return []
        db = JobDB(db_path)
        return db.retention_summaries() if retention else db.list_recent_director_history(limit=limit)
    except Exception:
        return []


def select_director_skill(
    topic: str,
    recent_projects: list[dict[str, Any]] | None = None,
    *,
    skills: dict[str, dict[str, Any]] | None = None,
    stickman: bool = False,
    director_skill: str | None = None,
) -> dict[str, Any]:
    """Choose best-matching skill & hook for `topic` while banning recent consecutive repeats."""
    topic_low = str(topic or "").strip().lower()
    if director_skill:
        catalog = director_catalog()
        if director_skill not in catalog:
            raise ValueError(f"Unknown director skill: {director_skill}")
        pool = {director_skill: catalog[director_skill]}
    elif skills is not None:
        pool = skills
    elif stickman or any(k in topic_low for s in DIRECTOR_SKILLS.values() for k in s["suitable_topics"]):
        pool = DIRECTOR_SKILLS
    else:
        pool = load_director_skills()
    recent = [r for r in (recent_projects if recent_projects is not None else []) if isinstance(r, dict)][:2]
    recent_skills = [str(r.get("director_skill") or "").strip().lower() for r in recent if r.get("director_skill")]
    recent_hooks = [str(r.get("hook_type") or "").strip().lower() for r in recent if r.get("hook_type")]

    # Ban repeating director_skill across last 2 episodes (falls back if pool exhausted)
    banned_skills = {s for s in recent_skills if s in pool}
    candidates = [sid for sid in pool if sid not in banned_skills]
    if not candidates:
        last_only = {recent_skills[0]} if recent_skills else set()
        candidates = [sid for sid in pool if sid not in last_only] or list(pool.keys())

    def _score_skill(sid: str) -> tuple[int, int]:
        sk = pool[sid]
        hits = 0
        for kw in sk.get("suitable_topics") or []:
            kw_low = str(kw or "").strip().lower()
            if kw_low and kw_low in topic_low:
                hits += 2 if " " in kw_low else 1
        # Deterministic tie-break preferring default order only slightly less than keyword match
        pref_bonus = 1 if sid in (DEFAULT_DIRECTOR_SKILL, "psych_explainer") else 0
        return (hits, pref_bonus)

    chosen_id = max(candidates, key=_score_skill)
    if director_skill:
        banned_skills.clear()
    chosen = dict(pool[chosen_id])

    # Hook diversity: never repeat the last episode's hook_type (and avoid last 2 when options exist)
    allowed_hooks = [str(h).strip().lower() for h in (chosen.get("allowed_hooks") or HOOK_TYPES) if str(h).strip().lower() in HOOK_TYPES]
    if not allowed_hooks:
        allowed_hooks = list(HOOK_TYPES)
    banned_hooks = {h for h in recent_hooks[:2] if h in HOOK_TYPES}
    chosen_hook = next((h for h in allowed_hooks if h not in banned_hooks), "")
    if not chosen_hook:
        chosen_hook = next((h for h in HOOK_TYPES if h not in banned_hooks), "")
    if not chosen_hook:
        last_hook = recent_hooks[0] if recent_hooks else ""
        chosen_hook = next((h for h in allowed_hooks if h != last_hook), allowed_hooks[0])

    return {
        "director_skill": chosen_id,
        "skill": chosen,
        "hook_type": chosen_hook,
        "banned_skills": sorted(banned_skills),
        "banned_hooks": sorted(banned_hooks),
        "recommend_flow_hook": True,
        "flow_hook_prompt": _FLOW_HOOK_TEMPLATES.get(chosen_hook, _FLOW_HOOK_TEMPLATES["interactive_challenge"]),
    }


def build_director_router_prompt_block(selection: dict[str, Any]) -> str:
    """Compact prompt block injected into Step A/B so Gemini obeys skill diversity & 1-slide limit."""
    pool = director_catalog()
    catalog = "; ".join(
        f"{sid} ({sk.get('label_vi', sid)} | trans={sk.get('default_transition')} | motions={sk.get('allowed_motions')})"
        for sid, sk in pool.items()
    )
    return (
        f"[DIRECTOR SKILL ROUTER — CHỐNG LẶP PHONG CÁCH]\n"
        f"{selection.get('retention_note', '')}"
        f"- Danh sách Skill: {catalog}\n"
        f"- Chỉ đạo: {selection.get('skill', {}).get('direction', '')}\n"
        f"- Skill đề xuất cho tập này: {selection['director_skill']} (CẤM dùng lại: {selection.get('banned_skills') or 'không'})\n"
        f"- Hook mẫu đề xuất: {selection['hook_type']} trong {list(HOOK_TYPES)} (CẤM lặp: {selection.get('banned_hooks') or 'không'})\n"
        f"- Luật ẩn dụ hình ảnh: Tối đa {MAX_INFOGRAPHIC_SLIDES} slide infographic/chữ mỗi video (max_infographic_slides={MAX_INFOGRAPHIC_SLIDES}); "
        f"ưu tiên ẩn dụ bằng hành động nhân vật & layout_type trong {list(LAYOUT_TYPES)}.\n"
        f"- Khuyến nghị Google Flow Hook: recommend_flow_hook=true, flow_hook_prompt (tiếng Anh ngắn gọn mô tả scene_01)."
    )


def enforce_infographic_slide_limit(scenes: list[dict[str, Any]], max_slides: int = MAX_INFOGRAPHIC_SLIDES) -> list[dict[str, Any]]:
    """Keep at most `max_slides` pure infographic/macro cards; convert excess to character acting shots."""
    limit = max(0, int(max_slides))
    kept = 0
    for sc in scenes:
        if not isinstance(sc, dict):
            continue
        shot = str(sc.get("shot_type") or "").strip().lower()
        sc_style = str(sc.get("scene_style") or "").strip().lower()
        is_card = bool(sc.get("infographic_anim")) or sc_style in {"infographic", "diagram", "whiteboard_sketch"}
        if is_card:
            kept += 1
            if kept > limit:
                sc.pop("infographic_anim", None)
                sc["scene_style"] = "stickman_2d_on_3d"
                if shot == "macro_object_only":
                    sc["shot_type"] = "medium_scene"
                if str(sc.get("layout_type") or "") == "standard":
                    sc["layout_type"] = "whiteboard_side"
    return scenes


def normalize_layout_type(raw: Any) -> str:
    val = str(raw or "").strip().lower()
    return val if val in LAYOUT_TYPES else "standard"


def scene_needs_retro_scanlines(project: dict[str, Any] | None, scene: dict[str, Any] | None, phase: str = "") -> bool:
    sc = scene or {}
    if normalize_layout_type(sc.get("layout_type")) == "retro_tv":
        return True
    if str(sc.get("scene_mood_light") or "").strip().lower() == "retro_tv":
        return True
    if str(phase or sc.get("phase") or sc.get("beat") or "").strip().lower() == "flashback":
        return True
    sk = resolve_active_skill(project, scene)
    return bool(sk.get("retro_scanlines")) and str(sc.get("beat") or sc.get("phase") or "").strip().lower() in {"flashback", "setup"}


def _load_ui_font(size: int) -> ImageFont.ImageFont:
    for candidate in (
        ROOT / "assets" / "fonts" / "BeVietnamPro-ExtraBold.ttf",
        ROOT / "assets" / "fonts" / "BeVietnamPro-Bold.ttf",
    ):
        if candidate.is_file():
            try:
                return ImageFont.truetype(str(candidate), size)
            except OSError:
                pass
    return ImageFont.load_default()


def _load_arrow_font(size: int) -> ImageFont.ImageFont:
    for candidate in (
        Path(r"C:\Windows\Fonts\segoeuib.ttf"),
        Path(r"C:\Windows\Fonts\arialbd.ttf"),
    ):
        if candidate.is_file():
            try:
                return ImageFont.truetype(str(candidate), size)
            except OSError:
                pass
    return _load_ui_font(size)


def _measure_mixed_text(text: str, font: ImageFont.ImageFont, arrow_font: ImageFont.ImageFont) -> float:
    parts = re.split(r"([→←])", text)
    total = 0.0
    dummy = ImageDraw.Draw(Image.new("RGB", (4, 4)))
    for p in parts:
        if not p:
            continue
        f = arrow_font if p in ("→", "←") else font
        total += dummy.textlength(p, font=f)
    return total


def _draw_mixed_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    font: ImageFont.ImageFont,
    fill: tuple[int, int, int, int],
) -> None:
    x, y = float(xy[0]), float(xy[1])
    size = int(getattr(font, "size", 36))
    a_font = _load_arrow_font(size)
    for p in re.split(r"([→←])", text):
        if not p:
            continue
        f = a_font if p in ("→", "←") else font
        y_off = -int(size * 0.04) if p in ("→", "←") else 0
        draw.text((x, y + y_off), p, font=f, fill=fill)
        x += draw.textlength(p, font=f)


def _wrap_ascii_safe(text: str, font: ImageFont.ImageFont, max_w: int, draw: ImageDraw.ImageDraw) -> list[str]:
    clean = normalize_arrow_text(text).strip()
    if not clean:
        return []
    a_font = _load_arrow_font(int(getattr(font, "size", 36)))
    words = clean.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if _measure_mixed_text(cand, font, a_font) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def render_split_screen_image(
    bg_path: Path,
    out_path: Path,
    scene: dict[str, Any],
    project: dict[str, Any],
    *,
    width: int = 1080,
    height: int = 1920,
    divider_px: int = 8,
) -> Path:
    """Compose a 2-half vertical split screen (1080x960 each) with 8px white divider & corner labels."""
    from phase2_common import safe_replace_file
    from stickman_compositor import fit_cover_rgba, render_stickman_rgba, resolve_scene_characters

    half_h = height // 2
    top_custom = Path(str(scene.get("split_top_path"))) if scene.get("split_top_path") else bg_path.with_name(f"{bg_path.stem}_top.png")
    bot_custom = Path(str(scene.get("split_bottom_path"))) if scene.get("split_bottom_path") else bg_path.with_name(f"{bg_path.stem}_bottom.png")
    if top_custom.is_file() and bot_custom.is_file():
        top_crop = fit_cover_rgba(Image.open(top_custom), width, half_h)
        bot_crop = fit_cover_rgba(Image.open(bot_custom), width, half_h)
    else:
        base_bg = fit_cover_rgba(Image.open(bg_path), width, height)
        top_crop = base_bg.crop((0, 0, width, half_h))
        bot_crop = base_bg.crop((0, max(0, height - half_h), width, height))
        # Subtle visual contrast between top (ideal/calm) and bottom (reality/twist)
        top_tint = Image.new("RGBA", top_crop.size, (186, 230, 253, 30))
        bot_tint = Image.new("RGBA", bot_crop.size, (254, 202, 202, 34))
        top_crop = Image.alpha_composite(top_crop, top_tint)
        bot_crop = Image.alpha_composite(bot_crop, bot_tint)

    chars = resolve_scene_characters(project, scene)
    if chars:
        sp0 = render_stickman_rgba(chars[0], target_height=int(half_h * 0.62), supersample=4)
        top_crop.alpha_composite(sp0, (int(width * 0.50) - sp0.width // 2, half_h - int(sp0.height * 0.90)))
        ch_bot = chars[1] if len(chars) >= 2 else {**chars[0], "expression": "shocked", "pose": "panicking"}
        sp1 = render_stickman_rgba(ch_bot, target_height=int(half_h * 0.64), supersample=4)
        bot_crop.alpha_composite(sp1, (int(width * 0.50) - sp1.width // 2, half_h - int(sp1.height * 0.90)))

    canvas = Image.new("RGBA", (width, height), (15, 23, 42, 255))
    canvas.paste(top_crop, (0, 0))
    canvas.paste(bot_crop, (0, half_h))

    draw = ImageDraw.Draw(canvas)
    dy0 = half_h - divider_px // 2
    draw.rectangle((0, dy0, width, dy0 + divider_px), fill=(255, 255, 255, 255))

    raw_labels = scene.get("split_labels")
    if isinstance(raw_labels, list) and len(raw_labels) >= 2:
        lbl_top, lbl_bot = str(raw_labels[0]).strip(), str(raw_labels[1]).strip()
    else:
        lbl_top, lbl_bot = "KỲ VỌNG", "THỰC TẾ"

    font = _load_ui_font(34)
    for label, y0, pill_col in (
        (lbl_top, 38, (14, 165, 233, 225)),
        (lbl_bot, half_h + divider_px + 24, (220, 38, 38, 225)),
    ):
        if not label:
            continue
        tw = int(draw.textlength(label, font=font))
        pad_x, pad_y = 24, 12
        box = (40, y0, 40 + tw + pad_x * 2, y0 + 44 + pad_y * 2)
        draw.rounded_rectangle(box, radius=18, fill=pill_col, outline=(255, 255, 255, 240), width=3)
        draw.text((box[0] + pad_x, box[1] + pad_y - 2), label, font=font, fill=(255, 255, 255, 255))

    tmp = out_path.with_suffix(".split.tmp.png")
    canvas.convert("RGB").save(tmp, "PNG")
    safe_replace_file(tmp, out_path)
    return out_path


def render_animated_split_screen_clip(
    ffmpeg_bin: str,
    bg_path: Path,
    out_mp4: Path,
    scene: dict[str, Any],
    project: dict[str, Any],
    frames: int,
    *,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    divider_px: int = 8,
) -> Path:
    """Render 30fps split-screen: top calm sleeping mascot with floating Zzz, bottom spinning/shrinking falling mascot."""
    from stickman_compositor import fit_cover_rgba, render_stickman_rgba

    half_h = height // 2
    top_custom = Path(str(scene.get("split_top_path"))) if scene.get("split_top_path") else bg_path.with_name(f"{bg_path.stem}_top.png")
    bot_custom = Path(str(scene.get("split_bottom_path"))) if scene.get("split_bottom_path") else bg_path.with_name(f"{bg_path.stem}_bottom.png")
    if top_custom.is_file() and bot_custom.is_file():
        top_bg = fit_cover_rgba(Image.open(top_custom), width, half_h)
        bot_bg = fit_cover_rgba(Image.open(bot_custom), width, half_h)
    else:
        full_bg = fit_cover_rgba(Image.open(bg_path), width, height)
        top_bg = full_bg.crop((0, 0, width, half_h))
        bot_bg = full_bg.crop((0, max(0, height - half_h), width, height))

    mascot_base = {
        "id": "nguoi_que_giai_ma",
        "outfit_type": "hoodie",
        "outfit_color": "#F97316",
        "headgear": "glasses",
        "facial_hair": "none",
        "prop": "none",
    }
    # Top sleeping mascot resting on pillow/bed
    sleep_sprite = render_stickman_rgba(
        {**mascot_base, "expression": "bliss_smile", "pose": "lying_down", "facing": "right"},
        target_height=int(half_h * 0.56),
        supersample=4,
        mood_light="night_blue",
    )
    top_static = top_bg.copy()
    # Position mascot's head snugly on the pillow (center x=540, upper bed y=220..520)
    top_static.alpha_composite(sleep_sprite, (int(width * 0.50) - sleep_sprite.width // 2, int(half_h * 0.14)))
    # Soft tucked blanket veil over torso/legs so mascot looks cozy under the navy blanket (face stays fully visible!)
    blanket_layer = Image.new("RGBA", top_bg.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(blanket_layer)
    bd.rounded_rectangle((int(width * 0.31), int(half_h * 0.49), int(width * 0.69), int(half_h * 0.87)), radius=28, fill=(92, 121, 152, 240), outline=(28, 39, 54, 255), width=5)
    bd.arc((int(width * 0.31), int(half_h * 0.47), int(width * 0.69), int(half_h * 0.60)), 10, 170, fill=(28, 39, 54, 255), width=4)
    top_static = Image.alpha_composite(top_static, blanket_layer)

    # Bottom falling mascot (rotates & shrinks down into the starry abyss vortex!)
    fall_sprite = render_stickman_rgba(
        {**mascot_base, "expression": "shocked", "pose": "panicking", "facing": "front"},
        target_height=int(half_h * 0.68),
        supersample=4,
        mood_light="night_blue",
    )

    raw_labels = scene.get("split_labels")
    lbl_top, lbl_bot = (
        (str(raw_labels[0]).strip(), str(raw_labels[1]).strip())
        if isinstance(raw_labels, list) and len(raw_labels) >= 2
        else ("THỰC TẾ", "CẢM GIÁC")
    )
    lbl_font = _load_ui_font(34)
    zzz_font_lg = _load_ui_font(54)
    zzz_font_sm = _load_ui_font(38)

    # Pre-stamp static corner label on top & prepare bottom label patch
    td_top = ImageDraw.Draw(top_static)
    for label, y0, pill_col in ((lbl_top, 38, (14, 165, 233, 230)),):
        if label:
            tw = int(td_top.textlength(label, font=lbl_font))
            box = (40, y0, 40 + tw + 48, y0 + 68)
            td_top.rounded_rectangle(box, radius=18, fill=pill_col, outline=(255, 255, 255, 240), width=3)
            td_top.text((box[0] + 24, box[1] + 10), label, font=lbl_font, fill=(255, 255, 255, 255))

    cmd = [
        ffmpeg_bin, "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
        "-frames:v", str(frames),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-an",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    vortex_cx, vortex_cy = width // 2, int(half_h * 0.62)

    for fi in range(frames):
        u = fi / max(1, frames - 1)
        # Top half with gentle floating Zzz drifting upward
        t_cur = top_static.copy()
        zd = ImageDraw.Draw(t_cur)
        for zi, (ox, oy, fnt) in enumerate(((595, 260, zzz_font_sm), (635, 195, zzz_font_lg))):
            phase_z = (u * 1.6 + zi * 0.45) % 1.0
            zy = int(oy - phase_z * 95)
            zx = int(ox + math.sin(phase_z * math.pi * 2) * 14)
            za = int(255 * math.sin(phase_z * math.pi))
            if za > 20:
                zd.text((zx + 3, zy + 3), "Zzz" if zi == 1 else "z", font=fnt, fill=(15, 23, 42, za))
                zd.text((zx, zy), "Zzz" if zi == 1 else "z", font=fnt, fill=(254, 240, 138, za))

        # Bottom half: mascot spins + shrinks smoothly down into abyss center
        b_cur = bot_bg.copy()
        scale = max(0.24, 1.05 - 0.72 * (u ** 1.15))
        angle = -u * 300.0
        sw = max(24, int(fall_sprite.width * scale))
        sh = max(24, int(fall_sprite.height * scale))
        sp_s = fall_sprite.resize((sw, sh), Image.Resampling.LANCZOS).rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
        px = vortex_cx - sp_s.width // 2 + int(math.sin(u * 10.0) * 18 * (1.0 - u))
        py = int(half_h * (0.34 + 0.28 * u)) - sp_s.height // 2
        b_cur.alpha_composite(sp_s, (px, py))

        # Corner label bottom half placed at top-left below divider
        if lbl_bot:
            bd2 = ImageDraw.Draw(b_cur)
            tw2 = int(bd2.textlength(lbl_bot, font=lbl_font))
            b_box = (40, 26, 40 + tw2 + 48, 94)
            bd2.rounded_rectangle(b_box, radius=18, fill=(220, 38, 38, 230), outline=(255, 255, 255, 240), width=3)
            bd2.text((b_box[0] + 24, b_box[1] + 10), lbl_bot, font=lbl_font, fill=(255, 255, 255, 255))

        canvas = Image.new("RGBA", (width, height), (15, 23, 42, 255))
        canvas.paste(t_cur, (0, 0))
        canvas.paste(b_cur, (0, half_h))
        ImageDraw.Draw(canvas).rectangle((0, half_h - divider_px // 2, width, half_h + divider_px // 2), fill=(255, 255, 255, 255))
        proc.stdin.write(canvas.convert("RGB").tobytes())

    proc.stdin.close()
    stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    if proc.wait() != 0:
        raise RuntimeError(f"split_screen clip encode failed: {stderr[-400:]}")
    return out_mp4


def _prepare_whiteboard_side_base(
    bg_path: Path,
    scene: dict[str, Any],
    project: dict[str, Any],
    width: int = 1080,
    height: int = 1920,
) -> tuple[Image.Image, dict[str, Any]]:
    """Build auto-fit whiteboard base canvas + diagram layout metadata (light, cream, and dark themes)."""
    from stickman_compositor import extract_whiteboard_content, fit_cover_rgba, render_stickman_rgba, resolve_scene_characters

    theme = str(scene.get("board_theme") or "light").strip().lower()
    if theme == "dark":
        canvas_tint = (15, 23, 42, 165)
        board_fill = (30, 41, 59, 248)
        board_outline = (56, 189, 248, 240)
        accent_bar = (250, 204, 21, 255)
        title_col = (248, 250, 252, 255)
        bullet_col = (226, 232, 240, 255)
        shadow_col = (0, 0, 0, 120)
        arrow_col = (248, 250, 252, 255)
        node_palette = [(12, 74, 110, 255), (120, 53, 15, 255), (127, 29, 29, 255)]
        node_borders = [(56, 189, 248, 255), (250, 204, 21, 255), (248, 113, 113, 255)]
        node_text_col = (248, 250, 252, 255)
        glow_outline = True
    elif theme == "cream":
        canvas_tint = (20, 24, 38, 110)
        board_fill = (234, 228, 211, 250)
        board_outline = (51, 65, 85, 255)
        accent_bar = (234, 88, 12, 255)
        title_col = (15, 23, 42, 255)
        bullet_col = (51, 65, 85, 255)
        shadow_col = (15, 23, 42, 95)
        arrow_col = (30, 41, 59, 255)
        node_palette = [(219, 234, 254, 255), (254, 243, 199, 255), (254, 226, 226, 255)]
        node_borders = [(2, 132, 199, 255), (217, 119, 6, 255), (220, 38, 38, 255)]
        node_text_col = (15, 23, 42, 255)
        glow_outline = False
    else:
        canvas_tint = (255, 255, 255, 40)
        board_fill = (252, 252, 249, 250)
        board_outline = (30, 41, 59, 255)
        accent_bar = (249, 115, 22, 255)
        title_col = (15, 23, 42, 255)
        bullet_col = (51, 65, 85, 255)
        shadow_col = (15, 23, 42, 70)
        arrow_col = (30, 41, 59, 255)
        node_palette = [(224, 242, 254, 255), (254, 243, 199, 255), (254, 226, 226, 255)]
        node_borders = [(2, 132, 199, 255), (217, 119, 6, 255), (220, 38, 38, 255)]
        node_text_col = (15, 23, 42, 255)
        glow_outline = False

    diag_raw, bullets_raw = extract_whiteboard_content(scene)
    has_bullets = bool(bullets_raw)
    has_diagram = len(diag_raw) >= 2

    is_landscape = width > height
    if is_landscape:
        margin_x = 72
        board_top = 115
        board_right = int(width * 0.64)
        text_max_w = (board_right - margin_x) - 104
    else:
        margin_x = 68
        board_top = 185
        board_right = width - margin_x
        text_max_w = (board_right - margin_x) - 110
    title_raw = normalize_arrow_text(str(scene.get("board_title") or scene.get("subtitle_text") or "").replace("|", " ").strip())
    t_font = _load_ui_font(54 if not has_bullets else 48)
    b_font = _load_ui_font(38)

    # Pre-measure content height so the board tightly wraps its content (auto-fit height)
    dummy_draw = ImageDraw.Draw(Image.new("RGBA", (8, 8), (0, 0, 0, 0)))
    title_lines = _wrap_ascii_safe(title_raw, t_font, text_max_w, dummy_draw)[:3]
    title_lh = 70 if not has_bullets else 64
    measure_y = board_top + (90 if not has_bullets else 80) + len(title_lines) * title_lh

    wrapped_bullets: list[list[str]] = []
    if has_bullets:
        measure_y += 22
        for txt_raw in bullets_raw[:4]:
            txt = normalize_arrow_text(txt_raw)
            if not txt:
                continue
            b_lines = _wrap_ascii_safe(txt, b_font, text_max_w - 42, dummy_draw)[:2]
            wrapped_bullets.append(b_lines)
            measure_y += len(b_lines) * 50 + 14

    box_h = 210 if not has_bullets else 155
    box_y0 = measure_y + 32 if has_diagram else measure_y
    if has_diagram:
        measure_y = box_y0 + box_h

    max_board_bottom = int(height * (0.84 if is_landscape else 0.62))
    board_bottom = min(max_board_bottom, max(board_top + 260, measure_y + 48))
    board_box = (margin_x, board_top, board_right, board_bottom)

    canvas = fit_cover_rgba(Image.open(bg_path), width, height)
    canvas = Image.alpha_composite(canvas, Image.new("RGBA", (width, height), canvas_tint))

    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (board_box[0] + 10, board_box[1] + 14, board_box[2] + 10, board_box[3] + 14),
        radius=34,
        fill=shadow_col,
    )
    if glow_outline:
        ImageDraw.Draw(shadow).rounded_rectangle(
            (board_box[0] - 4, board_box[1] - 4, board_box[2] + 4, board_box[3] + 4),
            radius=38,
            outline=(56, 189, 248, 120),
            width=12,
        )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=16))
    canvas = Image.alpha_composite(canvas, shadow)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(board_box, radius=32, fill=board_fill, outline=board_outline, width=7)
    draw.rounded_rectangle((board_box[0] + 36, board_box[1] + 34, board_box[2] - 36, board_box[1] + 50), radius=8, fill=accent_bar)

    cur_y = board_top + (90 if not has_bullets else 80)
    for ln in title_lines:
        _draw_mixed_text(draw, (board_box[0] + 54, cur_y), ln, t_font, title_col)
        cur_y += title_lh

    if wrapped_bullets:
        cur_y += 22
        for b_lines in wrapped_bullets:
            draw.ellipse((board_box[0] + 58, cur_y + 14, board_box[0] + 78, cur_y + 34), fill=(14, 165, 233, 255))
            for bl in b_lines:
                _draw_mixed_text(draw, (board_box[0] + 98, cur_y), bl, b_font, bullet_col)
                cur_y += 50
            cur_y += 14

    # Pre-render each diagram node as a transparent patch for crisp ease-out 0.22s pop-in
    diag_patches: list[tuple[Image.Image, int, int, tuple[int, int, int, int] | None]] = []
    if has_diagram:
        nodes = [normalize_arrow_text(n) for n in diag_raw[:3] if str(n).strip()]
        n_count = len(nodes)
        area_l = board_box[0] + 46
        area_r = board_box[2] - 46
        gap = 50
        box_w = (area_r - area_l - gap * (n_count - 1)) // n_count
        box_y0 = min(box_y0, board_bottom - box_h - 48)
        n_font = _load_ui_font(36 if not has_bullets else 30)
        a_font = _load_arrow_font(36 if not has_bullets else 30)
        for i, lbl in enumerate(nodes):
            bx0 = area_l + i * (box_w + gap)
            patch = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
            pd = ImageDraw.Draw(patch)
            pd.rounded_rectangle((0, 0, box_w - 1, box_h - 1), radius=24, fill=node_palette[i % 3], outline=node_borders[i % 3], width=7)
            w_lines = _wrap_ascii_safe(lbl, n_font, box_w - 28, pd)[:3]
            lh = 48 if not has_bullets else 40
            ty = (box_h - lh * len(w_lines)) // 2
            for wln in w_lines:
                tw = _measure_mixed_text(wln, n_font, a_font)
                _draw_mixed_text(pd, ((box_w - tw) / 2, ty), wln, n_font, node_text_col)
                ty += lh
            arrow_info = (bx0 + box_w + 6, box_y0 + box_h // 2, bx0 + box_w + gap - 10, box_y0 + box_h // 2) if i < n_count - 1 else None
            diag_patches.append((patch, bx0, box_y0, arrow_info))

    chars = resolve_scene_characters(project, scene)
    if chars:
        actor = dict(chars[0])
        if actor.get("pose") in {"", "standing"}:
            actor["pose"] = "pointing_up"
    else:
        actor = {
            "id": "nguoi_que_giai_ma",
            "outfit_type": "hoodie",
            "outfit_color": "#F97316",
            "headgear": "glasses",
            "facial_hair": "none",
            "expression": "happy",
            "pose": "pointing_up",
            "position": "right",
            "facing": "left",
        }
    sprite = render_stickman_rgba(
        actor,
        target_height=int(height * (0.62 if is_landscape else 0.34)),
        supersample=4,
        mood_light="night_blue" if theme == "dark" else "daylight",
    )
    if is_landscape:
        feet_y = int(height * 0.88)
        top_y = feet_y - int(sprite.height * 0.94)
        canvas.alpha_composite(sprite, (int(width * 0.82) - sprite.width // 2, top_y))
    else:
        feet_y = min(int(height * 0.79), max(board_bottom + int(sprite.height * 0.85), int(height * 0.76)))
        top_y = feet_y - int(sprite.height * 0.94)
        canvas.alpha_composite(sprite, (int(width * 0.72) - sprite.width // 2, top_y))
    if isinstance(scene.get("survival_hud"), dict):
        from stickman_animator import draw_survival_hud

        canvas = draw_survival_hud(canvas, scene["survival_hud"], width=width, height=height)
    return canvas, {"diag_patches": diag_patches, "arrow_col": arrow_col, "board_box": board_box}


def _ease_out_back(u: float) -> float:
    t = max(0.0, min(1.0, u)) - 1.0
    s = 1.45
    return 1.0 + t * t * ((s + 1.0) * t + s)


def _stamp_diag_patches(
    base: Image.Image,
    diag_patches: list[tuple[Image.Image, int, int, tuple[int, int, int, int] | None]],
    progress_list: list[float],
    arrow_col: tuple[int, int, int, int] = (30, 41, 59, 255),
) -> Image.Image:
    frame = base.copy()
    fd = ImageDraw.Draw(frame)
    for (patch, bx0, by0, arrow_info), p in zip(diag_patches, progress_list):
        if p <= 0.01:
            continue
        sc = 0.72 + 0.28 * _ease_out_back(p) if p < 1.0 else 1.0
        if abs(sc - 1.0) < 0.005:
            frame.alpha_composite(patch, (bx0, by0))
        else:
            nw, nh = max(8, int(patch.width * sc)), max(8, int(patch.height * sc))
            rs = patch.resize((nw, nh), Image.Resampling.LANCZOS)
            cx = bx0 + patch.width // 2 - nw // 2
            cy = by0 + patch.height // 2 - nh // 2
            frame.alpha_composite(rs, (cx, cy))
        if arrow_info is not None and p >= 0.65:
            ax0, ay, ax1, _ = arrow_info
            fd.line((ax0, ay, ax1, ay), fill=arrow_col, width=7)
            fd.polygon([(ax1 + 6, ay), (ax1 - 10, ay - 12), (ax1 - 10, ay + 12)], fill=arrow_col)
    return frame


def render_whiteboard_side_image(
    bg_path: Path,
    out_path: Path,
    scene: dict[str, Any],
    project: dict[str, Any],
    *,
    width: int = 1080,
    height: int = 1920,
) -> Path:
    """Compose rounded shadowed auto-fit whiteboard with concise text, Unicode arrows & orange mascot."""
    from phase2_common import safe_replace_file
    from stickman_compositor import composite_scene, has_valid_whiteboard_content, resolve_scene_characters

    if not has_valid_whiteboard_content(scene):
        composite_scene(
            bg_path,
            out_path,
            resolve_scene_characters(project, scene),
            width=width,
            height=height,
            shot_type=scene.get("shot_type"),
            ground_level_ratio=scene.get("ground_level_ratio"),
            scene_mood_light=scene.get("scene_mood_light"),
        )
        return out_path

    base, meta = _prepare_whiteboard_side_base(bg_path, scene, project, width=width, height=height)
    patches = meta["diag_patches"]
    canvas = _stamp_diag_patches(base, patches, [1.0] * len(patches), arrow_col=meta.get("arrow_col", (30, 41, 59, 255))) if patches else base
    tmp = out_path.with_suffix(".wbside.tmp.png")
    canvas.convert("RGB").save(tmp, "PNG")
    safe_replace_file(tmp, out_path)
    return out_path


def render_animated_whiteboard_side_clip(
    ffmpeg_bin: str,
    bg_path: Path,
    out_mp4: Path,
    scene: dict[str, Any],
    project: dict[str, Any],
    frames: int,
    *,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
) -> Path:
    """Render 30fps whiteboard_side clip with sequential ease-out 0.22s pop-in for diagram boxes."""
    from stickman_compositor import has_valid_whiteboard_content

    if not has_valid_whiteboard_content(scene):
        from stickman_animator import render_animated_stickman_clip

        return render_animated_stickman_clip(
            ffmpeg_bin, bg_path, scene, project, out_mp4, frames,
            motion=str(scene.get("motion") or "zoom_in"),
            phase=str(scene.get("phase") or "tension"),
            width=width, height=height, fps=fps,
        )

    base, meta = _prepare_whiteboard_side_base(bg_path, scene, project, width=width, height=height)
    patches = meta["diag_patches"]
    arrow_col = meta.get("arrow_col", (30, 41, 59, 255))
    pop_dur_f = max(4, int(round(0.22 * fps)))
    n = max(1, len(patches))
    # Trigger each box evenly across the first 55% of the scene so viewers read all 3 cleanly
    starts = [int(round(frames * (0.06 + i * 0.22))) for i in range(n)]

    cmd = [
        ffmpeg_bin, "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
        "-frames:v", str(frames),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-an",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    last_key: tuple[float, ...] | None = None
    last_bytes = b""
    for fi in range(frames):
        plist = [
            round(max(0.0, min(1.0, (fi - st) / pop_dur_f)), 2) if fi >= st else 0.0
            for st in starts
        ]
        key = tuple(plist)
        if key != last_key:
            im = _stamp_diag_patches(base, patches, plist, arrow_col=arrow_col)
            last_bytes = im.convert("RGB").tobytes()
            last_key = key
        proc.stdin.write(last_bytes)
    proc.stdin.close()
    stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    if proc.wait() != 0:
        raise RuntimeError(f"whiteboard_side clip encode failed: {stderr[-400:]}")
    return out_mp4


def render_desk_scan_beam_clip(
    ffmpeg_bin: str,
    src_path: Path,
    out_mp4: Path,
    frames: int,
    *,
    key_xy_ratio: tuple[float, float] = (0.915, 0.548),
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
) -> Path:
    """Render smooth RIGHT → LEFT golden-white scan beam that lights up the golden key when crossing it."""
    from stickman_compositor import fit_cover_rgba

    base = fit_cover_rgba(Image.open(src_path), width, height).convert("RGBA")
    kx, ky = int(width * key_xy_ratio[0]), int(height * key_xy_ratio[1])

    # Pre-build translucent vertical light beam patch (220px wide)
    beam_w = 220
    beam = Image.new("RGBA", (beam_w, height), (0, 0, 0, 0))
    bd = ImageDraw.Draw(beam)
    for bx in range(beam_w):
        dist = abs(bx - beam_w / 2) / (beam_w / 2)
        alpha = int(round(135 * max(0.0, 1.0 - dist * dist)))
        bd.line((bx, int(height * 0.34), bx, int(height * 0.86)), fill=(254, 240, 138, alpha))
    beam = beam.filter(ImageFilter.GaussianBlur(radius=14))
    # Crisp thin bright center scan line
    ImageDraw.Draw(beam).line((beam_w // 2, int(height * 0.36), beam_w // 2, int(height * 0.84)), fill=(255, 255, 255, 210), width=5)

    # Pre-build golden key highlight ring + sparkles (activates as soon as beam crosses key!)
    glow = Image.new("RGBA", (280, 280), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r, a in ((115, 55), (82, 95), (56, 140)):
        gd.ellipse((140 - r, 140 - r, 140 + r, 140 + r), fill=(250, 204, 21, a))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=12))
    gd2 = ImageDraw.Draw(glow)
    gd2.ellipse((86, 86, 194, 194), outline=(254, 240, 138, 255), width=8)
    gd2.ellipse((79, 79, 201, 201), outline=(245, 158, 11, 255), width=4)
    for ang_deg, dist, sr in ((35, 74, 16), (145, 78, 13), (235, 72, 15), (320, 78, 12)):
        sx = 140 + int(math.cos(math.radians(ang_deg)) * dist)
        sy = 140 + int(math.sin(math.radians(ang_deg)) * dist)
        pts = [
            (sx + math.cos(math.radians(k * 45)) * (sr if k % 2 == 0 else sr * 0.32),
             sy + math.sin(math.radians(k * 45)) * (sr if k % 2 == 0 else sr * 0.32))
            for k in range(8)
        ]
        gd2.polygon(pts, fill=(254, 249, 195, 255), outline=(217, 119, 6, 255))

    scan_start = int(frames * 0.16)
    scan_end = int(frames * 0.68)

    cmd = [
        ffmpeg_bin, "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
        "-frames:v", str(frames),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-an",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    key_lit_at: int | None = None
    for fi in range(frames):
        frame = base.copy()
        if scan_start <= fi <= scan_end:
            u = (fi - scan_start) / max(1, scan_end - scan_start)
            # Smooth ease-in-out sweep strictly from RIGHT (width) -> LEFT (0)
            ease = u * u * (3.0 - 2.0 * u)
            beam_cx = int(round((width + beam_w * 0.5) * (1.0 - ease) - (beam_w * 0.5) * ease))
            frame.alpha_composite(beam, (beam_cx - beam_w // 2, 0))
            if key_lit_at is None and beam_cx <= kx + 20:
                key_lit_at = fi
        elif fi > scan_end and key_lit_at is None:
            key_lit_at = fi
        if key_lit_at is not None:
            pulse = 1.0 + 0.06 * math.sin((fi - key_lit_at) * 0.35)
            gw = int(glow.width * pulse)
            gl_cur = glow.resize((gw, gw), Image.Resampling.LANCZOS) if abs(pulse - 1.0) > 0.01 else glow
            frame.alpha_composite(gl_cur, (kx - gw // 2, ky - gw // 2))
        proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close()
    stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    if proc.wait() != 0:
        raise RuntimeError(f"desk_scan_beam encode failed: {stderr[-400:]}")
    return out_mp4
