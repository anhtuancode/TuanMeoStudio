"""Unified CLI for existing render and Phase 2 content pipeline (Vietnamese-only)."""
import argparse
import json
import os
import sys
import subprocess
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))
from render_short import main as render_main


def production_options(parser):
    parser.add_argument("--render-mode", choices=["integrated_ai", "sprite_overlay"], default="sprite_overlay")
    parser.add_argument("--director-mix", action="store_true")
    parser.add_argument("--director-skill")
    parser.add_argument("--preserve-script", action="store_true")
    args = parser.parse_args()
    scenes = json.loads(os.environ.get("STUDIO_LOCKED_SCENES", "null"))
    options = dict(render_mode=args.render_mode, director_mix=args.director_mix, director_skill=args.director_skill,
                   locked_scenes=scenes, preserve_script=args.preserve_script or bool(scenes),
                   max_project_cost=float(os.environ.get("STUDIO_MAX_PROJECT_COST", 0)))
    return args, options


def main():
    flags = {argument.split("=", 1)[0] for argument in sys.argv[1:]}
    if "--survival" in flags:
        from survival import run
        from phase2_common import safe_name, ROOT
        parser = argparse.ArgumentParser()
        parser.add_argument("--survival", action="store_true")
        parser.add_argument("--slug", required=True)
        parser.add_argument("--duration", type=int, required=True)
        parser.add_argument("--auto", action="store_true")
        args = parser.parse_args()
        root = Path(os.environ['STUDIO_PROJECTS_ROOT']) if os.getenv('STUDIO_PROJECTS_ROOT') else ROOT / 'projects'
        run(root / safe_name(args.slug), os.environ["STUDIO_SURVIVAL_IDEA"], args.duration, args.auto)
    elif "--analyze-style" in flags:
        raise ValueError("Chức năng phân tích style từ video mẫu đã được tắt để cố định thương hiệu Người Que và tránh tốn token AI.")
    elif "--create-project" in flags:
        from script_generator import create_project
        parser = argparse.ArgumentParser()
        parser.add_argument("--create-project", action="store_true")
        parser.add_argument("--idea", required=True)
        parser.add_argument("--style", required=True)
        parser.add_argument("--slug", required=True)
        parser.add_argument("--lang", default="vi")
        parser.add_argument("--duration", type=int, default=45)
        parser.add_argument("--motion-mode", choices=["hybrid", "full_motion"], default="hybrid")
        args, options = production_options(parser)
        if args.lang != "vi":
            raise ValueError("Phiên bản thuần Việt chỉ hỗ trợ Tiếng Việt (--lang vi).")
        create_project(args.idea, args.style, args.slug, "vi", args.duration, motion_mode=args.motion_mode, **options)
    elif "--create-longform" in flags:
        from script_generator import create_longform_project
        parser = argparse.ArgumentParser()
        parser.add_argument("--create-longform", action="store_true")
        parser.add_argument("--idea", required=True)
        parser.add_argument("--slug", required=True)
        parser.add_argument("--duration-min", type=int, default=15)
        parser.add_argument("--chapters", type=int, default=10)
        args = parser.parse_args()
        create_longform_project(args.idea, args.slug, duration_min=args.duration_min, chapters=args.chapters)
    elif "--plan-7d" in flags:
        raise ValueError("Chức năng lập kế hoạch 7 ngày AI đã được gỡ bỏ để tiết kiệm token.")
    elif "--trend-scan" in flags:
        raise ValueError("Chức năng Radar xu hướng đã được gỡ bỏ để tiết kiệm token.")
    elif "--full-auto" in flags:
        from full_pipeline import run_full_auto
        parser = argparse.ArgumentParser()
        parser.add_argument("--full-auto", action="store_true")
        parser.add_argument("--slug", required=True)
        parser.add_argument("--idea", default=None)
        parser.add_argument("--style", default=None)
        parser.add_argument("--duration", type=int, default=45)
        parser.add_argument("--motion-mode", choices=["hybrid", "full_motion"], default="hybrid")
        parser.add_argument("--provider", choices=["auto", "cloudflare", "pollinations", "aihorde", "gemini"], default="auto")
        parser.add_argument("--subtitle", choices=["ass", "remotion"], default="ass")
        parser.add_argument("--pause-before-render", action="store_true")
        args, options = production_options(parser)
        run_full_auto(
            args.slug,
            projects_root=Path(os.environ["STUDIO_PROJECTS_ROOT"]) if os.getenv("STUDIO_PROJECTS_ROOT") else None,
            idea=args.idea,
            style_name=args.style,
            duration=args.duration,
            motion_mode=args.motion_mode,
            image_provider=args.provider,
            subtitle_renderer=args.subtitle,
            **options,
            pause_before_render=args.pause_before_render,
        )
    elif "--stage" in flags:
        from image_engine import process_project
        from localization import output_paths, validate_lang
        parser = argparse.ArgumentParser()
        parser.add_argument("project_json", type=Path)
        parser.add_argument("--stage", choices=["image", "i2v", "render", "qa", "seo", "localize", "publish"], required=True)
        parser.add_argument("--provider", choices=["auto", "cloudflare", "pollinations", "aihorde", "gemini", "manual"])
        parser.add_argument("--scene")
        parser.add_argument("--force", action="store_true")
        parser.add_argument("--subtitle", choices=["ass", "remotion"], default="ass")
        parser.add_argument("--lang", default=None)
        parser.add_argument("--source-lang", default=None)
        parser.add_argument("--target-lang", default=None)
        parser.add_argument("--channel")
        parser.add_argument("--mode", choices=["private_draft", "unlisted", "scheduled", "public"], default="private_draft")
        parser.add_argument("--schedule-id")
        parser.add_argument("--publish-job-id")
        parser.add_argument("--allow-qa-override", action="store_true")
        args = parser.parse_args()

        if args.stage == "localize":
            raise ValueError("Tính năng dịch VI ↔ EN đã được gỡ bỏ trong phiên bản thuần Việt.")
        if args.lang in {"en", "all"} or (args.lang is not None and args.lang != "vi"):
            raise ValueError("Phiên bản thuần Việt chỉ hỗ trợ Tiếng Việt (--lang vi). Không hỗ trợ 'en' hoặc 'all'.")
        clean_lang = validate_lang(args.lang)

        proj_path = args.project_json.resolve()
        from shots import is_local
        project = json.loads(proj_path.read_text(encoding="utf-8-sig"))
        cafe = bool(project.get("pipeline", {}).get("cafe") or project.get("pipeline", {}).get("stage3d"))
        local = is_local(project) or cafe
        if local and args.stage in {"seo", "localize"}:
            raise ValueError("Chế độ 2D local dùng nội dung nhập trên máy.")
        if args.stage == "image":
            process_project(proj_path, args.provider, args.scene, args.force, vision_qa=not local, max_qa_retries=1)
        elif args.stage == "i2v":
            from i2v_engine import process_project as i2v
            i2v(proj_path, scene_id=args.scene, force=args.force)
        elif args.stage == "render":
            from render_short import render_project, render_lock
            with render_lock(proj_path.parent):
                if cafe:
                    from cafe_studio import render_cafe
                    render_cafe(proj_path, force=args.force)
                else:
                    render_project(proj_path, scene_id=args.scene, force=args.force, subtitle=args.subtitle, lang=clean_lang or "vi")
            if not local and not args.scene and not os.environ.get("STUDIO_SKIP_AUTO_SEO"):
                try:
                    eff_lang = clean_lang or "vi"
                    seo_path = output_paths(proj_path.parent, eff_lang)["seo"]
                    proj_data = json.loads(proj_path.read_text(encoding="utf-8-sig"))
                    vi_desc = str(((proj_data.get("localizations") or {}).get("vi") or {}).get("metadata", {}).get("description") or "").strip()
                    first_cmt = str(proj_data.get("first_comment_text") or "").strip()
                    if (not seo_path.is_file()) or (not vi_desc) or (not first_cmt):
                        from seo_generator import generate_seo
                        seo_res = generate_seo(proj_path, lang=eff_lang)
                        print(f"[DONE] SEO auto-generated: {seo_res['selected_title']}", flush=True)
                except Exception as exc:
                    print(f"[WARN] Auto-SEO skipped ({type(exc).__name__}: {exc})", flush=True)
        elif args.stage == "seo":
            from seo_generator import generate_seo
            result = generate_seo(proj_path, lang=clean_lang or "vi")
            print(f"[DONE] SEO generated: {result['selected_title']}")
        elif args.stage == "publish":
            if not args.channel:
                raise ValueError("--channel is required for --stage publish")
            from youtube_publisher import publish_from_cli
            result = publish_from_cli(
                proj_path,
                channel_id=args.channel,
                mode=args.mode,
                schedule_id=args.schedule_id,
                publish_job_id=args.publish_job_id,
                allow_qa_override=args.allow_qa_override,
                lang=clean_lang or "vi",
            )
            print(f"[DONE] YouTube video_id={result['youtube_video_id']}")
        else:
            from quality_check import assess
            from render_short import render_lock
            folder = proj_path.parent
            with render_lock(folder):
                pmap = output_paths(folder, clean_lang or "vi")
                raw = json.loads(proj_path.read_text(encoding="utf-8-sig"))
                if raw.get("engine") == "threads_gameplay":
                    from threads_renderer import thread_inputs
                    if not pmap["timeline"].is_file():
                        raise ValueError("Dựng lại video Threads để tạo mốc thời gian cho QA.")
                timeline = json.loads(pmap["timeline"].read_text(encoding="utf-8-sig"))
                if raw.get("engine") == "threads_gameplay" and timeline.get("thread_inputs") != thread_inputs(raw):
                    raise ValueError("Thẻ đã thay đổi. Dựng lại video trước khi kiểm tra QA.")
                from render_short import cached_json, write_json
                from localization import resolve_localized_project
                previous = cached_json(pmap["qa_report"])
                project = resolve_localized_project(raw, clean_lang or "vi")
                reference = None
                production = previous.get("production", {})
                if production and raw.get("engine", "media") == "media":
                    from render_short import subtitle_filter
                    work = pmap["work_dir"]
                    reference = (work / "video_concat.mp4", work / "voice_full.mp3",
                                 subtitle_filter(pmap["ass"]) if production.get("subtitle") == "ass" else "")
                report = assess(pmap["video"], timeline, pmap["qa_report"], timeline.get("width", 1080), timeline.get("height", 1920), timeline.get("fps", 30), project=None if cafe else project, reference=reference)
                repair = (previous.get("creative") or {}).get("repair")
                if previous.get("video_sha256") == report["video_sha256"]:
                    if repair and report.get("creative"):
                        report["creative"]["repair"] = repair
                    if production:
                        report["production"] = production
                    write_json(pmap["qa_report"], report)
                print(f"[vi] {report['status']}")
                if report["status"] == "failed":
                    sys.exit(1)
    else:
        render_main()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
