"""Vietnamese-only localization helpers for TuanMeoStudio.

Keeps backward compatibility with legacy project.json files (without a `localizations` block)
and isolated `.build_tmp/vi/` + `output_vi.mp4` artifact paths.
"""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from phase2_common import read_json_safe as _read_json_safe

SUPPORTED_LANGS: tuple[str, ...] = ("vi",)
DEFAULT_VOICE_RATE = "+12%"

VOICE_PRESETS: dict[str, list[dict[str, str]]] = {
    "vi": [
        {
            "id": "vieneu:Hải Đăng",
            "label": "Hải Đăng — VieNeu Offline $0 (Nam · Bắc · Tự nhiên, sáng — Mặc định)",
        },
        {
            "id": "vieneu:Adam bựa",
            "label": "Adam bựa — VieNeu Offline $0 (Nam · Bắc · Tự nhiên, hài)",
        },
        {
            "id": "vieneu:Thiện Minh",
            "label": "Thiện Minh — VieNeu Offline $0 (Nam · Bắc · Kể chuyện trầm)",
        },
        {
            "id": "vieneu:Thanh Bình",
            "label": "Thanh Bình — VieNeu Offline $0 (Nam · Bắc · Kể chuyện)",
        },
        {
            "id": "vieneu:Minh Đức",
            "label": "Minh Đức — VieNeu Offline $0 (Nam · Bắc · Tin tức)",
        },
        {
            "id": "vieneu:Thái Sơn",
            "label": "Thái Sơn — VieNeu Offline $0 (Nam · Nam · Kể chuyện)",
        },
        {
            "id": "vieneu:Trúc Ly",
            "label": "Trúc Ly — VieNeu Offline $0 (Nữ · Bắc · Tự nhiên)",
        },
        {
            "id": "vieneu:Mai Anh",
            "label": "Mai Anh — VieNeu Offline $0 (Nữ · Bắc · Tin tức)",
        },
        {
            "id": "vi-VN-NamMinhNeural",
            "label": "Nam Minh — Edge TTS (Nam · Dự phòng online)",
        },
        {
            "id": "vi-VN-HoaiMyNeural",
            "label": "Hoài My — Edge TTS (Nữ · Dự phòng online)",
        },
    ],
}

DEFAULT_VOICES: dict[str, str] = {
    "vi": "vieneu:Hải Đăng",
}


def _is_valid_vi_voice(voice: str) -> bool:
    low = (voice or "").strip().lower()
    return low.startswith("vi-") or low.startswith("vieneu:")

TTS_PHONETIC_MAP: dict[str, str] = {
    "Las Vegas": "Lát Vê-gát",
    "Jaguar": "Da-gua",
    "London": "Luân Đôn",
    "Walkie-Talkie": "Oóc-ki Tóc-ki",
    "Google": "Gu-gồ",
    "Facebook": "Phây-búc",
    "YouTube": "Du-túp",
    "iPhone": "Ai-phôn",
    "Hacker": "Hách-cơ",
    "Déjà vu": "Đê-gia vu",
    "Deja vu": "Đê-gia vu",
}


def load_tts_phonetic_map() -> dict[str, str]:
    """Return built-in phonetic map merged with optional config/tts_phonetics.json overrides."""
    merged = dict(TTS_PHONETIC_MAP)
    cfg = Path(__file__).resolve().parent.parent / "config" / "tts_phonetics.json"
    if cfg.is_file():
        try:
            extra = json.loads(cfg.read_text(encoding="utf-8-sig"))
            if isinstance(extra, dict):
                for k, v in extra.items():
                    ks, vs = str(k).strip(), str(v).strip()
                    if ks and vs:
                        merged[ks] = vs
        except (OSError, json.JSONDecodeError):
            pass
    return merged


def apply_tts_phonetics(text: str) -> str:
    """Replace foreign words with Vietnamese phonetic approximations for TTS ONLY (never mutates subtitles)."""
    out = str(text or "")
    if not out:
        return out
    import re as _re

    for term, phonetic in load_tts_phonetic_map().items():
        out = _re.sub(rf"\b{_re.escape(term)}\b", phonetic, out, flags=_re.IGNORECASE)
    return out


DEFAULT_TIMEZONES: dict[str, str] = {
    "vi": "Asia/Ho_Chi_Minh",
}


