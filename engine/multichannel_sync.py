"""Multi-Channel Sync Engine: YouTube Shorts + TikTok + Facebook Reels + Universal Export Pack."""
from __future__ import annotations

import json
import hashlib
import shutil
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from phase2_common import ROOT, atomic_json, digest


def resolve_project_video_path(project_dir: Path) -> Path | None:
    for name in ("output_vi.mp4", "output.mp4"):
        cand = project_dir / name
        if cand.is_file():
            return cand
    return None


def generate_multichannel_captions(project: dict[str, Any], slug: str, seo: dict[str, Any] | None = None) -> dict[str, Any]:
    """Generate tailored Vietnamese captions & hashtags for YouTube Shorts, TikTok, and Facebook Reels."""
    meta = project.get("meta") if isinstance(project.get("meta"), dict) else {}
    seo_data = seo if isinstance(seo, dict) else {}
    title = str(seo_data.get("selected_title") or seo_data.get("title") or meta.get("title") or slug).strip()

    is_threads = project.get("engine") == "threads_gameplay" or project.get("style_ref") == "threads_gameplay"
    topic_lbl = str(project.get("topic_label") or "").strip()

    cards = project.get("cards") if isinstance(project.get("cards"), list) else []
    scenes = project.get("scenes") if isinstance(project.get("scenes"), list) else []
    hook_line = ""
    if cards and isinstance(cards[0], dict):
        hook_line = str(cards[0].get("text") or "").strip()
    elif scenes and isinstance(scenes[0], dict):
        hook_line = str(scenes[0].get("narration") or scenes[0].get("subtitle_text") or "").strip()
    hook_short = hook_line or title
    if len(hook_short) > 120:
        hook_short = hook_short[:117].rsplit(" ", 1)[0] + "..."

    # 1. YouTube Shorts
    yt_desc = str(
        seo_data.get("description")
        or f"{hook_short}\n\n#Shorts {'#Threads ' if is_threads else ''}#NguoiQueGiaiMa"
    ).strip()
    yt_first_cmt = str(
        seo_data.get("first_comment")
        or seo_data.get("pinned_comment")
        or "Còn bạn gặp tình huống này thì xử lý sao? Bình luận bên dưới nhé! 👇"
    ).strip()

    # 2. TikTok (hook-first <= 150 chars + high-discovery VN hashtags)
    tt_tags = (
        "#threads #threadsvietnam #threadstory #xuhuong #haihuoc"
        if is_threads
        else "#nguoiquegiaima #kienthuc #giaima #xuhuong #learnontiktok"
    )
    tiktok_caption = f"{hook_short}\n{tt_tags}".strip()

    # 3. Facebook Reels (debate-triggering question + Reels tags)
    fb_tags = (
        "#Reels #Threads #ThreadsVietNam #ChuyenCongSo #HaiHuoc"
        if is_threads
        else "#Reels #NguoiQueGiaiMa #KienThucThuVi #SuThat"
    )
    fb_question = "Theo mọi người thì pha này ai đúng ai sai? 😂👇" if is_threads else "Bạn đã từng gặp hiện tượng này ngoài đời chưa? 👇"
    fb_topic_line = f"[{topic_lbl}] " if topic_lbl else ""
    facebook_caption = f"{fb_topic_line}{hook_short}\n\n{fb_question}\n{fb_tags}".strip()

    return {
        "youtube": {
            "title": title[:100],
            "description": yt_desc,
            "first_comment": yt_first_cmt,
        },
        "tiktok": {
            "caption": tiktok_caption,
            "hashtags": tt_tags.split(),
        },
        "facebook_reels": {
            "caption": facebook_caption,
            "hashtags": fb_tags.split(),
        },
    }


