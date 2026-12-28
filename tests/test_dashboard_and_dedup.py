"""Unit & API tests for $0 local duplicate detection, channel_goals, and dashboard overview."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from api.app import create_app
from api.db import JobDB
from api.paths import StudioPaths
from content_dedup import (
    check_idea_duplicates,
    normalize_vi_text,
    scan_library_duplicates,
    text_similarity,
)


def _seed_project(
    projects_dir: Path,
    slug: str,
    *,
    title: str,
    style_ref: str = "tech_ai",
    hook: str = "",
    archived: bool = False,
    has_output: bool = False,
    with_images: int = 1,
) -> None:
    pdir = projects_dir / slug
    scenes_dir = pdir / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)
    data = {
        "style_ref": style_ref,
        "meta": {
            "title": title,
            "style": style_ref,
            "archived": archived,
        },
        "scenes": [
            {
                "id": "scene_01",
                "narration": hook or f"Lời mở đầu riêng biệt cho {slug}",
                "image_prompt": "test prompt",
            }
        ],
    }
    (pdir / "project.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    for idx in range(1, with_images + 1):
        (scenes_dir / f"scene_{idx:02d}.png").write_bytes(b"fake-png")
    if has_output:
        (pdir / "output.mp4").write_bytes(b"fake-mp4")


class TestContentDedup(unittest.TestCase):
    def test_normalize_and_similarity(self):
        self.assertEqual(normalize_vi_text("Tủ Đồ Số 404!"), "tu do so 404")
        self.assertEqual(normalize_vi_text("Đường dẫn mới"), "duong dan moi")
        self.assertEqual(text_similarity("Tủ Đồ Số 404", "tu do so 404"), 1.0)
        high = text_similarity(
            "Tủ Đồ Số 404 Tự Mở Lúc Nửa Đêm",
            "Bí ẩn tủ đồ số 404 tự mở lúc nửa đêm",
        )
        low = text_similarity(
            "AI Đã Có Thể Dựng Lại Giấc Mơ",
            "Bí ẩn ba người gác hải đăng biến mất",
        )
        self.assertGreaterEqual(high, 0.70)
        self.assertLess(low, 0.25)

    def test_scan_library_duplicates_hook_and_archived(self):
        fps = [
            {
                "slug": "a",
                "title": "Bí ẩn trường học cũ",
                "hook_text": "Bạn sẽ không tin điều gì xảy ra bên trong căn phòng khóa kín lúc nửa đêm",
                "archived": False,
            },
            {
                "slug": "b",
                "title": "Câu chuyện hành lang tối",
                "hook_text": "Bạn sẽ không tin điều gì xảy ra bên trong căn phòng khóa kín lúc nửa đêm",
                "archived": False,
            },
            {
                "slug": "c",
                "title": "Bí ẩn trường học cũ",
                "hook_text": "Khác hoàn toàn",
                "archived": True,
            },
        ]
        res = scan_library_duplicates(fps)
        self.assertEqual(res["pair_count"], 1)
        self.assertEqual(res["pairs"][0]["match_type"], "hook")
        self.assertEqual(res["pairs"][0]["severity"], "high")
        self.assertNotIn("c", res["by_slug"])

    def test_check_idea_duplicates_projects_and_schedules(self):
        fps = [
            {"slug": "tu_do_404", "title": "Tủ Đồ Số 404 Tự Mở Lúc Nửa Đêm", "hook_text": ""},
            {"slug": "hai_dang", "title": "Bí Ẩn 3 Người Gác Hải Đăng", "hook_text": ""},
        ]
        schedules = [
            {"project_slug": "ai_giac_mo", "title": "AI Đã Có Thể Dựng Lại Giấc Mơ Của Bạn"},
        ]
        hit = check_idea_duplicates("Tủ đồ số 404 tự mở lúc nửa đêm", fps, schedules)
        self.assertTrue(hit["has_high_duplicate"])
        self.assertEqual(hit["matches"][0]["slug"], "tu_do_404")

        hit_sched = check_idea_duplicates("AI đã có thể dựng lại giấc mơ của bạn", fps, schedules)
        self.assertTrue(hit_sched["has_high_duplicate"])
        self.assertEqual(hit_sched["matches"][0]["source"], "youtube")


class TestDashboardAPIAndGoals(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.paths = StudioPaths(root=self.root)
        self.paths.projects_dir.mkdir(parents=True, exist_ok=True)
        self.paths.styles_dir.mkdir(parents=True, exist_ok=True)
        self.app = create_app(paths=self.paths)
        self.db: JobDB = self.app.state.db
        self.client = TestClient(self.app)

    def tearDown(self):
        self.tmp.cleanup()

    def test_retention_import_tracks_uploaded_scenes_and_preserves_valid_report(self):
        _seed_project(self.paths.projects_dir, "demo", title="Demo")
        root = self.paths.projects_dir / "demo"
        timeline = root / ".build_tmp" / "resolved_timeline.json"
        timeline.parent.mkdir()
        timeline.write_text(json.dumps({"fps": 30, "scenes": [
            {"id": "scene_01", "start_frame": 0, "end_frame": 90},
            {"id": "scene_02", "start_frame": 90, "end_frame": 300, "narration": "Kết"},
        ]}), encoding="utf-8")
        schedule = self.db.create_schedule(project_slug="demo", channel_id="UC_MAIN", title="Demo", status="UPLOADED")
        url = "/api/dashboard/retention/" + schedule["id"]

        def upload(data):
            return self.client.post(url, files={"file": ("retention.csv", data.encode(), "text/csv")})

        csv = "Time,Retention\n0,100\n2,70\n4,60\n6,55\n8,53\n10,50"
        self.assertEqual(upload(csv).status_code, 404)
        self.db.update_schedule(schedule["id"], youtube_video_id="vid_demo")
        self.assertIsNone(self.client.get(url).json())
        result = self.client.post(url, files={"file": ("retention.csv", csv.encode(), "text/csv")},
                                  data={"chose_to_view": "74", "views": "345", "shares": "12"})
        self.assertEqual(result.status_code, 200, result.text)
        report = result.json()
        self.assertEqual(report["priority_scene_id"], "scene_01")
        self.assertEqual(report["hook_retention_3s"], 65)
        self.assertEqual(report["metrics"]["chose_to_view"], 74)
        self.assertEqual(report["features"]["scene_count"], 2)
        self.assertEqual(report["quartiles"], [67.5, 57.5, 53.5])
        self.assertEqual(report["scene_breakdown"][1]["retention_start"], 65)
        self.assertFalse(report["estimated"])
        timeline.unlink()
        for invalid in (csv.replace("70", "NaN"), csv.replace("10,50", "9,50"),
                        csv.replace("2,70", "0,70"), csv.replace("Retention", "Views")):
            self.assertEqual(upload(invalid).status_code, 422)
        self.assertEqual(self.client.get(url).json(), report)
        updated = upload("Vị trí (%);Giữ chân (%)\n0;110,5\n25;100\n50;90\n75;80\n100;70")
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["start_pct"], 110.5)
        self.assertEqual(updated.json()["duration_sec"], 10)
        summaries = self.client.get("/api/dashboard/retention").json()
        self.assertEqual(len(summaries), 1)
        self.assertEqual(summaries[0]["end_pct"], 70)
        self.assertEqual(summaries[0]["metrics"]["views"], 345)

    def test_channel_goal_defaults_and_clamping(self):
        g = self.db.get_channel_goal("UC_NONE")
        self.assertEqual(g["target_videos_per_week"], 7)
        self.assertEqual(g["subscriber_goal"], 1000)

        saved = self.db.upsert_channel_goal(
            "UC_DEMO",
            target_videos_per_week=99,
            primary_styles=["tech_ai"],
            subscriber_goal=5,
            views_90d_goal=500,
            notes="Focus tech",
        )
        self.assertEqual(saved["target_videos_per_week"], 21)
        self.assertEqual(saved["subscriber_goal"], 10)
        self.assertEqual(saved["views_90d_goal"], 1000)
        self.assertEqual(saved["primary_styles"], ["tech_ai"])

    def test_dashboard_overview_and_goal_update(self):
        # Seed channel
        ch = self.db.upsert_channel(
            channel_id="UC_MAIN",
            title="Tuấn Mèo AI",
            encrypted_token="dummy",
        )
        # Seed 4 projects: 2 duplicate titles (mystery), 1 public (tech), 1 unscheduled ready (tech)
        _seed_project(
            self.paths.projects_dir,
            "tu_do_404",
            title="Tủ Đồ Số 404 Tự Mở Lúc Nửa Đêm",
            style_ref="mystery_fact",
            has_output=True,
        )
        _seed_project(
            self.paths.projects_dir,
            "tu_do_404_b",
            title="Bí Ẩn Tủ Đồ Số 404 Tự Mở Lúc Nửa Đêm",
            style_ref="mystery_fact",
            has_output=True,
        )
        _seed_project(
            self.paths.projects_dir,
            "ai_giac_mo",
            title="AI Đã Có Thể Dựng Lại Giấc Mơ Của Bạn",
            style_ref="tech_ai",
            has_output=True,
        )
        _seed_project(
            self.paths.projects_dir,
            "ai_meo_hoc",
            title="3 Mẹo Học Nhanh Với Trợ Lý Thông Minh",
            style_ref="tech_ai",
            has_output=True,
        )

        # Schedule private draft & public video
        s1 = self.db.create_schedule(
            project_slug="tu_do_404",
            channel_id=ch["id"],
            title="Tủ Đồ Số 404 Tự Mở Lúc Nửa Đêm",
            status="UPLOADED",
        )
        self.db.update_schedule(s1["id"], youtube_video_id="vid_draft_1", youtube_privacy_status="private")

        s2 = self.db.create_schedule(
            project_slug="ai_giac_mo",
            channel_id=ch["id"],
            title="AI Đã Có Thể Dựng Lại Giấc Mơ Của Bạn",
            scheduled_at=(datetime.now(timezone.utc) - timedelta(hours=3)).isoformat(),
            status="UPLOADED",
        )
        self.db.update_schedule(s2["id"], youtube_video_id="vid_pub_1", youtube_privacy_status="public")

        resp = self.client.get("/api/dashboard/overview")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()

        self.assertEqual(body["funnel"]["total_active"], 4)
        self.assertEqual(body["funnel"]["public"], 1)
        self.assertEqual(body["funnel"]["private_draft"], 1)
        self.assertEqual(body["funnel"]["ready_unpublished"], 2)
        self.assertEqual(len(body["heatmap_30d"]), 30)
        self.assertEqual(body["roadmap"]["current_stage"], "cold_start")
        self.assertEqual(body["channel_health"]["retention_status"], "studio_direct")
        self.assertEqual(body["channel_health"]["tracked_videos"], 2)
        self.assertGreaterEqual(body["duplicates"]["pair_count"], 1)
        self.assertIsNotNone(body["niche_warning_vi"])
        self.assertEqual(body["project_publish_map"]["tu_do_404"]["state"], "private_draft")
        self.assertEqual(body["project_publish_map"]["ai_giac_mo"]["state"], "public")
        self.assertEqual(body["project_publish_map"]["ai_giac_mo"]["youtube_video_id"], "vid_pub_1")
        self.assertTrue(len(body["actions_today"]) >= 1)
        self.assertEqual(body["top_hooks"], [])

        # Default target 7/week => 2 ready_unpublished => 2.0 runway days
        self.assertAlmostEqual(body["runway"]["runway_days"], 2.0, places=1)

        # Update goal to 14/week => 2 ready_unpublished => 1.0 runway day
        g_resp = self.client.put(
            f"/api/dashboard/goals/{ch['id']}",
            json={
                "target_videos_per_week": 14,
                "primary_styles": ["tech_ai", "mystery_fact"],
                "subscriber_goal": 2000,
                "views_90d_goal": 5_000_000,
            },
        )
        self.assertEqual(g_resp.status_code, 200)

        resp2 = self.client.get(f"/api/dashboard/overview?channel_id={ch['id']}")
        self.assertEqual(resp2.status_code, 200)
        body2 = resp2.json()
        self.assertAlmostEqual(body2["runway"]["runway_days"], 1.0, places=1)
        self.assertIsNone(body2["niche_warning_vi"])

        # Duplicate check endpoint
        dup_resp = self.client.post(
            "/api/dashboard/check-duplicate",
            json={"text": "Tủ đồ số 404 tự mở lúc nửa đêm"},
        )
        self.assertEqual(dup_resp.status_code, 200)
        dup_body = dup_resp.json()
        self.assertTrue(dup_body["has_high_duplicate"])
        self.assertEqual(dup_body["matches"][0]["slug"], "tu_do_404")

    def test_sequel_seed_endpoint_and_guards(self):
        # Project with character profile and 2 scenes
        pdir = self.paths.projects_dir / "tu_do_404"
        (pdir / "scenes").mkdir(parents=True, exist_ok=True)
        (pdir / "project.json").write_text(
            json.dumps(
                {
                    "style_ref": "roblox_3d_story",
                    "meta": {"title": "Tủ Đồ Số 404 Tự Mở Lúc Nửa Đêm", "style": "roblox_3d_story"},
                    "character_profiles": {
                        "minh": {
                            "name": "Minh",
                            "appearance": "học sinh nam",
                            "outfit": "áo khoác xanh",
                        }
                    },
                    "scenes": [
                        {"id": "scene_01", "narration": "Lúc 0 giờ, tủ đồ số 404 bỗng rung lên."},
                        {"id": "scene_02", "narration": "Mảnh giấy bên trong ghi tên người mở tiếp theo."},
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        r = self.client.post("/api/dashboard/sequel-seed/tu_do_404")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["part_number"], 2)
        self.assertEqual(body["suggested_slug"], "tu_do_404_p2")
        self.assertEqual(body["suggested_style"], "roblox_3d_story")
        self.assertEqual(body["characters_count"], 1)
        self.assertIn("Minh", body["idea_seed"])
        self.assertIn("Mảnh giấy bên trong", body["idea_seed"])

        # Project already at Part 2 => next is Part 3
        pdir2 = self.paths.projects_dir / "hai_dang_p2"
        pdir2.mkdir(parents=True, exist_ok=True)
        (pdir2 / "project.json").write_text(
            json.dumps({"style_ref": "mystery_fact", "meta": {"title": "Bí Ẩn Hải Đăng Phần 2"}, "scenes": []}, ensure_ascii=False),
            encoding="utf-8",
        )
        r2 = self.client.post("/api/dashboard/sequel-seed/hai_dang_p2")
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.json()["part_number"], 3)
        self.assertEqual(r2.json()["suggested_slug"], "hai_dang_p3")

        # Missing & invalid slugs
        self.assertEqual(self.client.post("/api/dashboard/sequel-seed/khong_ton_tai").status_code, 404)
        self.assertEqual(self.client.post("/api/dashboard/sequel-seed/bad%20slug!").status_code, 400)


if __name__ == "__main__":
    unittest.main()
