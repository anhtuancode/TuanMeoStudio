import base64
import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
import image_engine as images
from image_adapters.cloudflare import CloudflareAdapter
from image_adapters.gemini import GeminiAdapter
from image_adapters.pollinations import PollinationsAdapter
from phase2_common import seed


def _sample_png_bytes() -> bytes:
    from render_short import find_binary
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "sample.png"
        subprocess.run(
            [find_binary("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=royalblue:s=360x640", "-frames:v", "1", str(out)],
            check=True,
        )
        return out.read_bytes()


class ImageTests(unittest.TestCase):
    def test_provider_selection_and_cloudflare_http(self):
        for name in ("auto", "cloudflare", "pollinations", "gemini", "manual"):
            self.assertEqual(images.select_provider({}, name).name, name)
        with patch("image_engine.env", side_effect=lambda name: "test" if name.startswith("CLOUDFLARE") else ""):
            self.assertEqual(images.select_provider({}).name, "auto")
        with patch("image_engine.env", side_effect=lambda name: "cloudflare" if name == "IMAGE_PROVIDER" else ""):
            self.assertEqual(images.select_provider({}).name, "cloudflare")
        with patch("image_adapters.cloudflare.env", return_value="test"), patch("image_adapters.cloudflare.post_json", return_value={"result": {"image": base64.b64encode(b"image").decode()}}) as mock:
            self.assertEqual(CloudflareAdapter().generate("prompt", 123), b"image")
            self.assertEqual(mock.call_args.args[1], {"prompt": "prompt", "steps": 4})
            self.assertNotIn("seed", mock.call_args.args[1])
            sdxl = CloudflareAdapter()
            sdxl.model = "@cf/stabilityai/stable-diffusion-xl-base-1.0"
            self.assertEqual(sdxl.generate("prompt", 123), b"image")
            self.assertEqual(mock.call_args.args[1]["seed"], 123)

    def test_stable_seed(self):
        result = subprocess.check_output([sys.executable, "-c", "from phase2_common import seed; print(seed('hello'))"], cwd=ROOT / "engine", env={**os.environ, "PYTHONHASHSEED": "random"})
        self.assertEqual(int(result), seed("hello"))

    def test_pollinations_retry_and_gemini_response(self):
        from unittest.mock import MagicMock
        response = MagicMock()
        response.__enter__.return_value = response
        response.headers = {}
        response.read.return_value = b"image"
        limit = urllib.error.HTTPError("https://example.test", 429, "limited", {"Retry-After": "2"}, None)
        with patch("urllib.request.urlopen", side_effect=[limit, response]) as request, patch("time.sleep") as sleep:
            self.assertEqual(PollinationsAdapter().generate("prompt", 42), b"image")
            self.assertEqual(request.call_count, 2)
            sleep.assert_called_once_with(2)
        payload = {"candidates": [{"content": {"parts": [{"inlineData": {
            "mimeType": "image/png", "data": base64.b64encode(b"image").decode()}}]}}]}
        with patch("image_adapters.gemini.env", return_value="test"), patch("image_adapters.gemini.post_json", return_value=payload) as request:
            self.assertEqual(GeminiAdapter().generate("prompt", 42), b"image")
            self.assertEqual(request.call_args.args[1]["generationConfig"]["imageConfig"]["aspectRatio"], "9:16")

    def test_invalid_images(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "image.png"
            for data in (b"", b"broken", b"\x89PNG\r\n\x1a\n" + b"broken"):
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    images.validate_image(path)

    def test_resume_and_force_only_one(self):
        data = _sample_png_bytes()
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            project = folder / "project.json"
            project.write_text(json.dumps({"scenes": [{"id": "scene_01", "image_prompt": "first"}, {"id": "scene_02", "image_prompt": "second"}]}))
            with patch.object(CloudflareAdapter, "generate", return_value=data) as generate:
                manifest = images.process_project(project, "cloudflare")
                self.assertEqual(generate.call_count, 2)
                images.process_project(project, "cloudflare")
                self.assertEqual(generate.call_count, 2)
                images.process_project(project, "cloudflare", "scene_02", True)
                self.assertEqual(generate.call_count, 3)
                self.assertEqual(generate.call_args.args[0], "second")
                state = json.loads(manifest.read_text())
                self.assertEqual(state["scenes"]["scene_01"]["status"], "completed")

    def test_reject_bad_download(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "image.png"
            with self.assertRaises(ValueError):
                images.install_image(b"bad", path)
            self.assertFalse(path.exists())
            self.assertFalse(list(Path(directory).glob("*.part")))

    def test_changed_profile_regenerates_with_updated_prompt(self):
        from test_script_generator import storyboard
        from test_style_analyzer import style_fixture
        from script_generator import normalize
        data = _sample_png_bytes()
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "project.json"
            content = normalize(storyboard(), style_fixture(), "sample", "vi", 45)
            project.write_text(json.dumps(content))
            with patch.object(CloudflareAdapter, "generate", return_value=data) as generate:
                images.process_project(project, "cloudflare", "scene_01")
                self.assertIn("yellow jacket", generate.call_args.args[0])
                content["character_profiles"]["boy"]["outfit"] = "green jacket"
                project.write_text(json.dumps(content))
                images.process_project(project, "cloudflare", "scene_01")
                self.assertEqual(generate.call_count, 2)
                self.assertIn("green jacket", generate.call_args.args[0])
                self.assertNotIn("yellow jacket", generate.call_args.args[0])
