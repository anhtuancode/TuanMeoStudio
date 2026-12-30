import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "api"))

from camera_motion import camera_filter
from db import JobDB
from director_skill_router import (
    DEFAULT_DIRECTOR_SKILL,
    HOOK_TYPES,
    MAX_INFOGRAPHIC_SLIDES,
    build_director_router_prompt_block,
    check_hook_subtitle_gaps,
    check_loop_word_repeat,
    enforce_infographic_slide_limit,
    load_director_skills,
    normalize_arrow_text,
    render_split_screen_image,
    render_whiteboard_side_image,
    resolve_active_skill,
    scene_needs_retro_scanlines,
    select_director_skill,
)
import quality_check
import render_short
from stickman_compositor import enforce_stickman_bg_prompt

REQUIRED_KEYS = {
    "id",
    "suitable_topics",
    "allowed_hooks",
    "bg_image_style_prompt",
    "ffmpeg_color_vfx",
    "default_transition",
    "xfade_duration",
    "allowed_motions",
    "subtitle_highlight_bgr",
    "layout_rules",
    "max_infographic_slides",
}


class DirectorSkillRouterTests(unittest.TestCase):
    def test_four_skill_configs_complete(self):
        skills = load_director_skills()
        self.assertEqual(
            set(skills.keys()),
            {
                "skill_whiteboard_explainer",
                "skill_meme_story",
                "skill_amber_retro_noir",
                "skill_paper_thriller",
            },
        )
        for sid, sk in skills.items():
            missing = REQUIRED_KEYS - set(sk.keys())
            self.assertFalse(missing, f"{sid} missing keys: {missing}")
            self.assertEqual(sk["max_infographic_slides"], MAX_INFOGRAPHIC_SLIDES)

    def test_router_anti_repetition_with_sqlite_history(self):
        with tempfile.TemporaryDirectory() as td:
            db = JobDB(Path(td) / "studio_test.db")
            ep1 = select_director_skill("Mù vô ý tìm chìa khóa ngay trên bàn", db.list_recent_director_history(2))
            self.assertEqual(ep1["director_skill"], "skill_whiteboard_explainer")
            self.assertIn(ep1["hook_type"], HOOK_TYPES)
            self.assertTrue(ep1["recommend_flow_hook"])
            self.assertTrue(ep1["flow_hook_prompt"])

            db.create_job(
                "full_auto",
                project_slug="mu_vo_y_chia_khoa",
                stage="script",
                director_skill=ep1["director_skill"],
                hook_type=ep1["hook_type"],
            )
            recent = db.list_recent_director_history(2)
            self.assertEqual(len(recent), 1)
            self.assertEqual(recent[0]["director_skill"], ep1["director_skill"])

            ep2 = select_director_skill("Gửi nhầm tin nhắn lúc 1h sáng", recent)
            self.assertNotEqual(ep1["director_skill"], ep2["director_skill"])
            self.assertNotEqual(ep1["hook_type"], ep2["hook_type"])
            self.assertIn(ep2["director_skill"], {"skill_meme_story", "skill_amber_retro_noir"})

            # Same topic consecutively still cannot repeat previous director_skill or hook_type
            db.create_job(
                "full_auto",
                project_slug="gui_nham_tin_nhan",
                stage="script",
                director_skill=ep2["director_skill"],
                hook_type=ep2["hook_type"],
            )
            ep3 = select_director_skill("Gửi nhầm tin nhắn lúc 1h sáng", db.list_recent_director_history(2))
            self.assertNotIn(ep3["director_skill"], {ep1["director_skill"], ep2["director_skill"]})
            self.assertNotIn(ep3["hook_type"], {ep1["hook_type"], ep2["hook_type"]})

            block = build_director_router_prompt_block(ep3)
            self.assertIn("max_infographic_slides=1", block)
            self.assertIn(ep3["director_skill"], block)

    def test_backward_compat_and_skill_override(self):
        # Legacy empty project falls back cleanly to default
        sk_empty = resolve_active_skill({}, {})
        self.assertEqual(sk_empty["id"], "science_explainer")
        self.assertTrue(sk_empty.get("_legacy_edit_style"))

        # Legacy edit_style preserved when director_skill missing
        sk_legacy = resolve_active_skill({"edit_style": "comedy_fast"}, {})
        self.assertEqual(sk_legacy["id"], "comedy_fast")

        # Explicit director_skill + per-scene skill_override
        proj = {"director_skill": "skill_whiteboard_explainer"}
        self.assertEqual(resolve_active_skill(proj, {})["id"], DEFAULT_DIRECTOR_SKILL)
        self.assertEqual(
            resolve_active_skill(proj, {"skill_override": "skill_paper_thriller"})["id"],
            "skill_paper_thriller",
        )
        self.assertTrue(scene_needs_retro_scanlines(proj, {"layout_type": "retro_tv"}))

    def test_prompt_style_lock_and_infographic_limit(self):
        prompt = enforce_stickman_bg_prompt(
            {"shot_type": "medium_scene", "stickman_overlay": [{"character_id": "nguoi_que_giai_ma"}], "image_prompt": "modern cafe"},
            bg_style_prompt="warm vibrant 2D flat pastel vector cartoon illustration background",
        )
        self.assertIn("warm vibrant 2D flat pastel vector", prompt)
        self.assertIn("zero people", prompt.lower())

        scenes = [
            {"id": "scene_01", "scene_style": "infographic", "shot_type": "macro_object_only", "layout_type": "standard"},
            {"id": "scene_02", "infographic_anim": "spotlight_split", "shot_type": "macro_object_only", "layout_type": "standard"},
        ]
        enforce_infographic_slide_limit(scenes, max_slides=1)
        self.assertEqual(scenes[0]["scene_style"], "infographic")
        self.assertEqual(scenes[1]["scene_style"], "stickman_2d_on_3d")
        self.assertNotIn("infographic_anim", scenes[1])
        self.assertEqual(scenes[1]["layout_type"], "whiteboard_side")

    def test_split_screen_and_whiteboard_side_layouts(self):
        with tempfile.TemporaryDirectory() as td:
            bg = Path(td) / "bg.png"
            out_split = Path(td) / "split.png"
            out_wb = Path(td) / "wb.png"
            Image.new("RGB", (1080, 1920), (140, 190, 220)).save(bg, "PNG")

            project = {
                "director_skill": "skill_meme_story",
                "stickman_cast": [{"id": "nguoi_que_giai_ma", "outfit_type": "hoodie", "outfit_color": "#F97316", "headgear": "glasses", "facial_hair": "none"}],
            }
            scene = {
                "id": "scene_01",
                "subtitle_text": "MÙ VÔ Ý LÀ GÌ?",
                "board_bullets": ["Ảnh mẫu cứng", "Bỏ sót đồ ngay trước mắt"],
                "split_labels": ["KỲ VỌNG", "THỰC TẾ"],
                "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "expression": "smug", "pose": "pointing_up", "position": "center", "facing": "right"}],
            }
            render_split_screen_image(bg, out_split, scene, project)
            with Image.open(out_split) as im:
                self.assertEqual(im.size, (1080, 1920))
                # Divider at y = 960 must be crisp pure white
                px = im.getpixel((540, 960))
                self.assertGreaterEqual(min(px[:3]), 250)

            render_whiteboard_side_image(bg, out_wb, scene, project)
            with Image.open(out_wb) as im:
                self.assertEqual(im.size, (1080, 1920))
                # Upper whiteboard panel surface is bright off-white
                px = im.getpixel((540, 320))
                self.assertGreater(sum(px[:3]), 600)

    def test_all_four_skills_ffmpeg_filters_and_quality_check(self):
        ffmpeg = shutil.which("ffmpeg")
        ffprobe = shutil.which("ffprobe")
        if not ffmpeg or not ffprobe:
            self.skipTest("ffmpeg/ffprobe not installed")
        skills = load_director_skills()
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            bg = td_p / "bg.png"
            # Realistic lit midtone navy+amber frame (matching editorial cartoon backgrounds)
            img = Image.new("RGB", (1080, 1920), (62, 78, 112))
            for y in range(600, 1300):
                for x in range(300, 780):
                    img.putpixel((x, y), (225, 168, 92))
            img.save(bg, "PNG")
            silent_wav = td_p / "tone.wav"
            subprocess.run(
                [ffmpeg, "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1.0", "-ar", "48000", "-ac", "2", str(silent_wav)],
                check=True,
                capture_output=True,
            )
            for sid, sk in skills.items():
                out_clip = td_p / f"{sid}.mp4"
                motion = sk["allowed_motions"][0]
                scanlines = bool(sk.get("retro_scanlines"))
                vf = camera_filter(
                    1080,
                    1920,
                    30,
                    30,
                    motion,
                    phase="tension",
                    color_filter=sk["ffmpeg_color_vfx"],
                    vignette_override=sk.get("vignette"),
                    retro_scanlines=scanlines,
                )
                # Must not duplicate vignette=
                self.assertLessEqual(vf.count("vignette="), 1, f"{sid} duplicated vignette in {vf}")
                raw_v = td_p / f"{sid}_raw.mp4"
                subprocess.run(
                    [
                        ffmpeg, "-y", "-i", str(bg), "-vf", vf,
                        "-frames:v", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-an", str(raw_v),
                    ],
                    check=True,
                    capture_output=True,
                )
                if sk.get("use_paper_stop_motion"):
                    sm_v = td_p / f"{sid}_sm.mp4"
                    subprocess.run(
                        [
                            ffmpeg, "-y", "-i", str(raw_v),
                            "-vf", "tpad=stop_mode=clone:stop_duration=0.25,fps=12,fps=30,format=yuv420p",
                            "-frames:v", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-an", str(sm_v),
                        ],
                        check=True,
                        capture_output=True,
                    )
                    raw_v = sm_v
                # Mux 48kHz audio so quality_check verifies full A/V sync & zero blackdetect
                subprocess.run(
                    [
                        ffmpeg, "-y", "-i", str(raw_v), "-i", str(silent_wav),
                        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-shortest", str(out_clip),
                    ],
                    check=True,
                    capture_output=True,
                )
                report_path = td_p / f"{sid}_qa.json"
                report = quality_check.assess(
                    out_clip,
                    {"total_frames": 30, "fps": 30, "scenes": [{"id": "scene_01", "start_frame": 0, "end_frame": 30, "narration": "test"}]},
                    report_path,
                    width=1080,
                    height=1920,
                    fps=30,
                )
                v_dur = float(report["video"].get("duration") or 0.0)
                a_dur = float(report["audio"].get("duration") or 0.0)
                self.assertLessEqual(abs(v_dur - a_dur), 1 / 30 + 0.024, f"{sid} AV diff too large: {v_dur} vs {a_dur}")
                self.assertEqual(report["status"], "passed", f"{sid} failed quality_check: {report['issues']}")

    def test_arrow_normalization_hook_gap_guard_and_loop_check(self):
        self.assertEqual(normalize_arrow_text("Não quen cảnh -> Tự động lọc"), "Não quen cảnh → Tự động lọc")
        self.assertEqual(normalize_arrow_text("QUÉT PHẢI <- TRÁI!"), "QUÉT TỪ PHẢI → TRÁI!")
        self.assertEqual(normalize_arrow_text("A <- B"), "A ← B")
        self.assertEqual(
            check_hook_subtitle_gaps(
                [{"start_sec": 0.0, "end_sec": 1.2}, {"start_sec": 1.25, "end_sec": 3.5}],
                hook_end_sec=3.5,
                max_gap_sec=0.30,
            ),
            [],
        )
        gaps = check_hook_subtitle_gaps(
            [{"start_sec": 0.0, "end_sec": 0.9}, {"start_sec": 2.8, "end_sec": 3.5}],
            hook_end_sec=3.5,
            max_gap_sec=0.30,
        )
        self.assertEqual(len(gaps), 1)
        self.assertGreater(gaps[0]["gap"], 0.30)

        self.assertTrue(check_loop_word_repeat("Mẹ nhìn 1 giây đã ra — vì sao?", "Thắc mắc vì sao..."))
        self.assertEqual(check_loop_word_repeat("Mẹ nhìn 1 giây đã ra — vì sao?", "Đỡ phải gọi mẹ cứu mỗi khi..."), [])

        # Confirm -60dB 0.4s duck at 00:02.45-00:02.85 and loop_ending disables BGM fade-out
        flt = render_short.build_comedy_silence_filter([(2.45, 2.85)])
        self.assertIn("volume=enable='between(t,2.450,2.850)':volume=0.001", flt)
        self.assertTrue(render_short.is_loop_ending_scene({"loop_ending": True, "narration": "mỗi khi..."}))


if __name__ == "__main__":
    unittest.main()