def export_multichannel_pack(
    project_dir: Path,
    slug: str,
    captions: dict[str, Any],
    *,
    sync_dir_override: str = "",
) -> dict[str, Any]:
    """Export 9:16 MP4 + platform captions into a phone-sync / cloud-drive ready folder."""
    video_path = resolve_project_video_path(project_dir)
    if video_path is None:
        raise FileNotFoundError("Chưa có tệp video MP4 đã dựng cho dự án này.")

    base_dir = Path(sync_dir_override.strip()) if sync_dir_override.strip() else (ROOT / "exports_multichannel")
    day_prefix = datetime.now().strftime("%Y-%m-%d")
    pack_dir = base_dir / f"{day_prefix}_{slug}"
    pack_dir.mkdir(parents=True, exist_ok=True)

    dest_mp4 = pack_dir / f"{slug}_9x16.mp4"
    shutil.copy2(video_path, dest_mp4)

    tt_caption = str(((captions.get("tiktok") or {}).get("caption")) or "").strip()
    fb_caption = str(((captions.get("facebook_reels") or {}).get("caption")) or "").strip()
    (pack_dir / "tiktok_caption.txt").write_text(tt_caption + "\n", encoding="utf-8")
    (pack_dir / "facebook_reels_caption.txt").write_text(fb_caption + "\n", encoding="utf-8")

    manifest = {
        "slug": slug,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "video_file": dest_mp4.name,
        "captions": captions,
    }
    atomic_json(pack_dir / "manifest.json", manifest)
    return {
        "ok": True,
        "channel": "export_pack",
        "pack_dir": str(pack_dir),
        "video_file": str(dest_mp4),
        "message": f"Đã xuất gói đăng TikTok & Reels tại: {pack_dir}",
    }


def publish_to_tiktok_api(
    video_path: Path,
    caption: str,
    *,
    access_token: str,
    post_mode: str = "inbox",
    urlopen_fn=urllib.request.urlopen,
) -> dict[str, Any]:
    """Upload MP4 to TikTok Content Posting API v2 (Inbox draft for 1-tap trending music, or Direct Post)."""
    token = access_token.strip()
    if not token:
        return {
            "ok": False,
            "channel": "tiktok",
            "status": "NOT_CONFIGURED",
            "message": "Chưa điền khóa TikTok trong Cài đặt → Nâng cao & Kết nối (đã lưu sẵn gói xuất thư mục).",
        }
    file_size = video_path.stat().st_size
    is_direct = post_mode.strip().lower() == "direct"
    init_url = (
        "https://open.tiktokapis.com/v2/post/publish/video/init/"
        if is_direct
        else "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
    )
    init_body: dict[str, Any] = {
        "source_info": {
            "source": "FILE_UPLOAD",
            "video_size": file_size,
            "chunk_size": file_size,
            "total_chunk_count": 1,
        }
    }
    if is_direct:
        init_body["post_info"] = {
            "title": caption[:150],
            "privacy_level": "SELF_ONLY",
            "disable_duet": False,
            "disable_comment": False,
            "disable_stitch": False,
        }

    req = urllib.request.Request(
        init_url,
        data=json.dumps(init_body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
        },
        method="POST",
    )
    try:
        with urlopen_fn(req, timeout=30) as resp:
            init_res = json.loads(resp.read().decode("utf-8", errors="replace"))
        data = init_res.get("data") or {}
        upload_url = str(data.get("upload_url") or "")
        publish_id = str(data.get("publish_id") or "")
        if not upload_url or not publish_id or (init_res.get("error") or {}).get("code") not in (None, "ok"):
            return {"ok": False, "channel": "tiktok", "status": "INIT_FAILED", "message": "TikTok từ chối khởi tạo tải lên. Kiểm tra quyền và chế độ đăng."}

        video_bytes = video_path.read_bytes()
        put_req = urllib.request.Request(
            upload_url,
            data=video_bytes,
            headers={
                "Content-Type": "video/mp4",
                "Content-Length": str(file_size),
                "Content-Range": f"bytes 0-{file_size - 1}/{file_size}",
            },
            method="PUT",
        )
        with urlopen_fn(put_req, timeout=120) as put_resp:
            _ = put_resp.read()

        mode_vi = "Chỉ mình tôi" if is_direct else "Hộp thư nháp"
        return {
            "ok": True,
            "channel": "tiktok",
            "status": "SELF_ONLY" if is_direct else "INBOX",
            "publish_id": publish_id,
            "message": f"Đã tải lên TikTok ({mode_vi}). Chờ TikTok xử lý.",
        }
    except urllib.error.HTTPError as exc:
        return {"ok": False, "channel": "tiktok", "status": "HTTP_ERROR", "message": f"Lỗi TikTok API ({exc.code}). Kiểm tra lại quyền token."}
    except Exception:
        return {"ok": False, "channel": "tiktok", "status": "UNCERTAIN", "message": "Kiểm tra trạng thái TikTok trước khi thử lại."}


