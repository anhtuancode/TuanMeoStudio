"""Golden Hour publishing presets (Asia/Ho_Chi_Minh GMT+7 -> UTC via ZoneInfo) & Spacing Guardrail."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
SPACING_MIN_HOURS = 4.0

# Vietnamese-only Golden Hour presets (vn_tech is primary; vn_roblox kept as secondary option)
GOLDEN_HOUR_PRESETS: list[dict[str, Any]] = [
    {
        "id": "vn_tech",
        "label": "VN – Công nghệ / AI / Khóa học",
        "language": "vi",
        "is_secondary": False,
        "weekday_window": "19:30–21:00 GMT+7",
        "weekend_window": "19:30–21:30 GMT+7",
        "default_time": "20:00",
        "max_time": None,
        "min_lead_hours": 0.25,
        "timezone": "Asia/Ho_Chi_Minh",
    },
    {
        "id": "vn_roblox",
        "label": "VN – Roblox / Giải trí",
        "language": "vi",
        "is_secondary": True,
        "weekday_window": "19:30–20:30 GMT+7",
        "weekend_window": "19:30–21:00 GMT+7",
        "default_time": "19:45",
        "max_time": "22:00",
        "min_lead_hours": 0.25,
        "timezone": "Asia/Ho_Chi_Minh",
    },
]

_PRESET_MAP = {p["id"]: p for p in GOLDEN_HOUR_PRESETS}


def compute_next_preset_slot(preset_id: str, now_utc: datetime | None = None) -> dict[str, Any]:
    """Compute the next valid Golden Hour timestamp in UTC (always >= now + min_lead_hours)."""
    preset = _PRESET_MAP.get(preset_id)
    if not preset:
        raise ValueError(f"Unknown schedule preset: {preset_id!r}")

    now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    local_now = now.astimezone(VN_TZ)
    hour, minute = [int(x) for x in preset["default_time"].split(":")]
    min_lead = timedelta(hours=float(preset.get("min_lead_hours", 0.25)))

    candidate_local = local_now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate_local.astimezone(timezone.utc) < now + min_lead:
        candidate_local = candidate_local + timedelta(days=1)

    is_weekend = candidate_local.weekday() >= 5
    candidate_utc = candidate_local.astimezone(timezone.utc)
    candidate_vn = candidate_utc.astimezone(VN_TZ)

    return {
        **preset,
        "active_window": preset["weekend_window"] if is_weekend else preset["weekday_window"],
        "is_weekend": is_weekend,
        "scheduled_at_utc": candidate_utc.isoformat(),
        "scheduled_at_vn": candidate_vn.strftime("%Y-%m-%dT%H:%M"),
    }


def list_schedule_presets(
    now_utc: datetime | None = None,
    include_secondary: bool = True,
) -> list[dict[str, Any]]:
    items = [p for p in GOLDEN_HOUR_PRESETS if include_secondary or not p.get("is_secondary")]
    return [compute_next_preset_slot(p["id"], now_utc=now_utc) for p in items]


def local_datetime_to_utc_iso(dt_str: str, tz_name: str | None = None) -> str:
    """Convert naive local datetime string (default Asia/Ho_Chi_Minh GMT+7) to UTC ISO-8601."""
    raw = (dt_str or "").strip()
    if not raw:
        raise ValueError("Empty datetime string")
    parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        tz = ZoneInfo(tz_name or "Asia/Ho_Chi_Minh")
        parsed = parsed.replace(tzinfo=tz)
    return parsed.astimezone(timezone.utc).isoformat()


def check_spacing_warning(
    schedules: list[dict[str, Any]],
    channel_id: str,
    scheduled_at_utc: str | None,
    min_hours: float = SPACING_MIN_HOURS,
    exclude_schedule_id: str | None = None,
) -> str | None:
    """Warn (non-blocking) if same channel already has a schedule within `min_hours`."""
    if not scheduled_at_utc:
        return None
    try:
        target_dt = datetime.fromisoformat(scheduled_at_utc.replace("Z", "+00:00"))
        if target_dt.tzinfo is None:
            target_dt = target_dt.replace(tzinfo=timezone.utc)
        target_dt = target_dt.astimezone(timezone.utc)
    except ValueError:
        return None

    threshold = timedelta(hours=min_hours)
    active_statuses = {"DRAFT", "QUEUED", "UPLOADING", "UPLOADED"}
    for sched in schedules:
        if exclude_schedule_id and sched.get("id") == exclude_schedule_id:
            continue
        if sched.get("channel_id") != channel_id:
            continue
        if sched.get("status") not in active_statuses:
            continue
        other_raw = sched.get("scheduled_at")
        if not other_raw:
            continue
        try:
            other_dt = datetime.fromisoformat(str(other_raw).replace("Z", "+00:00"))
            if other_dt.tzinfo is None:
                other_dt = other_dt.replace(tzinfo=timezone.utc)
            other_dt = other_dt.astimezone(timezone.utc)
        except ValueError:
            continue
        diff = abs(target_dt - other_dt)
        if diff < threshold:
            hours = diff.total_seconds() / 3600.0
            other_vn = other_dt.astimezone(VN_TZ).strftime("%d/%m %H:%M GMT+7")
            return (
                f"Cảnh báo giãn cách lịch: kênh đã có video '{sched.get('title') or sched.get('project_slug')}' "
                f"lúc {other_vn} (chỉ cách {hours:.1f} giờ; khuyến nghị cách 4–6 giờ)."
            )
    return None