def validate_lang(lang: str | None) -> str | None:
    if lang is None or lang == "":
        return None
    if lang != "vi":
        raise ValueError(
            "Phiên bản thuần Việt chỉ hỗ trợ Tiếng Việt ('vi'). Nhánh tiếng Anh ('en') đã được gỡ bỏ."
        )
    return lang


def _scene_id(scene: dict[str, Any], index: int) -> str:
    sid = scene.get("id")
    return sid if isinstance(sid, str) and sid.strip() else f"scene_{index + 1:02d}"


def detect_primary_language(project: dict[str, Any]) -> str:  # noqa: ARG001
    return "vi"


def _empty_scene_text() -> dict[str, Any]:
    return {"narration": "", "subtitle_text": "", "highlight_words": {}}


def _default_outputs(lang: str = "vi") -> dict[str, str]:
    return {
        "audio": f".build_tmp/{lang}/voice_full.mp3",
        "subtitle_ass": f".build_tmp/{lang}/subtitles.ass",
        "subtitle_srt": f".build_tmp/{lang}/subtitles.srt",
        "video": f"output_{lang}.mp4",
    }


def _default_metadata(lang: str = "vi", title: str = "") -> dict[str, Any]:
    return {
        "title": title[:100],
        "title_options": [],
        "description": "",
        "tags": [],
        "default_language": lang,
        "publish_at": None,
        "timezone": DEFAULT_TIMEZONES[lang],
    }


def sync_scenes_text(project: dict[str, Any]) -> dict[str, Any]:
    """Reconcile scenes_text keys against current scenes[] IDs (drop removed, add new)."""
    locs = project.get("localizations")
    if not isinstance(locs, dict):
        return project
    scenes = project.get("scenes") if isinstance(project.get("scenes"), list) else []
    ordered_ids = [_scene_id(sc, i) for i, sc in enumerate(scenes) if isinstance(sc, dict)]

    for lang in SUPPORTED_LANGS:
        block = locs.get(lang)
        if not isinstance(block, dict):
            continue
        existing = block.get("scenes_text") if isinstance(block.get("scenes_text"), dict) else {}
        synced: dict[str, dict[str, Any]] = {}
        for sid in ordered_ids:
            entry = existing.get(sid)
            if isinstance(entry, dict):
                hl = entry.get("highlight_words")
                if not isinstance(hl, (dict, list)):
                    hl = {}
                item: dict[str, Any] = {
                    "narration": str(entry.get("narration") or ""),
                    "subtitle_text": str(entry.get("subtitle_text") or ""),
                    "highlight_words": deepcopy(hl),
                }
                if entry.get("voice_file"):
                    item["voice_file"] = str(entry["voice_file"])
                synced[sid] = item
            else:
                synced[sid] = _empty_scene_text()
        block["scenes_text"] = synced
    return project


def ensure_localizations(project: dict[str, Any], enable_bilingual: bool = False) -> dict[str, Any]:  # noqa: ARG001
    """Ensure `project['localizations']` exists with normalized Vietnamese (`vi`) block only."""
    meta = project.get("meta") if isinstance(project.get("meta"), dict) else {}
    scenes = project.get("scenes") if isinstance(project.get("scenes"), list) else []
    locs = project.setdefault("localizations", {})
    if not isinstance(locs, dict):
        locs = {}
        project["localizations"] = locs

    # Drop legacy EN branch on active writes (originals archived in backups/archived_en/)
    locs.pop("en", None)

    lang = "vi"
    existing = locs.get(lang)
    if not isinstance(existing, dict):
        existing = {}
        locs[lang] = existing

    existing["enabled"] = True

    cur_voice = str(existing.get("voice") or "").strip()
    if not _is_valid_vi_voice(cur_voice):
        root_voice = str(meta.get("voice") or "").strip()
        existing["voice"] = root_voice if _is_valid_vi_voice(root_voice) else DEFAULT_VOICES["vi"]

    if not existing.get("voiceRate"):
        root_rate = str(meta.get("voiceRate") or "").strip()
        existing["voiceRate"] = root_rate or DEFAULT_VOICE_RATE

    scenes_text = existing.get("scenes_text")
    if not isinstance(scenes_text, dict):
        scenes_text = {}
        existing["scenes_text"] = scenes_text

    for idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        sid = _scene_id(sc, idx)
        if sid not in scenes_text or not isinstance(scenes_text[sid], dict):
            hl = sc.get("highlight_words")
            scenes_text[sid] = {
                "narration": str(sc.get("narration") or ""),
                "subtitle_text": str(sc.get("subtitle_text", sc.get("narration") if project.get("pipeline", {}).get("local_2d") else "") or ""),
                "highlight_words": deepcopy(hl) if isinstance(hl, (dict, list)) else {},
            }
            if sc.get("voice_file"):
                scenes_text[sid]["voice_file"] = str(sc["voice_file"])

    defaults = _default_metadata(lang, str(meta.get("title") or ""))
    meta_block = existing.get("metadata")
    if not isinstance(meta_block, dict):
        existing["metadata"] = defaults
    else:
        for k, v in defaults.items():
            meta_block.setdefault(k, v)
        meta_block["default_language"] = "vi"
        meta_block["timezone"] = DEFAULT_TIMEZONES["vi"]
        if not meta_block.get("title") and meta.get("title"):
            meta_block["title"] = str(meta["title"])[:100]

    out_block = existing.get("outputs")
    if not isinstance(out_block, dict):
        existing["outputs"] = _default_outputs(lang)
    else:
        for k, v in _default_outputs(lang).items():
            out_block.setdefault(k, v)

    sync_scenes_text(project)
    return project


