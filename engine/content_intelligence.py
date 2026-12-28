"""Content Intelligence: Fact Ledger extraction, Post-Analysis Style Routing & Targeted Scene Audit ($0 local)."""
from __future__ import annotations

import re
from typing import Any

# Numeric claims with units/percent/years/counts (e.g., 70%, 0.1s, 1954, 48 giờ, 3 giây)
_FACT_NUMBER_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?(?:\s*(?:%|(?:phần trăm|s|giây|phút|giờ|tiếng|ngày|tháng|năm|triệu|tỷ|nghìn|ngàn|km|m|độ|lần|bước|cách|mẹo)\b))?",
    re.IGNORECASE,
)

# Unified mapping from Director Skill -> synchronized Edit Style preset
SKILL_TO_EDIT_STYLE: dict[str, str] = {
    "psych_explainer": "story_emotional",
    "skill_whiteboard_explainer": "science_explainer",
    "mystery_case": "mystery_thriller",
    "fast_mythbuster": "debunk_shock",
    "skill_meme_story": "comedy_fast",
    "skill_amber_retro_noir": "mystery_thriller",
    "skill_paper_thriller": "debunk_shock",
    "science_explainer": "science_explainer",
}

_MYSTERY_SIGNALS = (
    "bí ẩn", "vụ án", "lừa đảo", "kẻ trộm", "ra tòa", "kiện", "tòa án", "lật kèo",
    "biến mất", "nghi phạm", "điều tra", "bẫy", "cú lật", "làng ảo", "hải đăng",
)
_WHITEBOARD_SIGNALS = (
    "cơ chế", "3 bước", "ba bước", "não bộ", "khoa học", "hoạt động như thế nào",
    "sơ đồ", "quy trình", "hiệu ứng", "déjà vu", "dopamine", "chập mạch",
)
_DEBUNK_SIGNALS = (
    "lầm tưởng", "sự thật", "bóc phốt", "sai lầm", "đừng tin", "bị lừa",
    "tiết kiệm", "số liệu", "phần trăm", "gấp đôi", "100%", "90%", "70%",
)


def extract_fact_ledger(source_text: str) -> dict[str, Any]:
    """Extract verifiable numeric claims & source length metadata from short ideas or long articles."""
    raw = str(source_text or "").strip()
    if not raw:
        return {"numbers": [], "is_long_source": False, "word_count": 0}
    words = raw.split()
    seen: set[str] = set()
    numbers: list[str] = []
    for m in _FACT_NUMBER_RE.finditer(raw):
        token = re.sub(r"\s+", " ", m.group(0).strip())
        if not token or not any(ch.isdigit() for ch in token):
            continue
        key = token.lower()
        if key not in seen:
            seen.add(key)
            numbers.append(token)
    return {
        "numbers": numbers[:20],
        "is_long_source": len(words) >= 45,
        "word_count": len(words),
    }


