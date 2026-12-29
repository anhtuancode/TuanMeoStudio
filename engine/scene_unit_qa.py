"""Pre-Stitch Scene Unit Verifier & Local Auto-Healer ($0, zero heavy ML deps)."""
from __future__ import annotations

from typing import Any

# Maps Vietnamese visual_action keywords / required_props cues -> canonical stickman_compositor PROP
_ACTION_PROP_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("bản đồ", "map", "blueprint", "bản vẽ", "cuộn giấy"), "blueprint"),
    (("hóa đơn", "invoice", "document", "giấy tờ", "hồ sơ", "tờ giấy"), "invoice"),
    (("đóng mộc", "con dấu", "stamp", "dấu đỏ"), "stamp"),
    (("kính lúp", "magnifier", "soi kỹ"), "magnifier"),
    (("điện thoại", "phone", "smartphone", "nhắn tin"), "phone"),
    (("bóng đèn", "lightbulb", "ý tưởng", "nảy ra"), "bulb"),
    (("cuốn sách", "quyển sách", "book", "đọc sách"), "book"),
    (("cà phê", "coffee", "cốc nước", "ly trà"), "coffee"),
    (("chảo", "frying pan", "rán trứng"), "frying_pan"),
    (("chìa khóa", "car key", "khóa xe"), "car_key"),
    (("điều khiển", "remote"), "remote"),
)


def infer_required_prop_for_scene(scene: dict[str, Any]) -> str | None:
    """Infer a canonical 2D stickman prop when visual_action or required_props calls for a held object."""
    action = str(scene.get("visual_action") or "").casefold()
    req_props = " ".join(str(p) for p in (scene.get("required_props") or [])).casefold()
    combined = f"{action} {req_props}"
    if not combined.strip():
        return None
    has_hold_verb = any(
        v in action
        for v in ("cầm", "giơ", "đập", "đóng mộc", "cuộn", "soi", "đọc", "uống", "bấm", "chỉ bằng")
    )
    if not has_hold_verb and not req_props.strip():
        return None
    for keywords, prop_name in _ACTION_PROP_RULES:
        if any(kw in combined for kw in keywords):
            return prop_name
    return None


