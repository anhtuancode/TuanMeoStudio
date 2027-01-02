"""YouTube OAuth, channel management, AI SEO generation, and publish schedule endpoints."""
from __future__ import annotations

import json
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from api.db import ScheduleConflict
from api.paths import StudioPaths, safe_resolve, safe_slug
from localization import output_paths
from phase2_common import env
from schedule_presets import check_spacing_warning, list_schedule_presets, local_datetime_to_utc_iso
from youtube_publisher import (
    DAILY_QUOTA_LIMIT,
    DAILY_READ_QUOTA_LIMIT,
    DAILY_SEARCH_BUCKET_LIMIT,
    DAILY_UPLOAD_BUCKET_LIMIT,
    PublishError,
    build_auth_url,
    can_schedule,
    encrypt_token,
    exchange_code_for_channel,
    fetch_channel_snippet,
    get_or_create_secret_key,
    pacific_today_str,
    sync_channel_video_statuses,
)

PLACEHOLDER_PATTERNS = [
    (re.compile(r"\[điền_email[^\]]*\]", re.IGNORECASE), "Chân mô tả kênh vẫn còn mẫu email chưa thay ([điền_email...])."),
    (re.compile(r"\[your_email[^\]]*\]", re.IGNORECASE), "Chân mô tả kênh vẫn còn mẫu email chưa thay ([your_email...])."),
    (re.compile(r"\[email[^\]]*\]|<email>", re.IGNORECASE), "Chân mô tả kênh vẫn còn placeholder email chưa thay."),
    (re.compile(r"\b(TODO|FIXME)\b"), "Chân mô tả kênh vẫn còn từ khóa TODO/FIXME chưa hoàn thiện."),
]

router = APIRouter(tags=["youtube"])


class ChannelPatchRequest(BaseModel):
    is_verified_audit: bool | None = None
    default_language: str | None = Field(default=None, pattern="^(|vi)$")
    default_description_footer: str | None = Field(default=None, max_length=4000)
    default_tags: list[str] | None = None
    default_category_id: str | None = Field(default=None, pattern="^[0-9]{1,3}$")


class SeoGenerateRequest(BaseModel):
    lang: str | None = Field(default="vi")


class ScheduleCreateRequest(BaseModel):
    project_slug: str = Field(..., min_length=1)
    channel_id: str = Field(..., min_length=1)
    language: str = Field(default="vi", pattern="^(|vi)$")
    title: str = Field(..., min_length=1, max_length=100)
    description: str = ""
    tags: list[str] = []
    mode: str = Field(default="private_draft", pattern="^(private_draft|unlisted|scheduled|public)$")
    scheduled_at: str | None = None
    timezone: str | None = "Asia/Ho_Chi_Minh"
    allow_qa_override: bool = False
    push_to_youtube_now: bool = False
    first_comment_text: str = ""
    auto_sync_multichannel: bool | None = None
    sync_targets: list[str] | None = None
    tiktok_caption: str = Field(default="", max_length=2200)
    facebook_caption: str = Field(default="", max_length=2200)


class BatchScheduleCreateRequest(BaseModel):
    items: list[ScheduleCreateRequest] = Field(..., min_length=1)
    upload_now: bool = False


class SchedulePatchRequest(BaseModel):
    channel_id: str | None = None
    language: str | None = Field(default=None, pattern="^(|vi)$")
    title: str | None = Field(default=None, max_length=100)
    description: str | None = None
    tags: list[str] | None = None
    mode: str | None = Field(default=None, pattern="^(private_draft|unlisted|scheduled|public)$")
    scheduled_at: str | None = None
    timezone: str | None = "Asia/Ho_Chi_Minh"
    status: str | None = Field(default=None, pattern="^(DRAFT|QUEUED|FAILED)$")
    allow_qa_override: bool | None = None


def _paths(request: Request) -> StudioPaths:
    return request.app.state.paths


def _client_secrets_path(paths: StudioPaths) -> Path:
    raw = env("YOUTUBE_CLIENT_SECRETS_FILE", "client_secret.json")
    p = Path(raw)
    return p if p.is_absolute() else (paths.root / p)


def _redirect_uri() -> str:
    return env("YOUTUBE_REDIRECT_URI", "http://127.0.0.1:8000/api/youtube/callback")


def _channel_config_warnings(ch: dict[str, Any]) -> list[dict[str, str]]:
    footer = str(ch.get("default_description_footer") or "")
    warnings: list[dict[str, str]] = []
    seen: set[str] = set()
    for pat, msg in PLACEHOLDER_PATTERNS:
        m = pat.search(footer)
        if m and msg not in seen:
            seen.add(msg)
            warnings.append(
                {
                    "code": "DESCRIPTION_PLACEHOLDER",
                    "channel_id": str(ch.get("id") or ""),
                    "channel_title": str(ch.get("title") or ""),
                    "match": m.group(0),
                    "message": msg,
                }
            )
    return warnings


