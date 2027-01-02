"""Unit & FFmpeg integration tests ($0 local) for the Director Craft Engine upgrade."""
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

from duration_matcher import match_video
from image_adapters.cloudflare import CloudflareAdapter
import image_engine as images
from render_short import find_binary, get_duration, render_single_scene_preview, resolve_audio_file
from seo_generator import normalize_seo
from sfx_catalog import ASSETS_AUDIO_DIR, list_sfx_cues, load_sfx_catalog, resolve_sfx_cue
from stickman_animator import render_animated_stickman_clip
from style_analyzer import validate_style
from style_presets import DEFAULT_STYLE_PRESETS
from whiteboard_renderer import render_whiteboard_clip, render_whiteboard_still


class TestDirectorCraftEngine(unittest.TestCase):
    def test_cc0_sfx_library_integrity_and_resolution(self) -> None:
        cat = load_sfx_catalog()
        self.assertGreaterEqual(len(cat), 20)
        for cue_id, info in cat.items():
            self.assertEqual(info.get("license"), "CC0-1.0", f"{cue_id} must be CC0-1.0")
            self.assertFalse(info.get("attribution_required"), f"{cue_id} must not require attribution")
            f = ASSETS_AUDIO_DIR / info["file"]
            self.assertTrue(f.is_file(), f"Missing SFX file {f}")
            self.assertGreater(f.stat().st_size, 500)

        cues = list_sfx_cues()
        self.assertEqual(cues[0]["id"], "none")
        self.assertIsNone(resolve_sfx_cue("none"))
        self.assertIsNotNone(resolve_sfx_cue("pop"))
        self.assertIsNotNone(resolve_sfx_cue("Alarm sound and glitch"))
        self.assertIsNotNone(resolve_sfx_cue("Data processing beep"))
        self.assertIsNotNone(resolve_audio_file(ROOT, "Whoosh and phone notification chime"))

    def test_new_three_craft_presets_exist_and_validate(self) -> None:
        # Other presets remain archived in DEFAULT_STYLE_PRESETS for backward-compat; only stickman is seeded on disk.
        for name in ("whiteboard_sketch", "historical_storybook", "paper_stop_motion"):
            self.assertIn(name, DEFAULT_STYLE_PRESETS)
            validate_style(DEFAULT_STYLE_PRESETS[name])
        p = ROOT / "styles" / "stickman_2d_on_3d.json"
        self.assertTrue(p.is_file(), f"Missing {p}")
        data = json.loads(p.read_text(encoding="utf-8-sig"))
        self.assertTrue(data.get("is_preset"))
        validate_style(data)

    def test_whiteboard_zero_api_still_and_30fps_clip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            out_png = d / "wb.png"
            out_mp4 = d / "wb.mp4"
            scene = {
                "id": "scene_02",
                "scene_style": "whiteboard_sketch",
                "narration": "Thứ nhất là GPS, thứ hai là Wi-Fi bạn bè, thứ ba là thói quen lướt.",
                "diagram_type": "flow_3step",
                "diagram_items": ["Định vị GPS", "Wi-Fi bạn bè", "Thói quen lướt"],
                "highlight_words": ["GPS", "Wi-Fi"],
            }
            render_whiteboard_still(scene, out_png)
            with Image.open(out_png) as im:
                self.assertEqual(im.size, (1080, 1920))

            ff = find_binary("ffmpeg")
            fp = find_binary("ffprobe")
            render_whiteboard_clip(ff, scene, out_mp4, frames=45, width=1080, height=1920, fps=30)
            probe = json.loads(
                subprocess.check_output(
                    [fp, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate,nb_frames", "-of", "json", str(out_mp4)],
                    text=True,
                )
            )["streams"][0]
            self.assertEqual(probe["width"], 1080)
            self.assertEqual(probe["height"], 1920)
            self.assertEqual(probe["r_frame_rate"], "30/1")

    def test_animated_stickman_25d_outputs_1080x1920_30fps(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            bg = d / "bg.png"
            out_mp4 = d / "anim.mp4"
            Image.new("RGB", (1080, 1920), (195, 215, 235)).save(bg)
            proj = {
                "style_ref": "stickman_2d_on_3d",
                "stickman_cast": [
                    {"id": "c1", "outfit_type": "hoodie", "outfit_color": "#F97316", "headgear": "glasses"}
                ],
            }
            scene = {
                "id": "scene_01",
                "shot_type": "medium_scene",
                "scene_mood_light": "warm_indoor",
                "reaction_icon": "exclamation",
                "highlight_words": ["bất ngờ"],
                "stickman_overlay": [
                    {"character_id": "c1", "expression": "shocked", "pose": "pointing_side", "position": "left", "facing": "right"}
                ],
            }
            words = [
                {"text": "Vừa", "startSec": 0.0, "endSec": 0.25},
                {"text": "nói", "startSec": 0.26, "endSec": 0.50},
                {"text": "bất", "startSec": 0.55, "endSec": 0.78},
                {"text": "ngờ", "startSec": 0.79, "endSec": 1.10},
            ]
            ff = find_binary("ffmpeg")
            fp = find_binary("ffprobe")
            render_animated_stickman_clip(ff, bg, scene, proj, out_mp4, frames=45, motion="zoom_in", phase="tension", word_timestamps=words)
            probe = json.loads(
                subprocess.check_output(
                    [fp, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate", "-of", "json", str(out_mp4)],
                    text=True,
                )
            )["streams"][0]
            self.assertEqual(probe["width"], 1080)
            self.assertEqual(probe["height"], 1920)
            self.assertEqual(probe["r_frame_rate"], "30/1")

    def test_duration_matcher_trim_window(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            src = d / "src.mp4"
            out = d / "out.mp4"
            ff = find_binary("ffmpeg")
            fp = find_binary("ffprobe")
            subprocess.run(
                [ff, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=720x1280:r=30:d=4", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(src)],
                check=True,
            )
            plan = match_video(ff, fp, src, out, frames=60, width=1080, height=1920, fps=30, trim_start=0.5, trim_end=2.5)
            self.assertEqual(plan.get("trim_start"), 0.5)
            self.assertEqual(plan.get("trim_end"), 2.5)
            self.assertAlmostEqual(get_duration(fp, out), 2.0, delta=0.15)

    def test_image_engine_per_scene_style_routing_and_single_scene_preview(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pdir = Path(td)
            (pdir / "scenes").mkdir()
            proj_data = {
                "engine": "media",
                "style_ref": "stickman_2d_on_3d",
                "composite_mode": "stickman_2d_over_3d_bg",
                "meta": {"title": "Test Multi-Style", "language": "vi", "voice": "vi-VN-NamMinhNeural", "voiceRate": "+12%"},
                "stickman_cast": [{"id": "c1", "outfit_type": "hoodie", "outfit_color": "#0EA5E9", "headgear": "none"}],
                "scenes": [
                    {
                        "id": "scene_01",
                        "phase": "tension",
                        "scene_style": "whiteboard_sketch",
                        "narration": "",
                        "durationSec": 1.2,
                        "sfx": "pop",
                        "pause_after_ms": 300,
                        "diagram_type": "callout",
                        "diagram_items": ["AI", "Nhanh", "Miễn phí"],
                        "motion": "static",
                        "transition": "fade",
                        "highlight_words": ["AI"],
                    }
                ],
            }
            proj_file = pdir / "project.json"
            proj_file.write_text(json.dumps(proj_data, ensure_ascii=False), encoding="utf-8")

            # Whiteboard scene must NOT call CloudflareAdapter
            with patch.object(CloudflareAdapter, "generate") as mock_cf:
                images.process_project(proj_file, "cloudflare")
                mock_cf.assert_not_called()
            self.assertTrue((pdir / "scenes" / "scene_01.png").is_file())

            preview = render_single_scene_preview(proj_file, "scene_01", lang="vi")
            self.assertTrue(preview.is_file())
            self.assertGreaterEqual(get_duration(find_binary("ffprobe"), preview), 1.3)  # 1.2s + 0.3s pause

    def test_hook_previews_isolate_voice_captions_and_output(self):
        from render_short import render_project

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / "project.json"
            data = {"scenes": [{"id": "s1", "narration": "Gốc", "voice_file": "old.mp3"},
                               {"id": "s2", "narration": "Tiếp"}],
                    "hook_candidates": [{"hook": "Một hai", "subtitle_text": "Một | hai"}]}
            path.write_text(json.dumps(data), encoding="utf-8")
            with patch("render_short.prepare_scene_voice", return_value=(root / "voice.mp3", [])) as voice, \
                 patch("render_short.get_duration", return_value=1.5), \
                 patch("render_short.validate_project", return_value=[[root / "s1.png"]]), \
                 patch("render_short.build_scene_clip"), patch("render_short.run_cmd"), \
                 patch("render_short.shutil.copy2"), patch("camera_motion.encode"), \
                 patch("phase2_common.safe_replace_file"):
                outputs = [render_project(path, lang="vi", preview_hook=hook) for hook in ("Một hai", "Ba bốn")]
            self.assertEqual(voice.call_count, 2)
            self.assertNotEqual(outputs[0].parent, outputs[1].parent)
            self.assertEqual(voice.call_args_list[0].args[0]["subtitle_text"], "Một | hai")
            self.assertNotIn("voice_file", voice.call_args_list[0].args[0])
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), data)

    def test_scene_preview_keeps_caption_position_and_phrase_breaks(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            scene = {"id": "s1", "narration": "Một hai ba bốn năm sáu", "subtitle_text": "Một hai ba | bốn năm sáu",
                     "subtitle_y_ratio": .65, "highlight_words": ["hai"], "shot_type": "medium_scene"}
            project = {"scenes": [scene], "director_skill": "mystery_case"}
            path = root / "project.json"
            path.write_text(json.dumps(project), encoding="utf-8")
            with patch("render_short.prepare_scene_voice", return_value=(root / "voice.mp3", [])), \
                 patch("render_short.get_duration", return_value=1.5), \
                 patch("render_short.validate_project", return_value=[[root / "s1.png"]]), \
                 patch("render_short.build_scene_clip"), patch("render_short.run_cmd"), \
                 patch("render_short.shutil.copy2"), patch("camera_motion.encode"), \
                 patch("phase2_common.safe_replace_file"):
                render_single_scene_preview(path, "s1")
            ass = (root / ".build_tmp" / "vi" / "preview_s1.ass").read_text(encoding="utf-8-sig")
            self.assertEqual(ass.count("Dialogue:"), 2)
            self.assertIn(r"\pos(540,1248)", ass)
            self.assertIn("HAI", ass)

    def test_seo_supports_five_titles_pinned_comment_and_checklist(self) -> None:
        raw = {
            "title_options": [f"Góc tiêu đề {i}" for i in range(1, 7)],
            "description": "Mô tả AI chuẩn SEO #Shorts",
            "tags": ["ai", "shorts"],
            "thumbnail_scene_id": "scene_01",
            "pinned_comment": "Bạn đã từng gặp trường hợp này chưa?",
        }
        seo = normalize_seo(raw, [{"id": "scene_01", "phase": "hook", "narration": "Test"}], "Fallback")
        self.assertEqual(len(seo["title_options"]), 5)
        self.assertEqual(seo["pinned_comment"], "Bạn đã từng gặp trường hợp này chưa?")
        self.assertEqual(len(seo["pre_publish_checklist"]), 4)


if __name__ == "__main__":
    unittest.main()
