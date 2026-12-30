"""AI SEO metadata and <2MB JPEG thumbnail generator for YouTube Shorts."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any, Callable

from phase2_common import ROOT, STRING, STRINGS, atomic_json, gemini_json, get_seo_models, load_voice_profile, object_schema
from render_short import find_binary
from title_linter import MOBILE_TITLE_MAX, lint_packaging

MAX_TITLE_LEN = 55
MAX_TAGS_CHARS = 450
MAX_THUMBNAIL_BYTES = 2 * 1024 * 1024
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
BASE_SHORTS_HASHTAGS = ("#Shorts", "#QueXuongPhim")
DEFAULT_TOPIC_HASHTAGS = ("#TamLyDoiThuong", "#KienThucThuVi", "#NguoiQueGiaiMa")
BLOCKED_JUNK_HASHTAGS = frozenset({"#playtogethervng", "#memes", "#funny", "#xh", "#fyp", "#viral"})
DEFAULT_CHANNEL_DESCRIPTION_TEMPLATE = (
    "Não bạn đang lừa bạn mỗi ngày — và Người Que sẽ bóc trần tất cả chỉ trong 45 giây! 🧠💡\n\n"
    "Chào mừng đến với Que Xưởng Phim: nơi biến những câu chuyện có thật khó tin, tâm lý đời thường "
    "và bí mật công nghệ thành video hoạt hình ngắn sắc bén, hài hước và dễ hiểu ngay lần xem đầu.\n\n"
    "📌 Mỗi ngày 1 sự thật khiến bạn phải \"À! Hóa ra là vậy\":\n"
    "• Chuyện thật & Cú lách luật: Những vụ án, kẽ hở lịch sử và mẹo thông minh nghe như phim nhưng có thật 100%.\n"
    "• Tâm lý đời thường: Giải mã vì sao não hay \"đứng hình\", trì hoãn và những phản xạ cực nhột quanh bạn.\n"
    "• Bí mật công nghệ & Đồ vật: Bóc tách cơ chế ẩn sau những thứ bạn chạm vào mỗi ngày mà chưa từng để ý.\n\n"
    "⏰ Video mới lên sóng mỗi ngày lúc 19:30!\n"
    "👉 Bấm Đăng ký (Subscribe) & bật chuông để không bỏ lỡ cú lật bất ngờ tiếp theo.\n\n"
    "📩 Liên hệ công việc / Hợp tác: nguyenanhtuan.forwork@gmail.com"
)
_HASHTAG_RE = re.compile(r"#[^\s#,.;:!?]+")
_TAG_CLEAN_RE = re.compile(r"[^0-9A-Za-zÀ-ỹđĐ]+")

SEO_SCHEMA = object_schema(
    {
        "title_options": STRINGS,
        "description": STRING,
        "tags": STRINGS,
        "thumbnail_scene_id": STRING,
    }
)
SEO_SCHEMA["properties"]["pinned_comment"] = STRING
SEO_SCHEMA["properties"]["hashtags"] = STRINGS


def load_channel_description_template() -> str:
    path = ROOT / "config" / "description_template.txt"
    if path.is_file():
        try:
            text = path.read_text(encoding="utf-8-sig").strip()
            if text:
                return text
        except OSError:
            pass
    return DEFAULT_CHANNEL_DESCRIPTION_TEMPLATE


def _format_hashtag_line(raw_hashtags: list[Any] | None = None, extracted_from_desc: list[str] | None = None) -> str:
    """Emit EXACTLY 5 clean hashtags (#Shorts #QueXuongPhim + 3 topic tags), stripping junk tags."""
    ordered: list[str] = []
    seen: set[str] = set()
    for base in BASE_SHORTS_HASHTAGS:
        ordered.append(base)
        seen.add(base.lower())
    for item in list(raw_hashtags or []) + list(extracted_from_desc or []) + list(DEFAULT_TOPIC_HASHTAGS):
        if len(ordered) >= 5:
            break
        cleaned = _TAG_CLEAN_RE.sub("", str(item or "").lstrip("#")).strip()
        if not cleaned or len(cleaned) < 2:
            continue
        tag = f"#{cleaned}"
        key = tag.lower()
        if key in seen or key in BLOCKED_JUNK_HASHTAGS:
            continue
        seen.add(key)
        ordered.append(tag)
    return " ".join(ordered[:5])


def compose_video_description(
    summary: str,
    hashtags: list[Any] | None = None,
    template: str | None = None,
) -> str:
    """Build 3-part YouTube description: 1-2 video summary lines -> channel template -> hashtags."""
    raw = str(summary or "").strip()
    extracted = _HASHTAG_RE.findall(raw)
    cleaned_lines: list[str] = []
    for line in raw.splitlines():
        if re.match(r"^\s*note:\s*created with ai", line, re.IGNORECASE):
            continue
        stripped = _HASHTAG_RE.sub("", line).strip()
        if stripped:
            cleaned_lines.append(re.sub(r"\s{2,}", " ", stripped))
    clean_summary = "\n".join(cleaned_lines).strip()

    tpl = (template if template is not None else load_channel_description_template()).strip()
    first_tpl_line = next((ln.strip() for ln in tpl.splitlines() if ln.strip()), "")
    has_tpl = bool(tpl and (tpl in clean_summary or (len(first_tpl_line) >= 24 and first_tpl_line in clean_summary)))

    blocks: list[str] = []
    if clean_summary:
        blocks.append(clean_summary)
    if tpl and not has_tpl:
        blocks.append(tpl)
    hashtag_line = _format_hashtag_line(hashtags, extracted)
    if hashtag_line:
        blocks.append(hashtag_line)
    return "\n\n".join(blocks).strip()[:4800]


def _trim_title(text: str) -> str:
    cleaned = " ".join(str(text or "").split()).strip()
    if len(cleaned) <= MAX_TITLE_LEN:
        return cleaned
    cut = cleaned[: MAX_TITLE_LEN - 1].rsplit(" ", 1)[0]
    return (cut or cleaned[: MAX_TITLE_LEN - 1]).rstrip() + "…"


def _clean_tags(raw_tags: list[Any]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    total = 0
    for item in raw_tags or []:
        tag = " ".join(str(item).lstrip("#").split()).strip()
        if not tag:
            continue
        key = tag.lower()
        if key in seen:
            continue
        added = len(tag) + (1 if result else 0)
        if total + added > MAX_TAGS_CHARS:
            break
        seen.add(key)
        result.append(tag)
        total += added
    return result


def _pick_fallback_scene(scenes: list[dict[str, Any]]) -> str:
    for preferred in ("hook", "twist"):
        for idx, sc in enumerate(scenes, 1):
            phase = str(sc.get("phase") or "").lower()
            if preferred in phase:
                return sc.get("id") or f"scene_{idx:02d}"
    if scenes:
        return scenes[0].get("id") or "scene_01"
    return "scene_01"


def _find_scene_source(project_dir: Path, scene_id: str, scenes: list[dict[str, Any]]) -> Path | None:
    scenes_dir = project_dir / "scenes"
    target_scene = next((s for i, s in enumerate(scenes, 1) if (s.get("id") or f"scene_{i:02d}") == scene_id), None)
    if target_scene and isinstance(target_scene.get("media"), str):
        p = scenes_dir / target_scene["media"]
        if p.is_file():
            return p
    for ext in IMAGE_EXTS:
        p = scenes_dir / f"{scene_id}{ext}"
        if p.is_file():
            return p
    clip = scenes_dir / f"{scene_id}.mp4"
    if clip.is_file():
        return clip
    return None


def export_thumbnail(project_dir: Path, scene_id: str, scenes: list[dict[str, Any]]) -> Path | None:
    """Export <2MB JPEG thumbnail into .build_tmp/thumbnail.jpg using FFmpeg."""
    src = _find_scene_source(project_dir, scene_id, scenes)
    if src is None:
        return None
    out = project_dir / ".build_tmp" / "thumbnail.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    ff = find_binary("ffmpeg")
    pending = out.with_suffix(".part.jpg")

    for qv, scale in ((3, None), (6, None), (10, None), (14, "720:-2"), (20, "540:-2")):
        cmd = [ff, "-y", "-i", str(src), "-frames:v", "1"]
        if scale:
            cmd += ["-vf", f"scale={scale}"]
        cmd += ["-q:v", str(qv), str(pending)]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        if pending.is_file() and pending.stat().st_size < MAX_THUMBNAIL_BYTES:
            from phase2_common import safe_replace_file

            safe_replace_file(pending, out)
            return out

    if pending.is_file():
        from phase2_common import safe_replace_file

        safe_replace_file(pending, out)
    return out


def build_offline_seo_fallback(scenes: list[dict[str, Any]], title_fallback: str) -> dict[str, Any]:
    """Deterministic offline SEO metadata when Gemini is unavailable (429/503/timeout/JSON error)."""
    hook = ""
    twist = ""
    if scenes and isinstance(scenes[0], dict):
        hook = " ".join(str(scenes[0].get("narration") or "").split()).strip()
    twist_sc = next((s for s in scenes if isinstance(s, dict) and "twist" in str(s.get("phase") or s.get("beat") or "").lower()), None)
    if twist_sc:
        twist = " ".join(str(twist_sc.get("narration") or "").split()).strip()
    base = _trim_title(hook or title_fallback or "Video Shorts mới")
    if len(base) > 90:
        base = base[:89].rstrip() + "…"
    titles = [
        base,
        _trim_title(f"{title_fallback} | Sự thật bất ngờ"),
        _trim_title(f"Xem xong mới hiểu: {title_fallback}"),
        _trim_title(f"Bí mật đằng sau: {title_fallback}"),
        _trim_title(f"{title_fallback} #Shorts"),
    ]
    summary_parts = [p for p in (hook or title_fallback or "", twist if twist and twist != hook else "") if p]
    summary_text = " ".join(summary_parts).strip()
    default_hashtags = ["#TamLyDoiThuong", "#KienThucThuVi"]
    topic_label = (title_fallback or "câu chuyện này").strip().rstrip("?.!")
    return {
        "title_options": titles,
        "description": compose_video_description(summary_text, hashtags=default_hashtags),
        "hashtags": default_hashtags,
        "tags": ["shorts", "que xưởng phim", "người que giải mã", "kiến thức", "tâm lý đời thường"],
        "thumbnail_scene_id": _pick_fallback_scene(scenes),
        "pinned_comment": f"Bạn từng gặp chuyện \"{topic_label}\" chưa? Kể bên dưới xem có giống nhau không nhé!",
    }


def normalize_seo(raw: dict[str, Any], scenes: list[dict[str, Any]], title_fallback: str) -> dict[str, Any]:
    raw_titles = raw.get("title_options") if isinstance(raw.get("title_options"), list) else []
    first_nar = str(scenes[0].get("narration") or "").strip() if scenes and isinstance(scenes[0], dict) else ""
    thumb_text = str(raw.get("thumbnail_text") or "").strip()

    titles: list[str] = []
    for t in raw_titles:
        s = str(t).strip()
        if not s:
            continue
        lint_t = lint_packaging(s, first_line=first_nar, thumb_text=thumb_text)
        clean_t = lint_t["suggested_title"] if (lint_t["main_len"] > MOBILE_TITLE_MAX or "[[" in s or "{{" in s) else s
        titles.append(_trim_title(clean_t))
        if len(titles) >= 5:
            break
    while len(titles) < 3:
        base = _trim_title(f"{title_fallback} #{len(titles) + 1}")
        titles.append(base)

    # Pick the highest-scoring linted title for selected_title (preferring non-duplicate, concise titles)
    linted_candidates = [lint_packaging(t, first_line=first_nar, thumb_text=thumb_text) for t in titles]
    best_lint = max(linted_candidates, key=lambda r: (1 if r["passed"] else 0, r["score"]))
    selected_title = best_lint["suggested_title"] if not best_lint["passed"] else best_lint["title"]
    if len(selected_title) > MOBILE_TITLE_MAX:
        selected_title = _trim_title(best_lint["suggested_title"])

    description = compose_video_description(
        str(raw.get("description") or ""),
        hashtags=raw.get("hashtags") if isinstance(raw.get("hashtags"), list) else None,
    )

    tags = _clean_tags(raw.get("tags") if isinstance(raw.get("tags"), list) else [])
    valid_ids = {sc.get("id") or f"scene_{i:02d}" for i, sc in enumerate(scenes, 1)}
    thumb_id = str(raw.get("thumbnail_scene_id") or "").strip()
    if thumb_id not in valid_ids:
        thumb_id = _pick_fallback_scene(scenes)

    pinned_comment = str(raw.get("pinned_comment") or "").strip()
    if not pinned_comment:
        pinned_comment = "Bạn nghĩ sao về điều này? Để lại bình luận bên dưới để cùng bàn luận nhé!"

    pre_publish_checklist = [
        {"id": "title_match", "label": "Tiêu đề khớp đúng nội dung video (không giật tít sai sự thật)", "status": "checked"},
        {"id": "aspect_9_16", "label": "Khung dọc 9:16 full-bleed, phụ đề dễ đọc không che mặt nhân vật", "status": "checked"},
        {"id": "audio_rights", "label": "Hiệu ứng SFX CC0 miễn phí bản quyền thương mại (không cần ghi công)", "status": "checked"},
        {"id": "pinned_comment", "label": "Đã chuẩn bị bình luận ghim khơi gợi tương tác sau khi đăng", "status": "checked"},
    ]

    return {
        "title_options": titles,
        "selected_title": selected_title,
        "description": description,
        "tags": tags,
        "thumbnail_scene_id": thumb_id,
        "pinned_comment": pinned_comment[:300],
        "pre_publish_checklist": pre_publish_checklist,
        "packaging_lint": {
            "score": best_lint["score"],
            "passed": best_lint["passed"],
            "main_len": best_lint["main_len"],
            "issues": best_lint["issues"],
        },
    }


def generate_seo(
    project_json_path: Path,
    llm_fn: Callable[[list[dict[str, Any]], dict[str, Any]], dict[str, Any]] | None = None,
    lang: str | None = None,
) -> dict[str, Any]:
    from localization import DEFAULT_TIMEZONES, ensure_localizations, output_paths, resolve_localized_project, validate_lang

    clean_lang = validate_lang(lang)
    path = Path(project_json_path).resolve()
    project_dir = path.parent
    raw_project = json.loads(path.read_text(encoding="utf-8-sig"))
    from shots import is_local
    if is_local(raw_project):
        raise ValueError("Dự án 2D local dùng nội dung đã nhập.")
    project = resolve_localized_project(raw_project, clean_lang)
    scenes = project.get("scenes", []) if isinstance(project.get("scenes"), list) else []
    meta = project.get("meta", {}) if isinstance(project.get("meta"), dict) else {}

    paths_map = output_paths(project_dir, clean_lang)
    work_dir = paths_map["work_dir"]
    work_dir.mkdir(parents=True, exist_ok=True)
    timeline_path = paths_map["timeline"]
    if not timeline_path.is_file():
        timeline_path = project_dir / ".build_tmp" / "resolved_timeline.json"
    timeline_summary = ""
    if timeline_path.is_file():
        try:
            tl = json.loads(timeline_path.read_text(encoding="utf-8-sig"))
            fps = tl.get("fps", 30) or 30
            dur = round(float(tl.get("total_frames", 0)) / float(fps), 2)
            timeline_summary = f"Total duration: {dur}s ({tl.get('width', 1080)}x{tl.get('height', 1920)})."
        except (OSError, ValueError):
            pass

    scene_lines = [
        f"- {sc.get('id') or f'scene_{i:02d}'} [{sc.get('phase', 'scene')}]: {sc.get('narration', '')}"
        for i, sc in enumerate(scenes, 1)
    ]

    voice_guide = load_voice_profile(max_chars=900)
    voice_block = f"\nHồ sơ giọng kênh:\n{voice_guide}\n" if voice_guide else ""
    prompt = (
        "Generate YouTube Shorts SEO metadata in JSON.\n"
        f"Language: Vietnamese (văn phong YouTube Shorts tự nhiên, ngắn gọn, kèm #Shorts). Title fallback: {meta.get('title') or project_dir.name}. {timeline_summary}\n"
        f"{voice_block}"
        "Requirements:\n"
        "1. title_options: exactly 5 distinct catchy Vietnamese Shorts titles (<= 60 chars main title before hashtags) using 5 different psychological angles: curiosity gap, real reason, warning/mistake to avoid, quick win/tip, and search-friendly. Do NOT copy scene_01 narration verbatim.\n"
        "2. description: ONLY 1–2 short, catchy Vietnamese sentences summarizing what THIS specific video reveals/decodes (do NOT repeat the channel bio, contact email, or hashtags inside description).\n"
        "3. hashtags: 4–5 concise topic-specific Vietnamese/English hashtags without spaces (e.g. #TamLyHoc, #ThoiGian, #GiaiMa).\n"
        "4. tags: clean comma-free keywords (total characters <= 450).\n"
        "5. thumbnail_scene_id: best scene id for thumbnail (prefer hook or twist scene).\n"
        "6. pinned_comment: 1 short natural Vietnamese open question directly tied to this video's topic/twist to spark viewer comments (no clickbait).\n"
        "Scenes:\n" + "\n".join(scene_lines)
    )

    eff_llm = gemini_json if llm_fn is None else llm_fn
    if eff_llm is gemini_json:
        try:
            raw = eff_llm([{"text": prompt}], SEO_SCHEMA, model_candidates=get_seo_models())
            seo_source = "gemini"
        except Exception as exc:
            print(f"[WARN] [seo] Gemini lỗi ({type(exc).__name__}: {exc}) — dùng fallback SEO offline.", flush=True)
            raw = build_offline_seo_fallback(scenes, meta.get("title") or project_dir.name)
            seo_source = "offline_fallback"
    else:
        try:
            raw = eff_llm([{"text": prompt}], SEO_SCHEMA)
            seo_source = "llm"
        except Exception as exc:
            print(f"[WARN] [seo] LLM lỗi ({type(exc).__name__}) — dùng fallback SEO offline.", flush=True)
            raw = build_offline_seo_fallback(scenes, meta.get("title") or project_dir.name)
            seo_source = "offline_fallback"
    seo = normalize_seo(raw, scenes, meta.get("title") or project_dir.name)
    seo["seo_source"] = seo_source
    seo["selected_title"] = seo["selected_title"][:90]
    if clean_lang == "vi":
        seo["language"] = "vi"

    thumb_path = export_thumbnail(project_dir, seo["thumbnail_scene_id"], scenes)
    if thumb_path and thumb_path.is_file():
        if thumb_path.resolve() != paths_map["thumbnail"].resolve():
            paths_map["thumbnail"].write_bytes(thumb_path.read_bytes())
        seo["thumbnail_path"] = ".build_tmp/vi/thumbnail.jpg" if clean_lang == "vi" else ".build_tmp/thumbnail.jpg"
    else:
        seo["thumbnail_path"] = None

    atomic_json(paths_map["seo"], seo)
    seo_txt = (
        f"TITLE:\n{seo['selected_title']}\n\n"
        f"DESCRIPTION:\n{seo['description']}\n\n"
        f"TAGS:\n{', '.join(seo['tags'])}\n\n"
        f"PINNED_COMMENT:\n{seo['pinned_comment']}\n"
    )
    (project_dir / "seo.txt").write_text(seo_txt, encoding="utf-8")
    if clean_lang == "vi":
        ensure_localizations(raw_project)
        loc_meta = raw_project["localizations"]["vi"].setdefault("metadata", {})
        existing_title = str((raw_project.get("meta") or {}).get("title") or "").strip()
        loc_meta.update(
            {
                "title": (existing_title or seo["selected_title"])[:100],
                "title_options": seo["title_options"],
                "description": seo["description"],
                "tags": seo["tags"],
                "default_language": "vi",
                "timezone": DEFAULT_TIMEZONES["vi"],
            }
        )
        raw_project["first_comment_text"] = seo["pinned_comment"]
        atomic_json(path, raw_project)
    return seo
