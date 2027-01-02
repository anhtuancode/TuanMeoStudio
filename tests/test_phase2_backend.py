"""Phase 2 backend verification: PNA /api/health, NTFS 6-stat cache, JobManager render lock + shutdown, SQLite WAL, run_studio port fallback."""
from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from api.app import create_app
from api.db import JobDB
from api.paths import StudioPaths
from api.routes import history as history_route
from api.routes import projects as projects_route
import run_studio


class Phase2BackendTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "projects").mkdir()
        (self.root / "exports").mkdir()
        self.paths = StudioPaths(self.root)
        self.app = create_app(paths=self.paths)
        self.client = TestClient(self.app)
        projects_route._PROJECT_SUMMARY_CACHE.clear()
        projects_route._EXPORT_SUMMARY_CACHE.clear()

    def test_01_health_pna_headers_and_cors_isolation(self) -> None:
        cloud_origin = "https://tuanmeostudio.com"
        # OPTIONS /api/health must allow Private Network Access without credentials
        opt = self.client.options(
            "/api/health",
            headers={
                "Origin": cloud_origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Private-Network": "true",
            },
        )
        self.assertEqual(opt.status_code, 204)
        self.assertEqual(opt.headers.get("access-control-allow-origin"), "*")
        self.assertEqual(opt.headers.get("access-control-allow-private-network"), "true")
        self.assertIn("GET", opt.headers.get("access-control-allow-methods", ""))
        self.assertIsNone(opt.headers.get("access-control-allow-credentials"))

        # GET /api/health returns app identity, active port, and PNA headers
        res = self.client.get("/api/health", headers={"Origin": cloud_origin})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["app"], "tuanmeostudio")
        self.assertIsInstance(body["port"], int)
        self.assertEqual(res.headers.get("access-control-allow-origin"), "*")
        self.assertEqual(res.headers.get("access-control-allow-private-network"), "true")
        self.assertIsNone(res.headers.get("access-control-allow-credentials"))

        # Non-health mutating route MUST NOT receive PNA or wildcard CORS from cloud origin
        bad_opt = self.client.options(
            "/api/projects/demo_slug",
            headers={
                "Origin": cloud_origin,
                "Access-Control-Request-Method": "DELETE",
                "Access-Control-Request-Private-Network": "true",
            },
        )
        self.assertNotEqual(bad_opt.headers.get("access-control-allow-private-network"), "true")
        self.assertNotEqual(bad_opt.headers.get("access-control-allow-origin"), cloud_origin)
        self.assertNotEqual(bad_opt.headers.get("access-control-allow-origin"), "*")

    def test_02_projects_ntfs_6stat_cache_and_invalidation(self) -> None:
        proj_dir = self.root / "projects" / "demo_short"
        (proj_dir / "scenes").mkdir(parents=True)
        (proj_dir / ".build_tmp").mkdir(parents=True)
        (proj_dir / "project.json").write_text(
            json.dumps({
                "engine": "media",
                "meta": {"title": "Video Demo 1"},
                "scenes": [{"id": "scene_01", "narration": "Xin chào"}],
            }),
            encoding="utf-8",
        )
        # Also create a Miêu Sử Quán export
        hist_dir = self.root / "exports" / "mieu-test" / "film"
        hist_dir.mkdir(parents=True)
        (hist_dir / "film.mp4").write_bytes(b"fake-mp4")
        (hist_dir / "qa.json").write_text(json.dumps({"status": "passed", "video": {"duration": 120.5}}), encoding="utf-8")

        with patch("api.routes.projects._summarize_project", wraps=projects_route._summarize_project) as spy:
            # First call populates cache
            r1 = self.client.get("/api/projects?kind=all")
            self.assertEqual(r1.status_code, 200)
            self.assertEqual(spy.call_count, 1)
            slugs = {p["slug"] for p in r1.json()["projects"]}
            self.assertIn("demo_short", slugs)
            self.assertIn("mieu-test:film", slugs)

            # Second call MUST hit cache without calling _summarize_project again
            r2 = self.client.get("/api/projects?kind=all")
            self.assertEqual(r2.status_code, 200)
            self.assertEqual(spy.call_count, 1)
            demo = next(p for p in r2.json()["projects"] if p["slug"] == "demo_short")
            self.assertEqual(demo["images_ready"], 0)

            # Adding a scene image inside scenes/ must invalidate cache automatically
            time.sleep(0.02)
            (proj_dir / "scenes" / "scene_01.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            r3 = self.client.get("/api/projects?kind=all")
            self.assertEqual(spy.call_count, 2)
            demo3 = next(p for p in r3.json()["projects"] if p["slug"] == "demo_short")
            self.assertEqual(demo3["images_ready"], 1)

            # Writing .build_tmp/qa_report.json must also invalidate cache immediately
            time.sleep(0.02)
            (proj_dir / ".build_tmp" / "qa_report.json").write_text(
                json.dumps({"status": "failed"}),
                encoding="utf-8",
            )
            r4 = self.client.get("/api/projects?kind=all")
            self.assertEqual(spy.call_count, 3)
            demo4 = next(p for p in r4.json()["projects"] if p["slug"] == "demo_short")
            self.assertEqual(demo4["qa_status"], "failed")

    def test_03_history_worker_shares_render_lock_and_shutdown_cleanup(self) -> None:
        manager = self.app.state.job_manager
        draft = {
            "title": "Lệ Chi Viên Test",
            "script": "# Mở đầu\nstudy day host think Q|Vì sao?",
            "sources": {"Q": "Bình luận"},
            "seconds": 30,
            "approved": True,
        }

        # Case A: If render_concurrency=1 slot is held by Shorts/Remotion, /api/history/render returns 409
        self.assertTrue(manager.acquire_render_slot(timeout=0.0))
        try:
            with patch.object(history_route, "_active", None):
                blocked = self.client.post("/api/history/render", json=draft)
            self.assertEqual(blocked.status_code, 409)
        finally:
            manager.release_render_slot()

        # Case B: When slot is free, history render acquires slot, appears in /api/jobs, and is killed on shutdown()
        release_evt = threading.Event()
        fake_proc = MagicMock()
        fake_proc.pid = 99999
        fake_proc.poll.side_effect = lambda: None if not release_evt.is_set() else 0
        fake_proc.wait.side_effect = lambda: (release_evt.wait(5), 0)[1]

        with patch.object(history_route, "_active", None), \
             patch.object(history_route.subprocess, "Popen", return_value=fake_proc), \
             patch("api.job_manager.terminate_process_tree") as kill_spy:
            ok = self.client.post("/api/history/render", json=draft)
            self.assertEqual(ok.status_code, 200)
            # Slot is now held -> another render cannot acquire concurrently
            self.assertFalse(manager.acquire_render_slot(timeout=0.0))
            # Visible in /api/jobs for GlobalJobWidget
            jobs_resp = self.client.get("/api/jobs").json()["jobs"]
            self.assertTrue(any(j.get("kind") == "history" and j.get("status") == "RUNNING" for j in jobs_resp))

            # Shutdown must terminate the external history_worker process tree cleanly
            release_evt.set()
            manager.shutdown()
            kill_spy.assert_any_call(99999, fake_proc)

    def test_04_sqlite_wal_and_busy_timeout_5000(self) -> None:
        db = JobDB(self.paths.db_path)
        with db._connect() as conn:
            mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
            busy = conn.execute("PRAGMA busy_timeout;").fetchone()[0]
            sync = conn.execute("PRAGMA synchronous;").fetchone()[0]
        self.assertEqual(str(mode).lower(), "wal")
        self.assertGreaterEqual(int(busy), 5000)
        self.assertEqual(int(sync), 1)  # NORMAL = 1

    def test_05_run_studio_port_resolution_already_running_and_fallback(self) -> None:
        with patch.object(run_studio, "probe_studio_health", return_value={"ok": True, "app": "tuanmeostudio"}):
            self.assertEqual(run_studio.resolve_studio_port("127.0.0.1", 8000, 18765), ("already_running", 8000))

        with patch.object(run_studio, "probe_studio_health", return_value=None), \
             patch.object(run_studio, "_is_port_occupied", return_value=True):
            self.assertEqual(run_studio.resolve_studio_port("127.0.0.1", 8000, 18765), ("start", 18765))

        with patch.object(run_studio, "probe_studio_health", return_value=None), \
             patch.object(run_studio, "_is_port_occupied", return_value=False):
            self.assertEqual(run_studio.resolve_studio_port("127.0.0.1", 8000, 18765), ("start", 8000))


if __name__ == "__main__":
    unittest.main()
