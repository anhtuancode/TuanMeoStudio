"""Mock unit & FFmpeg integration tests ($0) for the 2-layer stickman_2d_over_3d_bg compositor."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

import image_engine as images
from image_adapters.cloudflare import CloudflareAdapter
from phase2_common import digest
from render_short import build_scene_clip, find_binary
from script_generator import locked_prompt, normalize
from stickman_compositor import (
    EXPRESSIONS,
    HEADGEARS,
    OUTFIT_TYPES,
    POSES,
    SUBTITLE_SAFE_MAX_Y_RATIO,
    composite_scene,
    enforce_stickman_bg_prompt,
    render_stickman_rgba,
    resolve_scene_characters,
)
from style_presets import DEFAULT_STYLE_PRESETS


class TestStickmanCompositor(unittest.TestCase):
    def test_all_expressions_headgears_outfits_and_poses(self):
        with tempfile.TemporaryDirectory() as td:
            bg = Path(td) / "bg.png"
            out = Path(td) / "out.png"
            fg = Path(td) / "fg.png"
            Image.new("RGB", (1024, 1024), (30, 64, 175)).save(bg)

            for expr in EXPRESSIONS:
                sp = render_stickman_rgba(
                    {"outfit_type": "hoodie", "outfit_color": "#0EA5E9", "headgear": "none", "expression": expr, "pose": "standing"},
                    target_height=280,
                    supersample=2,
                )
                self.assertEqual(sp.mode, "RGBA")
                self.assertGreater(sp.getbbox()[3], sp.getbbox()[1])

            for hg in HEADGEARS:
                sp = render_stickman_rgba(
                    {"outfit_type": "uniform", "outfit_color": "#2563EB", "headgear": hg, "expression": "smug", "pose": "pointing_side"},
                    target_height=280,
                    supersample=2,
                )
                self.assertIsNotNone(sp.getbbox())

            for outfit in OUTFIT_TYPES:
                sp = render_stickman_rgba(
                    {"outfit_type": outfit, "outfit_color": "#F59E0B", "headgear": "glasses", "expression": "happy", "pose": "standing"},
                    target_height=240,
                    supersample=2,
                )
                self.assertIsNotNone(sp.getbbox())

            for pose in POSES:
                sp = render_stickman_rgba(
                    {"outfit_type": "tshirt", "outfit_color": "#64748B", "headgear": "antenna", "expression": "shocked", "pose": pose, "facing": "left"},
                    target_height=240,
                    supersample=2,
                )
                self.assertIsNotNone(sp.getbbox())

            res = composite_scene(
                bg,
                out,
                [
                    {"outfit_type": "tshirt", "outfit_color": "#64748B", "headgear": "antenna", "expression": "shocked", "pose": "panicking", "position": "left", "facing": "right", "scale": 0.76},
                    {"outfit_type": "uniform", "outfit_color": "#2563EB", "headgear": "security_cap", "expression": "angry_purple", "pose": "pointing_side", "position": "right", "facing": "left", "scale": 0.78},
                ],
                fg_path=fg,
                width=1080,
                height=1920,
            )
            self.assertEqual(res["characters_rendered"], 2)
            with Image.open(out) as im_out, Image.open(fg) as im_fg:
                self.assertEqual(im_out.size, (1080, 1920))
                self.assertEqual(im_fg.mode, "RGBA")
                self.assertIsNotNone(im_fg.getbbox())

    def test_script_generator_emits_cast_overlay_and_empty_bg_prompt(self):
        style = DEFAULT_STYLE_PRESETS["stickman_2d_on_3d"]
        raw = {
            "title": "Sự thật về ô tích Tôi không phải Robot",
            "character_profiles": [
                {"id": "teo", "name": "Tèo", "appearance": "round white head", "hair": "none", "outfit": "blue hoodie", "proportions": "stickman"},
                {"id": "bot", "name": "Bot", "appearance": "round white head", "hair": "antenna", "outfit": "grey shirt", "proportions": "stickman"},
            ],
            "stickman_cast": [
                {"id": "teo", "outfit_type": "hoodie", "outfit_color": "#0EA5E9", "headgear": "none"},
                {"id": "bot", "outfit_type": "tshirt", "outfit_color": "#64748B", "headgear": "antenna"},
            ],
            "scenes": [
                {
                    "id": f"scene_{i:02d}",
                    "phase": "hook" if i == 1 else ("twist" if i == 7 else ("loop_ending" if i == 8 else "setup")),
                    "narration": "Bạn tưởng bấm ô tích này là xong?",
                    "character_ids": ["teo"] if i != 5 else [],
                    "image_prompt": "bright futuristic stylized 3D digital room with floating traffic light panels",
                    "motion": "zoom_in",
                    "transition": "fade",
                    "highlight_words": ["ô tích"],
                    "stickman_overlay": [] if i == 5 else [{"character_id": "teo", "expression": "smug", "pose": "leaning", "position": "center", "facing": "right", "scale": 0.86}],
                }
                for i in range(1, 9)
            ],
        }
        proj = normalize(raw, style, "stickman_2d_on_3d", "vi", duration=35, motion_mode="hybrid")
        self.assertEqual(proj["composite_mode"], "stickman_2d_over_3d_bg")
        # Channel brand mascot is always locked as the first character & cast entry (2 side chars + mascot = 3).
        self.assertEqual(len(proj["stickman_cast"]), 3)
        self.assertEqual(proj["stickman_cast"][0]["id"], "nguoi_que_giai_ma")
        self.assertEqual(proj["stickman_cast"][0]["outfit_type"], "hoodie")
        self.assertEqual(proj["stickman_cast"][0]["outfit_color"], "#F97316")
        self.assertEqual(proj["stickman_cast"][0]["headgear"], "glasses")
        self.assertEqual(next(iter(proj["character_profiles"])), "nguoi_que_giai_ma")
        self.assertEqual(proj["scenes"][0]["stickman_overlay"][0]["character_id"], "nguoi_que_giai_ma")
        self.assertEqual(proj["scenes"][4]["stickman_overlay"], [])
        self.assertIn("no characters, no humans", proj["scenes"][0]["image_prompt"].lower())

    def test_image_engine_two_layer_and_instant_recomposite(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = Path(td)
            bg_bytes_path = pdir / "fake_bg.png"
            Image.new("RGB", (512, 512), (24, 119, 242)).save(bg_bytes_path)
            bg_bytes = bg_bytes_path.read_bytes()

            style = DEFAULT_STYLE_PRESETS["stickman_2d_on_3d"]
            desc = "bright 3D digital vault with glowing traffic light cubes"
            prompt_text = locked_prompt(style, {}, {"character_ids": [], "image_prompt": desc})
            proj_data = {
                "style_ref": "stickman_2d_on_3d",
                "composite_mode": "stickman_2d_over_3d_bg",
                "stickman_cast": [
                    {"id": "teo", "outfit_type": "hoodie", "outfit_color": "#0EA5E9", "headgear": "none"},
                ],
                "scenes": [
                    {
                        "id": "scene_01",
                        "character_ids": ["teo"],
                        "image_prompt": prompt_text,
                        "image_prompt_context": {
                            "description": desc,
                            "visual_style": style["visual_style"],
                            "original_prompt_hash": digest(prompt_text),
                        },
                        "stickman_overlay": [
                            {"character_id": "teo", "expression": "smug", "pose": "leaning", "position": "center", "facing": "right", "scale": 0.85}
                        ],
                    }
                ],
            }
            proj_file = pdir / "project.json"
            proj_file.write_text(json.dumps(proj_data, ensure_ascii=False), encoding="utf-8")

            with patch.object(CloudflareAdapter, "generate", return_value=bg_bytes) as mock_gen:
                images.process_project(proj_file, "cloudflare")
                self.assertEqual(mock_gen.call_count, 1)
                sent_prompt = mock_gen.call_args.args[0]
                self.assertIn("no characters, no humans", sent_prompt.lower())

                self.assertTrue((pdir / "scenes" / "scene_01_bg.png").is_file())
                self.assertTrue((pdir / "scenes" / "scene_01_fg.png").is_file())
                self.assertTrue((pdir / "scenes" / "scene_01.png").is_file())

                # Change expression and re-composite at $0 => adapter MUST NOT be called again
                proj_data["scenes"][0]["stickman_overlay"][0]["expression"] = "angry_purple"
                proj_file.write_text(json.dumps(proj_data, ensure_ascii=False), encoding="utf-8")
                images.process_project(proj_file, "cloudflare")
                self.assertEqual(mock_gen.call_count, 1)

                # Explicit instant recomposite helper also works without adapter
                images.recomposite_stickman_scene(proj_file, "scene_01")
                self.assertEqual(mock_gen.call_count, 1)

    def test_layered_render_short_outputs_1080x1920_30fps(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            bg = d / "scene_01_bg.png"
            fg = d / "scene_01_fg.png"
            out_img = d / "scene_01.png"
            out_mp4 = d / "clip_01.mp4"
            Image.new("RGB", (1024, 1024), (15, 23, 42)).save(bg)
            composite_scene(
                bg,
                out_img,
                [{"outfit_type": "hoodie", "outfit_color": "#0EA5E9", "headgear": "none", "expression": "smug", "pose": "leaning", "position": "center", "facing": "right", "scale": 0.85}],
                fg_path=fg,
            )
            ff = find_binary("ffmpeg")
            fp = find_binary("ffprobe")
            build_scene_clip(ff, out_img, out_mp4, duration=0.8, motion="zoom_in", phase="tension")
            res = subprocess.run(
                [fp, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate", "-of", "json", str(out_mp4)],
                capture_output=True,
                text=True,
                check=True,
            )
            stream = json.loads(res.stdout)["streams"][0]
            self.assertEqual(stream["width"], 1080)
            self.assertEqual(stream["height"], 1920)
            self.assertEqual(stream["r_frame_rate"], "30/1")

    def test_stickman_schema_fallback_and_error_translation(self):
        from error_translator import translate_error
        from phase2_common import HttpJsonError, gemini_json
        from script_generator import STICKMAN_SCHEMA

        # Schema must not carry minItems/maxItems on nested scenes array
        scenes_spec = STICKMAN_SCHEMA["properties"]["scenes"]
        self.assertNotIn("minItems", scenes_spec)
        self.assertNotIn("maxItems", scenes_spec)

        # Error translator must distinguish HTTP 400 schema error from invalid API key
        err_info = translate_error(
            "Process exited with code 1",
            "HTTP Error 400: Bad Request (https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent) — too many states for serving",
        )
        self.assertEqual(err_info["error_code"], "GEMINI_BAD_REQUEST")
        self.assertNotIn("Thiếu khóa Gemini", err_info["user_message_vi"])

        # gemini_json recovers from too-many-states 400 via stripped schema -> plain JSON mode
        too_many = HttpJsonError(400, "Bad Request", body="The specified schema produces a constraint that has too many states for serving")
        ok_resp = {"candidates": [{"content": {"parts": [{"text": '{"title": "ok"}'}]}}]}
        with patch("phase2_common.env", return_value="fake-key"), patch(
            "phase2_common.post_json",
            side_effect=[too_many, too_many, ok_resp],
        ) as mock_post:
            res = gemini_json([{"text": "hi"}], {"type": "object", "properties": {"scenes": {"type": "array", "minItems": 8, "maxItems": 12}}})
            self.assertEqual(res, {"title": "ok"})
            self.assertEqual(mock_post.call_count, 3)
            self.assertNotIn("minItems", mock_post.call_args_list[1].args[1]["generationConfig"]["responseJsonSchema"])
            self.assertNotIn("responseJsonSchema", mock_post.call_args_list[2].args[1]["generationConfig"])

    def test_macro_object_only_blocks_characters_in_normalize_and_engine(self):
        style = DEFAULT_STYLE_PRESETS["stickman_2d_on_3d"]
        raw = {
            "title": "Điện thoại không nghe lén bạn",
            "location_bible": [
                {
                    "id": "loc_room",
                    "name": "Phòng khách sáng",
                    "environment": "Warm sunlit stylized 3D living room with cream wall and wooden coffee table",
                    "lighting": "warm cozy indoor daylight",
                    "palette_notes": "cream, warm oak, orange",
                }
            ],
            "character_profiles": [
                {"id": "c1", "name": "Cậu Út", "appearance": "round white head", "hair": "none", "outfit": "orange hoodie", "proportions": "stickman"},
            ],
            "stickman_cast": [
                {"id": "c1", "outfit_type": "hoodie", "outfit_color": "#F97316", "headgear": "glasses"},
            ],
            "scenes": [
                {
                    "id": f"scene_{i:02d}",
                    "phase": "hook" if i == 1 else ("twist" if i == 7 else ("loop_ending" if i == 8 else "setup")),
                    "narration": "Bạn tưởng điện thoại đang lén nghe bạn?",
                    "character_ids": ["c1"],
                    "location_id": "loc_room",
                    "shot_type": "macro_object_only" if i == 5 else "medium_scene",
                    "scene_mood_light": "cool_tech_clean" if i == 5 else "warm_indoor",
                    "ground_level_ratio": 0.78,  # should be clamped <= 0.70 in normalize
                    "image_prompt": (
                        "macro close-up of a sleek 3D smartphone glowing cyan with data puzzle icons"
                        if i == 5
                        else "macro close-up cyberpunk neon magenta glow top-down giant smartphone"
                    ),
                    "motion": "zoom_in",
                    "transition": "fade",
                    "highlight_words": ["điện thoại"],
                    # LLM mistakenly puts a character on scene_05 macro_object_only!
                    "stickman_overlay": [
                        {"character_id": "c1", "expression": "shocked", "pose": "panicking", "position": "center", "facing": "front"}
                    ],
                }
                for i in range(1, 9)
            ],
        }
        proj = normalize(raw, style, "stickman_2d_on_3d", "vi", duration=35, motion_mode="hybrid")
        self.assertEqual(len(proj["location_bible"]), 1)

        # Scene 5 macro_object_only MUST have empty overlay
        macro_sc = proj["scenes"][4]
        self.assertEqual(macro_sc["shot_type"], "macro_object_only")
        self.assertEqual(macro_sc["stickman_overlay"], [])
        self.assertEqual(resolve_scene_characters(proj, macro_sc), [])
        self.assertIn("macro close-up", macro_sc["image_prompt"].lower())

        # Scene 1 character scene MUST strip forbidden macro/neon/top-down & add eye-level + ground plane
        char_sc = proj["scenes"][0]
        self.assertLessEqual(char_sc["ground_level_ratio"], 0.81)
        pos_part = char_sc["image_prompt"].partition("Avoid:")[0].lower()
        self.assertNotIn("macro close-up", pos_part)
        self.assertNotIn("cyberpunk neon", pos_part)
        self.assertNotIn("magenta glow", pos_part)
        self.assertNotIn("top-down", pos_part)
        self.assertIn("eye-level", pos_part)
        self.assertIn("ground plane", pos_part)
        self.assertIn("zero people", pos_part)

        # Engine skips pasting stickman on macro_object_only even if overlay is tampered back
        with tempfile.TemporaryDirectory() as td:
            pdir = Path(td)
            bg_file = pdir / "fake_macro.png"
            Image.new("RGB", (512, 512), (10, 120, 180)).save(bg_file)
            tampered_macro = {
                **macro_sc,
                "stickman_overlay": [
                    {"character_id": "c1", "expression": "shocked", "pose": "standing", "position": "center", "facing": "front"}
                ],
            }
            proj_file = pdir / "project.json"
            proj_file.write_text(
                json.dumps(
                    {
                        "style_ref": "stickman_2d_on_3d",
                        "composite_mode": "stickman_2d_over_3d_bg",
                        "stickman_cast": proj["stickman_cast"],
                        "scenes": [tampered_macro],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            with patch.object(CloudflareAdapter, "generate", return_value=bg_file.read_bytes()):
                images.process_project(proj_file, "cloudflare")
            self.assertTrue((pdir / "scenes" / "scene_05_bg.png").is_file())
            self.assertTrue((pdir / "scenes" / "scene_05.png").is_file())
            self.assertFalse((pdir / "scenes" / "scene_05_fg.png").exists())

    def test_enforce_stickman_bg_prompt_filters_neon_and_macro_for_characters(self):
        sc = {
            "shot_type": "wide_world",
            "location_id": "loc_park",
            "scene_mood_light": "daylight",
            "image_prompt": "extreme macro close-up of a giant smartphone with cyberpunk neon magenta glow, top-down angle",
            "stickman_overlay": [{"character_id": "c1", "position": "center"}],
        }
        loc_bible = [{"id": "loc_park", "environment": "sunny Pixar-lite 3D park lawn with wooden bench"}]
        out = enforce_stickman_bg_prompt(sc, location_bible=loc_bible)
        low = out.lower()
        self.assertNotIn("macro close-up", low)
        self.assertNotIn("cyberpunk neon", low)
        self.assertNotIn("magenta glow", low)
        self.assertNotIn("top-down", low)
        self.assertNotIn("giant smartphone", low)
        self.assertIn("eye-level", low)
        self.assertIn("ground plane", low)
        self.assertIn("zero people", low)
        self.assertIn("vertical 9:16", low)
        self.assertIn("sunny pixar-lite 3d park lawn", low)

    def test_shot_type_scale_bands_sitting_pose_mood_tint_and_subtitle_safe_foot(self):
        with tempfile.TemporaryDirectory() as td:
            bg = Path(td) / "grass_bg.png"
            out = Path(td) / "out.png"
            fg = Path(td) / "fg.png"
            Image.new("RGB", (1080, 1920), (80, 150, 75)).save(bg)

            spec = [
                {
                    "outfit_type": "hoodie",
                    "outfit_color": "#F97316",
                    "headgear": "glasses",
                    "expression": "happy",
                    "pose": "sitting",
                    "position": "center",
                    "facing": "right",
                    "scale": 0.85,
                }
            ]
            r_wide = composite_scene(
                bg, out, spec, fg_path=fg, shot_type="wide_world", ground_level_ratio=0.78, scene_mood_light="daylight"
            )
            r_med = composite_scene(
                bg, out, spec, fg_path=fg, shot_type="medium_scene", ground_level_ratio=0.78, scene_mood_light="warm_indoor"
            )
            r_close = composite_scene(
                bg, out, spec, fg_path=fg, shot_type="close_reaction", ground_level_ratio=0.78, scene_mood_light="dramatic_dusk"
            )

            h_wide = r_wide["placements"][0]["height_ratio"]
            h_med = r_med["placements"][0]["height_ratio"]
            h_close = r_close["placements"][0]["height_ratio"]
            self.assertTrue(0.26 <= h_wide <= 0.32, f"wide ratio {h_wide}")
            self.assertTrue(0.35 <= h_med <= 0.42, f"medium ratio {h_med}")
            self.assertTrue(0.78 <= h_close <= 0.82, f"close ratio {h_close}")
            self.assertLess(h_wide, h_med)
            self.assertLess(h_med, h_close)

            # Subtitle safety: ASS MarginV=360 -> subtitle bottom-up zone starts at 1560px
            for r in (r_wide, r_med, r_close):
                foot_y = r["placements"][0]["foot_y"]
                self.assertLessEqual(foot_y, int(round(1920 * SUBTITLE_SAFE_MAX_Y_RATIO)))
                self.assertLess(foot_y, 1560)

            # Sitting pose + mood tint keeps pure-white head clean
            sp_warm = render_stickman_rgba(spec[0], target_height=360, supersample=2, mood_light="dramatic_dusk")
            self.assertEqual(sp_warm.mode, "RGBA")
            self.assertIsNotNone(sp_warm.getbbox())
            # Center of the head region should remain pure white (255, 255, 255, 255)
            head_px = sp_warm.getpixel((int(sp_warm.width * 0.44), int(sp_warm.height * 0.36)))
            self.assertEqual(head_px[:3], (255, 255, 255))


if __name__ == "__main__":
    unittest.main()
