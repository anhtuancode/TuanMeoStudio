"""Targeted unit tests for Phase 6 A-to-Z Craft Pipeline (zero heavy ML deps, $0)."""
from __future__ import annotations

import json
import math
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from audio_pipeline import align_words_to_speech_envelope
from content_intelligence import (
    apply_beat_micro_modulation,
    extract_fact_ledger,
    select_style_from_script,
    verify_fact_ledger_integrity,
)
from flow_director import build_flow_pro_prompt
from render_short import find_binary
from scene_unit_qa import infer_required_prop_for_scene, verify_and_heal_scene_unit
from youtube_publisher import PublishError, check_qa_gate


def _write_two_burst_wav(path: Path) -> None:
    """Create a 1.2s stereo WAV with 2 speech bursts separated by a 0.25s silence pause."""
    sr = 16000
    n = int(sr * 1.2)
    frames = bytearray()
    for i in range(n):
        t = i / sr
        active = (0.10 <= t <= 0.48) or (0.72 <= t <= 1.10)
        val = int(12000 * math.sin(2.0 * math.pi * 240.0 * t)) if active else 0
        frames += struct.pack("<hh", val, val)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(frames))


class AToZPipelineTests(unittest.TestCase):
    def test_acoustic_envelope_word_aligner(self):
        with tempfile.TemporaryDirectory() as td:
            wav = Path(td) / "speech.wav"
            _write_two_burst_wav(wav)
            aligned = align_words_to_speech_envelope(
                wav,
                find_binary("ffmpeg"),
                "Một hai ba bốn",
                1.2,
            )
            self.assertIsNotNone(aligned)
            assert aligned is not None
            self.assertEqual(len(aligned), 4)
            # First word must start near the first active burst (~0.10s), NOT 0.00s
            self.assertGreaterEqual(aligned[0]["startSec"], 0.08)
            # Strictly monotonic non-overlapping
            for i in range(len(aligned) - 1):
                self.assertLessEqual(aligned[i]["endSec"], aligned[i + 1]["startSec"] + 1e-3)
            # Last word ends inside second burst (<= 1.15s)
            self.assertLessEqual(aligned[-1]["endSec"], 1.15)

    def test_pre_stitch_scene_unit_healer(self):
        sc = {
            "id": "scene_07",
            "shot_type": "medium_scene",
            "visual_action": "Chủ tiệm cầm tờ bản đồ gật gù mắt sáng rực.",
            "required_props": ["folded paper map"],
            "active_speaker_id": "boss_suit",
            "stickman_overlay": [
                {"character_id": "boss_suit", "expression": "bliss_smile", "pose": "standing", "prop": "none"}
            ],
            "narration": "Một hai ba bốn năm sáu bảy tám chín mười mười một mười hai",
            "pause_after_ms": 50,
        }
        res = verify_and_heal_scene_unit(
            sc,
            timing={"duration_ms": 1200, "pause_after_ms": 50},
            is_first=False,
            next_scene={"id": "scene_08"},
        )
        self.assertTrue(res["healed"])
        self.assertEqual(sc["stickman_overlay"][0]["prop"], "blueprint")
        self.assertEqual(sc["subtitle_y_ratio"], 0.735)
        self.assertGreaterEqual(sc["pause_after_ms"], 180)
        self.assertEqual(infer_required_prop_for_scene({"visual_action": "Cầm kính lúp soi"}), "magnifier")

    def test_content_ledger_and_post_analysis_style_router(self):
        ledger = extract_fact_ledger("Hơn 70% con người bị chập mạch 0.1s trong vụ án năm 1954.")
        self.assertIn("70%", ledger["numbers"])
        self.assertIn("0.1s", ledger["numbers"])
        self.assertFalse(ledger["is_long_source"])

        routed_wb = select_style_from_script(
            {
                "title": "Cơ chế não bộ 3 bước của Déjà vu",
                "scenes": [{"narration": "Não bộ chập mạch theo sơ đồ 3 bước", "board_diagram": ["A", "B", "C"]}],
            }
        )
        self.assertEqual(routed_wb["director_skill"], "skill_whiteboard_explainer")
        self.assertEqual(routed_wb["edit_style"], "science_explainer")

        routed_mys = select_style_from_script(
            {
                "title": "Vụ án làng ảo Agloe bị kiện ra tòa",
                "scenes": [{"narration": "Đối thủ bị kiện ra tòa vì bẫy kẻ trộm"}],
            }
        )
        self.assertEqual(routed_mys["director_skill"], "mystery_case")
        self.assertEqual(routed_mys["edit_style"], "mystery_thriller")

        proj = {
            "scenes": [
                {"id": "scene_01", "location_id": "courtroom", "shot_type": "medium_scene"},
                {"id": "scene_02", "location_id": "store", "shot_type": "medium_scene"},
                {"id": "scene_03", "location_id": "courtroom", "shot_type": "medium_scene", "beat": "loop_ending", "motion": "static"},
            ]
        }
        apply_beat_micro_modulation(proj)
        self.assertEqual(proj["scenes"][2]["reuse_bg_from"], "scene_01")
        self.assertEqual(proj["scenes"][2]["motion"], "zoom_out")

        bad = verify_fact_ledger_integrity(
            ledger,
            [{"id": "scene_01", "narration": "Gần 70% người tin", "subtitle_text": "HƠN 70% NGƯỜI TIN"}],
        )
        self.assertFalse(bad["passed"])

    def test_google_flow_5_part_prompt_modes(self):
        sc = {
            "beat": "twist",
            "motion": "punch_in",
            "scene_mood_light": "warm_indoor",
            "required_props": ["paper map", "wooden cabin"],
            "image_prompt_context": {"description": "Paper map on a wooden desk popping into a small cabin"},
        }
        full_p = build_flow_pro_prompt(sc, mode="full_scene", duration_sec=3.4)
        bg_p = build_flow_pro_prompt(sc, mode="bg_only", duration_sec=3.4)
        self.assertIn("1) FIRST-FRAME LOCK:", full_p)
        self.assertIn("0.0s–1.6s", full_p)
        self.assertIn("NO realistic human fingers", full_p)
        self.assertIn("EMPTY BACKGROUND STAGE ONLY", bg_p)

    def test_release_gate_blocks_low_creative_score_unless_overridden(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = Path(td)
            qa_dir = pdir / ".build_tmp" / "vi"
            qa_dir.mkdir(parents=True)
            (qa_dir / "qa_report.json").write_text(
                json.dumps(
                    {
                        "status": "passed",
                        "video_sha256": "abc",
                        "release_gate": {
                            "passed": False,
                            "creative_score": 72,
                            "weakest_scene_score": 60,
                            "reasons": ["creative_score:72<85"],
                        },
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(PublishError):
                check_qa_gate(pdir, allow_qa_override=False, lang="vi", video_sha256="abc")
            # Explicit human override still allowed
            check_qa_gate(pdir, allow_qa_override=True, lang="vi", video_sha256="abc")


if __name__ == "__main__":
    unittest.main()
