"""Routes for Multi-Channel Sync (YouTube Shorts + TikTok + Facebook Reels + Export Pack)."""
from __future__ import annotations

import json
from typing import Any
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from api.paths import safe_resolve, safe_slug
from api.routes.settings import _parse_env
from multichannel_sync import (
    destination_id,
    generate_multichannel_captions,
    get_multichannel_readiness,
    load_multichannel_status,
    resolve_project_video_path,
    sync_project_multichannel,
)

router = APIRouter(prefix="/api/multichannel", tags=["multichannel"])


class MultichannelSyncRequest(BaseModel):
    targets: list[str] | None = None
    tiktok_caption: str = Field(default="", max_length=2200)
    facebook_caption: str = Field(default="", max_length=2200)
    schedule_id: str | None = None
    video_sha256: str | None = None


@router.get("/readiness")
def read_multichannel_readiness(request: Request) -> dict[str, Any]:
    env_map = _parse_env(request.app.state.paths.env_file)
    return {"readiness": get_multichannel_readiness(env_map)}


@router.get("/projects/{slug}")
def get_project_multichannel(slug: str, request: Request) -> dict[str, Any]:
    paths = request.app.state.paths
    try:
        clean = safe_slug(slug)
        proj_dir = safe_resolve(paths.projects_dir, clean)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    proj_path = proj_dir / "project.json"
    if not proj_path.is_file():
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")

    project = json.loads(proj_path.read_text(encoding="utf-8-sig"))
    seo_path = proj_dir / ".build_tmp" / "vi" / "seo.json"
    if not seo_path.is_file():
        seo_path = proj_dir / ".build_tmp" / "seo.json"
    seo = json.loads(seo_path.read_text(encoding="utf-8-sig")) if seo_path.is_file() else None

    saved = load_multichannel_status(proj_dir)
    approved = project.get("approved_video_sha256")
    if saved.get("video_sha256") and approved and saved["video_sha256"] != approved:
        saved = {}
    captions = saved.get("captions") or generate_multichannel_captions(project, clean, seo=seo)
    env_map = _parse_env(paths.env_file)

    return {
        "slug": clean,
        "video_ready": resolve_project_video_path(proj_dir) is not None,
        "captions": captions,
        "last_sync": saved if saved else None,
        "readiness": get_multichannel_readiness(env_map),
    }


