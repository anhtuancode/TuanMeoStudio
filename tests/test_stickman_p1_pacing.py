"""Unit tests for P1 Shorts pacing upgrades (Hook Frame-0, Virtual Sub-Shots, Word-Synced Snap-Zoom)."""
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

from render_short import find_binary, get_duration  # noqa: E402
from stickman_animator import (  # noqa: E402
    _find_snap_frames,
    _is_hook_scene,
    _plan_virtual_subshots,
    _snap_zoom_impulse,
    render_animated_stickman_clip,
)


class TestStickmanP1Pacing(unittest.TestCase):
    def test_director_matches_complete_phrase_and_respects_speech_cuts(self):
        from director_skill_router import direct_scene
        from stickman_animator import _find_reaction_frame
        from render_short import resolve_scene_transition

        words = [{"text": "Bất", "startSec": .1, "endSec": .3},
                 {"text": "biến,", "startSec": .3, "endSec": .6},
                 {"text": "bất", "startSec": 1.6, "endSec": 1.9},
                 {"text": "ngờ!", "startSec": 1.9, "endSec": 2.1},
                 {"text": "rồi", "startSec": 3.9, "endSec": 4.1}]
        self.assertEqual(_find_reaction_frame(180, 30, ["bất ngờ"], words, scene_relative=True), 48)
        self.assertEqual(_find_snap_frames(180, 30, ["bất ngờ"], words, scene_relative=True), [48])
        direction = direct_scene({"beat": "twist", "highlight_words": ["bất ngờ"]}, words, 180, 30)
        self.assertEqual(direction["marks"], [48])
        self.assertEqual(direction["cuts"], [48, 117])
        shots = _plan_virtual_subshots(180, 30, "medium_scene", 48, 0, 0, cuts=direction["cuts"])
        self.assertEqual([s["start"] for s in shots], [0, 117])
        self.assertEqual(len(_plan_virtual_subshots(180, 30, "medium_scene", -1, 0, 0, cuts=[])), 1)
        self.assertEqual(resolve_scene_transition({"active_speaker_id": "a"}, {"active_speaker_id": "b"}, "fade"), "cut")
        self.assertEqual(resolve_scene_transition({"active_speaker_id": "a"}, {"active_speaker_id": "b", "transition": "fade"}), "fade")

    def test_is_hook_scene_detection(self) -> None:
        proj = {"scenes": [{"id": "opening_beat"}, {"id": "scene_02"}, {"id": "scene_03"}]}
        self.assertTrue(_is_hook_scene({"id": "scene_01"}, proj, "tension"))
        self.assertTrue(_is_hook_scene({"id": "scene_03"}, proj, "hook"))
        self.assertTrue(_is_hook_scene({"id": "scene_03", "phase": "hook_horror"}, proj, "tension"))
        self.assertTrue(_is_hook_scene({"id": "opening_beat"}, proj, "tension"))
        self.assertFalse(_is_hook_scene({"id": "scene_03"}, proj, "tension"))
        self.assertFalse(_is_hook_scene({}, {"scenes": []}, "tension"))

    def test_virtual_subshots_planning(self) -> None:
        # Short scene (< 3.6s): single base segment
        short_segs = _plan_virtual_subshots(90, 30, "medium_scene", 35, 100.0, 400.0)
        self.assertEqual(len(short_segs), 1)
        self.assertEqual((short_segs[0]["start"], short_segs[0]["end"], short_segs[0]["mode"]), (0, 90, "base"))
        self.assertFalse(short_segs[0]["bokeh"])

        # Medium length (4.2s): base -> closeup (bokeh)
        med_segs = _plan_virtual_subshots(126, 30, "medium_scene", 55, 120.0, 300.0)
        self.assertEqual(len(med_segs), 2)
        self.assertEqual(med_segs[0]["start"], 0)
        self.assertEqual(med_segs[0]["end"], med_segs[1]["start"])
        self.assertEqual(med_segs[1]["end"], 126)
        self.assertEqual(med_segs[1]["mode"], "closeup")
        self.assertTrue(med_segs[1]["bokeh"])
        self.assertAlmostEqual(med_segs[1]["zoom_mult"], 1.30, places=2)

        # Long scene (6.5s): base -> closeup -> base
        long_segs = _plan_virtual_subshots(195, 30, "wide_world", 80, -80.0, 350.0)
        self.assertEqual([s["mode"] for s in long_segs], ["base", "closeup", "base"])
        self.assertEqual(long_segs[0]["start"], 0)
        self.assertEqual(long_segs[0]["end"], long_segs[1]["start"])
        self.assertEqual(long_segs[1]["end"], long_segs[2]["start"])
        self.assertEqual(long_segs[2]["end"], 195)

        # Excluded shot types and disable flag
        for st in ("close_reaction", "macro_object_only"):
            segs = _plan_virtual_subshots(180, 30, st, 60, 0.0, 0.0)
            self.assertEqual(len(segs), 1)
        disabled = _plan_virtual_subshots(180, 30, "medium_scene", 60, 0.0, 0.0, allow=False)
        self.assertEqual(len(disabled), 1)

    def test_snap_zoom_matching_and_impulse(self) -> None:
        words = [
            {"text": "Bất", "startSec": 0.4, "endSec": 0.6},
            {"text": "ngờ", "startSec": 0.6, "endSec": 0.9},
            {"text": "chưa", "startSec": 0.9, "endSec": 1.2},
            {"text": "trắng", "startSec": 2.4, "endSec": 2.7},
            {"text": "tay", "startSec": 2.7, "endSec": 3.0},
        ]
        # Adjacent words 'bất ngờ' should collapse to 1 snap; 'trắng' is >= 1.2s later -> 2 snaps total
        snaps = _find_snap_frames(120, 30, ["bất ngờ", "trắng tay"], words, scene_relative=True, reaction_frame=20)
        self.assertEqual(len(snaps), 2)
        self.assertGreaterEqual(snaps[1] - snaps[0], 36)

        # Fallback to reaction_frame when words don't match
        fb = _find_snap_frames(120, 30, ["không có"], words, scene_relative=True, reaction_frame=40)
        self.assertEqual(fb, [40])

        # Empty highlight_words -> no snaps
        self.assertEqual(_find_snap_frames(120, 30, [], words, scene_relative=True, reaction_frame=40), [])

        # Impulse envelope: peaks within first 5 frames (> 0.08), dim <= 0.15, decays back to 0
        peak_dz = max(_snap_zoom_impulse(snaps[0] + dt, snaps, fps=30)[0] for dt in range(5))
        peak_dim = max(_snap_zoom_impulse(snaps[0] + dt, snaps, fps=30)[1] for dt in range(17))
        self.assertGreater(peak_dz, 0.08)
        self.assertLessEqual(peak_dim, 0.15)
        self.assertEqual(_snap_zoom_impulse(snaps[0] - 1, snaps, fps=30), (0.0, 0.0))
        self.assertEqual(_snap_zoom_impulse(snaps[0] + 20, snaps, fps=30), (0.0, 0.0))

    def test_render_animated_stickman_clip_p1_hook_and_subshots(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            bg = d / "bg.png"
            out_mp4 = d / "scene_01.mp4"
            im = Image.new("RGB", (1080, 1920), (30, 58, 138))
            dr = ImageDraw.Draw(im)
            dr.rectangle((0, 1450, 1080, 1920), fill=(15, 23, 42))
            dr.ellipse((140, 260, 540, 660), fill=(250, 204, 21))
            im.save(bg)

            proj = {
                "stickman_cast": [
                    {"id": "c1", "outfit_type": "hoodie", "outfit_color": "#F97316", "headgear": "glasses"}
                ],
                "scenes": [{"id": "scene_01", "phase": "hook"}],
            }
            scene = {
                "id": "scene_01",
                "phase": "hook",
                "shot_type": "medium_scene",
                "scene_mood_light": "warm_indoor",
                "reaction_icon": "exclamation",
                "highlight_words": ["bí mật"],
                "stickman_overlay": [
                    {"character_id": "c1", "expression": "shocked", "pose": "pointing_side", "position": "left", "facing": "right"}
                ],
            }
            words = [
                {"text": "Đây", "startSec": 0.0, "endSec": 0.3},
                {"text": "là", "startSec": 0.3, "endSec": 0.5},
                {"text": "bí", "startSec": 1.6, "endSec": 1.9},
                {"text": "mật", "startSec": 1.9, "endSec": 2.3},
            ]
            ff = find_binary("ffmpeg")
            fp = find_binary("ffprobe")
            render_animated_stickman_clip(
                ff, bg, scene, proj, out_mp4, frames=120, motion="zoom_in", phase="hook",
                word_timestamps=words, speech_words=words,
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
            self.assertAlmostEqual(get_duration(fp, out_mp4), 4.0, delta=0.15)


if __name__ == "__main__":
    unittest.main()
