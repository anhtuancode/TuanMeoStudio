"""Targeted unit tests for Threads + Gameplay card renderer & API routes ($0 offline)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT))

from threads_renderer import render_threads_card_png


class TestThreadsRenderer(unittest.TestCase):
    def test_dark_and_light_cards_render_clean_rgba(self) -> None:
        sample = {
            "type": "post",
            "handle": "@nguoila_01",
            "avatar_color": "#38BDF8",
            "text": "Đi phỏng vấn gặp câu hỏi: 'Lương cũ em bao nhiêu?' — trả lời sao cho khéo?",
            "likes": "4.2K",
            "comments": "318",
        }
        dark = render_threads_card_png(sample, theme="dark", card_width=880)
        light = render_threads_card_png({**sample, "type": "reply"}, theme="light", card_width=880)
        self.assertEqual(dark.mode, "RGBA")
        self.assertEqual(light.mode, "RGBA")
        self.assertGreater(dark.width, 880)
        self.assertGreater(dark.height, 220)
        self.assertGreater(light.height, 180)

    def test_cta_card_without_footer(self) -> None:
        cta = render_threads_card_png(
            {"type": "cta", "handle": "@nguoiquegiaima", "text": "Còn bạn thì sao? Comment nhé!"},
            theme="dark",
        )
        self.assertEqual(cta.mode, "RGBA")
        self.assertGreater(cta.height, 160)

    def test_youtube_publisher_falls_back_to_output_mp4(self) -> None:
        import tempfile
        from unittest.mock import MagicMock

        from youtube_publisher import upload_video

        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp)
            # Only output.mp4 exists (no output_vi.mp4)
            (pdir / "output.mp4").write_bytes(b"fake-mp4")
            qa_dir = pdir / ".build_tmp"
            qa_dir.mkdir(parents=True)
            (qa_dir / "qa_report.json").write_text('{"status":"passed"}', encoding="utf-8")

            fake_db = MagicMock()
            fake_db.find_uploaded_by_idempotency.return_value = {"id": "dup_1", "youtube_video_id": "yt_123"}
            res = upload_video(
                project_dir=pdir,
                channel={"id": "UC123", "encrypted_token": "x", "is_verified_audit": False},
                db=fake_db,
                title="Test fallback",
                description="",
                tags=[],
                lang="vi",
            )
            self.assertTrue(res["duplicate"])
            self.assertEqual(res["youtube_video_id"], "yt_123")


if __name__ == "__main__":
    unittest.main()
