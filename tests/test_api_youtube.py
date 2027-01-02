"""API endpoint tests for Phase 5 YouTube, AI SEO, and Publish Scheduler."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from api.app import create_app
from api.db import JobDB
from api.job_manager import JobManager
from api.paths import StudioPaths
from api.publish_scheduler import PublishScheduler
from youtube_publisher import encrypt_token, get_or_create_secret_key


class TestYouTubeAPI(unittest.TestCase):
    def setUp(self):
        # Existing tests cover the explicit private lock; the unlocked default is tested separately.
        env_patch = patch.dict("os.environ", {"FORCE_PRIVATE_UNVERIFIED": "true"})
        env_patch.start()
        self.addCleanup(env_patch.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.paths = StudioPaths(root=self.root)
        self.paths.projects_dir.mkdir(parents=True, exist_ok=True)
        self.proj_dir = self.paths.projects_dir / "demo_yt"
        (self.proj_dir / "scenes").mkdir(parents=True, exist_ok=True)
        (self.proj_dir / "project.json").write_text(
            json.dumps(
                {
                    "engine": "media",
                    "meta": {"title": "Demo YouTube"},
                    "scenes": [{"id": "scene_01", "narration": "Hello world."}],
                }
            ),
            encoding="utf-8",
        )

        self.db = JobDB(self.paths.db_path)
        self.secret_key = get_or_create_secret_key(self.paths.env_file)
        self.raw_token_secret = "ya29.TOP_SECRET_OAUTH_TOKEN_NEVER_LEAK"
        self.encrypted = encrypt_token(
            {"token": self.raw_token_secret, "refresh_token": "1//TOP_SECRET_REFRESH"},
            self.secret_key,
        )
        self.db.upsert_channel("UC_API_1", "TuanMeo Channel", self.encrypted)

    def tearDown(self):
        self.tmp.cleanup()

    def _make_client(self):
        def noop_cmd(_job):
            return [sys.executable, "-c", "print('[PROGRESS] 100%', flush=True)"]

        manager = JobManager(db=self.db, paths=self.paths, render_concurrency=1, command_builder=noop_cmd)
        app = create_app(paths=self.paths, job_manager=manager)
        return TestClient(app), manager

    def test_channels_endpoints_never_leak_oauth_token(self):
        client, _ = self._make_client()
        with client:
            r = client.get("/api/youtube/channels")
            self.assertEqual(r.status_code, 200)
            self.assertNotIn(self.raw_token_secret, r.text)
            self.assertNotIn(self.encrypted, r.text)
            self.assertNotIn("encrypted_token", r.text)
            ch = r.json()["channels"][0]
            self.assertEqual(ch["id"], "UC_API_1")
            self.assertFalse(ch["is_verified_audit"])
            self.assertEqual(ch["quota_remaining"], 10000)

            r_patch = client.patch("/api/youtube/channels/UC_API_1", json={"is_verified_audit": True})
            self.assertEqual(r_patch.status_code, 200)
            self.assertTrue(r_patch.json()["channel"]["is_verified_audit"])
            self.assertNotIn("encrypted_token", r_patch.text)

            r_del = client.delete("/api/youtube/channels/UC_API_1")
            self.assertEqual(r_del.status_code, 200)
            self.assertEqual(client.get("/api/youtube/channels").json()["channels"], [])

    def test_multichannel_batch_publish_partial_success_and_spacing_warning(self):
        self.db.upsert_channel("UC_API_VN", "Kênh VN", self.encrypted, avatar_url="https://example.com/vn.png")
        self.db.update_channel("UC_API_VN", is_verified_audit=True, default_language="vi")
        client, _ = self._make_client()
        with client:
            # Schedule presets endpoint (VI-only: vn_tech primary + vn_roblox secondary)
            r_presets = client.get("/api/youtube/schedule-presets")
            self.assertEqual(r_presets.status_code, 200)
            preset_ids = [p["id"] for p in r_presets.json()["presets"]]
            self.assertEqual(preset_ids, ["vn_tech", "vn_roblox"])
            self.assertNotIn("en_us", preset_ids)
            r_primary = client.get("/api/youtube/schedule-presets?include_secondary=false")
            self.assertEqual([p["id"] for p in r_primary.json()["presets"]], ["vn_tech"])
            self.assertEqual(client.get("/api/youtube/channels").json()["channels"][0]["quota_buckets"]["uploads_limit"], 100)

            # First schedule at 20:00 GMT+7
            r1 = client.post(
                "/api/publish-schedules",
                json={
                    "project_slug": "demo_yt",
                    "channel_id": "UC_API_VN",
                    "language": "vi",
                    "title": "Video 1",
                    "mode": "scheduled",
                    "scheduled_at": "2027-01-10T20:00",
                    "timezone": "Asia/Ho_Chi_Minh",
                },
            )
            self.assertEqual(r1.status_code, 200)
            self.assertIsNone(r1.json()["warning"])
            self.assertEqual(r1.json()["schedule"]["language"], "vi")
            self.assertIn("2027-01-10T13:00:00", r1.json()["schedule"]["scheduled_at"])

            # Batch publish: 1 valid VN (within 4h -> spacing warning) + 1 missing channel -> partial success
            r_batch = client.post(
                "/api/publish-schedules/batch",
                json={
                    "items": [
                        {
                            "project_slug": "demo_yt",
                            "channel_id": "UC_API_VN",
                            "language": "vi",
                            "title": "Video 2 close",
                            "mode": "scheduled",
                            "scheduled_at": "2027-01-10T22:00",
                            "timezone": "Asia/Ho_Chi_Minh",
                        },
                        {
                            "project_slug": "demo_yt",
                            "channel_id": "UC_NON_EXISTENT",
                            "language": "vi",
                            "title": "Video VI fail",
                            "mode": "private_draft",
                        },
                    ],
                    "upload_now": False,
                },
            )
            self.assertEqual(r_batch.status_code, 200)
            body = r_batch.json()
            self.assertEqual(body["succeeded"], 1)
            self.assertEqual(body["failed"], 1)
            self.assertTrue(body["results"][0]["ok"])
            self.assertIsNotNone(body["results"][0]["warning"])
            self.assertFalse(body["results"][1]["ok"])
            self.assertIn("not found", body["results"][1]["error"].lower())

    def test_oauth_callback_forwards_matching_pkce_code_verifier(self):
        from unittest.mock import patch

        captured: dict[str, object] = {}

        def fake_build_auth_url(secrets_file, redirect_uri, state=None, code_verifier=None):
            captured["auth_state"] = state
            captured["auth_verifier"] = code_verifier
            return f"https://accounts.google.com/o/oauth2/auth?state={state}", state

        def fake_exchange(secrets_file, redirect_uri, code, code_verifier=None):
            captured["cb_code"] = code
            captured["cb_verifier"] = code_verifier
            return {
                "channel_id": "UC_PKCE_1",
                "title": "PKCE Channel",
                "avatar_url": "",
                "token_data": {"token": "ya29.fake_pkce"},
            }

        client, _ = self._make_client()
        with client, patch("api.routes.youtube.build_auth_url", side_effect=fake_build_auth_url), patch(
            "api.routes.youtube.exchange_code_for_channel", side_effect=fake_exchange
        ):
            r_auth = client.get("/api/youtube/auth-url")
            self.assertEqual(r_auth.status_code, 200)
            state = r_auth.json()["state"]
            self.assertTrue(captured["auth_verifier"])

            r_cb = client.get(
                f"/api/youtube/callback?state={state}&code=fake_code_123",
                follow_redirects=False,
            )
            self.assertEqual(r_cb.status_code, 302)
            self.assertEqual(captured["cb_verifier"], captured["auth_verifier"])
            self.assertEqual(captured["cb_code"], "fake_code_123")
            ch = self.db.get_channel("UC_PKCE_1", include_token=False)
            self.assertIsNotNone(ch)

    def test_channel_defaults_patch_and_sync_profile(self):
        from unittest.mock import patch

        client, _ = self._make_client()
        with client:
            r_patch = client.patch(
                "/api/youtube/channels/UC_API_1",
                json={
                    "default_language": "vi",
                    "default_category_id": "28",
                    "default_tags": ["tuanmeoai", "ai"],
                    "default_description_footer": "Footer test",
                },
            )
            self.assertEqual(r_patch.status_code, 200)
            ch = r_patch.json()["channel"]
            self.assertEqual(ch["default_category_id"], "28")
            self.assertEqual(ch["default_tags"], ["tuanmeoai", "ai"])
            self.assertEqual(ch["default_description_footer"], "Footer test")

            with patch(
                "api.routes.youtube.fetch_channel_snippet",
                return_value={
                    "channel_id": "UC_API_1",
                    "title": "TuanMeo AI Synced",
                    "description": "Synced description from YouTube",
                    "avatar_url": "https://example.com/a.png",
                },
            ):
                r_sync = client.post("/api/youtube/channels/UC_API_1/sync-profile")
                self.assertEqual(r_sync.status_code, 200)
                body = r_sync.json()
                self.assertEqual(body["fetched_description"], "Synced description from YouTube")
                self.assertEqual(body["channel"]["default_description_footer"], "Synced description from YouTube")
                self.assertEqual(body["channel"]["title"], "TuanMeo AI Synced")

    def test_publish_claim_and_restart(self):
        from api.db import ScheduleConflict
        sched = self.db.create_schedule("demo_yt", "UC_API_1", "Test", status="DRAFT")
        params = {"schedule_id": sched["id"], "channel_id": "UC_API_1"}
        job = self.db.create_job("stage", "demo_yt", "publish", params)
        with self.assertRaises(ScheduleConflict):
            JobDB(self.paths.db_path).create_job("stage", "demo_yt", "publish", params)
        self.assertEqual(self.db.recover_stale_jobs()["requeued"], [job["id"]])
        self.db.update_job(job["id"], status="RUNNING")
        self.db.update_schedule(sched["id"], idempotency_key="reserved")
        self.assertEqual(self.db.recover_stale_jobs()["requeued"], [])
        self.assertEqual(self.db.get_schedule(sched["id"])["status"], "FAILED")
        with self.assertRaises(ScheduleConflict):
            self.db.create_job("stage", "demo_yt", "publish", params)

    def test_direct_upload_and_no_local_dispatch(self):
        client, manager = self._make_client()
        body = {"project_slug": "demo_yt", "channel_id": "UC_API_1", "title": "Short",
                "mode": "scheduled", "scheduled_at": "2030-01-01T20:00"}
        with client:
            self.assertEqual(client.post("/api/youtube/uploads", json=body).status_code, 409)
            self.db.update_channel("UC_API_1", is_verified_audit=True)
            self.assertEqual(client.post("/api/youtube/uploads", json={**body, "scheduled_at": "2020-01-01T20:00"}).status_code, 400)
            result = client.post("/api/youtube/uploads", json=body)
            self.assertEqual(result.status_code, 200, result.text)
            data = result.json()
            self.assertEqual(data["job"]["stage"], "publish")
            self.assertEqual(data["schedule"]["scheduled_at"], "2030-01-01T13:00:00+00:00")
            self.assertEqual(client.post("/api/youtube/uploads", json=body).status_code, 409)
            self.assertEqual(len(self.db.list_schedules()), 1)
            self.assertEqual(manager.db.list_jobs()[0]["params"]["schedule_id"], data["schedule"]["id"])

    def test_unverified_channel_can_schedule_when_lock_off(self):
        client, _ = self._make_client()
        body = {"project_slug": "demo_yt", "channel_id": "UC_API_1", "title": "Short",
                "mode": "scheduled", "scheduled_at": "2030-01-01T20:00"}
        with patch.dict("os.environ", {"FORCE_PRIVATE_UNVERIFIED": "false"}), client:
            ch = client.get("/api/youtube/channels").json()["channels"][0]
            self.assertFalse(ch["is_verified_audit"])
            self.assertTrue(ch["can_schedule"])
            result = client.post("/api/youtube/uploads", json=body)
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()["schedule"]["mode"], "scheduled")
            self.assertEqual(result.json()["schedule"]["scheduled_at"], "2030-01-01T13:00:00+00:00")

    def test_seo_and_publish_schedule_lifecycle_and_scheduler_tick(self):
        client, manager = self._make_client()
        with client:
            r_seo = client.post("/api/projects/demo_yt/seo-generate")
            self.assertEqual(r_seo.status_code, 200)
            self.assertEqual(r_seo.json()["job"]["stage"], "seo")

            # Unverified channel forces private_draft even if scheduled requested
            r_create = client.post(
                "/api/publish-schedules",
                json={
                    "project_slug": "demo_yt",
                    "channel_id": "UC_API_1",
                    "title": "My Short",
                    "description": "Desc #Shorts",
                    "tags": ["roblox", "shorts"],
                    "mode": "scheduled",
                    "scheduled_at": "2020-01-01T00:00:00+00:00",
                },
            )
            self.assertEqual(r_create.status_code, 200, r_create.text)
            sched = r_create.json()["schedule"]
            self.assertEqual(sched["mode"], "private_draft")
            self.assertIsNone(sched["scheduled_at"])

            # Patch schedule & trigger upload-now
            r_upd = client.patch(f"/api/publish-schedules/{sched['id']}", json={"title": "My Updated Short"})
            self.assertEqual(r_upd.status_code, 200)
            self.assertEqual(r_upd.json()["schedule"]["title"], "My Updated Short")

            r_up = client.post(f"/api/publish-schedules/{sched['id']}/upload-now")
            self.assertEqual(r_up.status_code, 200)
            self.assertEqual(r_up.json()["job"]["stage"], "publish")
            self.assertNotIn(self.raw_token_secret, r_up.text)

            self.assertEqual(client.post(f"/api/publish-schedules/{sched['id']}/upload-now").status_code, 409)
            self.db.update_channel("UC_API_1", is_verified_audit=True)
            expired = self.db.create_schedule("demo_yt", "UC_API_1", "Late", mode="scheduled",
                                              scheduled_at="2020-01-01T00:00:00+00:00")
            # Legacy records must never start an upload on a monitor tick.
            due = self.db.create_schedule(
                project_slug="demo_yt",
                channel_id="UC_API_1",
                title="Due Video",
                mode="scheduled",
                scheduled_at="2030-01-01T00:00:00+00:00",
                status="QUEUED",
            )
            scheduler = PublishScheduler(db=self.db, job_manager=manager, interval_sec=60.0)
            self.assertEqual(scheduler.tick(), [])
            self.assertEqual(self.db.get_schedule(expired["id"])["status"], "QUEUED")
            self.assertEqual(self.db.get_schedule(due["id"])["status"], "QUEUED")

            # Delete schedule
            r_del = client.delete(f"/api/publish-schedules/{sched['id']}")
            self.assertEqual(r_del.status_code, 200)

            self.db.update_channel("UC_API_1", is_verified_audit=False)
            # push_to_youtube_now must NOT enqueue for unverified channel
            r_unv = client.post(
                "/api/publish-schedules",
                json={
                    "project_slug": "demo_yt",
                    "channel_id": "UC_API_1",
                    "title": "Unverified Push Test",
                    "mode": "scheduled",
                    "scheduled_at": "2030-01-01T13:00:00+00:00",
                    "push_to_youtube_now": True,
                },
            )
            self.assertEqual(r_unv.status_code, 200)
            self.assertIsNone(r_unv.json()["job"])
            self.assertEqual(r_unv.json()["schedule"]["mode"], "private_draft")

            # push_to_youtube_now MUST immediately enqueue publish job for audit-verified channel
            self.db.update_channel("UC_API_1", is_verified_audit=True)
            r_ver = client.post(
                "/api/publish-schedules",
                json={
                    "project_slug": "demo_yt",
                    "channel_id": "UC_API_1",
                    "title": "Verified Push Test",
                    "mode": "scheduled",
                    "scheduled_at": "2030-01-01T13:00:00+00:00",
                    "push_to_youtube_now": True,
                },
            )
            self.assertEqual(r_ver.status_code, 200)
            self.assertIsNotNone(r_ver.json()["job"])
            self.assertEqual(r_ver.json()["job"]["stage"], "publish")
            self.assertEqual(r_ver.json()["schedule"]["status"], "UPLOADING")


if __name__ == "__main__":
    unittest.main()
