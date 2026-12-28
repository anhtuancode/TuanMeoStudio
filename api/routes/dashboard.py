"""Creator Command Center dashboard overview, channel goals, and duplicate check API."""
from __future__ import annotations

import csv
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, Field

from retention_analyzer import analyze_points, parse_retention_text, retention_snapshot
from api.paths import safe_resolve, safe_slug
from api.routes.projects import _summarize_project
from content_dedup import (
    _read_json_safe,
    check_idea_duplicates,
    extract_project_fingerprint,
    scan_library_duplicates,
)

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")

SCHEDULE_PRIORITY = {
    "public": 6,
    "scheduled": 5,
    "uploading": 4,
    "private_draft": 3,
    "unlisted": 2,
    "failed": 1,
    "unscheduled": 0,
}


class ChannelGoalRequest(BaseModel):
    target_videos_per_week: int = Field(default=7, ge=1, le=21)
    primary_styles: list[str] = Field(default_factory=list)
    subscriber_goal: int = Field(default=1000, ge=10)
    views_90d_goal: int = Field(default=10_000_000, ge=1000)
    notes: str = Field(default="", max_length=500)


class DuplicateCheckRequest(BaseModel):
    text: str = Field(..., min_length=2, max_length=2000)
    exclude_slug: str | None = None


@router.get("/retention")
def list_retention(request: Request):
    return request.app.state.db.retention_summaries()


def _uploaded_video(request: Request, schedule_id: str):
    schedule = request.app.state.db.get_schedule(schedule_id)
    if not schedule or schedule["status"] != "UPLOADED" or not schedule["youtube_video_id"]:
        raise HTTPException(404, "Chọn video đã tải lên YouTube.")
    return schedule


@router.get("/retention/{schedule_id}")
def get_retention(request: Request, schedule_id: str):
    schedule = _uploaded_video(request, schedule_id)
    saved = request.app.state.db.get_retention(schedule["youtube_video_id"])
    return saved["report"] if saved else None


@router.post("/retention/{schedule_id}")
def import_retention(request: Request, schedule_id: str, file: UploadFile = File(...),
                     chose_to_view: float | None = Form(None, ge=0, le=100),
                     average_view_sec: float | None = Form(None, ge=0),
                     average_viewed_pct: float | None = Form(None, ge=0),
                     views: int | None = Form(None, ge=0), shares: int | None = Form(None, ge=0)):
    schedule = _uploaded_video(request, schedule_id)
    db = request.app.state.db
    video_id = schedule["youtube_video_id"]
    limit = 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, "CSV tối đa 1 MB.")
    try:
        points, percent = parse_retention_text(data.decode("utf-8-sig"), strict=True)
        saved = db.get_retention(video_id)
        if saved:
            snapshot = saved["snapshot"]
        else:
            root = safe_resolve(request.app.state.paths.projects_dir, safe_slug(schedule["project_slug"]))
            sha = schedule["approved_video_sha256"] or (schedule["idempotency_key"] or "").partition(":")[0]
            snapshot = retention_snapshot(root, schedule["language"] or None, sha)
        report = analyze_points(points, percent, snapshot["windows"], snapshot["total"], strict=True)
    except UnicodeDecodeError as exc:
        raise HTTPException(422, "Lưu CSV dưới dạng UTF-8.") from exc
    except (OSError, TypeError, AttributeError, IndexError) as exc:
        raise HTTPException(409, "Thiếu dữ liệu cảnh hoặc QA của bản đã đăng.") from exc
    except (ValueError, csv.Error) as exc:
        raise HTTPException(422, str(exc)) from exc
    report.pop("markdown")
    report.update({key: snapshot[key] for key in ("style", "topic", "estimated")})
    report["features"] = snapshot.get("features") or {}
    metrics = dict((saved or {}).get("report") or {}).get("metrics", {})
    metrics.update({k: v for k, v in {"chose_to_view": chose_to_view, "average_view_sec": average_view_sec,
                                      "average_viewed_pct": average_viewed_pct, "views": views, "shares": shares}.items()
                    if v is not None})
    report["metrics"] = metrics
    report.update(project_slug=schedule["project_slug"], video_id=video_id, title=schedule["title"])
    db.save_retention(video_id, snapshot, report)
    return report


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _classify_schedule_state(s: dict[str, Any], now_utc: datetime) -> str:
    status = str(s.get("status") or "").upper()
    if status == "FAILED":
        return "failed"
    if status == "UPLOADING":
        return "uploading"
    if status == "UPLOADED":
        if s.get("youtube_upload_status") in ("failed", "rejected", "deleted", "unavailable"):
            return "failed"
        if s.get("youtube_upload_status") == "uploaded":
            return "uploading"
        privacy = str(s.get("youtube_privacy_status") or "").lower()
        if privacy == "public":
            return "public"
        sched_dt = _parse_iso(s.get("youtube_publish_at"))
        if sched_dt and sched_dt > now_utc:
            return "scheduled"
        if privacy == "unlisted":
            return "unlisted"
        return "private_draft"
    if status in ("QUEUED", "DRAFT"):
        return "unscheduled"
    return "unscheduled"