@router.post("/projects/{slug}/sync")
def trigger_project_multichannel_sync(
    slug: str,
    body: MultichannelSyncRequest,
    request: Request,
) -> dict[str, Any]:
    paths = request.app.state.paths
    try:
        clean = safe_slug(slug)
        proj_dir = safe_resolve(paths.projects_dir, clean)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    allowed = {"export_pack", "tiktok", "facebook_reels", "webhook"}
    if body.targets is not None:
        bad = [t for t in body.targets if t not in allowed]
        if bad:
            raise HTTPException(status_code=400, detail=f"Kênh đồng bộ không hợp lệ: {', '.join(bad)}")

    targets = body.targets if body.targets is not None else ["export_pack"]
    env_map = _parse_env(paths.env_file)
    project_file = proj_dir / "project.json"
    if not project_file.is_file():
        raise HTTPException(404, "Không tìm thấy dự án.")
    project = json.loads(project_file.read_text(encoding="utf-8-sig"))
    approved = project.get("approved_video_sha256") or ""
    if body.video_sha256 and body.video_sha256 != approved:
        raise HTTPException(409, "Bản dựng đã đổi. Mở lại dự án.")
    db = request.app.state.db
    schedule = db.get_schedule(body.schedule_id) if body.schedule_id else None
    if not body.schedule_id and set(targets) - {"export_pack"}:
        for item in db.list_schedules(project_slug=clean):
            if (item.get("approved_video_sha256") == approved and item.get("mode") == "scheduled"
                    and item.get("status") in ("UPLOADING", "UPLOADED") and not _released(item)):
                raise HTTPException(409, "Video đang hẹn giờ. Chờ YouTube công khai trước khi gửi.")
    if body.schedule_id and (not schedule or schedule["project_slug"] != clean or not _released(schedule)
                            or not approved or schedule.get("approved_video_sha256") != approved):
        raise HTTPException(409, "Lịch chưa phát hành hoặc bản dựng đã thay đổi.")
    try:
        snapshot = sync_project_multichannel(
            proj_dir, clean, env_map=env_map, targets=targets,
            approved_hash=approved if set(targets) - {"export_pack"} else None,
            custom_captions=body.model_dump(),
            plan=schedule.get("distribution") or None if schedule else None,
        )
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (RuntimeError, OSError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if schedule:
        _save_distribution(db, schedule, snapshot, targets)
    elif set(targets) - {"export_pack"}:
        for item in db.list_schedules(project_slug=clean, uploads_only=True):
            if item.get("approved_video_sha256") == approved and _released(item):
                _save_distribution(db, item, snapshot, targets)
    return {"sync": snapshot, "readiness": get_multichannel_readiness(env_map)}


def distribution_plan(body, project: dict, slug: str, env_file, mode: str) -> dict:
    env = _parse_env(env_file)
    ready = get_multichannel_readiness(env)
    enabled = body.auto_sync_multichannel if body.auto_sync_multichannel is not None else ready["auto_sync_on_youtube"]
    if not enabled or mode == "private_draft":
        return {}
    if body.sync_targets is None:
        targets = [key for key in ("export_pack", "tiktok", "facebook_reels", "webhook") if ready[key]["configured"]]
    else:
        targets = list(dict.fromkeys(body.sync_targets))
    if not targets:
        return {}
    if any(key not in ready or not isinstance(ready[key], dict) or not ready[key]["configured"] for key in targets):
        raise HTTPException(400, "Kiểm tra kết nối các kênh đã chọn.")
    if not project.get("approved_video_sha256"):
        raise HTTPException(409, "Duyệt bản dựng trước khi chọn đồng bộ.")
    captions = generate_multichannel_captions(project, slug, seo={
        "title": body.title, "description": body.description, "first_comment": body.first_comment_text,
    })
    if body.tiktok_caption.strip():
        captions["tiktok"]["caption"] = body.tiktok_caption.strip()
    if body.facebook_caption.strip():
        captions["facebook_reels"]["caption"] = body.facebook_caption.strip()
    return {
        "state": "WAITING", "targets": targets, "captions": captions,
        "destinations": {key: destination_id(env, key) for key in targets if key != "export_pack"},
        "tiktok_mode": ready["tiktok"]["mode"],
    }


def _released(schedule: dict) -> bool:
    if (schedule["status"] != "UPLOADED" or not schedule.get("youtube_video_id")
            or schedule.get("youtube_upload_status") != "processed"
            or schedule.get("youtube_privacy_status") not in ("public", "unlisted")
            or schedule.get("mode") == "private_draft"):
        return False
    if schedule.get("mode") == "scheduled":
        due = schedule.get("scheduled_at")
        return bool(due and schedule["youtube_privacy_status"] == "public"
                    and datetime.fromisoformat(due.replace("Z", "+00:00")) <= datetime.now(timezone.utc))
    return True


def _save_distribution(db, schedule: dict, snapshot: dict, targets: list[str]) -> None:
    plan = schedule.get("distribution") or {}
    plan["targets"] = list(dict.fromkeys([*plan.get("targets", []), *targets]))
    plan["captions"] = snapshot["captions"]
    plan["results"] = {key: snapshot["results"][key] for key in plan["targets"] if key in snapshot["results"]}
    plan["sent_captions"] = snapshot.get("sent_captions", {})
    plan["synced_at"] = snapshot["synced_at"]
    plan["state"] = "DONE" if all(plan["results"].get(key, {}).get("ok") for key in plan["targets"]) else "PARTIAL"
    plan.pop("error", None)
    db.update_schedule(schedule["id"], distribution=plan, expected_status="UPLOADED")


def dispatch_schedule(db, paths, schedule: dict) -> None:
    plan = schedule.get("distribution") or {}
    if plan.get("state") != "WAITING" or not _released(schedule):
        return
    slug = safe_slug(schedule["project_slug"])
    try:
        snapshot = sync_project_multichannel(
            safe_resolve(paths.projects_dir, slug), slug, env_map=_parse_env(paths.env_file),
            targets=plan["targets"], approved_hash=schedule.get("approved_video_sha256") or "", plan=plan,
        )
        _save_distribution(db, schedule, snapshot, plan["targets"])
    except (RuntimeError, OSError, ValueError) as exc:
        plan.update(state="FAILED", error=str(exc))
        db.update_schedule(schedule["id"], distribution=plan, expected_status="UPLOADED")
