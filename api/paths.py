"""Workspace paths, engine import bridge, and path-traversal guards."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = ROOT / "engine"

if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))


def get_db_path(root: Path | None = None) -> Path:
    """Resolve studio.db path: STUDIO_DB_PATH env -> data/studio.db -> root studio.db fallback."""
    base_root = (root or ROOT).resolve()
    is_default_root = root is None or base_root == ROOT.resolve()
    if is_default_root:
        env_override = os.environ.get("STUDIO_DB_PATH", "").strip()
        if env_override:
            candidate = Path(env_override)
            return candidate if candidate.is_absolute() else (base_root / candidate)
    data_db = base_root / "data" / "studio.db"
    if data_db.is_file():
        return data_db
    root_db = base_root / "studio.db"
    if root_db.is_file():
        return root_db
    return data_db


class StudioPaths:
    def __init__(self, root: Path | None = None):
        self.root = (root or ROOT).resolve()
        self.projects_dir = self.root / "projects"
        self.library_dir = self.root / "data" / "library"
        self.styles_dir = self.root / "styles"
        self.example_video_dir = self.root / "example_video"
        self.env_file = self.root / ".env"
        self.db_path = get_db_path(self.root if root is not None else None)
        self.web_dist = self.root / "web" / "dist"


def safe_slug(value: str) -> str:
    """Validate an existing project/folder slug (allows leading '_' while blocking dots/slashes)."""
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]*", value):
        raise ValueError(f"Invalid identifier: {value!r}")
    return value


def safe_resolve(base: Path, *parts: str) -> Path:
    """Resolve parts under base and block any path traversal attempt."""
    base_resolved = base.resolve()
    cleaned: list[str] = []
    for part in parts:
        if not part or "\x00" in part:
            raise ValueError("Invalid path segment")
        normalized = part.replace("\\", "/")
        if normalized.startswith("/") or ":" in normalized.split("/")[0]:
            raise ValueError("Absolute paths are not allowed")
        cleaned.append(normalized)
    target = (base_resolved.joinpath(*cleaned)).resolve()
    try:
        target.relative_to(base_resolved)
    except ValueError as exc:
        raise ValueError("Path traversal blocked") from exc
    return target
