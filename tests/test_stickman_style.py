"""Mock unit tests ($0) for stickman_2d_on_3d preset, hybrid prompts, and negative_prompt forwarding."""
from __future__ import annotations

import base64
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

import image_engine as images
from image_adapters.auto import AutoImageAdapter
from image_adapters.cloudflare import CloudflareAdapter
from image_adapters.gemini import GeminiAdapter
from render_short import find_binary
from script_generator import default_video_prompt, locked_prompt, normalize
from style_analyzer import validate_style
from style_presets import DEFAULT_STYLE_PRESETS, seed_default_styles


def _sample_png_bytes() -> bytes:
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "sample.png"
        subprocess.run(
            [
                find_binary("ffmpeg"),
                "-v",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=c=orange:s=360x640",
                "-frames:v",
                "1",
                str(out),
            ],
            check=True,
        )
        return out.read_bytes()


class TestStickman2DOn3D(unittest.TestCase):
    def test_seed_preset_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            sdir = Path(td)
            created = seed_default_styles(sdir)
            self.assertIn("stickman_2d_on_3d", created)
            target = sdir / "stickman_2d_on_3d.json"
            self.assertTrue(target.is_file())
            data = json.loads(target.read_text(encoding="utf-8-sig"))
            self.assertTrue(data["is_preset"])
            self.assertEqual(data["display_name_vi"], "Người Que Giải Mã (2D Cartoon)")
            validate_style(data)

            # Mutate file and confirm seed_default_styles never overwrites it
            data["display_name_vi"] = "Custom Edited"
            target.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            created_again = seed_default_styles(sdir)
            self.assertNotIn("stickman_2d_on_3d", created_again)
            reloaded = json.loads(target.read_text(encoding="utf-8-sig"))
            self.assertEqual(reloaded["display_name_vi"], "Custom Edited")

    def test_locked_prompt_and_normalize_hybrid_rules(self):
        style = DEFAULT_STYLE_PRESETS["stickman_2d_on_3d"]
        validate_style(style)

        raw = {
            "title": "Vì sao nước sôi ở 100 độ C?",
            "character_profiles": [
                {
                    "id": "host",
                    "name": "Anh Tư",
                    "role": "Chủ kênh",
                    "appearance": "oversized pure-white round head",
                    "hair": "blue-and-white striped cap",
                    "outfit": "flat teal bean-shaped vest",
                    "accessories": "red neckerchief",
                    "proportions": "thin black stick arms and legs",
                }
            ],
            "scenes": [
                {
                    "id": f"scene_{i:02d}",
                    "phase": "hook" if i == 1 else ("twist" if i == 7 else ("loop_ending" if i == 8 else "setup")),
                    "narration": "Tại sao nước lại sôi đúng ở một trăm độ C?",
                    "character_ids": ["host"],
                    "image_prompt": "low-angle hero shot beside a glowing 3D brass thermometer gauge in a sunny lab",
                    "motion": "zoom_in",
                    "transition": "fade",
                    "highlight_words": ["100 độ C"],
                }
                for i in range(1, 9)
            ],
        }
        project = normalize(raw, style, "stickman_2d_on_3d", "vi", duration=35, motion_mode="hybrid")
        sc1 = project["scenes"][0]
        p = sc1["image_prompt"]

        self.assertEqual(project.get("composite_mode"), "stickman_2d_over_3d_bg")
        self.assertTrue(len(project.get("stickman_cast") or []) >= 1)
        self.assertIn("stickman_overlay", sc1)

        self.assertIn("vertical 9:16", p.lower())
        self.assertIn("empty background only", p.lower())
        self.assertIn("no characters, no humans", p.lower())
        self.assertIn("no stick figures", p.lower())
        self.assertIn("avoid:", p.lower())
        self.assertNotIn("locked characters:", p.lower())
        self.assertNotIn("crisp 3d render", p.lower())
        self.assertLessEqual(len(p), 2048)

        # Video prompt pairs 2D cutout + smooth 3D camera
        vp = sc1["video_prompt"]
        self.assertIn("2d-on-3d", vp.lower())
        self.assertIn("2d paper-cutout", vp.lower())
        self.assertIn("3d camera", vp.lower())

        # Legacy preset retains original format cleanly
        legacy_prompt = locked_prompt(
            DEFAULT_STYLE_PRESETS["tech_ai"],
            project["character_profiles"],
            {
                "character_ids": ["host"],
                "image_prompt": "clean futuristic room",
            },
        )
        self.assertIn("crisp 3D render", legacy_prompt)
        legacy_vp = default_video_prompt(sc1, project["character_profiles"])
        self.assertIn("cinematic 3D animation", legacy_vp)

    def test_adapters_and_image_engine_forward_negative_prompt(self):
        neg = "3d character, 3d stickman, plain white background"
        fake_b64 = base64.b64encode(b"img").decode()

        with patch("image_adapters.cloudflare.env", return_value="test"), patch(
            "image_adapters.cloudflare.post_json",
            return_value={"result": {"image": fake_b64}},
        ) as mock_post:
            # FLUX without negative_prompt keeps exact legacy payload
            CloudflareAdapter().generate("hello world", 7)
            self.assertEqual(mock_post.call_args.args[1], {"prompt": "hello world", "steps": 4})

            # FLUX with negative_prompt appends Avoid: when absent
            CloudflareAdapter().generate("hello world", 7, negative_prompt=neg)
            self.assertIn("Avoid: 3d character", mock_post.call_args.args[1]["prompt"])

            # FLUX does not duplicate Avoid: if already present
            CloudflareAdapter().generate("hello Avoid: blur.", 7, negative_prompt=neg)
            self.assertEqual(mock_post.call_args.args[1]["prompt"], "hello Avoid: blur.")

            # SDXL receives explicit negative_prompt field
            sdxl = CloudflareAdapter()
            sdxl.model = "@cf/stabilityai/stable-diffusion-xl-base-1.0"
            sdxl.generate("hello world", 7, negative_prompt=neg)
            self.assertEqual(mock_post.call_args.args[1]["negative_prompt"], neg)
            self.assertEqual(mock_post.call_args.args[1]["seed"], 7)

        # Gemini appends Strictly avoid: when absent
        gem_resp = {
            "candidates": [
                {"content": {"parts": [{"inlineData": {"mimeType": "image/png", "data": fake_b64}}]}}
            ]
        }
        with patch("image_adapters.gemini.env", return_value="test"), patch(
            "image_adapters.gemini.post_json",
            return_value=gem_resp,
        ) as mock_gem:
            GeminiAdapter().generate("hello world", 7, negative_prompt=neg)
            sent_text = mock_gem.call_args.args[1]["contents"][0]["parts"][0]["text"]
            self.assertIn("Strictly avoid: 3d character", sent_text)

        # Auto adapter forwards negative_prompt
        fake_cf = CloudflareAdapter()
        with patch.object(fake_cf, "generate", return_value=b"ok") as mock_gen:
            auto = AutoImageAdapter(adapters=[fake_cf], configured_fn=lambda _: True)
            self.assertEqual(auto.generate("prompt", 9, negative_prompt=neg), b"ok")
            mock_gen.assert_called_once_with("prompt", 9, negative_prompt=neg)

        # image_engine forwards negative_prompt from image_prompt_context
        sample_png = _sample_png_bytes()
        with tempfile.TemporaryDirectory() as td:
            pdir = Path(td)
            proj_file = pdir / "project.json"
            style = DEFAULT_STYLE_PRESETS["stickman_2d_on_3d"]
            scene_desc = "wide establishing 3D diorama of a sunny lab"
            prompt_text = locked_prompt(style, {}, {"character_ids": [], "image_prompt": scene_desc})
            from phase2_common import digest

            proj_file.write_text(
                json.dumps(
                    {
                        "style_ref": "stickman_2d_on_3d",
                        "scenes": [
                            {
                                "id": "scene_01",
                                "character_ids": [],
                                "image_prompt": prompt_text,
                                "image_prompt_context": {
                                    "description": scene_desc,
                                    "visual_style": style["visual_style"],
                                    "original_prompt_hash": digest(prompt_text),
                                },
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            with patch.object(CloudflareAdapter, "generate", return_value=sample_png) as mock_cf_gen:
                images.process_project(proj_file, "cloudflare")
                mock_cf_gen.assert_called_once()
                forwarded_neg = mock_cf_gen.call_args.kwargs.get("negative_prompt") or ""
                self.assertIn(style["visual_style"]["negative_prompt"], forwarded_neg)
                self.assertIn("strictly NO people", forwarded_neg)
                self.assertIn("NO gibberish words", forwarded_neg)


if __name__ == "__main__":
    unittest.main()
