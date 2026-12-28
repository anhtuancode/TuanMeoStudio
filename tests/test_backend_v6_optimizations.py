from __future__ import annotations

import json
import struct
import sys
import tempfile
import unittest
import zlib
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
from api.version import APP_VERSION
from engine.error_translator import translate_error
from engine.localization import summarize_project_localizations
from engine.style_presets import DEFAULT_STYLE_PRESETS, seed_default_styles, slugify_vi
from cryptography.fernet import Fernet
from engine.youtube_publisher import encrypt_token, sync_channel_video_statuses


def _make_png_bytes() -> bytes:
    """Return a valid 2x2 RGB PNG using only Python stdlib."""
    def _chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
    raw = b"\x00\x4f\x46\xe5\x4f\x46\xe5\x00\x4f\x46\xe5\x4f\x46\xe5"
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw)) + _chunk(b"IEND", b"")


class TestBackendV6Optimizations(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.tmp.name)
        (self.root / "projects").mkdir()
        (self.root / "styles").mkdir()
        self.paths = StudioPaths(root=self.root)
        self.app = create_app(paths=self.paths)
        self.client = TestClient(self.app)
        self.db: JobDB = self.app.state.db

    def tearDown(self) -> None:
        self.client.close()
        self.app.state.job_manager.shutdown()
        self.tmp.cleanup()

    def _create_bilingual_project(self, slug: str, with_en_qa: str = "passed", with_vi_qa: str = "passed") -> Path:
        proj_dir = self.paths.projects_dir / slug
        (proj_dir / "scenes").mkdir(parents=True)
        data = {
            "meta": {"title": f"Title {slug}", "language": "vi", "style": "tech_ai"},
            "style_ref": "tech_ai",
            "scenes": [
                {"id": "scene_01", "narration": "Xin chao", "image_prompt": "Prompt 1"},
                {"id": "scene_02", "narration": "Tam biet", "image_prompt": "Prompt 2"},
            ],
            "localizations": {
                "vi": {"enabled": True, "scenes_text": {"scene_01": {"narration": "Xin chao"}}},
                "en": {"enabled": True, "scenes_text": {"scene_01": {"narration": "Hello"}}},
            },
        }
        (proj_dir / "project.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        if with_vi_qa:
            (proj_dir / "output_vi.mp4").write_bytes(b"fake-vi-mp4")
            vi_tmp = proj_dir / ".build_tmp" / "vi"
            vi_tmp.mkdir(parents=True, exist_ok=True)
            (vi_tmp / "qa_report.json").write_text(
                json.dumps({"status": with_vi_qa, "issues": [], "metrics": {"duration_s": 28.5}}),
                encoding="utf-8",
            )
            (vi_tmp / "subtitles.srt").write_text("1\n00:00:00,000 --> 00:00:02,000\nHi\n", encoding="utf-8")
        if with_en_qa:
            (proj_dir / "output_en.mp4").write_bytes(b"fake-en-mp4")
            en_tmp = proj_dir / ".build_tmp" / "en"
            en_tmp.mkdir(parents=True, exist_ok=True)
            (en_tmp / "qa_report.json").write_text(
                json.dumps({"status": with_en_qa, "issues": [], "metrics": {"duration_s": 30.2}}),
                encoding="utf-8",
            )
            (en_tmp / "subtitles.ass").write_text("[Script Info]\n", encoding="utf-8")
        return proj_dir

    # 1. Bilingual lang_status, overall_qa_status, ready_outputs_count vs legacy
    def test_bilingual_and_legacy_qa_aggregation(self) -> None:
        self._create_bilingual_project("bi_pass", with_vi_qa="passed", with_en_qa="passed")
        self._create_bilingual_project("bi_warn", with_vi_qa="passed", with_en_qa="warning")

        # Legacy single-language project without localizations
        legacy_dir = self.paths.projects_dir / "legacy_proj"
        (legacy_dir / "scenes").mkdir(parents=True)
        (legacy_dir / "project.json").write_text(
            json.dumps({"meta": {"title": "Legacy", "language": "vi"}, "scenes": [{"id": "scene_01", "narration": "A"}]}),
            encoding="utf-8",
        )
        (legacy_dir / "output.mp4").write_bytes(b"legacy-mp4")
        (legacy_dir / ".build_tmp").mkdir(parents=True)
        (legacy_dir / ".build_tmp" / "qa_report.json").write_text(
            json.dumps({"status": "passed", "issues": [], "metrics": {"duration_s": 15.0}}),
            encoding="utf-8",
        )

        resp = self.client.get("/api/projects")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        # VI-only: bi_pass (1) + bi_warn (1) + legacy_proj (1) = 3 outputs across 3 projects
        self.assertEqual(body["ready_outputs_count"], 3)
        self.assertEqual(body["ready_vi_outputs_count"], 2)
        self.assertEqual(body["ready_projects_count"], 3)

        by_slug = {p["slug"]: p for p in body["projects"]}
        self.assertEqual(by_slug["bi_pass"]["overall_qa_status"], "passed")
        self.assertEqual(by_slug["bi_pass"]["qa_status"], "passed")
        self.assertEqual(by_slug["bi_pass"]["ready_outputs_count"], 1)
        self.assertTrue(by_slug["bi_pass"]["lang_status"]["vi"]["video_ready"])
        self.assertTrue(by_slug["bi_pass"]["lang_status"]["vi"]["has_srt"])
        self.assertNotIn("en", by_slug["bi_pass"]["lang_status"])

        self.assertEqual(by_slug["bi_warn"]["overall_qa_status"], "passed")
        self.assertEqual(by_slug["legacy_proj"]["overall_qa_status"], "passed")
        self.assertEqual(by_slug["legacy_proj"]["ready_outputs_count"], 1)

        detail = self.client.get("/api/projects/bi_pass").json()
        self.assertEqual(detail["overall_qa_status"], "passed")
        self.assertEqual(list(detail["lang_status"].keys()), ["vi"])
        self.assertNotIn("en", detail["localizations"])

    # 2. YouTube videos.list(part="status") sync
    def test_sync_channel_video_statuses_and_endpoint(self) -> None:
        secret_key = Fernet.generate_key()
        enc_tok = encrypt_token({"token": "fake"}, secret_key)
        self.db.upsert_channel("UC_SYNC", "Sync Channel", encrypted_token=enc_tok)
        self.db.update_channel("UC_SYNC", default_language="vi")
        s1 = self.db.create_schedule("bi_pass", "UC_SYNC", "Video 1", language="vi")
        self.db.update_schedule(s1["id"], status="UPLOADED", youtube_video_id="vid_abc", youtube_privacy_status="private")

        class _FakeExec:
            def execute(self):
                return {"items": [{"id": "vid_abc", "status": {"privacyStatus": "public"}}]}

        class _FakeVideos:
            def list(self, **kwargs):
                assert kwargs.get("part") == "status"
                assert kwargs.get("id") == "vid_abc"
                return _FakeExec()

        class _FakeYT:
            def videos(self):
                return _FakeVideos()

        res = sync_channel_video_statuses(
            "UC_SYNC",
            self.db,
            secret_key=secret_key,
            youtube_client_factory=lambda _t: (_FakeYT(), None),
        )
        self.assertEqual(res["checked"], 1)
        self.assertEqual(res["updated"], 1)
        self.assertEqual(res["statuses"]["vid_abc"], "public")
        updated = self.db.get_schedule(s1["id"])
        self.assertEqual(updated["youtube_privacy_status"], "public")
        self.assertIsNotNone(updated["last_synced_at"])

        with patch("api.routes.youtube.sync_channel_video_statuses", return_value={"channel_id": "UC_SYNC", "checked": 1, "updated": 0, "statuses": {}}):
            ep = self.client.post("/api/youtube/channels/UC_SYNC/sync-videos")
            self.assertEqual(ep.status_code, 200)
            self.assertEqual(ep.json()["checked"], 1)

    # 3. SKIPPED_DUPLICATE migration & ?include_skipped filter
    def test_skipped_duplicate_migration_and_filter(self) -> None:
        self.db.upsert_channel("UC_DUP", "Dup Channel", encrypted_token="enc_tok")
        self.db.update_channel("UC_DUP", default_language="vi")
        orig = self.db.create_schedule("demo", "UC_DUP", "Orig", language="vi")
        dup = self.db.create_schedule("demo", "UC_DUP", "Dup", language="vi")
        self.db.update_schedule(orig["id"], status="UPLOADED", youtube_video_id="yt_111", idempotency_key="sha:UC_DUP")
        self.db.update_schedule(
            dup["id"],
            status="UPLOADED",
            youtube_video_id="yt_111",
            error="Video đã được đăng trước đó (id=yt_111), bỏ qua upload trùng.",
        )

        migrated = self.db.migrate_duplicate_schedules()
        self.assertEqual(migrated, 1)

        dup_row = self.db.get_schedule(dup["id"])
        self.assertEqual(dup_row["status"], "SKIPPED_DUPLICATE")
        self.assertEqual(dup_row["duplicate_of_schedule_id"], orig["id"])

        all_resp = self.client.get("/api/publish-schedules?include_skipped=true").json()["schedules"]
        filtered_resp = self.client.get("/api/publish-schedules?include_skipped=false").json()["schedules"]
        self.assertEqual(len(all_resp), 2)
        self.assertEqual(len(filtered_resp), 1)
        self.assertEqual(filtered_resp[0]["id"], orig["id"])

    # 4. Seed 4 default styles, Vietnamese auto-slug, PATCH /meta, bilingual generate
    def test_styles_seed_auto_slug_and_patch_meta(self) -> None:
        resp = self.client.get("/api/styles")
        self.assertEqual(resp.status_code, 200)
        styles = resp.json()["styles"]
        self.assertEqual(len(styles), 1)
        names = {s["name"] for s in styles}
        self.assertEqual(names, {"stickman_2d_on_3d"})
        self.assertTrue(all(s["is_preset"] for s in styles))

        # Vietnamese slugify + deduplication
        self.assertEqual(slugify_vi("Tủ Đồ Số 404!"), "tu_do_so_404")
        self.assertEqual(slugify_vi("Tủ Đồ Số 404!", existing_slugs={"tu_do_so_404"}), "tu_do_so_404_2")

        # Generate with Vietnamese slug (VI-only, never bilingual)
        gen = self.client.post(
            "/api/projects/generate",
            json={
                "idea": "Bí ẩn chiếc tủ số 404",
                "style": "stickman_2d_on_3d",
                "slug": "Tủ Đồ 404",
                "lang": "vi",
            },
        )
        self.assertEqual(gen.status_code, 200)
        self.assertEqual(gen.json()["slug"], "tu_do_404")
        self.assertFalse(gen.json()["job"]["params"]["bilingual"])
        self.assertEqual(gen.json()["job"]["params"]["lang"], "vi")
        # EN generate rejected
        gen_en = self.client.post(
            "/api/projects/generate",
            json={"idea": "Test EN", "style": "stickman_2d_on_3d", "lang": "en"},
        )
        self.assertEqual(gen_en.status_code, 400)

        # PATCH /api/projects/{slug}/meta
        self._create_bilingual_project("meta_test")
        patch_resp = self.client.patch(
            "/api/projects/meta_test/meta",
            json={"style_name": "mystery_fact", "title": "New Title", "category": "27"},
        )
        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(patch_resp.json()["style_name"], "mystery_fact")
        saved = json.loads((self.paths.projects_dir / "meta_test" / "project.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["style_ref"], "mystery_fact")
        self.assertEqual(saved["meta"]["style"], "mystery_fact")
        self.assertEqual(saved["meta"]["title"], "New Title")
        self.assertEqual(saved["meta"]["category"], "27")

    # 5. Vietnamese Error Translator
    def test_error_translator_mappings(self) -> None:
        cases = [
            ("HTTP Error 402: Payment Required from pollinations", "IMAGE_PROVIDER_PAYMENT_REQUIRED"),
            ("429 Too Many Requests rate limit", "IMAGE_PROVIDER_RATE_LIMIT"),
            ("quotaExceeded on YouTube Data API", "YOUTUBE_QUOTA_EXCEEDED"),
            ("invalid_grant: Token has been expired or revoked", "YOUTUBE_TOKEN_EXPIRED"),
            ("Video đã được đăng trước đó, bỏ qua upload trùng", "DUPLICATE_UPLOAD"),
            ("QA Gate blocked publish: black frame", "QA_GATE_FAILED"),
            ("Missing CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_CONFIG_MISSING"),
            ("WSServerHandshakeError 1006 edge-tts", "EDGE_TTS_CONNECTION_ERROR"),
            ("ffmpeg h264_nvenc exited with error", "FFMPEG_ERROR"),
            ("Output MP4 not found", "MISSING_RENDERED_VIDEO"),
            ("Some totally unknown crash", "UNKNOWN_ERROR"),
        ]
        for raw, expected_code in cases:
            info = translate_error(raw)
            self.assertEqual(info["error_code"], expected_code, f"Failed for: {raw}")
            self.assertTrue(len(info["user_message_vi"]) > 5)
            self.assertTrue(len(info["suggested_action"]) > 5)
            self.assertIsInstance(info["recoverable"], bool)

    # 6. Batch upload images, prompts-export, and batch halt on 402/429
    def test_batch_upload_prompts_export_and_402_halt(self) -> None:
        self._create_bilingual_project("img_proj")

        # Prompts export (both per-project and global missing)
        p_single = self.client.get("/api/projects/img_proj/prompts-export")
        self.assertEqual(p_single.status_code, 200)
        self.assertIn("scene_01.png", p_single.text)
        self.assertIn("Prompt 1", p_single.text)

        p_all = self.client.get("/api/projects/prompts-export?only_missing=true")
        self.assertEqual(p_all.status_code, 200)
        self.assertIn("[img_proj] scene_01.png", p_all.text)

        # Batch upload matching scene_01.png, 2.jpg, and skipping unknown.png
        png_data = _make_png_bytes()
        resp = self.client.post(
            "/api/projects/img_proj/scenes/upload-images-batch",
            files=[
                ("files", ("scene_01.png", png_data, "image/png")),
                ("files", ("2.jpg", png_data, "image/jpeg")),
                ("files", ("random_name.png", png_data, "image/png")),
            ],
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["total_uploaded"], 2)
        self.assertEqual(len(body["matched"]), 2)
        self.assertEqual(len(body["skipped"]), 1)
        self.assertTrue((self.paths.projects_dir / "img_proj" / "scenes" / "scene_01.png").is_file())
        self.assertTrue((self.paths.projects_dir / "img_proj" / "scenes" / "scene_02.png").is_file())

        # Batch images job halts safely after 2 consecutive 402/429 errors
        self._create_bilingual_project("p1")
        self._create_bilingual_project("p2")
        self._create_bilingual_project("p3")
        jm: JobManager = self.app.state.job_manager
        job = self.db.create_job(
            kind="batch_images",
            project_slug=None,
            stage="image",
            params={"slugs": ["p1", "p2", "p3"], "provider": "pollinations"},
        )
        calls = []

        class _FakeProc:
            returncode = 1

            def communicate(self):
                return ("HTTP 402 Payment Required", None)

        def _fake_popen(cmd, **kwargs):
            calls.append(cmd)
            return _FakeProc()

        with patch("api.job_manager.subprocess.Popen", side_effect=_fake_popen):
            jm._run_batch_job(job["id"], job)

        done_job = self.db.get_job(job["id"])
        self.assertEqual(done_job["status"], "FAILED")
        self.assertEqual(done_job["error_code"], "IMAGE_PROVIDER_PAYMENT_REQUIRED")
        self.assertIn("Halted early", done_job["error"])
        # Stopped after 2 failures, p3 was never spammed
        self.assertEqual(len(calls), 2)

    # 7. APP_VERSION, config_warnings, DELETE /api/jobs/completed
    def test_version_config_warnings_and_job_cleanup(self) -> None:
        self.assertEqual(self.client.get("/api/health").json()["version"], APP_VERSION)
        self.assertEqual(self.client.get("/api/settings").json()["version"], APP_VERSION)

        # Placeholder warning on channel footer
        self.db.upsert_channel("UC_WARN", "Tuấn Mèo AI", encrypted_token="tok")
        self.db.update_channel(
            "UC_WARN",
            default_language="vi",
            default_description_footer="Liên hệ: [điền_email_của_bạn@gmail.com]",
        )
        ch_resp = self.client.get("/api/youtube/channels").json()
        self.assertTrue(len(ch_resp["config_warnings"]) >= 1)
        self.assertEqual(ch_resp["config_warnings"][0]["channel_id"], "UC_WARN")
        self.assertTrue(len(ch_resp["channels"][0]["config_warnings"]) >= 1)

        # DELETE /api/jobs/completed keeps QUEUED/RUNNING intact
        j_done = self.db.create_job("stage", "a", "render", {})
        self.db.update_job(j_done["id"], status="SUCCEEDED")
        j_fail = self.db.create_job("stage", "b", "render", {})
        self.db.update_job(j_fail["id"], status="FAILED")
        j_run = self.db.create_job("stage", "c", "render", {})
        self.db.update_job(j_run["id"], status="RUNNING")

        del_resp = self.client.delete("/api/jobs/completed")
        self.assertEqual(del_resp.status_code, 200)
        self.assertEqual(del_resp.json()["deleted"], 2)
        remaining = {j["id"] for j in self.db.list_jobs()}
        self.assertEqual(remaining, {j_run["id"]})

    # 8. Archive/Restore, prompts-export by slugs, batch/render media check, batch/images CF guard, single schedule get
    def test_archive_batch_guards_and_single_schedule_get(self) -> None:
        self._create_bilingual_project("arch_a")
        self._create_bilingual_project("arch_b")
        self._create_bilingual_project("arch_c")

        # Complete images for arch_a only
        png_data = _make_png_bytes()
        (self.paths.projects_dir / "arch_a" / "scenes" / "scene_01.png").write_bytes(png_data)
        (self.paths.projects_dir / "arch_a" / "scenes" / "scene_02.png").write_bytes(png_data)

        # Single archive/restore without deleting files
        r_arch = self.client.patch("/api/projects/arch_b/meta", json={"archived": True})
        self.assertEqual(r_arch.status_code, 200)
        self.assertTrue(r_arch.json()["archived"])
        self.assertTrue((self.paths.projects_dir / "arch_b" / "project.json").is_file())
        self.assertTrue(self.client.get("/api/projects/arch_b").json()["archived"])
        list_map = {p["slug"]: p for p in self.client.get("/api/projects").json()["projects"]}
        self.assertTrue(list_map["arch_b"]["archived"])
        self.assertFalse(list_map["arch_a"]["archived"])

        # prompts-export with slugs filters strictly; without slugs skips archived
        exp_filtered = self.client.get("/api/projects/prompts-export?only_missing=true&slugs=arch_b,arch_c")
        self.assertEqual(exp_filtered.status_code, 200)
        self.assertIn("[arch_b]", exp_filtered.text)
        self.assertIn("[arch_c]", exp_filtered.text)
        self.assertNotIn("[arch_a]", exp_filtered.text)

        exp_default = self.client.get("/api/projects/prompts-export?only_missing=true")
        self.assertEqual(exp_default.status_code, 200)
        self.assertNotIn("[arch_b]", exp_default.text)
        self.assertIn("[arch_c]", exp_default.text)

        # Batch archive + restore
        r_batch_arch = self.client.post(
            "/api/projects/batch/archive",
            json={"slugs": ["arch_b", "arch_c"], "archived": True},
        )
        self.assertEqual(r_batch_arch.status_code, 200)
        self.assertEqual(set(r_batch_arch.json()["updated_slugs"]), {"arch_b", "arch_c"})
        r_batch_restore = self.client.post(
            "/api/projects/batch/archive",
            json={"slugs": ["arch_b", "arch_c"], "archived": False},
        )
        self.assertEqual(r_batch_restore.status_code, 200)
        self.assertFalse(self.client.get("/api/projects/arch_b").json()["archived"])

        # Batch render skips incomplete projects safely; returns 400 if none complete
        r_none = self.client.post(
            "/api/projects/batch/render",
            json={"slugs": ["arch_b", "arch_c"], "lang": "vi"},
        )
        self.assertEqual(r_none.status_code, 400)
        self.assertIn("đủ ảnh", r_none.json()["detail"])

        with patch.object(self.app.state.job_manager, "enqueue", return_value={"id": "j_ok", "status": "QUEUED"}):
            r_mixed = self.client.post(
                "/api/projects/batch/render",
                json={"slugs": ["arch_a", "arch_b"], "lang": "vi"},
            )
        self.assertEqual(r_mixed.status_code, 200)
        self.assertEqual(r_mixed.json()["queued_slugs"], ["arch_a"])
        self.assertEqual(len(r_mixed.json()["skipped"]), 1)
        self.assertEqual(r_mixed.json()["skipped"][0]["slug"], "arch_b")
        self.assertIn("0/2", r_mixed.json()["skipped"][0]["reason"])

        # Batch images guard when Cloudflare keys are missing
        with patch.dict("os.environ", {"CLOUDFLARE_ACCOUNT_ID": "", "CLOUDFLARE_API_TOKEN": ""}, clear=False):
            r_cf = self.client.post(
                "/api/projects/batch/images",
                json={"slugs": ["arch_b"], "provider": "cloudflare"},
            )
        self.assertEqual(r_cf.status_code, 400)
        self.assertIn("Cloudflare", r_cf.json()["detail"])

        # GET /api/publish-schedules/{id} inherits youtube_video_id for SKIPPED_DUPLICATE
        self.db.upsert_channel("UC_DUP", "Test Channel", encrypted_token="tok")
        orig = self.db.create_schedule(
            project_slug="arch_a",
            channel_id="UC_DUP",
            language="vi",
            title="Orig",
            description="",
            tags=[],
            mode="private_draft",
            status="UPLOADED",
        )
        self.db.update_schedule(orig["id"], youtube_video_id="YT_ABC123")
        dup = self.db.create_schedule(
            project_slug="arch_a",
            channel_id="UC_DUP",
            language="vi",
            title="Dup",
            description="",
            tags=[],
            mode="private_draft",
            status="SKIPPED_DUPLICATE",
        )
        self.db.update_schedule(dup["id"], duplicate_of_schedule_id=orig["id"])

        r_dup = self.client.get(f"/api/publish-schedules/{dup['id']}")
        self.assertEqual(r_dup.status_code, 200)
        self.assertEqual(r_dup.json()["schedule"]["youtube_video_id"], "YT_ABC123")
        self.assertEqual(self.client.get("/api/publish-schedules/nonexistent").status_code, 404)


if __name__ == "__main__":
    unittest.main()