def sync_primary_to_root(project: dict[str, Any]) -> dict[str, Any]:
    """Keep top-level meta and scenes[].narration aligned with Vietnamese block for legacy tools."""
    locs = project.get("localizations")
    if not isinstance(locs, dict):
        return project
    block = locs.get("vi")
    if not isinstance(block, dict):
        return project

    meta = project.setdefault("meta", {})
    if isinstance(meta, dict):
        meta["language"] = "vi"
        if block.get("voice"):
            meta["voice"] = block["voice"]
        if block.get("voiceRate"):
            meta["voiceRate"] = block["voiceRate"]
        loc_title = (block.get("metadata") or {}).get("title")
        if loc_title:
            meta["title"] = str(loc_title)[:100]

    scenes_text = block.get("scenes_text") if isinstance(block.get("scenes_text"), dict) else {}
    for idx, sc in enumerate(project.get("scenes", [])):
        if not isinstance(sc, dict):
            continue
        sid = _scene_id(sc, idx)
        entry = scenes_text.get(sid)
        if isinstance(entry, dict):
            if "narration" in entry:
                sc["narration"] = str(entry.get("narration") or "")
            if "subtitle_text" in entry:
                sc["subtitle_text"] = str(entry["subtitle_text"] or "")
            if "highlight_words" in entry:
                sc["highlight_words"] = deepcopy(entry["highlight_words"])
    return project


def enabled_languages(project: dict[str, Any]) -> list[str]:  # noqa: ARG001
    return ["vi"]


def resolve_localized_project(project: dict[str, Any], lang: str | None = None) -> dict[str, Any]:
    """Return a non-mutated project view configured for Vietnamese (or unchanged when `lang` is None)."""
    clean_lang = validate_lang(lang)
    if clean_lang is None:
        return project

    locs = project.get("localizations") if isinstance(project.get("localizations"), dict) else {}
    block = locs.get("vi") if isinstance(locs.get("vi"), dict) else {}
    scenes_text = block.get("scenes_text") if isinstance(block.get("scenes_text"), dict) else {}
    loc_meta = block.get("metadata") if isinstance(block.get("metadata"), dict) else {}
    root_meta = project.get("meta") if isinstance(project.get("meta"), dict) else {}

    voice = str(block.get("voice") or "").strip()
    if not _is_valid_vi_voice(voice):
        root_voice = str(root_meta.get("voice") or "").strip()
        voice = root_voice if _is_valid_vi_voice(root_voice) else DEFAULT_VOICES["vi"]

    voice_rate = str(block.get("voiceRate") or "").strip() or str(root_meta.get("voiceRate") or DEFAULT_VOICE_RATE)
    title = str(loc_meta.get("title") or "").strip() or str(root_meta.get("title") or "")

    merged_meta = {
        **root_meta,
        "language": "vi",
        "voice": voice,
        "voiceRate": voice_rate,
        "title": title,
    }

    merged_scenes: list[dict[str, Any]] = []
    for idx, sc in enumerate(project.get("scenes", [])):
        sid = _scene_id(sc, idx)
        entry = scenes_text.get(sid) if isinstance(scenes_text.get(sid), dict) else None
        copied = deepcopy(sc)

        if entry is not None:
            narration = str(entry.get("narration") or "") or str(sc.get("narration") or "")
            copied["narration"] = narration
            copied["subtitle_text"] = str(entry.get("subtitle_text") or "")
            hl = entry.get("highlight_words")
            if isinstance(hl, (dict, list)):
                copied["highlight_words"] = deepcopy(hl)
            if entry.get("voice_file"):
                copied["voice_file"] = str(entry["voice_file"])
        else:
            copied.setdefault("subtitle_text", "")

        merged_scenes.append(copied)

    return {
        **project,
        "meta": merged_meta,
        "scenes": merged_scenes,
    }


