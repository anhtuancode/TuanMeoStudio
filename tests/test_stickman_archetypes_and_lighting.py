import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
from director_skill_router import select_director_skill, resolve_active_skill
from stickman_archetypes import ARCHETYPES, resolve_archetype
from stickman_compositor import actor_cache_key, render_stickman_rgba, resolve_scene_characters
from stickman_lighting import analyze_bg_lighting, apply_character_lighting
from stickman_preview import preview_shorts


class TestStickmanPhaseE(unittest.TestCase):
    def setUp(self):
        self.scene = {
            "shot_type": "medium_scene", "active_speaker_id": "b", "narration": "Xin chào bạn",
            "stickman_overlay": [
                {"character_id": "a", "position": "left", "facing": "right", "character_archetype": "host_cam"},
                {"character_id": "b", "position": "right", "facing": "left", "character_archetype": "friend_blue"},
            ],
        }

    def test_archetypes_and_unknown(self):
        self.assertGreaterEqual(len(ARCHETYPES), 12)
        for core in ("host_cam", "friend_blue", "boss_suit", "expert_coat", "villain_dark", "crowd_npc", "brain_staff"):
            self.assertIn(core, ARCHETYPES)
        for name in ARCHETYPES:
            sprite = render_stickman_rgba({"character_archetype": name}, target_height=240, supersample=2)
            self.assertEqual(sprite.mode, "RGBA")
            self.assertIsNotNone(sprite.getbbox())
        self.assertEqual(resolve_archetype(None), resolve_archetype("unknown"))
        self.assertEqual(resolve_archetype("unknown"), ARCHETYPES["host_cam"])

    def test_legacy_cast_keeps_outfit_and_first_speaker(self):
        scene = {"character_ids": ["a", "b"]}
        chars = resolve_scene_characters({"stickman_cast": [{"id": "a", "outfit_color": "#112233"}]}, scene)
        self.assertEqual(chars[0]["outfit_color"], "#112233")
        self.assertEqual([c["is_speaking"] for c in chars], [True, False])
        self.assertFalse(actor_cache_key({}, scene))
        self.assertEqual(resolve_scene_characters({}, {**scene, "stickman_overlay": []}), [])

    def test_speaker_narrator_and_crowd(self):
        self.scene["stickman_overlay"].append({"character_id": "crowd", "character_archetype": "crowd_npc"})
        chars = resolve_scene_characters({}, self.scene)
        self.assertEqual([c["id"] for c in chars if c["is_speaking"]], ["b"])
        self.assertTrue(chars[0]["crowd"])
        self.assertEqual(len(chars), 3)
        narration = {**self.scene, "active_speaker_id": ""}
        self.assertFalse(any(c["is_speaking"] for c in resolve_scene_characters({}, narration)))
        self.assertNotEqual(actor_cache_key({}, self.scene), actor_cache_key({}, narration))
        self.assertEqual(resolve_scene_characters({}, {**self.scene, "shot_type": "macro_object_only"}), [])

    def test_voice_envelope_and_delayed_listener(self):
        from stickman_animator import _speech_levels, _reaction_timing, _find_reaction_frame
        from render_short import find_binary
        import wave
        from array import array

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "voice.wav"
            with wave.open(str(path), "wb") as out:
                out.setparams((1, 2, 12000, 0, "NONE", ""))
                out.writeframes(array("h", [0] * 1200 + [6000] * 1200 + [0] * 1200).tobytes())
            levels = _speech_levels(find_binary("ffmpeg"), path, 9, 30, [], 0)
            self.assertEqual(levels[:3], [0] * 3)
            self.assertGreater(levels[4], .5)
            self.assertEqual(levels[6:], [0] * 3)
            offset_levels = _speech_levels(find_binary("ffmpeg"), path, 3, 30, [], 0, voice_offset=.1)
            self.assertGreater(offset_levels[0], .5)
        words = [{"text": "mèo", "startSec": .6, "endSec": .8}]
        reaction = _find_reaction_frame(60, 30, ["mèo"], words, scene_relative=True)
        self.assertEqual(reaction, 18)
        self.assertEqual(_reaction_timing(reaction, 60, 30, True), 23)
        self.assertEqual(_reaction_timing(reaction, 60, 30, False), 18)
        self.assertEqual(_reaction_timing(58, 60, 30, True), 59)

    def test_second_actor_gets_talking_sprite_once_per_scene(self):
        from stickman_animator import render_animated_stickman_clip
        from render_short import find_binary

        with tempfile.TemporaryDirectory() as tmp:
            bg = Path(tmp) / "bg.png"
            Image.new("RGB", (270, 480), "navy").save(bg)
            with patch("stickman_animator.render_stickman_rgba", wraps=render_stickman_rgba) as render, \
                 patch("stickman_lighting.analyze_bg_lighting", wraps=analyze_bg_lighting) as analyze:
                render_animated_stickman_clip(
                    find_binary("ffmpeg"), bg, self.scene, {}, Path(tmp) / "clip.mp4", 12,
                    width=270, height=480, word_timestamps=[{"startSec": 0, "endSec": .4, "text": "Chào"}],
                )
                talkers = [c.args[0]["id"] for c in render.call_args_list if c.kwargs.get("talk_open")]
                self.assertEqual(talkers, ["b"])
                self.assertEqual(analyze.call_count, 1)

    def test_lighting_direction_and_alpha(self):
        bg = Image.new("RGB", (128, 228), "black")
        bg.paste("white", (0, 0, 64, 228))
        left = analyze_bg_lighting(bg)
        right = analyze_bg_lighting(bg.transpose(Image.Transpose.FLIP_LEFT_RIGHT))
        self.assertTrue(left.light_from_left)
        self.assertFalse(right.light_from_left)
        self.assertLess(analyze_bg_lighting(Image.new("RGB", bg.size)).luma, left.luma)
        self.assertGreater(analyze_bg_lighting(Image.new("RGB", bg.size, "white")).luma, left.luma)
        sprite = render_stickman_rgba({"character_archetype": "boss_suit"}, target_height=320)
        lit = apply_character_lighting(sprite, left)
        self.assertEqual(lit.size, sprite.size)
        self.assertEqual(lit.getchannel("A").tobytes(), sprite.getchannel("A").tobytes())
        self.assertNotEqual(lit.tobytes(), apply_character_lighting(sprite, right).tobytes())

    def test_preview_short_frame_and_clashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            bg = Path(tmp) / "bg.png"
            self.scene["subtitle_y_ratio"] = .72
            with patch("stickman_lighting.analyze_bg_lighting", wraps=analyze_bg_lighting) as analyze:
                result = preview_shorts({}, self.scene, bg)
                self.assertEqual(analyze.call_count, 1)
            self.assertFalse(result["has_background"])
            self.assertTrue(result["image"].startswith("data:image/jpeg;base64,"))
            self.assertEqual(result["warnings"], [])
            self.scene["shot_type"] = "close_reaction"
            self.scene["subtitle_y_ratio"] = .56
            self.scene["stickman_overlay"][1]["position"] = "center"
            warnings = preview_shorts({}, self.scene, bg)["warnings"]
            self.assertTrue(any("Phụ đề che thân" in w for w in warnings))
            self.scene["subtitle_y_ratio"] = .65
            warnings = preview_shorts({}, self.scene, bg)["warnings"]
            self.assertTrue(any("Phụ đề che mặt" in w for w in warnings))
            self.assertTrue(any("Hai nhân vật" in w for w in warnings))

    def test_motion_risk_respects_hidden_captions(self):
        from stickman_preview import has_caption_risk

        self.scene.update(motion="zoom_in", subtitle_y_ratio=.53)
        meta = {"words": [{"text": "Xin chào", "startSec": 0, "endSec": .8}], "endSec": 1, "subtitle_y_ratio": .53}
        self.assertTrue(has_caption_risk({}, self.scene, meta))
        self.assertFalse(has_caption_risk({}, self.scene, {**meta, "subtitle_text": ""}))

    def test_skill_routing(self):
        for topic, skill in [
            ("Tại sao soi gương", "psych_explainer"), ("Vụ lừa đảo Deepfake 25 triệu đô", "mystery_case"),
            ("3 lầm tưởng về tiền gửi tiết kiệm", "fast_mythbuster"),
        ]:
            self.assertEqual(select_director_skill(topic)["director_skill"], skill)
            self.assertEqual(resolve_active_skill({"director_skill": skill})["id"], skill)
        self.assertEqual(select_director_skill("Vụ án", director_skill="psych_explainer")["director_skill"],
                         "psych_explainer")
