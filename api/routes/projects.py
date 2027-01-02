"""Project management, scene editing, Web Drop-in clip upload, actions, and media serving."""
from __future__ import annotations

import base64
import hashlib
import io
import json
import math
import mimetypes
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from decimal import Decimal
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field

from api.paths import StudioPaths, safe_resolve, safe_slug
from api.routes.settings import _parse_env
from image_engine import install_image
from localization import (
    DEFAULT_TIMEZONES,
    DEFAULT_VOICES,
    DEFAULT_VOICE_RATE,
    SUPPORTED_LANGS,
    VOICE_PRESETS,
    detect_primary_language,
    ensure_localizations,
    output_paths,
    summarize_project_localizations,
    sync_primary_to_root,
    sync_scenes_text,
)
from phase2_common import atomic_json, safe_name
from render_short import inspect_video_clip_error, scene_media, valid_video_clip
from style_presets import slugify_vi

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("/director/tokens")
def token_usage(request: Request):
    with request.app.state.db._connect() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='token_usage'").fetchone():
            return []
        rows = db.execute("""SELECT project,step,model,count(*) AS calls,sum(input) AS input,
            sum(output) AS output,sum(cached) AS cached,sum(thoughts) AS thoughts,sum(total) AS total
            FROM token_usage GROUP BY project,step,model ORDER BY max(rowid) DESC LIMIT 100""")
        return [dict(row) for row in rows]


@router.get("/stage-usage/{asset}")
def stage_usage(asset: str, request: Request):
    with request.app.state.db._connect() as db:
        return [row[0] for row in db.execute(
            "SELECT project FROM stage_usage WHERE asset=? ORDER BY project", (asset,)
        )]


IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
VIDEO_EXTS = (".mp4", ".mov", ".webm")
MAX_IMAGE_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_CLIP_UPLOAD_BYTES = 150 * 1024 * 1024


class GenerateProjectRequest(BaseModel):
    local_2d: bool = False
    office_2d: bool = False
    topic_2d: str | None = Field(default=None, max_length=40)
    cafe_3d: bool = False
    stage3d: bool = False
    director_ref: str | None = Field(default=None, max_length=80)
    character: int | None = Field(default=None, ge=0, le=15)
    unit_price: int = Field(default=30000,ge=1000,le=999000,multiple_of=1000)
    idea: str = Field(..., min_length=3)
    style: str = Field(..., min_length=1)
    slug: str | None = Field(default=None)
    lang: str = Field(default="vi")
    duration: int = Field(default=45, ge=10, le=180)
    motion_mode: str = Field(default="hybrid", pattern="^(hybrid|full_motion)$")
    director_mix: bool = False
    director_skill: str | None = Field(default=None, pattern="^(psych_explainer|mystery_case|fast_mythbuster)$")
    auto_produce: bool = True
    render_mode: str = Field(default="sprite_overlay", pattern="^(integrated_ai|sprite_overlay)$")
    locked_scenes: list[dict[str, Any]] | None = None
    preserve_script: bool = False
    pause_before_render: bool = False
    image_provider: str | None = Field(default=None)
    max_project_cost: float = Field(default=0.0, ge=0.0)
    bilingual: bool = False
    languages: list[str] | None = None


from voice_director import Profile

class SurvivalRequest(BaseModel):
    voice_profile: Profile | None = None
    idea: str = Field(min_length=3, max_length=40000)
    duration: int
    slug: str | None = None
    auto_produce: bool = False
    max_project_cost: float = Field(default=0, ge=0, le=0)


@router.post("/generate-longform")
def generate_survival(body: SurvivalRequest, request: Request):
    from survival import TARGETS
    from phase2_common import env
    if env("STUDIO_SURVIVAL") == "0" or body.duration not in TARGETS or not body.idea.strip():
        raise HTTPException(422, "Chọn phim sinh tồn 10, 12 hoặc 15 phút và nhập ý tưởng.")
    slug = body.slug or slugify_vi(body.idea[:100])
    _project_dir(_paths(request), slug)
    params = {"idea": body.idea, "duration": body.duration, "survival": True, "slug": slug}
    if body.voice_profile:
        params["voice_profile"] = body.voice_profile.model_dump()
    try:
        job = request.app.state.job_manager.enqueue_survival(slug, params, body.auto_produce)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"job": job, "slug": slug, "auto_produce": body.auto_produce}


class ProjectMetaPatchRequest(BaseModel):
    title: str | None = Field(default=None, max_length=120)
    style_name: str | None = None
    category: str | None = None
    niche: str | None = None
    archived: bool | None = None


class BatchArchiveRequest(BaseModel):
    slugs: list[str] = Field(..., min_length=1)
    archived: bool = True


class BatchDeleteRequest(BaseModel):
    slugs: list[str] = Field(..., min_length=1)
    force: bool = False


class BatchImagesRequest(BaseModel):
    slugs: list[str] = Field(..., min_length=1)
    provider: str | None = None
    force: bool = False


class BatchRenderRequest(BaseModel):
    slugs: list[str] = Field(..., min_length=1)
    lang: str | None = Field(default="vi")
    subtitle_renderer: str = Field(default="ass", pattern="^(ass|remotion)$")
    force: bool = False


class VoiceDirection(BaseModel):
    emotion: str = Field(default="auto", pattern="^(auto|neutral|curious|excited|serious|surprised|calm)$")
    emphasis: str = Field(default="", max_length=120)
    pause_before_ms: int = Field(default=0, ge=0, le=400)


class ScenePatchRequest(BaseModel):
    voice_profile: Profile | None = None
    stage3d: dict | None = None
    shots: list[dict] | None = None
    action_tracks: list[dict] | None = None
    shot_revision: str | None = None
    location_id: str | None = Field(None, max_length=80)
    voice_direction: VoiceDirection | None = None
    active_speaker_id: str | None = Field(default=None, max_length=100)
    survival_action: str | None = None
    survival_detail: str | None = None
    subtitle_y_ratio: float | None = Field(default=None, ge=.12, le=.88)
    shot_type: str | None = None
    camera_angle: str | None = Field(default=None, pattern="^(wide|medium|close_up|low_angle|over_shoulder|window_frame|dutch_tilt)?$")
    narration: str | None = None
    subtitle_text: str | None = None
    highlight_words: dict[str, str] | list[str] | None = None
    lang: str | None = Field(default=None, pattern="^(vi|en)$")
    image_prompt: str | None = None
    motion: str | None = None
    visual_mode: str | None = Field(default=None, alias="visual.mode")
    visual_source: str | None = Field(default=None, alias="visual.source", pattern="^(auto|image|clip)$")
    mode: str | None = None
    motion_prompt: str | None = None
    visual: dict[str, Any] | None = None
    stickman_overlay: list[dict[str, Any]] | None = None
    scene_style: str | None = None
    sfx: str | None = None
    sfx_anchors: dict[int, str] | None = None
    pause_after_ms: int | None = Field(default=None, ge=0, le=800)
    reaction_icon: str | None = None
    diagram_type: str | None = None
    diagram_items: list[str] | None = None
    clip_trim_start: float | None = Field(default=None, ge=0.0)
    clip_trim_end: float | None = Field(default=None, ge=0.0)

    model_config = {"populate_by_name": True}


class RecompositeSceneRequest(BaseModel):
    stickman_overlay: list[dict[str, Any]] | None = None
    stickman_cast: list[dict[str, Any]] | None = None


class LocalizationPatchRequest(BaseModel):
    bgm_volume_db: float | None = Field(default=None, ge=-40, le=-6)
    bilingual_enabled: bool | None = None
    lang: str | None = Field(default=None, pattern="^(vi|en)$")
    enabled: bool | None = None
    voice: str | None = None
    voiceRate: str | None = None
    metadata: dict[str, Any] | None = None


class StageActionRequest(BaseModel):
    scene_id: str | None = None
    force: bool = False
    provider: str | None = None
    subtitle_renderer: str = Field(default="ass", pattern="^(ass|remotion)$")
    lang: str | None = Field(default=None)
    source_lang: str | None = Field(default=None)
    target_lang: str | None = Field(default=None)


def _paths(request: Request) -> StudioPaths:
    return request.app.state.paths


def _project_dir(paths: StudioPaths, slug: str) -> Path:
    try:
        clean = safe_slug(slug)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return safe_resolve(paths.projects_dir, clean)


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _compute_total_cost(state: dict[str, Any]) -> float:
    total = Decimal("0")
    i2v = state.get("i2v", {})
    if isinstance(i2v, dict):
        for entry in i2v.values():
            if isinstance(entry, dict):
                for key in ("actual_cost", "reserved_cost"):
                    try:
                        total += Decimal(str(entry.get(key, 0) or 0))
                    except Exception:
                        pass
    return float(total)


def _find_scene_image(scenes_dir: Path, scene: dict[str, Any], scene_id: str) -> Path | None:
    visual = scene.get("visual") or {}
    explicit = visual.get("image") or scene.get("media")
    if isinstance(explicit, str) and explicit.lower().endswith(IMAGE_EXTS):
        p = scenes_dir / explicit
        if p.is_file():
            return p
    for ext in IMAGE_EXTS:
        p = scenes_dir / f"{scene_id}{ext}"
        if p.is_file():
            return p
    return None


def _find_scene_clip(scenes_dir: Path, scene: dict[str, Any], scene_id: str) -> Path | None:
    explicit_clip = (scene.get("visual") or {}).get("clip")
    if explicit_clip and (scenes_dir / explicit_clip).is_file():
        return scenes_dir / explicit_clip
    for ext in VIDEO_EXTS:
        p = scenes_dir / f"{scene_id}{ext}"
        if p.is_file():
            return p
    explicit = scene.get("media")
    if isinstance(explicit, str) and explicit.lower().endswith(VIDEO_EXTS):
        ep = scenes_dir / explicit
        if ep.is_file():
            return ep
    return None


def _resolve_latest_output_mp4(proj_dir: Path) -> Path | None:
    """Return canonical rendered MP4, falling back to latest versioned video_*_vN.mp4 on fresh clones."""
    for name in ("output.mp4", "output_vi.mp4"):
        p = proj_dir / name
        if p.is_file():
            return p
    cands = [p for p in proj_dir.glob("video_*.mp4") if p.is_file()]
    if not cands:
        return None
    def _ver_key(path: Path) -> tuple[int, str]:
        m = re.search(r"_v(\d+)\.mp4$", path.name, re.IGNORECASE)
        return (int(m.group(1)) if m else 0, path.name)
    return max(cands, key=_ver_key)


def _summarize_project(slug: str, proj_dir: Path) -> dict[str, Any]:
    proj_path = proj_dir / "project.json"
    data = _read_json(proj_path)
    scenes = data.get("scenes", []) if isinstance(data.get("scenes"), list) else []
    scenes_dir = proj_dir / "scenes"
    work_dir = proj_dir / ".build_tmp"
    state = _read_json(work_dir / "state.json")
    qa = _read_json(work_dir / "qa_report.json")

    images_ready = 0
    clips_ready = 0
    thumbnail_url = None
    for idx, sc in enumerate(scenes, 1):
        sid = sc.get("id") or f"scene_{idx:02d}"
        img = _find_scene_image(scenes_dir, sc, sid)
        clip = _find_scene_clip(scenes_dir, sc, sid)
        if sc.get("shots"):
            from shots import shot_paths
            try:
                files = shot_paths(scenes_dir, sc["shots"])
                img = files[0] if all(p.is_file() for p in files) else None
            except (ValueError, TypeError, OSError):
                img = None
        if img:
            images_ready += 1
            if thumbnail_url is None:
                thumbnail_url = f"/api/projects/{slug}/media/scenes/{img.name}"
        if clip:
            clips_ready += 1

    output_mp4 = proj_dir / "output.mp4"
    versioned_mp4 = _resolve_latest_output_mp4(proj_dir)
    meta = data.get("meta", {}) if isinstance(data.get("meta"), dict) else {}
    locs = data.get("localizations") if isinstance(data.get("localizations"), dict) else {}
    bilingual_enabled = False
    loc_summary = summarize_project_localizations(proj_dir, data, slug)
    lang_status = loc_summary["lang_status"]
    overall_qa_status = loc_summary["overall_qa_status"]
    ready_outputs_count = loc_summary["ready_outputs_count"]
    has_vi_output = bool(loc_summary.get("has_vi_output"))

    outputs_by_lang: dict[str, dict[str, Any]] = {
        "vi": {
            "enabled": lang_status["vi"]["enabled"],
            "has_output": lang_status["vi"]["video_ready"],
            "output_url": lang_status["vi"]["output_url"],
            "qa_status": "none" if lang_status["vi"]["qa_status"] == "pending" else lang_status["vi"]["qa_status"],
        }
    }

    # Backward-compatible has_output, output_url, qa_status aggregated across VI + legacy + versioned final MP4s
    first_ready_url = lang_status["vi"]["output_url"] if has_vi_output else None
    effective_has_output = output_mp4.is_file() or ready_outputs_count > 0 or versioned_mp4 is not None
    effective_output_url = (
        f"/api/projects/{slug}/media/output.mp4"
        if output_mp4.is_file()
        else (first_ready_url or (f"/api/projects/{slug}/media/{versioned_mp4.name}" if versioned_mp4 is not None else None))
    )
    effective_qa_status = (
        qa.get("status")
        if qa.get("status")
        else (overall_qa_status if overall_qa_status != "pending" else "none")
    )
    style_name = str(data.get("style_ref") or meta.get("style") or "") or None

    return {
        "slug": slug,
        "title": meta.get("title") or slug,
        "engine": data.get("engine") or ("remotion" if "actors" in data or "environment" in data else "media"),
        "style_ref": style_name,
        "style_name": style_name,
        "scene_count": len(scenes),
        "images_ready": images_ready,
        "clips_ready": clips_ready,
        "has_output": effective_has_output,
        "has_vi_output": has_vi_output,
        "output_url": effective_output_url,
        "qa_status": effective_qa_status,
        "overall_qa_status": overall_qa_status,
        "ready_outputs_count": ready_outputs_count,
        "lang_status": lang_status,
        "needs_rerender": bool(loc_summary.get("needs_rerender")),
        "unspliced_clips_count": int(loc_summary.get("unspliced_clips_count") or 0),
        "bilingual_enabled": bilingual_enabled,
        "outputs_by_lang": outputs_by_lang,
        "total_cost": _compute_total_cost(state),
        "thumbnail_url": thumbnail_url,
        "archived": bool(meta.get("archived", False)),
        "updated_at": proj_path.stat().st_mtime if proj_path.is_file() else 0,
    }


