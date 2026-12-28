"""Unit and FFmpeg integration tests for Vietnamese-only pipeline and Schedule Presets."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from audio_pipeline import resolve_timeline
from localization import (
    DEFAULT_VOICES,
    DEFAULT_VOICE_RATE,
    SUPPORTED_LANGS,
    ensure_localizations,
    output_paths,
    resolve_localized_project,
    sync_scenes_text,
    validate_lang,
)
from render_short import find_binary, render_project
from schedule_presets import (
    check_spacing_warning,
    compute_next_preset_slot,
    list_schedule_presets,
)


class TestLocalizationAndPresets(unittest.TestCase):
    def test_schema_vi_only_backward_compat_and_sync_scenes_text(self):
        self.assertEqual(SUPPORTED_LANGS, ("vi",))
        self.assertEqual(list(DEFAULT_VOICES.keys()), ["vi"])
        self.assertEqual(DEFAULT_VOICES["vi"], "vieneu:Hải Đăng")
        vieneu_proj = {
            "meta": {"title": "VieNeu Story", "voice": "vieneu:Adam bựa"},
            "scenes": [{"id": "scene_01", "narration": "Xin chào."}],
        }
        ensure_localizations(vieneu_proj)
        self.assertEqual(vieneu_proj["localizations"]["vi"]["voice"], "vieneu:Adam bựa")
        self.assertEqual(resolve_localized_project(vieneu_proj, "vi")["meta"]["voice"], "vieneu:Adam bựa")
        with self.assertRaises(ValueError):
            validate_lang("en")
        with self.assertRaises(ValueError):
            validate_lang("all")

        legacy = {
            "meta": {"title": "Old Story", "voice": "vi-VN-NamMinhNeural"},
            "scenes": [
                {"id": "scene_01", "narration": "Xin chào mọi người."},
                {"id": "scene_02", "narration": "Bí mật bắt đầu."},
            ],
        }
        self.assertIs(resolve_localized_project(legacy, None), legacy)
        self.assertEqual(output_paths(Path("/tmp/p"), None)["video"], Path("/tmp/p/output.mp4"))

        ensure_localizations(legacy)
        self.assertIn("vi", legacy["localizations"])
        self.assertNotIn("en", legacy["localizations"])
        self.assertTrue(legacy["localizations"]["vi"]["enabled"])
        self.assertEqual(legacy["localizations"]["vi"]["voice"], "vi-VN-NamMinhNeural")
        self.assertEqual(legacy["localizations"]["vi"]["voiceRate"], DEFAULT_VOICE_RATE)
        self.assertEqual(
            legacy["localizations"]["vi"]["metadata"]["timezone"],
            "Asia/Ho_Chi_Minh",
        )

        # Simulate deleting scene_02, reordering scene_01, and adding scene_03
        legacy["scenes"] = [
            {"id": "scene_03", "narration": "Cảnh mới."},
            {"id": "scene_01", "narration": "Xin chào mọi người."},
        ]
        sync_scenes_text(legacy)
        self.assertEqual(list(legacy["localizations"]["vi"]["scenes_text"].keys()), ["scene_03", "scene_01"])
        self.assertNotIn("scene_02", legacy["localizations"]["vi"]["scenes_text"])

    def test_custom_subtitle_text_proportional_timing(self):
        with tempfile.TemporaryDirectory() as d, patch(
            "render_short.prepare_scene_voice",
            return_value=(Path("voice.mp3"), [{"text": "spoken", "startSec": 0.0, "endSec": 1.0}]),
        ), patch("render_short.get_duration", return_value=2.0):
            tl, _ = resolve_timeline(
                {
                    "scenes": [
                        {
                            "id": "s1",
                            "narration": "lời thoại gốc",
                            "subtitle_text": "PHỤ ĐỀ NGẮN",
                        }
                    ]
                },
                Path(d),
                "ffmpeg",
                "ffprobe",
            )
            words = [w["text"] for w in tl["scenes"][0]["word_timestamps"]]
            self.assertEqual(words, ["PHỤ", "ĐỀ", "NGẮN"])

    def test_golden_hour_presets_vi_only_and_spacing_guardrail(self):
        presets = list_schedule_presets(now_utc=datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc))
        ids = [p["id"] for p in presets]
        self.assertEqual(ids, ["vn_tech", "vn_roblox"])
        self.assertNotIn("en_us", ids)
        for p in presets:
            self.assertEqual(p["timezone"], "Asia/Ho_Chi_Minh")
            self.assertNotIn("scheduled_at_us_east", p)

        primary_only = list_schedule_presets(
            now_utc=datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc),
            include_secondary=False,
        )
        self.assertEqual([p["id"] for p in primary_only], ["vn_tech"])
        self.assertFalse(primary_only[0]["is_secondary"])

        # At 20:30 GMT+7 (13:30 UTC), vn_tech (20:00) moves to tomorrow
        now_vn_late = datetime(2026, 12, 20, 13, 30, tzinfo=timezone.utc)
        vn_tech = compute_next_preset_slot("vn_tech", now_utc=now_vn_late)
        self.assertTrue(vn_tech["scheduled_at_vn"].startswith("2026-12-21T20:00"))
        vn_roblox = compute_next_preset_slot("vn_roblox", now_utc=now_vn_late)
        self.assertTrue(vn_roblox["is_secondary"])
        self.assertEqual(vn_roblox["max_time"], "22:00")
        self.assertTrue(vn_roblox["scheduled_at_vn"].startswith("2026-12-21T19:45"))

        # Spacing Guardrail: warn when < 4h apart, silent when >= 4h
        existing = [
            {
                "id": "s1",
                "channel_id": "UC1",
                "title": "Existing",
                "status": "QUEUED",
                "scheduled_at": "2026-12-21T13:00:00+00:00",
            }
        ]
        self.assertIsNotNone(check_spacing_warning(existing, "UC1", "2026-12-21T15:30:00+00:00"))
        self.assertIsNone(check_spacing_warning(existing, "UC1", "2026-12-21T18:00:00+00:00"))

    def test_vi_only_ffmpeg_render_and_isolation(self):
        ff = find_binary("ffmpeg")
        ffprobe = find_binary("ffprobe")
        with tempfile.TemporaryDirectory() as d:
            proj_dir = Path(d)
            scenes_dir = proj_dir / "scenes"
            scenes_dir.mkdir()
            for idx, col in enumerate(("red", "blue"), 1):
                subprocess.run(
                    [ff, "-v", "error", "-f", "lavfi", "-i", f"color=c={col}:s=180x320", "-frames:v", "1", str(scenes_dir / f"scene_{idx:02d}.png")],
                    check=True,
                )
            proj_json = proj_dir / "project.json"
            proj_json.write_text(
                json.dumps(
                    {
                        "engine": "media",
                        "meta": {"title": "VI Only Test", "language": "vi", "voice": "vi-VN-NamMinhNeural"},
                        "audio": {"bgm_intro": None, "bgm_twist": None},
                        "scenes": [
                            {"id": "scene_01", "motion": "zoom_in", "narration": "Xin chào bạn."},
                            {"id": "scene_02", "motion": "pan_left", "narration": "Hẹn gặp lại."},
                        ],
                        "localizations": {
                            "vi": {
                                "enabled": True,
                                "voice": "vi-VN-NamMinhNeural",
                                "voiceRate": "+12%",
                                "scenes_text": {
                                    "scene_01": {"narration": "Xin chào bạn."},
                                    "scene_02": {"narration": "Hẹn gặp lại."},
                                },
                            }
                        },
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            async def fake_tts(text, voice, rate, out_mp3):
                dur = 0.7
                subprocess.run(
                    [ff, "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=440:duration={dur}", "-ar", "44100", "-ac", "2", str(out_mp3)],
                    check=True,
                )
                return [{"text": text.split()[0], "startSec": 0.0, "endSec": dur * 0.5}]

            with patch("render_short.synthesize_tts", side_effect=fake_tts):
                out_vi = render_project(proj_json, lang="vi")

            self.assertEqual(out_vi.name, "output_vi.mp4")
            self.assertFalse((proj_dir / "output_en.mp4").exists())
            self.assertTrue((proj_dir / ".build_tmp" / "vi" / "subtitles.ass").is_file())
            self.assertTrue((proj_dir / ".build_tmp" / "vi" / "subtitles.srt").is_file())
            self.assertTrue((proj_dir / ".build_tmp" / "vi" / "qa_report.json").is_file())
            dur_vi = float(
                subprocess.check_output(
                    [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(out_vi)],
                    text=True,
                ).strip()
            )
            # 0.7s + 0.7s + auto non-loop ending (+70ms safety tail + 450ms pause) ~= 1.92s (allow minor trim)
            self.assertAlmostEqual(dur_vi, 1.92, delta=0.30)

    def test_ass_phrase_highlights_margin_and_orphan_merge(self):
        from render_short import generate_ass_subtitles, generate_srt_subtitles

        with tempfile.TemporaryDirectory() as d:
            ass_p = Path(d) / "subtitles.ass"
            srt_p = Path(d) / "subtitles.srt"
            words = [
                {"text": "AI", "startSec": 0.0, "endSec": 0.2},
                {"text": "đã", "startSec": 0.2, "endSec": 0.35},
                {"text": "giải", "startSec": 0.35, "endSec": 0.55},
                {"text": "mã", "startSec": 0.55, "endSec": 0.75},
                {"text": "được", "startSec": 0.75, "endSec": 0.95},
                {"text": "giấc", "startSec": 0.95, "endSec": 1.15},
                {"text": "mơ", "startSec": 1.15, "endSec": 1.35},
                {"text": "mờ", "startSec": 1.35, "endSec": 1.38},
            ]
            scenes_meta = [
                {
                    "id": "scene_01",
                    "phase": "tension",
                    "highlight_words": {"giải mã": "#FFD020", "giấc mơ": "#20E0FF"},
                    "words": words,
                    "endSec": 1.4,
                }
            ]
            generate_ass_subtitles(scenes_meta, ass_p)
            generate_srt_subtitles(scenes_meta, srt_p)

            ass_txt = ass_p.read_text(encoding="utf-8-sig")
            srt_txt = srt_p.read_text(encoding="utf-8")
            self.assertIn(",360,1", ass_txt)
            self.assertIn("GIẢI", ass_txt)
            self.assertIn("MÃ", ass_txt)
            self.assertIn("GIẤC", ass_txt)
            self.assertIn("MƠ", ass_txt)
            self.assertIn("mờ", srt_txt)
            self.assertTrue(any("GIẢI" in ln and "MÃ" in ln for ln in ass_txt.splitlines()))
            self.assertTrue(any("GIẤC" in ln and "MƠ" in ln for ln in ass_txt.splitlines()))


if __name__ == "__main__":
    unittest.main()