def publish_to_facebook_reels_api(
    video_path: Path,
    caption: str,
    *,
    page_id: str,
    page_access_token: str,
    urlopen_fn=urllib.request.urlopen,
) -> dict[str, Any]:
    """Publish 9:16 MP4 directly to a Facebook Fanpage Reels via Meta Graph API v20.0 3-step flow."""
    pid = page_id.strip()
    token = page_access_token.strip()
    if not pid or not token:
        return {
            "ok": False,
            "channel": "facebook_reels",
            "status": "NOT_CONFIGURED",
            "message": "Chưa điền Mã Trang (Page ID) hoặc khóa Fanpage Facebook trong Cài đặt.",
        }
    base_graph = f"https://graph.facebook.com/v20.0/{urllib.parse.quote(pid)}/video_reels"
    try:
        # Step 1: Initialize upload session
        init_payload = urllib.parse.urlencode({"upload_phase": "start", "access_token": token}).encode("utf-8")
        init_req = urllib.request.Request(base_graph, data=init_payload, method="POST")
        with urlopen_fn(init_req, timeout=30) as r1:
            s1 = json.loads(r1.read().decode("utf-8", errors="replace"))
        video_id = str(s1.get("video_id") or "")
        upload_url = str(s1.get("upload_url") or f"https://rupload.facebook.com/video-upload/v20.0/{video_id}")
        if not video_id:
            return {"ok": False, "channel": "facebook_reels", "status": "INIT_FAILED", "message": "Facebook không cấp phiên tải Reels."}

        # Step 2: Binary upload to rupload.facebook.com
        video_bytes = video_path.read_bytes()
        up_req = urllib.request.Request(
            upload_url,
            data=video_bytes,
            headers={
                "Authorization": f"OAuth {token}",
                "offset": "0",
                "file_size": str(len(video_bytes)),
                "Content-Type": "application/octet-stream",
            },
            method="POST",
        )
        with urlopen_fn(up_req, timeout=120) as r2:
            upload = json.loads(r2.read().decode("utf-8", errors="replace"))
            if upload.get("success") is not True:
                return {"ok": False, "channel": "facebook_reels", "status": "UPLOAD_FAILED",
                        "message": "Facebook chưa xác nhận tải video. Kiểm tra quyền Fanpage."}

        # Step 3: Finish & publish Reel with caption
        fin_payload = urllib.parse.urlencode(
            {
                "upload_phase": "finish",
                "video_id": video_id,
                "video_state": "PUBLISHED",
                "description": caption[:2200],
                "access_token": token,
            }
        ).encode("utf-8")
        fin_req = urllib.request.Request(base_graph, data=fin_payload, method="POST")
        with urlopen_fn(fin_req, timeout=30) as r3:
            s3 = json.loads(r3.read().decode("utf-8", errors="replace"))

        if s3.get("success") is not True:
            return {"ok": False, "channel": "facebook_reels", "status": "FINISH_FAILED",
                    "video_id": video_id, "message": "Facebook chưa xác nhận đăng Reels."}
        return {
            "ok": True,
            "channel": "facebook_reels",
            "status": "SUBMITTED",
            "video_id": video_id,
            "message": f"Facebook đã nhận yêu cầu đăng Reels (ID: {video_id}). Chờ xử lý.",
        }
    except urllib.error.HTTPError as exc:
        return {"ok": False, "channel": "facebook_reels", "status": "HTTP_ERROR", "message": f"Lỗi Facebook Reels API ({exc.code}). Kiểm tra quyền Page Token."}
    except Exception:
        return {"ok": False, "channel": "facebook_reels", "status": "UNCERTAIN", "message": "Kiểm tra trạng thái Facebook trước khi thử lại."}


