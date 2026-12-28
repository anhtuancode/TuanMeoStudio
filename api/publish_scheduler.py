"""Monitor uploaded videos and handle first comments after YouTube changes visibility."""
from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from api.db import JobDB
from api.job_manager import JobManager


def _parse_iso_utc(raw: str | None) -> datetime | None:
    s = str(raw or "").strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


class PublishScheduler:
    def __init__(self, db: JobDB, job_manager: JobManager, interval_sec: float = 60.0):
        self.db = db
        self.job_manager = job_manager
        self.interval_sec = interval_sec
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def process_pending_comments(
        self,
        now: datetime | None = None,
        *,
        privacy_fn: Callable[..., str] | None = None,
        comment_fn: Callable[..., dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Post first comments once scheduled videos flip public/unlisted (after publishAt + 2 min)."""
        current = now or datetime.now(timezone.utc)
        cutoff_iso = (current - timedelta(minutes=2)).isoformat()
        pending = self.db.list_pending_comment_schedules(cutoff_iso)
        if not pending:
            return []

        from youtube_publisher import get_video_privacy_status, post_first_comment

        get_priv = privacy_fn or get_video_privacy_status
        do_comment = comment_fn or post_first_comment
        results: list[dict[str, Any]] = []

        for sched in pending:
            sid = sched["id"]
            if sched.get("comment_id") or sched.get("first_comment_id"):
                continue
            sched_dt = _parse_iso_utc(sched.get("youtube_publish_at") or sched.get("scheduled_at"))
            if sched_dt is None:
                continue
            if current - sched_dt > timedelta(hours=24):
                self.db.update_schedule(
                    sid,
                    comment_status="SKIPPED",
                    comment_error="Video stayed private > 24h after scheduled_at",
                )
                results.append({"schedule_id": sid, "status": "SKIPPED", "reason": "timeout_24h"})
                continue

            vid = str(sched.get("youtube_video_id") or "").strip()
            ch_id = str(sched.get("channel_id") or "").strip()
            try:
                privacy = str(get_priv(ch_id, vid, self.db) or "").strip().lower()
            except Exception as exc:
                results.append({"schedule_id": sid, "status": "PENDING", "error": str(exc)})
                continue

            if privacy == "private" or not privacy:
                results.append({"schedule_id": sid, "status": "PENDING", "privacy": privacy})
                continue

            if privacy in ("public", "unlisted") and self.db.claim_comment(sid):
                ch = self.db.get_channel(ch_id, include_token=True) or {"id": ch_id}
                try:
                    cres = do_comment(vid, ch, self.db, str(sched.get("first_comment_text") or ""))
                except Exception as exc:
                    self.db.update_schedule(sid, comment_status="FAILED", comment_error=str(exc))
                    results.append({"schedule_id": sid, "status": "FAILED", "error": str(exc)})
                    continue

                if cres.get("ok") and cres.get("comment_id"):
                    cid = str(cres["comment_id"])
                    self.db.update_schedule(
                        sid,
                        comment_status="POSTED",
                        comment_id=cid,
                        first_comment_id=cid,
                        comment_error="",
                        first_comment_posted_at=current.isoformat(),
                        youtube_privacy_status=privacy,
                    )
                    results.append({"schedule_id": sid, "status": "POSTED", "comment_id": cid})
                else:
                    st = str(cres.get("status") or "SKIPPED")
                    self.db.update_schedule(
                        sid,
                        comment_status=st,
                        comment_error=str(cres.get("error") or cres.get("reason") or ""),
                        youtube_privacy_status=privacy,
                    )
                    results.append({"schedule_id": sid, "status": st, "reason": cres.get("reason")})
        return results

    def tick(self) -> list[dict[str, Any]]:
        """Only query YouTube for videos already uploaded. Never dispatch a local upload."""
        from youtube_publisher import sync_channel_video_statuses

        channels: dict[str, set[str]] = {}
        for video in self.db.videos_to_refresh(datetime.now(timezone.utc)):
            channels.setdefault(video["channel_id"], set()).add(video["youtube_video_id"])
        for channel_id, ids in channels.items():
            try:
                channel = self.db.get_channel(channel_id, include_token=False)
                if channel and channel["status"] == "ACTIVE":
                    sync_channel_video_statuses(channel_id, self.db, video_ids=ids)
            except Exception:
                logging.exception("Lỗi đồng bộ video kênh %s", channel_id)
        from api.routes.multichannel import dispatch_schedule

        for schedule in self.db.pending_distributions():
            dispatch_schedule(self.db, self.job_manager.paths, schedule)
        return []

    def _loop(self) -> None:
        while not self._stop_event.wait(self.interval_sec):
            try:
                self.tick()
            except Exception:
                logging.exception("Lỗi theo dõi video YouTube")

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, name="publish-scheduler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