def _enrich_channel(ch: dict[str, Any], pt_day: str) -> dict[str, Any]:
    same_day = ch.get("quota_date_pt") == pt_day
    used = int(ch.get("quota_used") or 0) if same_day else 0
    uploads_used = int(ch.get("uploads_used_today") or 0) if same_day else 0
    return {
        **ch,
        "quota_date_pt": pt_day,
        "quota_used": used,
        "quota_limit": DAILY_QUOTA_LIMIT,
        "quota_remaining": max(0, DAILY_QUOTA_LIMIT - used),
        "uploads_used_today": uploads_used,
        "quota_buckets": {
            "uploads_used": uploads_used,
            "uploads_limit": DAILY_UPLOAD_BUCKET_LIMIT,
            "uploads_remaining": max(0, DAILY_UPLOAD_BUCKET_LIMIT - uploads_used),
            "search_limit": DAILY_SEARCH_BUCKET_LIMIT,
            "read_units_used": used,
            "read_units_limit": DAILY_READ_QUOTA_LIMIT,
        },
        "config_warnings": _channel_config_warnings(ch),
        "can_schedule": can_schedule(ch),
    }


@router.get("/api/youtube/channels")
def list_youtube_channels(request: Request) -> dict[str, Any]:
    pt_day = pacific_today_str()
    channels = [_enrich_channel(c, pt_day) for c in request.app.state.db.list_channels()]
    all_warnings = [w for c in channels for w in c.get("config_warnings", [])]
    secrets_exists = _client_secrets_path(_paths(request)).is_file()
    return {
        "channels": channels,
        "config_warnings": all_warnings,
        "oauth_configured": secrets_exists,
        "quota_date_pt": pt_day,
    }


@router.get("/api/youtube/auth-url")
def get_youtube_auth_url(request: Request) -> dict[str, Any]:
    paths = _paths(request)
    state = secrets.token_urlsafe(16)
    code_verifier = secrets.token_urlsafe(48)
    try:
        url, returned_state = build_auth_url(
            _client_secrets_path(paths),
            _redirect_uri(),
            state=state,
            code_verifier=code_verifier,
        )
    except PublishError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    request.app.state.oauth_states.add(returned_state)
    request.app.state.oauth_verifiers[returned_state] = code_verifier
    return {"auth_url": url, "state": returned_state}


@router.get("/api/youtube/callback")
def youtube_oauth_callback(
    request: Request,
    code: str = Query(...),
    state: str | None = Query(default=None),
):
    paths = _paths(request)
    code_verifier = None
    if state:
        if state in request.app.state.oauth_states:
            request.app.state.oauth_states.discard(state)
        code_verifier = request.app.state.oauth_verifiers.pop(state, None)
    try:
        info = exchange_code_for_channel(
            _client_secrets_path(paths),
            _redirect_uri(),
            code,
            code_verifier=code_verifier,
        )
    except Exception as exc:
        print(f"[ERROR] YouTube OAuth callback failed: {exc}", flush=True)
        raise HTTPException(status_code=400, detail=f"YouTube OAuth callback failed: {exc}") from exc

    key = get_or_create_secret_key(paths.env_file)
    encrypted = encrypt_token(info["token_data"], key)
    request.app.state.db.upsert_channel(
        info["channel_id"],
        info["title"],
        encrypted,
        avatar_url=info.get("avatar_url", ""),
    )
    return RedirectResponse(url="/settings?youtube=connected", status_code=302)


