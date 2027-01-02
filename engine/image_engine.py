"""Generate validated scene images with persistent per-scene resume and auto-fallback."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any, Callable

from phase2_common import env, digest, seed, safe_name, atomic_json
from image_adapters import ADAPTERS
from render_short import find_binary, render_lock
from script_generator import locked_prompt
from stickman_compositor import enforce_stickman_bg_prompt, merge_hard_bg_negative

load_env_key = env


def is_integrated_ai_project(project: dict[str, Any]) -> bool:
    """Path A: full-frame AI image with characters/props already integrated (no 2D sprite paste)."""
    return str(project.get("render_mode") or "").strip().lower() == "integrated_ai"


def is_stickman_composite_project(project: dict[str, Any]) -> bool:
    if is_integrated_ai_project(project):
        return False
    mode = str(project.get("render_mode") or "").strip().lower()
    if mode == "sprite_overlay":
        return True
    if project.get("composite_mode") == "stickman_2d_over_3d_bg":
        return True
    style_ref = str(project.get("style_ref") or (project.get("meta") or {}).get("style") or "").strip()
    return style_ref == "stickman_2d_on_3d"


def get_watermark_safe_scale() -> float:
    raw = env("WATERMARK_SAFE_SCALE")
    if raw:
        try:
            val = float(raw)
            return max(1.0, min(1.20, val))
        except ValueError:
            pass
    return 1.06


def apply_watermark_safe_crop(image_path: Path, scale: float | None = None, width: int = 1080, height: int = 1920) -> None:
    """Slightly zoom & top-left-biased crop AI 9:16 images to push corner sparkle watermarks outside frame."""
    from PIL import Image, ImageOps
    from phase2_common import safe_replace_file

    eff = get_watermark_safe_scale() if scale is None else max(1.0, min(1.20, float(scale)))
    if eff <= 1.001:
        return
    with Image.open(image_path) as im:
        rgb = im.convert("RGB")
        # Fit slightly larger than target, then crop with upward-left bias to drop bottom-right corner badge.
        tw, th = int(round(width * eff)), int(round(height * eff))
        scaled = ImageOps.fit(rgb, (tw, th), method=Image.Resampling.LANCZOS, centering=(0.45, 0.42))
        cropped = scaled.crop((0, 0, width, height))
        tmp = image_path.with_suffix(".wmsafe.png")
        cropped.save(tmp, format="PNG")
    safe_replace_file(tmp, image_path)


def resolve_scene_style(project: dict[str, Any], scene: dict[str, Any]) -> str:
    override = str(scene.get("scene_style") or "").strip()
    if override:
        return override
    return str(project.get("style_ref") or (project.get("meta") or {}).get("style") or "").strip()


def _overlay_hash(project: dict, scene: dict) -> str:
    from stickman_compositor import actor_cache_key

    return digest([
        project.get("stickman_cast"), scene.get("stickman_overlay"), scene.get("shot_type"),
        scene.get("ground_level_ratio"), scene.get("scene_mood_light"), *actor_cache_key(project, scene),
    ])


def _blank_background(path):
    from PIL import Image, ImageChops

    with Image.open(path) as image:
        small = image.convert("RGB").resize((48, 80))
    # shortcut: reject near-white empty plates, allow illustrated whiteboards.
    red, green, blue = small.split()
    darkest = ImageChops.darker(ImageChops.darker(red, green), blue)
    return sum(darkest.histogram()[243:]) > 48 * 80 * .98


def validate_local_image(path):
    """Avoid two FFmpeg subprocesses per local still. The final renderer checks decoding."""
    from PIL import Image

    with Image.open(path) as image:
        if image.format not in ("PNG", "JPEG", "WEBP"):
            raise ValueError(f"Định dạng ảnh không hợp lệ · {path.name}")
        image.verify()


def _find_reuse_bg_source(
    scene: dict[str, Any],
    scenes: list[dict[str, Any]],
    ids: list[str],
    cur_idx: int,
    scenes_dir: Path,
    project: dict[str, Any],
    qa_results: dict[str, dict[str, Any]] | None = None,
) -> tuple[str, Path] | None:
    """Return (source_scene_id, source_bg_path) when reusing a background while enforcing anti-repeat limits."""
    def _is_fallback_src(cand_id: str) -> bool:
        return bool((qa_results or {}).get(cand_id, {}).get("fallback"))

    def _within_repeat_budget(cand_id: str) -> bool:
        # Resolve root source of prior scenes to enforce max_consecutive_bg_run <= 2 and usage ratio <= 0.30
        def _root_of(idx_p: int) -> str:
            sc_p = scenes[idx_p]
            raw_r = str(sc_p.get("reuse_bg_from") or "").strip()
            if raw_r:
                return safe_name(raw_r)
            return ids[idx_p]

        target_root = cand_id
        consec = 0
        for j in range(cur_idx - 1, -1, -1):
            if _root_of(j) == target_root:
                consec += 1
            else:
                break
        if consec >= 2:
            return False
        total = max(1, len(scenes))
        used = sum(1 for j in range(cur_idx) if _root_of(j) == target_root) + 1
        if total >= 4 and (used / float(total)) > 0.30:
            return False
        return True

    cur_name = ids[cur_idx]
    explicit_raw = str(scene.get("reuse_bg_from") or "").strip()
    if explicit_raw:
        src_id = safe_name(explicit_raw)
        if src_id and src_id != cur_name and not _is_fallback_src(src_id):
            for cand in (scenes_dir / f"{src_id}_bg.png", scenes_dir / f"{src_id}.png"):
                if valid_image(cand) and not _blank_background(cand):
                    return src_id, cand

    reuse_same_loc = bool(scene.get("reuse_same_location_bg", project.get("reuse_same_location_bg", False)))
    if not reuse_same_loc:
        return None
    if str(scene.get("shot_type") or "").strip().lower() == "macro_object_only":
        return None
    loc_id = str(scene.get("location_id") or scene.get("location_key") or "").strip().lower()
    if not loc_id:
        return None
    for prev_idx in range(cur_idx):
        prev_sc = scenes[prev_idx]
        if str(prev_sc.get("shot_type") or "").strip().lower() == "macro_object_only":
            continue
        prev_loc = str(prev_sc.get("location_id") or prev_sc.get("location_key") or "").strip().lower()
        if prev_loc == loc_id:
            prev_id = ids[prev_idx]
            if _is_fallback_src(prev_id) or not _within_repeat_budget(prev_id):
                continue
            cand = scenes_dir / f"{prev_id}_bg.png"
            if valid_image(cand) and not _blank_background(cand):
                return prev_id, cand
    return None


def recomposite_stickman_scene(project_path: Path, scene_id: str) -> Path:
    """Re-composite 2D stickman overlay onto existing 3D scene_XX_bg.png at $0 instantaneously."""
    import shutil
    from stickman_compositor import composite_scene, fit_cover_rgba, resolve_scene_characters
    from PIL import Image

    project_path = Path(project_path).resolve()
    project = json.loads(project_path.read_text(encoding="utf-8-sig"))
    folder = project_path.parent
    scenes_dir = folder / "scenes"
    scenes = project.get("scenes", [])
    ids = [safe_name(s.get("id", f"scene_{i+1:02d}")) for i, s in enumerate(scenes)]
    cur_idx = next((i for i, sid in enumerate(ids) if sid == scene_id), None)
    if cur_idx is None:
        raise ValueError(f"Unknown scene: {scene_id}")
    target = scenes[cur_idx]

    bg_path = scenes_dir / f"{scene_id}_bg.png"
    out_path = scenes_dir / f"{scene_id}.png"
    fg_path = scenes_dir / f"{scene_id}_fg.png"
    reuse = _find_reuse_bg_source(target, scenes, ids, cur_idx, scenes_dir, project)
    if reuse is not None:
        src_id, src_bg = reuse
        if src_bg.resolve() != bg_path.resolve():
            shutil.copy2(src_bg, bg_path)
    elif not bg_path.is_file():
        existing = next(
            (scenes_dir / f"{scene_id}{ext}" for ext in (".png", ".jpg", ".jpeg", ".webp") if (scenes_dir / f"{scene_id}{ext}").is_file()),
            None,
        )
        if existing is None:
            raise FileNotFoundError(f"Missing background image for scene '{scene_id}'")
        fit_cover_rgba(Image.open(existing), 1080, 1920).convert("RGB").save(bg_path, format="PNG")

    chars = resolve_scene_characters(project, target)
    if chars:
        composite_scene(
            bg_path,
            out_path,
            chars,
            fg_path=fg_path,
            shot_type=target.get("shot_type"),
            ground_level_ratio=target.get("ground_level_ratio"),
            scene_mood_light=target.get("scene_mood_light"),
        )
    else:
        fit_cover_rgba(Image.open(bg_path), 1080, 1920).convert("RGB").save(out_path, format="PNG")
        fg_path.unlink(missing_ok=True)

    manifest = folder / ".build_tmp" / "image_state.json"
    try:
        state = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {"scenes": {}}
    if not isinstance(state, dict) or not isinstance(state.get("scenes"), dict):
        state = {"scenes": {}}
    entry = state["scenes"].get(scene_id, {})
    entry["sha256"] = signature(out_path)
    entry["overlay_hash"] = _overlay_hash(project, target)
    entry["status"] = "completed"
    state["scenes"][scene_id] = entry
    atomic_json(manifest, state)
    return out_path


def get_image_auto_status(env_map: dict[str, str] | None = None) -> dict[str, Any]:
    """Quick local readiness summary for zero-cost automatic image generation."""
    def _val(key: str) -> str:
        if env_map is not None and key in env_map:
            return str(env_map.get(key) or "").strip()
        return env(key)

    cf_ok = bool(_val("CLOUDFLARE_ACCOUNT_ID") and _val("CLOUDFLARE_API_TOKEN"))
    gem_ok = bool(_val("GEMINI_API_KEY"))
    pollinations_ok = True  # No API key required ($0 fallback)

    if cf_ok:
        preferred = "cloudflare"
        label = "Cloudflare Workers AI (nhanh, sắc nét, miễn phí)"
        rec = "Đã sẵn sàng tạo ảnh tự động tốc độ cao miễn phí."
    elif pollinations_ok:
        preferred = "pollinations"
        label = "Pollinations (tự động miễn phí, không cần khóa)"
        rec = (
            "Đang dùng Pollinations miễn phí (tốc độ vừa phải). Khuyên thêm khóa Cloudflare Workers AI miễn phí "
            "trong Cấu hình → Kết nối & Máy tính để ảnh đẹp và nhanh hơn."
        )
    else:
        preferred = "manual"
        label = "Chưa có nguồn tạo ảnh tự động"
        rec = "Vào Cấu hình → Kết nối & Máy tính để thêm khóa Cloudflare miễn phí."

    return {
        "ready": cf_ok or pollinations_ok,
        "preferred_provider": preferred,
        "preferred_label_vi": label,
        "cloudflare_configured": cf_ok,
        "gemini_configured": gem_ok,
        "pollinations_available": pollinations_ok,
        "recommendation_vi": rec,
    }


def select_provider(project, explicit=None):
    config = project.get("pipeline", {}).get("image", {})
    selected = explicit or config.get("provider") or project.get("image_provider") or env("IMAGE_PROVIDER")
    if not selected:
        selected = "auto"
    if selected not in ADAPTERS:
        raise ValueError(f"Unknown image provider: {selected}")
    adapter = ADAPTERS[selected]()
    if config.get("model") and (not explicit or explicit == config.get("provider")) and selected != "auto":
        adapter.model = config["model"]
    return adapter


def signature(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def validate_image(path):
    from PIL import Image

    if not path.is_file() or not path.stat().st_size:
        raise ValueError(f"Empty or missing image: {path}")
    with path.open("rb") as file:
        header = file.read(12)
    if not (header.startswith(b"\x89PNG\r\n\x1a\n") or header.startswith(b"\xff\xd8\xff")
            or (header.startswith(b"RIFF") and header[8:12] == b"WEBP")):
        raise ValueError(f"Invalid image header: {path}")
    try:
        with Image.open(path) as im:
            if im.format not in {"PNG", "JPEG", "WEBP"} or min(im.size) <= 0:
                raise ValueError(f"Invalid image stream: {path}")
            im.load()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError(f"Invalid image: {path}") from exc


def valid_image(path):
    try:
        validate_image(path)
        return True
    except (OSError, ValueError):
        return False


def install_image(data, output):
    import io
    from PIL import Image
    from phase2_common import safe_replace_file

    if not data or not (
        data.startswith(b"\x89PNG\r\n\x1a\n")
        or data.startswith(b"\xff\xd8\xff")
        or (data.startswith(b"RIFF") and data[8:12] == b"WEBP")
    ):
        raise ValueError(f"Invalid image header: {output}")
    pending = output.with_suffix(".png.part")
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in {"PNG", "JPEG", "WEBP"} or min(im.size) <= 0:
                raise ValueError(f"Invalid image stream: {output}")
            im.load()
            normalized = im.convert("RGBA" if im.mode in ("RGBA", "LA", "PA") else "RGB")
            normalized.save(pending, format="PNG")
        if not pending.is_file() or not pending.stat().st_size:
            raise ValueError(f"Empty encoded image: {output}")
        safe_replace_file(pending, output)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError(f"Invalid image data: {output}") from exc
    finally:
        pending.unlink(missing_ok=True)


def _adapter_supports_ref(adapter) -> bool:
    import inspect

    try:
        return "reference_image_path" in inspect.signature(adapter.generate).parameters
    except (TypeError, ValueError):
        return False


def process_project(
    project_path,
    provider=None,
    scene_id=None,
    force=False,
    progress_cb: Callable[[int, int, str, str], None] | None = None,
    vision_qa: bool = False,
    max_qa_retries: int = 2,
    vision_qa_fn: Callable[..., dict[str, Any]] | None = None,
):
    project_path = Path(project_path).resolve()
    project = json.loads(project_path.read_text(encoding="utf-8-sig"))
    from survival import enabled, produce
    if enabled(project):
        produce(project_path, project, render=False)
        return
    from shots import is_local
    if is_local(project):
        from render_short import scene_media
        for index, scene in enumerate(project["scenes"]):
            sid = scene.get("id", f"scene_{index+1:02d}")
            if scene_id and scene_id != sid:
                continue
            for path in scene_media(project_path.parent / "scenes", scene, index):
                if not path.is_file():
                    raise ValueError(f"Thiếu hình hợp lệ cho {sid} · {path.name}")
                if path.suffix.lower() not in {".mp4", ".mov", ".webm"}:
                    try:
                        validate_local_image(path)
                    except (OSError, ValueError, SyntaxError) as exc:
                        raise ValueError(f"Thiếu hình hợp lệ cho {sid} · {path.name}") from exc
            if progress_cb:
                progress_cb(index + 1, len(project["scenes"]), sid, "cached")
        return
    adapter = select_provider(project, provider)
    folder = project_path.parent
    scenes_dir = folder / "scenes"
    scenes_dir.mkdir(exist_ok=True)
    manifest = folder / ".build_tmp" / "image_state.json"
    scenes = project.get("scenes", [])
    ids = [safe_name(s.get("id", f"scene_{i+1:02d}")) for i, s in enumerate(scenes)]
    if len(ids) != len(set(ids)) or not ids:
        raise ValueError("Scene IDs must be unique and nonempty")
    if scene_id and scene_id not in ids:
        raise ValueError(f"Unknown scene: {scene_id}")
    profiles = project.get("character_profiles", {})
    is_integrated = is_integrated_ai_project(project)
    is_layered_stickman = is_stickman_composite_project(project)
    total_scenes = len(ids)
    qa_results: dict[str, dict[str, Any]] = {}
    mascot_ref = None
    if is_integrated:
        from vision_qa import get_mascot_ref_path

        mascot_ref = get_mascot_ref_path()
    with render_lock(folder):
        try:
            state = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = {}
        if not isinstance(state, dict) or not isinstance(state.get("scenes"), dict):
            state = {"scenes": {}}
        entries = state["scenes"]
        if vision_qa:
            from vision_qa import inspect_scene_image
            try:
                saved_qa = json.loads((folder / "qa_report.json").read_text(encoding="utf-8"))
                qa_results.update({k:v for k,v in saved_qa.get("scenes", {}).items() if k in ids})
            except (OSError, ValueError, AttributeError):
                pass

        def check_existing(name, scene, path):
            if not vision_qa:
                return
            verdict = inspect_scene_image(
                path, scene, render_mode="integrated_ai" if is_integrated else "sprite_overlay",
                llm_fn=vision_qa_fn, cache_dir=folder / ".build_tmp" / "vision")
            qa_results[name] = {**verdict, "attempts": 1}
        for idx, (name, scene) in enumerate(zip(ids, scenes), 1):
            if scene_id and name != scene_id:
                continue
            if scene.get("shots") and scene.get("visual", {}).get("source") == "image":
                from shots import shot_paths
                for path in shot_paths(scenes_dir, scene["shots"]):
                    validate_local_image(path)
                if progress_cb:
                    progress_cb(idx, total_scenes, name, "cached")
                continue
            output = scenes_dir / f"{name}.png"
            bg_path = scenes_dir / f"{name}_bg.png"
            fg_path = scenes_dir / f"{name}_fg.png"
            eff_style = resolve_scene_style(project, scene)
            root_style = str(project.get("style_ref") or "").strip()
            scene_is_whiteboard = (not is_integrated) and eff_style == "whiteboard_sketch"
            scene_is_stickman = (not is_integrated) and (not scene_is_whiteboard) and (
                eff_style == "stickman_2d_on_3d"
                or (is_layered_stickman and not str(scene.get("scene_style") or "").strip())
            )
            if scene_is_whiteboard:
                from whiteboard_renderer import render_whiteboard_still

                wb_hash = digest(["wb-v1", scene.get("narration"), scene.get("highlight_words"), scene.get("diagram_type"), scene.get("diagram_items")])
                previous = entries.get(name, {})
                if not force and previous.get("wb_hash") == wb_hash and valid_image(output):
                    print(f"[CACHE] {name}: whiteboard", flush=True)
                    if progress_cb:
                        progress_cb(idx, total_scenes, name, "cached")
                    continue
                render_whiteboard_still(scene, output)
                fg_path.unlink(missing_ok=True)
                bg_path.unlink(missing_ok=True)
                entries[name] = {
                    "status": "completed",
                    "provider": "code_whiteboard",
                    "model": "serial-pen-v1",
                    "wb_hash": wb_hash,
                    "sha256": signature(output),
                }
                atomic_json(manifest, state)
                print(f"[DONE] {name}: whiteboard ($0 local)", flush=True)
                if progress_cb:
                    progress_cb(idx, total_scenes, name, "done")
                continue

            prompt = scene.get("image_prompt") or (
                f"3D blocky scene, {scene.get('narration', '')}, vertical 9:16, no text, no watermark.")
            selected = {key: profiles[key] for key in scene.get("character_ids", []) if key in profiles}
            context = scene.get("image_prompt_context")
            if context and not is_integrated and digest(prompt) == context.get("original_prompt_hash"):
                style_dict = {"visual_style": context["visual_style"]}
                if scene_is_stickman:
                    style_dict["composite_mode"] = "stickman_2d_over_3d_bg"
                prompt = locked_prompt(
                    style_dict,
                    selected,
                    {**scene, "image_prompt": context["description"]},
                    location_bible=project.get("location_bible"),
                )
            if scene_is_stickman:
                from director_skill_router import has_explicit_director_skill, resolve_active_skill
                from stickman_compositor import composite_scene, fit_cover_rgba, resolve_scene_characters
                from PIL import Image
                bg_style_prompt = ""
                if has_explicit_director_skill(project, scene):
                    bg_style_prompt = str(resolve_active_skill(project, scene).get("bg_image_style_prompt") or "")
                prompt = enforce_stickman_bg_prompt(
                    scene,
                    project.get("location_bible"),
                    prompt_override=prompt,
                    bg_style_prompt=bg_style_prompt or None,
                )

            reuse = (
                _find_reuse_bg_source(scene, scenes, ids, idx - 1, scenes_dir, project, qa_results=qa_results)
                if scene_is_stickman
                else None
            )
            reuse_src_id = reuse[0] if reuse else ""
            if reuse is not None:
                from stickman_compositor import composite_scene, fit_cover_rgba, resolve_scene_characters
                from PIL import Image
                from phase2_common import safe_replace_file
                import shutil

                src_id, src_bg = reuse
                src_sha = signature(src_bg)
                overlay_hash = _overlay_hash(project, scene)
                previous = entries.get(name, {})
                if (
                    not force
                    and previous.get("reuse_bg_from") == src_id
                    and previous.get("reuse_bg_sha256") == src_sha
                    and previous.get("overlay_hash") == overlay_hash
                    and valid_image(output)
                    and bg_path.is_file() and not _blank_background(bg_path)
                ):
                    if vision_qa:
                        if src_id in qa_results:
                            qa_results[name] = {**qa_results[src_id], "reused_from": src_id, "attempts": 1}
                        else:
                            check_existing(name, scene, bg_path)
                    print(f"[CACHE] {name}: reuse_bg_from={src_id}", flush=True)
                    if progress_cb:
                        progress_cb(idx, total_scenes, name, "cached")
                    continue
                if src_bg.resolve() != bg_path.resolve():
                    tmp_bg = bg_path.with_suffix(".reuse.tmp.png")
                    shutil.copy2(src_bg, tmp_bg)
                    safe_replace_file(tmp_bg, bg_path)
                if vision_qa:
                    if src_id in qa_results:
                        qa_results[name] = {**qa_results[src_id], "reused_from": src_id, "attempts": 1}
                    else:
                        check_existing(name, scene, bg_path)
                chars = resolve_scene_characters(project, scene)
                if chars:
                    composite_scene(
                        bg_path,
                        output,
                        chars,
                        fg_path=fg_path,
                        shot_type=scene.get("shot_type"),
                        ground_level_ratio=scene.get("ground_level_ratio"),
                        scene_mood_light=scene.get("scene_mood_light"),
                    )
                else:
                    fit_cover_rgba(Image.open(bg_path), 1080, 1920).convert("RGB").save(output, format="PNG")
                    fg_path.unlink(missing_ok=True)
                entries[name] = {
                    "status": "completed",
                    "provider": f"reuse:{src_id}",
                    "model": "location-continuity",
                    "reuse_bg_from": src_id,
                    "reuse_bg_sha256": src_sha,
                    "overlay_hash": overlay_hash,
                    "sha256": signature(output),
                }
                atomic_json(manifest, state)
                print(f"[DONE] {name}: reused bg from {src_id} ($0)", flush=True)
                if progress_cb:
                    progress_cb(idx, total_scenes, name, "done")
                continue

            character_hash = digest(selected)
            overlay_hash = _overlay_hash(project, scene) if scene_is_stickman else ""
            image_seed = seed([name, character_hash, eff_style, prompt])
            prompt_hash = digest([prompt, character_hash, eff_style, image_seed, reuse_src_id])
            fingerprint = digest([adapter.name, adapter.model, prompt, character_hash, eff_style, image_seed, reuse_src_id])
            previous = entries.get(name, {})
            existing = next((scenes_dir / f"{name}{ext}" for ext in (".png", ".jpg", ".jpeg", ".webp")
                             if valid_image(scenes_dir / f"{name}{ext}")), None)

            is_auto_cache = (
                adapter.name == "auto"
                and existing is not None
                and previous.get("status") == "completed"
                and (previous.get("prompt_hash") == prompt_hash or previous.get("sha256") == signature(existing))
            )
            is_exact_cache = (
                previous.get("status") == "completed"
                and previous.get("fingerprint") == fingerprint
                and existing is not None
                and previous.get("sha256") == signature(existing)
            )
            if scene_is_stickman and bg_path.is_file() and _blank_background(bg_path):
                if adapter.name == "manual":
                    raise ValueError(f"{name}: nền trắng trống, hãy chọn lại ảnh nền.")
                existing = None
                is_exact_cache = is_auto_cache = False
            if not force and (is_exact_cache or is_auto_cache) and not (vision_qa and previous.get("qa_rejected")):
                if scene_is_stickman or is_integrated:
                    check_existing(name, scene, bg_path if scene_is_stickman and bg_path.is_file() else existing)
                if scene_is_stickman and bg_path.is_file() and previous.get("overlay_hash") != overlay_hash:
                    chars = resolve_scene_characters(project, scene)
                    if chars:
                        composite_scene(
                            bg_path,
                            output,
                            chars,
                            fg_path=fg_path,
                            shot_type=scene.get("shot_type"),
                            ground_level_ratio=scene.get("ground_level_ratio"),
                            scene_mood_light=scene.get("scene_mood_light"),
                        )
                    else:
                        fit_cover_rgba(Image.open(bg_path), 1080, 1920).convert("RGB").save(output, format="PNG")
                        fg_path.unlink(missing_ok=True)
                    previous["overlay_hash"] = overlay_hash
                    previous["sha256"] = signature(output)
                    entries[name] = previous
                    atomic_json(manifest, state)
                    print(f"[RECOMP] {name}: stickman 2D overlay ($0)", flush=True)
                    if progress_cb:
                        progress_cb(idx, total_scenes, name, "done")
                    continue
                print(f"[CACHE] {name}: image", flush=True)
                if progress_cb:
                    progress_cb(idx, total_scenes, name, "cached")
                continue
            try:
                if existing and (adapter.name == "manual" or (not force and not previous)):
                    if scene_is_stickman or is_integrated:
                        check_existing(name, scene, bg_path if scene_is_stickman and bg_path.is_file() else existing)
                    if existing != output:
                        install_image(existing.read_bytes(), output)
                    print(f"[IMPORT] {name}: image", flush=True)
                    used_provider = "manual"
                    used_model = "existing-image"
                else:
                    entries[name] = {"status": "generating", "fingerprint": fingerprint, "prompt_hash": prompt_hash}
                    atomic_json(manifest, state)
                    neg_prompt = str((context or {}).get("visual_style", {}).get("negative_prompt") or "").strip()
                    if is_integrated:
                        # Remove empty-background negative terms when drawing characters directly in Path A.
                        neg_prompt = ""
                    elif scene_is_stickman:
                        neg_prompt = merge_hard_bg_negative(neg_prompt)
                    scene_cast = scene.get("cast_ids") if isinstance(scene.get("cast_ids"), list) else scene.get("character_ids") or []
                    use_ref = mascot_ref if (is_integrated and mascot_ref and "nguoi_que_giai_ma" in scene_cast and _adapter_supports_ref(adapter)) else None

                    def _gen_once(eff_prompt: str, eff_seed: int) -> bytes:
                        kwargs: dict[str, Any] = {}
                        if neg_prompt:
                            kwargs["negative_prompt"] = neg_prompt
                        if use_ref is not None:
                            kwargs["reference_image_path"] = str(use_ref)
                        return adapter.generate(eff_prompt, eff_seed, **kwargs) if kwargs else adapter.generate(eff_prompt, eff_seed)

                    if is_integrated or (scene_is_stickman and vision_qa):
                        from vision_qa import inspect_scene_image

                        eff_prompt = prompt
                        attempts_log: list[dict[str, Any]] = []
                        total_tries = max(1, (max_qa_retries + 1) if vision_qa else 1)
                        target_for_qa = output if is_integrated else bg_path
                        qa_mode = "integrated_ai" if is_integrated else "sprite_overlay"
                        for qa_try in range(total_tries):
                            img_bytes = _gen_once(eff_prompt, image_seed + qa_try * 131)
                            install_image(img_bytes, target_for_qa)
                            apply_watermark_safe_crop(target_for_qa)
                            if not is_integrated and _blank_background(target_for_qa):
                                if qa_try + 1 < total_tries:
                                    continue
                                raise ValueError(f"{name}: nền trắng trống, cần ảnh có bối cảnh.")
                            if is_integrated:
                                bg_path.unlink(missing_ok=True)
                                fg_path.unlink(missing_ok=True)
                            if not vision_qa:
                                break
                            verdict = inspect_scene_image(
                                target_for_qa,
                                scene,
                                mascot_ref_path=use_ref,
                                llm_fn=vision_qa_fn,
                                render_mode=qa_mode,
                                cache_dir=None if force else folder / ".build_tmp" / "vision",
                            )
                            attempts_log.append(verdict)
                            if verdict["passed"] or verdict.get("qa_skipped"):
                                break
                            fix_msg = str(verdict.get("fix_instruction_en") or "").strip()
                            if qa_try + 1 < total_tries:
                                print(
                                    f"[VISION_QA] {name} retry {qa_try + 1}/{max_qa_retries} (score={verdict['score']}, defects={verdict['defects']})",
                                    flush=True,
                                )
                                if fix_msg:
                                    suffix = f". CRITICAL FIX: {fix_msg}"
                                    max_body = max(200, 2048 - len(suffix))
                                    base_p = prompt.rstrip(". ")
                                    if len(base_p) > max_body:
                                        base_p = base_p[:max_body].rsplit(" ", 1)[0].rstrip(" ,.;")
                                    eff_prompt = f"{base_p}{suffix}"
                        if attempts_log and not attempts_log[-1].get("passed") and not attempts_log[-1].get("qa_skipped"):
                            from vision_qa import render_procedural_cool_fallback_bg
                            print(f"[VISION_QA] {name}: exhausted {max_qa_retries} retries — generating clean cool procedural fallback.", flush=True)
                            render_procedural_cool_fallback_bg(target_for_qa, width=1080, height=1920, seed_idx=idx-1)
                            attempts_log[-1]["fallback"] = True
                            attempts_log[-1]["passed"] = False
                        if not is_integrated:
                            chars = resolve_scene_characters(project, scene)
                            if chars:
                                composite_scene(
                                    bg_path,
                                    output,
                                    chars,
                                    fg_path=fg_path,
                                    shot_type=scene.get("shot_type"),
                                    ground_level_ratio=scene.get("ground_level_ratio"),
                                    scene_mood_light=scene.get("scene_mood_light"),
                                )
                            else:
                                fit_cover_rgba(Image.open(bg_path), 1080, 1920).convert("RGB").save(output, format="PNG")
                                fg_path.unlink(missing_ok=True)
                        if attempts_log:
                            qa_results[name] = {
                                **attempts_log[-1],
                                "attempts": len(attempts_log),
                                "history": attempts_log,
                            }
                    else:
                        img_bytes = _gen_once(prompt, image_seed)
                        if scene_is_stickman:
                            install_image(img_bytes, bg_path)
                            chars = resolve_scene_characters(project, scene)
                            if chars:
                                composite_scene(
                                    bg_path,
                                    output,
                                    chars,
                                    fg_path=fg_path,
                                    shot_type=scene.get("shot_type"),
                                    ground_level_ratio=scene.get("ground_level_ratio"),
                                    scene_mood_light=scene.get("scene_mood_light"),
                                )
                            else:
                                fit_cover_rgba(Image.open(bg_path), 1080, 1920).convert("RGB").save(output, format="PNG")
                                fg_path.unlink(missing_ok=True)
                        else:
                            install_image(img_bytes, output)
                            fg_path.unlink(missing_ok=True)
                    used_provider = getattr(adapter, "last_used_provider", "") or adapter.name
                    used_model = getattr(adapter, "last_used_model", "") or adapter.model
                entries[name] = {
                    "status": "completed",
                    "provider": used_provider,
                    **({"qa_rejected": True} if name in qa_results and not qa_results[name].get("passed")
                       and not qa_results[name].get("qa_skipped") and not qa_results[name].get("fallback") else {}),
                    "model": used_model,
                    "fingerprint": fingerprint,
                    "prompt_hash": prompt_hash,
                    "seed": image_seed,
                    "sha256": signature(output),
                    **({"overlay_hash": overlay_hash} if scene_is_stickman else {}),
                }
                atomic_json(manifest, state)
                print(f"[DONE] {name}: image ({used_provider})", flush=True)
                if progress_cb:
                    progress_cb(idx, total_scenes, name, "done")
            except Exception as exc:
                entries[name] = {
                    "status": "failed",
                    "fingerprint": fingerprint,
                    "prompt_hash": prompt_hash,
                    "error": type(exc).__name__,
                }
                atomic_json(manifest, state)
                raise
    if vision_qa or qa_results:
        from vision_qa import build_contact_sheet, save_qa_report

        if qa_results:
            save_qa_report(
                folder,
                {
                    "render_mode": "integrated_ai" if is_integrated else "sprite_overlay",
                    "total_scenes": total_scenes,
                    "passed_count": sum(1 for v in qa_results.values() if v.get("passed")),
                    "retried_scenes": [k for k, v in qa_results.items() if int(v.get("attempts") or 1) > 1],
                    "scenes": qa_results,
                },
            )
        build_contact_sheet(folder, scenes, qa_results)
    return manifest


def main():
    parser = argparse.ArgumentParser(description="Generate scene images")
    parser.add_argument("project_json", type=Path)
    parser.add_argument("--provider", choices=ADAPTERS)
    parser.add_argument("--scene")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    process_project(args.project_json, args.provider, args.scene, args.force)


if __name__ == "__main__":
    main()