def verify_and_heal_scene_unit(
    scene: dict[str, Any],
    timing: dict[str, Any] | None = None,
    *,
    is_first: bool = False,
    next_scene: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate and non-destructively heal a single scene BEFORE stitching into the full MP4.

    Returns a summary dict: {"healed": bool, "actions": [...], "warnings": [...]}.
    Mutates `scene` in-memory only when a deterministic local improvement is safe.
    """
    actions: list[str] = []
    warnings: list[str] = []

    # 1. Prop Unit Check: auto-attach missing canonical prop onto active speaker when visual_action demands it
    actors = scene.get("stickman_overlay")
    if isinstance(actors, list) and actors and not scene.get("action_tracks") and str(scene.get("shot_type") or "") != "macro_object_only":
        all_none = all(
            isinstance(a, dict) and str(a.get("prop") or "none").strip().lower() in {"", "none"}
            for a in actors
        )
        if all_none:
            inferred = infer_required_prop_for_scene(scene)
            if inferred:
                active_id = str(scene.get("active_speaker_id") or "").strip()
                target_actor = next(
                    (a for a in actors if isinstance(a, dict) and str(a.get("character_id") or "") == active_id),
                    actors[0] if isinstance(actors[0], dict) else None,
                )
                if target_actor is not None:
                    # Never combine prop='bulb' with reaction_icon='bulb'
                    if not (inferred == "bulb" and str(scene.get("reaction_icon") or "").lower() == "bulb"):
                        target_actor["prop"] = inferred
                        actions.append(f"auto_prop:{inferred}")

    # 2. Subtitle Safe-Zone Check: prevent lower captions from overlapping hands/props on single-actor medium/close shots
    if (
        isinstance(actors, list)
        and len(actors) == 1
        and scene.get("subtitle_y_ratio") is None
        and str(scene.get("layout_type") or "standard") == "standard"
    ):
        shot = str(scene.get("shot_type") or "").strip().lower()
        has_prop = str((actors[0] or {}).get("prop") or "none").strip().lower() not in {"", "none"}
        if shot == "close_reaction" or (shot == "medium_scene" and has_prop and not is_first):
            scene["subtitle_y_ratio"] = 0.24
            actions.append("subtitle_safe_zone:0.24")

    # 3. Audio Unit Check: speech rate & section-transition breathing room
    if isinstance(timing, dict):
        nar = str(scene.get("narration") or "").strip()
        words_cnt = len(nar.split())
        dur_ms = float(timing.get("duration_ms") or 0.0)
        pause_ms = float(timing.get("pause_after_ms") or 0.0)
        speech_s = max(0.0, (dur_ms - pause_ms) / 1000.0)
        if speech_s > 0.2 and words_cnt / speech_s > 7.8:
            warnings.append(f"fast_speech:{words_cnt / speech_s:.1f}wps")
            if pause_ms < 180 and next_scene is not None:
                scene["pause_after_ms"] = max(int(scene.get("pause_after_ms") or 0), 180)
                actions.append("pause_pad:180ms")

    # 4. Whiteboard Empty Guard (pre-stitch fallback)
    if str(scene.get("layout_type") or "").strip().lower() == "whiteboard_side":
        from stickman_compositor import has_valid_whiteboard_content

        if not has_valid_whiteboard_content(scene):
            scene["layout_type"] = "standard"
            actions.append("fallback_empty_whiteboard:standard")

    return {"healed": bool(actions), "actions": actions, "warnings": warnings}


def preflight_2d(project, media, timeline):
    """Check the resolved speech clock and the exact sources selected for local 2D."""
    from PIL import Image
    from image_engine import _blank_background
    from render_short import _sub_image_frames, _subtitle_scene_meta
    from director_skill_router import resolve_active_skill
    from shots import effective_scene
    from stage_2d import validate_tracks, action_state
    from stickman_preview import _captions, _overlap, has_caption_risk
    from stickman_compositor import resolve_prop_name

    issues = []
    fps = timeline["fps"]
    for scene, paths, timing in zip(project["scenes"], media, timeline["scenes"]):
        sid = timing["id"]
        shots = scene.get("shots") or []
        frames = timing["end_frame"] - timing["start_frame"]
        start = timing["start_frame"]
        shot_id = None

        def flag(code, message, severity="error"):
            issues.append({"scene_id": sid, "shot_id": shot_id, "frame": start, "code": code,
                           "message": message, "severity": severity})

        if not paths or paths[0].suffix.lower() in {".mov", ".mp4", ".webm"}:
            continue
        if not shots and not project.get("pipeline", {}).get("local_2d"):
            continue
        tracks = scene.get("action_tracks") or []
        try:
            validate_tracks(tracks)
        except ValueError as exc:
            flag("action", str(exc))
            continue
        if any(track["end"] * fps > frames + .5 for track in tracks):
            flag("action_time", "Hành động vượt thời lượng lời thoại. Rút ngắn hoặc dời mốc kết thúc.")
        for track in tracks:
            state = action_state(tracks, track["actor"], track["start"])
            if track["action"] == "drink" and state["held"] and state.get("prop") == "phone":
                flag("prop_state", "Nhân vật đang cầm điện thoại. Đặt xuống và cầm ly trước khi uống.")
        if shots:
            lengths = _sub_image_frames(timing, len(shots), frames, shots)
        else:
            lengths = [frames]
        meta = _subtitle_scene_meta(scene, timing, resolve_active_skill(project, scene), scene, None)
        captions = list(_captions(scene, 540, 960, meta))
        required = set(scene.get("required_props") or [])
        declared = set()
        for index, (path, count) in enumerate(zip(paths, lengths)):
            shot = shots[index] if shots else {}
            shot_id = shot.get("id")
            view = effective_scene(scene, shot, start - timing["start_frame"]) if shots else scene
            if shot_id in timing.get("missing_shot_phrases", []):
                flag("phrase", "Không tìm thấy cụm lời để cắt. Chọn lại mốc thoại.")
            if not shot.get("allow_blank") and _blank_background(path):
                flag("blank", "Nền gần như trắng toàn bộ. Đổi ảnh hoặc xác nhận nền trắng có chủ đích.")
            slide = shot.get("slide")
            if slide:
                with Image.open(path.with_name(slide["image"])) as layer:
                    if not layer.convert("RGBA").getchannel("A").getbbox():
                        flag("empty_layer", "Lớp chuyển động trống. Chọn lại ảnh đạo cụ.")
            if "focus" in shot:
                focus = [round(v * size) for v, size in zip(shot["focus"], (540, 960, 540, 960))]
                if any(_overlap(c[0], focus) for c in captions):
                    flag("caption", "Phụ đề che vùng thao tác. Dời chữ hoặc đổi bố cục.")
            if shot.get("layered"):
                actors = view.get("stickman_overlay") or []
                ids = {a.get("character_id") for a in actors}
                declared.update(a.get("prop") for a in actors if a.get("prop") not in (None, "none"))
                if has_caption_risk(project, view, meta):
                    flag("caption", "Phụ đề có thể che nhân vật hoặc vật cầm. Kiểm tra góc này.", "warning")
                for track in tracks:
                    if track["start"] * fps >= start + count - timing["start_frame"] or track["end"] * fps <= start - timing["start_frame"]:
                        continue
                    if track["actor"] not in ids:
                        flag("actor", "Thiếu nhân vật thực hiện hành động trong góc này.")
                    if track["action"] == "grab":
                        declared.add(track.get("prop", "coffee"))
                    if track["action"] in {"grab", "release"} and not view.get("anchors", {}).get("cup"):
                        flag("anchor", "Thiếu điểm đặt ly. Chọn vị trí ly trên bàn.")
                    if track["action"] in {"sit_down", "stand_up"} and not (view.get("anchors", {}).get("seat") or view.get("vehicle")):
                        flag("anchor", "Thiếu điểm ngồi. Chọn vị trí ghế.")
            declared.update(shot.get("props", []))
            start += count
        if required and shots:
            missing = {p for p in required if p not in declared and resolve_prop_name(p) not in declared}
            if missing:
                shot_id, start = None, timing["start_frame"]
                severity = "error" if any("props" in shot for shot in shots) else "warning"
                flag("props", "Kiểm tra đạo cụ còn thiếu · " + ", ".join(sorted(missing)), severity)
    return issues


def review_frames(project, timeline, clips, captions, work_dir, ffmpeg):
    """Sample the renderer's scene clips on the final speech clock, without exporting a full MP4."""
    from render_short import (generate_ass_subtitles, media_signature, fingerprint, cached_json,
                              run_cmd, subtitle_filter, write_json)

    fps = timeline["fps"]
    ass = work_dir / "review.ass"
    generate_ass_subtitles(captions, ass, width=timeline["width"], height=timeline["height"])
    result = []
    for index, (scene, timing, clip) in enumerate(zip(project["scenes"], timeline["scenes"], clips)):
        first = timing["start_frame"]
        length = timing["end_frame"] - first
        samples = []
        offset = 0
        views = scene.get("shots") or [{}]
        lengths = timing.get("sub_image_frames", [length])
        for shot, n in zip(views, lengths):
            count = min(n, length - offset)
            if count <= 0:
                break
            # The slide renderer reaches its target at 65%. Rig contacts are on the scene clock.
            contacts = {min(count - 1, round(count * .65))} if shot.get("slide") else set()
            for track in scene.get("action_tracks", []):
                if track["action"] not in {"grab", "drink", "release", "use_phone"}:
                    continue
                fraction = {"grab": .33, "release": .67, "drink": .5, "use_phone": .33}[track["action"]]
                mark = round((track["start"] + fraction * (track["end"] - track["start"])) * fps)
                if offset <= mark < offset + count:
                    contacts.add(mark - offset)
            for frame in sorted({0, count - 1} | (contacts or {count // 2})):
                samples.append({"frame": first + offset + frame, "shot_id": shot.get("id"),
                                "image": f"review_{index:02d}_{len(samples):02d}.jpg"})
                if frame in contacts:
                    samples[-1]["motion"] = {"file": clip.name, "start": (offset + max(0, frame - 15)) / fps,
                                             "end": (offset + min(count, frame + 16)) / fps}
            offset += count
        manifest = work_dir / f"review_{index:02d}.json"
        key = fingerprint(["review-v2", media_signature(clip), captions[index], samples])
        cached = cached_json(manifest)
        pictures = [work_dir / s["image"] for s in samples]
        if cached.get("key") != key or not all(p.is_file() and p.stat().st_size for p in pictures):
            select = "+".join(f"eq(n,{s['frame'] - first})" for s in samples)
            vf = (f"select='{select}',setpts=PTS+{first}/{fps}/TB,"
                  f"{subtitle_filter(ass)},scale=270:-2:flags=area")
            run_cmd([ffmpeg, "-y", "-i", str(clip), "-vf", vf, "-fps_mode", "passthrough",
                     "-frames:v", str(len(samples)), "-q:v", "3", "-start_number", "0",
                     str(work_dir / f"review_{index:02d}_%02d.jpg")], desc=f"review {timing['id']}")
            if not all(p.is_file() and p.stat().st_size for p in pictures):
                raise RuntimeError(f"{timing['id']}: thiếu ảnh xem thử.")
            write_json(manifest, {"key": key})
        result.append({"scene_id": timing["id"], "samples": samples})
    return result
