"""Tests for AutoImageAdapter fallback, 1-click full_auto 4-step pipeline, resume, and API endpoints."""
from __future__ import annotations

import json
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
from api.paths import StudioPaths
from error_translator import translate_error
import full_pipeline
from image_adapters.auto import AutoImageAdapter
from image_adapters.base import BaseImageAdapter
import image_engine
from phase2_common import HttpJsonError
import render_short
import script_generator
import seo_generator


def _make_png_bytes(color: str = "royalblue", width: int = 360, height: int = 640) -> bytes:
    ffmpeg = render_short.find_binary("ffmpeg")
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        p = Path(tf.name)
    try:
        subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={color}:s={width}x{height}:d=1", "-frames:v", "1", str(p)],
            check=True,
        )
        return p.read_bytes()
    finally:
        p.unlink(missing_ok=True)


class _FakeAdapter(BaseImageAdapter):
    def __init__(self, name: str, model: str, result: bytes | Exception):
        self.name = name
        self.model = model
        self._result = result
        self.calls = 0

    def generate(self, prompt: str, seed: int) -> bytes:
        self.calls += 1
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


class TestFullAutoPipeline(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.tmp.name)
        (self.root / "projects").mkdir(parents=True)
        self.paths = StudioPaths(root=self.root)
        self.app = create_app(paths=self.paths)
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.client.close()
        self.app.state.job_manager.shutdown()
        self.tmp.cleanup()

    def test_auto_image_adapter_fallback_and_total_failure_translation(self) -> None:
        a1 = _FakeAdapter("cloudflare", "flux", HttpJsonError(429, "HTTP 429 rate limited"))
        a2 = _FakeAdapter("gemini", "img", HttpJsonError(402, "HTTP 402 payment required"))
        a3 = _FakeAdapter("pollinations", "sana", b"VALID_BYTES")

        auto = AutoImageAdapter(
            adapters=[a1, a2, a3],
            configured_fn=lambda _name: True,
            sleep_fn=lambda _s: None,
        )
        data = auto.generate("prompt", 123)
        self.assertEqual(data, b"VALID_BYTES")
        self.assertEqual(auto.last_used_provider, "pollinations")
        self.assertIn("cloudflare", auto.disabled_providers)
        self.assertIn("gemini", auto.disabled_providers)

        # Second call skips already-disabled providers immediately
        data2 = auto.generate("prompt2", 456)
        self.assertEqual(data2, b"VALID_BYTES")
        self.assertEqual(a1.calls, 1)
        self.assertEqual(a2.calls, 1)
        self.assertEqual(a3.calls, 2)

        # 404 also disables a provider immediately without retrying
        a404 = _FakeAdapter("gemini", "missing-model", HttpJsonError(404, "HTTP 404 not found"))
        a_ok = _FakeAdapter("pollinations", "sana", b"FALLBACK_BYTES")
        auto_404 = AutoImageAdapter(
            adapters=[a404, a_ok],
            configured_fn=lambda _name: True,
            sleep_fn=lambda _s: None,
        )
        self.assertEqual(auto_404.generate("prompt", 7), b"FALLBACK_BYTES")
        self.assertEqual(a404.calls, 1)
        self.assertIn("gemini", auto_404.disabled_providers)
        self.assertEqual(auto_404.last_used_provider, "pollinations")

        # When ALL fail -> clear Vietnamese message via error_translator
        all_bad = AutoImageAdapter(
            adapters=[_FakeAdapter("cloudflare", "flux", HttpJsonError(402, "402"))],
            configured_fn=lambda _name: True,
            sleep_fn=lambda _s: None,
        )
        with self.assertRaises(RuntimeError) as ctx:
            all_bad.generate("prompt", 1)
        tr = translate_error(str(ctx.exception))
        self.assertEqual(tr["error_code"], "IMAGE_AUTO_UNAVAILABLE")
        self.assertIn("kịch bản", tr["user_message_vi"])

    def test_full_auto_4_steps_and_resume_skips_cached_images(self) -> None:
        png_bytes = _make_png_bytes()
        empty_audio = self.root / "empty_audio"
        empty_audio.mkdir()

        def fake_create(idea, style_name, slug, lang="vi", duration=45, motion_mode="hybrid", **kwargs):
            pdir = self.paths.projects_dir / slug
            (pdir / "scenes").mkdir(parents=True, exist_ok=True)
            proj = {
                "engine": "media",
                "style_ref": style_name,
                "meta": {"title": "Auto 1-Click Test", "language": "vi", "voice": "vi-VN-NamMinhNeural", "voiceRate": "+12%"},
                "audio": {},
                "character_profiles": {},
                "scenes": [
                    {"id": f"scene_{i:02d}", "phase": "tension", "narration": "", "durationSec": 0.7, "motion": "zoom_in", "transition": "fade", "image_prompt": f"Bright scene {i}", "highlight_words": []}
                    for i in range(1, 5)
                ],
            }
            pj = pdir / "project.json"
            pj.write_text(json.dumps(proj, ensure_ascii=False), encoding="utf-8")
            return pj

        gen_calls: list[str] = []

        def fake_gen(prompt: str, seed: int, negative_prompt: str | None = None) -> bytes:
            gen_calls.append(prompt)
            return png_bytes

        def fake_seo(proj_json: Path, lang: str = "vi") -> dict:
            seo_path = proj_json.parent / ".build_tmp" / "vi" / "seo.json"
            seo_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"title_options": ["Auto Video"], "selected_title": "Auto Video", "description": "Mô tả", "tags": ["ai"], "thumbnail_scene_id": "scene_01"}
            seo_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            return payload

        fake_adapter = AutoImageAdapter(
            adapters=[_FakeAdapter("pollinations", "sana", png_bytes)],
            configured_fn=lambda _n: True,
            sleep_fn=lambda _s: None,
        )
        fake_adapter.generate = fake_gen  # type: ignore[method-assign]

        with (
            patch.object(script_generator, "create_project", side_effect=fake_create) as mock_script,
            patch.object(image_engine, "select_provider", return_value=fake_adapter),
            patch.object(render_short, "ASSETS_AUDIO_DIR", empty_audio),
            patch.object(seo_generator, "generate_seo", side_effect=fake_seo) as mock_seo,
        ):
            res = full_pipeline.run_full_auto(
                "auto_demo",
                idea="Ý tưởng thử nghiệm",
                style_name="tech_ai",
                duration=30,
                projects_root=self.paths.projects_dir,
            )

        self.assertEqual(mock_script.call_count, 1)
        self.assertEqual(len(gen_calls), 4)
        self.assertEqual(mock_seo.call_count, 1)
        self.assertTrue(res["seo_generated"])
        out_mp4 = Path(res["output_video"])
        self.assertTrue(out_mp4.is_file())
        qa = json.loads((self.paths.projects_dir / "auto_demo" / ".build_tmp" / "vi" / "qa_report.json").read_text(encoding="utf-8-sig"))
        self.assertEqual(qa["status"], "passed")
        self.assertEqual(set(qa["production"]["pipeline"]["seconds"]),
                         {"preflight", "script", "voice", "images", "render", "seo"})
        self.assertTrue((self.paths.projects_dir / "auto_demo" / ".build_tmp" / "vi" / "seo.json").is_file())

        # Smart Resume: delete 2 images & mark them incomplete -> only 2 should be regenerated (script skipped!)
        (self.paths.projects_dir / "auto_demo" / "scenes" / "scene_03.png").unlink()
        (self.paths.projects_dir / "auto_demo" / "scenes" / "scene_04.png").unlink()
        gen_calls.clear()

        with (
            patch.object(script_generator, "create_project", side_effect=fake_create) as mock_script2,
            patch.object(image_engine, "select_provider", return_value=fake_adapter),
            patch.object(render_short, "ASSETS_AUDIO_DIR", empty_audio),
            patch.object(seo_generator, "generate_seo", side_effect=fake_seo),
        ):
            full_pipeline.run_full_auto("auto_demo", projects_root=self.paths.projects_dir)

        self.assertEqual(mock_script2.call_count, 0)
        self.assertEqual(len(gen_calls), 2)

    def test_full_auto_job_options_reach_cli(self):
        import main
        manager = self.app.state.job_manager
        params = dict(slug="demo", idea="Câu chuyện", style="tech_ai", image_provider="aihorde",
                      locked_scenes=[{"narration": "Giữ nguyên câu này"}], preserve_script=True,
                      director_mix=True, render_mode="integrated_ai", pause_before_render=True,
                      max_project_cost=0.0)
        cmd = manager._default_build_command({"kind": "full_auto", "params": params})
        with patch.object(sys, "argv", cmd[1:]), patch.dict("os.environ", manager._utf8_env(params)), \
                patch.object(full_pipeline, "run_full_auto") as run:
            main.main()
        for key in ("locked_scenes", "preserve_script", "director_mix", "render_mode",
                    "pause_before_render", "max_project_cost", "image_provider"):
            self.assertEqual(run.call_args.kwargs[key], params[key])

    def test_full_auto_api_endpoints_and_image_status(self) -> None:
        r_status = self.client.get("/api/settings/image-auto-status")
        self.assertEqual(r_status.status_code, 200)
        self.assertIn("preferred_provider", r_status.json())
        self.assertIn("ready", r_status.json())

        # Seed style
        self.paths.styles_dir.mkdir(parents=True, exist_ok=True)
        (self.paths.styles_dir / "tech_ai.json").write_text("{}", encoding="utf-8")

        with patch.object(self.app.state.job_manager, "enqueue", return_value={"id": "j_auto_1", "status": "QUEUED"}) as enq:
            r_gen = self.client.post(
                "/api/projects/generate",
                json={"idea": "Mẹo AI miễn phí", "style": "tech_ai", "auto_produce": True},
            )
        self.assertEqual(r_gen.status_code, 200)
        self.assertTrue(r_gen.json()["auto_produce"])
        self.assertEqual(r_gen.json()["job_id"], "j_auto_1")
        self.assertEqual(enq.call_args.kwargs["kind"], "full_auto")

        # Existing project full-auto endpoint
        pdir = self.paths.projects_dir / "partial_proj"
        pdir.mkdir(parents=True)
        (pdir / "project.json").write_text(json.dumps({"meta": {"title": "Partial"}, "scenes": []}), encoding="utf-8")
        with patch.object(self.app.state.job_manager, "enqueue", return_value={"id": "j_auto_2", "status": "QUEUED"}) as enq2:
            r_fa = self.client.post("/api/projects/partial_proj/actions/full-auto")
        self.assertEqual(r_fa.status_code, 200)
        self.assertEqual(r_fa.json()["job_id"], "j_auto_2")
        self.assertEqual(enq2.call_args.kwargs["kind"], "full_auto")

    def test_job_manager_utf8_vietnamese_and_monotonic_progress(self) -> None:
        import time
        from api.job_manager import JobManager

        child_code = (
            "print('[PROGRESS] 5% [STEP 1/4] Đang viết kịch bản & tạo mô tả tiếng Việt...', flush=True)\n"
            "for i in range(10):\n"
            "    print(f'Đang xử lý cảnh {i+1}: tế bào, tiếng Việt, kiểm tra...', flush=True)\n"
            "print('[PROGRESS] 20% [STEP 1/4] Đã tạo xong kịch bản & hồ sơ nhân vật.', flush=True)\n"
            "for i in range(10):\n"
            "    print(f'Log tiếng Việt thứ {i+1}: tiến độ không được tụt', flush=True)\n"
            "print('[PROGRESS] 66% [STEP 3/4] Đang dựng video MP4...', flush=True)\n"
            "print('[PROGRESS] 92% [STEP 4/4] Đang tạo tiêu đề YouTube...', flush=True)\n"
        )
        jm = JobManager(
            self.app.state.db,
            self.paths,
            command_builder=lambda _job: [sys.executable, "-c", child_code],
        )
        q = jm.subscribe()
        seen_pcts: list[int] = []
        try:
            job = jm.enqueue(kind="full_auto", project_slug="utf8_test", stage="full_auto", params={})
            deadline = time.time() + 15.0
            final = None
            while time.time() < deadline:
                try:
                    ev = q.get(timeout=0.2)
                    if ev.get("job_id") == job["id"]:
                        pct = int(ev.get("progress_pct", 0))
                        seen_pcts.append(pct)
                        if ev.get("status") in {"COMPLETED", "FAILED", "CANCELLED"}:
                            final = ev
                            break
                except Exception:
                    pass
            self.assertIsNotNone(final, "Job did not finish in time")
            self.assertEqual(final["status"], "COMPLETED", f"Job failed: {final}")
            self.assertEqual(final["progress_pct"], 100)
            self.assertIn(5, seen_pcts)
            self.assertIn(20, seen_pcts)
            self.assertIn(66, seen_pcts)
            self.assertIn(92, seen_pcts)
            idx_5 = seen_pcts.index(5)
            idx_20 = seen_pcts.index(20)
            idx_66 = seen_pcts.index(66)
            self.assertTrue(all(p == 20 for p in seen_pcts[idx_20:idx_66]), f"Progress jumped/regressed: {seen_pcts}")
            after_5 = seen_pcts[idx_5:]
            self.assertTrue(all(a <= b for a, b in zip(after_5, after_5[1:])), f"Progress regressed: {after_5}")
        finally:
            jm.unsubscribe(q)
            jm.shutdown()


if __name__ == "__main__":
    unittest.main()
