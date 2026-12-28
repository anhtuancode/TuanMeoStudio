"""Tests for zero-watermark image fallback chain and pre-publish video review gate ($0 mocked)."""
from __future__ import annotations

import base64
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from api.app import create_app
from api.paths import StudioPaths
from error_translator import translate_error
from image_adapters.aihorde import AIHordeAdapter
from image_adapters.auto import AutoImageAdapter, _is_configured
from image_adapters.cloudflare import CloudflareAdapter
from image_adapters.pollinations import PollinationsAdapter
from phase2_common import HttpJsonError
import render_short


def _make_tiny_mp4(out_path: Path, color: str = "navy") -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            render_short.find_binary("ffmpeg"),
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=c={color}:s=270x480:d=1.2:r=30",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=stereo",
            "-shortest",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(out_path),
        ],
        check=True,
    )


def _setup_project(proj_dir: Path, *, image_provider: str = "cloudflare", image_model: str = "flux") -> Path:
    (proj_dir / "scenes").mkdir(parents=True, exist_ok=True)
    work_dir = proj_dir / ".build_tmp" / "vi"
    work_dir.mkdir(parents=True, exist_ok=True)
    video_path = proj_dir / "output_vi.mp4"
    _make_tiny_mp4(video_path)
    (proj_dir / "project.json").write_text(
        json.dumps(
            {
                "meta": {"title": "Test Review Project"},
                "scenes": [
                    {"id": "scene_01", "narration": "Bí mật lăng mộ cổ đại.", "image_prompt": "Ancient tomb hill at dusk"},
                    {"id": "scene_02", "narration": "Dòng sông thủy ngân bên dưới.", "image_prompt": "Mercury river cutaway"},
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (work_dir / "qa_report.json").write_text(json.dumps({"status": "passed", "issues": []}), encoding="utf-8")
    (work_dir / "timeline.json").write_text(
        json.dumps(
            {
                "fps": 30,
                "scenes": [
                    {"id": "scene_01", "start_frame": 0, "end_frame": 18},
                    {"id": "scene_02", "start_frame": 18, "end_frame": 36},
                ],
            }
        ),
        encoding="utf-8",
    )
    (proj_dir / ".build_tmp" / "image_state.json").write_text(
        json.dumps(
            {
                "scenes": {
                    "scene_01": {"provider": image_provider, "model": image_model},
                    "scene_02": {"provider": image_provider, "model": image_model},
                }
            }
        ),
        encoding="utf-8",
    )
    return video_path


class TestCleanImagesAndReviewGate(unittest.TestCase):
    def test_pollinations_keyed_endpoint_and_auto_skips_unkeyed(self) -> None:
        resp = MagicMock()
        resp.__enter__.return_value = resp
        resp.headers = {}
        resp.read.return_value = b"CLEAN_FLUX"
        with patch("image_adapters.pollinations.env", return_value="pk_test_123"), patch(
            "urllib.request.urlopen", return_value=resp
        ) as mocked_open:
            adapter = PollinationsAdapter()
            data = adapter.generate("ancient tomb", 99)
            self.assertEqual(data, b"CLEAN_FLUX")
            self.assertEqual(adapter.model, "flux")
            req = mocked_open.call_args.args[0]
            self.assertIn("https://gen.pollinations.ai/image/", req.full_url)
            self.assertIn("model=flux", req.full_url)
            self.assertIn("nologo=true", req.full_url)
            self.assertEqual(req.get_header("Authorization"), "Bearer pk_test_123")

        # Without POLLINATIONS_API_KEY, auto chain must NOT pick anonymous watermarked Pollinations
        with patch("image_adapters.auto.env", return_value=""):
            self.assertFalse(_is_configured("pollinations"))
            self.assertTrue(_is_configured("aihorde"))

        fake_cf = MagicMock(name="cloudflare", model="flux")
        fake_cf.name = "cloudflare"
        fake_cf.generate.side_effect = HttpJsonError(429, "quota exhausted")
        fake_pol = MagicMock(name="pollinations", model="sana")
        fake_pol.name = "pollinations"
        fake_horde = MagicMock(name="aihorde", model="sdxl")
        fake_horde.name = "aihorde"
        fake_horde.generate.return_value = b"HORDE_CLEAN"
        auto = AutoImageAdapter(
            adapters=[fake_cf, fake_pol, fake_horde],
            configured_fn=lambda name: name in {"cloudflare", "aihorde"},
            sleep_fn=lambda _s: None,
        )
        self.assertEqual(auto.generate("clean scene", 1), b"HORDE_CLEAN")
        self.assertEqual(auto.last_used_provider, "aihorde")
        self.assertEqual(fake_pol.generate.call_count, 0)

    def test_aihorde_adapter_async_poll_and_download(self) -> None:
        resp_img = MagicMock()
        resp_img.__enter__.return_value = resp_img
        resp_img.read.return_value = b"HORDE_PNG"

        def fake_get(self_obj, url, headers):
            if "/check/" in url:
                return {"done": True, "faulted": False, "is_possible": True}
            return {"generations": [{"img": "https://cdn.aihorde.test/img.webp"}]}

        with patch("image_adapters.aihorde.env", return_value=""), patch(
            "image_adapters.aihorde.post_json", return_value={"id": "job-123"}
        ) as mock_post, patch.object(AIHordeAdapter, "_get_json", fake_get), patch(
            "urllib.request.urlopen", return_value=resp_img
        ):
            data = AIHordeAdapter(sleep_fn=lambda _s: None).generate("tomb hill", 77, negative_prompt="logo")
            self.assertEqual(data, b"HORDE_PNG")
            self.assertIn("### logo", mock_post.call_args.args[1]["prompt"])

    def test_cloudflare_rotates_backup_accounts_on_429(self) -> None:
        env_map = {
            "CLOUDFLARE_ACCOUNT_ID": "acc1",
            "CLOUDFLARE_API_TOKEN": "tok1",
            "CLOUDFLARE_BACKUP_ACCOUNTS": "acc2:tok2",
        }
        payload_ok = {"result": {"image": base64.b64encode(b"CF_BACKUP_OK").decode()}}
        with patch("image_adapters.cloudflare.env", side_effect=lambda k: env_map.get(k, "")), patch(
            "image_adapters.cloudflare.post_json",
            side_effect=[HttpJsonError(429, "limit"), payload_ok],
        ) as mock_post:
            data = CloudflareAdapter().generate("clean hill", 12)
            self.assertEqual(data, b"CF_BACKUP_OK")
            self.assertEqual(mock_post.call_count, 2)
            self.assertIn("/accounts/acc2/", mock_post.call_args_list[1].args[0])

    def test_auto_chain_excludes_gemini_and_fallback_models_stay_flash_lite(self) -> None:
        from image_adapters.auto import CHAIN_CLASSES
        from phase2_common import GEMINI_FALLBACK_MODELS

        self.assertNotIn("gemini", [cls.name for cls in CHAIN_CLASSES])
        self.assertTrue(all("flash-lite" in m for m in GEMINI_FALLBACK_MODELS))

    def test_review_endpoints_removed(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            root = Path(td)
            _setup_project(root / "projects" / "demo_rev")
            app = create_app(paths=StudioPaths(root=root))
            with TestClient(app) as client:
                self.assertEqual(client.get("/api/projects/demo_rev/review").status_code, 404)
                self.assertEqual(client.post("/api/projects/demo_rev/review").status_code, 404)
                self.assertEqual(client.post("/api/projects/demo_rev/review/approve").status_code, 404)
            app.state.job_manager.shutdown()


if __name__ == "__main__":
    unittest.main()