def dispatch_multichannel_webhook(
    webhook_url: str,
    payload: dict[str, Any],
    *,
    urlopen_fn=urllib.request.urlopen,
) -> dict[str, Any]:
    """Notify Make.com / n8n / Buffer automation webhook if configured."""
    url = webhook_url.strip()
    if not url:
        return {"ok": False, "channel": "webhook", "status": "NOT_CONFIGURED", "message": "Chưa cấu hình Webhook tự động."}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=UTF-8"},
        method="POST",
    )
    try:
        with urlopen_fn(req, timeout=20) as resp:
            code = getattr(resp, "status", 200)
        ok = 200 <= code < 300
        return {"ok": ok, "channel": "webhook", "status": "SENT" if ok else "HTTP_ERROR",
                "message": "Đã gửi webhook." if ok else f"Webhook trả về mã {code}."}
    except Exception:
        return {"ok": False, "channel": "webhook", "status": "UNCERTAIN", "message": "Kiểm tra webhook trước khi thử lại."}


def load_multichannel_status(project_dir: Path) -> dict[str, Any]:
    p = project_dir / ".build_tmp" / "multichannel_status.json"
    if not p.is_file():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def get_multichannel_readiness(env_map: dict[str, str]) -> dict[str, Any]:
    sync_dir = env_map.get("MULTICHANNEL_SYNC_DIR", "").strip()
    return {
        "auto_sync_on_youtube": env_map.get("AUTO_SYNC_MULTICHANNEL", "").lower() in {"1", "true", "yes", "on"},
        "export_pack": {"configured": True, "sync_dir": sync_dir or str(ROOT / "exports_multichannel")},
        "tiktok": {
            "configured": bool(env_map.get("TIKTOK_ACCESS_TOKEN", "").strip()),
            "mode": env_map.get("TIKTOK_POST_MODE", "").strip() or "inbox",
        },
        "facebook_reels": {
            "configured": bool(env_map.get("FB_PAGE_ID", "").strip() and env_map.get("FB_PAGE_ACCESS_TOKEN", "").strip()),
            "page_id": env_map.get("FB_PAGE_ID", "").strip(),
        },
        "webhook": {
            "configured": bool(env_map.get("MULTICHANNEL_WEBHOOK_URL", "").strip()),
        },
    }


def destination_id(env_map: dict, channel: str) -> str:
    keys = {"facebook_reels": ("FB_PAGE_ID",), "tiktok": ("TIKTOK_ACCESS_TOKEN", "TIKTOK_POST_MODE"),
            "webhook": ("MULTICHANNEL_WEBHOOK_URL",)}
    return digest([env_map.get(key, "").strip() for key in keys[channel]])


def sync_project_multichannel(
    project_dir: Path,
    slug: str,
    *,
    env_map: dict[str, str],
    targets: list[str] | None = None,
    custom_captions: dict[str, Any] | None = None,
    urlopen_fn=urllib.request.urlopen,
    approved_hash: str | None = None,
    plan: dict | None = None,
) -> dict[str, Any]:
    """Serialize dispatch with renders and preserve successful deliveries across retries."""
    from render_short import render_lock

    with render_lock(project_dir):
        return _sync(project_dir, slug, env_map, targets, custom_captions, urlopen_fn, approved_hash, plan)


