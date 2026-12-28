import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from camera_motion import camera_filter, needs_vignette, post_process_clip_vfx
import render_short


class VfxUpgradesTests(unittest.TestCase):
    def test_ass_pop_in_highlight_122_no_reset_and_empty_subtitle_skip(self):
        with tempfile.TemporaryDirectory() as td:
            ass_path = Path(td) / "subtitles.ass"
            scenes_meta = [
                {
                    "id": "scene_01",
                    "phase": "hook",
                    "subtitle_y_ratio": 0.2,
                    "highlight_words": ["CAM"],
                    "endSec": 1.0,
                    "words": [
                        {"text": "MỞ", "startSec": 0.0, "endSec": 0.3},
                        {"text": "CAM", "startSec": 0.3, "endSec": 0.6},
                        {"text": "THƯỜNG", "startSec": 0.6, "endSec": 0.9},
                    ],
                },
                {
                    "id": "scene_02_infographic",
                    "phase": "rising_tension",
                    "subtitle_text": "",
                    "endSec": 2.0,
                    "words": [
                        {"text": "KHÔNG", "startSec": 1.0, "endSec": 1.4},
                        {"text": "HIỆN", "startSec": 1.4, "endSec": 1.8},
                    ],
                },
                {
                    "id": "scene_03_null",
                    "phase": "rising_tension",
                    "subtitle_text": None,
                    "endSec": 3.0,
                    "words": [
                        {"text": "CŨNG", "startSec": 2.0, "endSec": 2.4},
                        {"text": "ẨN", "startSec": 2.4, "endSec": 2.8},
                    ],
                },
            ]
            render_short.generate_ass_subtitles(scenes_meta, ass_path)
            lines = [ln for ln in ass_path.read_text(encoding="utf-8-sig").splitlines() if ln.startswith("Dialogue:")]
            self.assertEqual(len(lines), 1)
            dlg = lines[0]
            # Pop-in and \an5\pos merged inside one leading override block.
            self.assertIn(r"{\an5\pos(540,384)\fscx85\fscy85\t(0,70,\fscx108\fscy108)\t(70,140,\fscx100\fscy100)}", dlg)
            # Highlight uses 122% scale and resets cleanly without {\r}.
            self.assertIn(r"\fscx122\fscy122}CAM{\c&H00FFFFFF&\fscx100\fscy100}", dlg)
            self.assertNotIn(r"{\r}", dlg)
            self.assertNotIn("KHÔNG", dlg)
            self.assertNotIn("CŨNG", dlg)

    def test_camera_filter_punch_shake_and_vignette(self):
        vf_ps = camera_filter(1080, 1920, 30, 90, "punch_shake", phase="setup", scene_mood_light="dramatic_dusk")
        self.assertIn("if(lte(on,8),1+0.14*(on/8),1.14+0.02*(on-8)/90)", vf_ps)
        self.assertIn("sin(on*2.5)*18*(1-on/8)", vf_ps)
        self.assertIn("cos(on*3.1)*18*(1-on/8)", vf_ps)
        self.assertIn("max(0,on-24)", camera_filter(1080, 1920, 30, 90, "punch_shake", punch_frame=24))
        self.assertIn("clip(", vf_ps)
        self.assertIn(",vignette=PI/5", vf_ps)
        self.assertTrue(needs_vignette("hook_horror", ""))
        self.assertTrue(needs_vignette("setup", "dramatic_dusk"))
        self.assertFalse(needs_vignette("setup", "warm_indoor"))

    def test_xfade_duration_and_scene_hides_subtitle_helper(self):
        xfade_sec = render_short._xfade_duration_sec(30)
        self.assertAlmostEqual(xfade_sec, 5 / 30, places=6)
        self.assertFalse(render_short._scene_hides_subtitle({"narration": "legacy"}, None))
        self.assertTrue(render_short._scene_hides_subtitle({"subtitle_text": ""}, None))
        self.assertTrue(render_short._scene_hides_subtitle({"subtitle_text": None}, None))
        self.assertFalse(render_short._scene_hides_subtitle({"subtitle_text": "OK"}, None))
        self.assertTrue(render_short._scene_hides_subtitle({"subtitle_text": "OLD"}, {"subtitle_text": ""}))

    def test_post_process_clip_vfx_and_018s_xfade_exact_frames(self):
        ffmpeg = shutil.which("ffmpeg")
        ffprobe = shutil.which("ffprobe")
        if not ffmpeg or not ffprobe:
            self.skipTest("ffmpeg/ffprobe unavailable")
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            img1 = d / "s1.png"
            img2 = d / "s2.png"
            c1 = d / "c1.mp4"
            c2 = d / "c2.mp4"
            out = d / "joined.mp4"
            subprocess.run([ffmpeg, "-y", "-f", "lavfi", "-i", "color=c=orange:s=1080x1920:d=1", "-frames:v", "1", str(img1)], check=True, capture_output=True)
            subprocess.run([ffmpeg, "-y", "-f", "lavfi", "-i", "color=c=blue:s=1080x1920:d=1", "-frames:v", "1", str(img2)], check=True, capture_output=True)

            # Build c1 with extra xfade tail (15 + 5 = 20 frames) and c2 (15 frames); joined must be EXACTLY 30 frames.
            xfade_dur = render_short._xfade_duration_sec(30)
            xfade_frames = round(xfade_dur * 30)
            subprocess.run([ffmpeg, "-y", "-loop", "1", "-framerate", "30", "-i", str(img1), "-frames:v", str(15 + xfade_frames), "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", str(c1)], check=True, capture_output=True)
            subprocess.run([ffmpeg, "-y", "-loop", "1", "-framerate", "30", "-i", str(img2), "-frames:v", "15", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", str(c2)], check=True, capture_output=True)

            post_process_clip_vfx(ffmpeg, c1, 15 + xfade_frames, "punch_shake", "setup", scene_mood_light="dramatic_dusk", width=1080, height=1920, fps=30)
            # Mix concat -> xfade (reproduces real timebase mismatch if settb=AVTB is omitted).
            c0 = d / "c0.mp4"
            subprocess.run([ffmpeg, "-y", "-loop", "1", "-framerate", "30", "-i", str(img2), "-frames:v", "10", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", str(c0)], check=True, capture_output=True)
            subprocess.run(
                [
                    ffmpeg, "-y", "-i", str(c0), "-i", str(c1), "-i", str(c2),
                    "-filter_complex",
                    (
                        "[0:v]fps=30,settb=AVTB,setsar=1[vn0];"
                        "[1:v]fps=30,settb=AVTB,setsar=1[vn1];"
                        "[2:v]fps=30,settb=AVTB,setsar=1[vn2];"
                        "[vn0][vn1]concat=n=2:v=1:a=0,settb=AVTB[vx1];"
                        f"[vx1][vn2]xfade=transition=zoomin:duration={xfade_dur:.9f}:offset={25 / 30:.9f},settb=AVTB[vout]"
                    ),
                    "-map", "[vout]", "-frames:v", "40", "-pix_fmt", "yuv420p",
                    "-c:v", "libx264", "-preset", "ultrafast", str(out),
                ],
                check=True, capture_output=True,
            )
            probe = json.loads(subprocess.check_output(
                [ffprobe, "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries", "stream=nb_read_frames", "-of", "json", str(out)],
                text=True,
            ))
            self.assertEqual(int(probe["streams"][0]["nb_read_frames"]), 40)

    def test_auto_whoosh_resolves_bundled_sfx(self):
        with tempfile.TemporaryDirectory() as td:
            whoosh_fast = render_short._resolve_auto_whoosh(Path(td), "zoomin")
            whoosh_soft = render_short._resolve_auto_whoosh(Path(td), "fade")
            self.assertIsNotNone(whoosh_fast)
            self.assertIsNotNone(whoosh_soft)
            self.assertEqual(whoosh_fast.name, "whoosh_fast.wav")
            self.assertEqual(whoosh_soft.name, "whoosh_soft.wav")


if __name__ == "__main__":
    unittest.main()
