"""YouTube OAuth encryption, quota/QA/idempotency guards, and resumable uploader."""
from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from cryptography.fernet import Fernet

from phase2_common import ROOT, env

ANALYTICS_SCOPE = "https://www.googleapis.com/auth/yt-analytics.readonly"
COMMENT_SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"
YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    ANALYTICS_SCOPE,
    COMMENT_SCOPE,
]
DAILY_QUOTA_LIMIT = 10_000
DAILY_READ_QUOTA_LIMIT = 10_000
DAILY_UPLOAD_BUCKET_LIMIT = 100
DAILY_SEARCH_BUCKET_LIMIT = 100
UPLOAD_QUOTA_COST = 1_600
THUMBNAIL_QUOTA_COST = 50
COMMENT_QUOTA_COST = 50
CHUNK_SIZE_BYTES = 5 * 1024 * 1024


class PublishError(RuntimeError):
    """Base error for YouTube publishing failures."""


class TokenExpiredError(PublishError):
    """Raised when Google OAuth returns invalid_grant and requires re-login."""


def pacific_today_str(now: datetime | None = None) -> str:
    try:
        tz = ZoneInfo("America/Los_Angeles")
    except ZoneInfoNotFoundError:
        # shortcut: fixed PST UTC-8 fallback if tzdata is missing on Windows, install tzdata for exact DST.
        tz = timezone(timedelta(hours=-8))
    dt = (now or datetime.now(timezone.utc)).astimezone(tz)
    return dt.strftime("%Y-%m-%d")


def get_or_create_secret_key(env_path: Path | None = None) -> bytes:
    """Load STUDIO_SECRET_KEY from env/.env or generate and persist one locally."""
    existing = os.environ.get("STUDIO_SECRET_KEY", "").strip()
    if existing:
        return existing.encode("utf-8")
    target = env_path or (ROOT / ".env")
    if target.is_file():
        for line in target.read_text(encoding="utf-8-sig").splitlines():
            k, sep, v = line.partition("=")
            if sep and k.strip() == "STUDIO_SECRET_KEY" and v.strip():
                return v.strip().strip('"').strip("'").encode("utf-8")
    key = Fernet.generate_key()
    key_str = key.decode("utf-8")
    lines = target.read_text(encoding="utf-8-sig").splitlines() if target.is_file() else []
    replaced = False
    for idx, line in enumerate(lines):
        if line.strip().startswith("STUDIO_SECRET_KEY="):
            lines[idx] = f"STUDIO_SECRET_KEY={key_str}"
            replaced = True
            break
    if not replaced:
        lines.append(f"STUDIO_SECRET_KEY={key_str}")
    pending = target.with_suffix(".env.part")
    pending.write_text("\n".join(lines) + "\n", encoding="utf-8")
    pending.replace(target)
    return key


def encrypt_token(token_data: dict[str, Any], secret_key: bytes) -> str:
    raw = json.dumps(token_data, ensure_ascii=False).encode("utf-8")
    return Fernet(secret_key).encrypt(raw).decode("utf-8")


def decrypt_token(token_blob: str, secret_key: bytes) -> dict[str, Any]:
    raw = Fernet(secret_key).decrypt(token_blob.encode("utf-8"))
    return json.loads(raw.decode("utf-8"))


def compute_idempotency_key(video_path: Path, channel_id: str) -> str:
    with video_path.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    return f"{sha}:{channel_id}"


def verify_approved_video(project_dir: Path, project: dict, approved: str, actual: str) -> None:
    from localization import summarize_project_localizations

    if (not approved or approved != actual or project.get("review_status") != "approved"
            or project.get("approved_video_sha256") != approved
            or summarize_project_localizations(project_dir, project, project_dir.name)["needs_rerender"]):
        raise PublishError("Bản dựng chưa được duyệt hoặc đã thay đổi. Kiểm tra lại video.")
    check_qa_gate(project_dir, bool(project.get("approved_qa_warning")), "vi", actual)


def check_qa_gate(project_dir: Path, allow_qa_override: bool = False, lang: str | None = None,
                  video_sha256: str | None = None) -> None:
    from localization import output_paths

    if lang not in (None, "", "vi"):
        raise PublishError("Phiên bản thuần Việt chỉ hỗ trợ đăng video Tiếng Việt ('vi').")
    clean_lang = "vi" if lang == "vi" else None
    qa_path = output_paths(project_dir, clean_lang)["qa_report"]
    if not qa_path.is_file() and clean_lang == "vi":
        fallback_qa = output_paths(project_dir, None)["qa_report"]
        if fallback_qa.is_file():
            qa_path = fallback_qa
    if not qa_path.is_file():
        label = f" ({clean_lang})" if clean_lang else ""
        raise PublishError(f"Auto-QA report{label} missing. Run --stage qa first.")
    report = json.loads(qa_path.read_text(encoding="utf-8-sig"))
    project_path = project_dir / "project.json"
    locked = project_path.is_file() and json.loads(
        project_path.read_text(encoding="utf-8-sig")
    ).get("pipeline", {}).get("locked_2d")
    if (locked or "az_review" in report) and not (report.get("az_review") or {}).get("passed"):
        raise PublishError("Cần đánh giá AI đạt yêu cầu cho bản xuất 2D trước khi đăng.")
    if video_sha256 and report.get("video_sha256") and report["video_sha256"] != video_sha256:
        raise PublishError("Video đã thay đổi sau khi kiểm tra. Chạy lại QA.")
    if report.get("renderer") == "threads_gameplay" and not report.get("thread_inputs"):
        raise PublishError("Dựng lại video Threads để đo QA và tạo timeline.")
    status = report.get("status")
    if status != "passed" and not (status == "warning" and allow_qa_override):
        raise PublishError(f"Auto-QA status is '{status}' (must be 'passed' before publishing).")
    gate = report.get("release_gate")
    if isinstance(gate, dict) and not gate.get("passed") and not allow_qa_override:
        c_score = gate.get("creative_score", 0)
        w_score = gate.get("weakest_scene_score", 0)
        raise PublishError(
            f"Release QC gate blocked publish (creative={c_score}/100, weakest_scene={w_score}/100; "
            "need >=85 & >=75 or explicit override)."
        )


