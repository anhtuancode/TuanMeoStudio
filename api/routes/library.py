"""Local 2D backgrounds. Projects own independent copies of selected images."""
import io
import json
import tempfile
import uuid
from pathlib import Path
import subprocess
import unicodedata

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel, Field

from api.db import utc_now
from api.paths import safe_resolve, safe_slug
from image_engine import install_image
from phase2_common import safe_name, safe_replace_file
from render_short import media_signature
from shots import shot_paths

router = APIRouter(prefix="/api/library/assets", tags=["library"])


def _asset(request, asset_id):
    with request.app.state.db._connect() as db:
        row = db.execute("SELECT * FROM library_assets WHERE id=?", (asset_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Không tìm thấy nền.")
    return dict(row)


def _blob(request, row):
    return request.app.state.paths.library_dir / (row["sha256"] + ".png")


def _verified(request, row):
    path = _blob(request, row)
    if not path.is_file() or media_signature(path) != row["sha256"]:
        raise HTTPException(409, "File trong kho bị thiếu hoặc hỏng.")
    return path


@router.get("")
def list_assets(request: Request, q: str = "", group: str = "", view: str = "",
                state: str = "visible", offset: int = Query(0, ge=0), limit: int = Query(48, ge=1, le=100)):
    query = """SELECT a.*, COUNT(u.asset) AS uses, MAX(u.applied_at) AS last_used
               FROM library_assets a LEFT JOIN library_usage u ON u.asset=a.id
               WHERE (a.state=? OR (?='visible' AND a.state!='hidden'))
               AND (?='' OR a.location=?) AND (?='' OR a.view=?)
               AND instr(lower(a.name || ' ' || a.location || ' ' || a.view || ' ' || a.tags),lower(?))>0
               GROUP BY a.id ORDER BY a.created_at DESC,a.id LIMIT ? OFFSET ?"""
    with request.app.state.db._connect() as db:
        db.create_function("lower", 1, lambda value: unicodedata.normalize("NFC", value).casefold())
        items = [dict(row) for row in db.execute(query, (state,state,group,group,view,view,q,limit,offset))]
    for item in items:
        item["url"] = f"/api/library/assets/{item['id']}/thumbnail"
    return {"items": items}


@router.get("/catalog")
def get_catalog():
    """Return the complete live $0 2D multi-topic asset catalog from engine modules."""
    from actions_2d import ACTIONS_60, ACTIONS_BY_GROUP
    from director_2d import TOPICS_12
    from expressions_2d import EXPRESSIONS_32, EXPRESSIONS_BY_GROUP
    from locations_2d import LIGHTINGS_3, TOTAL_COMBINATIONS, VIEWS_6, catalog_locations
    from stage_2d import TRACK_PROPS
    from stickman_archetypes import ARCHETYPES, CAST_12_ROLES
    from stickman_compositor import CHARACTER_VIEWS_8

    return {
        "locations": catalog_locations(),
        "total_locations": len(catalog_locations()),
        "views_6": list(VIEWS_6),
        "lightings_3": list(LIGHTINGS_3),
        "total_bg_combinations": TOTAL_COMBINATIONS,
        "expressions": list(EXPRESSIONS_32),
        "expressions_by_group": {k: list(v) for k, v in EXPRESSIONS_BY_GROUP.items()},
        "character_views": list(CHARACTER_VIEWS_8),
        "actions": list(ACTIONS_60),
        "actions_by_group": {k: list(v) for k, v in ACTIONS_BY_GROUP.items()},
        "cast": list(ARCHETYPES.keys()),
        "cast_12": list(CAST_12_ROLES),
        "props": list(TRACK_PROPS),
        "topics": list(TOPICS_12),
    }


class SeedBuiltinRequest(BaseModel):
    theme: str = Field("", max_length=40)
    view: str = Field("wide", max_length=32)
    lighting: str = Field("cool_studio", max_length=32)
    width: int = Field(1080, ge=180, le=1920)
    height: int = Field(1920, ge=320, le=1920)


@router.post("/seed-builtin")
def seed_builtin_locations(request: Request, body: SeedBuiltinRequest | None = None):
    """Idempotently render and register built-in procedural 2D locations ($0 local)."""
    from locations_2d import LIGHTINGS_3, LOCATIONS_30, VIEWS_6, render_location_bg

    cfg = body or SeedBuiltinRequest()
    view = cfg.view if cfg.view in VIEWS_6 else "wide"
    lighting = cfg.lighting if cfg.lighting in LIGHTINGS_3 else "cool_studio"
    targets = [loc for loc in LOCATIONS_30 if not cfg.theme or loc.theme == cfg.theme]
    if not targets:
        raise HTTPException(422, f"Chủ đề không hợp lệ: {cfg.theme}")

    folder = request.app.state.paths.library_dir
    folder.mkdir(parents=True, exist_ok=True)
    seeded = 0
    with request.app.state.db._connect() as db:
        for loc in targets:
            existing = db.execute(
                "SELECT id FROM library_assets WHERE location=? AND view=? AND source=?",
                (loc.id, view, f"builtin:{loc.id}:{view}:{lighting}"),
            ).fetchone()
            if existing:
                continue
            img = render_location_bg(loc.id, view, lighting, width=cfg.width, height=cfg.height, blur_radius=4.0)
            with tempfile.NamedTemporaryFile(dir=folder, suffix=".png", delete=False) as tmp:
                tmp_path = Path(tmp.name)
            try:
                img.save(tmp_path, "PNG")
                digest = media_signature(tmp_path)
                target = folder / (digest + ".png")
                if not target.is_file():
                    safe_replace_file(tmp_path, target)
                else:
                    tmp_path.unlink(missing_ok=True)
            except Exception:
                tmp_path.unlink(missing_ok=True)
                raise
            cur = db.execute(
                """INSERT OR IGNORE INTO library_assets
                   VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    uuid.uuid4().hex, digest,
                    f"{loc.label_vi} · {view}",
                    loc.id, view, f"{loc.tags_vi} {lighting} builtin",
                    cfg.width, cfg.height, "approved",
                    f"builtin:{loc.id}:{view}:{lighting}", utc_now(),
                ),
            )
            if cur.rowcount:
                seeded += 1
        db.commit()
        total = db.execute("SELECT COUNT(*) FROM library_assets WHERE state='approved'").fetchone()[0]
    return {"seeded": seeded, "total_locations": len(LOCATIONS_30), "total_approved": total}


@router.get("/suggest/{slug}/{scene_id}")
def suggest(request: Request, slug: str, scene_id: str, refresh: bool = False):
    from shots import suggest_shots
    from render_short import resolve_project_dimensions
    root = safe_resolve(request.app.state.paths.projects_dir, safe_slug(slug))
    project = json.loads((root / "project.json").read_text(encoding="utf-8-sig"))
    scene = next((s for s in project["scenes"] if s.get("id") == scene_id), None)
    if not scene:
        raise HTTPException(404, "Không tìm thấy cảnh.")
    with request.app.state.db._connect() as db:
        rows = db.execute("""SELECT a.*, COUNT(u.asset) AS uses, MAX(u.applied_at) AS last_used
                            FROM library_assets a LEFT JOIN library_usage u ON a.id=u.asset
                            WHERE a.state='approved' GROUP BY a.id""").fetchall()
    available = [dict(r) for r in rows if _blob(request, r).is_file()]
    width, height = resolve_project_dimensions(project)
    shots = suggest_shots(scene, available, refresh, width > height)
    lookup = {item["id"]: item for item in available}
    return {"shots": shots, "labels": [lookup.get(s.get("asset_id"), {}).get("name", "Góc đang dùng") for s in shots]}


@router.get("/{asset_id}/thumbnail")
def thumbnail(asset_id: str, request: Request):
    row = _asset(request, asset_id)
    source = _verified(request, row)
    thumb = source.with_suffix(".thumb.png")
    if not thumb.is_file():
        with Image.open(source) as image:
            image.thumbnail((320, 480))
            tmp = thumb.with_suffix(f".{uuid.uuid4().hex}.png")
            image.save(tmp)
            safe_replace_file(tmp, thumb)
    return FileResponse(thumb, media_type="image/png")


@router.post("")
async def add_asset(request: Request, name: str = Form(min_length=1, max_length=120),
                    group: str = Form(min_length=1, max_length=80), view: str = Form(min_length=1, max_length=80),
                    tags: str = Form(""), file: UploadFile | None = File(None),
                    project: str = Form(""), scene: str = Form(""), shot: str = Form("")):
    paths = request.app.state.paths
    folder = paths.library_dir
    folder.mkdir(parents=True, exist_ok=True)
    source = "upload"
    try:
        if file is not None:
            content = await file.read(20 * 1024 * 1024 + 1)
        else:
            root = safe_resolve(paths.projects_dir, safe_slug(project))
            data = json.loads((root / "project.json").read_text(encoding="utf-8-sig"))
            item = next(s for s in data["scenes"] if s.get("id") == scene)
            if shot:
                chosen = next(s for s in item.get("shots", []) if s["id"] == shot)
                if not chosen.get("layered"):
                    raise ValueError("Chỉ lưu nền sạch, hãy chọn ảnh nền gốc.")
                path = shot_paths(root / "scenes", [chosen])[0]
            else:
                path = safe_resolve(root, "scenes", safe_name(scene) + "_bg.png")
            content = path.read_bytes()
            source = f"{project}/{scene}/{shot}"
        if not content or len(content) > 20 * 1024 * 1024:
            raise ValueError("Ảnh cần nhỏ hơn 20 MB.")
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            staged = Path(temp) / "source.png"
            with Image.open(io.BytesIO(content)) as image:
                image.verify()
                width, height = image.size
                if image.format not in {"PNG", "JPEG", "WEBP"} or width * height > 24000000:
                    raise ValueError("Chọn ảnh PNG, JPG hoặc WebP tối đa 24 MP.")
                if image.format == "PNG":
                    staged.write_bytes(content)
                else:
                    install_image(content, staged)
            with Image.open(staged) as image:
                image.load()
            digest = media_signature(staged)
            target = folder / (digest + ".png")
            with request.app.state.db._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                if not target.is_file() or media_signature(target) != digest:
                    safe_replace_file(staged, target)
                db.execute("""INSERT OR IGNORE INTO library_assets
                           VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                           (uuid.uuid4().hex, digest, name.strip(), group.strip(), view.strip(), tags.strip(),
                            width, height, "pending", source, utc_now()))
                row = db.execute("SELECT * FROM library_assets WHERE sha256=? AND location=? AND view=?",
                                 (digest, group.strip(), view.strip())).fetchone()
                db.commit()
                return dict(row)
    except (OSError, ValueError, StopIteration, KeyError, Image.DecompressionBombError, subprocess.CalledProcessError) as exc:
        raise HTTPException(422, f"Không nhập được nền 2D. {exc}") from exc


class AssetPatch(BaseModel):
    state: str | None = Field(None, pattern="^(pending|approved|hidden)$")
    tags: str | None = Field(None, max_length=500)


@router.patch("/{asset_id}")
def update_asset(asset_id: str, body: AssetPatch, request: Request):
    row = _asset(request, asset_id)
    if body.state == "approved":
        _verified(request, row)
    with request.app.state.db._connect() as db:
        db.execute("UPDATE library_assets SET state=?,tags=? WHERE id=?",
                   (body.state or row["state"], row["tags"] if body.tags is None else body.tags, asset_id))
        db.commit()
    return _asset(request, asset_id)


def snapshot(request, folder, shot):
    row = _asset(request, shot["asset_id"])
    if row["state"] != "approved":
        raise HTTPException(409, "Chọn nền đã duyệt.")
    src = _verified(request, row)
    destination = safe_resolve(folder, "scenes", "library_" + src.name)
    if not destination.is_file() or media_signature(destination) != row["sha256"]:
        with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
            staged = Path(temp) / "copy.png"
            staged.write_bytes(src.read_bytes())
            if media_signature(staged) != row["sha256"]:
                raise HTTPException(409, "Nền thay đổi khi sao chép.")
            safe_replace_file(staged, destination)
    shot.update(image=destination.name, layered=True, view_id=row["view"])
    if not shot.get("stickman_overlay") and row["view"] == "detail":
        shot.update(shot_type="macro_object_only", stickman_overlay=[])


def sync_usage(request, slug, scene):
    choices = {s["id"]: s["asset_id"] for s in scene.get("shots", []) if s.get("asset_id")}
    with request.app.state.db._connect() as db:
        rows = db.execute("SELECT shot,asset FROM library_usage WHERE project=? AND scene=?",
                          (slug, scene["id"])).fetchall()
        old = {r["shot"]:r["asset"] for r in rows}
        if choices == old:
            return
        for sid in old.keys() - choices.keys():
            db.execute("DELETE FROM library_usage WHERE project=? AND scene=? AND shot=?", (slug, scene["id"], sid))
        for sid, asset in choices.items():
            if old.get(sid) != asset:
                db.execute("INSERT OR REPLACE INTO library_usage VALUES(?,?,?,?,?)",
                           (slug, scene["id"], sid, asset, utc_now()))
        db.commit()