_PROJECT_SUMMARY_CACHE: dict[str, tuple[tuple, dict[str, Any]]] = {}
_EXPORT_SUMMARY_CACHE: dict[str, tuple[tuple, dict[str, Any]]] = {}


def _stat_sig(path: Path) -> tuple[int, int] | None:
    try:
        st = path.stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _project_ntfs_fingerprint(proj_dir: Path) -> tuple:
    """O(1) NTFS-safe fingerprint covering project.json, outputs, scenes/, .build_tmp/, .build_tmp/vi/, qa_report."""
    return (
        _stat_sig(proj_dir / "project.json"),
        _stat_sig(proj_dir / "output_vi.mp4"),
        _stat_sig(proj_dir / "output.mp4"),
        _stat_sig(proj_dir / "scenes"),
        _stat_sig(proj_dir / ".build_tmp"),
        _stat_sig(proj_dir / ".build_tmp" / "vi"),
        _stat_sig(proj_dir / ".build_tmp" / "qa_report.json"),
    )


def _cached_project_summary(slug: str, folder: Path) -> dict[str, Any]:
    cache_key = str(folder)
    fp = _project_ntfs_fingerprint(folder)
    hit = _PROJECT_SUMMARY_CACHE.get(cache_key)
    if hit is not None and hit[0] == fp:
        return dict(hit[1])
    summary = _summarize_project(slug, folder)
    summary["kind"] = "survival" if summary.get("preset") == "survival" else "shorts"
    _PROJECT_SUMMARY_CACHE[cache_key] = (fp, summary)
    return dict(summary)


def _cached_history_exports(root: Path) -> list[dict[str, Any]]:
    from api.routes.history import _summarize_export

    exports_dir = root / "exports"
    items: list[dict[str, Any]] = []
    if not exports_dir.is_dir():
        return items

    def _load(sub: Path, variant: str, url_prefix: str, state_path: Path | None) -> None:
        key = str(sub)
        fp = (_stat_sig(state_path) if state_path else None, _stat_sig(sub / "film.mp4"), _stat_sig(sub / "qa.json"))
        hit = _EXPORT_SUMMARY_CACHE.get(key)
        if hit is not None and hit[0] == fp:
            items.append(dict(hit[1]))
            return
        raw = _summarize_export(sub, variant, url_prefix)
        if not raw:
            return
        unified = {
            "slug": raw["id"],
            "title": raw["title"],
            "engine": "history",
            "kind": "history",
            "style_ref": "mieu-su-quan",
            "style_name": "Miêu Sử Quán",
            "scene_count": 0,
            "images_ready": 0,
            "clips_ready": 0,
            "has_output": True,
            "has_vi_output": True,
            "ready_outputs_count": 1,
            "output_url": raw["video_url"],
            "thumbnail_url": raw["thumb_url"],
            "qa_status": raw["qa_status"],
            "overall_qa_status": raw["qa_status"],
            "updated_at": raw["updated_at"],
            "archived": False,
            "needs_rerender": False,
            "variant": raw["variant"],
            "duration_s": raw["duration_s"],
            "size_mb": raw["size_mb"],
        }
        _EXPORT_SUMMARY_CACHE[key] = (fp, unified)
        items.append(dict(unified))

    for d in sorted(exports_dir.iterdir()):
        if not d.is_dir():
            continue
        if d.name == "history":
            for job_dir in sorted(d.iterdir()):
                if not job_dir.is_dir() or not re.fullmatch("[a-f0-9]{20}", job_dir.name):
                    continue
                st_path = job_dir / "state.json"
                if not st_path.is_file():
                    continue
                try:
                    st = json.loads(st_path.read_text(encoding="utf8"))
                    if st.get("state") == "done" and st.get("folder"):
                        sub = safe_resolve(job_dir, st["folder"])
                        _load(sub, st["folder"], f"/api/history/{job_dir.name}/file", st_path)
                except Exception:
                    continue
        else:
            for sub in sorted(d.iterdir()):
                if sub.is_dir() and sub.name.startswith("film") and (sub / "film.mp4").is_file():
                    _load(sub, sub.name, f"/api/history/export/{d.name}/{sub.name}", None)
    return items


@router.get("")
def list_projects(
    request: Request,
    kind: str | None = Query(default=None, pattern="^(all|shorts|history)$"),
) -> dict[str, Any]:
    paths = _paths(request)
    items: list[dict[str, Any]] = []
    if kind in (None, "all", "shorts") and paths.projects_dir.is_dir():
        for folder in sorted(paths.projects_dir.iterdir()):
            if folder.is_dir() and (folder / "project.json").is_file():
                items.append(_cached_project_summary(folder.name, folder))
    if kind in ("all", "history"):
        items.extend(_cached_history_exports(paths.root))
    items.sort(key=lambda x: x["updated_at"], reverse=True)
    return {
        "projects": items,
        "ready_outputs_count": sum(int(p.get("ready_outputs_count") or 0) for p in items),
        "ready_vi_outputs_count": sum(1 for p in items if p.get("has_vi_output")),
        "ready_projects_count": sum(1 for p in items if p.get("has_output")),
    }


@router.post("/generate")
def generate_project(body: GenerateProjectRequest, request: Request) -> dict[str, Any]:
    if body.lang != "vi":
        raise HTTPException(
            status_code=400,
            detail="Phiên bản thuần Việt chỉ hỗ trợ Tiếng Việt ('vi'). Nhánh tiếng Anh đã được gỡ bỏ.",
        )
    paths = _paths(request)
    existing = (
        {p.name for p in paths.projects_dir.iterdir() if p.is_dir()}
        if paths.projects_dir.is_dir()
        else set()
    )
    raw_slug = (body.slug or "").strip()
    if raw_slug:
        try:
            clean_slug = safe_name(raw_slug)
        except ValueError:
            clean_slug = slugify_vi(raw_slug, existing_slugs=existing)
        if clean_slug in existing:
            base = clean_slug
            idx_s = 2
            while f"{base}_{idx_s}" in existing:
                idx_s += 1
            clean_slug = f"{base}_{idx_s}"
    else:
        clean_slug = slugify_vi(body.idea, existing_slugs=existing)

    if body.cafe_3d or body.stage3d:
        from cafe_studio import cafe_project, idea_to_cafe_lines
        from stage3d import stage_project
        if body.cafe_3d and body.stage3d:
            raise HTTPException(422, "Chọn một skill 3D.")
        if body.max_project_cost or body.local_2d:
            raise HTTPException(422, "Chọn riêng skill cà phê và giữ ngân sách 0đ.")
        try:
            if body.stage3d:
                project = stage_project(body.idea, body.character)
                if body.director_ref:
                    from director_lab import direct, tune
                    from api.routes.director import library
                    if body.director_ref == "action":
                        rules = {"wide":True,"reaction":True,"shot_sec":1.65}
                    else:
                        ref = next((r for r in library(request) if r["id"] == body.director_ref),None)
                        if not ref:
                            raise ValueError("Không tìm thấy phong cách.")
                        rules = ref["profile"]
                    reports = request.app.state.db.retention_summaries()
                    direct(project, tune(rules, reports, body.director_ref))
                    project["pipeline"]["stage3d"]["reference"] = body.director_ref
            else:
                lines = ([line.strip() for line in body.idea.splitlines()] if body.style == "local"
                         else idea_to_cafe_lines(body.idea, body.unit_price))
                project = cafe_project(lines, body.unit_price)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        project["meta"]["targetDurationSec"] = body.duration
        project["meta"]["idea"] = body.idea.strip()[:300]
        folder = _project_dir(paths, clean_slug)
        try:
            folder.mkdir(parents=True, exist_ok=False)
        except FileExistsError as exc:
            raise HTTPException(409, "Tên dự án đã tồn tại.") from exc
        (folder / "scenes").mkdir()
        if not body.auto_produce:
            project["review_status"] = "draft"
            atomic_json(folder / "project.json", project)
            return {"slug": clean_slug, "auto_produce": False}
        atomic_json(folder / "project.json", project)
        job = request.app.state.job_manager.enqueue(
            kind="stage",
            project_slug=clean_slug,
            stage="render",
            params={"lang": "vi"},
        )
        return {"job": job, "job_id": job["id"], "slug": clean_slug, "auto_produce": True}

    if body.preserve_script and body.style == "stickman_2d_on_3d" and body.render_mode == "sprite_overlay":
        from az_director import locked_project
        if body.max_project_cost:
            raise HTTPException(422, "Kịch bản 2D cục bộ dùng ngân sách 0đ.")
        try:
            project = locked_project(body.idea, body.locked_scenes)
        except (TypeError, ValueError) as exc:
            raise HTTPException(422, str(exc)) from exc
        folder = _project_dir(paths, clean_slug)
        folder.mkdir(parents=True, exist_ok=False)
        atomic_json(folder / "project.json", project)
        job = request.app.state.job_manager.enqueue(
            kind="full_auto", project_slug=clean_slug, stage="full_auto",
            params={"slug":clean_slug,"preserve_script":True,"pause_before_render":not body.auto_produce})
        return {"slug":clean_slug,"job":job,"job_id":job["id"],"auto_produce":body.auto_produce}

    if body.local_2d:
        from shots import local_project
        lines = [line.strip() for line in body.idea.splitlines() if line.strip()]
        if not lines or body.max_project_cost:
            raise HTTPException(422, "Nhập lời thoại và giữ ngân sách 0đ.")
        folder = _project_dir(paths, clean_slug)
        try:
            folder.mkdir(parents=True, exist_ok=False)
        except FileExistsError as exc:
            raise HTTPException(409, "Tên dự án đã tồn tại.") from exc
        (folder / "scenes").mkdir()
        project = local_project(lines[0][:100], lines)
        if body.office_2d or body.topic_2d:
            from director_2d import direct
            chosen_topic = None if body.topic_2d in (None, "", "auto") else body.topic_2d
            direct(project, folder / "scenes", topic=chosen_topic, add_payoff=True)
        atomic_json(folder / "project.json", project)
        return {"slug": clean_slug, "auto_produce": False}

    try:
        clean_style = safe_name(body.style)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if body.image_provider and body.image_provider not in {"auto", "cloudflare", "pollinations", "aihorde", "gemini", "manual"}:
        raise HTTPException(status_code=400, detail="Invalid image_provider")

    if not (paths.styles_dir / f"{clean_style}.json").is_file():
        raise HTTPException(status_code=404, detail=f"Style '{clean_style}' not found")

    use_full_auto = bool(body.auto_produce and body.image_provider != "manual")
    job_kind = "full_auto" if use_full_auto else "project_generate"
    job_stage = "full_auto" if use_full_auto else "generate"
    eff_provider = (body.image_provider or "auto") if use_full_auto else body.image_provider

    job = request.app.state.job_manager.enqueue(
        kind=job_kind,
        project_slug=clean_slug,
        stage=job_stage,
        params={
            "idea": body.idea,
            "style": clean_style,
            "slug": clean_slug,
            "lang": "vi",
            "duration": body.duration,
            "motion_mode": body.motion_mode,
            "director_mix": bool(body.director_mix),
            **({"director_skill": body.director_skill} if body.director_skill else {}),
            "render_mode": body.render_mode,
            "preserve_script": bool(body.preserve_script),
            "pause_before_render": bool(body.pause_before_render),
            **({"locked_scenes": body.locked_scenes} if body.locked_scenes else {}),
            "image_provider": eff_provider,
            "max_project_cost": body.max_project_cost,
            "bilingual": False,
            "languages": ["vi"],
        },
    )
    return {"job": job, "job_id": job["id"], "slug": clean_slug, "auto_produce": use_full_auto}


def _format_prompts_txt(slug: str, proj_dir: Path, only_missing: bool = False) -> list[str]:
    data = _read_json(proj_dir / "project.json")
    scenes = data.get("scenes", []) if isinstance(data.get("scenes"), list) else []
    scenes_dir = proj_dir / "scenes"
    lines: list[str] = []
    for idx, sc in enumerate(scenes, 1):
        sid = sc.get("id") or f"scene_{idx:02d}"
        if only_missing and _find_scene_image(scenes_dir, sc, sid) is not None:
            continue
        prompt = str(sc.get("image_prompt") or sc.get("narration") or "").strip()
        lines.append(f"[{slug}] {sid}.png")
        lines.append(f"File: projects/{slug}/scenes/{sid}.png")
        lines.append(f"Prompt: {prompt}")
        lines.append("")
    return lines


