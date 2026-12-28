"""Tests for project deletion safety guards, full-bleed 1080x1920 rendering, and Auto-QA cropdetect."""
from __future__ import annotations

import json
import re
import subprocess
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
from api.paths import StudioPaths
import quality_check
import render_short


def _make_color_image(out_path: Path, width: int, height: int, color: str = "royalblue") -> None:
    ffmpeg = render_short.find_binary("ffmpeg")
    subprocess.run(
        [ffmpeg, "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={color}:s={width}x{height}:d=1", "-frames:v", "1", str(out_path)],
        check=True,
    )


class TestCleanupAndFullBleed(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.tmp.name)
        (self.root / "projects").mkdir(parents=True)
        self.paths = StudioPaths(root=self.root)
        self.app = create_app(paths=self.paths)
        self.client = TestClient(self.app)
        self.db: JobDB = self.app.state.db

    def tearDown(self) -> None:
        self.client.close()
        self.app.state.job_manager.shutdown()
        self.tmp.cleanup()

    def _create_dummy_project(self, slug: str) -> Path:
        pdir = self.paths.projects_dir / slug
        (pdir / "scenes").mkdir(parents=True, exist_ok=True)
        (pdir / "project.json").write_text(json.dumps({"meta": {"title": slug}, "scenes": []}), encoding="utf-8")
        return pdir

    def test_delete_project_and_batch_guards(self) -> None:
        p1 = self._create_dummy_project("draft_one")
        p2 = self._create_dummy_project("sched_proj")
        p3 = self._create_dummy_project("running_proj")

        # Orphan finished job on draft_one should be cleaned
        j_done = self.db.create_job("stage", "draft_one", "render", {})
        self.db.update_job(j_done["id"], status="FAILED")

        # Scheduled project protected unless force=true
        self.db.upsert_channel("UC_DEL", "Chan", encrypted_token="tok")
        self.db.create_schedule("sched_proj", "UC_DEL", "Scheduled Video")

        # Active job project always blocked
        j_run = self.db.create_job("stage", "running_proj", "render", {})
        self.db.update_job(j_run["id"], status="RUNNING")

        # Path traversal blocked
        r_trav = self.client.delete("/api/projects/..%2Fsecret")
        self.assertIn(r_trav.status_code, (400, 404))

        # Scheduled without force -> 409
        r_prot = self.client.delete("/api/projects/sched_proj")
        self.assertEqual(r_prot.status_code, 409)
        self.assertTrue(p2.is_dir())

        # Active job -> 409 even with force=true
        r_act = self.client.delete("/api/projects/running_proj?force=true")
        self.assertEqual(r_act.status_code, 409)
        self.assertTrue(p3.is_dir())

        # Normal delete cleans folder + finished job
        r_ok = self.client.delete("/api/projects/draft_one")
        self.assertEqual(r_ok.status_code, 200)
        self.assertFalse(p1.exists())
        self.assertEqual(r_ok.json()["jobs_cleaned"], 1)
        self.assertIsNone(self.db.get_job(j_done["id"]))

        # Batch delete respects protection without force
        p4 = self._create_dummy_project("batch_del_ok")
        r_batch = self.client.post("/api/projects/batch/delete", json={"slugs": ["batch_del_ok", "sched_proj"], "force": False})
        self.assertEqual(r_batch.status_code, 200)
        self.assertEqual(r_batch.json()["deleted_slugs"], ["batch_del_ok"])
        self.assertEqual(len(r_batch.json()["skipped"]), 1)
        self.assertFalse(p4.exists())
        self.assertTrue(p2.is_dir())

        # Force delete scheduled project succeeds
        r_force = self.client.delete("/api/projects/sched_proj?force=true")
        self.assertEqual(r_force.status_code, 200)
        self.assertFalse(p2.exists())

    def test_render_narrow_and_wide_images_are_full_bleed_1080x1920(self) -> None:
        proj_dir = self.root / "fullbleed_proj"
        scenes_dir = proj_dir / "scenes"
        scenes_dir.mkdir(parents=True)

        # Narrower than 9:16 (900x1920) and wider than 9:16 (1600x900)
        _make_color_image(scenes_dir / "scene_01.png", 900, 1920, color="royalblue")
        _make_color_image(scenes_dir / "scene_02.png", 1600, 900, color="coral")

        project = {
            "engine": "media",
            "meta": {"title": "Full Bleed Check", "language": "vi", "voice": "vi-VN-NamMinhNeural", "voiceRate": "+12%"},
            "audio": {},
            "scenes": [
                {"id": "scene_01", "phase": "tension", "narration": "", "durationSec": 0.9, "motion": "pan_right", "transition": "fade", "highlight_words": []},
                {"id": "scene_02", "phase": "tension", "narration": "", "durationSec": 0.9, "motion": "shake", "transition": "fade", "highlight_words": []},
            ],
        }
        pj = proj_dir / "project.json"
        pj.write_text(json.dumps(project), encoding="utf-8")

        empty_audio = self.root / "empty_audio"
        empty_audio.mkdir()
        with patch.object(render_short, "ASSETS_AUDIO_DIR", empty_audio):
            out_mp4 = render_short.render_project(pj, lang="vi")

        ffprobe = render_short.find_binary("ffprobe")
        pr = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,sample_aspect_ratio,display_aspect_ratio,r_frame_rate", "-of", "json", str(out_mp4)],
            check=True,
            capture_output=True,
            text=True,
        )
        vinfo = json.loads(pr.stdout)["streams"][0]
        self.assertEqual(vinfo["width"], 1080)
        self.assertEqual(vinfo["height"], 1920)
        self.assertEqual(vinfo["sample_aspect_ratio"], "1:1")
        self.assertEqual(vinfo["display_aspect_ratio"], "9:16")
        self.assertEqual(vinfo["r_frame_rate"], "30/1")

        # cropdetect should report full 1080x1920 without sidebars
        ffmpeg = render_short.find_binary("ffmpeg")
        cd = subprocess.run([ffmpeg, "-i", str(out_mp4), "-vf", "cropdetect=24:2:0", "-f", "null", "-"], capture_output=True, text=True)
        crops = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", cd.stderr)
        self.assertTrue(len(crops) > 0)
        bad = [c for c in crops if int(c[0]) < 1072 or int(c[1]) < 1912]
        self.assertEqual(len(bad), 0, f"Unexpected black bars detected: {bad[:5]}")

        qa_path = proj_dir / ".build_tmp" / "vi" / "qa_report.json"
        qa = json.loads(qa_path.read_text(encoding="utf-8-sig"))
        self.assertEqual(qa["status"], "passed")

    def test_qa_detects_pillarbox_black_bars(self) -> None:
        ffmpeg = render_short.find_binary("ffmpeg")
        bad_mp4 = self.root / "pillarbox.mp4"
        # Create 1080x1920 video with obvious black sidebars (visible content width 600 centered)
        subprocess.run(
            [
                ffmpeg, "-y", "-v", "error",
                "-f", "lavfi", "-i", "color=c=black:s=1080x1920:r=30:d=1.2",
                "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=1.2",
                "-vf", "drawbox=x=240:y=0:w=600:h=1920:color=orange:t=fill",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-shortest",
                str(bad_mp4),
            ],
            check=True,
        )
        timeline = {"scenes": [{"id": "scene_01", "start_frame": 0, "end_frame": 36, "narration": ""}]}
        report = quality_check.assess(bad_mp4, timeline, self.root / "qa_pb.json", 1080, 1920, 30)
        self.assertEqual(report["status"], "failed")
        self.assertIn("pillarbox_or_letterbox_detected", {i["type"] for i in report["issues"]})


if __name__ == "__main__":
    unittest.main()