def force_private_unverified_enabled() -> bool:
    return env("FORCE_PRIVATE_UNVERIFIED", "false").lower() in {"1", "true", "yes", "on"}


def can_schedule(channel: dict[str, Any]) -> bool:
    """Public/unlisted/scheduled allowed unless an unaudited channel is locked by FORCE_PRIVATE_UNVERIFIED."""
    return bool(channel.get("is_verified_audit")) or not force_private_unverified_enabled()


def resolve_privacy_payload(
    mode: str,
    scheduled_at: str | None,
    is_verified_audit: bool,
    force_private_unverified: bool | None = None,
) -> tuple[dict[str, Any], str | None]:
    """Resolve YouTube privacyStatus; only force private when FORCE_PRIVATE_UNVERIFIED is true."""
    if force_private_unverified is None:
        force_private_unverified = force_private_unverified_enabled()
    if not is_verified_audit and force_private_unverified:
        notice = (
            "Channel OAuth app is not audit-verified: forced privacyStatus='private' without publishAt. "
            "Open YouTube Studio to switch the video to Public."
        )
        return {"privacyStatus": "private", "selfDeclaredMadeForKids": False}, notice

    if mode == "scheduled" and scheduled_at:
        return {
            "privacyStatus": "private",
            "publishAt": scheduled_at,
            "selfDeclaredMadeForKids": False,
        }, None
    if mode == "unlisted":
        return {"privacyStatus": "unlisted", "selfDeclaredMadeForKids": False}, None
    if mode == "public":
        return {"privacyStatus": "public", "selfDeclaredMadeForKids": False}, None
    return {"privacyStatus": "private", "selfDeclaredMadeForKids": False}, None


def _is_invalid_grant(exc: Exception) -> bool:
    return "invalid_grant" in str(exc).lower()


def _is_transient_error(exc: Exception) -> bool:
    resp = getattr(exc, "resp", None)
    status = getattr(resp, "status", None)
    if isinstance(status, int) and (status >= 500 or status == 429):
        return True
    return isinstance(exc, (OSError, TimeoutError, ConnectionError))


def _refresh_with_scope_fallback(creds_factory, token_data: dict[str, Any], initial_scopes: list[str], request_cls):
    """Refresh OAuth credentials, narrowing stale scopes on invalid_scope so uploads never break."""
    candidates: list[list[str] | None] = [initial_scopes]
    # Omitting scope (None) asks Google to refresh strictly with the token's originally granted scopes.
    candidates.append(None)
    core_no_comment = [s for s in initial_scopes if s != COMMENT_SCOPE]
    if core_no_comment and core_no_comment != initial_scopes:
        candidates.append(core_no_comment)
    upload_readonly = [
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube.readonly",
    ]
    if upload_readonly != initial_scopes:
        candidates.append(upload_readonly)
    upload_only = ["https://www.googleapis.com/auth/youtube.upload"]
    candidates.append(upload_only)

    last_exc: Exception | None = None
    for cand in candidates:
        info = {k: v for k, v in token_data.items() if k not in ("scopes", "scope")} if cand is None else token_data
        creds = creds_factory(info, cand)
        if not (creds.expired and creds.refresh_token):
            return creds
        try:
            creds.refresh(request_cls())
            return creds
        except Exception as exc:
            last_exc = exc
            if "invalid_scope" not in str(exc).lower():
                raise
    assert last_exc is not None
    raise last_exc


def _default_youtube_client(token_data: dict[str, Any]):
    from google.auth.transport.requests import Request as GoogleRequest
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    # Use ONLY scopes originally granted on the token so refresh never fails with invalid_scope
    # when new optional scopes (e.g. youtube.force-ssl for auto-comments) are added later.
    granted = token_data.get("scopes")
    if isinstance(granted, str):
        scopes = granted.split()
    elif isinstance(granted, (list, tuple)) and granted:
        scopes = [str(s) for s in granted if s]
    else:
        scopes = list(YOUTUBE_SCOPES)
    creds = _refresh_with_scope_fallback(Credentials.from_authorized_user_info, token_data, scopes, GoogleRequest)
    return build("youtube", "v3", credentials=creds), json.loads(creds.to_json())


def build_auth_url(
    client_secrets_file: Path,
    redirect_uri: str,
    state: str | None = None,
    code_verifier: str | None = None,
) -> tuple[str, str]:
    from google_auth_oauthlib.flow import Flow

    if not client_secrets_file.is_file():
        raise PublishError(f"Google OAuth client_secret.json not found at {client_secrets_file}")
    flow = Flow.from_client_secrets_file(
        str(client_secrets_file),
        scopes=YOUTUBE_SCOPES,
        redirect_uri=redirect_uri,
        code_verifier=code_verifier,
        autogenerate_code_verifier=False,
    )
    auth_url, returned_state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="select_account consent",
        state=state,
    )
    return auth_url, returned_state