def render_inputs(project: dict[str, Any], project_dir: Path) -> str:
    from phase2_common import digest

    resolved = resolve_localized_project(project, "vi")
    meta = resolved["meta"]
    # shortcut: file metadata for source media, use content hashes if external tools preserve timestamps.
    media = []
    folder = project_dir / "scenes"
    if folder.is_dir():
        for path in sorted(folder.iterdir()):
            if path.suffix.lower() in {".png", ".jpg", ".webp", ".jpeg", ".mp4", ".webm", ".mov"}:
                stat = path.stat()
                media.append((path.name, stat.st_size, stat.st_mtime_ns))
    # The first export initializes empty highlight dictionaries in the Vietnamese block.
    scenes = [{k: v for k, v in scene.items() if k != "highlight_words" or v} for scene in resolved["scenes"]]
    return digest([scenes, meta["voice"], meta["voiceRate"], resolved.get("audio"), media])


def output_paths(project_dir: Path, lang: str | None = None) -> dict[str, Path]:
    """Return isolated artifact paths for `vi`, or legacy root `.build_tmp/` paths when `lang` is None."""
    base = Path(project_dir)
    clean_lang = validate_lang(lang)
    if clean_lang is None:
        work_dir = base / ".build_tmp"
        video = base / "output.mp4"
    else:
        work_dir = base / ".build_tmp" / clean_lang
        video = base / f"output_{clean_lang}.mp4"
    return {
        "work_dir": work_dir,
        "video": video,
        "qa_report": work_dir / "qa_report.json",
        "timeline": work_dir / "resolved_timeline.json",
        "seo": work_dir / "seo.json",
        "ass": work_dir / "subtitles.ass",
        "srt": work_dir / "subtitles.srt",
        "voice_full": work_dir / "voice_full.mp3",
        "thumbnail": work_dir / "thumbnail.jpg",
    }


def _detect_output_staleness(
    project_dir: Path,
    project_data: dict[str, Any],
    video_path: Path,
    work_dir: Path,
) -> tuple[bool, int, float]:
    """Return (needs_rerender, unspliced_clips_count, video_mtime) for an existing rendered MP4."""
    if not video_path.is_file():
        return False, 0, 0.0
    video_mtime = round(video_path.stat().st_mtime, 3)
    if project_data.get("engine") == "threads_gameplay":
        from threads_renderer import thread_inputs

        qa = _read_json_safe(work_dir / "qa_report.json")
        stale = (qa.get("thread_inputs") != thread_inputs(project_data)
                 or not (work_dir / "resolved_timeline.json").is_file()
                 or (work_dir / "output.pending.mp4").is_file())
        return stale, 0, video_mtime
    scenes_dir = Path(project_dir) / "scenes"
    scenes = project_data.get("scenes") if isinstance(project_data.get("scenes"), list) else []

    disk_clips: dict[str, float] = {}
    images_modified = False
    locs = project_data.get("localizations") if isinstance(project_data.get("localizations"), dict) else {}
    vi_out = ((locs.get("vi") or {}).get("outputs") or {}) if isinstance(locs.get("vi"), dict) else {}
    rendered_at = float(vi_out.get("rendered_at") or video_mtime)
    baseline_ts = max(video_mtime, rendered_at)

    for idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        sid = _scene_id(sc, idx)
        if sc.get("shots") and sc.get("visual", {}).get("source") == "image":
            continue
        for ext in (".mp4", ".mov", ".webm"):
            cp = scenes_dir / f"{sid}{ext}"
            if cp.is_file():
                disk_clips[cp.name] = cp.stat().st_mtime
                break
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            ip = scenes_dir / f"{sid}{ext}"
            if ip.is_file():
                if ip.stat().st_mtime > baseline_ts + 1.5:
                    images_modified = True
                break

    pending_mp4 = work_dir / "output.pending.mp4"
    has_newer_pending = pending_mp4.is_file() and pending_mp4.stat().st_mtime > video_mtime
    spliced_raw = vi_out.get("spliced_clips")

    if isinstance(spliced_raw, list):
        spliced_set = {str(x) for x in spliced_raw}
        unspliced = [
            name for name, mt in disk_clips.items() if name not in spliced_set or mt > rendered_at + 0.5
        ]
        deleted_since_render = bool(spliced_set - set(disk_clips.keys()))
    else:
        if has_newer_pending:
            unspliced = list(disk_clips.keys())
        else:
            unspliced = [name for name, mt in disk_clips.items() if mt > video_mtime + 0.5]
        deleted_since_render = False

    unspliced_count = len(unspliced)
    saved_inputs = vi_out.get("render_inputs")
    changed = bool(saved_inputs and saved_inputs != render_inputs(project_data, project_dir))
    needs_rerender = bool(changed or unspliced_count > 0 or deleted_since_render or has_newer_pending or images_modified)
    return needs_rerender, unspliced_count, video_mtime


