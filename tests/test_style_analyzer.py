import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
import style_analyzer as analyzer


def style_fixture():
    return {
        "visual_style": {"graphics": "blocky stylized", "lighting": "warm", "palette": ["#FFAA00"], "negative_prompt": "text"},
        "pacing": {"scene_count": 9, "average_scene_seconds": 5, "motions": ["zoom_in", "shake"]},
        "storytelling": {"hook": "question", "structure": "setup then tension", "twist": "reveal", "tone": "warm"},
        "audio_subtitle": {"voiceRate": "+15%", "voice": "en-US-AndrewNeural", "subtitle_style": "phrase", "highlight_groups": ["emotion"]}
    }


def _make_sample_video(dest: Path) -> Path:
    from render_short import find_binary
    subprocess.run(
        [
            find_binary("ffmpeg"), "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=royalblue:s=1080x1920:r=30:d=1.2",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(dest),
        ],
        check=True,
    )
    return dest


class StyleTests(unittest.TestCase):
    def test_probe_and_keyframes(self):
        with tempfile.TemporaryDirectory() as td:
            video = _make_sample_video(Path(td) / "sample.mp4")
            info = analyzer.probe_video(video)
            self.assertEqual((info["width"], info["height"], info["fps"]), (1080, 1920, 30))
            self.assertGreater(info["duration_seconds"], 0)
            self.assertGreater(info["average_scene_seconds"], 0)
            self.assertTrue(any("inlineData" in frame for frame in analyzer.keyframes(video, info)))

    def test_mock_structured_http(self):
        from phase2_common import gemini_json
        from unittest.mock import MagicMock
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = json.dumps({"candidates": [{"content": {"parts": [{"text": json.dumps(style_fixture())}]}}]})
        with patch("phase2_common.env", side_effect=lambda key, default="": "test" if key == "GEMINI_API_KEY" else default), patch("urllib.request.urlopen", return_value=response) as request:
            profile = gemini_json([{"text": "example"}], analyzer.STYLE_SCHEMA)
            self.assertEqual(analyzer.validate_style(profile), style_fixture())
            payload = json.loads(request.call_args.args[0].data)
            self.assertIn("responseJsonSchema", payload["generationConfig"])

    def test_style_file_and_invalid_profile(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(analyzer, "ROOT", Path(directory)), patch.object(analyzer, "probe_video", return_value={"duration_seconds": 1, "cut_times": []}), patch.object(analyzer, "keyframes", return_value=[]), patch.object(analyzer, "gemini_json", return_value=style_fixture()):
            sample_mp4 = Path(directory) / "sample.mp4"
            sample_mp4.write_bytes(b"fake")
            target = analyzer.analyze(sample_mp4, "sample")
            self.assertEqual(json.loads(target.read_text())["visual_style"], style_fixture()["visual_style"])
            with self.assertRaises(ValueError):
                analyzer.validate_style({})
