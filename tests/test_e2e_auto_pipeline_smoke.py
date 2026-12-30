"""Offline End-to-End smoke test: 2-scene project -> render_short -> QA passed -> offline SEO -> mock YouTube upload."""
from __future__ import annotations

import json
import math
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT))

from render_short import render_project
from seo_generator import generate_seo
from youtube_publisher import compute_idempotency_key, encrypt_token, get_or_create_secret_key, upload_video


def _write_tone_wav(path: Path, duration_sec: float = 1.2, freq: float = 260.0, sr: int = 48000) -> None:
    n = int(sr * duration_sec)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n):
            # Synthetic voice fixture with changing pitch and amplitude. A steady tone is a QA failure.
            t = i / sr
            pitch = freq * t + 2 * math.sin(2 * math.pi * 3 * t)
            v = int((.25 + .10 * math.sin(2 * math.pi * 5 * t)) * math.sin(2 * math.pi * pitch) * 32767)
            frames += struct.pack("<hh", v, v)
        wf.writeframes(bytes(frames))


class TestE2EAutoPipelineSmoke(unittest.TestCase):
    def test_full_offline_pipeline_render_qa_seo_mock_upload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp) / "smoke_proj"
            scenes_dir = pdir / "scenes"
            audio_dir = pdir / "audio"
            scenes_dir.mkdir(parents=True)
            audio_dir.mkdir(parents=True)

            # 2 bright synthetic 1080x1920 PNG scenes + 2 valid 48kHz audio files (zero network/TTS cost)
            Image.new("RGB", (1080, 1920), (56, 189, 248)).save(scenes_dir / "scene_01.png", "PNG")
            Image.new("RGB", (1080, 1920), (249, 115, 22)).save(scenes_dir / "scene_02.png", "PNG")
            _write_tone_wav(audio_dir / "s1.wav", 1.2, 240.0)
            _write_tone_wav(audio_dir / "s2.wav", 1.2, 320.0)

            proj_path = pdir / "project.json"
            proj_data = {
                "engine": "media",
                "style_ref": "tech_minimal",
                "meta": {"title": "Smoke Test Shorts", "language": "vi", "voice": "vieneu:Thiện Minh", "voiceRate": "+0%"},
                "audio": {},
                "pipeline": {"budget": {"max_project_cost": 0.0}},
                "scenes": [
                    {
                        "id": "scene_01",
                        "phase": "hook",
                        "narration": "Một câu mở đầu cực ngắn kiểm tra pipeline.",
                        "audio": "s1.wav",
                        "subtitle_text": "KIỂM TRA PIPELINE",
                        "highlight_words": ["PIPELINE"],
                        "motion": "zoom_in",
                        "transition": "cut",
                    },
                    {
                        "id": "scene_02",
                        "phase": "twist",
                        "narration": "Kết thúc sạch sẽ không lỗi đồng bộ.",
                        "audio": "s2.wav",
                        "subtitle_text": "KHÔNG LỖI ĐỒNG BỘ",
                        "highlight_words": ["ĐỒNG BỘ"],
                        "motion": "zoom_out",
                        "transition": "cut",
                    },
                ],
            }
            proj_path.write_text(json.dumps(proj_data, ensure_ascii=False, indent=2), encoding="utf-8")

            # 1. Render + Auto-QA using the local synthetic WAV fixtures (no HF/TTS network call)
            def _fake_voice(scene, idx, work_dir, ffmpeg_bin, voice, rate, **_kwargs):
                wav = audio_dir / scene["audio"]
                tokens = scene["narration"].split()
                step = 1.2 / len(tokens)
                return wav, [{"text": w, "startSec": step * i, "endSec": step * (i + 1)} for i, w in enumerate(tokens)]

            with patch("render_short.prepare_scene_voice", side_effect=_fake_voice):
                out_mp4 = render_project(proj_path, lang="vi")
            self.assertTrue(out_mp4.is_file())
            qa_path = pdir / ".build_tmp" / "vi" / "qa_report.json"
            self.assertTrue(qa_path.is_file())
            qa = json.loads(qa_path.read_text(encoding="utf-8"))
            self.assertEqual(qa["status"], "passed")

            # 2. Offline SEO fallback
            seo = generate_seo(
                proj_path,
                llm_fn=lambda _p, _s: (_ for _ in ()).throw(RuntimeError("429 simulated")),
                lang="vi",
            )
            self.assertEqual(seo["seo_source"], "offline_fallback")
            self.assertIn("#shorts", seo["description"].lower())

            # 3. Mock YouTube Upload verifying metadata, file & idempotency key
            yt = MagicMock()
            req = MagicMock()
            req.next_chunk.return_value = (None, {"id": "yt_smoke_001"})
            yt.videos.return_value.insert.return_value = req
            db = MagicMock()
            db.find_uploaded_by_idempotency.return_value = None
            db.get_channel_quota_used.return_value = 0

            key = get_or_create_secret_key()
            expected_idem = compute_idempotency_key(out_mp4, "UC_SMOKE")
            res = upload_video(
                project_dir=pdir,
                channel={"id": "UC_SMOKE", "encrypted_token": encrypt_token({"token": "ok", "scopes": []}, key), "is_verified_audit": False},
                db=db,
                title=seo["selected_title"],
                description=seo["description"],
                tags=seo["tags"],
                lang="vi",
                secret_key=key,
                youtube_client_factory=lambda _td: (yt, None),
            )
            self.assertFalse(res["duplicate"])
            self.assertEqual(res["youtube_video_id"], "yt_smoke_001")
            self.assertEqual(res["idempotency_key"], expected_idem)


if __name__ == "__main__":
    unittest.main()
