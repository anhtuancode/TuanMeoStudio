"""Unit tests for Phase 1: config/voice.md loader, hook_linter, title_linter, and SEO integration."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from hook_linter import pick_best_hook, score_hook
from phase2_common import load_voice_profile
from seo_generator import build_offline_seo_fallback, generate_seo, normalize_seo
from title_linter import lint_packaging


class TestHookTitleLinter(unittest.TestCase):
    def test_voice_profile_exists_and_loads_safely(self):
        profile = load_voice_profile()
        self.assertIn("Người Que Giải Mã", profile)
        self.assertIn("Thiện Minh", profile)
        self.assertIn("Chào mừng", profile)

    def test_cliche_greeting_hook_scores_low_and_fails(self):
        res = score_hook("Chào mừng các bạn quay trở lại với kênh của mình, hôm nay chúng ta sẽ cùng tìm hiểu về AI nhé!")
        self.assertFalse(res["passed"])
        self.assertLess(res["score"], 55)
        self.assertTrue(any("sáo rỗng" in i for i in res["issues"]))

    def test_paradox_with_concrete_number_scores_high_and_passes(self):
        res = score_hook("Không hack code, gã này gửi hóa đơn giả lừa Google 121 triệu đô!")
        self.assertTrue(res["passed"])
        self.assertGreaterEqual(res["score"], 85)
        self.assertEqual(res["issues"], [])

    def test_too_long_hook_gets_penalized(self):
        long_hook = " ".join(["từ"] * 32)
        res = score_hook(long_hook)
        self.assertFalse(res["passed"])
        self.assertTrue(any("quá dài" in i for i in res["issues"]))

    def test_too_short_hook_gets_penalized(self):
        res = score_hook("Chào bạn")
        self.assertFalse(res["passed"])
        self.assertLess(res["score"], 50)

    def test_pick_best_hook_selects_highest_scoring_candidate(self):
        candidates = [
            "Xin chào các bạn hôm nay mình kể chuyện.",
            "Chuyện hay lắm xem đi nhé!",
            "Chỉ mất một nước cờ, AI AlphaGo khiến nhà vô địch thế giới rời bàn cờ!",
        ]
        picked = pick_best_hook(candidates)
        self.assertTrue(picked["best"]["passed"])
        self.assertIn("AlphaGo", picked["best"]["hook"])
        self.assertEqual(len(picked["candidates"]), 3)

    def test_title_linter_flags_mobile_truncation_and_trims_cleanly(self):
        long_title = "Tòa nhà 200 triệu bảng ở trung tâm London đã bắn tia nắng làm chảy nhựa cả siêu xe hạng sang #Shorts"
        res = lint_packaging(long_title)
        self.assertFalse(res["passed"])
        self.assertGreater(res["main_len"], 60)
        self.assertTrue(any("60" in i for i in res["issues"]))
        self.assertIn("#Shorts", res["suggested_title"])
        suggested_main = res["suggested_title"].replace("#Shorts", "").strip()
        self.assertLessEqual(len(suggested_main), 60)

    def test_title_linter_flags_overlap_with_first_line_and_thumb(self):
        scene1 = "Anh kỹ sư mua sạch mười hai nghìn hộp bánh bay miễn phí"
        dup_title = "Anh kỹ sư mua sạch mười hai nghìn hộp bánh bay miễn phí"
        res = lint_packaging(dup_title, first_line=scene1)
        self.assertFalse(res["passed"])
        self.assertTrue(any("lặp" in i and "cảnh 1" in i for i in res["issues"]))

        res_thumb = lint_packaging("Bí mật hóa đơn 121 triệu đô", thumb_text="Hóa đơn 121 triệu đô")
        self.assertFalse(res_thumb["passed"])
        self.assertTrue(any("thumbnail" in i for i in res_thumb["issues"]))

    def test_title_linter_flags_placeholder_and_vague_titles(self):
        res = lint_packaging("TODO {{ten_video}} xem ngay")
        self.assertFalse(res["passed"])
        self.assertTrue(any("placeholder" in i for i in res["issues"]))

        vague = lint_packaging("Sự thật bất ngờ!")
        self.assertFalse(vague["passed"])
        self.assertTrue(any("mơ hồ" in i for i in vague["issues"]))

    def test_offline_seo_fallback_passes_through_title_linter(self):
        scenes = [
            {"id": "scene_01", "phase": "hook", "narration": "Chỉ một tờ hóa đơn giả đã rút sạch hai mươi lăm triệu đô từ ngân hàng!"}
        ]
        raw = build_offline_seo_fallback(scenes, "Vụ lừa đảo hóa đơn giả tại ngân hàng lớn nhất năm khiến cả giới tài chính bàng hoàng")
        seo = normalize_seo(raw, scenes, "Vụ lừa đảo hóa đơn giả")
        self.assertIn("packaging_lint", seo)
        self.assertLessEqual(len(seo["selected_title"]), 60)

        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp) / "seo_lint_proj"
            (pdir / "scenes").mkdir(parents=True)
            proj = pdir / "project.json"
            proj.write_text(
                json.dumps({"meta": {"title": "Hóa đơn giả 121 triệu đô", "language": "vi"}, "scenes": scenes}, ensure_ascii=False),
                encoding="utf-8",
            )
            out = generate_seo(
                proj,
                llm_fn=lambda _p, _s: (_ for _ in ()).throw(RuntimeError("429")),
                lang="vi",
            )
            self.assertEqual(out["seo_source"], "offline_fallback")
            self.assertIn("packaging_lint", out)
            self.assertLessEqual(len(out["selected_title"]), 60)


if __name__ == "__main__":
    unittest.main()
