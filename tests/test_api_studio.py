"""Backend API & job queue tests for Phase 4 Local Web Studio."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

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
from render_short import find_binary


SAMPLE_STYLE = {
    "visual_style": {
        "graphics": "3D Roblox R6 blocky CGI",
        "lighting": "moody cinematic",
        "palette": ["#1E293B", "#C62828", "#F8FAFC"],
        "negative_prompt": "blurry, watermark, text",
    },
    "pacing": {
        "scene_count": 9,
        "average_scene_seconds": 4.0,
        "motions": ["zoom_in", "pan_left"],
    },
    "storytelling": {
        "hook": "shocking 4s opening",
        "structure": "hook-tension-twist",
        "twist": "unexpected reveal",
        "tone": "suspenseful",
    },
    "audio_subtitle": {
        "voiceRate": "+10%",
        "voice": "en-US-AndrewNeural",
        "subtitle_style": "bold_centered",
        "highlight_groups": ["danger", "secret"],
    },
}


def make_tiny_mp4(dest: Path) -> None:
    ff = find_binary("ffmpeg")
    subprocess.run(
        [
            ff,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=160x284:d=0.4",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            str(dest),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )


class TestStudioAPI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.paths = StudioPaths(root=self.root)
        self.paths.projects_dir.mkdir(parents=True, exist_ok=True)
        self.paths.styles_dir.mkdir(parents=True, exist_ok=True)
        self.paths.example_video_dir.mkdir(parents=True, exist_ok=True)

        # Seed a sample project
        self.proj_dir = self.paths.projects_dir / "demo_test"
        (self.proj_dir / "scenes").mkdir(parents=True, exist_ok=True)
        (self.proj_dir / "project.json").write_text(
            json.dumps(
                {
                    "engine": "media",
                    "meta": {"title": "Demo Test"},
                    "scenes": [
                        {"id": "scene_01", "narration": "First line.", "motion": "zoom_in"},
                        {"id": "scene_02", "narration": "Second line.", "motion": "pan_left"},
                    ],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        # Seed .env with a secret
        self.paths.env_file.write_text(
            "GEMINI_API_KEY=AIzaSySuperSecretKey1234\nGEMINI_TEXT_MODEL=gemini-2.5-flash\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def _make_client(self, command_builder=None):
        db = JobDB(self.paths.db_path)
        manager = JobManager(db=db, paths=self.paths, render_concurrency=1, command_builder=command_builder)
        app = create_app(paths=self.paths, job_manager=manager)
        return TestClient(app), db, manager

    def test_styles_crud_and_traversal_block(self):
        client, _, _ = self._make_client()
        with client:
            r = client.put("/api/styles/roblox_dark", json=SAMPLE_STYLE)
            self.assertEqual(r.status_code, 200, r.text)

            r_list = client.get("/api/styles")
            self.assertEqual(r_list.status_code, 200)
            self.assertEqual([s["name"] for s in r_list.json()["styles"]], ["roblox_dark"])

            r_get = client.get("/api/styles/roblox_dark")
            self.assertEqual(r_get.status_code, 200)
            self.assertEqual(r_get.json()["storytelling"]["tone"], "suspenseful")

            # Path traversal attempt on styles
            r_bad = client.get("/api/styles/..%2F.env")
            self.assertIn(r_bad.status_code, (400, 404))

    def test_2d_library(self):
        from test_2d import draw_views
        from concurrent.futures import ThreadPoolExecutor
        from render_short import scene_media
        draw_views(self.proj_dir / "scenes")
        with self._make_client()[0] as client:
            base = "/api/library/assets"
            data = (self.proj_dir / "scenes/view_0.png").read_bytes()
            def upload(_):
                return client.post(base, data={"name":"Toa tàu", "group":"train", "view":"front"},
                                   files={"file": ("view.png", data, "image/png")}).json()
            with ThreadPoolExecutor(2) as pool:
                first, second = pool.map(upload, range(2))
            self.assertEqual(first["id"], second["id"])
            asset = first["id"]
            self.assertEqual(client.get(base).json()["items"][0]["state"], "pending")
            self.assertEqual(len(client.get(base, params={"q":"TOA TÀU"}).json()["items"]), 1)
            self.assertEqual(client.post(base, data={"name":"bad","group":"train","view":"front"},
                                         files={"file":("bad.png",b"invalid","image/png")}).status_code, 422)
            self.assertEqual(client.get(base+"/"+asset+"/thumbnail").status_code, 200)
            self.assertEqual(client.patch(base+"/"+asset, json={"state":"approved"}).status_code, 200)
            new = client.post("/api/projects/generate", json={"local_2d": True, "idea":"Hành khách",
                              "style":"local", "slug":"second"}).json()
            url = "/api/projects/" + new["slug"] + "/scenes/scene_01"
            shot = {"id":"s1", "asset_id":asset}
            self.assertEqual(client.patch(url, json={"shots":[shot]}).status_code, 200)
            self.assertEqual(client.patch(url, json={"shots":[shot]}).status_code, 200)
            self.assertEqual(client.get(base).json()["items"][0]["uses"], 1)
            self.assertEqual(client.patch(base+"/"+asset, json={"state":"hidden"}).status_code, 200)
            self.assertEqual(client.get(base).json()["items"], [])
            self.assertEqual(client.patch(url, json={"shots":[{"id":"s2","asset_id":asset}]}).status_code, 409)
            self.assertEqual(client.post(base, data={"project":"../a","scene":"scene_01","name":"bad",
                                                     "group":"train","view":"wide"}).status_code, 422)
            self.proj_dir.rename(self.root / "removed_source")
            self.paths.library_dir.rename(self.root / "offline_library")
            folder = self.paths.projects_dir / "second"
            scene = json.loads((folder/"project.json").read_text(encoding="utf8"))["scenes"][0]
            self.assertEqual(scene_media(folder/"scenes", scene, 0)[0].read_bytes(), data)

    def test_cafe_skill_queues_local_render(self):
        from cafe_studio import plan, caption_groups
        payload = {"style": "local", "cafe_3d": True, "slug": "cafe_test",
                   "idea": "\n".join(["Lời thoại cảnh " + str(i) for i in range(8)]), "unit_price": 25000}
        client, _, manager = self._make_client()
        with client:
            from unittest.mock import patch
            with patch.object(manager, "enqueue", return_value={"id":"test"}) as queue:
                for bad in [{"max_project_cost": 1}, {"unit_price": 25001}, {"idea":"Thiếu cảnh"}]:
                    self.assertEqual(client.post("/api/projects/generate",json={**payload,**bad}).status_code,422)
                self.assertFalse(queue.called)
                response=client.post("/api/projects/generate", json=payload)
                self.assertEqual(response.status_code,200,response.text)
                self.assertEqual(queue.call_args.kwargs["stage"],"render")
                data=client.get("/api/projects/cafe_test").json()["project"]
                self.assertEqual(data["pipeline"]["cafe"]["unit_price"],25000)
                self.assertEqual(data["pipeline"]["budget"]["max_project_cost"],0)
                shots, events, cues, timeline = plan(data["scenes"],[1.5]*8)
                self.assertEqual(sum(shot["frames"] for shot in shots)+5,timeline["total_frames"])
                self.assertEqual(len(events),7)
                self.assertTrue(all(0<end-start and len(words.split())<=4 for start,end,words in cues))
                self.assertEqual(caption_groups("có cần mua thêm không".split())[-1],["thêm","không"])

    def test_unified_3d_skill_accepts_short_idea_and_step_by_step_mode(self):
        client, _, manager = self._make_client()
        payload = {
            "style": "que-cafe-2d-on-3d",
            "cafe_3d": True,
            "slug": "cafe_unified",
            "idea": "Vì sao càng lớn tuổi ta lại dễ mua đồ giảm giá không cần thiết?",
            "duration": 45,
            "auto_produce": False,
        }
        with client:
            from unittest.mock import patch
            with patch.object(manager, "enqueue", return_value={"id": "job_3d"}) as queue:
                res = client.post("/api/projects/generate", json=payload)
                self.assertEqual(res.status_code, 200, res.text)
                body = res.json()
                self.assertFalse(body["auto_produce"])
                self.assertFalse(queue.called)
                project = client.get("/api/projects/cafe_unified").json()["project"]
                self.assertEqual(project["review_status"], "draft")
                self.assertEqual(len(project["scenes"]), 8)
                self.assertEqual(project["pipeline"]["budget"]["max_project_cost"], 0)
                self.assertTrue(all(1 <= len(sc["narration"]) <= 180 for sc in project["scenes"]))

                auto_res = client.post("/api/projects/generate", json={**payload, "slug": "cafe_unified_auto", "auto_produce": True})
                self.assertEqual(auto_res.status_code, 200, auto_res.text)
                self.assertTrue(auto_res.json()["auto_produce"])
                self.assertEqual(queue.call_args.kwargs["stage"], "render")

    def test_local_2d_roundtrip(self):
        from test_2d import draw_views
        with self._make_client()[0] as client:
            result = client.post("/api/projects/generate", json={
                "local_2d": True, "idea": "Cảnh đầu\nCảnh sau", "style": "local", "slug": "local_test"
            })
            self.assertEqual(result.status_code, 200, result.text)
            root = self.paths.projects_dir / "local_test"
            draw_views(root / "scenes")
            url = "/api/projects/local_test"
            shots = [{"id": f"s{i}", "image": f"view_{i}.png"} for i in range(3)]
            patch = url + "/scenes/scene_01"
            response = client.patch(patch, json={"shots": shots})
            self.assertEqual(response.status_code, 200, response.text)
            scene = client.get(url).json()["project"]["scenes"][0]
            self.assertEqual(scene["shots"], shots)
            self.assertEqual(len(scene["shot_urls"]), 3)
            import io
            import wave
            stream = io.BytesIO()
            with wave.open(stream, "wb") as wav:
                wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                wav.writeframes(bytes(32000))
            voice = client.post(patch + "/voice", files={"file": ("voice.wav", stream.getvalue(), "audio/wav")})
            self.assertEqual(voice.status_code, 200, voice.text)
            self.assertEqual(client.get(url).json()["project"]["scenes"][0]["voice_file"], voice.json()["voice_file"])
            self.assertEqual(client.patch(patch, json={"shots": shots, "shot_revision": "old"}).status_code, 409)
            self.assertEqual(client.patch(patch, json={"shots": shots * 2}).status_code, 422)
            self.assertEqual(client.patch(patch, json={"narration": "Đổi lời"}).status_code, 200)
            self.assertEqual(client.get(url).json()["project"]["scenes"][0]["shots"], shots)

    def test_scene_source_switch_keeps_clip_and_other_scene_cache(self):
        from render_short import scene_media

        client, _, _ = self._make_client()
        scenes = self.proj_dir / "scenes"
        image, clip = scenes / "scene_01.png", scenes / "scene_01.mp4"
        image.write_bytes(b"image")
        clip.write_bytes(b"clip")
        cache = self.proj_dir / ".build_tmp" / "vi"
        cache.mkdir(parents=True)
        for index in ("00", "01"):
            (cache / f"clip_{index}.json").write_text("{}")
        url = "/api/projects/demo_test"
        with client:
            def current():
                return client.get(url).json()["project"]["scenes"][0]

            self.assertEqual(current()["render_source"], "clip")
            self.assertEqual(client.patch(url + "/scenes/scene_01", json={"visual.source": "image"}).status_code, 200)
            scene = current()
            self.assertEqual(scene["render_source"], "image")
            self.assertEqual(scene_media(scenes, scene, 0), [image])
            self.assertFalse((cache / "clip_00.json").exists())
            self.assertTrue((cache / "clip_01.json").exists())
            self.assertTrue(clip.exists())
            self.assertEqual(client.patch(url + "/scenes/scene_01", json={"visual.source": "auto"}).status_code, 200)
            self.assertEqual(scene_media(scenes, current(), 0), [clip])
            self.assertEqual(client.patch(url + "/scenes/scene_02", json={"visual.source": "clip"}).status_code, 409)

    def test_shorts_preview_is_read_only_and_scene_patch_saves_speaker(self):
        client, _, _ = self._make_client()
        url = "/api/projects/demo_test/scenes/scene_01"
        project = self.proj_dir / "project.json"
        old = project.read_text(encoding="utf-8")
        draft = {"camera_angle": "medium", "stickman_overlay": [{"character_id": "a", "position": "left", "opening_pose": "shrug"},
                                      {"character_id": "b", "position": "right"}],
                 "active_speaker_id": "b", "subtitle_y_ratio": .53, "shot_type": "medium_scene"}
        with client:
            response = client.post(url + "/shorts-preview", json=draft)
            self.assertEqual(response.status_code, 200, response.text[:200])
            self.assertTrue(any("Phụ đề che mặt" in w for w in response.json()["warnings"]))
            self.assertEqual(old, project.read_text(encoding="utf-8"))
            self.assertEqual(client.patch(url, json={**draft, "active_speaker_id": "missing"}).status_code, 422)
            self.assertEqual(client.patch(url, json=draft).status_code, 200)
            scenes = client.get("/api/projects/demo_test").json()["project"]["scenes"]
            self.assertEqual(scenes[0]["active_speaker_id"], "b")
            self.assertEqual(scenes[0]["camera_angle"], "medium")
            self.assertEqual(scenes[0]["stickman_overlay"][0]["opening_pose"], "shrug")
            self.assertEqual(scenes[0]["subtitle_y_ratio"], .53)
            self.assertNotIn("active_speaker_id", scenes[1])
            self.assertEqual(client.patch(url, json={"active_speaker_id": ""}).json()["scene"]["active_speaker_id"], "")
            macro = client.patch(url, json={**draft, "shot_type": "macro_object_only"})
            self.assertEqual(macro.status_code, 200)
            self.assertNotIn("active_speaker_id", macro.json()["scene"])

    def test_voice_direction_and_music_settings(self):
        client, _, _ = self._make_client()
        with client:
            url = "/api/projects/demo_test"
            delivery = {"emotion": "curious", "emphasis": "bí mật", "pause_before_ms": 200}
            res = client.patch(url + "/scenes/scene_01", json={"voice_direction": delivery})
            self.assertEqual(res.json()["scene"]["voice_direction"], delivery)
            self.assertEqual(client.patch(url + "/scenes/scene_01", json={"voice_direction": {"pause_before_ms": 900}}).status_code, 422)
            self.assertEqual(client.patch(url + "/localization", json={"lang": "vi", "bgm_volume_db": -24}).status_code, 200)
            self.assertEqual(client.get(url).json()["project"]["audio"]["bgm_volume_db"], -24)

    def test_project_scene_patch_preserves_other_scenes_and_blocks_traversal(self):
        client, _, _ = self._make_client()
        with client:
            r_list = client.get("/api/projects")
            self.assertEqual(r_list.status_code, 200)
            self.assertEqual(r_list.json()["projects"][0]["slug"], "demo_test")

            r_patch = client.patch(
                "/api/projects/demo_test/scenes/scene_01",
                json={
                    "narration": "Updated opening!",
                    "image_prompt": "Dark hallway 9:16",
                    "motion": "shake",
                    "visual.mode": "i2v",
                    "motion_prompt": "Slow creepy zoom",
                },
            )
            self.assertEqual(r_patch.status_code, 200, r_patch.text)

            saved = json.loads((self.proj_dir / "project.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["scenes"][0]["narration"], "Updated opening!")
            self.assertEqual(saved["scenes"][0]["visual"]["mode"], "i2v")
            self.assertTrue(saved["scenes"][0]["animate"])
            # Scene 2 must remain completely untouched
            self.assertEqual(saved["scenes"][1], {"id": "scene_02", "narration": "Second line.", "motion": "pan_left"})

            # Path traversal on media endpoint
            r_trav = client.get("/api/projects/demo_test/media/..%2F..%2F.env")
            self.assertIn(r_trav.status_code, (400, 404))

            # Leading-underscore project folder (e.g. _draft_proj) must work while dots remain blocked
            draft_dir = self.paths.projects_dir / "_draft_proj"
            draft_dir.mkdir(parents=True, exist_ok=True)
            (draft_dir / "project.json").write_text(
                json.dumps({"engine": "media", "scenes": [{"id": "scene_01", "narration": "Draft."}]}),
                encoding="utf-8",
            )
            self.assertEqual(client.get("/api/projects/_draft_proj").status_code, 200)
            self.assertEqual(
                client.patch("/api/projects/_draft_proj/scenes/scene_01", json={"narration": "Edited."}).status_code,
                200,
            )
            self.assertEqual(client.get("/api/projects/.hidden").status_code, 400)

    def test_upload_valid_and_corrupt_mp4_and_range_request(self):
        client, _, _ = self._make_client()
        with client:
            # 1. Corrupt / fake MP4 must be rejected
            r_bad = client.post(
                "/api/projects/demo_test/scenes/scene_01/upload-clip",
                files={"file": ("fake.mp4", b"not a real mp4 file at all", "video/mp4")},
            )
            self.assertEqual(r_bad.status_code, 400)
            self.assertFalse((self.proj_dir / "scenes" / "scene_01.mp4").exists())

            # 2. Valid tiny MP4 must pass FFprobe and be saved
            valid_src = self.root / "sample_clip.mp4"
            make_tiny_mp4(valid_src)
            r_ok = client.post(
                "/api/projects/demo_test/scenes/scene_01/upload-clip",
                files={"file": ("clip.mp4", valid_src.read_bytes(), "video/mp4")},
            )
            self.assertEqual(r_ok.status_code, 200, r_ok.text)
            saved_clip = self.proj_dir / "scenes" / "scene_01.mp4"
            self.assertTrue(saved_clip.is_file())

            # 3. HTTP Range Request on media endpoint
            r_range = client.get(
                "/api/projects/demo_test/media/scenes/scene_01.mp4",
                headers={"Range": "bytes=0-63"},
            )
            self.assertEqual(r_range.status_code, 206)
            self.assertEqual(len(r_range.content), 64)

    def test_render_concurrency_and_safe_cancel(self):
        def slow_mock_cmd(_job):
            return [
                sys.executable,
                "-c",
                "import time; print('rendering...', flush=True); time.sleep(10)",
            ]

        client, db, _ = self._make_client(command_builder=slow_mock_cmd)
        with client:
            j1 = client.post("/api/projects/demo_test/actions/render", json={}).json()["job"]["id"]
            # Wait for job 1 to enter RUNNING
            deadline = time.time() + 5
            while time.time() < deadline:
                if db.get_job(j1)["status"] == "RUNNING":
                    break
                time.sleep(0.05)
            self.assertEqual(db.get_job(j1)["status"], "RUNNING")

            # Submit second render job -> must stay QUEUED because render_concurrency = 1
            j2 = client.post("/api/projects/demo_test/actions/render", json={}).json()["job"]["id"]
            time.sleep(0.25)
            self.assertEqual(db.get_job(j2)["status"], "QUEUED")

            # Cancel job 2 while QUEUED, then cancel job 1 while RUNNING
            c2 = client.post(f"/api/jobs/{j2}/cancel")
            self.assertEqual(c2.status_code, 200)
            self.assertEqual(c2.json()["job"]["status"], "CANCELLED")

            c1 = client.post(f"/api/jobs/{j1}/cancel")
            self.assertEqual(c1.status_code, 200)
            self.assertEqual(c1.json()["job"]["status"], "CANCELLED")
            self.assertIsNone(db.get_job(j1)["pid"])

    def test_settings_never_exposes_raw_api_key(self):
        client, _, _ = self._make_client()
        with client:
            r = client.get("/api/settings")
            self.assertEqual(r.status_code, 200)
            body_text = r.text
            self.assertNotIn("AIzaSySuperSecretKey1234", body_text)
            gem = r.json()["secrets"]["GEMINI_API_KEY"]
            self.assertTrue(gem["configured"])
            self.assertEqual(gem["last4"], "1234")

            # Update another key and confirm secret remains masked
            r_put = client.put(
                "/api/settings",
                json={"FAL_KEY": "fal_live_secret_9876", "IMAGE_PROVIDER": "manual"},
            )
            self.assertEqual(r_put.status_code, 200)
            self.assertNotIn("fal_live_secret_9876", r_put.text)
            self.assertEqual(r_put.json()["secrets"]["FAL_KEY"]["last4"], "9876")
            self.assertEqual(r_put.json()["config"]["IMAGE_PROVIDER"], "manual")

    def test_startup_marks_stale_running_jobs_interrupted(self):
        db = JobDB(self.paths.db_path)
        job = db.create_job(kind="stage", project_slug="demo_test", stage="render")
        db.update_job(job["id"], status="RUNNING", pid=99999, retry_count=0)
        exhausted = db.create_job(kind="stage", project_slug="demo_test_2", stage="render")
        db.update_job(exhausted["id"], status="RUNNING", pid=99998, retry_count=2)

        client, _, _ = self._make_client()
        with client:
            refreshed = db.get_job(job["id"])
            self.assertIn(refreshed["status"], {"QUEUED", "RUNNING", "INTERRUPTED", "COMPLETED", "FAILED"})
            self.assertEqual(refreshed["retry_count"], 1)
            ex_ref = db.get_job(exhausted["id"])
            self.assertEqual(ex_ref["status"], "INTERRUPTED")
            self.assertIsNone(ex_ref["pid"])
        import time as _t
        _t.sleep(0.15)


if __name__ == "__main__":
    unittest.main()
