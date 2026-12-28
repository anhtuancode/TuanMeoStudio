"""Pre-flight checks before auto-render or YouTube publish ($0, fast, Windows-safe)."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Callable

from phase2_common import ROOT

MIN_FREE_DISK_GB = 5.0
MIN_YOUTUBE_QUOTA_UNITS = 1650


def preflight_check(
    channel_id: str | None = None,
    require_youtube: bool = True,
    *,
    db: Any = None,
    projects_dir: Path | None = None,
    min_free_gb: float = MIN_FREE_DISK_GB,
    min_quota: int = MIN_YOUTUBE_QUOTA_UNITS,
    disk_usage_fn: Callable[[Path], Any] | None = None,
    which_fn: Callable[[str], str | None] | None = None,
    client_factory: Callable[[dict[str, Any]], tuple[Any, dict[str, Any] | None]] | None = None,
) -> dict[str, Any]:
    """Validate disk space, ffmpeg/ffprobe, and (optionally) YouTube OAuth + daily quota."""
    errors_vi: list[str] = []
    checks: dict[str, Any] = {}

    # 1. Disk free space on projects/
    target_dir = Path(projects_dir or (ROOT / "projects"))
    target_dir.mkdir(parents=True, exist_ok=True)
    usage_fn = disk_usage_fn or shutil.disk_usage
    try:
        free_gb = round(usage_fn(target_dir).free / (1024 ** 3), 2)
        ok_disk = free_gb >= min_free_gb
        checks["disk"] = {"ok": ok_disk, "free_gb": free_gb, "min_free_gb": min_free_gb}
        if not ok_disk:
            errors_vi.append(f"Ổ đĩa chứa projects/ chỉ còn trống {free_gb} GB (cần tối thiểu {min_free_gb:.0f} GB).")
    except OSError as exc:
        checks["disk"] = {"ok": False, "error": str(exc)}
        errors_vi.append(f"Không kiểm tra được dung lượng ổ đĩa: {exc}")

    # 2. FFmpeg / FFprobe availability
    if which_fn is not None:
        find_fn = which_fn
    else:
        def find_fn(name: str) -> str | None:
            found = shutil.which(name)
            if found:
                return found
            try:
                from render_short import find_binary

                return find_binary(name)
            except FileNotFoundError:
                return None

    ff_ok = bool(find_fn("ffmpeg"))
    fp_ok = bool(find_fn("ffprobe"))
    checks["ffmpeg"] = {"ok": ff_ok and fp_ok, "ffmpeg": ff_ok, "ffprobe": fp_ok}
    if not (ff_ok and fp_ok):
        missing = [n for n, ok in (("ffmpeg", ff_ok), ("ffprobe", fp_ok)) if not ok]
        errors_vi.append(f"Thiếu công cụ xử lý video: {', '.join(missing)}.")

    # 3. Optional YouTube OAuth refresh + daily quota check
    if require_youtube:
        from youtube_publisher import (
            DAILY_QUOTA_LIMIT,
            _default_youtube_client,
            decrypt_token,
            encrypt_token,
            get_or_create_secret_key,
            pacific_today_str,
        )

        if db is None:
            import sys

            if str(ROOT) not in sys.path:
                sys.path.insert(0, str(ROOT))
            from api.db import JobDB
            from api.paths import get_db_path

            db = JobDB(get_db_path(ROOT))

        ch = db.get_channel(channel_id, include_token=True) if channel_id else None
        if not ch and not channel_id:
            chans = db.list_channels()
            ch = db.get_channel(chans[0]["id"], include_token=True) if chans else None

        if not ch:
            checks["youtube"] = {"ok": False, "reason": "no_channel"}
            errors_vi.append("Chưa kết nối kênh YouTube nào để đăng video.")
        else:
            pt_day = pacific_today_str()
            used = int(ch.get("quota_used") or 0) if ch.get("quota_date_pt") == pt_day else 0
            remaining = max(0, DAILY_QUOTA_LIMIT - used)
            quota_ok = remaining >= min_quota
            oauth_ok = False
            oauth_err = ""
            try:
                key = get_or_create_secret_key()
                token_data = decrypt_token(ch["encrypted_token"], key)
                factory = client_factory or _default_youtube_client
                _, refreshed = factory(token_data)
                if refreshed:
                    db.update_channel_token(ch["id"], encrypt_token(refreshed, key), status="ACTIVE")
                oauth_ok = True
            except Exception as exc:
                oauth_err = str(exc)

            checks["youtube"] = {
                "ok": oauth_ok and quota_ok,
                "channel_id": ch["id"],
                "oauth_ok": oauth_ok,
                "quota_remaining": remaining,
                "min_quota": min_quota,
                **({"error": oauth_err} if oauth_err else {}),
            }
            if not oauth_ok:
                errors_vi.append(f"Xác thực OAuth YouTube thất bại: {oauth_err or 'invalid token'}")
            if not quota_ok:
                errors_vi.append(f"Quota YouTube hôm nay chỉ còn {remaining} units (cần tối thiểu {min_quota} units).")

    return {"ok": len(errors_vi) == 0, "checks": checks, "errors_vi": errors_vi}