@router.get("/prompts-export")
def export_all_prompts(
    request: Request,
    only_missing: bool = Query(default=True),
    slugs: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
) -> PlainTextResponse:
    paths = _paths(request)
    all_lines: list[str] = []
    if paths.projects_dir.is_dir():
        if slugs and slugs.strip():
            seen: set[str] = set()
            for raw in slugs.split(","):
                raw_s = raw.strip()
                if not raw_s:
                    continue
                try:
                    clean = safe_slug(raw_s)
                    folder = safe_resolve(paths.projects_dir, clean)
                except ValueError:
                    continue
                if clean in seen or not (folder / "project.json").is_file():
                    continue
                seen.add(clean)
                all_lines.extend(_format_prompts_txt(clean, folder, only_missing=only_missing))
        else:
            for folder in sorted(paths.projects_dir.iterdir()):
                if not (folder.is_dir() and (folder / "project.json").is_file()):
                    continue
                if not include_archived:
                    meta = _read_json(folder / "project.json").get("meta")
                    if isinstance(meta, dict) and bool(meta.get("archived", False)):
                        continue
                all_lines.extend(_format_prompts_txt(folder.name, folder, only_missing=only_missing))
    content = "\n".join(all_lines).strip() + ("\n" if all_lines else "# No matching prompts.\n")
    return PlainTextResponse(
        content=content,
        headers={"Content-Disposition": 'attachment; filename="prompts_missing.txt"'},
    )


def _delete_single_project(slug: str, force: bool, request: Request) -> tuple[str, int]:
    paths = _paths(request)
    try:
        clean = safe_slug(slug)
        proj_dir = safe_resolve(paths.projects_dir, clean)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not proj_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Không tìm thấy dự án '{clean}'")

    db = request.app.state.db
    if db.has_active_jobs_for_project(clean):
        raise HTTPException(
            status_code=409,
            detail=f"Dự án '{clean}' đang có tác vụ chạy nền. Hãy đợi xong hoặc hủy trước khi xóa.",
        )

    existing_schedules = db.list_schedules(project_slug=clean, limit=5, include_skipped=True)
    if existing_schedules and not force:
        raise HTTPException(
            status_code=409,
            detail=f"Dự án '{clean}' đang có lịch đăng hoặc đã đăng trên YouTube. Xác nhận xóa bắt buộc để tiếp tục.",
        )

    shutil.rmtree(proj_dir)
    jobs_cleaned = db.delete_finished_jobs_for_project(clean)
    return clean, jobs_cleaned


@router.post("/batch/delete")
def trigger_batch_delete(body: BatchDeleteRequest, request: Request) -> dict[str, Any]:
    deleted_slugs: list[str] = []
    skipped: list[dict[str, str]] = []
    total_jobs_cleaned = 0
    for raw_slug in body.slugs:
        try:
            clean, cleaned = _delete_single_project(raw_slug, body.force, request)
            deleted_slugs.append(clean)
            total_jobs_cleaned += cleaned
        except HTTPException as exc:
            skipped.append({"slug": raw_slug, "reason": str(exc.detail)})
    return {
        "deleted_slugs": deleted_slugs,
        "skipped": skipped,
        "jobs_cleaned": total_jobs_cleaned,
    }


@router.post("/batch/archive")
def trigger_batch_archive(body: BatchArchiveRequest, request: Request) -> dict[str, Any]:
    paths = _paths(request)
    updated_slugs: list[str] = []
    skipped: list[dict[str, str]] = []
    for raw_slug in body.slugs:
        try:
            clean = safe_slug(raw_slug)
            proj_dir = safe_resolve(paths.projects_dir, clean)
            proj_path = proj_dir / "project.json"
            if not proj_path.is_file():
                skipped.append({"slug": raw_slug, "reason": "Không tìm thấy dự án"})
                continue
            data = _read_json(proj_path)
            meta = data.setdefault("meta", {})
            if isinstance(meta, dict):
                meta["archived"] = bool(body.archived)
            else:
                data["meta"] = {"archived": bool(body.archived)}
            atomic_json(proj_path, data)
            updated_slugs.append(clean)
        except ValueError as exc:
            skipped.append({"slug": raw_slug, "reason": str(exc)})
    return {
        "updated_slugs": updated_slugs,
        "skipped": skipped,
        "archived": bool(body.archived),
    }


@router.post("/batch/images")
def trigger_batch_images(body: BatchImagesRequest, request: Request) -> dict[str, Any]:
    paths = _paths(request)
    if body.provider and body.provider not in {"auto", "cloudflare", "pollinations", "aihorde", "gemini", "manual"}:
        raise HTTPException(status_code=400, detail="Invalid provider")

    env_vals = _parse_env(paths.env_file)
    effective_provider = (
        body.provider
        or env_vals.get("IMAGE_PROVIDER")
        or os.environ.get("IMAGE_PROVIDER")
        or "auto"
    ).strip().lower()

    if effective_provider == "manual":
        raise HTTPException(
            status_code=400,
            detail="Đang bật chế độ tạo ảnh thủ công ($0). Hãy tải file mô tả ảnh còn thiếu (.txt) hoặc đổi nhà cung cấp ảnh trong Cấu hình.",
        )

    if effective_provider == "cloudflare":
        cf_account = (env_vals.get("CLOUDFLARE_ACCOUNT_ID") or os.environ.get("CLOUDFLARE_ACCOUNT_ID") or "").strip()
        cf_token = (env_vals.get("CLOUDFLARE_API_TOKEN") or os.environ.get("CLOUDFLARE_API_TOKEN") or "").strip()
        if not cf_account or not cf_token:
            raise HTTPException(
                status_code=400,
                detail="Chưa cấu hình Cloudflare Workers AI (Account ID / API Token). Vào mục Cấu hình để thêm khóa, hoặc tải file mô tả ảnh còn thiếu (.txt) để tạo thủ công miễn phí.",
            )

    valid_slugs: list[str] = []
    skipped: list[dict[str, str]] = []
    for raw_slug in body.slugs:
        try:
            clean = safe_slug(raw_slug)
            proj_dir = safe_resolve(paths.projects_dir, clean)
            if not (proj_dir / "project.json").is_file():
                skipped.append({"slug": raw_slug, "reason": "Project not found"})
                continue
            valid_slugs.append(clean)
        except ValueError as exc:
            skipped.append({"slug": raw_slug, "reason": str(exc)})

    if not valid_slugs:
        raise HTTPException(status_code=400, detail="No valid project slugs provided")

    job = request.app.state.job_manager.enqueue(
        kind="batch_images",
        stage="image",
        params={"slugs": valid_slugs, "provider": body.provider, "force": body.force},
    )
    return {"job": job, "queued_slugs": valid_slugs, "skipped": skipped}


@router.post("/batch/render")
def trigger_batch_render(body: BatchRenderRequest, request: Request) -> dict[str, Any]:
    if body.lang and body.lang != "vi":
        raise HTTPException(
            status_code=400,
            detail="Phiên bản thuần Việt chỉ hỗ trợ xuất video Tiếng Việt ('vi').",
        )
    paths = _paths(request)
    valid_slugs: list[str] = []
    skipped: list[dict[str, str]] = []
    for raw_slug in body.slugs:
        try:
            clean = safe_slug(raw_slug)
            proj_dir = safe_resolve(paths.projects_dir, clean)
            proj_path = proj_dir / "project.json"
            if not proj_path.is_file():
                skipped.append({"slug": raw_slug, "reason": "Project not found"})
                continue
            data = _read_json(proj_path)
            scenes = data.get("scenes", []) if isinstance(data.get("scenes"), list) else []
            scenes_dir = proj_dir / "scenes"
            if data.get("engine") == "threads_gameplay" and data.get("cards"):
                valid_slugs.append(clean)
                continue
            ready_media = 0
            for idx, sc in enumerate(scenes, 1):
                sid = sc.get("id") or f"scene_{idx:02d}"
                if _find_scene_image(scenes_dir, sc, sid) is not None or _find_scene_clip(scenes_dir, sc, sid) is not None:
                    ready_media += 1
            if len(scenes) == 0 or ready_media < len(scenes):
                skipped.append(
                    {
                        "slug": clean,
                        "reason": f"Chưa đủ ảnh các cảnh ({ready_media}/{len(scenes)})",
                    }
                )
                continue
            valid_slugs.append(clean)
        except ValueError as exc:
            skipped.append({"slug": raw_slug, "reason": str(exc)})

    if not valid_slugs:
        raise HTTPException(
            status_code=400,
            detail="Không có dự án đủ ảnh các cảnh hoặc thẻ Threads để dựng hàng loạt.",
        )

    job = request.app.state.job_manager.enqueue(
        kind="batch_render",
        stage="render",
        params={
            "slugs": valid_slugs,
            "lang": "vi",
            "subtitle_renderer": body.subtitle_renderer,
            "force": body.force,
        },
    )
    return {"job": job, "queued_slugs": valid_slugs, "skipped": skipped}


@router.delete("/{slug}")
def delete_project(slug: str, request: Request, force: bool = Query(default=False)) -> dict[str, Any]:
    clean, jobs_cleaned = _delete_single_project(slug, force, request)
    return {"ok": True, "slug": clean, "jobs_cleaned": jobs_cleaned}


@router.get("/sfx-catalog")
def get_sfx_catalog() -> dict[str, Any]:
    from sfx_catalog import list_sfx_cues

    return {"cues": list_sfx_cues()}