def _sync(project_dir, slug, env_map, targets, custom_captions, urlopen_fn, approved_hash, plan):
    proj_path = project_dir / "project.json"
    if not proj_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy dự án {slug}.")
    project = json.loads(proj_path.read_text(encoding="utf-8-sig"))

    seo_path = project_dir / ".build_tmp" / "vi" / "seo.json"
    if not seo_path.is_file():
        seo_path = project_dir / ".build_tmp" / "seo.json"
    seo = json.loads(seo_path.read_text(encoding="utf-8-sig")) if seo_path.is_file() else None

    captions = (plan or {}).get("captions") or generate_multichannel_captions(project, slug, seo=seo)
    if custom_captions:
        if isinstance(custom_captions.get("tiktok_caption"), str) and custom_captions["tiktok_caption"].strip():
            captions["tiktok"]["caption"] = custom_captions["tiktok_caption"].strip()
        if isinstance(custom_captions.get("facebook_caption"), str) and custom_captions["facebook_caption"].strip():
            captions["facebook_reels"]["caption"] = custom_captions["facebook_caption"].strip()

    video_path = resolve_project_video_path(project_dir)
    if video_path is None:
        raise FileNotFoundError("Hãy dựng xong video MP4 trước khi đồng bộ sang TikTok & Facebook Reels.")

    if targets is None:
        active_targets = ["export_pack"]
        if env_map.get("TIKTOK_ACCESS_TOKEN", "").strip():
            active_targets.append("tiktok")
        if env_map.get("FB_PAGE_ID", "").strip() and env_map.get("FB_PAGE_ACCESS_TOKEN", "").strip():
            active_targets.append("facebook_reels")
        if env_map.get("MULTICHANNEL_WEBHOOK_URL", "").strip():
            active_targets.append("webhook")
    else:
        active_targets = list(dict.fromkeys(targets))

    if not active_targets:
        raise ValueError("Chọn ít nhất một đích đồng bộ.")
    with video_path.open("rb") as video:
        video_hash = hashlib.file_digest(video, "sha256").hexdigest()
    if approved_hash is not None:
        from youtube_publisher import verify_approved_video

        verify_approved_video(project_dir, project, approved_hash, video_hash)
    work_dir = project_dir / ".build_tmp"
    work_dir.mkdir(parents=True, exist_ok=True)
    ledger = work_dir / "deliveries" / f"{video_hash}.json"
    previous = json.loads(ledger.read_text(encoding="utf-8-sig")) if ledger.is_file() else {}
    results = previous.get("results") or {}
    snapshot = {
        "slug": slug, "video_sha256": video_hash, "synced_at": datetime.now(timezone.utc).isoformat(),
        "captions": captions, "results": results, "sent_captions": previous.get("sent_captions", {}),
    }

    def save():
        atomic_json(ledger, snapshot)
        atomic_json(work_dir / "multichannel_status.json", snapshot)

    def dispatch(channel, action):
        last = results.get(channel, {})
        if last.get("ok") or last.get("status") in {"SENDING", "UNCERTAIN"}:
            return
        if plan and channel in plan.get("destinations", {}) and plan["destinations"][channel] != destination_id(env_map, channel):
            results[channel] = {"channel": channel, "ok": False, "status": "DESTINATION_CHANGED",
                                "message": "Kết nối đã đổi. Kiểm tra tài khoản trước khi gửi lại."}
            return
        results[channel] = {"channel": channel, "ok": False, "status": "SENDING",
                            "message": "Đang gửi hoặc cần đối soát trước khi thử lại."}
        save()
        results[channel] = action()
        if results[channel].get("ok") and channel in captions:
            snapshot["sent_captions"][channel] = captions[channel]["caption"]
        save()

    pack_info: dict[str, Any] = {}

    if "export_pack" in active_targets:
        try:
            pack_info = export_multichannel_pack(
                project_dir, slug, captions, sync_dir_override=env_map.get("MULTICHANNEL_SYNC_DIR", ""),
            )
            results["export_pack"] = pack_info
        except OSError:
            results["export_pack"] = {"channel": "export_pack", "ok": False, "status": "EXPORT_FAILED",
                                      "message": "Không ghi được gói. Kiểm tra thư mục đồng bộ."}

    if "tiktok" in active_targets:
        dispatch("tiktok", lambda: publish_to_tiktok_api(
            video_path,
            captions["tiktok"]["caption"],
            access_token=env_map.get("TIKTOK_ACCESS_TOKEN", ""),
            post_mode=env_map.get("TIKTOK_POST_MODE", "inbox") or "inbox",
            urlopen_fn=urlopen_fn,
        ))

    if "facebook_reels" in active_targets:
        dispatch("facebook_reels", lambda: publish_to_facebook_reels_api(
            video_path,
            captions["facebook_reels"]["caption"],
            page_id=env_map.get("FB_PAGE_ID", ""),
            page_access_token=env_map.get("FB_PAGE_ACCESS_TOKEN", ""),
            urlopen_fn=urlopen_fn,
        ))

    if "webhook" in active_targets:
        dispatch("webhook", lambda: dispatch_multichannel_webhook(
            env_map.get("MULTICHANNEL_WEBHOOK_URL", ""),
            {
                "slug": slug,
                "video_path": str(pack_info.get("video_file") or video_path),
                "captions": captions,
                "synced_at": datetime.now(timezone.utc).isoformat(),
            },
            urlopen_fn=urlopen_fn,
        ))

    save()
    return snapshot
