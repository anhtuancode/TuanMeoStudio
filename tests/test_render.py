"""Integration tests for the media renderer using real FFmpeg and local fixtures."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
import render_short


def cli(project, *args):
    return subprocess.run([sys.executable, str(ROOT / "main.py"), str(project), *args], capture_output=True, text=True)


class RenderIntegration(unittest.TestCase):
    def test_media_render_and_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            media = folder / "scenes"
            media.mkdir()
            for index in range(1, 6):
                subprocess.run([render_short.find_binary("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", f"color=c={'red' if index % 2 else 'blue'}:s=180x320", "-frames:v", "1", "-threads", "1", str(media / f"scene_{index:02d}.png")], check=True)
            scenes = [{"id": f"scene_{index:02d}", "durationSec": 0.6, "motion": "pan_left"} for index in range(1, 6)]
            project = folder / "project.json"
            project.write_text(json.dumps({"scenes": scenes, "audio": {"bgm_intro": None, "bgm_twist": None}}))
            original_build = render_short.build_scene_clip
            calls = 0

            def interrupt_second_scene(*args, **kwargs):
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise KeyboardInterrupt()
                return original_build(*args, **kwargs)

            with patch.object(render_short, "build_scene_clip", side_effect=interrupt_second_scene):
                with self.assertRaises(KeyboardInterrupt):
                    render_short.render_project(project)
            self.assertTrue((folder / ".build_tmp" / "clip_00.json").is_file())
            self.assertFalse((folder / "output.mp4").exists())
            first = cli(project)
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            self.assertIn("[CACHE] scene_01: video", first.stdout)
            self.assertTrue((folder / "output.mp4").is_file())
            cached_clip = folder / ".build_tmp" / "clip_00.mp4"
            timestamp = cached_clip.stat().st_mtime_ns
            # Replace one source with actual video; prior four scenes should be reused.
            subprocess.run([render_short.find_binary("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=180x320:r=30", "-t", "0.5", "-c:v", "libx264", str(media / "scene_05.mp4")], check=True)
            # Simulate interruption after one cached scene was invalidated.
            (folder / ".build_tmp" / "clip_03.json").unlink()
            second = cli(project)
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertIn("[CACHE] scene_01: video", second.stdout)
            self.assertIn("[RENDER] scene_04: video", second.stdout)
            self.assertIn("[RENDER] scene_05: video", second.stdout)
            self.assertEqual(cached_clip.stat().st_mtime_ns, timestamp)
            result = subprocess.check_output([render_short.find_binary("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(folder / "output.mp4")])
            info = json.loads(result)
            video = next(stream for stream in info["streams"] if stream["codec_type"] == "video")
            audio = next(stream for stream in info["streams"] if stream["codec_type"] == "audio")
            self.assertEqual((video["width"], video["height"]), (1080, 1920))
            self.assertEqual(video["r_frame_rate"], "30/1")
            self.assertLess(abs(float(video["duration"]) - float(audio["duration"])), 0.15)
            self.assertAlmostEqual(float(info["format"]["duration"]), 3.0, delta=0.25)
            (media / "scene_01.png").unlink()
            (media / "scene_02.png").unlink()
            invalid = cli(project, "--check")
            self.assertNotEqual(invalid.returncode, 0)
            self.assertIn("scene_01", invalid.stderr)
            self.assertIn("scene_02", invalid.stderr)
            self.assertTrue((folder / "output.mp4").is_file())

    def test_subtitle_chunks_do_not_overlap(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "subtitles.ass"
            words = [{"text": f"word{index}", "startSec": index * 0.1, "endSec": (index + 1) * 0.1} for index in range(6)]
            render_short.generate_ass_subtitles([{"words": words, "endSec": 0.6}], file)
            events = [line.split(",") for line in file.read_text(encoding="utf-8-sig").splitlines() if line.startswith("Dialogue:")]
            self.assertEqual(len(events), 2)
            self.assertEqual(events[0][2], events[1][1])
            self.assertEqual(events[1][2], "0:00:00.57")

    def test_validation_rejects_bad_assets_and_3d_schema(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "scenes").mkdir()
            (folder / "scenes/scene_01.png").write_bytes(b"not a real image")
            project = folder / "project.json"
            project.write_text(json.dumps({"scenes": [{"id": "scene_01", "sfx": "unavailable.mp3"}], "audio": {"bgm_intro": "unavailable.mp3"}}))
            invalid = cli(project, "--check")
            self.assertEqual(invalid.returncode, 1)
            self.assertIn("scene_01", invalid.stderr)
            self.assertIn("bgm_intro", invalid.stderr)
            original = json.loads((ROOT / "tests/fixtures/project.json").read_text(encoding="utf-8"))
            original["scenes"][0].pop("camera")
            project.write_text(json.dumps(original))
            invalid_3d = cli(project, "--check")
            self.assertEqual(invalid_3d.returncode, 1)
            self.assertIn("Missing 3D field: camera", invalid_3d.stderr)

    @unittest.skipUnless(os.environ.get("RUN_REMOTION_TEST") == "1", "Set RUN_REMOTION_TEST=1 for local Chromium smoke test")
    def test_remotion_render_and_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "project.json"
            data = json.loads((ROOT / "tests/fixtures/project.json").read_text(encoding="utf-8"))
            data["audio"] = {}
            data["meta"].update({"width": 360, "height": 640})
            data["scenes"] = data["scenes"][:2]
            for scene in data["scenes"]:
                scene.update({"narration": "", "durationSec": 0.6})
            project.write_text(json.dumps(data))
            shared_assets = [ROOT / "remotion/src/generated/timeline.json", ROOT / "remotion/public/audio/voiceover.mp3"]
            backups = {path: path.read_bytes() if path.exists() else None for path in shared_assets}
            try:
                first = cli(project)
                self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
                # Simulate one scene being interrupted and ensure the completed scene is reused.
                (project.parent / ".build_tmp/remotion_01.json").unlink()
                second = cli(project)
                self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
                self.assertIn(f"[CACHE] {data['scenes'][0]['id']}: 3D video", second.stdout)
                self.assertIn(f"[RENDER] {data['scenes'][1]['id']}: 3D video", second.stdout)
                output = project.parent / "output.mp4"
                info = json.loads(subprocess.check_output([render_short.find_binary("ffprobe"), "-v", "error", "-show_streams", "-of", "json", str(output)]))
                video = next(stream for stream in info["streams"] if stream["codec_type"] == "video")
                audio = next(stream for stream in info["streams"] if stream["codec_type"] == "audio")
                self.assertEqual((video["width"], video["height"]), (360, 640))
                self.assertLess(abs(float(video["duration"]) - float(audio["duration"])), 0.1)
            finally:
                for path, content in backups.items():
                    if content is None:
                        path.unlink(missing_ok=True)
                    else:
                        path.write_bytes(content)


if __name__ == "__main__":
    unittest.main()
