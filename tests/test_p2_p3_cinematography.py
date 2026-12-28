"""Unit tests for P2 (2.5D depth, 2-beat poses, real camera angles) and P3 (3-zone prompts, spotlight, auto foley)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))

from infographic_animator import render_macro_spotlight_clip  # noqa: E402
from render_short import find_binary, get_duration  # noqa: E402
from sfx_catalog import PROP_SFX_MAP, infer_auto_foley_sfx, resolve_sfx_cue  # noqa: E402
from stickman_animator import (  # noqa: E402
    FOREGROUND_LAYERS,
    _OPENING_POSE_MAP,
    _render_foreground_layer,
    _render_over_shoulder_fg,
    _resolve_foreground_layer,
    _squash_stretch,
    render_animated_stickman_clip,
)
from stickman_compositor import CAMERA_ANGLES, enforce_stickman_bg_prompt  # noqa: E402
from stickman_layout import placements  # noqa: E402


class TestP2P3Cinematography(unittest.TestCase):
    def test_p2_squash_stretch_and_opening_pose_map(self) -> None:
        self.assertEqual(_squash_stretch(-1), (1.0, 1.0))
        self.assertEqual(_squash_stretch(0), (1.06, 0.94))
        self.assertEqual(_squash_stretch(2), (0.96, 1.05))
        self.assertEqual(_squash_stretch(4), (1.02, 0.99))
        self.assertEqual(_squash_stretch(6), (1.0, 1.0))
        self.assertEqual(_OPENING_POSE_MAP.get("panicking"), "standing")
        self.assertEqual(_OPENING_POSE_MAP.get("pushing"), "leaning")

    def test_p2_layout_low_angle_and_over_shoulder(self) -> None:
        char = [{"position": "center", "facing": "right", "crowd": False}]
        base = list(placements(char, "medium_scene", None, 1080, 1920))
        ots = list(placements(char, "medium_scene", None, 1080, 1920, camera_angle="over_shoulder"))
        ots_left = list(
            placements([{"position": "center", "facing": "left", "crowd": False}], "medium_scene", None, 1080, 1920, camera_angle="over_shoulder")
        )
        low = list(placements(char, "medium_scene", None, 1080, 1920, camera_angle="low_angle"))

        self.assertEqual(base[0].x, round(1080 * 0.50))
        self.assertEqual(ots[0].x, round(1080 * 0.38))
        self.assertEqual(ots_left[0].x, round(1080 * 0.62))
        self.assertGreater(low[0].height, base[0].height)
        self.assertGreater(low[0].foot_y, base[0].foot_y)

    def test_p2_foreground_layer_resolution_and_rendering(self) -> None:
        self.assertEqual(_resolve_foreground_layer({}, "window_frame", "daylight"), "peeking_frame_fg")
        self.assertEqual(_resolve_foreground_layer({}, "wide", "night_blue"), "god_rays_dust_fg")
        self.assertEqual(_resolve_foreground_layer({"foreground_layer": "crime_tape_fg"}, "wide", "daylight"), "crime_tape_fg")
        self.assertEqual(_resolve_foreground_layer({}, "wide", "daylight"), "none")

        self.assertIsNone(_render_foreground_layer("none", 540, 960))
        for fg_type in FOREGROUND_LAYERS:
            if fg_type == "none":
                continue
            img = _render_foreground_layer(fg_type, 540, 960)
            self.assertIsNotNone(img, msg=fg_type)
            assert img is not None
            self.assertEqual(img.mode, "RGBA")
            self.assertGreater(img.width, 540)
            self.assertGreater(img.height, 960)

        ots_l = _render_over_shoulder_fg(540, 960, side="left")
        ots_r = _render_over_shoulder_fg(540, 960, side="right")
        self.assertEqual(ots_l.mode, "RGBA")
        self.assertEqual(ots_r.mode, "RGBA")

    def test_p2_render_dutch_tilt_and_over_shoulder_clip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            bg = d / "bg.png"
            im = Image.new("RGB", (1080, 1920), (24, 52, 92))
            dr = ImageDraw.Draw(im)
            dr.rectangle((0, 1450, 1080, 1920), fill=(15, 23, 42))
            dr.rectangle((660, 520, 920, 1180), fill=(249, 115, 22))
            im.save(bg)

            proj = {
                "stickman_cast": [
                    {"id": "c1", "outfit_type": "hoodie", "outfit_color": "#F97316", "headgear": "glasses"}
                ],
                "scenes": [{"id": "scene_01"}, {"id": "scene_02"}],
            }
            ff = find_binary("ffmpeg")
            fp = find_binary("ffprobe")
            for idx, angle in enumerate(("dutch_tilt", "over_shoulder")):
                out_mp4 = d / f"out_{angle}.mp4"
                scene = {
                    "id": f"scene_0{idx + 2}",
                    "phase": "tension",
                    "shot_type": "medium_scene",
                    "camera_angle": angle,
                    "scene_mood_light": "dramatic_dusk" if angle == "dutch_tilt" else "warm_indoor",
                    "stickman_overlay": [
                        {
                            "character_id": "c1",
                            "expression": "shocked",
                            "pose": "panicking",
                            "position": "center",
                            "facing": "right",
                        }
                    ],
                }
                render_animated_stickman_clip(ff, bg, scene, proj, out_mp4, frames=45, motion="pan_right", phase="tension")
                probe = json.loads(
                    subprocess.check_output(
                        [fp, "-v", "error", "-select_streams", "v:0",
                         "-show_entries", "stream=width,height,r_frame_rate",
                         "-of", "json", str(out_mp4)],
                        text=True,
                    )
                )["streams"][0]
                self.assertEqual(probe["width"], 1080)
                self.assertEqual(probe["height"], 1920)
                self.assertEqual(probe["r_frame_rate"], "30/1")
                self.assertAlmostEqual(get_duration(fp, out_mp4), 1.5, delta=0.15)

    def test_p3_three_zone_prompt_enrichment(self) -> None:
        self.assertIn("dutch_tilt", CAMERA_ANGLES)
        p_left = enforce_stickman_bg_prompt(
            {
                "shot_type": "medium_scene",
                "camera_angle": "dutch_tilt",
                "image_prompt": "modern cozy office room",
                "stickman_overlay": [{"character_id": "c1", "position": "left"}],
            }
        )
        self.assertIn("3-zone vertical composition", p_left)
        self.assertIn("story focal prop on the right", p_left)
        self.assertIn("dutch-angle", p_left)
        self.assertIn("ground plane", p_left.lower())
        self.assertIn("zero people", p_left.lower())

        p_right = enforce_stickman_bg_prompt(
            {
                "shot_type": "wide_world",
                "image_prompt": "clean hallway",
                "stickman_overlay": [{"character_id": "c1", "position": "right"}],
            }
        )
        self.assertIn("story focal prop on the left", p_right)

        p_macro = enforce_stickman_bg_prompt(
            {"shot_type": "macro_object_only", "image_prompt": "giant magnifying glass on paper"}
        )
        self.assertNotIn("3-zone vertical composition", p_macro)

    def test_p3_macro_spotlight_clip_render(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            bg = d / "macro_bg.png"
            out_mp4 = d / "macro.mp4"
            im = Image.new("RGB", (1080, 1920), (45, 78, 120))
            dr = ImageDraw.Draw(im)
            dr.ellipse((340, 660, 740, 1060), fill=(250, 204, 21))
            im.save(bg)

            ff = find_binary("ffmpeg")
            fp = find_binary("ffprobe")
            render_macro_spotlight_clip(
                ff, bg, out_mp4, frames=45, focal_xy_ratio=(0.5, 0.45),
                counter_badge={"label": "CHI PHÍ", "start_value": 0, "end_value": 500, "suffix": "K"},
            )
            probe = json.loads(
                subprocess.check_output(
                    [fp, "-v", "error", "-select_streams", "v:0",
                     "-show_entries", "stream=width,height,r_frame_rate",
                     "-of", "json", str(out_mp4)],
                    text=True,
                )
            )["streams"][0]
            self.assertEqual(probe["width"], 1080)
            self.assertEqual(probe["height"], 1920)
            self.assertEqual(probe["r_frame_rate"], "30/1")
            self.assertAlmostEqual(get_duration(fp, out_mp4), 1.5, delta=0.15)

    def test_p3_auto_foley_sfx_prop_and_counter_badge(self) -> None:
        for prop_name, cue_id in PROP_SFX_MAP.items():
            resolved = resolve_sfx_cue(cue_id)
            self.assertIsNotNone(resolved, msg=f"Missing CC0 SFX file for {prop_name} -> {cue_id}")

        self.assertEqual(infer_auto_foley_sfx({"stickman_overlay": [{"prop": "bulb"}]}), "ding_idea")
        self.assertEqual(infer_auto_foley_sfx({"stickman_overlay": [{"prop": "frying_pan"}]}), "sizzle_fry")
        self.assertEqual(
            infer_auto_foley_sfx({"stickman_overlay": [{"prop": "none"}], "counter_badge": {"end_value": 100}}),
            "pencil_tick",
        )
        self.assertIsNone(infer_auto_foley_sfx({"stickman_overlay": [{"prop": "none"}]}))
        self.assertIsNone(infer_auto_foley_sfx(None))


if __name__ == "__main__":
    unittest.main()
