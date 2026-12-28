"""Unit tests for v6.0.0 hardening: OAuth fallback, upload backoff, offline SEO, preflight, WAL recovery & quota."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT))

from api.db import JobDB
from image_adapters.auto import AutoImageAdapter
from phase2_common import HttpJsonError
from preflight import preflight_check
from seo_generator import generate_seo
from youtube_publisher import (
    _refresh_with_scope_fallback,
    encrypt_token,
    get_or_create_secret_key,
    upload_video,
)


class _FakeReq:
    def __init__(self, fail_times: int, exc_cls=TimeoutError):
        self.fail_times = fail_times
        self.calls = 0
        self.exc_cls = exc_cls

    def next_chunk(self):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise self.exc_cls("transient network error")
        return None, {"id": "yt_ok_retry"}


class TestHardening(unittest.TestCase):
    def test_refresh_with_scope_fallback_strips_stale_scope_on_invalid_scope(self) -> None:
        seen_infos: list[tuple[bool, list[str] | None]] = []

        class FakeCreds:
            def __init__(self, info, scopes):
                self.expired = True
                self.refresh_token = "1//rt"
                self.info = info
                self.scopes = scopes

            def refresh(self, _req):
                seen_infos.append(("scopes" in self.info, self.scopes))
                if self.scopes is not None and "https://www.googleapis.com/auth/youtube.force-ssl" in self.scopes:
                    raise RuntimeError("invalid_scope: Bad Request")

        creds = _refresh_with_scope_fallback(
            FakeCreds,
            {"token": "t", "refresh_token": "1//rt", "scopes": ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]},
            ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"],
            lambda: object(),
        )
        self.assertIsNone(creds.scopes)
        self.assertFalse(seen_infos[1][0])  # 'scopes' key stripped when cand is None

    def test_resumable_upload_exponential_backoff_5_15_45(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp)
            (pdir / "output_vi.mp4").write_bytes(b"mp4-bytes")
            qa = pdir / ".build_tmp" / "vi"
            qa.mkdir(parents=True)
            (qa / "qa_report.json").write_text('{"status":"passed"}', encoding="utf-8")

            req = _FakeReq(fail_times=3, exc_cls=TimeoutError)
            yt = MagicMock()
            yt.videos.return_value.insert.return_value = req
            sleeps: list[float] = []
            db = MagicMock()
            db.find_uploaded_by_idempotency.return_value = None
            db.get_channel_quota_used.return_value = 0

            key = get_or_create_secret_key()
            res = upload_video(
                project_dir=pdir,
                channel={
                    "id": "UC_TEST",
                    "encrypted_token": encrypt_token({"token": "ok", "scopes": []}, key),
                    "is_verified_audit": False,
                },
                db=db,
                title="Test backoff",
                description="desc",
                tags=["shorts"],
                lang="vi",
                secret_key=key,
                youtube_client_factory=lambda _td: (yt, None),
                sleep_fn=sleeps.append,
                max_retries=3,
            )
            self.assertEqual(res["youtube_video_id"], "yt_ok_retry")
            self.assertEqual(sleeps, [5, 15, 45])
            self.assertEqual(yt.videos.return_value.insert.call_count, 1)  # same session, zero duplicate

    def test_offline_seo_fallback_when_llm_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp)
            (pdir / "scenes").mkdir()
            proj_path = pdir / "project.json"
            proj_path.write_text(
                json.dumps(
                    {
                        "meta": {"title": "Bí mật giấc ngủ trưa"},
                        "scenes": [{"id": "scene_01", "phase": "hook", "narration": "Ngủ trưa quá hai mươi phút khiến não đờ cả buổi chiều!"}],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            def _boom(_parts, _schema):
                raise RuntimeError("429 Resource Exhausted")

            seo = generate_seo(proj_path, llm_fn=_boom, lang="vi")
            self.assertEqual(seo["seo_source"], "offline_fallback")
            self.assertLessEqual(len(seo["selected_title"]), 90)
            self.assertIn("#shorts", seo["description"].lower())

    def test_preflight_blocks_low_disk_and_low_quota(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = JobDB(Path(tmp) / "test.db")
            key = get_or_create_secret_key()
            db.upsert_channel(
                "UC_PF",
                "Test Ch",
                encrypt_token({"token": "ok", "scopes": []}, key),
            )
            pf_bad_disk = preflight_check(
                channel_id="UC_PF",
                require_youtube=False,
                db=db,
                projects_dir=Path(tmp),
                disk_usage_fn=lambda _p: SimpleNamespace(free=2 * 1024 ** 3),
                which_fn=lambda _n: "ffmpeg.exe",
            )
            self.assertFalse(pf_bad_disk["ok"])
            self.assertFalse(pf_bad_disk["checks"]["disk"]["ok"])

            from youtube_publisher import pacific_today_str

            db.add_channel_quota_used("UC_PF", pacific_today_str(), 9000)
            pf_bad_quota = preflight_check(
                channel_id="UC_PF",
                require_youtube=True,
                db=db,
                projects_dir=Path(tmp),
                disk_usage_fn=lambda _p: SimpleNamespace(free=20 * 1024 ** 3),
                which_fn=lambda _n: "ffmpeg.exe",
                client_factory=lambda _td: (MagicMock(), None),
            )
            self.assertFalse(pf_bad_quota["ok"])
            self.assertFalse(pf_bad_quota["checks"]["youtube"]["ok"])

    def test_sqlite_wal_and_startup_recovery_budget(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = JobDB(Path(tmp) / "wal.db")
            with db._connect() as conn:
                mode = conn.execute("PRAGMA journal_mode;").fetchone()[0].lower()
                sync = conn.execute("PRAGMA synchronous;").fetchone()[0]
                timeout = conn.execute("PRAGMA busy_timeout;").fetchone()[0]
            self.assertEqual(mode, "wal")
            self.assertEqual(sync, 1)  # NORMAL
            self.assertEqual(timeout, 10000)

            j1 = db.create_job("stage", project_slug="p1", stage="render")
            db.update_job(j1["id"], status="RUNNING", retry_count=0)
            j2 = db.create_job("stage", project_slug="p2", stage="render")
            db.update_job(j2["id"], status="INTERRUPTED", retry_count=2)

            res = db.recover_stale_jobs(max_retries=2)
            self.assertIn(j1["id"], res["requeued"])
            self.assertIn(j2["id"], res["exhausted"])
            self.assertEqual(db.get_job(j1["id"])["status"], "QUEUED")
            self.assertEqual(db.get_job(j1["id"])["retry_count"], 1)
            self.assertEqual(db.get_job(j2["id"])["status"], "INTERRUPTED")

    def test_auto_image_adapter_raises_quota_exhausted_and_skips_keyless_pollinations(self) -> None:
        cf = MagicMock()
        cf.name = "cloudflare"
        cf.generate.side_effect = HttpJsonError(429, "quota exceeded")
        pol = MagicMock()
        pol.name = "pollinations"
        adapter = AutoImageAdapter(
            adapters=[cf, pol],
            configured_fn=lambda name: name == "cloudflare",  # pollinations has no API key
            sleep_fn=lambda _s: None,
        )
        with self.assertRaises(RuntimeError) as ctx:
            adapter.generate("test prompt", 123)
        self.assertIn("QUOTA_EXHAUSTED", str(ctx.exception))
        pol.generate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
