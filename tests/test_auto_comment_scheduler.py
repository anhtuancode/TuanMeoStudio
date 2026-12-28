"""Unit tests for Phase 2: auto first-comment scheduler & FORCE_PRIVATE_UNVERIFIED."""
from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from api.db import JobDB
from api.publish_scheduler import PublishScheduler
import youtube_publisher as yp


class TestAutoCommentScheduler(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.db = JobDB(self.root / "data" / "studio.db")
        self.secret_key = yp.get_or_create_secret_key(self.root / ".env")
        self.ch_token_full = yp.encrypt_token(
            {"token": "ok", "scopes": list(yp.YOUTUBE_SCOPES)},
            self.secret_key,
        )
        self.ch_token_no_comment = yp.encrypt_token(
            {"token": "ok", "scopes": [s for s in yp.YOUTUBE_SCOPES if s != yp.COMMENT_SCOPE]},
            self.secret_key,
        )
        self.db.upsert_channel(
            channel_id="UC_CMT_1",
            title="Test Channel",
            encrypted_token=self.ch_token_full,
        )
        jm = MagicMock()
        jm.paths.projects_dir = self.root / "projects"
        self.scheduler = PublishScheduler(self.db, jm, interval_sec=60.0)

    def _make_pending_schedule(self, scheduled_at: datetime, video_id: str = "vid_123") -> dict:
        s = self.db.create_schedule(
            project_slug="demo",
            channel_id="UC_CMT_1",
            title="Scheduled Video",
            mode="scheduled",
            scheduled_at=scheduled_at.isoformat(),
            status="UPLOADED",
            first_comment_text="Bạn nghĩ sao về cú lật này?",
        )
        return self.db.update_schedule(
            s["id"],
            youtube_video_id=video_id,
            comment_status="PENDING",
            youtube_privacy_status="private",
        )

    def test_force_private_unverified_defaults_false(self):
        with patch.dict("os.environ", {"FORCE_PRIVATE_UNVERIFIED": "false"}):
            status, notice = yp.resolve_privacy_payload(
                "scheduled", "2026-12-26T10:00:00Z", is_verified_audit=False
            )
        self.assertEqual(status["privacyStatus"], "private")
        self.assertEqual(status["publishAt"], "2026-12-26T10:00:00Z")
        self.assertIsNone(notice)

    def test_monitor_only_reads_uploaded_video_and_posts_once(self):
        now = datetime.now(timezone.utc)
        sched = self._make_pending_schedule(now - timedelta(minutes=3))
        self.db.create_schedule("demo", "UC_CMT_1", "Legacy", mode="scheduled",
                                scheduled_at=(now + timedelta(days=1)).isoformat(), status="QUEUED")
        yt = MagicMock()
        yt.videos.return_value.list.return_value.execute.return_value = {
            "items": [{"id": "vid_123", "status": {"uploadStatus": "processed", "privacyStatus": "public"}}]
        }
        with patch.object(yp, "_default_youtube_client", return_value=(yt, None)), \
             patch.object(yp, "get_or_create_secret_key", return_value=self.secret_key), \
             patch.object(yp, "post_first_comment", return_value={"ok": True, "comment_id": "c1"}) as comment:
            self.scheduler.tick()
            self.scheduler.tick()
            comment.assert_called_once()
            yt.videos.return_value.list.assert_called_once_with(part="status", id="vid_123")
        self.scheduler.job_manager.enqueue_publish.assert_not_called()
        saved = self.db.get_schedule(sched["id"])
        self.assertEqual(saved["comment_status"], "POSTED")
        self.assertEqual(saved["youtube_privacy_status"], "public")
        self.assertEqual(saved["youtube_publish_at"], "")

    def test_scheduled_video_still_private_stays_pending(self):
        now = datetime(2026, 12, 25, 12, 10, tzinfo=timezone.utc)
        sched = self._make_pending_schedule(now - timedelta(minutes=5))
        comment_calls = []

        res = self.scheduler.process_pending_comments(
            now=now,
            privacy_fn=lambda _c, _v, _db: "private",
            comment_fn=lambda *a: comment_calls.append(a) or {"ok": True, "status": "POSTED", "comment_id": "c1"},
        )
        self.assertEqual(comment_calls, [])
        self.assertEqual(res[0]["status"], "PENDING")
        updated = self.db.get_schedule(sched["id"])
        self.assertEqual(updated["comment_status"], "PENDING")
        self.assertEqual(updated["comment_id"], "")

    def test_video_flips_public_posts_once_and_is_idempotent(self):
        now = datetime(2026, 12, 25, 12, 10, tzinfo=timezone.utc)
        sched = self._make_pending_schedule(now - timedelta(minutes=5))
        calls = []

        def _fake_comment(vid, ch, db, text):
            calls.append((vid, text))
            return {"ok": True, "status": "POSTED", "comment_id": "cmt_999"}

        res1 = self.scheduler.process_pending_comments(
            now=now,
            privacy_fn=lambda _c, _v, _db: "public",
            comment_fn=_fake_comment,
        )
        self.assertEqual(len(calls), 1)
        self.assertEqual(res1[0]["status"], "POSTED")
        updated = self.db.get_schedule(sched["id"])
        self.assertEqual(updated["comment_status"], "POSTED")
        self.assertEqual(updated["comment_id"], "cmt_999")
        self.assertEqual(updated["first_comment_id"], "cmt_999")

        # Second tick must be idempotent and never post again
        res2 = self.scheduler.process_pending_comments(
            now=now + timedelta(minutes=1),
            privacy_fn=lambda _c, _v, _db: "public",
            comment_fn=_fake_comment,
        )
        self.assertEqual(res2, [])
        self.assertEqual(len(calls), 1)

    def test_missing_comment_scope_marks_skipped_without_crashing(self):
        now = datetime(2026, 12, 25, 12, 10, tzinfo=timezone.utc)
        self.db.update_channel_token("UC_CMT_1", self.ch_token_no_comment, status="ACTIVE")
        sched = self._make_pending_schedule(now - timedelta(minutes=5))

        res = self.scheduler.process_pending_comments(
            now=now,
            privacy_fn=lambda _c, _v, _db: "public",
            comment_fn=lambda vid, ch, db, text: yp.post_first_comment(
                vid, ch, db, text, secret_key=self.secret_key
            ),
        )
        self.assertEqual(res[0]["status"], "SKIPPED")
        updated = self.db.get_schedule(sched["id"])
        self.assertEqual(updated["comment_status"], "SKIPPED")
        self.assertIn("force-ssl", updated["comment_error"])

    def test_pending_comment_times_out_after_24h(self):
        now = datetime(2026, 12, 26, 15, 0, tzinfo=timezone.utc)
        sched = self._make_pending_schedule(now - timedelta(hours=25))

        res = self.scheduler.process_pending_comments(
            now=now,
            privacy_fn=lambda _c, _v, _db: "private",
        )
        self.assertEqual(res[0]["status"], "SKIPPED")
        self.assertEqual(res[0]["reason"], "timeout_24h")
        self.assertEqual(self.db.get_schedule(sched["id"])["comment_status"], "SKIPPED")


if __name__ == "__main__":
    unittest.main()
