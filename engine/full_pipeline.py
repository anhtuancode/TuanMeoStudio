"""1-click pipeline: Script -> Voice timing -> Auto Images ($0) -> Render -> QA & SEO."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from phase2_common import ROOT, safe_name


def run_full_auto(
    slug: str,
    *,
    idea: str | None = None,
    style_name: str | None = None,
    duration: int = 45,
    motion_mode: str = "hybrid",
    image_provider: str = "auto",
    subtitle_renderer: str = "ass",
    render_mode: str = "sprite_overlay",
    locked_scenes: list[dict[str, Any]] | None = None,
    preserve_script: bool = False,
    director_mix: bool = False,
    director_skill: str | None = None,
    max_project_cost: float = 0,
    pause_before_render: bool = False,
    vision_qa: bool = True,
    projects_root: Path | None = None,
    require_youtube: bool = False,
    channel_id: str | None = None,
) -> dict[str, Any]:
    """Run all 4 production stages sequentially with smart resume and $0 defaults."""
    import image_engine
    import preflight
    import render_short
    import script_generator
    import seo_generator

    from shots import is_local
    started = last = time.perf_counter()
    stages = {}

    def finish(stage):
        nonlocal last
        now = time.perf_counter()
        stages[stage] = round(now - last, 3)
        last = now
        print(f"[TIMING] {stage} {stages[stage]}s", flush=True)

    def save_timing(report, qa):
        if "production" in qa:
            qa["production"]["pipeline"] = {
                "seconds": stages, "total_seconds": round(last - started, 3),
            }
            render_short.write_json(report, qa)

    clean_slug = safe_name(slug)
    proj_dir = (projects_root or (ROOT / "projects")) / clean_slug
    proj_json = proj_dir / "project.json"
    if proj_json.is_file():
        from survival import enabled, produce
        existing = json.loads(proj_json.read_text(encoding="utf-8-sig"))
        if enabled(existing):
            output = produce(proj_json, existing, render=not pause_before_render)
            return {"slug": clean_slug, "output_video": str(output or ""), "paused": pause_before_render}
    if proj_json.is_file() and is_local(json.loads(proj_json.read_text(encoding="utf-8-sig"))):
        project = json.loads(proj_json.read_text(encoding="utf-8-sig"))
        if project["pipeline"].get("locked_2d") and not any(s.get("shots") for s in project["scenes"]):
            from az_director import prepare
            from phase2_common import atomic_json
            print("[PROGRESS] 15% Đang chọn cảnh và đạo cụ theo kịch bản đã khóa.", flush=True)
            prepare(project, proj_dir / "scenes")
            atomic_json(proj_json, project)
        if project["pipeline"].get("locked_2d"):
            from az_review import repair_plan
            repaired = repair_plan(project)
            if repaired:
                project["az_repairs"] = repaired
                atomic_json(proj_json, project)
                print(f"[PROGRESS] 25% Đã sửa dữ liệu {len(repaired)} cảnh.", flush=True)
        image_engine.process_project(proj_json, provider="manual")
        finish("images")
        if pause_before_render:
            return {"slug": clean_slug, "paused": True}
        with render_short.render_lock(proj_dir):
            output = render_short.render_project(proj_json, subtitle=subtitle_renderer, lang="vi")
            finish("render")
            from localization import output_paths
            report = output_paths(proj_dir, "vi")["qa_report"]
            qa = json.loads(report.read_text(encoding="utf8")) if report.is_file() else {}
            if "production" in qa:
                qa["production"]["image_seconds"] = stages["images"]
                save_timing(report, qa)
            if project["pipeline"].get("locked_2d"):
                verdict = (qa.get("az_review") or {}).get("ai", {}).get("status","unverified")
                print(f"[PROGRESS] 100% MP4 đã dựng · AI {verdict}.", flush=True)
        return {"slug": clean_slug, "output_video": str(output), "seo_generated": False,
                "qa_status": qa.get("status"), "creative_score": (qa.get("creative") or {}).get("score")}

    pf = preflight.preflight_check(
        channel_id=channel_id,
        require_youtube=require_youtube,
        projects_dir=projects_root or (ROOT / "projects"),
    )
    if not pf["ok"]:
        raise RuntimeError("Pre-flight check failed: " + "; ".join(pf["errors_vi"]))
    finish("preflight")

    # STEP 1/4: Script & prompts (skip if project.json already exists for smart resume)
    if not proj_json.is_file():
        if not idea or not style_name:
            raise ValueError("Missing idea or style_name to create new project script")
        print("[PROGRESS] 5% [STEP 1/4] Đang viết kịch bản & tạo mô tả cho từng cảnh...", flush=True)
        script_generator.create_project(
            idea,
            style_name,
            clean_slug,
            lang="vi",
            duration=duration,
            motion_mode=motion_mode,
            render_mode=render_mode,
            locked_scenes=locked_scenes,
            preserve_script=preserve_script or bool(locked_scenes),
            director_mix=director_mix,
            director_skill=director_skill,
            max_project_cost=max_project_cost,
        )
        print("[PROGRESS] 20% [STEP 1/4] Đã tạo xong kịch bản & hồ sơ nhân vật.", flush=True)
    else:
        print("[PROGRESS] 20% [STEP 1/4] Đã có sẵn kịch bản.", flush=True)

    finish("script")
    from audio_pipeline import resolve_timeline
    from localization import output_paths, resolve_localized_project

    with render_short.render_lock(proj_dir):
        raw = json.loads(proj_json.read_text(encoding="utf-8-sig"))
        if raw.get("engine", "media") == "media":
            project = resolve_localized_project(raw, "vi")
            work_dir = output_paths(proj_dir, "vi")["work_dir"]
            work_dir.mkdir(parents=True, exist_ok=True)
            print("[PROGRESS] 21% [STEP 1/4] Đang đo lời thoại và khoảng nghỉ trước khi tạo hình...", flush=True)
            timeline, _ = resolve_timeline(
                project, work_dir, render_short.find_binary("ffmpeg"),
                render_short.find_binary("ffprobe"), render_short.FPS, save_timeline=False,
            )
            seconds = timeline["total_frames"] / timeline["fps"]
            target = project["meta"].get("targetDurationSec")
            longest = max(timeline["scenes"], key=lambda s: s["duration_ms"])
            detail = f"Thời lượng {seconds:.1f}s. Cảnh dài nhất {longest['id']} ({longest['duration_ms'] / 1000:.1f}s)."
            if isinstance(target, (int, float)) and target > 0:
                detail += f" Mục tiêu {target:g}s, chênh lệch {seconds - target:+.1f}s."
            print(f"[PROGRESS] 21% [STEP 1/4] {detail}", flush=True)

    # STEP 2/4: Auto-generate missing scene images sequentially (20% -> 65%)
    effective_provider = (image_provider or "auto").strip().lower()
    if effective_provider == "manual":
        effective_provider = "auto"

    finish("voice")
    def _on_img_progress(done_idx: int, total: int, scene_id: str, status: str) -> None:
        pct = 20 + int(round((done_idx / max(1, total)) * 45))
        verb = "Đã có sẵn" if status == "cached" else "Đã vẽ xong"
        print(
            f"[PROGRESS] {min(65, pct)}% [STEP 2/4] Đang tự động vẽ hình ảnh ({done_idx}/{total} cảnh — {verb} {scene_id})",
            flush=True,
        )

    print("[PROGRESS] 22% [STEP 2/4] Bắt đầu tạo hình ảnh tự động ($0)...", flush=True)
    image_engine.process_project(
        proj_json,
        provider=effective_provider,
        progress_cb=_on_img_progress,
        vision_qa=bool(vision_qa),
        max_qa_retries=1,
    )

    finish("images")
    contact_sheet = proj_dir / "contact_sheet.jpg"
    if vision_qa and (proj_dir / "qa_report.json").is_file():
        checks = json.loads((proj_dir / "qa_report.json").read_text(encoding="utf-8-sig"))
        for name, result in checks.get("scenes", {}).items():
            if not result.get("passed") and not result.get("qa_skipped") and not result.get("fallback"):
                detail = ", ".join(result.get("defects") or ["Ảnh chưa đạt"])
                raise ValueError(f"VISION_QA_BLOCKED {name} {detail}")
            if result.get("fallback"):
                print(f"[VISION_QA] {name}: dùng nền procedural fallback sạch để tiếp tục dựng.", flush=True)
    if pause_before_render:
        print(f"[PAUSED] Review contact sheet before rendering: {contact_sheet}", flush=True)
        return {
            "slug": clean_slug,
            "paused": True,
            "contact_sheet": str(contact_sheet) if contact_sheet.is_file() else "",
            "qa_report": str(proj_dir / "qa_report.json") if (proj_dir / "qa_report.json").is_file() else "",
        }

    # STEP 3/4: Audio-First TTS + Full-bleed 1080x1920 MP4 + Auto-QA (65% -> 90%)
    print("[PROGRESS] 66% [STEP 3/4] Đang ghép giọng đọc, phụ đề và dựng video MP4...", flush=True)
    with render_short.render_lock(proj_dir):
        scenes_dir = proj_dir / "scenes"
        def clip_versions():
            return {p.name: render_short.media_signature(p)
                    for ext in (".mp4", ".mov", ".webm") for p in scenes_dir.glob(f"*{ext}")
                    if p.is_file() and not p.name.startswith(".")}

        before = clip_versions()
        out_mp4 = render_short.render_project(proj_json, subtitle=subtitle_renderer, lang="vi")
        late_clips = [name for name, version in clip_versions().items() if before.get(name) != version]
        if late_clips:
            print(
                f"[PROGRESS] 82% [STEP 3/4] Phát hiện {len(late_clips)} clip chuyển động mới tải lên trong lúc dựng — đang ghép lại ngay...",
                flush=True,
            )
            out_mp4 = render_short.render_project(proj_json, subtitle=subtitle_renderer, lang="vi")
    finish("render")
    qa_path = output_paths(proj_dir, "vi")["qa_report"]
    qa = json.loads(qa_path.read_text(encoding="utf-8-sig")) if qa_path.is_file() else {}
    qa_status = qa.get("status")
    print(f"[PROGRESS] 90% [STEP 3/4] Đã xuất video {out_mp4.name}. QA {qa_status or 'chưa kiểm tra'}.", flush=True)

    # STEP 4/4: SEO metadata & thumbnail (soft-fail so a transient SEO glitch never invalidates the MP4)
    print("[PROGRESS] 92% [STEP 4/4] Đang tạo tiêu đề, mô tả & ảnh bìa YouTube...", flush=True)
    seo_ok = False
    try:
        seo_generator.generate_seo(proj_json, lang="vi")
        seo_ok = True
    except Exception as exc:
        print(f"[WARN] [STEP 4/4] Chưa tạo được SEO AI ({type(exc).__name__}: {exc}). Đã giữ video MP4.", flush=True)

    finish("seo")
    with render_short.render_lock(proj_dir):
        latest = json.loads(qa_path.read_text(encoding="utf-8-sig")) if qa_path.is_file() else {}
        if latest.get("video_sha256") == qa.get("video_sha256"):
            save_timing(qa_path, latest)
    message = "Xem lại video trước khi đăng." if qa_status == "passed" else "Kiểm tra kết quả QA trước khi đăng."
    print(f"[PROGRESS] 100% [STEP 4/4] {message}", flush=True)
    return {
        "slug": clean_slug,
        "output_video": str(out_mp4),
        "seo_generated": seo_ok,
        "qa_status": qa_status,
        "creative_score": (qa.get("creative") or {}).get("score"),
    }