@router.get("/{slug}")
def get_project(slug: str, request: Request) -> dict[str, Any]:
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail="Project not found")

    data = _read_json(proj_path)
    scenes_dir = proj_dir / "scenes"
    work_dir = proj_dir / ".build_tmp"
    state = _read_json(work_dir / "state.json")
    image_state = _read_json(work_dir / "image_state.json")
    qa_report = _read_json(work_dir / "qa_report.json") or None
    i2v_jobs = state.get("i2v", {}) if isinstance(state.get("i2v"), dict) else {}

    normalized_scenes: list[dict[str, Any]] = []
    for idx, sc in enumerate(data.get("scenes", []), 1):
        sid = sc.get("id") or f"scene_{idx:02d}"
        visual = dict(sc.get("visual") or {})
        mode = visual.get("mode") or ("i2v" if sc.get("animate") else "camera")
        motion_prompt = visual.get("motion_prompt") or sc.get("video_prompt") or ""
        visual["mode"] = mode
        visual["motion_prompt"] = motion_prompt

        img = _find_scene_image(scenes_dir, sc, sid)
        clip = _find_scene_clip(scenes_dir, sc, sid)
        try:
            selected = scene_media(scenes_dir, sc, idx - 1, check_video=False)[0]
            if sc.get("shots") and selected.suffix.lower() not in VIDEO_EXTS:
                img = selected if selected.is_file() else None
            source = "clip" if selected.suffix.lower() in VIDEO_EXTS else "image"
        except (OSError, ValueError, TypeError):
            source = "missing"
        i2v_info = i2v_jobs.get(sid) or i2v_jobs.get(f"{sid}#web_dropin") or {}
        img_info = image_state.get(sid) if isinstance(image_state, dict) else {}

        shot_data = _shot_data(sc, scenes_dir, slug)
        if any(s.get("asset_id") for s in sc.get("shots", [])):
            from api.routes.library import sync_usage
            sync_usage(request, slug, sc)
        normalized_scenes.append(
            {
                **sc,
                "id": sid,
                "visual": visual,
                "render_source": source,
                **shot_data,
                "has_image": img is not None and (not sc.get("shots") or bool(shot_data.get("shot_urls")) and all(shot_data["shot_urls"])),
                "image_url": f"/api/projects/{slug}/media/scenes/{img.name}" if img else None,
                "has_bg_layer": (scenes_dir / f"{sid}_bg.png").is_file(),
                "has_clip": clip is not None,
                "clip_url": f"/api/projects/{slug}/media/scenes/{clip.name}" if clip else None,
                "i2v_status": i2v_info.get("status") if isinstance(i2v_info, dict) else None,
                "image_status": img_info.get("status") if isinstance(img_info, dict) else None,
            }
        )

    # Build non-destructive localization view (without mutating legacy project.json on GET)
    import copy

    loc_copy = copy.deepcopy(data)
    ensure_localizations(loc_copy)
    primary_lang = detect_primary_language(data)
    enriched_locs: dict[str, Any] = {}
    for lg in SUPPORTED_LANGS:
        block = loc_copy["localizations"][lg]
        pmap = output_paths(proj_dir, lg)
        lg_qa = _read_json(pmap["qa_report"]) or None
        lg_has_out = pmap["video"].is_file()
        enriched_locs[lg] = {
            **block,
            "has_output": lg_has_out,
            "output_url": f"/api/projects/{slug}/media/{pmap['video'].name}" if lg_has_out else None,
            "subtitle_srt_url": f"/api/projects/{slug}/media/.build_tmp/{lg}/subtitles.srt" if pmap["srt"].is_file() else None,
            "qa_report": lg_qa,
            "qa_status": (lg_qa or {}).get("status") or "none",
        }

    loc_summary = summarize_project_localizations(proj_dir, data, slug)
    meta = data.get("meta", {}) if isinstance(data.get("meta"), dict) else {}
    style_name = str(data.get("style_ref") or meta.get("style") or "") or None
    output_mp4 = proj_dir / "output.mp4"
    versioned_mp4 = _resolve_latest_output_mp4(proj_dir)
    has_output = output_mp4.is_file() or loc_summary["ready_outputs_count"] > 0 or versioned_mp4 is not None

    # Infer review_status gracefully for legacy projects without modifying disk on GET
    raw_status = str(data.get("review_status") or "").strip()
    if raw_status in VALID_REVIEW_STATUSES:
        review_status = raw_status
    elif has_output:
        review_status = "rendered_review"
    elif any(s.get("has_image") for s in normalized_scenes):
        review_status = "images_ready"
    else:
        review_status = "draft_script"

    bp = data.get("story_blueprint") if isinstance(data.get("story_blueprint"), dict) else {}
    raw_ca = data.get("content_analysis") if isinstance(data.get("content_analysis"), dict) else {}
    content_analysis = {
        "core_angle": str(raw_ca.get("core_angle") or bp.get("hook_paradox") or "").strip(),
        "twist_point": str(raw_ca.get("twist_point") or bp.get("twist_payoff") or "").strip(),
        "retention_plan": str(raw_ca.get("retention_plan") or bp.get("core_visual_metaphor") or "").strip(),
        "cta_strategy": str(raw_ca.get("cta_strategy") or bp.get("loop_bridge_check") or "").strip(),
    }

    from hook_linter import score_hook as _score_hook
    raw_cands = data.get("hook_candidates")
    hook_candidates: list[dict[str, Any]] = []
    if isinstance(raw_cands, list) and raw_cands:
        for c in raw_cands:
            if isinstance(c, dict) and c.get("hook"):
                hook_candidates.append(c)
            elif isinstance(c, str) and c.strip():
                hook_candidates.append(_score_hook(c))
    elif normalized_scenes:
        h0 = str(normalized_scenes[0].get("narration") or "").strip()
        if h0:
            hook_candidates = [_score_hook(h0)]

    vi_qa = (enriched_locs.get("vi") or {}).get("qa_report")
    effective_qa = vi_qa or qa_report
    if data.get("engine") == "threads_gameplay" and has_output and not loc_summary["needs_rerender"]:
        if raw_status != "approved" or not data.get("approved_video_sha256"):
            review_status = "rendered_review"
    if has_output and loc_summary["needs_rerender"]:
        review_status = "visual_approved" if data.get("engine") == "threads_gameplay" or all(s["has_image"] or s["has_clip"] for s in normalized_scenes) else "script_approved"
    elif has_output and raw_status == "approved" and data.get("approved_video_sha256"):
        if data["approved_video_sha256"] != (effective_qa or {}).get("video_sha256"):
            review_status = "rendered_review"
    elif has_output and raw_status == "draft_script":
        review_status = "rendered_review"
    seo_data = _read_json(work_dir / "vi" / "seo.json") or _read_json(work_dir / "seo.json") or None
    first_comment_text = str(data.get("first_comment_text", (seo_data or {}).get("pinned_comment")) or "").strip()

    return {
        "slug": slug,
        "project": {**data, "scenes": normalized_scenes},
        **({'survival_plan': _read_json(work_dir / 'survival' / 'plan.json')} if meta.get('preset') == 'survival' else {}),
        "review_status": review_status,
        "approved_qa_warning": review_status == "approved" and bool(data.get("approved_qa_warning")),
        "image_review": _read_json(proj_dir / "qa_report.json").get("scenes", {}),
        "content_analysis": content_analysis,
        "hook_candidates": hook_candidates,
        "seo": seo_data,
        "first_comment_text": first_comment_text,
        "primary_lang": primary_lang,
        "style_name": style_name,
        "localizations": enriched_locs,
        "lang_status": loc_summary["lang_status"],
        "overall_qa_status": loc_summary["overall_qa_status"],
        "ready_outputs_count": loc_summary["ready_outputs_count"],
        "needs_rerender": bool(loc_summary.get("needs_rerender")),
        "unspliced_clips_count": int(loc_summary.get("unspliced_clips_count") or 0),
        "voice_presets": VOICE_PRESETS,
        "state": state,
        "image_state": image_state,
        "qa_report": effective_qa,
        "commercial_preview_url": commercial_preview(proj_dir, slug),
        "has_output": has_output,
        "output_url": f"/api/projects/{slug}/media/output.mp4" if output_mp4.is_file() else (
            next((loc_summary["lang_status"][lg]["output_url"] for lg in SUPPORTED_LANGS if loc_summary["lang_status"][lg]["video_ready"]), None)
            or (f"/api/projects/{slug}/media/{versioned_mp4.name}" if versioned_mp4 is not None else None)
        ),
        "total_cost": _compute_total_cost(state),
        "archived": bool(meta.get("archived", False)),
    }


def commercial_preview(folder: Path, slug: str) -> str | None:
    cache = folder / ".build_tmp" / "commercial"
    manifest = cache / "preview.json"
    if not manifest.is_file():
        return None
    entry = _read_json(manifest)
    digest = entry.get("video_sha256", "")
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        return None
    if entry.get("project_sha256") != hashlib.sha256((folder / "project.json").read_bytes()).hexdigest():
        return None
    if not (cache / f"{digest}.mp4").is_file():
        return None
    return f"/api/projects/{slug}/media/.build_tmp/commercial/{digest}.mp4"


VALID_REVIEW_STATUSES = {"draft_script", "script_approved", "images_ready", "visual_approved", "rendered_review", "approved"}


class LintPreviewRequest(BaseModel):
    hook_text: str = ""
    title: str = ""
    first_line: str = ""
    thumb_text: str = ""
    total_words: int = 0
    duration_sec: int = 45


class ReviewStatePatchRequest(BaseModel):
    review_status: str | None = None
    video_sha256: str | None = None
    accept_warning: bool = False
    selected_hook: str | None = None
    title: str | None = None
    description: str | None = None
    first_comment_text: str | None = None


@router.post("/{slug}/lint-preview")
def lint_project_preview(slug: str, body: LintPreviewRequest, request: Request) -> dict[str, Any]:
    paths = _paths(request)
    _project_dir(paths, slug)  # validates slug & traversal safety
    from hook_linter import score_hook
    from script_generator import scene_plan_for_duration
    from title_linter import lint_packaging

    dur = max(15, min(120, int(body.duration_sec or 45)))
    hook_res = score_hook(body.hook_text) if body.hook_text.strip() else None
    title_res = (
        lint_packaging(body.title, first_line=body.first_line or body.hook_text, thumb_text=body.thumb_text)
        if body.title.strip()
        else None
    )
    _, total_min, total_max, _ = scene_plan_for_duration(max(30, min(60, dur)))
    wc = max(0, int(body.total_words or 0))
    return {
        "hook_lint": hook_res,
        "title_lint": title_res,
        "word_budget": {
            "total_words": wc,
            "min_words": total_min,
            "max_words": total_max,
            "ok": wc == 0 or (total_min <= wc <= total_max),
        },
    }


@router.post("/{slug}/regenerate-hooks")
def regenerate_project_hooks(slug: str, request: Request) -> dict[str, Any]:
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail="Project not found")

    from error_translator import translate_error
    from script_generator import regenerate_hook_candidates

    data = _read_json(proj_path)
    try:
        result = regenerate_hook_candidates(data)
    except Exception as exc:
        tr = translate_error(str(exc))
        raise HTTPException(
            status_code=503,
            detail=f"{tr['user_message_vi']} {tr['suggested_action']}",
        ) from exc

    data["hook_candidates"] = result["hook_candidates"]
    atomic_json(proj_path, data)
    return {
        "hook_candidates": result["hook_candidates"],
        "best": result["best"],
        "suggested_title": result["suggested_title"],
        "model": result["model"],
    }


@router.post("/{slug}/generate-seo")
def generate_project_seo(slug: str, request: Request) -> dict[str, Any]:
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail="Project not found")

    from seo_generator import generate_seo

    generate_seo(proj_path, lang="vi")
    return get_project(slug, request)


@router.patch("/{slug}/review-state")
def patch_review_state(slug: str, body: ReviewStatePatchRequest, request: Request) -> dict[str, Any]:
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail="Project not found")

    if body.review_status is not None and body.review_status not in VALID_REVIEW_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid review_status '{body.review_status}'. Allowed: {sorted(VALID_REVIEW_STATUSES)}",
        )

    data = _read_json(proj_path)
    if data.get("engine") == "threads_gameplay":
        if body.review_status == "approved" and not body.video_sha256:
            raise HTTPException(409, "Duyệt đúng bản dựng Threads sau khi kiểm tra QA.")
        if body.selected_hook:
            raise HTTPException(409, "Sửa bài mở đầu trong Bàn dựng Threads.")
    if body.review_status is not None:
        if body.review_status == "visual_approved" or (body.review_status == "approved" and body.video_sha256 is not None):
            detail = get_project(slug, request)
            if body.review_status == "visual_approved":
                scenes = detail["project"]["scenes"]
                if not scenes or not all(s["has_clip"] if s.get("render_source") == "clip" else s["has_image"] for s in scenes):
                    raise HTTPException(status_code=409, detail="Bổ sung ảnh hoặc clip cho các cảnh còn thiếu.")
            else:
                qa = detail["qa_report"] or {}
                if data.get("pipeline",{}).get("locked_2d") and not (qa.get("az_review") or {}).get("passed"):
                    raise HTTPException(409, "Cần hoàn tất kiểm duyệt AI cho bản MP4 này.")
                if (not detail["has_output"] or detail["needs_rerender"]
                        or qa.get("video_sha256", "") != body.video_sha256
                        or (qa.get("status") != "passed" and not (qa.get("status") == "warning" and body.accept_warning))
                        or (not (qa.get("release_gate") or {}).get("passed", True) and not body.accept_warning)):
                    raise HTTPException(status_code=409, detail="Kiểm tra lại bản dựng và kết quả QA trước khi duyệt.")
                data["approved_video_sha256"] = body.video_sha256
                data["approved_qa_warning"] = qa["status"] == "warning" or not (qa.get("release_gate") or {}).get("passed", True)
        if body.review_status != "approved":
            data.pop("approved_video_sha256", None)
            data.pop("approved_qa_warning", None)
        data["review_status"] = body.review_status

    if body.selected_hook is not None and body.selected_hook.strip():
        new_hook = body.selected_hook.strip()
        from hook_linter import score_hook, update_hook

        scenes = data.get("scenes")
        if isinstance(scenes, list) and scenes:
            first = scenes[0]
            sid = first.get("id") or "scene_01"
            entries = ((data.get("localizations") or {}).get("vi") or {}).get("scenes_text") or {}
            if sid in entries:
                update_hook(entries[sid], new_hook)
                first.update({k: entries[sid][k] for k in ("narration", "subtitle_text", "highlight_words")
                              if k in entries[sid]})
            else:
                update_hook(first, new_hook)

        hs = score_hook(new_hook)
        gm = data.setdefault("generation_meta", {})
        if isinstance(gm, dict):
            gm["hook_score"] = {
                "score": hs["score"],
                "passed": hs["passed"],
                "issues": hs["issues"],
            }

    if body.title is not None and body.title.strip():
        clean_title = body.title.strip()[:100]
        data.setdefault("meta", {})["title"] = clean_title
        ensure_localizations(data)
        data["localizations"]["vi"].setdefault("metadata", {})["title"] = clean_title

    if body.description is not None:
        ensure_localizations(data)
        data["localizations"]["vi"].setdefault("metadata", {})["description"] = body.description.strip()

    if body.first_comment_text is not None:
        data["first_comment_text"] = body.first_comment_text.strip()[:500]

    atomic_json(proj_path, data)

    # Sync SEO json cache if present so RenderReviewPanel & publish flow stay consistent
    for rel in (".build_tmp/vi/seo.json", ".build_tmp/seo.json"):
        seo_path = proj_dir / rel
        if seo_path.is_file():
            seo = _read_json(seo_path)
            if body.title is not None and body.title.strip():
                seo["selected_title"] = body.title.strip()[:100]
            if body.description is not None:
                seo["description"] = body.description.strip()
            if body.first_comment_text is not None:
                seo["pinned_comment"] = body.first_comment_text.strip()[:500]
            atomic_json(seo_path, seo)

    return get_project(slug, request)


@router.patch("/{slug}/meta")
def patch_project_meta(slug: str, body: ProjectMetaPatchRequest, request: Request) -> dict[str, Any]:
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail="Project not found")

    data = _read_json(proj_path)
    meta = data.setdefault("meta", {})
    if body.title is not None and body.title.strip():
        meta["title"] = body.title.strip()[:120]
    if body.style_name is not None:
        cleaned_style = safe_name(body.style_name) if body.style_name.strip() else ""
        if cleaned_style:
            data["style_ref"] = cleaned_style
            meta["style"] = cleaned_style
    if body.category is not None:
        meta["category"] = body.category.strip()
    if body.niche is not None:
        meta["niche"] = body.niche.strip()
    if body.archived is not None:
        meta["archived"] = bool(body.archived)

    atomic_json(proj_path, data)
    return {
        "slug": slug,
        "meta": meta,
        "style_ref": data.get("style_ref"),
        "style_name": data.get("style_ref") or meta.get("style"),
        "archived": bool(meta.get("archived", False)),
    }