def _load_projects_and_fingerprints(request: Request) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    paths = request.app.state.paths
    summaries: list[dict[str, Any]] = []
    fingerprints: list[dict[str, Any]] = []
    if paths.projects_dir.is_dir():
        for folder in sorted(paths.projects_dir.iterdir()):
            if folder.is_dir() and (folder / "project.json").is_file():
                summaries.append(_summarize_project(folder.name, folder))
                fingerprints.append(extract_project_fingerprint(folder.name, folder))
    return summaries, fingerprints


def _build_roadmap(
    *,
    public_videos: int,
    mature_videos: int,
    total_views: int,
    total_subscribers_gained: int,
    goal: dict[str, Any],
    latest_plan: dict[str, Any] | None,
) -> dict[str, Any]:
    sub_goal = int(goal.get("subscriber_goal") or 1000)
    views_goal = int(goal.get("views_90d_goal") or 10_000_000)

    if public_videos < 10:
        current_stage = "cold_start"
        stage_label = "Chặng 1/4: Khởi động & Định vị"
        stage_progress_pct = min(100, int(round((public_videos / 10) * 100)))
        remain = max(1, 10 - public_videos)
        if mature_videos < 5:
            next_milestone_vi = f"Đăng thêm {remain} video công khai (và chờ {5 - mature_videos} video >48h để bật AI Tối ưu)."
        else:
            next_milestone_vi = f"Đăng thêm {remain} video công khai để hoàn tất giai đoạn Khởi động."
    elif public_videos < 30 or mature_videos < 5:
        current_stage = "exploration"
        stage_label = "Chặng 2/4: Thử nghiệm tìm Công thức thắng"
        p_vol = min(1.0, public_videos / 30.0)
        p_mat = min(1.0, mature_videos / 5.0)
        stage_progress_pct = min(100, int(round(((p_vol + p_mat) / 2.0) * 100)))
        if mature_videos < 5:
            next_milestone_vi = f"Cần thêm {5 - mature_videos} video trưởng thành (>48h) để AI mở khóa chế độ Tối ưu 70/30."
        else:
            next_milestone_vi = f"Đăng thêm {max(1, 30 - public_videos)} video công khai để chốt công thức Hook & Phong cách thắng."
    elif public_videos < 100:
        current_stage = "optimization"
        stage_label = "Chặng 3/4: Nhân bản Winner (70/30)"
        stage_progress_pct = min(100, int(round((public_videos / 100.0) * 100)))
        next_milestone_vi = f"Duy trì 70% ngách thắng, 30% thử nghiệm — còn {100 - public_videos} video đến mốc 100 Shorts."
    else:
        current_stage = "monetization"
        stage_label = "Chặng 4/4: Bật Kiếm tiền & Mở rộng"
        sub_pct = min(1.0, total_subscribers_gained / max(1, sub_goal))
        view_pct = min(1.0, total_views / max(1, views_goal))
        stage_progress_pct = min(100, int(round(((sub_pct + view_pct) / 2.0) * 100)))
        next_milestone_vi = "Tập trung nhân bản series triệu view và mở rộng thêm kênh vệ tinh."

    stage_order = ["cold_start", "exploration", "optimization", "monetization"]
    cur_idx = stage_order.index(current_stage)
    stages = [
        {
            "key": "cold_start",
            "label": "Khởi động",
            "target_vi": "10 video công khai",
            "completed": cur_idx > 0,
            "active": cur_idx == 0,
        },
        {
            "key": "exploration",
            "label": "Dò công thức",
            "target_vi": "30 video & ≥5 video >48h",
            "completed": cur_idx > 1,
            "active": cur_idx == 1,
        },
        {
            "key": "optimization",
            "label": "Nhân bản 70/30",
            "target_vi": "100 video công khai",
            "completed": cur_idx > 2,
            "active": cur_idx == 2,
        },
        {
            "key": "monetization",
            "label": "Kiếm tiền",
            "target_vi": f"{sub_goal:,} sub • {views_goal // 1_000_000}M view".replace(",", "."),
            "completed": total_subscribers_gained >= sub_goal and total_views >= views_goal,
            "active": cur_idx == 3,
        },
    ]

    latest_plan_summary = None
    if latest_plan:
        items = latest_plan.get("items") or []
        latest_plan_summary = {
            "id": latest_plan.get("id"),
            "mode": latest_plan.get("mode"),
            "total_items": len(items),
            "approved_items": sum(1 for it in items if it.get("status") == "APPROVED"),
            "scheduled_items": sum(1 for it in items if it.get("status") in ("SCHEDULED", "READY")),
            "created_at": latest_plan.get("created_at"),
        }

    return {
        "current_stage": current_stage,
        "stage_label": stage_label,
        "stage_progress_pct": stage_progress_pct,
        "next_milestone_vi": next_milestone_vi,
        "stages": stages,
        "goal": goal,
        "monetization": {
            "subscribers_current": total_subscribers_gained,
            "subscribers_goal": sub_goal,
            "subscribers_pct": min(100, int(round((total_subscribers_gained / max(1, sub_goal)) * 100))),
            "views_90d_current": total_views,
            "views_90d_goal": views_goal,
            "views_90d_pct": min(100, int(round((total_views / max(1, views_goal)) * 100))),
        },
        "latest_plan": latest_plan_summary,
    }