def exchange_code_for_channel(
    client_secrets_file: Path,
    redirect_uri: str,
    code: str,
    code_verifier: str | None = None,
) -> dict[str, Any]:
    from google_auth_oauthlib.flow import Flow
    from googleapiclient.discovery import build

    os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")
    flow = Flow.from_client_secrets_file(
        str(client_secrets_file),
        scopes=YOUTUBE_SCOPES,
        redirect_uri=redirect_uri,
        code_verifier=code_verifier,
        autogenerate_code_verifier=False,
    )
    flow.fetch_token(code=code)
    creds = flow.credentials
    yt = build("youtube", "v3", credentials=creds)
    resp = yt.channels().list(part="snippet", mine=True).execute()
    items = resp.get("items") or []
    if not items:
        raise PublishError("No YouTube channel found on the authenticated Google account.")
    ch = items[0]
    snippet = ch.get("snippet", {}) or {}
    thumbs = snippet.get("thumbnails", {}) or {}
    avatar_url = (thumbs.get("default") or thumbs.get("medium") or {}).get("url") or ""
    return {
        "channel_id": ch["id"],
        "title": snippet.get("title") or ch["id"],
        "avatar_url": avatar_url,
        "token_data": json.loads(creds.to_json()),
    }


def compose_channel_metadata(
    description: str,
    tags: list[str] | None,
    channel: dict[str, Any],
) -> tuple[str, list[str], str]:
    """Merge per-video description/tags with channel-level upload defaults."""
    base = (description or "").strip()
    footer = str(channel.get("default_description_footer") or "").strip()
    first_footer_line = next((ln.strip() for ln in footer.splitlines() if ln.strip()), "")
    already_has_footer = bool(
        footer
        and (
            footer in base
            or (len(first_footer_line) >= 24 and first_footer_line in base)
        )
    )
    if footer and not already_has_footer:
        final_desc = f"{base}\n\n---\n{footer}" if base else footer
    else:
        final_desc = base
    final_desc = final_desc[:5000]

    combined_tags: list[str] = []
    seen: set[str] = set()
    total_len = 0
    for item in list(tags or []) + list(channel.get("default_tags") or []):
        tag = " ".join(str(item).lstrip("#").split()).strip()
        if not tag:
            continue
        key = tag.lower()
        if key in seen:
            continue
        added = len(tag) + (1 if combined_tags else 0)
        if total_len + added > 450:
            break
        seen.add(key)
        combined_tags.append(tag)
        total_len += added

    category_id = str(channel.get("default_category_id") or "22").strip() or "22"
    return final_desc, combined_tags, category_id


def fetch_channel_snippet(
    channel: dict[str, Any],
    db: Any,
    secret_key: bytes | None = None,
    youtube_client_factory: Callable[[dict[str, Any]], tuple[Any, dict[str, Any] | None]] | None = None,
) -> dict[str, Any]:
    """Fetch live YouTube channel snippet (title, description, avatar_url) using stored OAuth token."""
    channel_id = str(channel["id"])
    key = secret_key or get_or_create_secret_key()
    token_data = decrypt_token(channel["encrypted_token"], key)
    factory = youtube_client_factory or _default_youtube_client

    try:
        yt, refreshed_token = factory(token_data)
    except Exception as exc:
        if _is_invalid_grant(exc):
            db.mark_channel_status(channel_id, "TOKEN_EXPIRED")
            raise TokenExpiredError("YouTube OAuth token expired (invalid_grant). Please reconnect the channel.") from exc
        raise

    if refreshed_token:
        db.update_channel_token(channel_id, encrypt_token(refreshed_token, key), status="ACTIVE")

    resp = yt.channels().list(part="snippet", mine=True).execute()
    items = resp.get("items") or []
    if not items:
        raise PublishError("No YouTube channel found for the stored OAuth token.")
    ch = items[0]
    snippet = ch.get("snippet", {}) or {}
    thumbs = snippet.get("thumbnails", {}) or {}
    avatar_url = (thumbs.get("default") or thumbs.get("medium") or {}).get("url") or ""
    return {
        "channel_id": ch["id"],
        "title": snippet.get("title") or ch["id"],
        "description": str(snippet.get("description") or "").strip(),
        "avatar_url": avatar_url,
    }


def _video_status(status: dict[str, Any]) -> dict[str, str]:
    privacy = str(status.get("privacyStatus") or "")
    return {
        "youtube_privacy_status": privacy,
        "youtube_publish_at": str(status.get("publishAt") or "") if privacy == "private" else "",
        "youtube_upload_status": str(status.get("uploadStatus") or ""),
        "youtube_status_reason": str(status.get("failureReason") or status.get("rejectionReason") or ""),
    }