@router.get("/{slug}/prompts-export")
def export_project_prompts(
    slug: str,
    request: Request,
    only_missing: bool = Query(default=False),
) -> PlainTextResponse:
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    if not (proj_dir / "project.json").is_file():
        raise HTTPException(status_code=404, detail="Project not found")
    lines = _format_prompts_txt(slug, proj_dir, only_missing=only_missing)
    content = "\n".join(lines).strip() + ("\n" if lines else "# All scenes already have images.\n")
    return PlainTextResponse(
        content=content,
        headers={"Content-Disposition": f'attachment; filename="{slug}_prompts.txt"'},
    )


@router.get("/{slug}/flow-images-zip")
def export_project_flow_images_zip(
    slug: str,
    request: Request,
    only_hero: bool = Query(default=True),
    only_missing: bool = Query(default=False),
) -> Response:
    import io
    import zipfile

    paths = _paths(request)
    try:
        clean = safe_slug(slug)
        proj_dir = safe_resolve(paths.projects_dir, clean)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail=f"Project '{clean}' not found")

    data = _read_json(proj_path)
    scenes = data.get("scenes", []) if isinstance(data.get("scenes"), list) else []
    scenes_dir = proj_dir / "scenes"
    selected: list[tuple[str, Path]] = []
    for idx, sc in enumerate(scenes, 1):
        sid = str(sc.get("id") or f"scene_{idx:02d}")
        visual = sc.get("visual") if isinstance(sc.get("visual"), dict) else {}
        is_hero = bool(sc.get("animate") or visual.get("mode") == "i2v")
        if only_hero and not is_hero:
            continue
        if only_missing and _find_scene_clip(scenes_dir, sc, sid):
            continue
        img = _find_scene_image(scenes_dir, sc, sid)
        if img is not None and img.is_file():
            selected.append((sid, img))
    if not selected:
        raise HTTPException(status_code=404, detail="Chưa có ảnh nào để tải gói ZIP.")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as zf:
        for sid, img in selected:
            scene_idx = next(
                (i for i, sc in enumerate(scenes, 1) if str(sc.get("id") or f"scene_{i:02d}") == sid),
                1,
            )
            zf.write(img, arcname=f"canh{scene_idx}{img.suffix.lower()}")
    suffix = "hero" if only_hero else "all"
    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{clean}_flow_images_{suffix}.zip"'},
    )


@router.get("/{slug}/flow-export")
def export_project_flow_prompts(
    slug: str,
    request: Request,
    only_hero: bool = Query(default=False),
    only_missing: bool = Query(default=False),
    format: str = Query(default="txt", pattern="^(txt|json)$"),
):
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail="Project not found")

    data = _read_json(proj_path)
    meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
    title = str(meta.get("title") or slug)
    motion_mode = str(meta.get("motion_mode") or "hybrid")
    profiles = data.get("character_profiles") if isinstance(data.get("character_profiles"), dict) else {}
    scenes = data.get("scenes") if isinstance(data.get("scenes"), list) else []

    from script_generator import ensure_vertical_flow_prompt

    selected: list[dict[str, Any]] = []
    for i, sc in enumerate(scenes, 1):
        sid = str(sc.get("id") or f"scene_{i:02d}")
        visual = sc.get("visual") if isinstance(sc.get("visual"), dict) else {}
        is_hero = bool(sc.get("animate") or visual.get("mode") == "i2v")
        if only_hero and not is_hero:
            continue
        if only_missing and _find_scene_clip(proj_dir / "scenes", sc, sid):
            continue
        selected.append(
            {
                "id": sid,
                "index": i,
                "beat": str(sc.get("beat") or sc.get("phase") or ""),
                "is_hero": is_hero,
                "hero_reason": str(sc.get("hero_reason") or ("Ưu tiên chuyển động" if is_hero else "")),
                "narration": str(sc.get("narration") or ""),
                "image_prompt": str(sc.get("image_prompt") or ""),
                "video_prompt": ensure_vertical_flow_prompt(
                    str(sc.get("video_prompt") or visual.get("motion_prompt") or "")
                ),
            }
        )

    if format == "json":
        return JSONResponse(
            {
                "slug": slug,
                "title": title,
                "motion_mode": motion_mode,
                "character_profiles": profiles,
                "scenes": selected,
            }
        )

    lines: list[str] = [
        f"GOOGLE FLOW PROMPT PACK — {title}",
        f"Dự án: {slug} | Skill: {data.get('director_skill') or 'Tự chọn theo chủ đề'}",
        f"Số cảnh xuất: {len(selected)}" + (" (chỉ cảnh ưu tiên)" if only_hero else ""),
        "",
        "=== HỒ SƠ NHÂN VẬT NHẤT QUÁN ===",
    ]
    if profiles:
        for pid, prof in profiles.items():
            if not isinstance(prof, dict):
                continue
            label = prof.get("name") or pid
            role = f" [{prof['role']}]" if prof.get("role") else ""
            desc = "; ".join(
                str(prof.get(k) or "").strip()
                for k in ("appearance", "hair", "outfit", "accessories", "proportions")
                if str(prof.get(k) or "").strip()
            )
            lines.append(f"- {label}{role}: {desc}")
    else:
        lines.append("- (Không có hồ sơ nhân vật cố định)")

    lines.append("")
    lines.append("=== DANH SÁCH CẢNH (9:16 VERTICAL) ===")
    for item in selected:
        tag = f" [CẢNH ƯU TIÊN - {item['hero_reason']}]" if item["is_hero"] else " [Ảnh tĩnh + Ken Burns]"
        lines.append(f"\n--- Cảnh {item['index']:02d} ({item['id']}){tag} ---")
        lines.append(f"Lời thoại (VI): {item['narration']}")
        lines.append(f"IMAGE PROMPT (9:16): {item['image_prompt']}")
        lines.append(f"VIDEO PROMPT (Flow/Veo): {item['video_prompt']}")

    filename = f"{slug}_flow_{'hero' if only_hero else 'all'}.txt"
    return PlainTextResponse(
        content="\n".join(lines).strip() + "\n",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _invalidate_scene_clip_cache(proj_dir: Path, data: dict[str, Any], scene_id: str) -> None:
    scenes = data.get("scenes", []) if isinstance(data.get("scenes"), list) else []
    for idx, sc in enumerate(scenes):
        sid = str(sc.get("id") or f"scene_{idx + 1:02d}")
        if sid == scene_id:
            for base in (proj_dir / ".build_tmp", proj_dir / ".build_tmp" / "vi"):
                (base / f"clip_{idx:02d}.json").unlink(missing_ok=True)
            break


def _strip_vi_accents(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in norm if not unicodedata.combining(ch)).replace("đ", "d").replace("Đ", "D")


def _guess_scene_id_by_name(filename: str, valid_ids: list[str]) -> str | None:
    """Match simple Vietnamese/English names (canh1, cảnh 2, scene_03, clip-4, c5, 01) without matching timestamps."""
    stem = _strip_vi_accents(Path(filename).stem).lower().strip()
    if not stem:
        return None
    valid_set = set(valid_ids)
    if stem in valid_set:
        return stem
    m = re.match(r"^(?:canh|scene|clip|vid|video|c)[\s._-]*0*(\d+)(?:[\s._-].*)?$", stem)
    if not m:
        m = re.match(r"^0*(\d+)$", stem)
    if m:
        num = int(m.group(1))
        cand = f"scene_{num:02d}"
        if cand in valid_set:
            return cand
        if 1 <= num <= len(valid_ids):
            return valid_ids[num - 1]
    return None


def _extract_first_frame_image(video_path: Path):
    """Extract first frame via ffmpeg pipe (zero leftover temp files) as a PIL RGB Image."""
    from PIL import Image
    from render_short import find_binary

    try:
        ffmpeg_bin = find_binary("ffmpeg")
    except FileNotFoundError:
        return None
    for ss in ("0.1", "0.0"):
        try:
            proc = subprocess.run(
                [
                    ffmpeg_bin,
                    "-v",
                    "error",
                    "-ss",
                    ss,
                    "-i",
                    str(video_path),
                    "-frames:v",
                    "1",
                    "-f",
                    "image2pipe",
                    "-vcodec",
                    "png",
                    "pipe:1",
                ],
                capture_output=True,
                timeout=12,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout:
                return Image.open(io.BytesIO(proc.stdout)).convert("RGB")
        except Exception:
            continue
    return None


def _img_vector(img, size: tuple[int, int] = (24, 42)) -> list[float]:
    small = img.resize(size)
    raw = small.tobytes()
    return [float(b) for b in raw]


def _vec_similarity(a: list[float], b: list[float]) -> float:
    n = min(len(a), len(b))
    if n == 0:
        return 0.0
    mae = sum(abs(a[i] - b[i]) for i in range(n)) / n
    mae_sim = max(0.0, 1.0 - mae / 255.0)
    mean_a = sum(a[:n]) / n
    mean_b = sum(b[:n]) / n
    num = sum((a[i] - mean_a) * (b[i] - mean_b) for i in range(n))
    den_a = math.sqrt(sum((a[i] - mean_a) ** 2 for i in range(n)))
    den_b = math.sqrt(sum((b[i] - mean_b) ** 2 for i in range(n)))
    corr_sim = max(0.0, num / (den_a * den_b)) if (den_a > 1e-6 and den_b > 1e-6) else 0.0
    return 0.55 * mae_sim + 0.45 * corr_sim


def _clip_to_scene_score(clip_img, scene_vec: list[float]) -> float:
    w, h = clip_img.size
    best = _vec_similarity(_img_vector(clip_img), scene_vec)
    # Also check center 9:16 crop in case Flow accidentally exported landscape 16:9.
    if w > h * 1.1:
        crop_w = max(1, int(round(h * 9 / 16)))
        left = max(0, (w - crop_w) // 2)
        cropped = clip_img.crop((left, 0, min(w, left + crop_w), h))
        best = max(best, _vec_similarity(_img_vector(cropped), scene_vec))
    return best


def _thumb_data_uri(img) -> str:
    from PIL import ImageOps

    thumb = ImageOps.fit(img, (90, 160))
    buf = io.BytesIO()
    thumb.save(buf, format="JPEG", quality=72)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _match_clips_to_scenes(
    clip_items: list[tuple[str, Path]],
    scenes: list[dict[str, Any]],
    scenes_dir: Path,
) -> list[dict[str, Any]]:
    """Priority: (1) canh1/scene_01 filename match, (2) 1-1 greedy first-frame visual match ($0 AI)."""
    from PIL import Image

    valid_ids = [str(sc.get("id") or f"scene_{i:02d}") for i, sc in enumerate(scenes, 1)]
    id_to_idx = {sid: i for i, sid in enumerate(valid_ids, 1)}

    results: list[dict[str, Any]] = [
        {
            "index": idx,
            "filename": fname,
            "scene_id": None,
            "scene_index": None,
            "confidence": 0,
            "method": "unmatched",
            "thumbnail_url": "",
            "reason": "Chưa nhận diện được cảnh — hãy chọn tay",
        }
        for idx, (fname, _p) in enumerate(clip_items)
    ]

    claimed_scenes: set[str] = set()
    unmatched_idxs: list[int] = []
    clip_imgs: dict[int, Any] = {}

    for idx, (fname, path) in enumerate(clip_items):
        img = _extract_first_frame_image(path)
        if img is not None:
            clip_imgs[idx] = img
            results[idx]["thumbnail_url"] = _thumb_data_uri(img)

        by_name = _guess_scene_id_by_name(fname, valid_ids)
        if by_name and by_name not in claimed_scenes:
            claimed_scenes.add(by_name)
            s_idx = id_to_idx[by_name]
            results[idx].update(
                {
                    "scene_id": by_name,
                    "scene_index": s_idx,
                    "confidence": 100,
                    "method": "filename",
                    "reason": f"Khớp tên file với Cảnh {s_idx}",
                }
            )
        else:
            unmatched_idxs.append(idx)

    if not unmatched_idxs:
        return results

    scene_vecs: dict[str, list[float]] = {}
    for i, sc in enumerate(scenes, 1):
        sid = str(sc.get("id") or f"scene_{i:02d}")
        img_path = _find_scene_image(scenes_dir, sc, sid)
        if img_path is not None and img_path.is_file():
            try:
                with Image.open(img_path) as simg:
                    scene_vecs[sid] = _img_vector(simg.convert("RGB"))
            except Exception:
                continue

    if not scene_vecs:
        return results

    pairs: list[tuple[float, int, str]] = []
    for idx in unmatched_idxs:
        cimg = clip_imgs.get(idx)
        if cimg is None:
            continue
        for sid, svec in scene_vecs.items():
            pairs.append((_clip_to_scene_score(cimg, svec), idx, sid))
    pairs.sort(key=lambda t: t[0], reverse=True)

    assigned_clips: set[int] = set()
    # First pass: unique 1-1 assignment favoring unclaimed scenes.
    for score, idx, sid in pairs:
        if idx in assigned_clips or sid in claimed_scenes:
            continue
        assigned_clips.add(idx)
        claimed_scenes.add(sid)
        pct = max(0, min(99, int(round(score * 100))))
        s_idx = id_to_idx[sid]
        results[idx].update(
            {
                "scene_id": sid,
                "scene_index": s_idx,
                "confidence": pct,
                "method": "visual",
                "reason": f"Khớp frame đầu với Cảnh {s_idx} ({pct}%)" if pct >= 80 else f"Gần nhất Cảnh {s_idx} ({pct}%) — cần kiểm tra",
            }
        )

    # Second pass: if more clips than unclaimed scenes, fall back to highest-scoring scene.
    for score, idx, sid in pairs:
        if idx in assigned_clips:
            continue
        assigned_clips.add(idx)
        pct = max(0, min(99, int(round(score * 100))))
        s_idx = id_to_idx[sid]
        results[idx].update(
            {
                "scene_id": sid,
                "scene_index": s_idx,
                "confidence": pct,
                "method": "visual",
                "reason": f"Gần nhất Cảnh {s_idx} ({pct}%) — cần kiểm tra",
            }
        )
    return results


@router.post("/{slug}/scenes/match-clips-preview")
async def match_scene_clips_preview(
    slug: str,
    request: Request,
    files: list[UploadFile] = File(...),
) -> dict[str, Any]:
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail="Project not found")

    data = _read_json(proj_path)
    scenes = data.get("scenes", []) if isinstance(data.get("scenes"), list) else []
    scenes_dir = proj_dir / "scenes"

    with tempfile.TemporaryDirectory(prefix="tuanmeo_match_") as tmp_dir:
        tmp_root = Path(tmp_dir)
        clip_items: list[tuple[str, Path]] = []
        for idx, up in enumerate(files):
            fname = Path(up.filename or f"clip_{idx + 1}.mp4").name
            ext = Path(fname).suffix.lower() or ".mp4"
            content = await up.read()
            tmp_path = tmp_root / f"c_{idx:03d}{ext}"
            if content and len(content) <= MAX_CLIP_UPLOAD_BYTES and ext in VIDEO_EXTS:
                tmp_path.write_bytes(content)
            clip_items.append((fname, tmp_path))
        matches = _match_clips_to_scenes(clip_items, scenes, scenes_dir)

    return {"slug": slug, "matches": matches}


@router.post("/{slug}/scenes/upload-clips-batch")
async def upload_scene_clips_batch(
    slug: str,
    request: Request,
    files: list[UploadFile] = File(...),
    target_scene_ids: str | None = Form(default=None),
) -> dict[str, Any]:
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail="Project not found")

    data = _read_json(proj_path)
    scenes = data.get("scenes", []) if isinstance(data.get("scenes"), list) else []
    valid_ids = [sc.get("id") or f"scene_{i:02d}" for i, sc in enumerate(scenes, 1)]
    valid_set = set(valid_ids)
    scenes_dir = proj_dir / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)

    explicit_targets: list[str] = []
    if target_scene_ids and target_scene_ids.strip():
        raw_t = target_scene_ids.strip()
        try:
            parsed = json.loads(raw_t)
            if isinstance(parsed, list):
                explicit_targets = [str(x).strip() for x in parsed]
            else:
                explicit_targets = [raw_t]
        except json.JSONDecodeError:
            explicit_targets = [x.strip() for x in raw_t.split(",") if x.strip()]

    matched: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []

    with tempfile.TemporaryDirectory(prefix="tuanmeo_upload_batch_") as tmp_dir:
        tmp_root = Path(tmp_dir)
        staged: list[tuple[int, str, str, Path]] = []
        for idx, up in enumerate(files):
            fname = Path(up.filename or "").name
            ext = Path(fname).suffix.lower()
            if ext not in VIDEO_EXTS:
                skipped.append({"filename": fname, "reason": f"Định dạng video không hỗ trợ: {ext or 'none'}"})
                continue
            content = await up.read()
            if not content:
                skipped.append({"filename": fname, "reason": "File clip bị rỗng"})
                continue
            if len(content) > MAX_CLIP_UPLOAD_BYTES:
                skipped.append({"filename": fname, "reason": "File vượt quá giới hạn 150MB"})
                continue
            tmp_path = tmp_root / f"up_{idx:03d}{ext}"
            tmp_path.write_bytes(content)
            staged.append((idx, fname, ext, tmp_path))

        auto_map: dict[int, str | None] = {}
        if not explicit_targets and staged:
            auto_results = _match_clips_to_scenes([(f, p) for (_i, f, _e, p) in staged], scenes, scenes_dir)
            for s_pos, (orig_idx, _f, _e, _p) in enumerate(staged):
                auto_map[orig_idx] = auto_results[s_pos].get("scene_id")

        for idx, fname, ext, tmp_path in staged:
            target_sid: str | None = None
            if explicit_targets:
                if idx >= len(explicit_targets):
                    skipped.append({"filename": fname, "reason": "Không có cảnh tương ứng trong danh sách chọn"})
                    continue
                cand_raw = explicit_targets[idx]
                try:
                    cand_clean = safe_name(cand_raw)
                except ValueError:
                    skipped.append({"filename": fname, "reason": f"Mã cảnh không hợp lệ: {cand_raw}"})
                    continue
                if cand_clean not in valid_set:
                    skipped.append({"filename": fname, "reason": f"Không tìm thấy cảnh '{cand_clean}'"})
                    continue
                target_sid = cand_clean
            else:
                target_sid = auto_map.get(idx)

            if not target_sid:
                skipped.append({"filename": fname, "reason": "Không tự khớp được tên file hoặc ảnh đầu với cảnh nào"})
                continue

            target = safe_resolve(scenes_dir, f"{target_sid}{ext}")
            pending = target.with_name(f".{target_sid}.upload.part{ext}")
            try:
                shutil.copy2(tmp_path, pending)
                clip_err = inspect_video_clip_error(pending)
                if clip_err:
                    pending.unlink(missing_ok=True)
                    skipped.append({"filename": fname, "reason": clip_err})
                    continue
                # Remove any old clip with a different extension for this scene_id
                for old_ext in VIDEO_EXTS:
                    if old_ext != ext:
                        old_p = scenes_dir / f"{target_sid}{old_ext}"
                        if old_p.is_file():
                            old_p.unlink(missing_ok=True)
                from phase2_common import safe_replace_file

                safe_replace_file(pending, target)
                _invalidate_scene_clip_cache(proj_dir, data, target_sid)
                for sc_i, sc in enumerate(scenes, 1):
                    sid = str(sc.get("id") or f"scene_{sc_i:02d}")
                    if sid == target_sid:
                        vis = sc.setdefault("visual", {})
                        if vis.get("mode") != "i2v" or not sc.get("animate"):
                            vis["mode"] = "i2v"
                            sc["animate"] = True
                            atomic_json(proj_path, data)
                        break
                matched.append(
                    {
                        "filename": fname,
                        "scene_id": target_sid,
                        "clip_url": f"/api/projects/{slug}/media/scenes/{target.name}",
                    }
                )
            except Exception as exc:
                pending.unlink(missing_ok=True)
                skipped.append({"filename": fname, "reason": f"Lỗi kiểm tra clip: {exc}"})

    return {
        "slug": slug,
        "total_uploaded": len(matched),
        "matched": matched,
        "skipped": skipped,
    }