def summarize_project_localizations(
    project_dir: Path,
    project_data: dict[str, Any],
    slug: str,
) -> dict[str, Any]:
    """Compute Vietnamese lang_status, overall_qa_status, ready_outputs_count, and has_vi_output."""
    locs = project_data.get("localizations") if isinstance(project_data.get("localizations"), dict) else None
    has_locs = bool(locs)
    pmap = output_paths(project_dir, "vi")
    video_path = pmap["video"]
    vi_ready = video_path.is_file()
    qa = _read_json_safe(pmap["qa_report"])
    tl = _read_json_safe(pmap["timeline"])
    fps = float(tl.get("fps") or 30)
    total_frames = float(tl.get("total_frames") or 0)
    duration_s = round(total_frames / fps, 2) if total_frames > 0 and fps > 0 else None
    vi_qa_status = str(qa.get("status") or ("pending" if not qa else "unknown"))
    needs_rerender, unspliced_clips_count, video_mtime = _detect_output_staleness(
        project_dir, project_data, video_path, pmap["work_dir"]
    )

    lang_status: dict[str, dict[str, Any]] = {
        "vi": {
            "enabled": True if (not has_locs or bool((locs.get("vi") or {}).get("enabled", True))) else False,
            "video_ready": vi_ready,
            "qa_status": vi_qa_status,
            "duration_s": duration_s,
            "file_size": video_path.stat().st_size if vi_ready else 0,
            "mtime": video_mtime,
            "needs_rerender": needs_rerender,
            "unspliced_clips_count": unspliced_clips_count,
            "has_srt": pmap["srt"].is_file(),
            "has_ass": pmap["ass"].is_file(),
            "video_path": video_path.name if vi_ready else None,
            "output_url": f"/api/projects/{slug}/media/{video_path.name}" if vi_ready else None,
        }
    }

    legacy_mp4 = project_dir / "output.mp4"
    legacy_qa = _read_json_safe(project_dir / ".build_tmp" / "qa_report.json")
    current_qa = qa if vi_ready else legacy_qa
    az = current_qa.get("az_review") or {}
    ai = az.get("ai") or {}
    blocked = bool(project_data.get("pipeline", {}).get("locked_2d") and not az.get("passed"))
    lang_status["vi"]["review"] = {
        "blocked": blocked,
        "score": ai.get("score"),
        "issues": sum(bool(s.get("critical") or s.get("score", 0) < 9)
                      for s in ai.get("scenes", [])),
        "approved": bool(project_data.get("review_status") == "approved"
                         and project_data.get("approved_video_sha256")
                         and project_data["approved_video_sha256"] == current_qa.get("video_sha256")
                         and not needs_rerender and not blocked),
    }
    legacy_qa_status = str(legacy_qa.get("status") or ("pending" if not legacy_qa else "unknown"))

    if has_locs or vi_ready:
        ready_outputs_count = 1 if vi_ready else 0
        overall_qa_status = vi_qa_status if (vi_ready or vi_qa_status in {"passed", "warning", "failed"}) else "pending"
    else:
        ready_outputs_count = 1 if legacy_mp4.is_file() else 0
        overall_qa_status = legacy_qa_status

    return {
        "lang_status": lang_status,
        "overall_qa_status": overall_qa_status,
        "ready_outputs_count": ready_outputs_count,
        "has_vi_output": vi_ready,
        "needs_rerender": needs_rerender,
        "unspliced_clips_count": unspliced_clips_count,
    }
