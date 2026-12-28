"""Regression tests for Windows file-lock safe replacement, stale clip detection, and per-slug job serialization."""
from __future__ import annotations

import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from api.db import JobDB
from api.job_manager import JobManager
from api.paths import StudioPaths
from error_translator import translate_error
from localization import summarize_project_localizations
from phase2_common import safe_replace_file


class WindowsFileLockAndExportTests(unittest.TestCase):
    def test_safe_replace_file_overwrites_while_reader_holds_handle(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            dst = base / "output_vi.mp4"
            src = base / "output.pending.mp4"
            dst.write_bytes(b"OLD_STATIC_IMAGE_MP4")
            expected = b"NEW_HYBRID_4_CLIPS_MP4_PAYLOAD"
            src.write_bytes(expected)

            with dst.open("rb") as open_stream:
                _ = open_stream.read(6)
                safe_replace_file(src, dst, retries=1, base_delay=0.01)

            self.assertFalse(src.exists())
            self.assertEqual(dst.read_bytes(), expected)

    def test_error_translator_detects_winerror_5_before_missing_video(self) -> None:
        log = (
            "ERROR: [WinError 5] Access is denied: "
            "'D:\\\\TuanMeoStudio\\\\projects\\\\demo\\\\.build_tmp\\\\vi\\\\output.pending.mp4' -> "
            "'D:\\\\TuanMeoStudio\\\\projects\\\\demo\\\\output_vi.mp4'"
        )
        tr = translate_error("Process exited with code 1", log)
        self.assertEqual(tr["error_code"], "FILE_LOCKED_WINDOWS")
        self.assertIn("ghi đè", tr["user_message_vi"])

    def test_staleness_flags_unspliced_clips_and_clears_after_render_record(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj_dir = Path(td) / "demo"
            scenes_dir = proj_dir / "scenes"
            work_vi = proj_dir / ".build_tmp" / "vi"
            scenes_dir.mkdir(parents=True)
            work_vi.mkdir(parents=True)

            for idx in (1, 2, 3, 4):
                (scenes_dir / f"scene_{idx:02d}.png").write_bytes(b"PNG")
            for idx in (1, 3):
                (scenes_dir / f"scene_{idx:02d}.mp4").write_bytes(b"MP4")

            out_vi = proj_dir / "output_vi.mp4"
            out_vi.write_bytes(b"VIDEO")
            now = time.time()

            # Case 1: full_auto finished static render (spliced_clips=[]), while 2 clips exist in scenes/
            project_data = {
                "scenes": [{"id": f"scene_{i:02d}"} for i in (1, 2, 3, 4)],
                "localizations": {
                    "vi": {
                        "enabled": True,
                        "outputs": {
                            "video": "output_vi.mp4",
                            "spliced_clips": [],
                            "rendered_at": now,
                        },
                    }
                },
            }
            summary1 = summarize_project_localizations(proj_dir, project_data, "demo")
            self.assertTrue(summary1["needs_rerender"])
            self.assertEqual(summary1["unspliced_clips_count"], 2)

            # Case 2: render recorded both clips as spliced
            project_data["localizations"]["vi"]["outputs"]["spliced_clips"] = [
                "scene_01.mp4",
                "scene_03.mp4",
            ]
            project_data["localizations"]["vi"]["outputs"]["rendered_at"] = time.time() + 1.0
            summary2 = summarize_project_localizations(proj_dir, project_data, "demo")
            self.assertFalse(summary2["needs_rerender"])
            self.assertEqual(summary2["unspliced_clips_count"], 0)

    def test_job_manager_serializes_same_project_slug(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "projects" / "same_slug").mkdir(parents=True)
            paths = StudioPaths(root)
            db = JobDB(root / "test_jobs.db")
            jm = JobManager(
                db=db,
                paths=paths,
                render_concurrency=2,
                command_builder=lambda _job: [
                    sys.executable,
                    "-c",
                    "import time; print('start', flush=True); time.sleep(0.35); print('done', flush=True)",
                ],
            )
            try:
                j1 = jm.enqueue(kind="stage", project_slug="same_slug", stage="image")
                j2 = jm.enqueue(kind="stage", project_slug="same_slug", stage="render")
                deadline = time.time() + 6.0
                while time.time() < deadline:
                    r1 = db.get_job(j1["id"])
                    r2 = db.get_job(j2["id"])
                    if r1 and r2 and r1["status"] == "COMPLETED" and r2["status"] == "COMPLETED":
                        break
                    time.sleep(0.05)
                r1 = db.get_job(j1["id"])
                r2 = db.get_job(j2["id"])
                assert r1 is not None and r2 is not None
                self.assertEqual(r1["status"], "COMPLETED")
                self.assertEqual(r2["status"], "COMPLETED")
                # Because both targeted 'same_slug', one must start only after the other finished
                self.assertTrue(
                    r2["started_at"] >= r1["finished_at"] or r1["started_at"] >= r2["finished_at"],
                    f"Overlapping execution on same slug: {r1['started_at']}..{r1['finished_at']} vs {r2['started_at']}..{r2['finished_at']}",
                )
            finally:
                jm.shutdown()


if __name__ == "__main__":
    unittest.main()
