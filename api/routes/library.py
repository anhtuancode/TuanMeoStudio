"""Local 2D backgrounds. Projects own independent copies of selected images."""
import io
import json
import tempfile
import uuid
from pathlib import Path
import subprocess
import unicodedata

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from PIL import Image, ImageOps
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


@router.get("/survival/background/{code}")
def survival_background(code:str):
    from survival_art import PLACES,background
    if code not in PLACES:
        raise HTTPException(404)
    buf=io.BytesIO()
    background(code,(480,270)).save(buf,"JPEG",quality=90)
    return Response(buf.getvalue(),media_type="image/jpeg",headers={"Cache-Control":"private, max-age=300"})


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
    from locations_2d import LIGHTINGS_3, TOTAL_COMBINATIONS, VIEWS_6, catalog_episode_locations, catalog_locations
    from stage_2d import TRACK_PROPS
    from stickman_archetypes import ARCHETYPES, CAST_12_ROLES
    from stickman_compositor import CHARACTER_VIEWS_8

    base_locs = catalog_locations()
    ep_locs = catalog_episode_locations()
    return {
        "locations": base_locs,
        "total_locations": len(base_locs),
        "episode_locations": ep_locs,
        "total_all_locations": len(base_locs) + len(ep_locs),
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


def sync_builtin_locations(
    db,
    library_dir: Path,
    *,
    theme: str = "",
    view: str = "wide",
    lighting: str = "cool_studio",
    width: int = 1080,
    height: int = 1920,
) -> dict:
    """Idempotently render and register built-in procedural 2D locations ($0 local)."""
    from locations_2d import LIGHTINGS_3, LOCATIONS_30, VIEWS_6, render_location_bg

    eff_view = view if view in VIEWS_6 else "wide"
    eff_lighting = lighting if lighting in LIGHTINGS_3 else "cool_studio"
    targets = [loc for loc in LOCATIONS_30 if not theme or loc.theme == theme]
    if not targets:
        raise ValueError(f"Chủ đề không hợp lệ: {theme}")

    library_dir.mkdir(parents=True, exist_ok=True)
    seeded = 0
    with db._connect() as conn:
        for loc in targets:
            src_tag = f"builtin:{loc.id}:{eff_view}:{eff_lighting}"
            existing = conn.execute(
                "SELECT id FROM library_assets WHERE location=? AND view=? AND source=?",
                (loc.id, eff_view, src_tag),
            ).fetchone()
            if existing:
                continue
            img = render_location_bg(loc.id, eff_view, eff_lighting, width=width, height=height, blur_radius=4.0)
            with tempfile.NamedTemporaryFile(dir=library_dir, suffix=".png", delete=False) as tmp:
                tmp_path = Path(tmp.name)
            try:
                img.save(tmp_path, "PNG")
                digest = media_signature(tmp_path)
                target = library_dir / (digest + ".png")
                if not target.is_file():
                    safe_replace_file(tmp_path, target)
                else:
                    tmp_path.unlink(missing_ok=True)
            except Exception:
                tmp_path.unlink(missing_ok=True)
                raise
            cur = conn.execute(
                """INSERT OR IGNORE INTO library_assets
                   VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    uuid.uuid4().hex, digest,
                    f"{loc.label_vi} · {eff_view}",
                    loc.id, eff_view, f"{loc.tags_vi} {eff_lighting} builtin",
                    width, height, "approved", src_tag, utc_now(),
                ),
            )
            if cur.rowcount:
                seeded += 1
        conn.commit()
        total = conn.execute("SELECT COUNT(*) FROM library_assets WHERE state='approved'").fetchone()[0]
    return {"seeded": seeded, "total_locations": len(LOCATIONS_30), "total_approved": total}


@router.post("/seed-builtin")
def seed_builtin_locations(request: Request, body: SeedBuiltinRequest | None = None):
    """Idempotently render and register built-in procedural 2D locations ($0 local)."""
    cfg = body or SeedBuiltinRequest()
    try:
        return sync_builtin_locations(
            request.app.state.db,
            request.app.state.paths.library_dir,
            theme=cfg.theme,
            view=cfg.view,
            lighting=cfg.lighting,
            width=cfg.width,
            height=cfg.height,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/preview/{kind}/{item_id}")
def catalog_preview(kind: str, item_id: str, request: Request):
    """Serve cached $0 PNG previews for all 2D catalog items (locations, expressions, views, actions, cast, props)."""
    from PIL import ImageDraw
    from actions_2d import ACTIONS_60, draw_readable_prop
    from expressions_2d import EXPRESSIONS_32
    from locations_2d import LOCATIONS_BY_ID, render_location_bg
    from stage_2d import TRACK_PROPS, rig_frame
    from stickman_archetypes import ARCHETYPES
    from stickman_compositor import CHARACTER_VIEWS_8, render_stickman_rgba

    if kind not in {"location", "expression", "view", "action", "cast", "prop"}:
        raise HTTPException(404, "Loại tài nguyên không hợp lệ.")
    try:
        clean_id = safe_name(item_id)
    except ValueError as exc:
        raise HTTPException(422, "Mã tài nguyên không hợp lệ.") from exc

    valid_map = {
        "location": LOCATIONS_BY_ID,
        "expression": set(EXPRESSIONS_32) | {"cold_bot"},
        "view": set(CHARACTER_VIEWS_8),
        "action": set(ACTIONS_60),
        "cast": ARCHETYPES,
        "prop": set(TRACK_PROPS),
    }
    if clean_id not in valid_map[kind]:
        raise HTTPException(404, "Không tìm thấy tài nguyên 2D.")

    preview_dir = request.app.state.paths.library_dir / "previews"
    preview_dir.mkdir(parents=True, exist_ok=True)
    out_path = preview_dir / f"{kind}_{clean_id}.png"
    if not out_path.is_file():
        if kind == "location":
            im = render_location_bg(clean_id, "wide", "cool_studio", width=270, height=480, blur_radius=2.0)
        elif kind in {"expression", "view", "cast"}:
            spec: dict = {"character_archetype": clean_id if kind == "cast" else "host_cam", "pose": "standing"}
            if kind == "expression":
                spec.update(expression=clean_id, view_id="front")
            elif kind == "view":
                spec.update(expression="neutral", view_id=clean_id)
            else:
                spec.update(expression="neutral", view_id="front")
            sp = render_stickman_rgba(spec, target_height=280, supersample=2)
            tile = Image.new("RGBA", (240, 300), (18, 34, 52, 255))
            if sp.width > 224 or sp.height > 280:
                sp = ImageOps.contain(sp, (224, 280), Image.Resampling.LANCZOS)
            tile.alpha_composite(sp, ((240 - sp.width) // 2, (300 - sp.height) // 2))
            im = tile.convert("RGB")
        elif kind == "action":
            im = Image.new("RGB", (240, 280), (18, 34, 52))
            ImageDraw.Draw(im).line((16, 240, 224, 240), fill=(51, 82, 118), width=2)
            base_sp = render_stickman_rgba(
                {"character_archetype": "host_cam", "_rig_body": True, "pose": "standing", "expression": "neutral"},
                target_height=200, supersample=2,
            )
            actor = {"id": "host", "character_archetype": "host_cam", "pose": "standing", "facing": "right", "world_x": 0.0, "world_y": 100.0, "prop": "none"}
            scene = {"action_tracks": [{"actor": "host", "action": clean_id, "start": 0.0, "end": 1.0}]}
            rig_frame(im, base_sp, actor, scene, 0.5)
        else:  # prop
            im = Image.new("RGB", (220, 220), (18, 34, 52))
            draw = ImageDraw.Draw(im)
            draw.ellipse((46, 154, 174, 184), fill=(10, 18, 30))
            draw_readable_prop(draw, clean_id, 110.0, 118.0, 680.0, 1, "#0f172a", 4)
        with tempfile.NamedTemporaryFile(dir=preview_dir, suffix=".png", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        try:
            im.save(tmp_path, "PNG")
            safe_replace_file(tmp_path, out_path)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise
    return FileResponse(out_path, media_type="image/png")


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
