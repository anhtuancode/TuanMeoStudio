import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"engine"))
from audio_pipeline import resolve_timeline
from render_short import _scene_sfx, _sub_image_frames


class AudioTests(unittest.TestCase):
    def test_sentence_delivery_and_pause_update_voice_cache_and_sfx(self):
        import subprocess
        from audio_pipeline import voice_plan
        from render_short import find_binary, prepare_scene_voice, get_duration

        scene = {"id": "s1", "narration": "Vì sao? Hóa ra có quà!", "voice_direction": {
            "emphasis": "có quà", "pause_before_ms": 250}}
        plan = voice_plan(scene)
        self.assertEqual([s["emotion"] for s in plan], ["curious", "surprised", "surprised"])
        self.assertEqual([s["pause_ms"] for s in plan], [200, 250, 0])
        ff = find_binary("ffmpeg")
        async def fake_tts(text, voice, rate, out_mp3, **kwargs):
            subprocess.run([ff, "-v", "error", "-y", "-f", "lavfi", "-i",
                            "sine=frequency=480:duration=1.8", str(out_mp3)], check=True)
            return [{"text": word, "startSec": i*.3, "endSec": (i+1)*.3} for i, word in enumerate(text.split())]

        with tempfile.TemporaryDirectory() as d, patch("render_short.synthesize_tts", side_effect=fake_tts) as mock:
            args = (scene, 0, Path(d), ff, "vi-VN-NamMinhNeural", "+0%")
            path, words = prepare_scene_voice(*args)
            self.assertAlmostEqual(words[4]["startSec"] - words[3]["endSec"], .25, places=3)
            self.assertTrue(words[3]["chunk_break"])
            self.assertAlmostEqual(get_duration(find_binary("ffprobe"), path), words[-1]["endSec"], delta=.15)
            self.assertEqual(prepare_scene_voice(*args)[1], words)
            self.assertEqual(mock.call_count, 1)
            scene["voice_direction"]["pause_before_ms"] = 100
            _, updated = prepare_scene_voice(*args)
            self.assertEqual(mock.call_count, 2)
            self.assertAlmostEqual(updated[4]["startSec"] - updated[3]["endSec"], .1, places=3)

    def test_foley_prefers_spoken_action(self):
        from sfx_catalog import foley_anchor
        words = [{"text": "Tôi", "startSec": 0}, {"text": "bấm", "startSec": .4}, {"text": "nút", "startSec": .7}]
        self.assertEqual(foley_anchor("ui_click", words), .4)
        self.assertIsNone(foley_anchor("paper_flip", words))

    def test_legacy_beat_uses_speech_phrase_once_even_with_rewritten_caption(self):
        timing = {"id": "s2", "startSec": 3.0, "endSec": 6.0,
                  "speech_words": [{"text": "Bật", "startSec": .2}, {"text": "MÍ!", "startSec": .6}],
                  "word_timestamps": [{"text": "Khác", "startSec": 3.0}]}
        scene = {"sfx": "pop", "sfx_cues": [
            {"type": "beat", "sfx": "pop", "anchor_word": "bật mí"},
            {"type": "beat", "sfx": "hit", "anchor_word": "m"},
            {"type": "entry", "sfx": "click", "offset_sec": 1.2},
        ]}
        with patch("render_short.resolve_audio_file", side_effect=lambda _, name: Path(name)):
            events, beat = _scene_sfx(Path("."), scene, timing)
        self.assertEqual(events, [(Path("pop"), 3.2, .6), (Path("click"), 4.2, .7)])
        self.assertEqual(beat, 3.2)
        self.assertEqual(timing["missing_sfx_anchors"], ["m"])

    def test_sub_images_follow_speech_and_keep_transition_tail(self):
        timing = {"id": "s2", "start_frame": 90, "end_frame": 180, "speech_words": [
            {"text": "Một,", "startSec": .1}, {"text": "hai", "startSec": .8},
            {"text": "và", "startSec": 1.1}, {"text": "ba", "startSec": 2.2},
        ]}
        self.assertEqual(_sub_image_frames(timing, 3, 96), [24, 42, 30])
        timing["speech_words"] = []
        self.assertEqual(_sub_image_frames(timing, 3, 96), [30, 30, 36])

    def test_speech_is_independent_of_caption_and_keeps_phrase_boundaries(self):
        words = [{"text": "Một", "startSec": .15, "endSec": .3}, {"text": "hai", "startSec": .55, "endSec": .8}]
        scene = {"narration": "Một hai", "subtitle_text": "Một | hai", "active_speaker_id": "b",
                 "stickman_overlay": [{"character_id": "a"}, {"character_id": "b", "voice": "vieneu:Trúc Ly"}]}
        with tempfile.TemporaryDirectory() as d, patch("render_short.prepare_scene_voice", return_value=(Path("v.mp3"), words)) as voice, patch("render_short.get_duration", return_value=1.25):
            timeline, _ = resolve_timeline({"scenes": [scene, {**scene, "subtitle_text": "Hai!"}]}, Path(d), "ffmpeg", "ffprobe")
            first, second = timeline["scenes"]
            self.assertEqual(voice.call_args.args[4], "vieneu:Trúc Ly")
            self.assertEqual(first["speech_words"], second["speech_words"])
            self.assertEqual(first["word_timestamps"][0]["endSec"], .3)
            self.assertTrue(first["word_timestamps"][0]["chunk_break"])
            self.assertEqual(second["word_timestamps"][0]["text"], "Hai!")
            self.assertEqual(second["speech_words"][0]["text"], "Một")
            self.assertLess(second["word_timestamps"][0]["endSec"], second["endSec"])

    def test_preview_only_selected_scene_without_overwriting_timeline(self):
        with tempfile.TemporaryDirectory() as d, patch("render_short.prepare_scene_voice", return_value=(Path("voice.mp3"), [])) as voice, patch("render_short.get_duration", return_value=1.0):
            path = Path(d) / "resolved_timeline.json"
            path.write_text("original")
            timeline, _ = resolve_timeline({"scenes": [{"id": "a"}, {"id": "b"}]}, Path(d), "ffmpeg", "ffprobe", preview_index=1)
            self.assertEqual(voice.call_count, 1)
            self.assertEqual(voice.call_args.args[1], 1)
            self.assertEqual(timeline["scenes"][0]["id"], "b")
            self.assertEqual(path.read_text(), "original")

    def test_cumulative_frames(self):
        with tempfile.TemporaryDirectory() as d, patch("render_short.prepare_scene_voice",return_value=(Path("voice.mp3"),[])) as voice, patch("render_short.get_duration",return_value=.317):
            timeline,files=resolve_timeline({"scenes":[{"id":f"s{i}","narration":"hello"} for i in range(10)]},Path(d),"ffmpeg","ffprobe")
            self.assertEqual(voice.call_count,10)
            self.assertEqual(timeline["total_frames"],95)
            self.assertEqual(len(files),10)
            self.assertTrue((Path(d)/"resolved_timeline.json").exists())

    def test_vietnamese_voice_fallback_switches_whole_video_consistently(self):
        class ConnectionClosedBeforeAudio(RuntimeError):
            pass

        calls = []

        def fake_voice(scene, idx, work_dir, ffmpeg, voice, rate, **_kwargs):
            calls.append((idx, voice))
            if voice == "vi-VN-NamMinhNeural" and idx == 1:
                raise ConnectionClosedBeforeAudio("1006")
            return Path(f"voice_{idx}.mp3"), []

        with tempfile.TemporaryDirectory() as d, patch("render_short.prepare_scene_voice", side_effect=fake_voice), patch("render_short.get_duration", return_value=0.5):
            timeline, files = resolve_timeline(
                {"meta": {"voice": "vi-VN-NamMinhNeural"}, "scenes": [{"id": "s1", "narration": "a"}, {"id": "s2", "narration": "b"}]},
                Path(d),
                "ffmpeg",
                "ffprobe",
            )
            self.assertEqual(len(files), 2)
            self.assertEqual(len(timeline["scenes"]), 2)
            # Scene 0 failed after switching -> restarted cleanly from index 0 with HoaiMyNeural
            self.assertEqual(calls, [(0, "vi-VN-NamMinhNeural"), (1, "vi-VN-NamMinhNeural"), (0, "vi-VN-HoaiMyNeural"), (1, "vi-VN-HoaiMyNeural")])
