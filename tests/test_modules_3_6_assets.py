"""Targeted unit tests for Modules 3 (32 expressions), 4 (60 actions), 5 (30 backgrounds), and 6 (18 props)."""
from __future__ import annotations

import hashlib
import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from actions_2d import ACTIONS_60, PROPS_18, action_pose_offsets, draw_readable_prop
from expressions_2d import EXPRESSIONS_32, EXPRESSION_FACE_TINTS
from locations_2d import LOCATIONS_30, render_location_bg
from stage_2d import TRACK_PROPS, rig_frame, validate_tracks
from stickman_compositor import PROP_REGISTRY, render_stickman_rgba, resolve_prop_strict


class TestModules3To6Assets(unittest.TestCase):
    def test_module3_expressions_contrast_tints_and_lipsync(self):
        self.assertEqual(len(EXPRESSIONS_32), 32)
        for key in ("angry_purple", "blushing_mad", "embarrassed", "frozen", "slumped"):
            self.assertIn(key, EXPRESSION_FACE_TINTS)

        def _head_crop(expr: str, talk_open: bool = False) -> np.ndarray:
            sp = render_stickman_rgba(
                {"character_archetype": "host_cam", "pose": "standing", "expression": expr},
                target_height=240, supersample=2, talk_open=talk_open,
            )
            a = np.asarray(sp, dtype=np.int16)
            return a[int(a.shape[0] * 0.16) : int(a.shape[0] * 0.54), :, :]

        # Distinct contrast pairs within same group
        for e1, e2 in (
            ("neutral", "focused"),
            ("focused", "bored"),
            ("startled", "shocked"),
            ("shocked", "jaw_drop"),
            ("jaw_drop", "frozen"),
            ("blushing_mad", "angry_purple"),
        ):
            diff = np.abs(_head_crop(e1) - _head_crop(e2)).mean()
            self.assertGreater(diff, 0.8, f"Expressions {e1} vs {e2} look too similar (diff={diff:.2f})")

        # Lip-sync works compatibly across all 32 expressions
        for expr in EXPRESSIONS_32:
            closed = _head_crop(expr, talk_open=False)
            opened = _head_crop(expr, talk_open=True)
            self.assertGreater(np.abs(closed - opened).sum(), 0, f"talk_open had no effect on {expr}")

    def test_module4_actions_lean_motion_cues_and_sleeved_rig(self):
        self.assertEqual(len(ACTIONS_60), 60)
        self.assertGreater(action_pose_offsets("walk", 0.5, 0.5)["lean_deg"], 0)
        self.assertGreaterEqual(action_pose_offsets("run", 0.5, 0.5)["lean_deg"], 15.0)
        self.assertGreaterEqual(action_pose_offsets("sprint", 0.5, 0.5)["lean_deg"], 18.0)
        self.assertEqual(action_pose_offsets("run", 0.5, 0.5)["motion_cue"], "speed_lines")
        self.assertEqual(action_pose_offsets("sprint", 0.5, 0.5)["motion_cue"], "speed_lines")
        self.assertEqual(action_pose_offsets("slump_collapse", 0.5, 0.5)["motion_cue"], "gloom_lines")

        base_sp = render_stickman_rgba(
            {"character_archetype": "host_cam", "_rig_body": True, "pose": "standing", "expression": "neutral"},
            target_height=200, supersample=2,
        )
        for act in ACTIONS_60:
            canvas = Image.new("RGBA", (240, 280), (18, 34, 52, 255))
            actor = {"id": "host", "character_archetype": "host_cam", "pose": "standing", "facing": "right",
                     "world_x": 0.0, "world_y": 100.0, "prop": "none"}
            rig_frame(canvas, base_sp, actor, {"action_tracks": [{"actor": "host", "action": act, "start": 0.0, "end": 1.0}]}, 0.5)
            # Confirm action renders non-uniform content cleanly
            self.assertGreater(np.asarray(canvas).std(), 5.0, f"Action {act} failed to render")

        # Jump shadow shrinks when airborne (u=0.5) vs grounded (u=0.05)
        def _jump_shadow_w(sec: float) -> int:
            canvas = Image.new("RGBA", (240, 280), (255, 255, 255, 255))
            actor = {"id": "host", "character_archetype": "host_cam", "pose": "standing", "facing": "right",
                     "world_x": 0.0, "world_y": 100.0, "prop": "none"}
            rig_frame(canvas, base_sp, actor, {"action_tracks": [{"actor": "host", "action": "jump", "start": 0.0, "end": 1.0}]}, sec)
            arr = np.asarray(canvas)[236:244, :, :]
            dark = (arr[:, :, 0] < 120) & (arr[:, :, 1] < 120) & (arr[:, :, 2] < 120)
            _, xs = np.where(dark)
            return int(xs.max() - xs.min()) if xs.size else 0

        self.assertLess(_jump_shadow_w(0.5), _jump_shadow_w(0.05))

    def test_module5_all_30_backgrounds_depth_ground_and_unique_hashes(self):
        self.assertEqual(len(LOCATIONS_30), 30)
        hashes = set()
        for loc in LOCATIONS_30:
            im = render_location_bg(loc.id, "wide", "cool_studio", width=270, height=480, blur_radius=2.0)
            self.assertEqual(im.size, (270, 480))
            hashes.add(hashlib.sha256(im.tobytes()).hexdigest())
            arr = np.asarray(im)
            # Top 10% must not be solid black letterbox
            self.assertGreater(float(arr[:48, :, :].mean()), 12.0, f"{loc.id} dark letterbox at top")
            # Contrast check: never solid bright orange/red wall behind orange hoodie
            mean_rgb = arr[80:300, :, :].mean(axis=(0, 1))
            self.assertFalse(mean_rgb[0] > 180 and mean_rgb[0] > mean_rgb[2] * 1.8, f"{loc.id} warm orange wall collision")
        self.assertEqual(len(hashes), 30, "All 30 backgrounds must have unique pixel silhouettes")

    def test_module6_all_18_props_render_distinctly_and_validate(self):
        self.assertEqual(len(PROPS_18), 18)
        self.assertEqual(tuple(TRACK_PROPS), PROPS_18)
        hashes = set()
        for pid in PROPS_18:
            self.assertIn(pid, PROP_REGISTRY)
            self.assertEqual(resolve_prop_strict(pid), pid)
            validate_tracks([{"actor": "host", "action": "grab", "prop": pid, "start": 0.0, "end": 1.0}])
            canvas = Image.new("RGB", (220, 220), (18, 34, 52))
            draw_readable_prop(ImageDraw.Draw(canvas), pid, 110.0, 110.0, 680.0, 1, "#0f172a", 4)
            hashes.add(hashlib.sha256(canvas.tobytes()).hexdigest())
        self.assertEqual(len(hashes), 18, "All 18 props must render distinct artwork")


if __name__ == "__main__":
    unittest.main()
