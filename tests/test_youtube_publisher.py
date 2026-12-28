"""Unit tests for engine/youtube_publisher.py (100% mocked YouTube client)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from api.db import JobDB
from youtube_publisher import (
    PublishError,
    TokenExpiredError,
    compute_idempotency_key,
    decrypt_token,
    encrypt_token,
    get_or_create_secret_key,
    pacific_today_str,
    upload_video,
)


class _FakeHttp503(Exception):
    def __init__(self):
        super().__init__("503 Service Unavailable")
        self.resp = SimpleNamespace(status=503)


class _FakeInsertRequest:
    def __init__(self, body, fail_503_times=0, invalid_grant=False):
        self.body = body
        self.fail_503_times = fail_503_times
        self.invalid_grant = invalid_grant
        self.calls = 0

    def next_chunk(self):
        self.calls += 1
        if self.invalid_grant:
            raise RuntimeError("invalid_grant: Token has been expired or revoked.")
        if self.calls <= self.fail_503_times:
            raise _FakeHttp503()
        if self.calls == self.fail_503_times + 1:
            return SimpleNamespace(progress=lambda: 0.5), None
        return None, {"id": "yt_vid_12345"}


class _FakeYouTubeClient:
    def __init__(self, fail_503_times=0, invalid_grant=False):
        self.fail_503_times = fail_503_times
        self.invalid_grant = invalid_grant
        self.last_insert_body = None
        self.thumbnail_called = False

    def videos(self):
        parent = self

        class _V:
            def insert(self, part, body, media_body):
                parent.last_insert_body = body
                return _FakeInsertRequest(
                    body,
                    fail_503_times=parent.fail_503_times,
                    invalid_grant=parent.invalid_grant,
                )

        return _V()

    def thumbnails(self):
        parent = self

        class _T:
            def set(self, videoId, media_body):
                parent.thumbnail_called = True
                return SimpleNamespace(execute=lambda: {"items": []})

        return _T()


class TestYouTubePublisher(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db = JobDB(self.root / "studio.db")
        self.env_file = self.root / ".env"
        self.secret_key = get_or_create_secret_key(self.env_file)

        self.proj_dir = self.root / "projects" / "demo"
        (self.proj_dir / ".build_tmp").mkdir(parents=True, exist_ok=True)
        (self.proj_dir / "output.mp4").write_bytes(b"fake-mp4-binary-payload-for-hash")
        (self.proj_dir / ".build_tmp" / "qa_report.json").write_text(
            json.dumps({"status": "passed", "issues": []}),
            encoding="utf-8",
        )

        token_blob = encrypt_token({"token": "ya29.fake", "refresh_token": "1//fake"}, self.secret_key)
        self.db.upsert_channel("UC_TEST_1", "Test Channel", token_blob)

    def tearDown(self):
        self.tmp.cleanup()

    def test_fernet_encrypt_decrypt_and_env_key(self):
        raw = {"token": "ya29.secret_abc", "refresh_token": "1//refresh_xyz"}
        enc = encrypt_token(raw, self.secret_key)
        self.assertNotIn("ya29.secret_abc", enc)
        self.assertEqual(decrypt_token(enc, self.secret_key), raw)
        self.assertTrue(self.env_file.is_file())
        self.assertIn("STUDIO_SECRET_KEY=", self.env_file.read_text(encoding="utf-8"))

    def test_qa_warning_override_and_changed_video(self):
        from youtube_publisher import check_qa_gate
        report = self.proj_dir / ".build_tmp" / "qa_report.json"
        for status in ("warning", "failed"):
            report.write_text(json.dumps({"status": status, "video_sha256": "old"}))
            with self.assertRaises(PublishError):
                check_qa_gate(self.proj_dir)
            with self.assertRaises(PublishError):
                check_qa_gate(self.proj_dir, True, video_sha256="new")
        with self.assertRaises(PublishError):
            check_qa_gate(self.proj_dir, True)
        report.write_text('{"status":"warning"}')
        check_qa_gate(self.proj_dir, True)

    def test_blocks_when_qa_failed(self):
        (self.proj_dir / ".build_tmp" / "qa_report.json").write_text(
            json.dumps({"status": "failed", "issues": [{"type": "black"}]}),
            encoding="utf-8",
        )
        ch = self.db.get_channel("UC_TEST_1", include_token=True)
        with self.assertRaises(PublishError):
            upload_video(
                self.proj_dir,
                ch,
                self.db,
                title="Test",
                secret_key=self.secret_key,
                youtube_client_factory=lambda _t: (_FakeYouTubeClient(), None),
            )

    def test_idempotency_blocks_duplicate_upload(self):
        idem = compute_idempotency_key(self.proj_dir / "output.mp4", "UC_TEST_1")
        sched = self.db.create_schedule(
            project_slug="demo",
            channel_id="UC_TEST_1",
            title="Already Uploaded",
            status="UPLOADED",
            idempotency_key=idem,
        )
        self.db.update_schedule(sched["id"], youtube_video_id="existing_vid_999")

        ch = self.db.get_channel("UC_TEST_1", include_token=True)
        res = upload_video(
            self.proj_dir,
            ch,
            self.db,
            title="Duplicate Try",
            secret_key=self.secret_key,
            youtube_client_factory=lambda _t: (_FakeYouTubeClient(), None),
        )
        self.assertTrue(res["duplicate"])
        self.assertEqual(res["youtube_video_id"], "existing_vid_999")

    def test_blocks_when_daily_quota_exceeded(self):
        self.db.add_channel_quota_used("UC_TEST_1", pacific_today_str(), 9000)
        ch = self.db.get_channel("UC_TEST_1", include_token=True)
        with self.assertRaises(PublishError) as ctx:
            upload_video(
                self.proj_dir,
                ch,
                self.db,
                title="Quota Exceeded",
                secret_key=self.secret_key,
                youtube_client_factory=lambda _t: (_FakeYouTubeClient(), None),
            )
        self.assertIn("quota", str(ctx.exception).lower())

    def test_unverified_audit_forces_private_and_strips_publish_at(self):
        fake = _FakeYouTubeClient()
        ch = self.db.get_channel("UC_TEST_1", include_token=True)
        with patch.dict("os.environ", {"FORCE_PRIVATE_UNVERIFIED": "true"}):
            res = upload_video(
                self.proj_dir,
                ch,
                self.db,
                title="Scheduled Try",
                mode="scheduled",
                scheduled_at="2026-12-25T10:00:00Z",
                secret_key=self.secret_key,
                youtube_client_factory=lambda _t: (fake, None),
            )
        self.assertEqual(fake.last_insert_body["status"]["privacyStatus"], "private")
        self.assertNotIn("publishAt", fake.last_insert_body["status"])
        self.assertIsNotNone(res["audit_notice"])

    def test_invalid_grant_marks_channel_token_expired(self):
        fake = _FakeYouTubeClient(invalid_grant=True)
        ch = self.db.get_channel("UC_TEST_1", include_token=True)
        with self.assertRaises(TokenExpiredError):
            upload_video(
                self.proj_dir,
                ch,
                self.db,
                title="Expired Token",
                secret_key=self.secret_key,
                youtube_client_factory=lambda _t: (fake, None),
            )
        refreshed = self.db.get_channel("UC_TEST_1", include_token=False)
        self.assertEqual(refreshed["status"], "TOKEN_EXPIRED")

    def test_resumable_upload_retries_on_503_and_reports_progress(self):
        fake = _FakeYouTubeClient(fail_503_times=2)
        sched = self.db.create_schedule("demo", "UC_TEST_1", "Retry Video", status="UPLOADING")
        progress_events = []
        sleeps = []
        ch = self.db.get_channel("UC_TEST_1", include_token=True)
        res = upload_video(
            self.proj_dir,
            ch,
            self.db,
            title="Retry Video",
            schedule_id=sched["id"],
            secret_key=self.secret_key,
            youtube_client_factory=lambda _t: (fake, None),
            progress_cb=lambda pct, msg: progress_events.append((pct, msg)),
            sleep_fn=lambda s: sleeps.append(s),
        )
        self.assertEqual(res["youtube_video_id"], "yt_vid_12345")
        self.assertEqual(sleeps, [5, 15])
        saved = self.db.get_schedule(sched["id"])
        self.assertEqual(saved["status"], "UPLOADED")
        self.assertEqual(saved["youtube_video_id"], res["youtube_video_id"])
        self.assertEqual(saved["idempotency_key"], res["idempotency_key"])
        self.assertTrue(any(pct == 50 for pct, _ in progress_events))
        self.assertTrue(any(pct == 100 for pct, _ in progress_events))

    def test_upload_localized_video_sets_language_and_isolated_qa(self):
        (self.proj_dir / "output_vi.mp4").write_bytes(b"fake-vietnamese-mp4-binary")
        vi_qa = self.proj_dir / ".build_tmp" / "vi"
        vi_qa.mkdir(parents=True, exist_ok=True)
        (vi_qa / "qa_report.json").write_text(json.dumps({"status": "passed", "issues": []}), encoding="utf-8")

        fake = _FakeYouTubeClient()
        ch = self.db.get_channel("UC_TEST_1", include_token=True)
        res = upload_video(
            self.proj_dir,
            ch,
            self.db,
            title="Video Tiếng Việt",
            lang="vi",
            secret_key=self.secret_key,
            youtube_client_factory=lambda _t: (fake, None),
        )
        self.assertEqual(res["youtube_video_id"], "yt_vid_12345")
        self.assertEqual(fake.last_insert_body["snippet"]["defaultLanguage"], "vi")
        self.assertEqual(fake.last_insert_body["snippet"]["defaultAudioLanguage"], "vi")
        self.assertEqual(res["idempotency_key"], compute_idempotency_key(self.proj_dir / "output_vi.mp4", "UC_TEST_1"))

        # Non-VI EN upload must be rejected in Vietnamese-only edition
        with self.assertRaises(PublishError):
            upload_video(
                self.proj_dir,
                ch,
                self.db,
                title="Video English",
                lang="en",
                secret_key=self.secret_key,
                youtube_client_factory=lambda _t: (fake, None),
            )
        self.assertEqual(self.db.get_channel_uploads_used("UC_TEST_1", res.get("quota_date_pt") or self.db.get_channel("UC_TEST_1")["quota_date_pt"]), 1)

    def test_upload_merges_channel_defaults_description_tags_category(self):
        self.db.update_channel(
            "UC_TEST_1",
            default_description_footer="Đăng ký kênh Tuấn Mèo AI để xem thêm mẹo công nghệ!",
            default_tags=["TuanMeoAI", "AI", "CongNghe"],
            default_category_id="28",
        )
        ch = self.db.get_channel("UC_TEST_1", include_token=True)
        fake = _FakeYouTubeClient()
        res = upload_video(
            self.proj_dir,
            ch,
            self.db,
            title="Video AI Mới",
            description="Tóm tắt video ngắn. #Shorts",
            tags=["ai", "fmri"],
            secret_key=self.secret_key,
            youtube_client_factory=lambda _t: (fake, None),
        )
        self.assertEqual(res["youtube_video_id"], "yt_vid_12345")
        snip = fake.last_insert_body["snippet"]
        self.assertEqual(snip["categoryId"], "28")
        self.assertIn("Tóm tắt video ngắn. #Shorts", snip["description"])
        self.assertIn("Đăng ký kênh Tuấn Mèo AI", snip["description"])
        self.assertEqual(snip["tags"], ["ai", "fmri", "TuanMeoAI", "CongNghe"])

    def test_scheduled_upload_uses_private_publish_at_and_records_confirmation(self):
        from unittest.mock import MagicMock
        when = "2030-01-01T13:00:00+00:00"
        (self.proj_dir / "project.json").write_text(json.dumps({
            "scenes": [{"id": "opening", "durationSec": 5, "narration": "Hook"}]
        }), encoding="utf-8")
        self.db.update_channel("UC_TEST_1", is_verified_audit=True)
        sched = self.db.create_schedule("demo", "UC_TEST_1", "Test", mode="scheduled",
                                        scheduled_at=when, status="UPLOADING")
        yt = MagicMock()
        insert = yt.videos.return_value.insert
        insert.return_value.next_chunk.return_value = (None, {
            "id": "v1", "status": {"privacyStatus": "private", "publishAt": when, "uploadStatus": "uploaded"}
        })
        upload_video(self.proj_dir, self.db.get_channel("UC_TEST_1"), self.db, title="Test",
                     schedule_id=sched["id"], mode="scheduled", scheduled_at=when,
                     secret_key=self.secret_key, youtube_client_factory=lambda t: (yt, None))
        status = insert.call_args.kwargs["body"]["status"]
        self.assertEqual(status["privacyStatus"], "private")
        self.assertEqual(status["publishAt"], when)
        saved = self.db.get_schedule(sched["id"])
        snapshot = self.db.get_retention("v1")["snapshot"]
        self.assertTrue(snapshot["estimated"])
        self.assertEqual(snapshot["windows"][0]["scene_id"], "opening")
        self.assertEqual(saved["youtube_publish_at"], when)
        self.assertEqual(saved["youtube_upload_status"], "uploaded")
        self.assertEqual(saved["status"], "UPLOADED")

    def test_remote_publish_at_processing_and_missing_video(self):
        import youtube_publisher as yp
        from unittest.mock import MagicMock
        yt = MagicMock()
        req = yt.videos.return_value.list.return_value
        sched = self.db.create_schedule("demo", "UC_TEST_1", "Test", mode="scheduled",
                                        scheduled_at="2030-01-01T13:00:00+00:00", status="UPLOADED")
        self.db.update_schedule(sched["id"], youtube_video_id="v1", youtube_privacy_status="private")
        def sync(status):
            req.execute.return_value = {"items": [{"id": "v1", "status": status}] if status else []}
            yp.sync_channel_video_statuses("UC_TEST_1", self.db, secret_key=self.secret_key,
                                           youtube_client_factory=lambda t: (yt, None))
            return self.db.get_schedule(sched["id"])

        result = sync({"uploadStatus": "uploaded", "privacyStatus": "private", "publishAt": "2030-01-02T13:00:00Z"})
        self.assertEqual(result["youtube_publish_at"], "2030-01-02T13:00:00Z")
        self.assertEqual(result["scheduled_at"], "2030-01-01T13:00:00+00:00")
        self.assertEqual(result["youtube_upload_status"], "uploaded")
        self.assertEqual(sync({"uploadStatus": "processed", "privacyStatus": "public"})["youtube_publish_at"], "")
        self.assertEqual(sync({"uploadStatus": "rejected", "rejectionReason": "duplicate"})["youtube_status_reason"], "duplicate")
        self.assertEqual(sync(None)["youtube_upload_status"], "unavailable")
        self.assertEqual(self.db.get_channel_quota_used("UC_TEST_1", pacific_today_str()), 4)

    def test_draft_cannot_upload_a_different_render(self):
        import youtube_publisher as yp
        sched = self.db.create_schedule("demo", "UC_TEST_1", "Draft", approved_video_sha256="v1")
        path = self.proj_dir / "project.json"
        path.write_text(json.dumps({"approved_video_sha256": "v2"}))
        with patch("api.db.JobDB", return_value=self.db), patch.object(yp, "upload_video") as upload:
            with self.assertRaisesRegex(PublishError, "bản dựng khác"):
                yp.publish_from_cli(path, "UC_TEST_1", schedule_id=sched["id"])
            upload.assert_not_called()

    def test_publish_from_cli_duplicate_does_not_hit_unique_constraint(self):
        from unittest.mock import patch
        import youtube_publisher as yp

        s1 = self.db.create_schedule("demo", "UC_TEST_1", "First", language="vi")
        s2 = self.db.create_schedule("demo", "UC_TEST_1", "Second dup", language="vi")
        (self.proj_dir / "project.json").write_text(json.dumps({"meta": {"title": "Demo"}}), encoding="utf-8")
        idem = compute_idempotency_key(self.proj_dir / "output.mp4", "UC_TEST_1")
        self.db.update_schedule(s1["id"], status="UPLOADED", youtube_video_id="yt_orig_1", idempotency_key=idem)

        with patch.object(yp, "ROOT", self.root), patch("api.db.JobDB", return_value=self.db), patch.object(
            yp,
            "upload_video",
            return_value={
                "duplicate": True,
                "duplicate_of_schedule_id": s1["id"],
                "youtube_video_id": "yt_orig_1",
                "idempotency_key": idem,
                "audit_notice": None,
            },
        ):
            res = yp.publish_from_cli(self.proj_dir / "project.json", "UC_TEST_1", schedule_id=s2["id"])

        self.assertTrue(res["duplicate"])
        updated_s2 = self.db.get_schedule(s2["id"])
        self.assertEqual(updated_s2["status"], "SKIPPED_DUPLICATE")
        self.assertEqual(updated_s2["duplicate_of_schedule_id"], s1["id"])
        self.assertEqual(updated_s2["youtube_video_id"], "yt_orig_1")
        self.assertIsNone(updated_s2["idempotency_key"])
        self.assertIn("đã được đăng trước đó", updated_s2["error"])
        self.assertTrue((self.proj_dir / "output.mp4").exists())
        self.assertTrue((self.proj_dir / ".build_tmp").exists())

    def test_pa3_smart_retention_keeps_backgrounds_then_sweeps_old_public(self):
        from datetime import datetime, timedelta, timezone
        import youtube_publisher as yp

        scenes_dir = self.proj_dir / "scenes"
        scenes_dir.mkdir(exist_ok=True)
        (scenes_dir / "scene_01_bg.png").write_bytes(b"bg-bytes")
        (scenes_dir / "scene_01_fg.png").write_bytes(b"fg-bytes")
        (scenes_dir / "scene_01.png").write_bytes(b"comp-bytes")
        (self.proj_dir / "project.json").write_text(json.dumps({"meta": {"title": "PA3"}}), encoding="utf-8")

        # Phase 1: keep_backgrounds=True removes output/fg/comp but preserves *_bg.png
        yp.cleanup_uploaded_project_media(self.proj_dir, youtube_video_id="yt_pa3", keep_backgrounds=True)
        self.assertFalse((self.proj_dir / "output.mp4").exists())
        self.assertFalse((scenes_dir / "scene_01_fg.png").exists())
        self.assertFalse((scenes_dir / "scene_01.png").exists())
        self.assertTrue((scenes_dir / "scene_01_bg.png").exists())

        # Phase 2: private_draft or <7d public NOT swept; >7d public IS swept
        s = self.db.create_schedule("demo", "UC_TEST_1", "Old Public", language="vi")
        self.db.update_schedule(s["id"], status="UPLOADED", youtube_video_id="yt_pa3", youtube_privacy_status="private")
        future_now = datetime.now(timezone.utc) + timedelta(days=10)
        res_priv = yp.sweep_old_public_media(self.root / "projects", self.db, max_age_days=7, now=future_now)
        self.assertEqual(res_priv["swept"], 0)
        self.assertTrue((scenes_dir / "scene_01_bg.png").exists())

        self.db.update_schedule(s["id"], youtube_privacy_status="public")
        res_pub = yp.sweep_old_public_media(self.root / "projects", self.db, max_age_days=7, now=future_now)
        self.assertEqual(res_pub["swept"], 1)
        self.assertFalse((scenes_dir / "scene_01_bg.png").exists())
        meta = json.loads((self.proj_dir / "project.json").read_text(encoding="utf-8"))["meta"]
        self.assertEqual(meta["media_tier"], "metadata_only")

    def test_post_first_comment_scope_guard_and_quota(self):
        import youtube_publisher as yp

        class _CommentClient:
            def __init__(self):
                self.calls = []

            def commentThreads(self):
                parent = self

                class _CT:
                    def insert(self, part, body):
                        parent.calls.append((part, body))
                        return SimpleNamespace(execute=lambda: {"id": "cmt_001"})

                return _CT()

        ch = self.db.get_channel("UC_TEST_1", include_token=True)
        # Existing token in setUp has no scopes -> skips gracefully without calling API.
        ct_client = _CommentClient()
        res_skip = yp.post_first_comment(
            "yt_vid_1",
            ch,
            self.db,
            "Bạn nghĩ sao?",
            secret_key=self.secret_key,
            youtube_client_factory=lambda _t: (ct_client, None),
        )
        self.assertFalse(res_skip["ok"])
        self.assertEqual(res_skip["reason"], "scope_missing")
        self.assertEqual(len(ct_client.calls), 0)

        # Grant COMMENT_SCOPE -> posts comment and charges 50 quota units.
        tok = encrypt_token(
            {"token": "ya29.ok", "refresh_token": "1//ok", "scopes": list(yp.YOUTUBE_SCOPES)},
            self.secret_key,
        )
        self.db.update_channel_token("UC_TEST_1", tok, status="ACTIVE")
        ch = self.db.get_channel("UC_TEST_1", include_token=True)
        res_ok = yp.post_first_comment(
            "yt_vid_1",
            ch,
            self.db,
            "Bạn thấy sự thật này thế nào?",
            secret_key=self.secret_key,
            youtube_client_factory=lambda _t: (ct_client, None),
        )
        self.assertTrue(res_ok["ok"])
        self.assertEqual(res_ok["comment_id"], "cmt_001")
        self.assertEqual(len(ct_client.calls), 1)
        self.assertEqual(
            ct_client.calls[0][1]["snippet"]["topLevelComment"]["snippet"]["textOriginal"],
            "Bạn thấy sự thật này thế nào?",
        )
        ch_after = self.db.get_channel("UC_TEST_1")
        self.assertEqual(ch_after["quota_used"], yp.COMMENT_QUOTA_COST)

    def test_publish_from_cli_and_sync_auto_post_first_comment_once(self):
        from unittest.mock import patch
        import youtube_publisher as yp

        tok = encrypt_token(
            {"token": "ya29.ok", "refresh_token": "1//ok", "scopes": list(yp.YOUTUBE_SCOPES)},
            self.secret_key,
        )
        self.db.update_channel_token("UC_TEST_1", tok, status="ACTIVE")
        (self.proj_dir / "project.json").write_text(json.dumps({"meta": {"title": "Demo"}}), encoding="utf-8")

        posted: list[tuple[str, str]] = []

        def _fake_post(vid, _ch, _db, text, **_kw):
            posted.append((vid, text))
            return {"ok": True, "comment_id": f"cmt_{len(posted)}"}

        # 1) Private draft upload must NOT comment immediately.
        source = self.proj_dir / "scenes" / "scene_01.mp4"
        source.parent.mkdir(exist_ok=True)
        source.write_bytes(b"source")
        s_priv = self.db.create_schedule(
            "demo",
            "UC_TEST_1",
            "Private Draft",
            mode="private_draft",
            first_comment_text="Câu hỏi riêng tư?",
        )
        with patch.object(yp, "ROOT", self.root), patch("api.db.JobDB", return_value=self.db), patch.object(
            yp,
            "upload_video",
            return_value={
                "duplicate": False,
                "youtube_video_id": "yt_priv_1",
                "privacy_status": "private",
                "idempotency_key": "idem_priv_1",
                "audit_notice": None,
            },
        ), patch.object(yp, "post_first_comment", side_effect=_fake_post):
            yp.publish_from_cli(self.proj_dir / "project.json", "UC_TEST_1", schedule_id=s_priv["id"])
        self.assertEqual(posted, [])
        self.assertTrue(source.exists())
        self.assertTrue((self.proj_dir / "output.mp4").exists())
        self.assertTrue((self.proj_dir / ".build_tmp").exists())

        # 2) Public upload DOES comment immediately and saves first_comment_id.
        s_pub = self.db.create_schedule(
            "demo",
            "UC_TEST_1",
            "Public Video",
            mode="public",
            first_comment_text="Câu hỏi công khai?",
        )
        with patch.object(yp, "ROOT", self.root), patch("api.db.JobDB", return_value=self.db), patch.object(
            yp,
            "upload_video",
            return_value={
                "duplicate": False,
                "youtube_video_id": "yt_pub_1",
                "privacy_status": "public",
                "idempotency_key": "idem_pub_1",
                "audit_notice": None,
            },
        ), patch.object(yp, "post_first_comment", side_effect=_fake_post):
            yp.publish_from_cli(self.proj_dir / "project.json", "UC_TEST_1", schedule_id=s_pub["id"])
        self.assertEqual(posted, [("yt_pub_1", "Câu hỏi công khai?")])
        self.assertEqual(self.db.get_schedule(s_pub["id"])["first_comment_id"], "cmt_1")

        # 3) Unchecked auto-comment (first_comment_text="") on a public schedule must NOT fall back to SEO comment.
        (self.proj_dir / ".build_tmp").mkdir(parents=True, exist_ok=True)
        (self.proj_dir / ".build_tmp" / "seo.json").write_text(
            json.dumps({"pinned_comment": "SEO comment should be ignored when unchecked"}),
            encoding="utf-8",
        )
        s_off = self.db.create_schedule("demo", "UC_TEST_1", "No Comment", mode="public", first_comment_text="")
        with patch.object(yp, "ROOT", self.root), patch("api.db.JobDB", return_value=self.db), patch.object(
            yp,
            "upload_video",
            return_value={
                "duplicate": False,
                "youtube_video_id": "yt_off_1",
                "privacy_status": "public",
                "idempotency_key": "idem_off_1",
                "audit_notice": None,
            },
        ), patch.object(yp, "post_first_comment", side_effect=_fake_post):
            yp.publish_from_cli(self.proj_dir / "project.json", "UC_TEST_1", schedule_id=s_off["id"])
        self.assertEqual(len(posted), 1)

        # 4) Sync detects yt_priv_1 turned public -> posts ONCE; second sync does NOT repost.
        class _SyncClient:
            def videos(self):
                class _V:
                    def list(self, part, id):
                        return SimpleNamespace(
                            execute=lambda: {
                                "items": [
                                    {"id": "yt_priv_1", "status": {"privacyStatus": "public"}},
                                    {"id": "yt_pub_1", "status": {"privacyStatus": "public"}},
                                ]
                            }
                        )

                return _V()

        with patch.object(yp, "post_first_comment", side_effect=_fake_post):
            r1 = yp.sync_channel_video_statuses(
                "UC_TEST_1",
                self.db,
                secret_key=self.secret_key,
                youtube_client_factory=lambda _t: (_SyncClient(), None),
            )
            r2 = yp.sync_channel_video_statuses(
                "UC_TEST_1",
                self.db,
                secret_key=self.secret_key,
                youtube_client_factory=lambda _t: (_SyncClient(), None),
            )
        self.assertEqual(r1["comments_posted"], 1)
        self.assertEqual(r2["comments_posted"], 0)
        self.assertEqual(posted, [("yt_pub_1", "Câu hỏi công khai?"), ("yt_priv_1", "Câu hỏi riêng tư?")])
        self.assertEqual(self.db.get_schedule(s_priv["id"])["first_comment_id"], "cmt_2")
        self.assertTrue(self.db.get_schedule(s_priv["id"])["first_comment_posted_at"])
        self.assertIn("Chuyện lạ", yp.build_default_first_comment("Chuyện lạ"))

    def test_default_youtube_client_refreshes_with_granted_scopes_only(self) -> None:
        from unittest.mock import MagicMock, patch
        import youtube_publisher as yp

        old_scopes = [
            "https://www.googleapis.com/auth/youtube.upload",
            "https://www.googleapis.com/auth/youtube.readonly",
            "https://www.googleapis.com/auth/yt-analytics.readonly",
        ]
        token_data = {"refresh_token": "r", "token": "t", "scopes": old_scopes}
        fake_creds = MagicMock()
        fake_creds.expired = True
        fake_creds.refresh_token = "r"
        fake_creds.to_json.return_value = json.dumps(token_data)
        with (
            patch("google.oauth2.credentials.Credentials.from_authorized_user_info", return_value=fake_creds) as mock_from,
            patch("googleapiclient.discovery.build", return_value=MagicMock()),
        ):
            yp._default_youtube_client(token_data)
        mock_from.assert_called_once_with(token_data, old_scopes)
        fake_creds.refresh.assert_called_once()


if __name__ == "__main__":
    unittest.main()
