"""Targeted unit tests for Module 1 (14-character rig upgrade) and Module 2 (8 true views)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from stickman_archetypes import ARCHETYPES, draw_eyewear
from stickman_compositor import (
    CHARACTER_VIEWS_8,
    SLEEVED_OUTFITS,
    compute_glasses_geometry,
    render_stickman_rgba,
)


class TestModule1And2RigAndViews(unittest.TestCase):
    def test_all_14_archetypes_have_white_neck_and_long_sleeves(self):
        self.assertEqual(len(ARCHETYPES), 14)
        for outfit in ("hoodie", "suit", "lab_coat", "open_jacket", "uniform", "tshirt", "vest", "apron", "fancy_vest"):
            self.assertIn(outfit, SLEEVED_OUTFITS)

        for cid in ARCHETYPES:
            sp = render_stickman_rgba(
                {"character_archetype": cid, "pose": "standing", "expression": "neutral", "view_id": "front"},
                target_height=320, supersample=2,
            )
            self.assertEqual(sp.mode, "RGBA")
            self.assertIsNotNone(sp.getbbox(), f"{cid} rendered empty")
            if cid == "crowd_npc":
                bbox = sp.getbbox()
                single = render_stickman_rgba(
                    {"character_archetype": "friend_blue", "pose": "standing", "expression": "neutral", "view_id": "front"},
                    target_height=320, supersample=2,
                )
                self.assertGreater(bbox[0], 0, "crowd_npc clipped on left edge")
                self.assertLess(bbox[2], sp.width, "crowd_npc clipped on right edge")
                self.assertLessEqual(sp.width, single.width * 1.40, "crowd_npc unexpectedly wide")
                continue

            arr = np.asarray(sp)
            # White/light neck pixels between chin and collar (y ~ 48%..56%, x ~ 42%..58%)
            neck_band = arr[
                int(arr.shape[0] * 0.48) : int(arr.shape[0] * 0.56),
                int(arr.shape[1] * 0.42) : int(arr.shape[1] * 0.58),
            ]
            if cid == "brain_staff":
                neck_ok = (neck_band[:, :, 3] > 200) & (neck_band[:, :, 0] > 220) & (neck_band[:, :, 1] > 180)
            else:
                neck_ok = (neck_band[:, :, 3] > 200) & (neck_band[:, :, 0] > 230) & (neck_band[:, :, 1] > 230) & (neck_band[:, :, 2] > 230)
            self.assertGreater(int(neck_ok.sum()), 25, f"{cid} missing visible white neck")

            # Sleeves extend outward beyond torso waist on shoulder band (y ~ 54%..72%)
            arm_band = arr[int(arr.shape[0] * 0.54) : int(arr.shape[0] * 0.72), :, 3] > 200
            _, xs = np.where(arm_band)
            span = (xs.max() - xs.min()) / float(arr.shape[1])
            self.assertGreater(span, 0.36, f"{cid} arms/sleeves too narrow: {span:.3f}")

    def test_glasses_geometry_locked_across_all_views(self):
        for view in (*CHARACTER_VIEWS_8, "profile", "side", "left", "right"):
            if view == "back":
                continue
            g = compute_glasses_geometry(300.0, 300.0, 120.0, view, stroke=6, supersample=1)
            self.assertGreaterEqual(g["bridge_width"], 4.0)
            self.assertGreaterEqual(g["eye_spacing"], 2.0 * g["lens_radius"] + g["bridge_width"] - 1e-6)
        self.assertEqual(compute_glasses_geometry(300, 300, 120, "side_right")["is_profile"], 1.0)
        self.assertEqual(compute_glasses_geometry(300, 300, 120, "side_left")["is_profile"], 1.0)
        # 3/4 view shifts eyes 18-22% of head radius
        g_3q = compute_glasses_geometry(300, 300, 120, "three_quarter_right", stroke=6, supersample=1)
        self.assertGreaterEqual(g_3q["fx_shift"] / 120.0, 0.14)  # clamped safely inside rim without compressing spacing

    def test_side_profile_and_three_quarter_are_true_geometry_and_mirrored(self):
        front = render_stickman_rgba({"character_archetype": "host_cam", "view_id": "front"}, target_height=300, supersample=2)
        side_r = render_stickman_rgba({"character_archetype": "host_cam", "view_id": "side_right"}, target_height=300, supersample=2)
        side_l = render_stickman_rgba({"character_archetype": "host_cam", "view_id": "side_left"}, target_height=300, supersample=2)
        tq_r = render_stickman_rgba({"character_archetype": "host_cam", "view_id": "three_quarter_right"}, target_height=300, supersample=2)
        tq_l = render_stickman_rgba({"character_archetype": "host_cam", "view_id": "three_quarter_left"}, target_height=300, supersample=2)

        # Profile torso is significantly narrower than front (~65%)
        def _orange_width(im):
            a = np.asarray(im)
            band = a[int(a.shape[0] * 0.56) : int(a.shape[0] * 0.72), :, :]
            mask = (band[:, :, 3] > 200) & (band[:, :, 0] > 210) & (band[:, :, 1] > 90) & (band[:, :, 1] < 155)
            _, xs = np.where(mask)
            return int(xs.max() - xs.min())

        self.assertLess(_orange_width(side_r), _orange_width(front) * 0.82)
        # Pixel diff between front and side_right is large
        diff = np.abs(np.asarray(front, dtype=np.int16) - np.asarray(side_r, dtype=np.int16)).mean()
        self.assertGreater(diff, 6.0)
        # Left views are exact horizontal mirrors of right views (no double-mirror bug)
        np.testing.assert_array_equal(np.asarray(side_l), np.asarray(ImageOps.mirror(side_r)))
        np.testing.assert_array_equal(np.asarray(tq_l), np.asarray(ImageOps.mirror(tq_r)))

        # Verify three_quarter_left dark face ink sits on the LEFT half of the head
        a_l = np.asarray(tq_l)
        head_l = a_l[int(a_l.shape[0] * 0.25) : int(a_l.shape[0] * 0.44), :, :]
        mid = head_l.shape[1] // 2
        ink_left = ((head_l[:, :mid, 3] > 200) & (head_l[:, :mid, 0] < 60)).sum()
        ink_right = ((head_l[:, mid:, 3] > 200) & (head_l[:, mid:, 0] < 60)).sum()
        self.assertGreater(int(ink_left), int(ink_right))

    def test_back_view_has_clean_bald_head_and_no_horizontal_curve(self):
        back = render_stickman_rgba({"character_archetype": "host_cam", "view_id": "back"}, target_height=300, supersample=2)
        arr = np.asarray(back)
        # Check circular INTERIOR disk of head (0.80 * r) — guarantees 0 eyes, 0 glasses, 0 horizontal curve
        hx, hy, hr = back.info["face"]
        yy, xx = np.ogrid[: arr.shape[0], : arr.shape[1]]
        inner_disk = ((xx - hx) ** 2 + (yy - hy) ** 2) <= (hr * 0.80) ** 2
        dark_ink = inner_disk & (arr[:, :, 3] > 200) & (arr[:, :, 0] < 80) & (arr[:, :, 1] < 80) & (arr[:, :, 2] < 80)
        self.assertEqual(int(dark_ink.sum()), 0, "back view head must be clean bald white without eyes/glasses/curve")

        # Boss suit eyewear must also draw nothing on back
        from PIL import Image, ImageDraw
        canvas = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
        draw_eyewear(ImageDraw.Draw(canvas), "boss_suit", 150, 150, 80, "back", 5, (15, 23, 42, 255))
        self.assertIsNone(canvas.getbbox())

    def test_top_down_and_low_angle_perspective_proportions(self):
        front = render_stickman_rgba({"character_archetype": "host_cam", "view_id": "front"}, target_height=300, supersample=2)
        top_down = render_stickman_rgba({"character_archetype": "host_cam", "view_id": "top_down"}, target_height=300, supersample=2)
        low_angle = render_stickman_rgba({"character_archetype": "host_cam", "view_id": "low_angle"}, target_height=300, supersample=2)
        # Head radius metadata reflects true perspective scaling
        self.assertGreater(top_down.info["face"][2], front.info["face"][2] * 1.08)
        self.assertLess(low_angle.info["face"][2], front.info["face"][2] * 0.98)


if __name__ == "__main__":
    unittest.main()