@router.get("/overview")
def get_dashboard_overview(
    request: Request,
    channel_id: str | None = Query(default=None),
) -> dict[str, Any]:
    db = request.app.state.db
    now_utc = datetime.now(timezone.utc)
    now_vn = now_utc.astimezone(VN_TZ)
    today_vn = now_vn.date()

    summaries, fingerprints = _load_projects_and_fingerprints(request)
    fp_by_slug = {fp["slug"]: fp for fp in fingerprints}

    channels = db.list_channels()
    selected_channel = None
    if channel_id:
        selected_channel = next((c for c in channels if c["id"] == channel_id), None)
    if selected_channel is None and channels:
        selected_channel = channels[0]

    sel_channel_id = selected_channel["id"] if selected_channel else None
    all_schedules = db.list_schedules(limit=500, include_skipped=False)
    channel_schedules = (
        [s for s in all_schedules if s.get("channel_id") == sel_channel_id]
        if sel_channel_id
        else all_schedules
    )

    # Build per-project publish state map (prefer highest-priority schedule on selected channel, else any)
    best_sched_by_slug: dict[str, tuple[str, dict[str, Any]]] = {}
    for sched in (channel_schedules if sel_channel_id else all_schedules):
        slug = str(sched.get("project_slug") or "")
        if not slug:
            continue
        state = _classify_schedule_state(sched, now_utc)
        prio = SCHEDULE_PRIORITY.get(state, 0)
        cur = best_sched_by_slug.get(slug)
        if cur is None or prio > SCHEDULE_PRIORITY.get(cur[0], 0):
            best_sched_by_slug[slug] = (state, sched)
    # Fallback to other channels' schedules if project isn't on selected channel
    if sel_channel_id:
        for sched in all_schedules:
            slug = str(sched.get("project_slug") or "")
            if not slug or slug in best_sched_by_slug:
                continue
            state = _classify_schedule_state(sched, now_utc)
            best_sched_by_slug[slug] = (state, sched)

    project_publish_map: dict[str, dict[str, Any]] = {}
    for p in summaries:
        slug = p["slug"]
        fp = fp_by_slug.get(slug, {})
        pair = best_sched_by_slug.get(slug)
        if pair:
            st, sched = pair
            vid_id = str(sched.get("youtube_video_id") or "") or None
            project_publish_map[slug] = {
                "state": st,
                "schedule_id": sched.get("id"),
                "channel_id": sched.get("channel_id"),
                "youtube_video_id": vid_id,
                "scheduled_at": sched.get("youtube_publish_at") or None,
                "views": None,
                "avg_view_percentage": None,
                "performance_score": None,
                "duration_s": fp.get("duration_s"),
                "hook_text": fp.get("hook_text") or "",
            }
        else:
            project_publish_map[slug] = {
                "state": "unscheduled",
                "schedule_id": None,
                "channel_id": None,
                "youtube_video_id": None,
                "scheduled_at": None,
                "views": None,
                "avg_view_percentage": None,
                "performance_score": None,
                "duration_s": fp.get("duration_s"),
                "hook_text": fp.get("hook_text") or "",
            }

    # Production Funnel
    active_projects = [p for p in summaries if not p.get("archived")]
    archived_count = len(summaries) - len(active_projects)
    no_images = sum(1 for p in active_projects if p["images_ready"] == 0)
    in_progress = sum(
        1
        for p in active_projects
        if not (p.get("has_vi_output") or p.get("has_output")) and p["images_ready"] > 0
    )
    ready_projects = [p for p in active_projects if p.get("has_vi_output") or p.get("has_output")]
    ready_total = len(ready_projects)
    ready_unpublished = sum(
        1
        for p in ready_projects
        if project_publish_map.get(p["slug"], {}).get("state") in ("unscheduled", "failed", None)
    )
    scheduled_count = sum(
        1 for p in active_projects if project_publish_map.get(p["slug"], {}).get("state") == "scheduled"
    )
    private_draft_count = sum(
        1
        for p in active_projects
        if project_publish_map.get(p["slug"], {}).get("state") in ("private_draft", "unlisted")
    )
    public_count = sum(
        1 for p in active_projects if project_publish_map.get(p["slug"], {}).get("state") == "public"
    )
    failed_schedules_count = sum(
        1 for s in channel_schedules if _classify_schedule_state(s, now_utc) == "failed"
    )

    funnel = {
        "total_active": len(active_projects),
        "archived": archived_count,
        "no_images": no_images,
        "in_progress": in_progress,
        "ready_total": ready_total,
        "ready_unpublished": ready_unpublished,
        "scheduled": scheduled_count,
        "private_draft": private_draft_count,
        "public": public_count,
        "failed_schedules": failed_schedules_count,
    }

    # 30-day Publishing Heatmap & Streak (Asia/Ho_Chi_Minh)
    day_buckets: dict[str, list[str]] = {}
    for sched in channel_schedules:
        st = _classify_schedule_state(sched, now_utc)
        if st != "public":
            continue
        dt = _parse_iso(sched.get("scheduled_at")) or _parse_iso(sched.get("created_at"))
        if not dt:
            continue
        day_key = dt.astimezone(VN_TZ).date().isoformat()
        title = str(sched.get("title") or sched.get("project_slug") or "Video")
        day_buckets.setdefault(day_key, []).append(title)

    heatmap_30d: list[dict[str, Any]] = []
    published_last_7d = 0
    published_last_30d = 0
    for offset in range(29, -1, -1):
        d = today_vn - timedelta(days=offset)
        key = d.isoformat()
        titles = day_buckets.get(key, [])
        cnt = len(titles)
        published_last_30d += cnt
        if offset < 7:
            published_last_7d += cnt
        heatmap_30d.append(
            {
                "date": key,
                "label": d.strftime("%d/%m"),
                "count": cnt,
                "titles": titles[:4],
            }
        )

    # Current streak ending today (or yesterday if today hasn't posted yet)
    current_streak_days = 0
    check_date = today_vn if day_buckets.get(today_vn.isoformat()) else (today_vn - timedelta(days=1))
    while day_buckets.get(check_date.isoformat()):
        current_streak_days += 1
        check_date -= timedelta(days=1)

    goal_key = sel_channel_id or "default"
    goal = db.get_channel_goal(goal_key)
    daily_pace = goal["target_videos_per_week"] / 7.0
    runway_days = round(ready_unpublished / daily_pace, 1) if daily_pace > 0 else 0.0
    if ready_unpublished == 0:
        runway_status = "empty"
    elif runway_days < 3.0:
        runway_status = "low"
    else:
        runway_status = "healthy"

    runway = {
        "ready_buffer": ready_unpublished,
        "target_videos_per_week": goal["target_videos_per_week"],
        "runway_days": runway_days,
        "status": runway_status,
        "published_last_7d": published_last_7d,
        "published_last_30d": published_last_30d,
        "current_streak_days": current_streak_days,
    }

    # Channel Health (operational data from core tables only — view Analytics directly in YouTube Studio)
    total_views = 0
    avg_view_pct = 0.0
    subs_gained = 0
    tracked_videos = sum(1 for s in channel_schedules if s.get("status") == "UPLOADED" and s.get("youtube_video_id"))
    mature_videos = 0

    if not selected_channel:
        retention_status = "no_channel"
        retention_hint_vi = "Kết nối kênh YouTube để đăng và lên lịch video"
    elif public_count == 0 and tracked_videos == 0:
        retention_status = "no_videos"
        retention_hint_vi = "Chưa có video công khai — mở YouTube Studio sau khi đăng để xem Analytics"
    else:
        retention_status = "studio_direct"
        retention_hint_vi = "Nhập CSV từ YouTube Studio để xem tỷ lệ giữ chân theo cảnh"

    channel_health = {
        "connected": selected_channel is not None,
        "channel_id": sel_channel_id,
        "channel_title": selected_channel.get("title") if selected_channel else None,
        "channel_status": selected_channel.get("status") if selected_channel else None,
        "total_views": total_views,
        "avg_view_percentage": round(avg_view_pct, 1),
        "subscribers_gained": subs_gained,
        "tracked_videos": tracked_videos,
        "mature_videos": mature_videos,
        "retention_status": retention_status,
        "retention_hint_vi": retention_hint_vi,
    }

    # Growth Roadmap (4 stages)
    roadmap = _build_roadmap(
        public_videos=max(public_count, tracked_videos),
        mature_videos=mature_videos,
        total_views=total_views,
        total_subscribers_gained=subs_gained,
        goal=goal,
        latest_plan=None,
    )

    # Style / Pillar Mix & Niche Drift Warning
    style_counts: dict[str, int] = {}
    for p in active_projects:
        sref = str(p.get("style_ref") or "").strip() or "unknown"
        style_counts[sref] = style_counts.get(sref, 0) + 1

    total_active = len(active_projects)
    style_mix: list[dict[str, Any]] = []
    for sref, cnt in sorted(style_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        style_mix.append(
            {
                "style_ref": sref,
                "count": cnt,
                "pct": int(round((cnt / max(1, total_active)) * 100)) if total_active else 0,
                "avg_views": None,
            }
        )

    known_styles = [x for x in style_mix if x["style_ref"] != "unknown"]
    niche_warning_vi = None
    if len(known_styles) >= 2 and total_active >= 3:
        dominant_pct = known_styles[0]["pct"]
        configured_primary = set(goal.get("primary_styles") or [])
        uncovered = [x for x in known_styles if x["style_ref"] not in configured_primary]
        if (100 - dominant_pct) >= 25 and (not configured_primary or len(uncovered) > 0):
            niche_warning_vi = (
                f"Đang trộn {len(known_styles)} ngách trên cùng 1 kho (ngách chính chiếm {dominant_pct}%). "
                "Nên giữ 1–2 trụ cột chính hoặc tách kênh vệ tinh để tránh loãng đề xuất."
            )

    # Local $0 Duplicate Radar
    duplicates = scan_library_duplicates(fingerprints)

    top_hooks: list[dict[str, Any]] = []

    # Action Center (prioritized up to 5)
    actions_today: list[dict[str, Any]] = []
    if selected_channel and selected_channel.get("status") != "ACTIVE":
        st = selected_channel.get("status")
        actions_today.append(
            {
                "id": "channel_auth",
                "tone": "danger",
                "title": (
                    "Cần cấp lại quyền đọc Analytics"
                    if st == "SCOPE_UPGRADE_REQUIRED"
                    else f"Kênh {selected_channel.get('title')} cần kết nối lại"
                ),
                "detail": "Kết nối lại kênh để tiếp tục tải lên và đồng bộ trạng thái.",
                "cta_label": "Mở YouTube",
                "to": "/youtube",
            }
        )
    if failed_schedules_count > 0:
        actions_today.append(
            {
                "id": "failed_schedules",
                "tone": "danger",
                "title": f"{failed_schedules_count} video cần kiểm tra",
                "detail": "Xem trạng thái tải lên và phản hồi từ YouTube.",
                "cta_label": "Xử lý ngay",
                "to": "/youtube",
            }
        )
    if duplicates["high_count"] > 0:
        actions_today.append(
            {
                "id": "high_duplicates",
                "tone": "danger",
                "title": f"Phát hiện {duplicates['high_count']} cặp nội dung trùng lặp cao",
                "detail": "Rà soát trước khi đăng để tránh bị YouTube đánh giá lặp nội dung.",
                "cta_label": "Lọc trùng lặp",
                "to": "#duplicates",
            }
        )
    if private_draft_count > 0:
        draft_titles = [
            p["title"]
            for p in active_projects
            if project_publish_map.get(p["slug"], {}).get("state") in ("private_draft", "unlisted")
        ][:2]
        preview = ", ".join(f"“{t}”" for t in draft_titles)
        actions_today.append(
            {
                "id": "private_drafts",
                "tone": "warning",
                "title": f"{private_draft_count} video đang ở Bản nháp riêng tư",
                "detail": f"Chưa công khai: {preview}. Hãy kiểm tra và bật Công khai trên YouTube Studio.",
                "cta_label": "Mở YouTube",
                "to": "/youtube",
            }
        )
    if ready_unpublished == 0:
        actions_today.append(
            {
                "id": "empty_runway",
                "tone": "warning",
                "title": "Kho dự trữ đang trống (0 video chưa đăng)",
                "detail": "Nên giữ sẵn ít nhất 3 video đạt chuẩn để không đứt nhịp đăng hằng ngày.",
                "cta_label": "Tạo video mới",
                "to": "/new",
            }
        )
    elif ready_unpublished > 0:
        actions_today.append(
            {
                "id": "ready_to_schedule",
                "tone": "info",
                "title": f"Có {ready_unpublished} video sẵn sàng để xem lại",
                "detail": "Mở dự án, duyệt video và chọn giờ công khai khi tải lên.",
                "cta_label": "Mở Kho video",
                "to": "/videos",
            }
        )

    if not actions_today:
        actions_today.append(
            {
                "id": "all_good",
                "tone": "success",
                "title": "Xưởng đang vận hành trơn tru",
                "detail": "Không có lỗi tải lên hay nội dung trùng lặp cần xử lý.",
                "cta_label": "Mở Kho video",
                "to": "/videos",
            }
        )

    return {
        "channels": channels,
        "selected_channel_id": sel_channel_id,
        "funnel": funnel,
        "runway": runway,
        "heatmap_30d": heatmap_30d,
        "channel_health": channel_health,
        "roadmap": roadmap,
        "style_mix": style_mix,
        "niche_warning_vi": niche_warning_vi,
        "duplicates": duplicates,
        "top_hooks": top_hooks,
        "actions_today": actions_today[:5],
        "project_publish_map": project_publish_map,
    }


@router.put("/goals/{channel_id}")
def update_channel_goal(
    channel_id: str,
    body: ChannelGoalRequest,
    request: Request,
) -> dict[str, Any]:
    goal = request.app.state.db.upsert_channel_goal(
        channel_id,
        target_videos_per_week=body.target_videos_per_week,
        primary_styles=body.primary_styles,
        subscriber_goal=body.subscriber_goal,
        views_90d_goal=body.views_90d_goal,
        notes=body.notes,
    )
    return {"goal": goal}


@router.post("/check-duplicate")
def check_duplicate_endpoint(
    body: DuplicateCheckRequest,
    request: Request,
) -> dict[str, Any]:
    _, fingerprints = _load_projects_and_fingerprints(request)
    schedules = request.app.state.db.list_schedules(limit=500, include_skipped=False)
    return check_idea_duplicates(
        body.text,
        fingerprints,
        schedules,
        exclude_slug=body.exclude_slug,
    )


def _detect_next_part(title: str) -> int:
    match = re.search(r"(?:phần|phan|part|tập|tap)\s*(\d+)", str(title or ""), flags=re.IGNORECASE)
    if match:
        try:
            return max(2, int(match.group(1)) + 1)
        except ValueError:
            pass
    return 2


def _summarize_characters(raw_profiles: Any) -> tuple[int, list[str]]:
    items: list[dict[str, Any]] = []
    if isinstance(raw_profiles, dict):
        for k, v in raw_profiles.items():
            if isinstance(v, dict):
                items.append({"id": k, **v})
    elif isinstance(raw_profiles, list):
        items = [v for v in raw_profiles if isinstance(v, dict)]

    summaries: list[str] = []
    for prof in items[:3]:
        name = str(prof.get("name") or prof.get("id") or "Nhân vật").strip()
        details = [
            str(prof.get(field) or "").strip()
            for field in ("appearance", "outfit")
            if str(prof.get(field) or "").strip()
        ]
        if details:
            summaries.append(f"{name} ({', '.join(details)})")
        else:
            summaries.append(name)
    return len(items), summaries


@router.post("/sequel-seed/{slug}")
def build_sequel_seed(slug: str, request: Request) -> dict[str, Any]:
    paths = request.app.state.paths
    try:
        clean = safe_slug(slug)
        proj_dir = safe_resolve(paths.projects_dir, clean)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    proj_file = proj_dir / "project.json"
    if not proj_file.is_file():
        raise HTTPException(status_code=404, detail=f"Không tìm thấy dự án '{clean}'")

    data = _read_json_safe(proj_file)
    meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
    source_title = str(meta.get("title") or clean).strip()
    style_ref = str(data.get("style_ref") or meta.get("style") or "tech_ai").strip() or "tech_ai"
    part_number = _detect_next_part(source_title)

    base_slug = re.sub(r"_p\d+$", "", clean)
    suffix_num = part_number
    while True:
        suffix = f"_p{suffix_num}"
        candidate = f"{base_slug[: max(1, 48 - len(suffix))]}{suffix}"
        if not (paths.projects_dir / candidate).exists():
            suggested_slug = candidate
            break
        suffix_num += 1

    chars_count, char_summaries = _summarize_characters(data.get("character_profiles"))
    scenes = data.get("scenes") if isinstance(data.get("scenes"), list) else []
    first_narration = ""
    last_narration = ""
    if scenes:
        if isinstance(scenes[0], dict):
            first_narration = str(scenes[0].get("narration") or "").strip()
        if isinstance(scenes[-1], dict):
            last_narration = str(scenes[-1].get("narration") or "").strip()

    lines = [
        f"Làm Phần {part_number} nối tiếp câu chuyện: “{source_title}”.",
        f"Yêu cầu: Viết diễn biến mới hấp dẫn, đẩy cao trào mạnh hơn và tránh lặp lại mở đầu hoặc cái kết của phần trước.",
    ]
    if char_summaries:
        lines.append(f"Giữ nguyên tạo hình nhân vật: {'; '.join(char_summaries)}.")
    if first_narration:
        lines.append(f"Mở đầu phần trước (không lặp lại): “{first_narration[:140]}”")
    if last_narration and last_narration != first_narration:
        lines.append(f"Cái kết phần trước để nối tiếp: “{last_narration[:160]}”")

    return {
        "source_slug": clean,
        "source_title": source_title,
        "part_number": part_number,
        "suggested_slug": suggested_slug,
        "suggested_style": style_ref,
        "characters_count": chars_count,
        "idea_seed": "\n".join(lines),
    }
