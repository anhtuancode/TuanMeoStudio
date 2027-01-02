import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
from api.app import create_app
from api.paths import StudioPaths
from phase2_common import HttpJsonError
import survival


class SurvivalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "film" / "project.json"
        self.idea = "Thành phố mất điện 30 ngày"

    def test_web_modes_and_short_limits(self):
        app = create_app(paths=StudioPaths(root=self.root))
        with TestClient(app) as client, patch.object(app.state.job_manager, "_start_worker") as start:
            payload = {"idea": self.idea, "duration": 600, "auto_produce": True}
            result = client.post("/api/projects/generate-longform", json=payload)
            self.assertEqual(result.status_code, 200, result.text)
            job = result.json()["job"]
            command = app.state.job_manager._default_build_command(job)
            self.assertIn("--survival", command)
            self.assertIn("--auto", command)
            self.assertEqual(client.post("/api/projects/generate-longform", json=payload).json()["job"]["id"], job["id"])
            start.assert_called_once()
            self.assertEqual(client.post("/api/projects/generate-longform", json={**payload, "max_project_cost": 1}).status_code, 422)
            self.assertEqual(client.post("/api/projects/generate-longform", json={**payload, "duration": 45}).status_code, 422)
            self.assertEqual(client.post("/api/projects/generate", json={**payload, "style": "local"}).status_code, 422)
            draft = client.post("/api/projects/generate-longform", json={**payload, "auto_produce": False, "slug": "draft"}).json()
            self.assertNotIn("--auto", app.state.job_manager._default_build_command(draft["job"]))

    def test_chapters_and_resume(self):
        for duration, (count, limit) in survival.TARGETS.items():
            path = self.root / str(duration) / "project.json"
            project = survival.create(path, self.idea, duration)
            self.assertEqual(len({s["chapter"] for s in project["scenes"]}), count)
            self.assertEqual(project["pipeline"]["image_request_limit"], limit)
            self.assertEqual(project["pipeline"]["budget"]["max_project_cost"], 0)
            self.assertEqual(project["scenes"][-1]["survival_state"]["day"], 30)
            self.assertEqual(survival.create(path, self.idea, duration), project)
            with self.assertRaises(ValueError):
                survival.create(path, "Mất điện ở đảo", duration)

    def test_directed_events_and_dialogue(self):
        from audio_pipeline import _speaker_voice
        from stickman_compositor import resolve_scene_characters
        for seconds in survival.TARGETS:
            obj = survival.create(self.root/str(seconds)/"project.json",self.idea,seconds)
            scenes = obj["scenes"]
            report = {"issues": [], "status": "passed"}
            survival.review(obj, [{} for _ in scenes], report, lambda *a, **kw: report["issues"].append({}))
            self.assertGreater(report["survival"]["inserts"], 0)
            events = {s["event"]:s for s in scenes if s.get("event")}
            self.assertLess(scenes.index(events["father"]),scenes.index(events["supply"]))
            self.assertLess(scenes.index(events["supply"]),scenes.index(events["signal"]))
            self.assertEqual(events["queue"]["location_id"],"school")
            self.assertEqual(events["warning"]["active_speaker_id"],"mai")
            self.assertEqual(_speaker_voice(obj,events["warning"],"fallback"),"vieneu:Ngọc Linh")
            self.assertEqual(resolve_scene_characters(obj,events["stairs"])[-1]["expression"],"exhausted")
            self.assertEqual(events["power"]["scene_mood_light"],"warm_lit")
            self.assertEqual(events["fan"]["scene_mood_light"],"night_blue")
            self.assertEqual([events[k]["detail"] for k in ("inventory","map","letter")],["notebook","map","letter"])
            self.assertGreaterEqual(len({s["location_id"] for s in scenes}),9)
            self.assertEqual(scenes[-1]["event"],"cta")
            events["father"]["event"] = "supply"
            with self.assertRaises(ValueError):
                survival.validate(obj)

    def test_custom_episode_and_upgrade(self):
        story = "\n".join(["Tôi nhìn bầu trời mùa đông. Tôi mang túi đi vào rừng tìm đường về trại."]*40)
        obj = survival.create(self.path,story,600)
        self.assertEqual(obj["meta"]["episode"],"custom")
        self.assertTrue(all(s["action"]=="carry" for s in obj["scenes"]))
        self.assertTrue(all(s["location_id"]=="forest" for s in obj["scenes"]))
        self.assertFalse(obj["scenes"][0]["survival_hud"]["resources"])
        self.assertTrue(all(not s.get("event") for s in obj["scenes"]))
        obj["meta"].pop("version")
        survival.atomic_json(self.path,obj)
        survival.upgrade(self.path)
        self.assertEqual(len(list(self.path.parent.glob("project.before-*.json"))),1)
        self.assertEqual(json.loads(self.path.read_text("utf8"))["meta"]["version"],3)

    def test_sound_and_cue(self):
        from survival_sound import effect
        from survival_motion import anchor
        self.assertEqual(anchor({"event":"power"},[{"text":"tách","startSec":1.5}],4),1.5)
        reply = effect("reply")
        self.assertGreater(max(reply[103200:106000]),.01)
        self.assertLess(max(abs(reply[72000:102000])),.001)

    def test_writer_resume_and_state_validation(self):
        calls = []
        def write(prompt):
            calls.append(prompt)
            if len(calls) == 1:
                return {"chapters": [{"title": str(i)} for i in range(6)]}
            if len(calls) == 4:
                raise TimeoutError()
            return {"scenes": [{"narration": "Tôi mở một chai nước.", "water_delta": -1}]}
        with self.assertRaises(TimeoutError):
            survival.create(self.path, self.idea, 600, write)
        project = survival.create(self.path, self.idea, 600, write)
        self.assertEqual(len(calls), 8)
        self.assertEqual(project["scenes"][-1]["survival_state"]["water"], 6)
        project["scenes"][0]["stickman_overlay"][0]["outfit_color"] = "red"
        with self.assertRaises(ValueError):
            survival.validate(project)

    def test_local_cache_and_pause(self):
        project = survival.create(self.path, self.idea, 600)
        project["scenes"] = project["scenes"][1:3]
        for scene in project["scenes"]:
            scene["background_view"] = "wide"
        timeline = {"fps": 30, "total_frames": 360, "scenes": [
            {"start_frame": i*180, "duration_ms": 6000} for i in range(2)]}
        plan = survival.plan_images(self.path, project, timeline)
        self.assertEqual((plan["backgrounds"], plan["reused"]), (1, 1))
        with patch("phase2_common.post_json", side_effect=AssertionError), patch("locations_2d.render_location_bg", wraps=__import__("locations_2d").render_location_bg) as draw:
            flag = self.path.parent / ".build_tmp" / "survival.pause"
            flag.touch()
            with self.assertRaises(RuntimeError):
                survival.prepare_images(self.path, project, plan)
            survival.prepare_images(self.path, project, plan)
            project["scenes"][0]["stickman_overlay"][0]["pose"] = "shrug"
            survival.prepare_images(self.path, project, plan)
            draw.assert_called_once()
            self.assertEqual(plan["requests"], 0)

    def test_voice_cache_survives_insertion_and_measured_gate(self):
        import render_short as render
        project = survival.create(self.path, self.idea, 600)
        work = self.path.parent / ".build_tmp" / "vi"
        work.mkdir(exist_ok=True)
        def fake_voice(text, voice, rate, output, **kwargs):
            output.write_bytes(b"voice")
            return []
        with patch.object(render, "synthesize_vieneu", side_effect=fake_voice) as synth, \
             patch.object(render, "_trim_silence_and_adjust_words", side_effect=lambda ff, fp, src, dst, *a, **kw: dst.write_bytes(src.read_bytes()) and []), \
             patch.object(render, "run_cmd", side_effect=lambda args, **kw: Path(args[-1]).write_bytes(b"padded")):
            scene = {**project["scenes"][0], "_local_2d": True, "_survival": True}
            for i in (0, 5):
                render.prepare_scene_voice(scene, i, work, "ffmpeg", "vieneu:Thiện Minh", "+0%", storytelling=True)
            synth.assert_called_once()
        timing = {"fps": 30, "total_frames": 120, "scenes": [
            {"start_frame": i*30, "duration_ms": 1000} for i in range(len(project["scenes"]))]}
        with patch("audio_pipeline.resolve_timeline", return_value=(timing, [])), \
             patch("survival.prepare_images") as images:
            with self.assertRaisesRegex(ValueError, "mục tiêu"):
                survival.produce(self.path, project)
            images.assert_not_called()

    def test_limit_includes_account_rotation_and_resume(self):
        work = self.path.parent / ".build_tmp" / "survival"
        work.mkdir(parents=True)
        row = {"id": "s1", "key": "key", "location": "kitchen", "view": "wide"}
        plan = {"limit": 2, "requests": 0}
        with patch("survival.env", return_value="1"), patch("image_adapters.cloudflare._cloudflare_accounts", return_value=[("one","token"),("two","token")]), patch("image_adapters.cloudflare.post_json", side_effect=HttpJsonError(429, "quota")) as send:
            for _ in range(2):
                with self.assertRaises(ValueError):
                    survival.cloud_background(self.path.parent, row, plan, work/"test.png", (1920,1080))
            self.assertEqual(send.call_count, 2)
            self.assertEqual(len(json.loads((work/"requests.json").read_text("utf8"))), 2)