def sync_channel_video_statuses(
    channel_id: str,
    db: Any,
    *,
    secret_key: bytes | None = None,
    youtube_client_factory: Callable[[dict[str, Any]], tuple[Any, dict[str, Any] | None]] | None = None,
    video_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Read YouTube status in batches, keeping the requested and confirmed release times separate."""
    channel = db.get_channel(channel_id, include_token=True)
    if not channel:
        raise PublishError(f"YouTube channel '{channel_id}' not found.")

    schedules = db.list_schedules(channel_id=channel_id, uploads_only=True, limit=-1)
    if video_ids is not None:
        schedules = [s for s in schedules if s["youtube_video_id"] in video_ids]
    if not schedules:
        return {"channel_id": channel_id, "checked": 0, "updated": 0, "statuses": {}, "unavailable": 0}

    key = secret_key or get_or_create_secret_key()
    token_data = decrypt_token(channel["encrypted_token"], key)
    factory = youtube_client_factory or _default_youtube_client
    try:
        yt, refreshed_token = factory(token_data)
    except Exception as exc:
        if _is_invalid_grant(exc):
            db.mark_channel_status(channel_id, "TOKEN_EXPIRED")
            raise TokenExpiredError("YouTube OAuth token expired (invalid_grant). Please reconnect the channel.") from exc
        raise

    if refreshed_token:
        db.update_channel_token(channel_id, encrypt_token(refreshed_token, key), status="ACTIVE")

    unique_ids = list(dict.fromkeys(str(s["youtube_video_id"]) for s in schedules))
    statuses: dict[str, str] = {}
    details: dict[str, dict[str, str]] = {}
    day = pacific_today_str()
    for i in range(0, len(unique_ids), 50):
        batch = unique_ids[i : i + 50]
        if db.get_channel_quota_used(channel_id, day) >= DAILY_QUOTA_LIMIT:
            raise PublishError("Đã hết hạn mức đọc YouTube hôm nay.")
        try:
            resp = yt.videos().list(part="status", id=",".join(batch)).execute()
        except Exception as exc:
            if _is_invalid_grant(exc) or getattr(getattr(exc, "resp", None), "status", None) == 401:
                db.mark_channel_status(channel_id, "TOKEN_EXPIRED")
                raise TokenExpiredError("Cần kết nối lại kênh YouTube.") from exc
            raise
        db.add_channel_quota_used(channel_id, day, 1, is_upload=False)
        for item in resp.get("items") or []:
            vid = str(item.get("id") or "")
            privacy = str((item.get("status") or {}).get("privacyStatus") or "")
            if vid in batch:
                details[vid] = _video_status(item.get("status") or {})
                if privacy:
                    statuses[vid] = privacy

    now_iso = datetime.now(timezone.utc).isoformat()
    updated = 0
    comments_posted = 0
    for sched in schedules:
        vid = str(sched["youtube_video_id"])
        if vid not in details:
            db.update_schedule(sched["id"], youtube_upload_status="unavailable",
                               youtube_status_reason="missing", last_synced_at=now_iso)
            continue
        state = details[vid]
        db.update_schedule(sched["id"], **state, last_synced_at=now_iso)
        updated += 1
        if (state["youtube_privacy_status"] in ("public", "unlisted")
                and state["youtube_upload_status"] not in ("failed", "rejected", "deleted", "uploaded")
                and sched.get("first_comment_text") and db.claim_comment(sched["id"])):
            try:
                cres = post_first_comment(
                    vid, channel, db, sched["first_comment_text"], secret_key=key,
                    youtube_client_factory=lambda _t: (yt, None),
                )
            except Exception as exc:
                cres = {"status": "FAILED", "error": str(exc)}
            if cres.get("ok") and cres.get("comment_id"):
                cid = str(cres["comment_id"])
                db.update_schedule(sched["id"], comment_status="POSTED", comment_id=cid,
                                   first_comment_id=cid, first_comment_posted_at=now_iso, comment_error="")
                comments_posted += 1
            else:
                db.update_schedule(sched["id"], comment_status=cres.get("status") or "SKIPPED",
                                   comment_error=str(cres.get("error") or cres.get("reason") or ""))

    return {
        "channel_id": channel_id,
        "checked": len(unique_ids),
        "updated": updated,
        "comments_posted": comments_posted,
        "unavailable": len(unique_ids) - len(details),
        "statuses": statuses,
    }


def _has_comment_scope(token_data: dict[str, Any]) -> bool:
    scopes = token_data.get("scopes") or []
    if isinstance(scopes, (list, tuple, set)):
        return COMMENT_SCOPE in scopes
    if isinstance(scopes, str):
        return COMMENT_SCOPE in scopes.split()
    return False


def build_default_first_comment(title: str, hook_text: str = "") -> str:
    """Zero-token deterministic fallback comment when SEO pinned_comment is absent."""
    topic = (title or "").strip().rstrip("?!.…")
    if topic:
        return f"Bạn thấy sự thật về “{topic}” thế nào? Bình luận bên dưới nhé!"[:300]
    hook = (hook_text or "").strip()
    if hook:
        return f"{hook[:180]} — Bạn từng gặp chuyện này chưa?"[:300]
    return "Bạn thấy sự thật này thế nào? Bình luận bên dưới để cùng bàn luận nhé!"


def get_video_privacy_status(
    channel_id: str,
    video_id: str,
    db: Any = None,
    *,
    secret_key: bytes | None = None,
    youtube_client_factory: Callable[[dict[str, Any]], tuple[Any, dict[str, Any] | None]] | None = None,
) -> str:
    """Query live privacyStatus ('public'|'unlisted'|'private') via videos.list(part='status') (1 unit)."""
    vid = (video_id or "").strip()
    if not vid:
        return ""
    if db is None:
        import sys

        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from api.db import JobDB
        from api.paths import get_db_path

        db = JobDB(get_db_path(ROOT))
    ch = db.get_channel(channel_id, include_token=True)
    if not ch or not ch.get("encrypted_token"):
        return ""
    key = secret_key or get_or_create_secret_key()
    token_data = decrypt_token(ch["encrypted_token"], key)
    factory = youtube_client_factory or _default_youtube_client
    yt, refreshed_token = factory(token_data)
    if refreshed_token:
        db.update_channel_token(channel_id, encrypt_token(refreshed_token, key), status="ACTIVE")
    resp = yt.videos().list(part="status", id=vid).execute()
    items = resp.get("items") or []
    if not items:
        return ""
    pt_day = pacific_today_str()
    try:
        db.add_channel_quota_used(channel_id, pt_day, 1, is_upload=False)
    except TypeError:
        db.add_channel_quota_used(channel_id, pt_day, 1)
    return str(((items[0] or {}).get("status") or {}).get("privacyStatus") or "").strip().lower()


def post_first_comment(
    video_id: str,
    channel: dict[str, Any],
    db: Any,
    comment_text: str,
    *,
    secret_key: bytes | None = None,
    youtube_client_factory: Callable[[dict[str, Any]], tuple[Any, dict[str, Any] | None]] | None = None,
) -> dict[str, Any]:
    """Post top-level comment via commentThreads.insert (50 quota units). Soft-fails on missing scope/API error."""
    text = (comment_text or "").strip()[:500]
    vid = (video_id or "").strip()
    if not vid or not text:
        return {"ok": False, "status": "SKIPPED", "reason": "empty"}

    channel_id = str(channel["id"])
    enc_token = channel.get("encrypted_token")
    if not enc_token:
        full_ch = db.get_channel(channel_id, include_token=True) or {}
        enc_token = full_ch.get("encrypted_token")
    if not enc_token:
        return {"ok": False, "status": "SKIPPED", "reason": "missing_token"}

    key = secret_key or get_or_create_secret_key()
    token_data = decrypt_token(enc_token, key)
    if not _has_comment_scope(token_data):
        return {"ok": False, "status": "SKIPPED", "reason": "scope_missing", "error": "Missing youtube.force-ssl scope"}

    pt_day = pacific_today_str()
    try:
        used = int(db.get_channel_quota_used(channel_id, pt_day) or 0)
        if DAILY_QUOTA_LIMIT - used < COMMENT_QUOTA_COST:
            return {"ok": False, "status": "SKIPPED", "reason": "quota_low", "error": "Remaining quota < 50 units"}
    except Exception:
        pass

    factory = youtube_client_factory or _default_youtube_client
    try:
        yt, refreshed_token = factory(token_data)
        if refreshed_token:
            db.update_channel_token(channel_id, encrypt_token(refreshed_token, key), status="ACTIVE")
        resp = (
            yt.commentThreads()
            .insert(
                part="snippet",
                body={
                    "snippet": {
                        "videoId": vid,
                        "topLevelComment": {"snippet": {"textOriginal": text}},
                    }
                },
            )
            .execute()
        )
    except Exception as exc:
        err_l = str(exc).lower()
        if _is_invalid_grant(exc):
            db.mark_channel_status(channel_id, "TOKEN_EXPIRED")
        if any(k in err_l for k in ("insufficientpermissions", "insufficient permission", "invalid_scope", "forbidden")):
            return {"ok": False, "status": "SKIPPED", "reason": "scope_missing", "error": str(exc)}
        return {"ok": False, "status": "FAILED", "reason": "api_error", "error": str(exc)}

    try:
        db.add_channel_quota_used(channel_id, pt_day, COMMENT_QUOTA_COST, is_upload=False)
    except TypeError:
        db.add_channel_quota_used(channel_id, pt_day, COMMENT_QUOTA_COST)
    return {"ok": True, "status": "POSTED", "comment_id": str(resp.get("id") or "")}


def upload_video(
    project_dir: Path,
    channel: dict[str, Any],
    db: Any,
    *,
    title: str,
    description: str = "",
    tags: list[str] | None = None,
    mode: str = "private_draft",
    scheduled_at: str | None = None,
    allow_qa_override: bool = False,
    upload_thumbnail: bool = True,
    lang: str | None = None,
    secret_key: bytes | None = None,
    youtube_client_factory: Callable[[dict[str, Any]], tuple[Any, dict[str, Any] | None]] | None = None,
    progress_cb: Callable[[int, str], None] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    max_retries: int = 3,
    schedule_id: str | None = None,
) -> dict[str, Any]:
    """Safely validate QA, idempotency, quota, audit flag, and run resumable upload."""
    from localization import output_paths

    project_dir = Path(project_dir).resolve()
    if lang not in (None, "", "vi"):
        raise PublishError("Phiên bản thuần Việt chỉ hỗ trợ đăng video Tiếng Việt ('vi').")
    clean_lang = "vi" if lang == "vi" else None
    pmap = output_paths(project_dir, clean_lang)
    video_path = pmap["video"]
    if not video_path.is_file() and clean_lang == "vi":
        fallback_video = project_dir / "output.mp4"
        if fallback_video.is_file():
            video_path = fallback_video
    if not video_path.is_file():
        raise PublishError(f"Rendered video not found: {video_path}")

    channel_id = str(channel["id"])
    idem_key = compute_idempotency_key(video_path, channel_id)
    check_qa_gate(project_dir, allow_qa_override=allow_qa_override, lang=clean_lang,
                  video_sha256=idem_key.split(":")[0])
    existing = db.find_uploaded_by_idempotency(idem_key)
    if existing:
        return {
            "duplicate": True,
            "youtube_video_id": existing["youtube_video_id"],
            "duplicate_of_schedule_id": existing["id"],
            "idempotency_key": idem_key,
            "audit_notice": None,
        }

    snapshot = None
    if schedule_id:
        from retention_analyzer import retention_snapshot

        try:
            snapshot = retention_snapshot(project_dir, clean_lang)
        except (OSError, ValueError, TypeError, AttributeError, IndexError):
            # Upload remains available for legacy projects without scene data.
            pass
    thumb_path = pmap["thumbnail"]
    if not thumb_path.is_file():
        thumb_path = project_dir / ".build_tmp" / "thumbnail.jpg"
    use_thumb = bool(upload_thumbnail and thumb_path.is_file() and thumb_path.stat().st_size < 2 * 1024 * 1024)
    needed_units = UPLOAD_QUOTA_COST + (THUMBNAIL_QUOTA_COST if use_thumb else 0)
    pt_day = pacific_today_str()
    used_units = db.get_channel_quota_used(channel_id, pt_day)
    if used_units + needed_units > DAILY_QUOTA_LIMIT:
        raise PublishError(
            f"YouTube daily quota exceeded for channel {channel_id} ({used_units}/{DAILY_QUOTA_LIMIT} used on {pt_day} PT; need {needed_units})."
        )

    status_body, audit_notice = resolve_privacy_payload(
        mode=mode,
        scheduled_at=scheduled_at,
        is_verified_audit=bool(channel.get("is_verified_audit")),
    )

    key = secret_key or get_or_create_secret_key()
    token_data = decrypt_token(channel["encrypted_token"], key)
    factory = youtube_client_factory or _default_youtube_client

    try:
        yt, refreshed_token = factory(token_data)
    except Exception as exc:
        if _is_invalid_grant(exc):
            db.mark_channel_status(channel_id, "TOKEN_EXPIRED")
            raise TokenExpiredError("YouTube OAuth token expired (invalid_grant). Please reconnect the channel.") from exc
        raise

    if refreshed_token:
        db.update_channel_token(channel_id, encrypt_token(refreshed_token, key), status="ACTIVE")

    from googleapiclient.http import MediaFileUpload

    final_desc, final_tags, final_category = compose_channel_metadata(description, tags, channel)
    snippet: dict[str, Any] = {
        "title": title[:100],
        "description": final_desc,
        "tags": final_tags,
        "categoryId": final_category,
        "defaultLanguage": "vi",
        "defaultAudioLanguage": "vi",
    }
    body = {
        "snippet": snippet,
        "status": status_body,
    }
    if status_body.get("publishAt"):
        when = datetime.fromisoformat(scheduled_at.replace("Z", "+00:00"))
        if when.tzinfo is None or when <= datetime.now(timezone.utc):
            raise PublishError("Giờ đăng đã qua hoặc thiếu múi giờ. Chọn giờ mới.")
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", chunksize=CHUNK_SIZE_BYTES, resumable=True)
    request = yt.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    attempt = 0
    retry_delays = (5, 15, 45)
    try:
        if schedule_id:
            # Reserve the unique video/channel key before the first network write.
            if not db.update_schedule(schedule_id, expected_status="UPLOADING", idempotency_key=idem_key):
                raise PublishError("Lịch đăng đã bị hủy.")
        while response is None:
            try:
                status, response = request.next_chunk()
                attempt = 0
                if status is not None:
                    pct = int(round(status.progress() * 100))
                    if progress_cb:
                        progress_cb(pct, f"Uploading to YouTube: {pct}%")
                    else:
                        print(f"[PROGRESS] {pct}%", flush=True)
            except Exception as exc:
                if _is_invalid_grant(exc):
                    db.mark_channel_status(channel_id, "TOKEN_EXPIRED")
                    raise TokenExpiredError("YouTube OAuth token expired (invalid_grant).") from exc
                if _is_transient_error(exc) and attempt < max_retries:
                    delay = retry_delays[min(attempt, len(retry_delays) - 1)]
                    attempt += 1
                    sleep_fn(delay)
                    continue
                raise PublishError(f"YouTube upload failed: {exc}") from exc
    finally:
        fd = getattr(media, "_fd", None)
        if fd is not None and hasattr(fd, "close"):
            try:
                fd.close()
            except OSError:
                pass

    video_id = response.get("id")
    if not video_id:
        raise PublishError("YouTube API returned no video ID.")

    returned = response.get("status") or {}
    video_status = _video_status(returned)
    if not video_status["youtube_privacy_status"]:
        video_status["youtube_privacy_status"] = status_body["privacyStatus"]
    if schedule_id:
        db.update_schedule(schedule_id, status="UPLOADED", youtube_video_id=video_id,
                           **video_status, last_synced_at=datetime.now(timezone.utc).isoformat() if returned else "",
                           error=audit_notice)
        if snapshot:
            try:
                db.save_retention(video_id, snapshot)
            except Exception:
                import logging
                logging.getLogger(__name__).warning("Không lưu được mốc cảnh của %s", video_id, exc_info=True)
    actual_units = UPLOAD_QUOTA_COST
    if use_thumb:
        thumb_media = None
        try:
            thumb_media = MediaFileUpload(str(thumb_path), mimetype="image/jpeg")
            yt.thumbnails().set(videoId=video_id, media_body=thumb_media).execute()
            actual_units += THUMBNAIL_QUOTA_COST
        except Exception:
            # Preserve the successful upload and surface the thumbnail failure separately.
            if schedule_id:
                db.update_schedule(schedule_id, error="Video đã tải lên. Ảnh bìa chưa được cập nhật trên YouTube.")
        finally:
            tfd = getattr(thumb_media, "_fd", None)
            if tfd is not None and hasattr(tfd, "close"):
                try:
                    tfd.close()
                except OSError:
                    pass

    try:
        db.add_channel_quota_used(channel_id, pt_day, actual_units, is_upload=True)
    except TypeError:
        db.add_channel_quota_used(channel_id, pt_day, actual_units)
    if progress_cb:
        progress_cb(100, f"Uploaded YouTube video {video_id}")
    else:
        print(f"[PROGRESS] 100% video_id={video_id}", flush=True)

    return {
        "duplicate": False,
        "youtube_video_id": video_id,
        "idempotency_key": idem_key,
        "privacy_status": video_status["youtube_privacy_status"],
        "upload_status": video_status["youtube_upload_status"],
        "quota_used": actual_units,
        "audit_notice": audit_notice,
    }


def cleanup_uploaded_project_media(
    project_dir: Path,
    youtube_video_id: str = "",
    *,
    keep_backgrounds: bool = True,
) -> dict[str, Any]:
    """PA 3 Smart Retention: delete heavy MP4/.build_tmp after upload; optionally keep scenes/*_bg.png for $0 edits."""
    import shutil

    project_dir = Path(project_dir).resolve()
    freed_bytes = 0
    removed: list[str] = []

    def _unlink(path: Path) -> None:
        nonlocal freed_bytes
        if not path.is_file():
            return
        try:
            size = path.stat().st_size
            path.unlink()
            freed_bytes += size
            removed.append(path.name)
        except OSError:
            pass

    for mp4_name in ("output.mp4", "output_vi.mp4", "output_en.mp4"):
        _unlink(project_dir / mp4_name)

    scenes_dir = project_dir / "scenes"
    if scenes_dir.is_dir():
        for f in list(scenes_dir.iterdir()):
            if not f.is_file():
                continue
            ext = f.suffix.lower()
            if ext not in {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mov", ".webm", ".wav", ".mp3"}:
                continue
            if keep_backgrounds and f.name.endswith("_bg.png"):
                continue
            _unlink(f)

    build_tmp = project_dir / ".build_tmp"
    if build_tmp.is_dir():
        try:
            tmp_size = sum(p.stat().st_size for p in build_tmp.rglob("*") if p.is_file())
            shutil.rmtree(build_tmp)
            freed_bytes += tmp_size
            removed.append(".build_tmp/")
        except OSError:
            pass

    proj_json = project_dir / "project.json"
    if proj_json.is_file():
        try:
            data = json.loads(proj_json.read_text(encoding="utf-8-sig"))
            meta = data.setdefault("meta", {})
            meta["media_cleaned_at"] = datetime.now(timezone.utc).isoformat()
            meta["media_tier"] = "backgrounds_only" if keep_backgrounds else "metadata_only"
            if youtube_video_id:
                meta["youtube_video_id"] = youtube_video_id
            tmp = proj_json.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(proj_json)
        except (OSError, ValueError):
            pass

    return {"freed_mb": round(freed_bytes / (1024 * 1024), 2), "removed_count": len(removed)}


def sweep_old_public_media(
    projects_dir: Path,
    db: Any,
    *,
    max_age_days: int = 7,
    now: datetime | None = None,
) -> dict[str, Any]:
    """PA 3 Phase 2: fully delete remaining scenes/*_bg.png for public YouTube videos older than max_age_days."""
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=max_age_days)
    freed_mb = 0.0
    swept = 0
    for sched in db.list_schedules(limit=500):
        if sched.get("status") != "UPLOADED" or not sched.get("youtube_video_id"):
            continue
        if str(sched.get("youtube_privacy_status") or "").lower() != "public":
            continue
        ts = str(sched.get("updated_at") or sched.get("created_at") or "").strip()
        if not ts:
            continue
        try:
            dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            dt = dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        if dt > cutoff:
            continue
        pdir = Path(projects_dir) / str(sched["project_slug"])
        if not (pdir / "scenes").is_dir():
            continue
        if not any((pdir / "scenes").iterdir()):
            continue
        res = cleanup_uploaded_project_media(
            pdir,
            youtube_video_id=str(sched["youtube_video_id"]),
            keep_backgrounds=False,
        )
        freed_mb += float(res.get("freed_mb") or 0.0)
        swept += 1
    return {"swept": swept, "freed_mb": round(freed_mb, 2)}


def publish_from_cli(
    project_json_path: Path,
    channel_id: str,
    mode: str = "private_draft",
    schedule_id: str | None = None,
    publish_job_id: str | None = None,
    allow_qa_override: bool = False,
    lang: str | None = None,
) -> dict[str, Any]:
    """CLI entrypoint called by `main.py --stage publish` and JobManager."""
    import sys

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from api.db import JobDB
    from api.paths import get_db_path
    from localization import output_paths

    project_dir = Path(project_json_path).resolve().parent
    db = JobDB(get_db_path(ROOT))
    channel = db.get_channel(channel_id)
    if not channel:
        raise PublishError(f"YouTube channel '{channel_id}' is not connected.")

    sched = db.get_schedule(schedule_id) if schedule_id else None
    if schedule_id and (not sched or sched["channel_id"] != channel_id or sched["project_slug"] != project_dir.name):
        raise PublishError("Lịch đăng không khớp với dự án hoặc kênh.")
    effective_lang = lang or ((sched or {}).get("language") or None)
    if effective_lang not in (None, "", "vi"):
        raise PublishError("Phiên bản thuần Việt chỉ hỗ trợ đăng video Tiếng Việt ('vi').")
    effective_lang = "vi" if effective_lang == "vi" else None

    pmap = output_paths(project_dir, effective_lang)
    seo_path = pmap["seo"] if pmap["seo"].is_file() else (project_dir / ".build_tmp" / "seo.json")
    seo = json.loads(seo_path.read_text(encoding="utf-8-sig")) if seo_path.is_file() else {}
    proj = json.loads(Path(project_json_path).read_text(encoding="utf-8-sig"))
    approved = (sched or {}).get("approved_video_sha256")
    if proj.get("engine") == "threads_gameplay":
        video = pmap["video"]
        if not video.is_file():
            raise PublishError("Chưa dựng video Threads.")
        with video.open("rb") as stream:
            verify_approved_video(project_dir, proj, approved if sched else proj.get("approved_video_sha256"),
                                  hashlib.file_digest(stream, "sha256").hexdigest())
    if approved is not None and approved != proj.get("approved_video_sha256"):
        raise PublishError("Lịch này thuộc bản dựng khác. Tạo lịch mới cho video đã duyệt.")
    if "approved_video_sha256" in proj:
        from localization import summarize_project_localizations

        summary = summarize_project_localizations(project_dir, proj, project_dir.name)
        qa = pmap["qa_report"]
        if not qa.is_file():
            qa = output_paths(project_dir, None)["qa_report"]
        report = json.loads(qa.read_text(encoding="utf-8-sig")) if qa.is_file() else {}
        if summary["needs_rerender"] or report.get("video_sha256", "") != proj["approved_video_sha256"]:
            raise PublishError("Bản dựng đã thay đổi. Hãy dựng và duyệt lại video.")
    loc_meta = (
        (proj.get("localizations", {}).get(effective_lang, {}) or {}).get("metadata", {})
        if effective_lang
        else {}
    )

    title = (
        (sched or {}).get("title")
        or seo.get("selected_title")
        or loc_meta.get("title")
        or proj.get("meta", {}).get("title")
        or project_dir.name
    )
    description = (sched or {}).get("description") or seo.get("description") or loc_meta.get("description") or ""
    tags = (sched or {}).get("tags") or seo.get("tags") or loc_meta.get("tags") or []
    scheduled_at = (sched or {}).get("scheduled_at")
    effective_mode = (sched or {}).get("mode") or mode

    if sched:
        if publish_job_id:
            job = db.get_job(publish_job_id)
            if (not job or job["status"] != "RUNNING" or job["params"].get("schedule_id") != schedule_id
                    or sched["status"] != "UPLOADING" or sched.get("idempotency_key")):
                raise PublishError("Job đăng video không còn hiệu lực.")
        elif (sched["status"] not in {"DRAFT", "QUEUED", "FAILED"} or sched.get("idempotency_key")
              or not db.update_schedule(schedule_id, expected_status=sched["status"], status="UPLOADING", error=None)):
            raise PublishError("Lịch đang xử lý, đã đăng hoặc cần đối soát.")
        if not can_schedule(channel):
            effective_mode, scheduled_at = "private_draft", None
            db.update_schedule(schedule_id, mode=effective_mode, scheduled_at=None)

    try:
        result = upload_video(
            project_dir=project_dir,
            channel=channel,
            db=db,
            title=title,
            description=description,
            tags=tags,
            mode=effective_mode,
            scheduled_at=scheduled_at,
            allow_qa_override=allow_qa_override,
            lang=effective_lang,
            schedule_id=schedule_id,
        )
    except Exception as exc:
        if sched:
            db.update_schedule(sched["id"], expected_status="UPLOADING", status="FAILED", error=str(exc))
        raise

    if sched:
        if result.get("duplicate"):
            db.update_schedule(
                sched["id"],
                status="SKIPPED_DUPLICATE",
                youtube_video_id=result["youtube_video_id"],
                duplicate_of_schedule_id=result.get("duplicate_of_schedule_id") or "",
                error="Video này đã được đăng trước đó trên kênh này (đã bỏ qua upload trùng để tiết kiệm quota).",
            )
        elif db.get_schedule(sched["id"])["status"] != "UPLOADED":
            db.update_schedule(
                sched["id"],
                status="UPLOADED",
                youtube_video_id=result["youtube_video_id"],
                youtube_privacy_status=result.get("privacy_status") or "",
                idempotency_key=result["idempotency_key"],
                error=result.get("audit_notice"),
            )
    # PA 1: Auto-post first comment immediately if video is public/unlisted (private/scheduled posts later on sync).
    if not result.get("duplicate") and result.get("youtube_video_id"):
        if sched is not None:
            comment_text = str(sched.get("first_comment_text") or "").strip()
        else:
            comment_text = str(seo.get("pinned_comment") or "").strip() or build_default_first_comment(title)
        already_commented = bool(str((sched or {}).get("first_comment_id") or (sched or {}).get("comment_id") or "").strip())
        if (comment_text and not already_commented and result.get("privacy_status") in ("public", "unlisted")
                and result.get("upload_status") not in ("uploaded", "failed", "rejected", "deleted")
                and (not sched or db.claim_comment(sched["id"]))):
            try:
                cres = post_first_comment(
                    str(result["youtube_video_id"]),
                    channel,
                    db,
                    comment_text,
                )
                result["first_comment"] = cres
                if cres.get("ok") and cres.get("comment_id") and sched:
                    cid = str(cres["comment_id"])
                    db.update_schedule(
                        sched["id"],
                        first_comment_id=cid,
                        comment_id=cid,
                        comment_status="POSTED",
                        comment_error="",
                        first_comment_posted_at=datetime.now(timezone.utc).isoformat(),
                    )
                    print(f"[COMMENT] Posted first comment ({cid}) on {result['youtube_video_id']}", flush=True)
                elif not cres.get("ok"):
                    if sched:
                        db.update_schedule(
                            sched["id"],
                            comment_status=str(cres.get("status") or "SKIPPED"),
                            comment_error=str(cres.get("error") or cres.get("reason") or ""),
                        )
                    print(f"[WARN] First comment skipped ({cres.get('reason')}): {cres.get('error', '')}", flush=True)
            except Exception as exc:
                if sched:
                    db.update_schedule(sched["id"], comment_status="FAILED", comment_error=str(exc))
                print(f"[WARN] First comment failed (upload still OK): {exc}", flush=True)
        elif comment_text and not already_commented and sched and (
            result.get("privacy_status") == "private" or result.get("upload_status") == "uploaded"
        ):
            db.update_schedule(sched["id"], expected_comment_status="NONE", comment_status="PENDING", comment_error="")
    # Other schedules and future edits still need the local render and source media.
    return result