@router.delete("/{slug}/scenes/{scene_id}/clip")
def delete_scene_clip(slug: str, scene_id: str, request: Request) -> dict[str, Any]:
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    if not (proj_dir / "project.json").is_file():
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        clean_scene = safe_name(scene_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    scenes_dir = proj_dir / "scenes"
    removed = False
    for ext in VIDEO_EXTS:
        candidate = safe_resolve(scenes_dir, f"{clean_scene}{ext}")
        if candidate.is_file():
            candidate.unlink()
            removed = True
    if removed:
        data = _read_json(proj_dir / "project.json")
        _invalidate_scene_clip_cache(proj_dir, data, clean_scene)
    return {"ok": True, "scene_id": clean_scene, "removed": removed}


@router.post("/{slug}/scenes/upload-images-batch")
async def upload_scene_images_batch(
    slug: str,
    request: Request,
    files: list[UploadFile] = File(...),
) -> dict[str, Any]:
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail="Project not found")

    data = _read_json(proj_path)
    scenes = data.get("scenes", []) if isinstance(data.get("scenes"), list) else []
    valid_ids = [sc.get("id") or f"scene_{i:02d}" for i, sc in enumerate(scenes, 1)]
    valid_set = set(valid_ids)
    scenes_dir = proj_dir / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)

    matched: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []

    for up in files:
        fname = Path(up.filename or "").name
        ext = Path(fname).suffix.lower()
        if ext not in IMAGE_EXTS:
            skipped.append({"filename": fname, "reason": f"Unsupported image extension: {ext or 'none'}"})
            continue

        stem = Path(fname).stem
        target_sid: str | None = None
        if stem in valid_set:
            target_sid = stem
        else:
            m = re.search(r"(\d+)", stem)
            if m:
                idx = int(m.group(1))
                cand = f"scene_{idx:02d}"
                if cand in valid_set:
                    target_sid = cand
                elif 1 <= idx <= len(valid_ids):
                    target_sid = valid_ids[idx - 1]

        if not target_sid:
            skipped.append({"filename": fname, "reason": "Could not match filename to any scene_XX"})
            continue

        content = await up.read()
        if not content:
            skipped.append({"filename": fname, "reason": "Empty file"})
            continue
        if len(content) > MAX_IMAGE_UPLOAD_BYTES:
            skipped.append({"filename": fname, "reason": "File exceeds 20MB limit"})
            continue

        target_path = safe_resolve(scenes_dir, f"{target_sid}.png")
        try:
            install_image(content, target_path)
            matched.append(
                {
                    "filename": fname,
                    "scene_id": target_sid,
                    "image_url": f"/api/projects/{slug}/media/scenes/{target_path.name}",
                }
            )
        except Exception as exc:
            skipped.append({"filename": fname, "reason": f"Invalid image: {exc}"})

    return {
        "slug": slug,
        "total_uploaded": len(matched),
        "matched": matched,
        "skipped": skipped,
    }


@router.post("/{slug}/scenes/{scene_id}/voice")
async def upload_scene_voice(slug: str, scene_id: str, request: Request, file: UploadFile = File(...)):
    from hashlib import sha256
    from render_short import find_binary, probe_stream, render_lock
    from shots import is_local

    root = _project_dir(_paths(request), slug)
    project_file = root / "project.json"
    content = await file.read(MAX_IMAGE_UPLOAD_BYTES + 1)
    ext = Path(file.filename or "").suffix.lower()
    if not content or len(content) > MAX_IMAGE_UPLOAD_BYTES or ext not in {".wav", ".mp3", ".ogg", ".m4a"}:
        raise HTTPException(422, "Chọn tệp lời thoại WAV, MP3, OGG hoặc M4A tối đa 20 MB.")
    name = "voice_" + sha256(content).hexdigest() + ext
    try:
        with render_lock(root):
            data = _read_json(project_file)
            scene = next((s for s in data.get("scenes", []) if s.get("id") == scene_id), None)
            if not scene or not is_local(data):
                raise HTTPException(404, "Không tìm thấy cảnh 2D local.")
            folder = root / "audio"
            folder.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                staged = Path(tmp) / name
                staged.write_bytes(content)
                probe_stream(find_binary("ffprobe"), staged, "a")
                os.replace(staged, folder / name)
            scene["voice_file"] = name
            ensure_localizations(data)
            data["localizations"]["vi"]["scenes_text"][scene_id]["voice_file"] = name
            atomic_json(project_file, data)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise HTTPException(422, "Không đọc được tệp âm thanh.") from exc
    return {"voice_file": name}


@router.post("/{slug}/scenes/{scene_id}/shot-image")
async def upload_shot_image(slug: str, scene_id: str, request: Request, file: UploadFile = File(...)):
    from hashlib import sha256
    from render_short import render_lock
    root = _project_dir(_paths(request), slug)
    data = _read_json(root / "project.json")
    if not any(s.get("id") == scene_id for s in data.get("scenes", [])):
        raise HTTPException(404, "Không tìm thấy cảnh.")
    content = await file.read(MAX_IMAGE_UPLOAD_BYTES + 1)
    if not content or len(content) > MAX_IMAGE_UPLOAD_BYTES:
        raise HTTPException(422, "Chọn ảnh có dung lượng tối đa 20 MB.")
    name = f"shot_{sha256(content).hexdigest()}.png"
    destination = safe_resolve(root, "scenes", name)
    try:
        with render_lock(root):
            if not destination.is_file():
                install_image(content, destination)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise HTTPException(422, "Không đọc được ảnh 2D.") from exc
    return {"image": name, "url": f"/api/projects/{slug}/media/scenes/{name}"}


@router.patch("/{slug}/localization")
def patch_localization(slug: str, body: LocalizationPatchRequest, request: Request) -> dict[str, Any]:
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail="Project not found")

    data = _read_json(proj_path)
    ensure_localizations(data)

    if body.bilingual_enabled is not None:
        data["localizations"]["vi"]["enabled"] = True

    if body.lang == "vi":
        block = data["localizations"]["vi"]
        if body.bgm_volume_db is not None:
            data.setdefault("audio", {})["bgm_volume_db"] = body.bgm_volume_db
        if body.enabled is not None:
            block["enabled"] = bool(body.enabled)
        if body.voice is not None and body.voice.strip():
            block["voice"] = body.voice.strip()
        if body.voiceRate is not None and body.voiceRate.strip():
            block["voiceRate"] = body.voiceRate.strip()
        if isinstance(body.metadata, dict):
            meta_block = block.setdefault("metadata", {})
            for k, v in body.metadata.items():
                if k == "title" and isinstance(v, str):
                    meta_block["title"] = v[:100]
                elif k in {"title_options", "description", "tags", "default_language", "publish_at", "timezone"}:
                    meta_block[k] = v

    sync_scenes_text(data)
    sync_primary_to_root(data)
    atomic_json(proj_path, data)
    return {"localizations": data["localizations"]}