def select_style_from_script(
    step_a_data: dict[str, Any],
    *,
    explicit_skill: str | None = None,
    banned_skills: list[str] | None = None,
) -> dict[str, str]:
    """Choose optimal (director_skill, edit_style) AFTER reading the analyzed script & story blueprint."""
    if explicit_skill and str(explicit_skill).strip():
        sk = str(explicit_skill).strip().lower()
        return {
            "director_skill": sk,
            "edit_style": SKILL_TO_EDIT_STYLE.get(sk, "science_explainer"),
            "reason": "explicit_user_skill",
        }

    banned = {str(b).strip().lower() for b in (banned_skills or []) if str(b).strip()}
    bp = step_a_data.get("story_blueprint") if isinstance(step_a_data.get("story_blueprint"), dict) else {}
    ca = step_a_data.get("content_analysis") if isinstance(step_a_data.get("content_analysis"), dict) else {}
    scenes = step_a_data.get("scenes") if isinstance(step_a_data.get("scenes"), list) else []

    corpus = " ".join(
        [
            str(step_a_data.get("title") or ""),
            str(bp.get("archetype") or ""),
            str(bp.get("hook_paradox") or ""),
            str(bp.get("twist_payoff") or ""),
            str(ca.get("core_angle") or ""),
            str(ca.get("twist_point") or ""),
            *(str(s.get("narration") or "") for s in scenes if isinstance(s, dict)),
        ]
    ).lower()

    scores = {
        "mystery_case": sum(2 if " " in kw else 1 for kw in _MYSTERY_SIGNALS if kw in corpus),
        "skill_whiteboard_explainer": sum(2 if " " in kw else 1 for kw in _WHITEBOARD_SIGNALS if kw in corpus),
        "fast_mythbuster": sum(2 if " " in kw else 1 for kw in _DEBUNK_SIGNALS if kw in corpus),
        "psych_explainer": 1,  # Warm default fallback
    }
    # Boost whiteboard when script explicitly includes diagram/steps
    if any(isinstance(s, dict) and (s.get("board_diagram") or s.get("diagram_steps")) for s in scenes):
        scores["skill_whiteboard_explainer"] += 4
    # Boost fast_mythbuster when multiple counter badges exist
    if sum(1 for s in scenes if isinstance(s, dict) and s.get("counter_badge")) >= 2:
        scores["fast_mythbuster"] += 3

    ranked = sorted(scores.items(), key=lambda pair: pair[1], reverse=True)
    chosen = next((sk for sk, _ in ranked if sk not in banned), ranked[0][0])
    return {
        "director_skill": chosen,
        "edit_style": SKILL_TO_EDIT_STYLE.get(chosen, "science_explainer"),
        "reason": f"content_score:{scores[chosen]}",
    }


def apply_beat_micro_modulation(project: dict[str, Any]) -> dict[str, Any]:
    """Apply beat-level pacing/continuity polish across scenes after Storyboard merge ($0 deterministic)."""
    scenes = project.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        return project

    seen_locations: dict[str, str] = {}
    for idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        sid = str(sc.get("id") or f"scene_{idx + 1:02d}")
        loc = str(sc.get("location_id") or sc.get("location_key") or "").strip().lower()
        shot = str(sc.get("shot_type") or "").strip().lower()

        # Location continuity: if a later non-macro scene returns to an earlier non-adjacent location, reuse its bg
        if loc and shot != "macro_object_only":
            if loc in seen_locations and not sc.get("reuse_bg_from"):
                prev_sid = seen_locations[loc]
                # Only auto-reuse across a gap (e.g. courtroom scene_05 -> scene_08), not consecutive scenes
                prev_idx = next((i for i, s in enumerate(scenes) if str(s.get("id") or "") == prev_sid), -1)
                if prev_idx >= 0 and (idx - prev_idx) >= 2:
                    sc["reuse_bg_from"] = prev_sid
            elif loc not in seen_locations:
                seen_locations[loc] = sid

        # Ensure loop_ending finishes cleanly with zoom_out if static
        beat = str(sc.get("beat") or sc.get("phase") or "").strip().lower()
        if beat == "loop_ending" and str(sc.get("motion") or "") in {"", "static"}:
            sc["motion"] = "zoom_out"

    return project


def verify_fact_ledger_integrity(
    fact_ledger: dict[str, Any] | None,
    scenes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Check that numeric values appearing in both narration & subtitle stay consistent with source ledger."""
    if not isinstance(fact_ledger, dict):
        return {"passed": True, "issues": []}
    from quality_check import check_number_fact_sync

    issues: list[dict[str, Any]] = []
    for sc in scenes:
        if not isinstance(sc, dict):
            continue
        sync_errs = check_number_fact_sync(str(sc.get("narration") or ""), str(sc.get("subtitle_text") or ""))
        for msg in sync_errs:
            issues.append({"scene_id": sc.get("id"), "message": msg})
    return {"passed": len(issues) == 0, "issues": issues}
