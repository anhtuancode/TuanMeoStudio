"""Curated CC0-1.0 SFX catalog lookup and fuzzy semantic cue resolver ($0 local)."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_AUDIO_DIR = ROOT_DIR / "assets" / "audio"
CATALOG_PATH = ASSETS_AUDIO_DIR / "sfx_catalog.json"


@lru_cache(maxsize=1)
def load_sfx_catalog() -> dict[str, dict[str, Any]]:
    """Return mapping of cue_id -> metadata dict from assets/audio/sfx_catalog.json."""
    if not CATALOG_PATH.is_file():
        return {}
    try:
        data = json.loads(CATALOG_PATH.read_text(encoding="utf-8-sig"))
        cues = data.get("cues")
        return cues if isinstance(cues, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def clear_sfx_catalog_cache() -> None:
    load_sfx_catalog.cache_clear()


def list_sfx_cues() -> list[dict[str, str]]:
    """Return UI-friendly list of selectable SFX cues including 'none'."""
    items: list[dict[str, str]] = [
        {"id": "none", "label_vi": "Không dùng hiệu ứng âm thanh", "file": ""}
    ]
    for cue_id, info in load_sfx_catalog().items():
        rel = str(info.get("file") or "").strip()
        if rel and (ASSETS_AUDIO_DIR / rel).is_file():
            items.append(
                {
                    "id": cue_id,
                    "label_vi": str(info.get("label_vi") or cue_id),
                    "file": rel,
                }
            )
    return items


def resolve_sfx_cue(raw_sfx: str | None) -> Path | None:
    """Resolve an exact cue_id or freeform English/Vietnamese SFX description to a local CC0 file."""
    if not raw_sfx:
        return None
    cleaned = str(raw_sfx).strip().lower()
    if not cleaned or cleaned in {"none", "silent", "silence", "off", "null"}:
        return None

    catalog = load_sfx_catalog()
    # 1. Exact cue_id match (with light semantic aliases)
    alias_map = {
        "counter_tick": "pencil_tick",
        "cash_tick": "coin_money",
        "soft_whoosh": "whoosh_soft",
        "paper_rustle": "paper_flip",
        "low_boom": "boom_deep",
        "bass_thud": "boom_deep",
        "soft_pop": "soft_pop",
        "gavel_hit": "gavel_hit",
        "heavy_stomp": "boom_deep",
    }
    norm_key = cleaned.replace(" ", "_").replace("-", "_")
    exact = catalog.get(cleaned) or catalog.get(norm_key) or catalog.get(alias_map.get(norm_key, ""))
    if isinstance(exact, dict):
        p = ASSETS_AUDIO_DIR / str(exact.get("file") or "")
        if p.is_file():
            return p

    # 2. Keyword scoring (longest matching keyword wins)
    best_path: Path | None = None
    best_score = 0
    for cue_id, info in catalog.items():
        p = ASSETS_AUDIO_DIR / str(info.get("file") or "")
        if not p.is_file():
            continue
        score = 0
        if cue_id in cleaned:
            score += 10 + len(cue_id)
        for kw in info.get("keywords") or []:
            kw_l = str(kw).strip().lower()
            if not kw_l:
                continue
            matched = (
                bool(re.search(rf"\b{re.escape(kw_l)}\b", cleaned))
                if len(kw_l) <= 3
                else kw_l in cleaned
            )
            if matched:
                score += 4 + len(kw_l)
        if score > best_score:
            best_score = score
            best_path = p
    return best_path


PROP_SFX_MAP: dict[str, str] = {
    "bulb": "ding_idea",
    "phone": "phone_ping",
    "invoice": "paper_flip",
    "blueprint": "paper_flip",
    "book": "paper_flip",
    "stamp": "door_knock",
    "frying_pan": "sizzle_fry",
    "remote": "ui_click",
    "magnifier": "sparkle",
    "car_key": "coin_money",
}

SCIENCE_EXPLAINER_SKILLS: frozenset[str] = frozenset({
    "psych_explainer",
    "skill_whiteboard_explainer",
    "fast_mythbuster",
    "science_explainer",
})

MODERN_STORYTELLING_SKILLS: frozenset[str] = frozenset({
    *SCIENCE_EXPLAINER_SKILLS,
    "skill_meme_story",
    "skill_amber_retro_noir",
    "skill_paper_thriller",
    "mystery_case",
})

_CANONICAL_SFX_ALIASES: dict[str, str] = {
    "soft_whoosh": "whoosh_soft",
    "paper_rustle": "paper_flip",
    "calc_beep": "ui_click",
    "low_boom": "boom_deep",
    "bass_thud": "boom_deep",
    "heavy_stomp": "boom_deep",
}

BLACKLISTED_HARSH_SFX_REMAP: dict[str, str] = {
    "success_chime": "ui_chime",      # kenney-jingles-nes00 (8-bit chiptune)
    "suspense_riser": "whoosh_soft",  # kenney-jingles-nes01 (8-bit chiptune)
    "alarm_alert": "boom_deep",       # shrill bicycle horn
    "comic_cut": "soft_pop",          # shrill squeak toy
    "ui_glitch": "soft_pop",          # harsh static buzz
    "fail_buzz": "boom_deep",         # harsh error buzz
    "phone_ping": "ui_chime",         # retro 3-tone beep
}
_SCIENCE_SFX_REMAP = BLACKLISTED_HARSH_SFX_REMAP


def normalize_sfx_for_skill(sfx_name: str, skill_id: str | None = None) -> str:
    """Resolve clean SFX aliases and unconditionally strip 8-bit/harsh cues (including path/ext variants)."""
    from pathlib import PurePosixPath
    raw = str(sfx_name or "").strip()
    if not raw:
        return raw
    base = PurePosixPath(raw.replace("\\", "/")).stem
    norm = base.lower().replace("-", "_").replace(" ", "_")
    canonical = _CANONICAL_SFX_ALIASES.get(norm, norm if norm in BLACKLISTED_HARSH_SFX_REMAP else raw)
    # Always eliminate 8-bit chiptune & harsh buzzer cues across the pipeline
    remapped = BLACKLISTED_HARSH_SFX_REMAP.get(norm)
    if remapped is not None:
        return remapped
    if skill_id and str(skill_id).strip().lower() in MODERN_STORYTELLING_SKILLS:
        return BLACKLISTED_HARSH_SFX_REMAP.get(canonical.lower().replace("-", "_").replace(" ", "_"), canonical)
    return canonical


def infer_auto_foley_sfx(scene: dict[str, Any] | None) -> str | None:
    """Infer a subtle CC0 foley cue from scene props or numeric counter_badge ($0 local)."""
    if not isinstance(scene, dict):
        return None
    overlay = scene.get("stickman_overlay")
    if isinstance(overlay, list):
        for item in overlay:
            if not isinstance(item, dict):
                continue
            raw_prop = str(item.get("prop") or "").strip().lower().replace("-", "_").replace(" ", "_")
            if not raw_prop or raw_prop == "none":
                continue
            cue = PROP_SFX_MAP.get(raw_prop)
            if cue:
                return cue
    badge = scene.get("counter_badge")
    if isinstance(badge, dict):
        try:
            end_val = int(badge.get("end_value") or 0)
        except (TypeError, ValueError):
            end_val = 0
        if end_val > 0:
            return "pencil_tick"
    return None


def foley_anchor(cue: str, words: list[dict]) -> float | None:
    """Prefer the spoken action over a generic emphasis or scene entry."""
    from edit_styles import speech_anchors

    phrases = {
        "phone_ping": ("điện thoại rung", "rung", "đổ chuông", "tin nhắn", "thông báo"),
        "paper_flip": ("lật", "mở sách", "mở hóa đơn", "giở", "xé giấy"),
        "door_knock": ("đóng dấu", "dập", "gõ"),
        "ding_idea": ("bật đèn", "sáng lên", "nảy ra"),
        "ui_click": ("nhấn", "bấm", "ấn nút"),
        "sizzle_fry": ("chiên", "xào", "rán"),
        "coin_money": ("chìa khóa", "mở khóa"),
        "sparkle": ("soi", "phát hiện"),
        "pencil_tick": ("đếm", "tăng", "giảm"),
    }
    return next(iter(speech_anchors(words, phrases.get(cue, ()))), None)