@router.post("/{slug}/scenes/{scene_id}/shorts-preview")
def shorts_preview(slug: str, scene_id: str, body: ScenePatchRequest, request: Request):
    from stickman_preview import preview_shorts

    proj_dir = _project_dir(_paths(request), slug)
    project = _read_json(proj_dir / "project.json")
    scene = next((s for i, s in enumerate(project.get("scenes", []), 1)
                  if (s.get("id") or f"scene_{i:02d}") == scene_id), None)
    if scene is None:
        raise HTTPException(404, "Không tìm thấy cảnh.")
    if project.get("render_mode") == "integrated_ai":
        raise HTTPException(409, "Xem trước nhân vật cần chế độ ghép lớp.")
    draft = {**scene, **body.model_dump(exclude_unset=True)}
    try:
        bg = safe_resolve(proj_dir, "scenes", f"{safe_name(scene_id)}_bg.png")
        return preview_shorts(project, draft, bg)
    except (ValueError, TypeError, OSError, OverflowError) as exc:
        raise HTTPException(422, "Kiểm tra dữ liệu nhân vật và ảnh nền của cảnh.") from exc


def _shot_data(scene, folder, slug):
    from phase2_common import digest
    from shots import shot_paths

    shots = scene.get("shots", [])
    result = {"shot_revision": digest(shots)}
    if shots:
        try:
            paths = shot_paths(folder, shots)
        except (ValueError, TypeError, OSError):
            return {**result, "shot_urls": []}
        result["shot_urls"] = [f"/api/projects/{slug}/media/scenes/{p.name}" if p.is_file() else None
                               for p in paths]
    return result


@router.patch("/{slug}/scenes/{scene_id}")
def patch_scene(slug: str, scene_id: str, body: ScenePatchRequest, request: Request):
    from render_short import render_lock
    try:
        with render_lock(_project_dir(_paths(request), slug)):
            return _patch_scene(slug, scene_id, body, request)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc


def _patch_scene(slug: str, scene_id: str, body: ScenePatchRequest, request: Request) -> dict[str, Any]:
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail="Project not found")

    data = _read_json(proj_path)
    scenes = data.get("scenes", [])
    target_scene = None
    for idx, sc in enumerate(scenes, 1):
        sid = sc.get("id") or f"scene_{idx:02d}"
        if sid == scene_id:
            target_scene = sc
            break
    if target_scene is None:
        raise HTTPException(status_code=404, detail=f"Scene '{scene_id}' not found")

    if "voice_profile" in body.model_fields_set:
        if body.voice_profile:
            target_scene["voice_profile"] = body.voice_profile.model_dump()
        elif data.get("meta", {}).get("voice_profile"):
            target_scene["voice_profile"] = None
        else:
            target_scene.pop("voice_profile", None)
    if data.get("meta", {}).get("preset") == "survival":
        from survival import validate
        if body.narration is not None:
            if body.narration.strip() != target_scene['narration'] and target_scene.get('event'):
                target_scene["event"] = ""
            target_scene["narration"] = target_scene["subtitle_text"] = body.narration.strip()
            entry = data.get('localizations', {}).get('vi', {}).get('scenes_text', {}).get(scene_id)
            if entry is not None:
                entry.update(narration=body.narration.strip(), subtitle_text=body.narration.strip())
        if body.active_speaker_id is not None:
            target_scene["active_speaker_id"] = body.active_speaker_id
        if body.motion is not None:
            target_scene["motion"] = body.motion
        if body.survival_action is not None:
            target_scene["action"] = body.survival_action
        if body.survival_detail is not None:
            target_scene["detail"] = body.survival_detail
            target_scene["shot_type"] = "macro_object_only" if body.survival_detail else "medium_scene"
        if body.stickman_overlay is not None:
            target_scene["stickman_overlay"] = body.stickman_overlay
        if body.location_id is not None:
            target_scene["location_id"] = body.location_id
            target_scene['survival_state']['location'] = body.location_id
        try:
            validate(data)
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(422, str(exc)) from exc
        data.pop("approved_video_sha256", None)
        data["review_status"] = "draft_script"
        atomic_json(proj_path, data)
        return get_project(slug, request)
    if body.stage3d is not None:
        if not data.get("pipeline", {}).get("stage3d"):
            raise HTTPException(422, "Cần dự án 3D đa chủ đề.")
        from stage_qa import validate_scene
        try:
            validate_scene(body.stage3d)
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(422, str(exc)) from exc
        if body.narration is not None and not 0 < len(body.narration.strip()) <= 350:
            raise HTTPException(422, "Lời thoại cần từ 1 đến 350 ký tự.")
        target_scene["stage3d"] = body.stage3d
        data["review_status"] = "script_approved"
        data.pop("approved_video_sha256", None)
    if body.action_tracks is not None:
        from stage_2d import validate_tracks
        try:
            validate_tracks(body.action_tracks)
        except (TypeError, ValueError) as exc:
            raise HTTPException(422, str(exc)) from exc
        target_scene["action_tracks"] = body.action_tracks
    if body.location_id is not None:
        target_scene["location_id"] = body.location_id.strip()
    if body.shots is not None:
        from phase2_common import digest
        from shots import shot_paths
        if data.get("engine", "media") != "media" or data.get("render_mode") == "integrated_ai":
            raise HTTPException(422, "Chọn dự án hoạt hình 2D.")
        if body.shot_revision is not None and body.shot_revision != digest(target_scene.get("shots", [])):
            raise HTTPException(409, "Góc quay đã thay đổi. Tải lại cảnh.")
        try:
            from api.routes.library import snapshot
            current = {s["id"]: s for s in target_scene.get("shots", [])}
            for shot in body.shots:
                if shot.get("asset_id"):
                    original = current.get(shot.get("id"), {})
                    if original.get("asset_id") != shot["asset_id"] or original.get("image") != shot.get("image"):
                        snapshot(request, proj_dir, shot)
            images = shot_paths(proj_dir / "scenes", body.shots)
            if any(not p.is_file() for p in images):
                raise ValueError("Thiếu ảnh cho góc quay.")
            if not images and not _find_scene_image(proj_dir / "scenes", target_scene, scene_id):
                raise ValueError("Cần ảnh gốc để trở về một góc.")
        except (TypeError, ValueError, OSError) as exc:
            raise HTTPException(422, str(exc)) from exc
        target_scene["shots"] = body.shots
        body.visual_source = "image"
        body.visual_mode = "camera"

    if data.get("engine") == "threads_gameplay":
        from api.routes.threads import save_threads_project
        from threads_curator import normalize_vi_slang_for_tts

        card = next((c for c in data["cards"] if c.get("id") == scene_id), None)
        if not card:
            raise HTTPException(409, "Mở lại Bàn dựng Threads để đồng bộ thẻ.")
        previous = _read_json(proj_path)
        if body.subtitle_text is not None:
            card["text"] = body.subtitle_text.strip()
        if not card["text"] or len(card["text"]) > 320:
            raise HTTPException(422, "Nội dung thẻ cần từ 1 đến 320 ký tự.")
        if body.narration is not None or body.subtitle_text is not None:
            card["narration"] = normalize_vi_slang_for_tts((body.narration or card["text"]).strip())
        for field in ("pause_after_ms", "sfx"):
            if getattr(body, field) is not None:
                card[field] = getattr(body, field)
        target_scene.update(narration=card["narration"], subtitle_text=card["text"],
                            pause_after_ms=card.get("pause_after_ms", 0), sfx=card.get("sfx", ""))
        loc = data.get("localizations", {}).get("vi", {})
        if scene_id in loc.get("scenes_text", {}):
            loc["scenes_text"][scene_id].update(narration=card["narration"], subtitle_text=card["text"])
        save_threads_project(proj_path, data, previous)
        return {"scene": target_scene}

    from stickman_compositor import resolve_scene_characters

    shot_changed = body.shot_type is not None and body.shot_type != target_scene.get("shot_type")
    editing_actors = (
        body.stickman_overlay is not None or "active_speaker_id" in body.model_fields_set
        or (shot_changed and (target_scene.get("stickman_overlay") or data.get("stickman_cast")))
    )
    before = resolve_scene_characters(data, target_scene) if editing_actors else []
    if idx == 1 and body.narration is not None and body.narration != target_scene.get("narration"):
        from hook_linter import update_hook

        old_subtitle = target_scene.get("subtitle_text")
        if body.subtitle_text is None or body.subtitle_text == old_subtitle:
            update_hook(target_scene, body.narration)
            if body.subtitle_text is not None:
                body.subtitle_text = target_scene.get("subtitle_text")
            if body.highlight_words is None:
                body.highlight_words = target_scene.get("highlight_words")
        if body.subtitle_text is not None:
            target_scene["subtitle_text"] = body.subtitle_text

    if body.lang in SUPPORTED_LANGS:
        ensure_localizations(data)
        entry = data["localizations"][body.lang]["scenes_text"].setdefault(
            scene_id, {"narration": "", "subtitle_text": "", "highlight_words": {}}
        )
        if body.narration is not None:
            entry["narration"] = body.narration
        if body.subtitle_text is not None:
            entry["subtitle_text"] = body.subtitle_text
        if body.highlight_words is not None:
            entry["highlight_words"] = body.highlight_words
        if body.lang == detect_primary_language(data):
            if body.narration is not None:
                target_scene["narration"] = body.narration
            if body.subtitle_text is not None:
                target_scene["subtitle_text"] = body.subtitle_text
            if body.highlight_words is not None:
                target_scene["highlight_words"] = body.highlight_words
        sync_scenes_text(data)
    else:
        if body.narration is not None:
            target_scene["narration"] = body.narration
        if body.subtitle_text is not None:
            target_scene["subtitle_text"] = body.subtitle_text
        if body.highlight_words is not None:
            target_scene["highlight_words"] = body.highlight_words
        if isinstance(data.get("localizations"), dict):
            primary = detect_primary_language(data)
            if primary in data["localizations"]:
                entry = data["localizations"][primary].setdefault("scenes_text", {}).setdefault(
                    scene_id, {"narration": "", "subtitle_text": "", "highlight_words": {}}
                )
                if body.narration is not None:
                    entry["narration"] = body.narration
                if body.subtitle_text is not None:
                    entry["subtitle_text"] = body.subtitle_text
                if body.highlight_words is not None:
                    entry["highlight_words"] = body.highlight_words

    if body.image_prompt is not None:
        target_scene["image_prompt"] = body.image_prompt
    if body.motion is not None:
        target_scene["motion"] = body.motion
    if body.shot_type is not None:
        target_scene["shot_type"] = body.shot_type
    if body.camera_angle is not None:
        target_scene["camera_angle"] = body.camera_angle

    mode = body.visual_mode or body.mode or (body.visual or {}).get("mode")
    motion_prompt = body.motion_prompt
    if motion_prompt is None and isinstance(body.visual, dict) and "motion_prompt" in body.visual:
        motion_prompt = body.visual["motion_prompt"]

    source = body.visual_source or (body.visual or {}).get("source")
    if source is not None:
        if source not in {"auto", "image", "clip"}:
            raise HTTPException(422, "Nguồn cảnh phải là auto, image hoặc clip.")
        target_scene.setdefault("visual", {})["source"] = source
        if source != "auto":
            try:
                scene_media(proj_dir / "scenes", target_scene, idx - 1, check_video=False)
            except (ValueError, OSError) as exc:
                raise HTTPException(409, str(exc)) from exc
    if mode is not None:
        if mode not in {"camera", "i2v"}:
            raise HTTPException(status_code=400, detail="visual.mode must be 'camera' or 'i2v'")
        target_scene.setdefault("visual", {})["mode"] = mode
        target_scene["animate"] = mode == "i2v"
    if motion_prompt is not None:
        target_scene.setdefault("visual", {})["motion_prompt"] = motion_prompt
        target_scene["video_prompt"] = motion_prompt
    if body.stickman_overlay is not None:
        target_scene["stickman_overlay"] = body.stickman_overlay
    if "active_speaker_id" in body.model_fields_set:
        if body.active_speaker_id is None:
            target_scene.pop("active_speaker_id", None)
        else:
            target_scene["active_speaker_id"] = body.active_speaker_id
    if "subtitle_y_ratio" in body.model_fields_set:
        if body.subtitle_y_ratio is None:
            target_scene.pop("subtitle_y_ratio", None)
        else:
            target_scene["subtitle_y_ratio"] = body.subtitle_y_ratio
    if body.scene_style is not None:
        cleaned_ss = body.scene_style.strip()
        if cleaned_ss:
            target_scene["scene_style"] = safe_name(cleaned_ss)
        else:
            target_scene.pop("scene_style", None)
    if body.sfx is not None:
        target_scene["sfx"] = body.sfx.strip()
    if body.sfx_anchors:
        cues = target_scene.get("sfx_cues") or []
        for idx, anchor in body.sfx_anchors.items():
            if not 0 <= idx < len(cues) or not isinstance(cues[idx], dict) or cues[idx].get("type") != "beat":
                raise HTTPException(422, "Mốc âm thanh đã thay đổi. Hãy tải lại cảnh.")
            cues[idx]["anchor_word"] = anchor.strip()
            cues[idx].pop("offset_sec", None)
    if body.pause_after_ms is not None:
        target_scene["pause_after_ms"] = max(0, min(800, int(body.pause_after_ms)))
    if body.voice_direction is not None:
        target_scene["voice_direction"] = body.voice_direction.model_dump()
    if body.reaction_icon is not None:
        ri = body.reaction_icon.strip().lower()
        target_scene["reaction_icon"] = ri if ri in {"none", "question", "exclamation", "bulb", "bolt", "cross", "check"} else "none"
    if body.diagram_type is not None:
        target_scene["diagram_type"] = body.diagram_type.strip().lower()
    if body.diagram_items is not None:
        target_scene["diagram_items"] = [str(x).strip() for x in body.diagram_items if str(x).strip()][:4]
    if body.clip_trim_start is not None:
        target_scene.setdefault("visual", {})["clip_trim_start"] = max(0.0, float(body.clip_trim_start))
    if body.clip_trim_end is not None:
        target_scene.setdefault("visual", {})["clip_trim_end"] = float(body.clip_trim_end) if body.clip_trim_end > 0 else None

    actor_changed = False
    if editing_actors:
        actors = resolve_scene_characters(data, target_scene)
        speaker = target_scene.get("active_speaker_id")
        if target_scene.get("shot_type") == "macro_object_only":
            target_scene.pop("active_speaker_id", None)
        elif speaker and not any(c["id"] == speaker and not c["crowd"] for c in actors):
            raise HTTPException(422, "Người nói phải là nhân vật trong cảnh.")
        actor_changed = before != actors or (shot_changed and bool(actors))
    if any(
        val is not None
        for val in (
            body.shots,
            body.action_tracks,
            body.scene_style,
            body.shot_type,
            body.camera_angle,
            body.pause_after_ms,
            body.reaction_icon,
            body.diagram_type,
            body.diagram_items,
            body.clip_trim_start,
            body.clip_trim_end,
            body.stickman_overlay,
        )
    ) or actor_changed or source is not None or "subtitle_y_ratio" in body.model_fields_set:
        _invalidate_scene_clip_cache(proj_dir, data, scene_id)

    atomic_json(proj_path, data)
    if body.shots is not None:
        from api.routes.library import sync_usage
        sync_usage(request, slug, target_scene)
    if actor_changed and not target_scene.get("shots") and data.get("render_mode") != "integrated_ai" and (proj_dir / "scenes" / f"{scene_id}_bg.png").is_file():
        from image_engine import recomposite_stickman_scene

        recomposite_stickman_scene(proj_path, scene_id)
    return {"scene": target_scene}


