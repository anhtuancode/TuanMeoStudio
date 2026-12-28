"""Tests for Cinematic 5-beat script generator, Minecraft 3D preset, Google Flow APIs & 16:9->9:16 muted clip render."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from api.app import create_app
from api.paths import StudioPaths
import render_short
import script_generator as generator
from style_presets import DEFAULT_STYLE_PRESETS, seed_default_styles


def _cinematic_storyboard(narration_override: str | None = None, scene_count: int = 10) -> dict:
    beats = ["hook", "setup", "setup", "rising_tension", "rising_tension", "rising_tension", "rising_tension", "twist", "twist", "loop_ending"]
    scenes = []
    for i in range(1, scene_count + 1):
        beat = beats[min(i - 1, len(beats) - 1)]
        scenes.append(
            {
                "id": f"scene_{i:02d}",
                "phase": beat,
                "narration": narration_override or f"Cảnh {i} có ánh sáng lạ lóe lên.",
                "character_ids": ["steve_vn", "cat_bot"],
                "image_prompt": f"Blocky voxel cave scene {i}, glowing lantern lighting",
                "video_prompt": f"Vertical 9:16 slow push-in camera on cave scene {i} with glowing particles",
                "motion": "zoom_in",
                "transition": "fade",
                "highlight_words": ["ánh sáng"],
            }
        )
    return {
        "title": "Bí Ẩn Hang Động Khối Vuông",
        "character_profiles": [
            {
                "id": "steve_vn",
                "name": "Minh",
                "role": "Người khám phá",
                "appearance": "tan voxel skin, bright determined eyes",
                "hair": "short dark brown blocky hair",
                "outfit": "indigo hoodie with white scarf",
                "accessories": "glowing copper lantern",
                "proportions": "classic Minecraft blocky R6",
            },
            {
                "id": "cat_bot",
                "name": "Mèo Miu",
                "role": "Bạn đồng hành",
                "appearance": "white blocky cat companion",
                "hair": "short fluffy ears",
                "outfit": "golden bell collar",
                "accessories": "tiny cyan backpack",
                "proportions": "small voxel pet",
            },
        ],
        "scenes": scenes,
    }


def _make_sample_clip(out_path: Path, width: int = 1280, height: int = 720, duration: float = 1.2, with_loud_audio: bool = True) -> None:
    ffmpeg = render_short.find_binary("ffmpeg")
    cmd = [
        ffmpeg,
        "-y",
        "-f", "lavfi", "-i", f"testsrc=size={width}x{height}:rate=30:duration={duration}",
    ]
    if with_loud_audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=1000:duration={duration}"]
    cmd += [
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
    ]
    if with_loud_audio:
        cmd += ["-c:a", "aac", "-shortest"]
    cmd.append(str(out_path))
    subprocess.run(cmd, check=True, capture_output=True)


class TestGoogleFlowWorkflow(unittest.TestCase):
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

    def test_minecraft_preset_seeded(self) -> None:
        # Only the brand stickman preset is seeded on disk; minecraft stays in DEFAULT_STYLE_PRESETS for legacy compat.
        st_file = ROOT / "styles" / "stickman_2d_on_3d.json"
        self.assertTrue(st_file.is_file())
        data = json.loads(st_file.read_text(encoding="utf-8"))
        self.assertTrue(data["is_preset"])
        self.assertEqual(data["pacing"]["scene_count"], 10)
        created = seed_default_styles(self.paths.styles_dir)
        self.assertEqual(created, ["stickman_2d_on_3d"])

    def test_cinematic_normalize_hybrid_full_motion_and_word_cap(self) -> None:
        style = DEFAULT_STYLE_PRESETS["minecraft_3d_story"]
        proj_h = generator.normalize(_cinematic_storyboard(), style, "minecraft_3d_story", "vi", 45, motion_mode="hybrid")
        self.assertEqual(len(proj_h["scenes"]), 10)
        self.assertEqual(proj_h["meta"]["motion_mode"], "hybrid")
        self.assertEqual(proj_h["pipeline"]["i2v"]["missing_clip_policy"], "camera_fallback")

        # Every image_prompt enforces vertical 9:16 and repeats locked character outfit/accessories
        for sc in proj_h["scenes"]:
            self.assertIn("vertical 9:16", sc["image_prompt"].lower())
            self.assertIn("indigo hoodie with white scarf", sc["image_prompt"])
            self.assertIn("glowing copper lantern", sc["image_prompt"])
            self.assertIn("video_prompt", sc)
            self.assertTrue(sc["beat"] in {"hook", "setup", "rising_tension", "twist", "loop_ending"})

        hero_scenes = [s for s in proj_h["scenes"] if s["animate"]]
        self.assertTrue(3 <= len(hero_scenes) <= 4)
        self.assertTrue(all(bool(s["hero_reason"]) for s in hero_scenes))

        # Full motion marks all scenes animate=True
        proj_f = generator.normalize(_cinematic_storyboard(), style, "minecraft_3d_story", "vi", 45, motion_mode="full_motion")
        self.assertEqual(sum(1 for s in proj_f["scenes"] if s["animate"]), 10)

        # Narration exceeding duration-scaled word limit (26 words for 45s) is rejected
        too_long = " ".join(["từ"] * 30)
        with self.assertRaises(ValueError):
            generator.normalize(_cinematic_storyboard(narration_override=too_long), style, "minecraft_3d_story", "vi", 45)

    def test_flow_export_batch_clip_upload_and_delete(self) -> None:
        style = DEFAULT_STYLE_PRESETS["minecraft_3d_story"]
        proj = generator.normalize(_cinematic_storyboard(), style, "minecraft_3d_story", "vi", 45, motion_mode="hybrid")
        proj_dir = self.paths.projects_dir / "mc_demo"
        (proj_dir / "scenes").mkdir(parents=True)
        (proj_dir / "project.json").write_text(json.dumps(proj, ensure_ascii=False), encoding="utf-8")

        # Export JSON & TXT (only_hero=true vs false)
        r_hero = self.client.get("/api/projects/mc_demo/flow-export?only_hero=true&format=json")
        self.assertEqual(r_hero.status_code, 200)
        hero_count = len(r_hero.json()["scenes"])
        self.assertTrue(3 <= hero_count <= 4)

        r_all_txt = self.client.get("/api/projects/mc_demo/flow-export?only_hero=false&format=txt")
        self.assertEqual(r_all_txt.status_code, 200)
        self.assertIn("HỒ SƠ NHÂN VẬT NHẤT QUÁN", r_all_txt.text)
        self.assertIn("IMAGE PROMPT (9:16)", r_all_txt.text)
        self.assertIn("VIDEO PROMPT (Flow/Veo)", r_all_txt.text)
        self.assertIn("9:16 portrait video", r_all_txt.text)
        self.assertIn("exact first frame", r_all_txt.text)
        self.assertEqual(
            generator.ensure_vertical_flow_prompt(r_hero.json()["scenes"][0]["video_prompt"]),
            r_hero.json()["scenes"][0]["video_prompt"],
        )
        self.assertIn("scene_10", r_all_txt.text)

        # Create real tiny MP4 fixture
        clip_path = self.root / "sample.mp4"
        _make_sample_clip(clip_path, width=320, height=180, duration=0.8, with_loud_audio=False)
        clip_bytes = clip_path.read_bytes()

        # Mode 1: auto match by filename (scene_01.mp4, 02.mp4) + reject bad extension & corrupt mp4
        r_up1 = self.client.post(
            "/api/projects/mc_demo/scenes/upload-clips-batch",
            files=[
                ("files", ("scene_01.mp4", clip_bytes, "video/mp4")),
                ("files", ("02.mp4", clip_bytes, "video/mp4")),
                ("files", ("hack.exe", b"nope", "application/octet-stream")),
                ("files", ("scene_03.mp4", b"not a real mp4", "video/mp4")),
            ],
        )
        self.assertEqual(r_up1.status_code, 200)
        self.assertEqual(r_up1.json()["total_uploaded"], 2)
        self.assertEqual(len(r_up1.json()["skipped"]), 2)
        self.assertTrue((proj_dir / "scenes" / "scene_01.mp4").is_file())
        self.assertTrue((proj_dir / "scenes" / "scene_02.mp4").is_file())

        # Mode 2: explicit target_scene_ids mapping + reject traversal
        r_up2 = self.client.post(
            "/api/projects/mc_demo/scenes/upload-clips-batch",
            data={"target_scene_ids": json.dumps(["scene_08", "../evil"])},
            files=[
                ("files", ("flow_random_a.mp4", clip_bytes, "video/mp4")),
                ("files", ("flow_random_b.mp4", clip_bytes, "video/mp4")),
            ],
        )
        self.assertEqual(r_up2.status_code, 200)
        self.assertEqual(r_up2.json()["total_uploaded"], 1)
        self.assertEqual(r_up2.json()["matched"][0]["scene_id"], "scene_08")
        self.assertEqual(len(r_up2.json()["skipped"]), 1)
        self.assertTrue((proj_dir / "scenes" / "scene_08.mp4").is_file())

        # Delete clip safely reverts scene to image fallback
        r_del = self.client.delete("/api/projects/mc_demo/scenes/scene_08/clip")
        self.assertEqual(r_del.status_code, 200)
        self.assertTrue(r_del.json()["removed"])
        self.assertFalse((proj_dir / "scenes" / "scene_08.mp4").is_file())

    def test_canh1_naming_zip_and_first_frame_matching(self) -> None:
        import io
        import zipfile
        from PIL import Image
        import subprocess
        from render_short import find_binary

        proj_dir = self.paths.projects_dir / "match_demo"
        scenes_dir = proj_dir / "scenes"
        scenes_dir.mkdir(parents=True)
        proj = {
            "engine": "media",
            "meta": {"title": "Match Demo", "language": "vi"},
            "scenes": [
                {"id": "scene_01", "narration": "Canh 1", "animate": True},
                {"id": "scene_02", "narration": "Canh 2", "animate": True},
                {"id": "scene_03", "narration": "Canh 3", "animate": False},
            ],
        }
        (proj_dir / "project.json").write_text(json.dumps(proj, ensure_ascii=False), encoding="utf-8")

        colors = {"scene_01": (240, 60, 40), "scene_02": (30, 170, 230), "scene_03": (40, 200, 90)}
        ffmpeg_bin = find_binary("ffmpeg")
        for sid, rgb in colors.items():
            Image.new("RGB", (180, 320), rgb).save(scenes_dir / f"{sid}.png")

        # Export ZIP uses canh1.png, canh2.png...
        r_zip = self.client.get("/api/projects/match_demo/flow-images-zip?only_hero=true")
        self.assertEqual(r_zip.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(r_zip.content)) as zf:
            self.assertEqual(zf.namelist(), ["canh1.png", "canh2.png"])

        # Build 2 real MP4s with distinct colors & random Flow names in reversed order
        clip_for_2 = self.root / "flow_20261223_zzz.mp4"
        clip_for_3 = self.root / "Download (1).mp4"
        clip_for_1 = self.root / "canh1.mp4"
        for out_p, rgb in ((clip_for_1, colors["scene_01"]), (clip_for_2, colors["scene_02"]), (clip_for_3, colors["scene_03"])):
            hex_col = f"0x{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"
            subprocess.run(
                [ffmpeg_bin, "-y", "-f", "lavfi", "-i", f"color=c={hex_col}:s=180x320:d=0.6:r=10", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out_p)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

        (scenes_dir / "scene_01.mp4").write_bytes(clip_for_1.read_bytes())
        filtered = self.client.get("/api/projects/match_demo/flow-images-zip?only_hero=true&only_missing=true")
        with zipfile.ZipFile(io.BytesIO(filtered.content)) as zf:
            self.assertEqual(zf.namelist(), ["canh2.png"])
        prompts = self.client.get("/api/projects/match_demo/flow-export?only_hero=true&only_missing=true&format=json")
        self.assertEqual([s["id"] for s in prompts.json()["scenes"]], ["scene_02"])
        r_prev = self.client.post(
            "/api/projects/match_demo/scenes/match-clips-preview",
            files=[
                ("files", ("flow_20261223_zzz.mp4", clip_for_2.read_bytes(), "video/mp4")),
                ("files", ("Download (1).mp4", clip_for_3.read_bytes(), "video/mp4")),
                ("files", ("canh1.mp4", clip_for_1.read_bytes(), "video/mp4")),
            ],
        )
        self.assertEqual(r_prev.status_code, 200)
        ms = r_prev.json()["matches"]
        self.assertEqual(ms[0]["scene_id"], "scene_02")
        self.assertEqual(ms[0]["method"], "visual")
        self.assertGreaterEqual(ms[0]["confidence"], 85)
        self.assertTrue(ms[0]["thumbnail_url"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(ms[1]["scene_id"], "scene_03")
        self.assertEqual(ms[1]["method"], "visual")
        self.assertEqual(ms[2]["scene_id"], "scene_01")
        self.assertEqual(ms[2]["method"], "filename")
        self.assertEqual(ms[2]["confidence"], 100)

        # Auto-upload without explicit target_scene_ids also routes random Flow clips properly!
        r_up = self.client.post(
            "/api/projects/match_demo/scenes/upload-clips-batch",
            files=[
                ("files", ("flow_20261223_zzz.mp4", clip_for_2.read_bytes(), "video/mp4")),
                ("files", ("canh1.mp4", clip_for_1.read_bytes(), "video/mp4")),
            ],
        )
        self.assertEqual(r_up.status_code, 200)
        self.assertEqual(r_up.json()["total_uploaded"], 2)
        by_file = {m["filename"]: m["scene_id"] for m in r_up.json()["matched"]}
        self.assertEqual(by_file["flow_20261223_zzz.mp4"], "scene_02")
        self.assertEqual(by_file["canh1.mp4"], "scene_01")

    def test_render_16x9_clip_crops_to_1080x1920_and_strips_original_audio(self) -> None:
        proj_dir = self.root / "render_flow_test"
        scenes_dir = proj_dir / "scenes"
        scenes_dir.mkdir(parents=True)

        # 16:9 clip with loud 1000Hz sine audio track
        _make_sample_clip(scenes_dir / "scene_01.mp4", width=1280, height=720, duration=1.5, with_loud_audio=True)

        project = {
            "engine": "media",
            "meta": {"title": "Flow Render Test", "language": "vi", "voice": "vi-VN-NamMinhNeural", "voiceRate": "+12%"},
            "pipeline": {"i2v": {"missing_clip_policy": "camera_fallback"}},
            "audio": {},
            "scenes": [
                {
                    "id": "scene_01",
                    "phase": "tension",
                    "narration": "",
                    "durationSec": 1.0,
                    "motion": "static",
                    "transition": "fade",
                    "animate": True,
                    "visual": {"mode": "i2v", "motion_prompt": "test"},
                    "highlight_words": [],
                }
            ],
        }
        pj = proj_dir / "project.json"
        pj.write_text(json.dumps(project, ensure_ascii=False), encoding="utf-8")

        from unittest.mock import patch
        empty_audio = self.root / "empty_audio"
        empty_audio.mkdir()
        with patch.object(render_short, "ASSETS_AUDIO_DIR", empty_audio):
            out_mp4 = render_short.render_project(pj, lang="vi")
        self.assertTrue(out_mp4.is_file())

        ffprobe = render_short.find_binary("ffprobe")
        probe = subprocess.run(
            [
                ffprobe,
                "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=width,height,sample_aspect_ratio,r_frame_rate",
                "-of", "json",
                str(out_mp4),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        vinfo = json.loads(probe.stdout)["streams"][0]
        self.assertEqual(vinfo["width"], 1080)
        self.assertEqual(vinfo["height"], 1920)
        self.assertEqual(vinfo["sample_aspect_ratio"], "1:1")
        self.assertEqual(vinfo["r_frame_rate"], "30/1")

        # Verify original loud 1000Hz sine tone from scene_01.mp4 was stripped (-an)
        ffmpeg = render_short.find_binary("ffmpeg")
        vol = subprocess.run(
            [ffmpeg, "-i", str(out_mp4), "-af", "volumedetect", "-f", "null", "-"],
            capture_output=True,
            text=True,
        )
        m = re.search(r"max_volume:\s*([-\d.]+)\s*dB", vol.stderr)
        self.assertIsNotNone(m, f"volumedetect output missing max_volume: {vol.stderr}")
        max_db = float(m.group(1))
        self.assertLess(max_db, -60.0, f"Original clip audio leaked into output (max_volume={max_db} dB)")

    def test_clip_preview_and_upload_surface_missing_ffmpeg_gracefully(self) -> None:
        from unittest.mock import patch

        proj_dir = self.paths.projects_dir / "no_ff_demo"
        (proj_dir / "scenes").mkdir(parents=True)
        (proj_dir / "project.json").write_text(
            json.dumps(
                {
                    "engine": "media",
                    "meta": {"title": "No FFmpeg Demo", "language": "vi"},
                    "scenes": [{"id": "scene_01", "narration": "Canh 1", "animate": True}],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        with patch.object(render_short, "find_binary", side_effect=FileNotFoundError("missing")):
            r_prev = self.client.post(
                "/api/projects/no_ff_demo/scenes/match-clips-preview",
                files=[("files", ("canh1.mp4", b"fake-bytes", "video/mp4"))],
            )
            self.assertEqual(r_prev.status_code, 200)
            self.assertEqual(r_prev.json()["matches"][0]["scene_id"], "scene_01")
            self.assertEqual(r_prev.json()["matches"][0]["method"], "filename")

            r_up = self.client.post(
                "/api/projects/no_ff_demo/scenes/upload-clips-batch",
                data={"target_scene_ids": json.dumps(["scene_01"])},
                files=[("files", ("canh1.mp4", b"fake-bytes", "video/mp4"))],
            )
            self.assertEqual(r_up.status_code, 200)
            self.assertEqual(r_up.json()["total_uploaded"], 0)
            self.assertIn("ffmpeg/ffprobe", r_up.json()["skipped"][0]["reason"])


if __name__ == "__main__":
    unittest.main()
