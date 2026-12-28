"""End-to-end unit & integration tests for Threads 1-Click Collector, Multi-Voice Renderer & Multi-Channel Sync ($0 mocked)."""
from __future__ import annotations

import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from datetime import datetime, timedelta, timezone
from unittest import mock

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = ROOT / "engine"
for p in (str(ROOT), str(ENGINE_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from fastapi.testclient import TestClient

from api.app import create_app
from api.paths import StudioPaths
from multichannel_sync import generate_multichannel_captions, sync_project_multichannel
from render_short import find_binary
from threads_curator import (
    curate_threads_comments,
    normalize_vi_slang_for_tts,
    parse_raw_threads_paste,
)
from threads_renderer import render_threads_project
from youtube_publisher import check_qa_gate


class _FakeHttpResponse:
    def __init__(self, payload: dict | str, status: int = 200):
        self.status = status
        raw = payload if isinstance(payload, str) else json.dumps(payload)
        self._buf = io.BytesIO(raw.encode("utf-8"))

    def read(self) -> bytes:
        return self._buf.read()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class ThreadsAndMultichannelTests(unittest.TestCase):
    def test_vi_slang_tts_normalizer(self) -> None:
        raw = "Anh ko ép làm ở cty cuối tuần đâu, mn gửi trc 8h là đc chứ j!"
        norm = normalize_vi_slang_for_tts(raw)
        self.assertIn("không", norm)
        self.assertIn("công ty", norm)
        self.assertIn("mọi người", norm)
        self.assertIn("trước", norm)
        self.assertIn("được", norm)
        self.assertIn("gì", norm)

    def test_raw_threads_paste_and_curation_multivoice(self) -> None:
        raw_paste = """
        @chuyen_di_lam: Đi làm sợ nhất câu nói nào của sếp lúc tan ca mọi người?
        3.2K lượt thích
        @spam_user: hóng
        @spam_2: haha
        @nhan_vien_a: Sếp bảo sửa nhẹ 5 phút thôi mà kéo tới 11h đêm ko xong việc cty.
        1.4K likes
        @nhan_vien_b: Lương là chuyện phụ, đam mê cống hiến cho cty mới là chính nhé em!
        920 likes
        """
        item = parse_raw_threads_paste(raw_paste)
        self.assertEqual(item["topic"], "cong_so")
        self.assertGreaterEqual(len(item["replies"]), 3)

        curated = curate_threads_comments(item, max_replies=3, include_cta=True)
        cards = curated["cards"]
        # Root + 2 valid replies (junk 'hóng'/'haha' filtered out!) + 1 CTA = 4 cards
        self.assertEqual(len(cards), 4)
        texts = " ".join(c["text"] for c in cards)
        self.assertNotIn("hóng", texts.lower())
        # Authentic visual text keeps 'ko'/'cty', narration normalizes them
        reply_1 = cards[1]
        self.assertIn("cty", reply_1["text"])
        self.assertIn("công ty", reply_1["narration"])
        # Consecutive cards never use identical voice
        for i in range(len(cards) - 1):
            self.assertNotEqual(cards[i]["voice"], cards[i + 1]["voice"])

    def test_chrome_extension_mv3_manifest_and_icons(self) -> None:
        ext_dir = ROOT / "chrome-extension"
        manifest = json.loads((ext_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["manifest_version"], 3)
        self.assertIn("tabs", manifest["permissions"])
        self.assertIn("scripting", manifest["permissions"])

        popup_html = (ext_dir / "popup.html").read_text(encoding="utf-8")
        self.assertIn('<script src="popup.js"></script>', popup_html)
        # Ensure no inline JS inside script tags (MV3 CSP rule)
        self.assertEqual(popup_html.count("<script"), 1)

        for sz_str, rel in manifest["icons"].items():
            sz = int(sz_str)
            icon_p = ext_dir / rel
            self.assertTrue(icon_p.is_file(), f"Missing icon {icon_p}")
            with Image.open(icon_p) as im:
                self.assertEqual(im.size, (sz, sz))

    def test_threads_pinned_topic_render_and_qa_gate(self) -> None:
        ffmpeg_bin = find_binary("ffmpeg")
        ffprobe_bin = find_binary("ffprobe")

        async def _fake_tts(text: str, voice: str, rate: str, out_mp3: Path) -> None:
            subprocess.run(
                [
                    ffmpeg_bin, "-y", "-f", "lavfi",
                    "-i", "sine=frequency=320:duration=1.85",
                    "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "5",
                    str(out_mp3),
                ],
                check=True,
                capture_output=True,
            )

        with tempfile.TemporaryDirectory() as td:
            proj_dir = Path(td) / "threads_smoke"
            proj_dir.mkdir(parents=True, exist_ok=True)
            gp_dir = Path(td) / "gameplay"
            gp_dir.mkdir(parents=True, exist_ok=True)
            # Create a tiny 1.5s vertical synthetic gameplay MP4 so loop/crop/dim path is exercised
            gp_clip = gp_dir / "parkour_test.mp4"
            subprocess.run(
                [
                    ffmpeg_bin, "-y", "-f", "lavfi",
                    "-i", "testsrc=size=360x640:rate=30:duration=1.5",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(gp_clip),
                ],
                check=True,
                capture_output=True,
            )

            project = {
                "engine": "threads_gameplay",
                "style_ref": "threads_gameplay",
                "theme": "dark",
                "layout_mode": "pinned_topic",
                "dim_gameplay": True,
                "topic": "cong_so",
                "topic_label": "Công sở / Đi làm",
                "gameplay_clip": "parkour_test.mp4",
                "meta": {"title": "Test Threads Pinned", "language": "vi"},
                "audio": {"bgm_intro": "", "bgm_volume_db": -20},
                "cards": [
                    {"type": "post", "handle": "@sep_hoi", "text": "Thứ Sáu tăng ca ko em?", "voice": "vieneu:Trúc Ly", "pause_after_ms": 120},
                    {"type": "reply", "handle": "@nv_cham", "text": "Dạ đt em vừa hết pin ở cty rồi ạ!", "voice": "vieneu:Thiện Minh", "pause_after_ms": 0},
                ],
            }
            proj_json = proj_dir / "project.json"
            proj_json.write_text(json.dumps(project, ensure_ascii=False), encoding="utf-8")

            with mock.patch("threads_renderer.synthesize_tts", side_effect=_fake_tts):
                out_mp4 = render_threads_project(proj_json, gameplay_dir=gp_dir, lang="vi")

            self.assertTrue(out_mp4.is_file())
            self.assertTrue((proj_dir / ".build_tmp" / "vi" / "pinned_topic.png").is_file())
            self.assertTrue((proj_dir / ".build_tmp" / "vi" / "seo.json").is_file())
            report = json.loads((proj_dir / ".build_tmp" / "vi" / "qa_report.json").read_text("utf8"))
            self.assertEqual(len(report["creative"]["scenes"]), 2)
            self.assertEqual(report["creative"]["score"], report["release_gate"]["creative_score"])
            self.assertTrue((proj_dir / ".build_tmp" / "vi" / "resolved_timeline.json").is_file())

            probe = subprocess.run(
                [
                    ffprobe_bin, "-v", "error",
                    "-show_entries", "stream=codec_name,width,height",
                    "-of", "json", str(out_mp4),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            streams = json.loads(probe.stdout)["streams"]
            v_stream = next(s for s in streams if s.get("width"))
            self.assertEqual((v_stream["width"], v_stream["height"]), (1080, 1920))

            with out_mp4.open("rb") as f:
                sha = hashlib.file_digest(f, "sha256").hexdigest()
            # Must pass YouTube publisher QA gate with exact SHA-256 parity
            check_qa_gate(proj_dir, allow_qa_override=False, lang="vi", video_sha256=sha)

    def test_curator_restricts_ai_to_sent_candidates_and_fills_missing_replies(self) -> None:
        item = {"replies": [{"text": f"Tôi cũng gặp tình huống này {i}", "likes": str(i)} for i in range(30)]}
        for indices, expected, ai_count in [
            ([25, True, 0, 0], [0, 29], 1),
            ([0, 29, 1, 2], [0, 1], 2),
        ]:
            result = curate_threads_comments(
                item, max_replies=2, llm_curate_fn=lambda *_: indices, include_cta=False
            )
            replies = [card["text"] for card in result["cards"][1:]]
            self.assertEqual(replies, [item["replies"][i]["text"] for i in expected])
            self.assertEqual(result["ai_selected_count"], ai_count)

    def test_stickman_captions_use_youtube_metadata(self) -> None:
        project = {"scenes": [{"narration": "Một ngôi làng giả trên bản đồ."}]}
        captions = generate_multichannel_captions(project, "agloe")
        self.assertNotIn("#Threads", captions["youtube"]["description"])
        seo = {"selected_title": "Bẫy trên bản đồ", "pinned_comment": "Bạn có nhận ra bẫy?"}
        youtube = generate_multichannel_captions(project, "agloe", seo)["youtube"]
        self.assertEqual(youtube["title"], seo["selected_title"])
        self.assertEqual(youtube["first_comment"], seo["pinned_comment"])

    def test_multichannel_sync_export_tiktok_fbreels_webhook_mocked(self) -> None:
        calls: list[tuple[str, str]] = []

        def _fake_urlopen(req, timeout=30):
            url = req.full_url
            calls.append((req.get_method(), url))
            if "open.tiktokapis.com" in url:
                return _FakeHttpResponse({"data": {"publish_id": "tt_pub_123", "upload_url": "https://upload.tiktok.test/put"}})
            if "upload.tiktok.test" in url:
                return _FakeHttpResponse("", status=201)
            if "graph.facebook.com" in url and b"upload_phase=start" in (req.data or b""):
                return _FakeHttpResponse({"video_id": "fb_vid_999", "upload_url": "https://rupload.facebook.test/fb_vid_999"})
            if "rupload.facebook.test" in url:
                return _FakeHttpResponse({"success": True})
            if "graph.facebook.com" in url and b"upload_phase=finish" in (req.data or b""):
                return _FakeHttpResponse({"success": True})
            if "hook.make.test" in url:
                return _FakeHttpResponse({"ok": True}, status=200)
            raise AssertionError(f"Unexpected URL: {url}")

        with tempfile.TemporaryDirectory() as td:
            proj_dir = Path(td) / "demo_slug"
            proj_dir.mkdir(parents=True)
            sync_dir = Path(td) / "phone_drive"
            project = {
                "engine": "threads_gameplay",
                "topic_label": "Công sở / Đi làm",
                "meta": {"title": "3 pha đối đáp sếp cực khét"},
                "cards": [{"type": "post", "text": "Khi sếp nhắn tin lúc 11 giờ đêm Chủ nhật..."}],
            }
            (proj_dir / "project.json").write_text(json.dumps(project, ensure_ascii=False), encoding="utf-8")
            (proj_dir / "output_vi.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42fakevideo")

            captions = generate_multichannel_captions(project, "demo_slug")
            self.assertIn("#threadsvietnam", captions["tiktok"]["caption"])
            self.assertIn("#Reels", captions["facebook_reels"]["caption"])

            snap = sync_project_multichannel(
                proj_dir,
                "demo_slug",
                env_map={
                    "MULTICHANNEL_SYNC_DIR": str(sync_dir),
                    "TIKTOK_ACCESS_TOKEN": "tt_secret_tok_1234",
                    "TIKTOK_POST_MODE": "inbox",
                    "FB_PAGE_ID": "100200300",
                    "FB_PAGE_ACCESS_TOKEN": "fb_secret_tok_5678",
                    "MULTICHANNEL_WEBHOOK_URL": "https://hook.make.test/sync",
                },
                urlopen_fn=_fake_urlopen,
            )
            res = snap["results"]
            self.assertTrue(res["export_pack"]["ok"])
            self.assertTrue(res["tiktok"]["ok"])
            self.assertEqual(res["tiktok"]["publish_id"], "tt_pub_123")
            self.assertTrue(res["facebook_reels"]["ok"])
            self.assertEqual(res["facebook_reels"]["video_id"], "fb_vid_999")
            self.assertTrue(res["webhook"]["ok"])
            self.assertEqual(len(calls), 6)

            pack_dir = Path(res["export_pack"]["pack_dir"])
            self.assertTrue((pack_dir / "tiktok_caption.txt").is_file())
            self.assertTrue((pack_dir / "facebook_reels_caption.txt").is_file())
            self.assertTrue((pack_dir / "manifest.json").is_file())

    def test_threads_publish_flow_mocked(self) -> None:
        import multichannel_sync as mc
        import youtube_publisher as yt
        from api.db import JobDB
        from api.job_manager import JobManager
        from api.publish_scheduler import PublishScheduler

        with tempfile.TemporaryDirectory() as tmp:
            paths = StudioPaths(Path(tmp))
            paths.projects_dir.mkdir()
            paths.styles_dir.mkdir()
            db = JobDB(paths.db_path)
            manager = JobManager(db, paths)
            app = create_app(paths, job_manager=manager)
            secret = yt.get_or_create_secret_key(paths.env_file)
            db.upsert_channel("demo", "Test", yt.encrypt_token({"token": "fake"}, secret))
            db.update_channel("demo", is_verified_audit=True)
            with paths.env_file.open("a", encoding="utf8") as stream:
                stream.write(f"\nFB_PAGE_ID=123\nFB_PAGE_ACCESS_TOKEN=mock\nTIKTOK_ACCESS_TOKEN=mock\nMULTICHANNEL_SYNC_DIR={paths.root / 'out'}\n")

            async def tone(text, voice, rate, output):
                subprocess.run([find_binary("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i",
                                "sine=frequency=300:duration=1.85", str(output)], check=True)

            calls = []
            def network(req, timeout=30):
                url = req.full_url
                if "open.tiktokapis.com" in url:
                    calls.append("tiktok")
                    return _FakeHttpResponse({"data": {"publish_id": "tt", "upload_url": "https://upload.test/tt"}})
                if "upload.test" in url:
                    return _FakeHttpResponse({"success": True})
                if b"upload_phase=start" in req.data:
                    calls.append("facebook")
                    return _FakeHttpResponse({"video_id": "fb", "upload_url": "https://upload.test/fb"})
                return _FakeHttpResponse({"success": calls.count("facebook") > 1})

            real_sync = mc.sync_project_multichannel
            def simulated_sync(*args, **kwargs):
                return real_sync(*args, urlopen_fn=network, **kwargs)

            class YouTube:
                def videos(self):
                    return self
                def insert(self, **kwargs):
                    self.body = kwargs["body"]
                    status = {"uploadStatus": "processed", "privacyStatus": "private"}
                    return SimpleNamespace(next_chunk=lambda: (None, {"id": "yt", "status": status}))
                def thumbnails(self):
                    return self
                def set(self, **kwargs):
                    return SimpleNamespace(execute=lambda: {})

            fake = YouTube()
            with mock.patch.object(manager, "_start_worker"), mock.patch.object(PublishScheduler, "start"), \
                    mock.patch("threads_renderer.synthesize_tts", tone), mock.patch("api.routes.multichannel.sync_project_multichannel", simulated_sync), \
                    mock.patch.object(yt, "_default_youtube_client", return_value=(fake, None)), \
                    mock.patch.object(yt, "get_or_create_secret_key", return_value=secret), \
                    mock.patch("api.db.JobDB", return_value=db), TestClient(app) as client:
                cards = client.post("/api/threads/curate", json={
                    "raw_text": "@ban\nBạn từng gọi nhầm tên ai chưa?\n@toi\nTôi gọi nhầm tên sếp trước cả phòng.",
                }).json()["cards"]
                body = {"title": "Chuyện ở công ty", "cards": cards, "render_now": False}
                created = client.post("/api/threads/create", json=body).json()
                slug = created["slug"]
                project = paths.projects_dir / slug / "project.json"
                route = f"/api/projects/{slug}"
                sync = f"/api/multichannel/projects/{slug}/sync"
                self.assertEqual(client.post("/api/projects/batch/render", json={"slugs": [slug]}).status_code, 200)
                render_threads_project(project, gameplay_dir=paths.root / "empty")
                qa = client.get(route).json()["qa_report"]
                self.assertEqual(qa["status"], "warning", qa["issues"])
                self.assertIn("fast_narration", {issue["type"] for issue in qa["issues"]})
                sha = qa["video_sha256"]
                self.assertEqual(client.post(sync, json={"targets": ["tiktok"]}).status_code, 409)
                approval = {"review_status": "approved", "video_sha256": sha}
                self.assertEqual(client.patch(route + "/review-state", json=approval).status_code, 409)
                approval["accept_warning"] = True
                self.assertEqual(client.patch(route + "/review-state", json=approval).status_code, 200)
                self.assertEqual(client.post(sync, json={}).status_code, 200)
                self.assertEqual(calls, [])
                when = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
                schedule = client.post("/api/publish-schedules", json={
                    "project_slug": slug, "title": "Chuyện ở công ty", "channel_id": "demo",
                    "mode": "scheduled", "scheduled_at": when, "auto_sync_multichannel": True, "allow_qa_override": True,
                    "sync_targets": ["tiktok", "facebook_reels"], "facebook_caption": "Lời dẫn đã lưu",
                }).json()["schedule"]
                sid = schedule["id"]
                job = client.post(f"/api/publish-schedules/{sid}/upload-now").json()["job"]
                manager.db.update_job(job["id"], status="RUNNING")
                yt.publish_from_cli(project, channel_id="demo", schedule_id=sid, publish_job_id=job["id"],
                                    allow_qa_override=job["params"]["allow_qa_override"], lang="vi")
                self.assertIn("publishAt", fake.body["status"])
                manager._post_success_hook(job)
                self.assertEqual(calls, [])
                self.assertEqual(client.post(sync, json={"targets": ["tiktok"]}).status_code, 409)
                db.update_schedule(sid, youtube_privacy_status="public")
                app.state.scheduler.tick()
                self.assertEqual(calls, [])
                db.update_schedule(sid, scheduled_at=(datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat())
                app.state.scheduler.tick()
                self.assertEqual(calls, ["tiktok", "facebook"], {
                    key: value for key, value in db.get_schedule(sid).items()
                    if key in ("status", "mode", "youtube_upload_status", "youtube_privacy_status", "scheduled_at", "distribution")
                })
                self.assertEqual(db.get_schedule(sid)["distribution"]["state"], "PARTIAL")
                result = db.get_schedule(sid)["distribution"]["results"]["facebook_reels"]
                self.assertEqual(result["status"], "FINISH_FAILED")
                self.assertFalse(result["ok"])
                retry = client.post(sync, json={"schedule_id": sid, "targets": ["facebook_reels"], "facebook_caption": "Lời dẫn đã lưu"})
                self.assertEqual(retry.status_code, 200)
                self.assertEqual(db.get_schedule(sid)["distribution"]["state"], "DONE")
                self.assertEqual(calls, ["tiktok", "facebook", "facebook"])
                self.assertEqual(client.post(sync, json={"targets": ["tiktok", "facebook_reels"]}).status_code, 200)
                self.assertEqual(calls, ["tiktok", "facebook", "facebook"])
                for status, mode in [("SKIPPED_DUPLICATE", "unlisted"), ("UPLOADED", "private_draft")]:
                    duplicate = db.create_schedule(slug, "demo", "Bản khác", mode=mode, status=status,
                                                   distribution=schedule["distribution"], approved_video_sha256=sha)
                    db.update_schedule(duplicate["id"], youtube_video_id="second", youtube_upload_status="processed",
                                       youtube_privacy_status="public")
                    manager._post_success_hook({"stage": "publish", "params": {"schedule_id": duplicate["id"]}})
                    self.assertEqual(db.get_schedule(duplicate["id"])["distribution"]["state"], "WAITING")
                self.assertEqual(client.patch(route + "/scenes/card_01", json={"narration": "Lời đọc mới", "lang": "vi"}).status_code, 200)
                edited = client.get(route).json()
                self.assertTrue(edited["needs_rerender"])
                self.assertNotEqual(edited["review_status"], "approved")
                self.assertEqual(edited["project"]["cards"][0]["narration"], "Lời đọc mới")
                self.assertEqual(client.patch(route + "/review-state", json=approval).status_code, 409)
                self.assertEqual(client.post(sync, json={"targets": ["facebook_reels"]}).status_code, 409)
                body["cards"][0]["narration"] = "Lời đọc trong Bàn dựng"
                saved = client.put(f"/api/threads/projects/{slug}", json=body)
                self.assertEqual(saved.status_code, 200)
                project_data = saved.json()["project"]
                self.assertEqual(project_data["scenes"][0]["narration"], project_data["cards"][0]["narration"])
                self.assertNotIn("approved_video_sha256", project_data)
                with mock.patch("api.routes.threads.synthesize_vieneu", side_effect=lambda text, voice, rate, path: path.write_bytes(b"preview")):
                    audio = client.post("/api/threads/preview-voice", json=body["cards"][0])
                    self.assertEqual(audio.content, b"preview")
                    self.assertEqual(audio.headers["content-type"], "audio/mpeg")

    def test_api_threads_multichannel_and_secret_masking(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            paths = StudioPaths(root=root)
            paths.projects_dir.mkdir(parents=True, exist_ok=True)
            paths.styles_dir.mkdir(parents=True, exist_ok=True)
            paths.db_path.parent.mkdir(parents=True, exist_ok=True)

            app = create_app(paths=paths)
            with TestClient(app) as client:
                # 1. Chrome Extension CORS check
                cors_res = client.options(
                    "/api/threads/inbox",
                    headers={
                        "Origin": "chrome-extension://abcdefghijklmnop",
                        "Access-Control-Request-Method": "POST",
                    },
                )
                self.assertEqual(cors_res.status_code, 200)
                self.assertEqual(
                    cors_res.headers.get("access-control-allow-origin"),
                    "chrome-extension://abcdefghijklmnop",
                )

                # 2. Save Threads capture from extension & curate
                post_res = client.post(
                    "/api/threads/inbox",
                    json={
                        "topic": "hai_huoc",
                        "root_post": {"handle": "chu_thot", "text": "Pha quê nhất ở quán cà phê của mn là j?", "likes": "2.1K"},
                        "replies": [
                            {"handle": "user1", "text": "hóng", "likes": "1"},
                            {"handle": "user2", "text": "Tưởng người quen vẫy tay nên cười tươi vẫy lại suốt 15 giây giữa quán đông nghẹt.", "likes": "850"},
                            {"handle": "user3", "text": "Tôi gọi nhầm tên người ngồi bàn bên cạnh.", "likes": "5"},
                        ],
                    },
                )
                self.assertEqual(post_res.status_code, 200)
                item_id = post_res.json()["item"]["id"]

                cur_res = client.post("/api/threads/curate", json={"item_id": item_id, "max_replies": 3, "use_ai": False})
                self.assertEqual(cur_res.status_code, 200)
                cards = cur_res.json()["cards"]
                self.assertEqual(len(cards), 4)  # post + 2 valid replies + cta

                # 2b. Verify use_ai=True WITH GEMINI_API_KEY configured never 500s (regression test)
                client.put("/api/settings", json={"GEMINI_API_KEY": "AIzaSyFakeKeyForCurateTest1234"})
                payload = {"item_id": item_id, "max_replies": 1}
                with mock.patch("phase2_common.gemini_json", return_value={"selected_indices": [1]}) as gemini:
                    local = client.post("/api/threads/curate", json=payload)
                    gemini.assert_not_called()
                    self.assertEqual(local.json()["cards"][1]["handle"], "@user2")
                    cur_ai_res = client.post("/api/threads/curate", json={**payload, "use_ai": True})
                    gemini.assert_called_once()
                    self.assertEqual(cur_ai_res.status_code, 200)
                    self.assertEqual(cur_ai_res.json()["cards"][1]["handle"], "@user3")
                    self.assertEqual(cur_ai_res.json()["ai_selected_count"], 1)
                    gemini.side_effect = RuntimeError("quota exceeded")
                    fallback = client.post("/api/threads/curate", json={**payload, "use_ai": True})
                    self.assertEqual(gemini.call_count, 2)
                    self.assertEqual(fallback.status_code, 200)
                    self.assertEqual(fallback.json(), local.json())

                # 3. Settings secret masking for TikTok / FB Reels / Webhook / Apify
                put_s = client.put(
                    "/api/settings",
                    json={
                        "TIKTOK_ACCESS_TOKEN": "tok_super_secret_8899",
                        "FB_PAGE_ID": "99887766",
                        "FB_PAGE_ACCESS_TOKEN": "fb_super_secret_4455",
                        "MULTICHANNEL_WEBHOOK_URL": "https://hook.example.com/secret1234",
                        "APIFY_API_TOKEN": "apify_api_secret_7711",
                        "AUTO_SYNC_MULTICHANNEL": "true",
                    },
                )
                self.assertEqual(put_s.status_code, 200)
                s_body = put_s.json()
                raw_dump = json.dumps(s_body)
                self.assertNotIn("tok_super_secret_8899", raw_dump)
                self.assertNotIn("fb_super_secret_4455", raw_dump)
                self.assertNotIn("apify_api_secret_7711", raw_dump)
                self.assertEqual(s_body["secrets"]["TIKTOK_ACCESS_TOKEN"]["last4"], "8899")
                self.assertEqual(s_body["secrets"]["FB_PAGE_ACCESS_TOKEN"]["last4"], "4455")
                self.assertEqual(s_body["config"]["AUTO_SYNC_MULTICHANNEL"], "true")


if __name__ == "__main__":
    unittest.main()