@router.post("/{slug}/hooks/preview")
def preview_hook(slug: str, request: Request, hook: str = Body(embed=True, min_length=1, max_length=300)) -> dict:
    from render_short import render_lock, render_project

    root = _project_dir(_paths(request), slug)
    path = root / "project.json"
    if not path.is_file():
        raise HTTPException(404, "Không tìm thấy dự án.")
    try:
        with render_lock(root):
            data = _read_json(path)
            candidates = data.get("hook_candidates") or []
            if not candidates and data.get("scenes"):
                candidates = [data["scenes"][0].get("narration")]
            if not hook.strip() or not any(
                hook == (item.get("hook") if isinstance(item, dict) else item) for item in candidates
            ):
                raise ValueError("Hook đã thay đổi. Hãy tải lại danh sách.")
            output = render_project(path, lang="vi", preview_hook=hook)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"preview_url": f"/api/projects/{slug}/media/{output.relative_to(root).as_posix()}"}


@router.post("/{slug}/preflight")
def check_before_export(slug: str, request: Request) -> dict[str, Any]:
    from render_short import render_lock, render_project

    root = _project_dir(_paths(request), slug)
    if not (root / "project.json").is_file():
        raise HTTPException(404, "Không tìm thấy dự án.")
    try:
        with render_lock(root):
            result = render_project(root / "project.json", lang="vi", review_only=True)
            return _read_json(result)
    except (ValueError, OSError) as exc:
        raise HTTPException(400, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/{slug}/survival/upgrade")
def upgrade_survival(slug: str, request: Request):
    from survival import upgrade
    from render_short import render_lock
    folder = _project_dir(_paths(request),slug)
    try:
        with render_lock(folder):
            upgrade(folder / "project.json")
    except (ValueError, KeyError, RuntimeError) as error:
        raise HTTPException(422,str(error)) from error
    return get_project(slug,request)


@router.post("/{slug}/scenes/{scene_id}/preview")
def preview_scene_endpoint(slug: str, scene_id: str, request: Request,
                           subtitle: str = Query(default="ass", pattern="^(ass|remotion)$")) -> dict[str, Any]:
    import time as _time
    from render_short import render_lock, render_single_scene_preview

    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        clean_scene = safe_name(scene_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        with render_lock(proj_dir):
            data = _read_json(proj_path)
            if data.get("meta",{}).get("preset") == "survival":
                from survival import preview
                span = request.query_params.get("span","scene")
                if span not in ("scene","chapter","hook","ending"):
                    raise ValueError("Phạm vi xem thử không hợp lệ.")
                out_mp4 = preview(proj_path,data,clean_scene,span)
            else:
                out_mp4 = render_single_scene_preview(proj_path, clean_scene, subtitle=subtitle, lang="vi")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Preview render failed: {exc}") from exc

    stamp = int(_time.time() * 1000)
    timeline = _read_json(out_mp4.parent / "preview" / "resolved_timeline.json") if (out_mp4.parent / "preview" / "resolved_timeline.json").is_file() else {}
    timing = next((sc for sc in timeline.get("scenes", []) if sc["id"] == clean_scene), {})
    return {
        "ok": True,
        "scene_id": clean_scene,
        "shot_frames": timing.get("sub_image_frames", []),
        "missing_phrases": timing.get("missing_shot_phrases", []),
        "short_shots": timing.get("short_shots", []),
        "preview_url": f"/api/projects/{slug}/media/.build_tmp/vi/{out_mp4.name}?v={stamp}",
    }


@router.post("/{slug}/scenes/{scene_id}/recomposite")
def recomposite_scene_endpoint(
    slug: str,
    scene_id: str,
    request: Request,
    body: RecompositeSceneRequest | None = None,
) -> dict[str, Any]:
    from image_engine import recomposite_stickman_scene

    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        clean_scene = safe_name(scene_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if body is not None and (body.stickman_overlay is not None or body.stickman_cast is not None):
        data = _read_json(proj_path)
        if body.stickman_cast is not None:
            data["stickman_cast"] = body.stickman_cast
        if body.stickman_overlay is not None:
            for idx, sc in enumerate(data.get("scenes", []), 1):
                sid = sc.get("id") or f"scene_{idx:02d}"
                if sid == clean_scene:
                    sc["stickman_overlay"] = body.stickman_overlay
                    break
            else:
                raise HTTPException(status_code=404, detail=f"Scene '{clean_scene}' not found")
        atomic_json(proj_path, data)

    try:
        recomposite_stickman_scene(proj_path, clean_scene)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "ok": True,
        "scene_id": clean_scene,
        "image_url": f"/api/projects/{slug}/media/scenes/{clean_scene}.png",
    }


@router.post("/{slug}/scenes/{scene_id}/upload-clip")
async def upload_scene_clip(
    slug: str,
    scene_id: str,
    request: Request,
    file: UploadFile = File(...),
) -> dict[str, Any]:
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail="Project not found")

    try:
        clean_scene = safe_name(scene_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    data = _read_json(proj_path)
    valid_ids = {sc.get("id") or f"scene_{i:02d}" for i, sc in enumerate(data.get("scenes", []), 1)}
    if clean_scene not in valid_ids:
        raise HTTPException(status_code=404, detail=f"Scene '{clean_scene}' not found")

    ext = Path(file.filename).suffix.lower() if file.filename else ".mp4"
    if ext not in VIDEO_EXTS:
        raise HTTPException(status_code=400, detail="Only .mp4, .mov, or .webm clips are supported")

    scenes_dir = proj_dir / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)
    target = safe_resolve(scenes_dir, f"{clean_scene}{ext}")
    pending = target.with_name(f".{clean_scene}.upload.part{ext}")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded clip is empty")

    try:
        pending.write_bytes(content)
        clip_err = inspect_video_clip_error(pending)
        if clip_err:
            pending.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail=clip_err)
        for old_ext in VIDEO_EXTS:
            if old_ext != ext:
                old_p = scenes_dir / f"{clean_scene}{old_ext}"
                if old_p.is_file():
                    old_p.unlink(missing_ok=True)
        from phase2_common import safe_replace_file

        safe_replace_file(pending, target)
        _invalidate_scene_clip_cache(proj_dir, data, clean_scene)
        for sc_i, sc in enumerate(data.get("scenes", []), 1):
            sid = str(sc.get("id") or f"scene_{sc_i:02d}")
            if sid == clean_scene:
                vis = sc.setdefault("visual", {})
                if vis.get("mode") != "i2v" or not sc.get("animate"):
                    vis["mode"] = "i2v"
                    sc["animate"] = True
                    atomic_json(proj_path, data)
                break
    except HTTPException:
        raise
    except Exception as exc:
        pending.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Clip validation error: {exc}") from exc

    return {
        "ok": True,
        "scene_id": clean_scene,
        "clip_url": f"/api/projects/{slug}/media/scenes/{target.name}",
    }


@router.post("/{slug}/actions/full-auto")
def trigger_full_auto_action(
    slug: str,
    request: Request,
    body: StageActionRequest | None = None,
) -> dict[str, Any]:
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    if not (proj_dir / "project.json").is_file():
        raise HTTPException(status_code=404, detail="Project not found")
    provider = (body.provider if body and body.provider else "auto")
    if provider not in {"auto", "cloudflare", "pollinations", "aihorde", "gemini"}:
        provider = "auto"
    subtitle = (body.subtitle_renderer if body and body.subtitle_renderer else "ass")
    if _read_json(proj_dir / "project.json").get("meta", {}).get("preset") == "survival":
        try:
            job = request.app.state.job_manager.enqueue_survival(slug, {'slug': slug, 'survival_resume': True}, True, resume=True)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        return {"job": job, "job_id": job["id"], "slug": slug}
    job = request.app.state.job_manager.enqueue(
        kind="full_auto",
        project_slug=slug,
        stage="full_auto",
        params={
            "slug": slug,
            "image_provider": provider,
            "subtitle_renderer": subtitle,
            "lang": "vi",
        },
    )
    return {"job": job, "job_id": job["id"], "slug": slug}


@router.post("/{slug}/actions/{stage}")
def trigger_stage_action(
    slug: str,
    stage: str,
    body: StageActionRequest,
    request: Request,
) -> dict[str, Any]:
    if stage == "localize":
        raise HTTPException(
            status_code=400,
            detail="Tính năng dịch VI ↔ EN đã được gỡ bỏ trong phiên bản thuần Việt.",
        )
    if stage not in {"image", "i2v", "render", "threads_render", "qa"}:
        raise HTTPException(status_code=400, detail=f"Unsupported stage: {stage}")
    if body.lang is not None and body.lang != "vi":
        raise HTTPException(
            status_code=400,
            detail="Phiên bản thuần Việt chỉ hỗ trợ Tiếng Việt ('vi'). Không hỗ trợ 'en' hoặc 'all'.",
        )
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    if not (proj_dir / "project.json").is_file():
        raise HTTPException(status_code=404, detail="Project not found")

    proj_data = _read_json(proj_dir / "project.json")
    if proj_data.get('meta', {}).get('preset') == 'survival' and stage in {'i2v', 'threads_render'}:
        raise HTTPException(422, 'Phim sinh tồn dùng hoạt cảnh 2D trên máy.')
    effective_stage = (
        "threads_render"
        if stage == "render" and proj_data.get("engine") == "threads_gameplay"
        else stage
    )

    if body.scene_id:
        try:
            safe_name(body.scene_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    if body.provider and body.provider not in {"auto", "cloudflare", "pollinations", "aihorde", "gemini", "manual"}:
        raise HTTPException(status_code=400, detail="Invalid provider")

    job = request.app.state.job_manager.enqueue(
        kind="stage",
        project_slug=slug,
        stage=effective_stage,
        params={
            "scene_id": body.scene_id,
            "force": body.force,
            "provider": body.provider,
            "subtitle_renderer": body.subtitle_renderer,
            "lang": "vi" if effective_stage in {"render", "threads_render", "qa"} else body.lang,
        },
    )
    return {"job": job}


@router.get("/{slug}/media/{media_path:path}")
def serve_project_media(slug: str, media_path: str, request: Request) -> FileResponse:
    paths = _paths(request)
    proj_dir = _project_dir(paths, slug)
    if not proj_dir.is_dir():
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        target = safe_resolve(proj_dir, media_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Media file not found")
    media_type, _ = mimetypes.guess_type(str(target))
    # Starlette FileResponse handles HTTP Range requests (206 Partial Content) natively.
    return FileResponse(
        path=target,
        media_type=media_type or "application/octet-stream",
        headers={"Cache-Control": "no-store, must-revalidate"},
    )