@router.patch("/api/youtube/channels/{channel_id}")
def patch_youtube_channel(channel_id: str, body: ChannelPatchRequest, request: Request) -> dict[str, Any]:
    updated = request.app.state.db.update_channel(
        channel_id,
        is_verified_audit=body.is_verified_audit,
        default_language=body.default_language,
        default_description_footer=body.default_description_footer,
        default_tags=body.default_tags,
        default_category_id=body.default_category_id,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Channel not found")
    return {"channel": _enrich_channel(updated, pacific_today_str())}


@router.post("/api/youtube/channels/{channel_id}/sync-profile")
def sync_youtube_channel_profile(channel_id: str, request: Request) -> dict[str, Any]:
    paths = _paths(request)
    ch = request.app.state.db.get_channel(channel_id, include_token=True)
    if not ch:
        raise HTTPException(status_code=404, detail="Channel not found")
    key = get_or_create_secret_key(paths.env_file)
    try:
        info = fetch_channel_snippet(ch, request.app.state.db, secret_key=key)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Không thể lấy thông tin từ YouTube: {exc}") from exc

    request.app.state.db.update_channel(
        channel_id,
        default_description_footer=info["description"],
    )
    if info.get("title") or info.get("avatar_url"):
        refreshed = request.app.state.db.get_channel(channel_id, include_token=True)
        if refreshed:
            request.app.state.db.upsert_channel(
                channel_id,
                info.get("title") or refreshed["title"],
                refreshed["encrypted_token"],
                avatar_url=info.get("avatar_url") or refreshed.get("avatar_url") or "",
            )
    updated = request.app.state.db.get_channel(channel_id, include_token=False)
    return {
        "channel": _enrich_channel(updated, pacific_today_str()),
        "fetched_description": info["description"],
    }


@router.post("/api/youtube/channels/{channel_id}/sync-videos")
def sync_youtube_channel_videos(channel_id: str, request: Request) -> dict[str, Any]:
    paths = _paths(request)
    ch = request.app.state.db.get_channel(channel_id, include_token=False)
    if not ch:
        raise HTTPException(status_code=404, detail="Channel not found")
    key = get_or_create_secret_key(paths.env_file)
    try:
        res = sync_channel_video_statuses(channel_id, request.app.state.db, secret_key=key)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Không thể đồng bộ trạng thái video từ YouTube: {exc}") from exc
    return res


@router.get("/api/youtube/schedule-presets")
def get_schedule_presets(include_secondary: bool = Query(default=True)) -> dict[str, Any]:
    return {"presets": list_schedule_presets(include_secondary=include_secondary)}


@router.delete("/api/youtube/channels/{channel_id}")
def delete_youtube_channel(channel_id: str, request: Request) -> dict[str, Any]:
    ok = request.app.state.db.delete_channel(channel_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Channel not found")
    return {"ok": True}


@router.get("/api/projects/{slug}/seo")
def get_project_seo(
    slug: str,
    request: Request,
    lang: str | None = Query(default="vi"),
) -> dict[str, Any]:
    if lang is not None and lang not in ("", "vi"):
        raise HTTPException(status_code=400, detail="Phiên bản thuần Việt chỉ hỗ trợ SEO Tiếng Việt ('vi').")
    clean_lang = "vi" if lang == "vi" else None
    paths = _paths(request)
    try:
        clean = safe_slug(slug)
        proj_dir = safe_resolve(paths.projects_dir, clean)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not (proj_dir / "project.json").is_file():
        raise HTTPException(status_code=404, detail="Project not found")
    pmap = output_paths(proj_dir, clean_lang)
    seo_path = pmap["seo"]
    if not seo_path.is_file() and clean_lang == "vi":
        seo_path = proj_dir / ".build_tmp" / "seo.json"
    seo = json.loads(seo_path.read_text(encoding="utf-8-sig")) if seo_path.is_file() else None
    thumb = pmap["thumbnail"]
    thumb_rel = ".build_tmp/vi/thumbnail.jpg" if clean_lang == "vi" else ".build_tmp/thumbnail.jpg"
    return {
        "seo": seo,
        "language": clean_lang,
        "thumbnail_url": f"/api/projects/{clean}/media/{thumb_rel}" if thumb.is_file() else None,
    }


@router.post("/api/projects/{slug}/seo-generate")
def generate_project_seo(
    slug: str,
    request: Request,
    lang: str | None = Query(default=None),
    body: SeoGenerateRequest | None = None,
) -> dict[str, Any]:
    effective_lang = (body.lang if body and body.lang else None) or lang or "vi"
    if effective_lang != "vi":
        raise HTTPException(status_code=400, detail="Phiên bản thuần Việt chỉ hỗ trợ SEO Tiếng Việt ('vi').")
    paths = _paths(request)
    try:
        clean = safe_slug(slug)
        proj_dir = safe_resolve(paths.projects_dir, clean)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not (proj_dir / "project.json").is_file():
        raise HTTPException(status_code=404, detail="Project not found")
    job = request.app.state.job_manager.enqueue(
        kind="stage",
        project_slug=clean,
        stage="seo",
        params={"lang": "vi"},
    )
    return {"job": job}


@router.get("/api/publish-schedules")
def list_publish_schedules(
    request: Request,
    project_slug: str | None = None,
    include_skipped: bool = Query(default=True),
    channel_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=5000),
) -> dict[str, Any]:
    schedules = request.app.state.db.list_schedules(
        project_slug=project_slug,
        include_skipped=include_skipped,
        channel_id=channel_id,
        limit=limit,
    )
    return {"schedules": schedules}


def _create_single_schedule(
    body: ScheduleCreateRequest,
    request: Request,
) -> tuple[dict[str, Any], str | None]:
    paths = _paths(request)
    try:
        clean_slug = safe_slug(body.project_slug)
        proj_dir = safe_resolve(paths.projects_dir, clean_slug)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not (proj_dir / "project.json").is_file():
        raise HTTPException(status_code=404, detail="Project not found")

    ch = request.app.state.db.get_channel(body.channel_id, include_token=False)
    if not ch:
        raise HTTPException(status_code=404, detail="YouTube channel not found")

    effective_mode = body.mode
    effective_scheduled_at = body.scheduled_at
    if effective_scheduled_at and effective_mode == "scheduled":
        try:
            effective_scheduled_at = local_datetime_to_utc_iso(effective_scheduled_at, body.timezone)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid scheduled_at/timezone: {exc}") from exc

    if effective_mode != "scheduled":
        effective_scheduled_at = None
    if not can_schedule(ch):
        effective_mode = "private_draft"
        effective_scheduled_at = None

    if effective_mode == "scheduled" and (
        not effective_scheduled_at or datetime.fromisoformat(effective_scheduled_at) <= datetime.now(timezone.utc)
    ):
        raise HTTPException(status_code=400, detail="Chọn giờ đăng trong tương lai.")

    warning = check_spacing_warning(
        request.app.state.db.list_schedules(limit=200),
        body.channel_id,
        effective_scheduled_at,
    )

    project = json.loads((proj_dir / "project.json").read_text(encoding="utf-8-sig"))
    from api.routes.multichannel import distribution_plan

    if project.get("engine") == "threads_gameplay":
        from youtube_publisher import verify_approved_video
        from hashlib import file_digest

        try:
            with (proj_dir / "output_vi.mp4").open("rb") as stream:
                verify_approved_video(proj_dir, project, project.get("approved_video_sha256"), file_digest(stream, "sha256").hexdigest())
        except (PublishError, OSError) as exc:
            raise HTTPException(409, "Dựng và duyệt bản Threads hiện tại trước khi đăng.") from exc
    plan = distribution_plan(body, project, clean_slug, paths.env_file, effective_mode)
    sched = request.app.state.db.create_schedule(
        distribution=plan,
        approved_video_sha256=project.get("approved_video_sha256"),
        project_slug=clean_slug,
        channel_id=body.channel_id,
        language=body.language,
        title=body.title,
        description=body.description,
        tags=body.tags,
        mode=effective_mode,
        scheduled_at=effective_scheduled_at,
        status="DRAFT",
        allow_qa_override=body.allow_qa_override,
        first_comment_text=(body.first_comment_text or "").strip()[:500],
    )
    return sched, warning


def _enqueue_upload(
    request: Request,
    sched: dict[str, Any],
    *,
    auto_sync_multichannel: bool | None = None,
) -> dict[str, Any]:
    try:
        return request.app.state.job_manager.enqueue_publish(
            sched,
            auto_sync_multichannel=auto_sync_multichannel,
        )
    except ScheduleConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/api/youtube/uploads")
def upload_to_youtube(body: ScheduleCreateRequest, request: Request) -> dict[str, Any]:
    """Start one upload immediately. YouTube handles any requested publication time."""
    db = request.app.state.db
    channel = db.get_channel(body.channel_id, include_token=False)
    if not channel or channel["status"] != "ACTIVE":
        raise HTTPException(status_code=409, detail="Kết nối lại kênh YouTube trước khi tải lên.")
    if not can_schedule(channel) and body.mode != "private_draft":
        raise HTTPException(status_code=409, detail="Kênh này chỉ cho phép tải lên ở chế độ riêng tư.")
    sched, warning = _create_single_schedule(body, request)
    try:
        job = _enqueue_upload(request, sched, auto_sync_multichannel=body.auto_sync_multichannel)
    except HTTPException:
        # A competing request already owns this upload. Discard only this unused draft.
        db.delete_schedule(sched["id"])
        raise
    return {"schedule": db.get_schedule(sched["id"]), "job": job, "warning": warning}


@router.post("/api/publish-schedules")
def create_publish_schedule(body: ScheduleCreateRequest, request: Request) -> dict[str, Any]:
    sched, warning = _create_single_schedule(body, request)
    job = None
    if (
        body.push_to_youtube_now
        and sched.get("mode") == "scheduled"
        and sched.get("scheduled_at")
    ):
        job = _enqueue_upload(request, sched, auto_sync_multichannel=body.auto_sync_multichannel)
        sched = request.app.state.db.get_schedule(sched["id"])
    return {"schedule": sched, "warning": warning, "job": job}


@router.post("/api/publish-schedules/batch")
def batch_create_publish_schedules(body: BatchScheduleCreateRequest, request: Request) -> dict[str, Any]:
    """Create (and optionally upload) multiple channel schedules with partial success."""
    results: list[dict[str, Any]] = []
    succeeded = 0
    failed = 0
    for item in body.items:
        try:
            sched, warning = _create_single_schedule(item, request)
            job = None
            if body.upload_now:
                job = _enqueue_upload(request, sched)
                sched = request.app.state.db.get_schedule(sched["id"])
            results.append(
                {
                    "ok": True,
                    "channel_id": item.channel_id,
                    "language": item.language,
                    "schedule": sched,
                    "job": job,
                    "warning": warning,
                    "error": None,
                }
            )
            succeeded += 1
        except HTTPException as exc:
            failed += 1
            results.append(
                {
                    "ok": False,
                    "channel_id": item.channel_id,
                    "language": item.language,
                    "schedule": None,
                    "job": None,
                    "warning": None,
                    "error": str(exc.detail),
                }
            )
        except Exception as exc:
            failed += 1
            results.append(
                {
                    "ok": False,
                    "channel_id": item.channel_id,
                    "language": item.language,
                    "schedule": None,
                    "job": None,
                    "warning": None,
                    "error": str(exc),
                }
            )
    return {"results": results, "succeeded": succeeded, "failed": failed}


@router.get("/api/publish-schedules/{schedule_id}")
def get_publish_schedule(schedule_id: str, request: Request) -> dict[str, Any]:
    sched = request.app.state.db.get_schedule(schedule_id)
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found")
    if (
        sched.get("status") == "SKIPPED_DUPLICATE"
        and not sched.get("youtube_video_id")
        and sched.get("duplicate_of_schedule_id")
    ):
        orig = request.app.state.db.get_schedule(str(sched["duplicate_of_schedule_id"]))
        if orig and orig.get("youtube_video_id"):
            sched = {**sched, "youtube_video_id": orig["youtube_video_id"]}
    return {"schedule": sched}


@router.patch("/api/publish-schedules/{schedule_id}")
def patch_publish_schedule(schedule_id: str, body: SchedulePatchRequest, request: Request) -> dict[str, Any]:
    existing = request.app.state.db.get_schedule(schedule_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Schedule not found")
    updates = {k: v for k, v in body.model_dump().items() if v is not None and k != "timezone"}
    if existing["status"] not in {"DRAFT", "QUEUED", "FAILED"} or existing.get("idempotency_key"):
        raise HTTPException(status_code=409, detail="Lịch đang xử lý hoặc đã đăng.")
    if updates.get("scheduled_at"):
        try:
            updates["scheduled_at"] = local_datetime_to_utc_iso(updates["scheduled_at"], body.timezone)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid scheduled_at/timezone: {exc}") from exc
    db = request.app.state.db
    channel = db.get_channel(updates.get("channel_id", existing["channel_id"]), include_token=False)
    if not channel:
        raise HTTPException(status_code=404, detail="YouTube channel not found")
    if not can_schedule(channel):
        updates.update(mode="private_draft", scheduled_at=None, status="DRAFT")
    elif updates.get("mode", existing["mode"]) == "scheduled":
        when = updates.get("scheduled_at", existing["scheduled_at"])
        if not when or datetime.fromisoformat(when) <= datetime.now(timezone.utc):
            raise HTTPException(status_code=400, detail="Chọn giờ đăng trong tương lai.")
    if updates.get("mode") == "private_draft":
        updates["distribution"] = {}
    updated = db.update_schedule(schedule_id, expected_status=existing["status"], **updates)
    if not updated:
        raise HTTPException(status_code=409, detail="Lịch đã thay đổi.")
    return {"schedule": updated}


@router.delete("/api/publish-schedules/{schedule_id}")
def delete_publish_schedule(schedule_id: str, request: Request) -> dict[str, Any]:
    ok = request.app.state.db.delete_schedule(schedule_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return {"ok": True}


@router.post("/api/publish-schedules/{schedule_id}/upload-now")
def upload_schedule_now(schedule_id: str, request: Request) -> dict[str, Any]:
    sched = request.app.state.db.get_schedule(schedule_id)
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found")
    job = _enqueue_upload(request, sched)
    return {"job": job, "schedule": request.app.state.db.get_schedule(schedule_id)}
