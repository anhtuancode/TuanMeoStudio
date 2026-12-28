"""Local settings (.env masked read / atomic update) and system diagnostics."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel

from api.paths import StudioPaths
from api.version import APP_VERSION
from image_adapters.cloudflare import test_cloudflare_connection
from image_engine import get_image_auto_status
from phase2_common import DEFAULT_GEMINI_MODEL, normalize_gemini_model, test_gemini_connection
from render_short import find_binary

router = APIRouter(prefix="/api/settings", tags=["settings"])

SECRET_KEYS = (
    "GEMINI_API_KEY",
    "CLOUDFLARE_API_TOKEN",
    "CLOUDFLARE_BACKUP_ACCOUNTS",
    "POLLINATIONS_API_KEY",
    "AI_HORDE_API_KEY",
    "FAL_KEY",
    "YOUTUBE_API_KEY",
    "GROQ_API_KEY",
    "APIFY_API_TOKEN",
    "TIKTOK_ACCESS_TOKEN",
    "FB_PAGE_ACCESS_TOKEN",
    "MULTICHANNEL_WEBHOOK_URL",
)
PLAIN_KEYS = (
    "GEMINI_TEXT_MODEL",
    "CLOUDFLARE_ACCOUNT_ID",
    "IMAGE_PROVIDER",
    "FORCE_PRIVATE_UNVERIFIED",
    "FB_PAGE_ID",
    "TIKTOK_POST_MODE",
    "MULTICHANNEL_SYNC_DIR",
    "AUTO_SYNC_MULTICHANNEL",
)
ALL_KEYS = SECRET_KEYS + PLAIN_KEYS


class SettingsUpdateRequest(BaseModel):
    GEMINI_API_KEY: str | None = None
    GEMINI_TEXT_MODEL: str | None = None
    CLOUDFLARE_ACCOUNT_ID: str | None = None
    CLOUDFLARE_API_TOKEN: str | None = None
    CLOUDFLARE_BACKUP_ACCOUNTS: str | None = None
    POLLINATIONS_API_KEY: str | None = None
    AI_HORDE_API_KEY: str | None = None
    IMAGE_PROVIDER: str | None = None
    FORCE_PRIVATE_UNVERIFIED: str | None = None
    FAL_KEY: str | None = None
    YOUTUBE_API_KEY: str | None = None
    GROQ_API_KEY: str | None = None
    APIFY_API_TOKEN: str | None = None
    TIKTOK_ACCESS_TOKEN: str | None = None
    TIKTOK_POST_MODE: str | None = None
    FB_PAGE_ID: str | None = None
    FB_PAGE_ACCESS_TOKEN: str | None = None
    MULTICHANNEL_WEBHOOK_URL: str | None = None
    MULTICHANNEL_SYNC_DIR: str | None = None
    AUTO_SYNC_MULTICHANNEL: str | None = None
    clear_keys: list[str] = []


def _parse_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        k, _, v = stripped.partition("=")
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def _write_env_atomic(path: Path, updates: dict[str, str]) -> None:
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.is_file() else []
    seen: set[str] = set()
    out: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            k, _, _ = stripped.partition("=")
            key = k.strip()
            if key in updates:
                out.append(f"{key}={updates[key]}")
                seen.add(key)
                continue
        out.append(line)
    for k, v in updates.items():
        if k not in seen:
            out.append(f"{k}={v}")
    pending = path.with_suffix(".env.part")
    pending.write_text("\n".join(out) + "\n", encoding="utf-8")
    pending.replace(path)


def _mask_secret(value: str) -> dict[str, Any]:
    cleaned = value.strip()
    if not cleaned:
        return {"configured": False, "last4": ""}
    return {"configured": True, "last4": cleaned[-4:] if len(cleaned) >= 4 else cleaned}


def _check_diagnostics(paths: StudioPaths) -> dict[str, Any]:
    ffmpeg_ok = False
    ffmpeg_version = ""
    nvenc_ok = False
    try:
        ff = find_binary("ffmpeg")
        ver = subprocess.run([ff, "-version"], capture_output=True, text=True, timeout=5)
        if ver.returncode == 0:
            ffmpeg_ok = True
            ffmpeg_version = (ver.stdout.splitlines() or [""])[0]
        enc = subprocess.run([ff, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=5)
        nvenc_ok = "h264_nvenc" in (enc.stdout or "")
    except Exception:
        pass

    node_ok = False
    node_version = ""
    node_bin = shutil.which("node")
    if node_bin:
        try:
            res = subprocess.run([node_bin, "--version"], capture_output=True, text=True, timeout=5)
            if res.returncode == 0:
                node_ok = True
                node_version = res.stdout.strip()
        except Exception:
            pass

    remotion_ready = (paths.root / "remotion" / "node_modules" / "remotion").is_dir() or (
        paths.root / "remotion" / "node_modules" / "@remotion"
    ).is_dir()

    return {
        "ffmpeg": {"available": ffmpeg_ok, "version": ffmpeg_version},
        "nvenc": {"available": nvenc_ok},
        "node": {"available": node_ok, "version": node_version},
        "remotion": {"available": node_ok and remotion_ready},
    }


@router.get("")
def get_settings(request: Request) -> dict[str, Any]:
    paths: StudioPaths = request.app.state.paths
    env_map = _parse_env(paths.env_file)
    secrets = {k: _mask_secret(env_map.get(k, "")) for k in SECRET_KEYS}
    config = {k: env_map.get(k, "") for k in PLAIN_KEYS}
    if not config["GEMINI_TEXT_MODEL"]:
        config["GEMINI_TEXT_MODEL"] = DEFAULT_GEMINI_MODEL
    else:
        config["GEMINI_TEXT_MODEL"] = normalize_gemini_model(config["GEMINI_TEXT_MODEL"])
    config["FORCE_PRIVATE_UNVERIFIED"] = (
        "true" if config["FORCE_PRIVATE_UNVERIFIED"].lower() in {"1", "true", "yes", "on"} else "false"
    )
    config["AUTO_SYNC_MULTICHANNEL"] = (
        "true" if config["AUTO_SYNC_MULTICHANNEL"].lower() in {"1", "true", "yes", "on"} else "false"
    )
    config["TIKTOK_POST_MODE"] = "direct" if config["TIKTOK_POST_MODE"].lower() == "direct" else "inbox"
    return {
        "version": APP_VERSION,
        "secrets": secrets,
        "config": config,
        "diagnostics": _check_diagnostics(paths),
    }


@router.get("/image-auto-status")
def read_image_auto_status(request: Request) -> dict[str, Any]:
    paths: StudioPaths = request.app.state.paths
    return get_image_auto_status(_parse_env(paths.env_file))


@router.post("/test-ai")
def check_ai_connection(request: Request) -> dict[str, Any]:
    paths: StudioPaths = request.app.state.paths
    env_map = _parse_env(paths.env_file)
    key = env_map.get("GEMINI_API_KEY", "").strip() or None
    model = env_map.get("GEMINI_MODEL", "").strip() or env_map.get("GEMINI_TEXT_MODEL", "").strip() or DEFAULT_GEMINI_MODEL
    return test_gemini_connection(api_key=key, model=model)


@router.post("/test-cloudflare")
def check_cloudflare_connection(request: Request) -> dict[str, Any]:
    paths: StudioPaths = request.app.state.paths
    return test_cloudflare_connection(_parse_env(paths.env_file))


@router.put("")
def update_settings(body: SettingsUpdateRequest, request: Request) -> dict[str, Any]:
    paths: StudioPaths = request.app.state.paths
    updates: dict[str, str] = {}
    payload = body.model_dump()
    for key in PLAIN_KEYS:
        val = payload.get(key)
        if val is not None:
            cleaned = val.strip()
            if key == "GEMINI_TEXT_MODEL" and cleaned:
                cleaned = normalize_gemini_model(cleaned)
            elif key in {"FORCE_PRIVATE_UNVERIFIED", "AUTO_SYNC_MULTICHANNEL"}:
                cleaned = "true" if cleaned.lower() in {"1", "true", "yes", "on"} else "false"
            elif key == "TIKTOK_POST_MODE":
                cleaned = "direct" if cleaned.lower() == "direct" else "inbox"
            updates[key] = cleaned
    for key in SECRET_KEYS:
        val = payload.get(key)
        if val is not None and val.strip() != "":
            updates[key] = val.strip()
    for key in body.clear_keys:
        if key in ALL_KEYS:
            updates[key] = ""
    if updates:
        _write_env_atomic(paths.env_file, updates)
    return get_settings(request)
