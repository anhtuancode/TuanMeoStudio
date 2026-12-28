"""Style Library routes: list, read, update, and analyze sample videos."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from api.paths import StudioPaths, safe_resolve
from phase2_common import atomic_json, safe_name
from style_analyzer import validate_style
from style_presets import seed_default_styles

router = APIRouter(prefix="/api/styles", tags=["styles"])

ALLOWED_VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}


def _paths(request: Request) -> StudioPaths:
    return request.app.state.paths


def _safe_style_file(paths: StudioPaths, name: str) -> Path:
    try:
        clean = safe_name(name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return safe_resolve(paths.styles_dir, f"{clean}.json")


@router.get("")
def list_styles(request: Request) -> dict[str, Any]:
    paths = _paths(request)
    seed_default_styles(paths.styles_dir, only_if_empty=True)
    items: list[dict[str, Any]] = []
    if paths.styles_dir.is_dir():
        for file in sorted(paths.styles_dir.glob("*.json")):
            try:
                data = json.loads(file.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError):
                continue
            items.append(
                {
                    "name": file.stem,
                    "is_preset": bool(data.get("is_preset")),
                    "graphics": data.get("visual_style", {}).get("graphics", ""),
                    "tone": data.get("storytelling", {}).get("tone", ""),
                    "scene_count": data.get("pacing", {}).get("scene_count"),
                    "updated_at": file.stat().st_mtime,
                }
            )
    samples: list[str] = []
    if paths.example_video_dir.is_dir():
        samples = sorted(
            p.name
            for p in paths.example_video_dir.iterdir()
            if p.is_file() and p.suffix.lower() in ALLOWED_VIDEO_EXTS
        )
    return {"styles": items, "example_videos": samples}


@router.get("/{name}")
def get_style(name: str, request: Request) -> dict[str, Any]:
    path = _safe_style_file(_paths(request), name)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Style not found")
    return json.loads(path.read_text(encoding="utf-8-sig"))


@router.put("/{name}")
def update_style(name: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
    paths = _paths(request)
    path = _safe_style_file(paths, name)
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Style payload must be a JSON object")
    try:
        validated = validate_style(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    validated["name"] = path.stem
    atomic_json(path, validated)
    return validated


@router.post("/analyze")
async def analyze_style(
    request: Request,
    style_name: str = Form(...),
    source_path: str | None = Form(None),
    file: UploadFile | None = File(None),
) -> dict[str, Any]:
    raise HTTPException(
        status_code=410,
        detail="Phân tích style từ video mẫu đã được gỡ bỏ để cố định thương hiệu Người Que và tránh tốn token AI.",
    )
