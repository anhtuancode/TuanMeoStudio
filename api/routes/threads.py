"""Routes for Threads 1-Click Topic Inbox, AI Comment Curator & Multi-Voice Gameplay Shorts."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, Field

from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from api.paths import safe_resolve, safe_slug
from api.routes.settings import _parse_env
from phase2_common import DEFAULT_GEMINI_MODEL, atomic_json
from render_short import find_binary, render_lock, synthesize_vieneu
from style_presets import slugify_vi
from threads_curator import (
    MULTI_VOICES,
    THREADS_TOPICS,
    build_inbox_item,
    curate_threads_comments,
    delete_threads_inbox_item,
    load_threads_inbox,
    make_gemini_curator_fn,
    normalize_vi_slang_for_tts,
    parse_raw_threads_paste,
    save_threads_inbox_item,
    search_threads_by_keyword,
    seed_sample_threads_inbox,
)
from threads_renderer import AVATAR_PALETTE, GAMEPLAY_DIR, list_gameplay_clips

router = APIRouter(prefix="/api/threads", tags=["threads"])


class ThreadCardInput(BaseModel):
    type: str = Field(default="reply", pattern="^(post|reply|cta)$")
    handle: str = Field(default="@an_danh", min_length=1, max_length=40)
    avatar_color: str = Field(default="")
    text: str = Field(..., min_length=1, max_length=320)
    narration: str = Field(default="", max_length=420)
    voice: str = Field(default="", max_length=64)
    likes: str = Field(default="", max_length=16)
    comments: str = Field(default="", max_length=16)
    sfx: str = Field(default="")
    pause_after_ms: int = Field(default=180, ge=0, le=1200)


class ThreadsCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=100)
    theme: str = Field(default="dark", pattern="^(dark|light)$")
    layout_mode: str = Field(default="pinned_topic", pattern="^(pinned_topic|single_card)$")
    topic: str = Field(default="hai_huoc", max_length=32)
    topic_label: str = Field(default="", max_length=64)
    dim_gameplay: bool = True
    gameplay_clip: str = Field(default="", pattern=r"^[^/\\:]*$")
    bgm: str = Field(default="bgm/upbeat_quirky.mp3")
    cards: list[ThreadCardInput] = Field(..., min_length=1, max_length=14)
    render_now: bool = True


class InboxReplyInput(BaseModel):
    handle: str = Field(default="@binh_luan", max_length=40)
    text: str = Field(..., min_length=1, max_length=320)
    likes: str = Field(default="", max_length=20)
    comments: str = Field(default="", max_length=20)


class InboxCreateRequest(BaseModel):
    raw_text: str = Field(default="", max_length=20000)
    topic: str = Field(default="", max_length=32)
    source_url: str = Field(default="", max_length=500)
    title: str = Field(default="", max_length=120)
    root_post: InboxReplyInput | None = None
    replies: list[InboxReplyInput] = []


class CurateRequest(BaseModel):
    item_id: str = Field(default="", max_length=64)
    raw_text: str = Field(default="", max_length=20000)
    topic_focus: str = Field(default="", max_length=32)
    max_replies: int = Field(default=5, ge=1, le=9)
    include_cta: bool = True
    use_ai: bool = False


class KeywordSearchRequest(BaseModel):
    keyword: str = Field(..., min_length=2, max_length=100)
    topic: str = Field(default="", max_length=32)
    max_items: int = Field(default=5, ge=1, le=15)


@router.get("/topics")
def get_threads_topics() -> dict[str, Any]:
    return {
        "topics": [{"id": k, "label": v} for k, v in THREADS_TOPICS.items()],
        "voices": [
            {"id": "vieneu:Trúc Ly", "label": "Trúc Ly · Nữ trẻ tự nhiên"},
            {"id": "vieneu:Thiện Minh", "label": "Thiện Minh · Nam trầm kể chuyện"},
            {"id": "vieneu:Hải Đăng", "label": "Hải Đăng · Nam năng động"},
            {"id": "vieneu:Adam bựa", "label": "Adam · Nam hài lầy lội"},
            {"id": "vi-VN-HoaiMyNeural", "label": "Hoài My · Nữ miền Nam mượt"},
        ],
    }


@router.get("/inbox")
def get_threads_inbox(
    request: Request,
    topic: str = Query(default=""),
) -> dict[str, Any]:
    projects_dir = request.app.state.paths.projects_dir
    items = load_threads_inbox(projects_dir, topic=topic.strip())
    return {"items": items, "topics": THREADS_TOPICS}


@router.post("/inbox")
def post_threads_inbox(body: InboxCreateRequest, request: Request) -> dict[str, Any]:
    projects_dir = request.app.state.paths.projects_dir
    try:
        if body.root_post is not None:
            item = build_inbox_item(
                root_post=body.root_post.model_dump(),
                replies=[r.model_dump() for r in body.replies],
                topic=body.topic.strip(),
                source_url=body.source_url.strip(),
                title=body.title.strip(),
            )
        elif body.raw_text.strip():
            item = parse_raw_threads_paste(
                body.raw_text,
                topic=body.topic.strip(),
                source_url=body.source_url.strip(),
            )
        else:
            raise ValueError("Vui lòng gửi bài đăng gốc hoặc dán nội dung bình luận Threads.")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    saved = save_threads_inbox_item(projects_dir, item)
    return {"item": saved}


@router.post("/inbox/seed")
def seed_threads_inbox_route(request: Request) -> dict[str, Any]:
    projects_dir = request.app.state.paths.projects_dir
    items = seed_sample_threads_inbox(projects_dir)
    return {"items": items}


@router.delete("/inbox/{item_id}")
def remove_threads_inbox_item(item_id: str, request: Request) -> dict[str, Any]:
    projects_dir = request.app.state.paths.projects_dir
    ok = delete_threads_inbox_item(projects_dir, item_id.strip())
    if not ok:
        raise HTTPException(status_code=404, detail="Không tìm thấy mục Threads trong kho.")
    return {"ok": True}


@router.post("/search-keyword")
def search_threads_keyword_route(body: KeywordSearchRequest, request: Request) -> dict[str, Any]:
    paths = request.app.state.paths
    env_map = _parse_env(paths.env_file)
    token = env_map.get("APIFY_API_TOKEN", "").strip()
    try:
        found = search_threads_by_keyword(
            body.keyword,
            topic=body.topic.strip(),
            apify_token=token,
            max_items=body.max_items,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    for it in reversed(found):
        save_threads_inbox_item(paths.projects_dir, it)
    return {"found_count": len(found), "items": load_threads_inbox(paths.projects_dir, topic=body.topic.strip())}


@router.post("/curate")
def curate_threads_route(body: CurateRequest, request: Request) -> dict[str, Any]:
    paths = request.app.state.paths
    target_item: dict[str, Any] | None = None
    if body.item_id.strip():
        all_items = load_threads_inbox(paths.projects_dir)
        target_item = next((x for x in all_items if x.get("id") == body.item_id.strip()), None)
        if not target_item:
            raise HTTPException(status_code=404, detail="Không tìm thấy bài Threads đã chọn trong kho.")
    elif body.raw_text.strip():
        try:
            target_item = parse_raw_threads_paste(body.raw_text, topic=body.topic_focus.strip())
            save_threads_inbox_item(paths.projects_dir, target_item)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        raise HTTPException(status_code=400, detail="Chọn một chủ đề trong kho hoặc dán văn bản Threads để lọc.")

    llm_fn = None
    if body.use_ai:
        try:
            env_map = _parse_env(paths.env_file)
            api_key = env_map.get("GEMINI_API_KEY", "").strip()
            model = env_map.get("GEMINI_TEXT_MODEL", "").strip() or DEFAULT_GEMINI_MODEL
            if api_key:
                llm_fn = make_gemini_curator_fn(api_key, model)
        except Exception:
            llm_fn = None

    curated = curate_threads_comments(
        target_item,
        max_replies=body.max_replies,
        topic_focus=body.topic_focus.strip(),
        include_cta=body.include_cta,
        llm_curate_fn=llm_fn,
    )
    return {**curated, "item_id": target_item.get("id", "")}


@router.get("/gameplay-clips")
def get_gameplay_clips() -> dict[str, Any]:
    return {"clips": list_gameplay_clips()}


@router.post("/gameplay-upload")
async def upload_gameplay_clip(file: UploadFile = File(...)) -> dict[str, Any]:
    raw_name = Path(file.filename or "gameplay.mp4").name
    ext = Path(raw_name).suffix.lower()
    if ext not in {".mp4", ".mov", ".webm"}:
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ tải lên video nền định dạng .mp4, .mov hoặc .webm.")

    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(raw_name).stem).strip("_") or "gameplay"
    safe_name = f"{stem[:48]}{ext}"
    GAMEPLAY_DIR.mkdir(parents=True, exist_ok=True)
    dest = GAMEPLAY_DIR / safe_name
    tmp_dest = GAMEPLAY_DIR / f".upload_{safe_name}"

    try:
        with tmp_dest.open("wb") as out_f:
            shutil.copyfileobj(file.file, out_f)
        if tmp_dest.stat().st_size < 1024:
            tmp_dest.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail="Tệp video quá nhỏ hoặc bị lỗi.")
        try:
            ffprobe_bin = find_binary("ffprobe")
            probe = subprocess.run(
                [ffprobe_bin, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name", "-of", "csv=p=0", str(tmp_dest)],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if probe.returncode != 0 or not (probe.stdout or "").strip():
                tmp_dest.unlink(missing_ok=True)
                raise HTTPException(status_code=400, detail="Tệp tải lên không chứa luồng hình ảnh video hợp lệ.")
        except HTTPException:
            raise
        except Exception:
            pass
        tmp_dest.replace(dest)
    finally:
        await file.close()
        tmp_dest.unlink(missing_ok=True)

    return {"uploaded": safe_name, "clips": list_gameplay_clips()}


@router.post("/preview-voice")
def preview_voice(card: ThreadCardInput) -> FileResponse:
    if not card.voice.startswith("vieneu:") or card.voice not in MULTI_VOICES:
        raise HTTPException(422, "Chọn giọng VieNeu để nghe thử trên máy.")
    folder = tempfile.TemporaryDirectory()
    path = Path(folder.name) / "preview.mp3"
    try:
        synthesize_vieneu(normalize_vi_slang_for_tts(card.narration.strip() or card.text), card.voice, "+12%", path)
    except Exception as exc:
        folder.cleanup()
        raise HTTPException(422, "Không tạo được giọng thử. Kiểm tra mô hình VieNeu trên máy.") from exc
    return FileResponse(path, media_type="audio/mpeg", background=BackgroundTask(folder.cleanup))


def _build_project(body: ThreadsCreateRequest) -> dict:
    if len(body.title.strip()) < 2 or any(not card.text.strip() for card in body.cards):
        raise HTTPException(422, "Nhập tiêu đề và nội dung từng thẻ.")
    cards_data: list[dict[str, Any]] = []
    for idx, c in enumerate(body.cards):
        raw_txt = c.text.strip()
        raw_narr = c.narration.strip() or raw_txt
        norm_narr = normalize_vi_slang_for_tts(raw_narr)
        chosen_voice = c.voice.strip() or MULTI_VOICES[idx % len(MULTI_VOICES)]
        cards_data.append(
            {
                "id": f"card_{idx + 1:02d}",
                "type": c.type,
                "handle": c.handle.strip() if c.handle.strip().startswith("@") else f"@{c.handle.strip()}",
                "avatar_color": c.avatar_color.strip() or AVATAR_PALETTE[idx % len(AVATAR_PALETTE)],
                "text": raw_txt,
                "narration": norm_narr or raw_txt,
                "voice": chosen_voice,
                "likes": c.likes.strip(),
                "comments": c.comments.strip(),
                "sfx": c.sfx.strip() or ("ui_click" if idx == 0 else ("soft_pop" if idx % 2 == 1 else "pop")),
                "pause_after_ms": c.pause_after_ms if idx < len(body.cards) - 1 else 0,
            }
        )

    topic_key = body.topic.strip() if body.topic.strip() in THREADS_TOPICS else "hai_huoc"
    topic_lbl = body.topic_label.strip() or THREADS_TOPICS.get(topic_key, "Threads")

    return {
        "engine": "threads_gameplay",
        "style_ref": "threads_gameplay",
        "review_status": "visual_approved",
        "theme": body.theme,
        "layout_mode": body.layout_mode,
        "dim_gameplay": body.dim_gameplay,
        "topic": topic_key,
        "topic_label": topic_lbl,
        "gameplay_clip": body.gameplay_clip.strip(),
        "meta": {
            "title": body.title.strip(),
            "language": "vi",
            "voice": cards_data[0]["voice"],
            "voiceRate": "+12%",
        },
        "audio": {
            "bgm_intro": body.bgm.strip() or "bgm/upbeat_quirky.mp3",
            "bgm_volume_db": -20,
        },
        "cards": cards_data,
        "scenes": [
            {
                "id": c["id"],
                "narration": c["narration"],
                "subtitle_text": c["text"],
                "voice": c["voice"],
                "sfx": c["sfx"],
                "pause_after_ms": c["pause_after_ms"],
            }
            for c in cards_data
        ],
        "localizations": {
            "vi": {
                "enabled": True,
                "voice": cards_data[0]["voice"],
                "voiceRate": "+12%",
                "metadata": {
                    "title": body.title.strip(),
                    "description": f"{body.title.strip()}\n\nChủ đề: {topic_lbl}\n#Shorts #Threads #ThreadStory #HaiHuoc",
                    "tags": ["threads", "threadstory", "shorts", topic_lbl.lower(), "bình luận hài"],
                    "default_language": "vi",
                },
            }
        },
    }


def save_threads_project(path: Path, project: dict, previous: dict) -> None:
    from threads_renderer import thread_inputs

    changed = thread_inputs(previous) != thread_inputs(project)
    if changed:
        project["review_status"] = "visual_approved"
        project.pop("approved_video_sha256", None)
        project.pop("approved_qa_warning", None)
    if changed or previous.get("meta", {}).get("title") != project["meta"]["title"]:
        (path.parent / ".build_tmp" / "vi" / "seo.json").unlink(missing_ok=True)
    atomic_json(path, project)


@router.post("/create")
def create_threads_project(body: ThreadsCreateRequest, request: Request) -> dict[str, Any]:
    projects_dir = request.app.state.paths.projects_dir
    existing = {p.name for p in projects_dir.iterdir() if p.is_dir()} if projects_dir.is_dir() else set()
    slug = slugify_vi(body.title, existing_slugs=existing)
    project = _build_project(body)
    proj_dir = projects_dir / slug
    proj_dir.mkdir(parents=True, exist_ok=True)
    atomic_json(proj_dir / "project.json", project)
    return _finish_project(request, slug, project, body.render_now)


@router.put("/projects/{slug}")
def update_threads_project(slug: str, body: ThreadsCreateRequest, request: Request) -> dict[str, Any]:
    try:
        path = safe_resolve(request.app.state.paths.projects_dir, safe_slug(slug)) / "project.json"
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if not path.is_file():
        raise HTTPException(404, "Không tìm thấy dự án.")
    try:
        with render_lock(path.parent):
            previous = json.loads(path.read_text(encoding="utf-8-sig"))
            if previous.get("engine") != "threads_gameplay":
                raise HTTPException(409, "Chỉ chỉnh sửa dự án Threads tại đây.")
            project = {**previous, **_build_project(body)}
            project["meta"] = {**previous.get("meta", {}), **project["meta"]}
            project["review_status"] = previous.get("review_status", "visual_approved")
            project["meta"]["voiceRate"] = previous.get("meta", {}).get("voiceRate", "+12%")
            project["audio"] = {**previous.get("audio", {}), **project["audio"]}
            if "bgm" not in body.model_fields_set and "audio" in previous:
                project["audio"] = previous["audio"]
            if previous.get("meta", {}).get("title") == project["meta"]["title"] and previous.get("topic_label") == project["topic_label"]:
                meta = previous.get("localizations", {}).get("vi", {}).get("metadata")
                if meta:
                    project["localizations"]["vi"]["metadata"] = meta
            save_threads_project(path, project, previous)
    except RuntimeError as exc:
        raise HTTPException(409, "Dự án đang xử lý. Thử lại sau khi hoàn tất.") from exc
    return _finish_project(request, slug, project, body.render_now)


def _finish_project(request: Request, slug: str, project: dict, render_now: bool) -> dict[str, Any]:
    job = None
    if render_now:
        try:
            job = request.app.state.job_manager.enqueue(
                kind="stage",
                project_slug=slug,
                stage="threads_render",
                params={"lang": "vi"},
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    return {"slug": slug, "project": project, "job": job}
