"""Unit tests for the 2-gate review workflow: lint-preview, review-state, legacy inference."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from api.app import create_app
from api.db import JobDB
from api.job_manager import JobManager
from api.paths import StudioPaths


class TestReviewWorkflow(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.paths = StudioPaths(Path(self._tmp.name))
        self.paths.projects_dir.mkdir(parents=True, exist_ok=True)
        self.db = JobDB(self.paths.db_path)
        jm = JobManager(db=self.db, paths=self.paths, render_concurrency=1, command_builder=lambda _j: [sys.executable, "-c", "pass"])
        self.app = create_app(paths=self.paths, job_manager=jm)
        self.client = TestClient(self.app)

    def _seed_project(self, slug: str, *, with_image: bool = False, with_output: bool = False, extra: dict | None = None) -> Path:
        pdir = self.paths.projects_dir / slug
        (pdir / "scenes").mkdir(parents=True, exist_ok=True)
        data = {
            "engine": "media",
            "meta": {"title": "Dự án thử nghiệm", "language": "vi", "durationSec": 45},
            "scenes": [
                {"id": "scene_01", "phase": "hook", "narration": "Xin chào các bạn hôm nay chúng ta tìm hiểu về AI."},
                {"id": "scene_02", "phase": "setup", "narration": "Một câu chuyện ngắn gọn."},
            ],
            **(extra or {}),
        }
        (pdir / "project.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        if with_image:
            (pdir / "scenes" / "scene_01.png").write_bytes(b"png")
        if with_output:
            (pdir / "output_vi.mp4").write_bytes(b"mp4")
        return pdir

    def test_preview_hook_uses_saved_candidates_without_editing_project(self):
        from unittest.mock import patch

        root = self._seed_project("compare", extra={"hook_candidates": [{"hook": "Câu hỏi?"}]})
        path = root / "project.json"
        before = path.read_text(encoding="utf-8")
        url = "/api/projects/compare/hooks/preview"
        with patch("render_short.render_project", return_value=root / ".build_tmp/vi/hooks/demo.mp4") as render:
            self.assertEqual(self.client.post(url, json={"hook": "Cũ"}).status_code, 400)
            result = self.client.post(url, json={"hook": "Câu hỏi?"})
            self.assertEqual(result.status_code, 200)
            self.assertTrue(result.json()["preview_url"].endswith("hooks/demo.mp4"))
            render.assert_called_once_with(path, lang="vi", preview_hook="Câu hỏi?")
        self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_lint_preview_returns_hook_title_and_word_budget(self):
        self._seed_project("lint_demo")
        resp = self.client.post(
            "/api/projects/lint_demo/lint-preview",
            json={
                "hook_text": "Không hack code, gã này gửi hóa đơn giả lừa Google 121 triệu đô!",
                "title": "Gương đang lừa mắt bạn mỗi ngày? #Shorts",
                "first_line": "Không hack code, gã này gửi hóa đơn giả lừa Google 121 triệu đô!",
                "total_words": 165,
                "duration_sec": 45,
            },
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertTrue(body["hook_lint"]["passed"])
        self.assertGreaterEqual(body["hook_lint"]["score"], 85)
        self.assertTrue(body["title_lint"]["passed"])
        self.assertIn("min_words", body["word_budget"])
        self.assertIn("max_words", body["word_budget"])

    def test_patch_review_state_updates_hook_score_and_status(self):
        pdir = self._seed_project("patch_demo")
        new_hook = "Tại sao soi gương rõ đẹp, mà mở cam thường chụp phát nhìn như người lạ?"
        resp = self.client.patch(
            "/api/projects/patch_demo/review-state",
            json={
                "review_status": "approved",
                "selected_hook": new_hook,
                "title": "Gương đang lừa mắt bạn? #Shorts",
                "description": "Mô tả mới",
                "first_comment_text": "Bạn thấy mình ổn hơn ở đâu?",
            },
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["review_status"], "approved")
        self.assertEqual(body["project"]["scenes"][0]["narration"], new_hook)
        self.assertEqual(body["project"]["generation_meta"]["hook_score"]["score"], 100)
        self.assertEqual(body["first_comment_text"], "Bạn thấy mình ổn hơn ở đâu?")

        saved = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["meta"]["title"], "Gương đang lừa mắt bạn? #Shorts")

    def test_hook_updates_linked_subtitles_and_preserves_custom_text(self):
        url = "/api/projects/hooks"
        old = "Con mèo chạy"
        hook = "Mèo đi đâu?"
        pdir = self._seed_project("hooks", extra={"scenes": [
            {"id": "scene_01", "narration": old, "subtitle_text": "Con mèo | chạy", "highlight_words": ["chạy"]}
        ]})
        self.client.patch(url + "/review-state", json={"selected_hook": hook})
        scene = json.loads((pdir / "project.json").read_text(encoding="utf-8"))["scenes"][0]
        self.assertEqual(scene["subtitle_text"], hook)
        self.assertNotIn("chạy", scene["highlight_words"])
        self.client.patch(url + "/scenes/scene_01", json={
            "lang": "vi", "subtitle_text": "Tìm mèo", "highlight_words": ["Tìm"]
        })
        detail = self.client.patch(url + "/review-state", json={"selected_hook": old}).json()
        first = detail["project"]["scenes"][0]
        self.assertEqual(first["subtitle_text"], "Tìm mèo")
        self.assertEqual(first["highlight_words"], ["Tìm"])
        self.assertEqual(detail["localizations"]["vi"]["scenes_text"]["scene_01"]["narration"], old)

    def test_legacy_project_infers_review_status_without_crashing(self):
        self._seed_project("legacy_draft")
        self._seed_project("legacy_imgs", with_image=True)
        self._seed_project("legacy_out", with_image=True, with_output=True)

        self.assertEqual(self.client.get("/api/projects/legacy_draft").json()["review_status"], "draft_script")
        self.assertEqual(self.client.get("/api/projects/legacy_imgs").json()["review_status"], "images_ready")
        self.assertEqual(self.client.get("/api/projects/legacy_out").json()["review_status"], "rendered_review")

        # content_analysis and hook_candidates gracefully default
        body = self.client.get("/api/projects/legacy_draft").json()
        self.assertIn("content_analysis", body)
        self.assertEqual(len(body["hook_candidates"]), 1)

    def test_guided_workflow_resume_and_stale_approval(self):
        from localization import ensure_localizations, render_inputs

        pdir = self._seed_project("guided", with_image=True)
        url = "/api/projects/guided"
        def review(**fields):
            return self.client.patch(url + "/review-state", json=fields)

        self.assertEqual(review(review_status="script_approved", selected_hook="Câu mở đầu mới").status_code, 200)
        self.assertEqual(review(review_status="visual_approved").status_code, 409)
        (pdir / "scenes" / "scene_02.png").write_bytes(b"image")
        self.assertEqual(review(review_status="visual_approved").status_code, 200)
        self.assertEqual(self.client.get(url).json()["review_status"], "visual_approved")
        (pdir / "output_vi.mp4").write_bytes(b"video")
        project = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
        ensure_localizations(project)
        project["review_status"] = "rendered_review"
        project["localizations"]["vi"]["outputs"]["render_inputs"] = render_inputs(project, pdir)
        (pdir / "project.json").write_text(json.dumps(project), encoding="utf-8")
        qa = pdir / ".build_tmp" / "vi" / "qa_report.json"
        qa.parent.mkdir(parents=True)
        qa.write_text(json.dumps({"status": "warning", "video_sha256": "v1"}))
        self.assertEqual(review(review_status="approved", video_sha256="v1").status_code, 409)
        self.assertEqual(review(review_status="approved", video_sha256="v2", accept_warning=True).status_code, 409)
        self.assertEqual(review(review_status="approved", video_sha256="v1", accept_warning=True,
                                description="Mô tả đã duyệt", first_comment_text="Bình luận").status_code, 200)
        detail = self.client.get(url).json()
        self.assertEqual(detail["review_status"], "approved")
        self.assertTrue(detail["approved_qa_warning"])
        self.assertEqual(detail["localizations"]["vi"]["metadata"]["description"], "Mô tả đã duyệt")
        self.assertEqual(detail["first_comment_text"], "Bình luận")
        self.client.patch(url + "/localization", json={"lang": "vi", "voiceRate": "+20%"})
        detail = self.client.get(url).json()
        self.assertTrue(detail["needs_rerender"])
        self.assertNotEqual(detail["review_status"], "approved")
        self.assertEqual(review(review_status="approved", video_sha256="v1", accept_warning=True).status_code, 409)

    def test_invalid_review_status_returns_400(self):
        self._seed_project("bad_status")
        resp = self.client.patch(
            "/api/projects/bad_status/review-state",
            json={"review_status": "not_a_real_status"},
        )
        self.assertEqual(resp.status_code, 400)

    def test_regenerate_hooks_endpoint_persists_scored_candidates_and_clean_title(self):
        from unittest.mock import patch

        pdir = self._seed_project("regen_hooks_demo")
        fake_resp = {
            "hooks": [
                {
                    "narration": "Tại sao càng lớn, cả một năm lại trôi qua nhanh như chớp mắt?",
                    "subtitle_text": "TẠI SAO CÀNG LỚN | MỘT NĂM TRÔI NHANH?",
                },
                {
                    "narration": "Chỉ mất một giây nén ký ức, não đã nuốt trọn năm nay của bạn!",
                    "subtitle_text": "CHỈ 1 GIÂY | NÃO NÉN TRỌN NĂM!",
                },
                {
                    "narration": "Đồng hồ không hề nhanh hơn, thứ đánh lừa bạn chính là bộ não!",
                    "subtitle_text": "ĐỒNG HỒ VẪN VẬY | NÃO ĐANG LỪA BẠN!",
                },
            ],
            "title": "Bí mật khiến một năm trôi nhanh hơn | Người Que Giải Mã",
        }
        with patch("script_generator.gemini_json", return_value=fake_resp) as mock_llm:
            resp = self.client.post("/api/projects/regen_hooks_demo/regenerate-hooks")
        self.assertEqual(resp.status_code, 200)
        mock_llm.assert_called_once()
        body = resp.json()
        self.assertEqual(len(body["hook_candidates"]), 3)
        self.assertTrue(all(c.get("subtitle_text") for c in body["hook_candidates"]))
        self.assertEqual(body["suggested_title"], "Bí mật khiến một năm trôi nhanh hơn")
        self.assertNotIn("|", body["suggested_title"])
        saved = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
        self.assertEqual(len(saved["hook_candidates"]), 3)

    def test_generate_seo_endpoint_applies_template_and_first_comment(self):
        from unittest.mock import patch

        pdir = self._seed_project("seo_endpoint_demo", with_image=False)
        fake_seo = {
            "title_options": ["Bí mật thời gian trôi nhanh", "Vì sao 1 năm qua vèo?", "Não nén ký ức"],
            "description": "Não nén ký ức lặp lại nên cả năm trôi qua cực nhanh!",
            "hashtags": ["#TamLyDoiThuong", "#ThoiGian"],
            "tags": ["tam ly", "thoi gian"],
            "thumbnail_scene_id": "scene_01",
            "pinned_comment": "Với bạn, năm nay trôi nhanh hay chậm?",
        }
        with patch("seo_generator.gemini_json", return_value=fake_seo) as mock_llm:
            resp = self.client.post("/api/projects/seo_endpoint_demo/generate-seo")
        self.assertEqual(resp.status_code, 200)
        mock_llm.assert_called_once()
        body = resp.json()
        desc = body["seo"]["description"]
        self.assertIn("Não nén ký ức lặp lại", desc)
        self.assertIn("Que Xưởng Phim", desc)
        self.assertIn("#Shorts #QueXuongPhim #TamLyDoiThuong #ThoiGian", desc)
        self.assertEqual(len([tok for tok in desc.splitlines()[-1].split() if tok.startswith("#")]), 5)
        self.assertEqual(body["first_comment_text"], "Với bạn, năm nay trôi nhanh hay chậm?")
        saved = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["first_comment_text"], "Với bạn, năm nay trôi nhanh hay chậm?")


if __name__ == "__main__":
    unittest.main()
