"""Generate Gate A asset contact sheets, Gate B Office V2 MP4 + 5 frames, and Gate C Freeship Before/After MP4s.

100% local $0 execution (Pillow, NumPy, VieNeu-TTS, FFmpeg).
Outputs MP4s to scratch dir (outside Git) and compact JPEG QA sheets to docs/qa_2d/.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

import render_short
from actions_2d import ACTIONS_60
from director_2d import direct
from expressions_2d import EXPRESSIONS_32
from locations_2d import LOCATIONS_30, cached_location_png, render_location_bg
from phase2_common import atomic_json
from shots import local_project
from stage_2d import rig_frame
from stickman_compositor import CHARACTER_VIEWS_8, detect_letterbox_edges, render_stickman_rgba

OUT_ROOT = Path(r"C:\Users\TUAN\.gemini\antigravity\brain\1ff1a63a-0322-4257-9921-38be2dcbbe90\scratch\renders")
QA_DIR = ROOT / "docs" / "qa_2d"
FONT_PATH = ROOT / "assets" / "fonts" / "BeVietnamPro-ExtraBold.ttf"


def _font(sz: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(str(FONT_PATH), sz)
    except OSError:
        return ImageFont.load_default()


def make_gate_a_sheets() -> dict[str, str]:
    QA_DIR.mkdir(parents=True, exist_ok=True)
    # 1. 30 Locations (6x5 grid)
    tw, th = 180, 320
    cols, rows = 6, 5
    sheet_loc = Image.new("RGB", (cols * tw, rows * (th + 26)), (12, 20, 34))
    dl = ImageDraw.Draw(sheet_loc)
    for i, loc in enumerate(LOCATIONS_30):
        im = render_location_bg(loc.id, "wide", "cool_studio", width=tw, height=th, blur_radius=2.0)
        x = (i % cols) * tw
        y = (i // cols) * (th + 26)
        sheet_loc.paste(im, (x, y))
        dl.text((x + tw // 2, y + th + 13), loc.id, fill=(226, 232, 240), font=_font(13), anchor="mm")
    p_loc = QA_DIR / "sheet_30_locations.jpg"
    sheet_loc.save(p_loc, "JPEG", quality=88)

    # 2. 32 Expressions + 8 Views (8x5 grid)
    ew, eh = 160, 210
    sheet_expr = Image.new("RGB", (8 * ew, 5 * (eh + 24)), (18, 34, 52))
    de = ImageDraw.Draw(sheet_expr)
    for i, expr in enumerate(EXPRESSIONS_32):
        sp = render_stickman_rgba(
            {"character_archetype": "host_cam", "expression": expr, "view_id": "front", "pose": "standing"},
            target_height=eh, supersample=2,
        )
        tile = Image.new("RGBA", (ew, eh), (18, 34, 52, 255))
        tile.alpha_composite(sp, ((ew - sp.width) // 2, 0))
        x, y = (i % 8) * ew, (i // 8) * (eh + 24)
        sheet_expr.paste(tile.convert("RGB"), (x, y))
        de.text((x + ew // 2, y + eh + 12), expr, fill=(250, 204, 21), font=_font(12), anchor="mm")
    for j, view in enumerate(CHARACTER_VIEWS_8):
        sp = render_stickman_rgba(
            {"character_archetype": "host_cam", "expression": "neutral", "view_id": view, "pose": "standing"},
            target_height=eh, supersample=2,
        )
        tile = Image.new("RGBA", (ew, eh), (12, 46, 56, 255))
        tile.alpha_composite(sp, ((ew - sp.width) // 2, 0))
        x, y = j * ew, 4 * (eh + 24)
        sheet_expr.paste(tile.convert("RGB"), (x, y))
        de.text((x + ew // 2, y + eh + 12), f"v:{view}", fill=(34, 211, 238), font=_font(11), anchor="mm")
    p_expr = QA_DIR / "sheet_32_expressions.jpg"
    sheet_expr.save(p_expr, "JPEG", quality=90)

    # 3. 60 Actions (10x6 grid) on bright cool-slate background so all dark limbs/joints are crystal clear
    aw, ah = 136, 190
    sheet_act = Image.new("RGB", (10 * aw, 6 * (ah + 22)), (30, 41, 59))
    da = ImageDraw.Draw(sheet_act)
    base_sp = render_stickman_rgba(
        {"character_archetype": "host_cam", "_rig_body": True, "pose": "standing", "expression": "neutral"},
        target_height=130, supersample=2,
    )
    for i, act in enumerate(ACTIONS_60):
        tile = Image.new("RGB", (aw, ah), (203, 213, 225))
        actor = {"id": "host", "pose": "standing", "facing": "right", "world_x": 0.0, "world_y": 78.0, "prop": "none"}
        scene = {"action_tracks": [{"actor": "host", "action": act, "start": 0.0, "end": 1.0}]}
        rig_frame(tile, base_sp, actor, scene, 0.5)
        x, y = (i % 10) * aw, (i // 10) * (ah + 22)
        sheet_act.paste(tile, (x, y))
        da.text((x + aw // 2, y + ah + 11), act, fill=(248, 250, 252), font=_font(10), anchor="mm")
    p_act = QA_DIR / "sheet_60_actions.jpg"
    sheet_act.save(p_act, "JPEG", quality=88)

    return {"locations": str(p_loc), "expressions": str(p_expr), "actions": str(p_act)}


def _extract_frame(ffmpeg: str, mp4: Path, sec: float, out_jpg: Path) -> Path:
    subprocess.run(
        [ffmpeg, "-y", "-ss", f"{sec:.3f}", "-i", str(mp4), "-frames:v", "1", "-q:v", "2", str(out_jpg)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return out_jpg


def _probe_info(ffprobe: str, mp4: Path) -> dict[str, Any]:
    out = subprocess.check_output(
        [ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(mp4)],
        text=True,
    )
    data = json.loads(out)
    v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    return {
        "duration_sec": round(float(data.get("format", {}).get("duration", 0)), 3),
        "width": int(v.get("width", 0)),
        "height": int(v.get("height", 0)),
        "fps": v.get("r_frame_rate"),
        "nb_frames": int(v.get("nb_frames", 0)) if str(v.get("nb_frames", "")).isdigit() else 0,
    }


def _copy_cached_voices(src_dir: Path, dst_dir: Path) -> None:
    dst_dir.mkdir(parents=True, exist_ok=True)
    for f in src_dir.glob("voice_*"):
        shutil.copy2(f, dst_dir / f.name)


def render_office_v2(ffmpeg: str, ffprobe: str) -> dict[str, Any]:
    proj_dir = OUT_ROOT / "office_v2"
    scenes_dir = proj_dir / "scenes"
    if proj_dir.exists():
        # Preserve cached voice files across iterations so re-renders stay ultra fast
        saved_voices = proj_dir / ".build_tmp" / "vi"
        tmp_v = OUT_ROOT / "_office_v_keep"
        if saved_voices.is_dir():
            if tmp_v.exists():
                shutil.rmtree(tmp_v)
            shutil.copytree(saved_voices, tmp_v)
        shutil.rmtree(proj_dir)
        proj_dir.mkdir(parents=True, exist_ok=True)
        if tmp_v.is_dir():
            shutil.copytree(tmp_v, proj_dir / ".build_tmp" / "vi")
            shutil.rmtree(tmp_v)
    scenes_dir.mkdir(parents=True, exist_ok=True)

    lines = [
        "Họp năm phút, mất cả tiếng!",
        "Sếp nhắn, họp năm phút thôi.",
        "Tôi nhìn đồng hồ. Đúng năm phút.",
        "Nhưng có mười hai người ngồi chờ.",
        "Mười hai người nhân năm phút, bằng sáu mươi phút.",
        "Tôi hỏi, mình nhắn một dòng được không?",
        "Sếp gật đầu. Rồi đặt lịch họp tiếp.",
        "Thế là cả nhóm lại rơi vào vòng lặp, đúng kiểu...",
    ]
    project = local_project("Họp năm phút, mất cả tiếng", lines)
    project["scenes"][-1]["loop_ending"] = True
    project["scenes"][-1]["beat"] = "loop_ending"
    project["scenes"][-1]["pause_after_ms"] = 380
    direct(project, scenes_dir, topic="office", add_payoff=True)
    pj = proj_dir / "project.json"
    atomic_json(pj, project)

    # Clear cached card clips so updated math_steps / calendar_alert renders fresh (voices stay cached)
    vi_tmp = proj_dir / ".build_tmp" / "vi"
    if vi_tmp.is_dir():
        for stale in list(vi_tmp.glob("clip_*.mp4")) + list(vi_tmp.glob("clip_*.json")) + list(vi_tmp.glob("shot_*")):
            stale.unlink(missing_ok=True)
    out_mp4 = render_short.render_project(pj, lang="vi", force=False)
    v2_copy = OUT_ROOT / "output_vi_v2.mp4"
    shutil.copy2(out_mp4, v2_copy)

    # Extract 5 required frames + contact sheet
    stamps = [0.2, 2.0, 3.0, 6.5, 12.5]
    info = _probe_info(ffprobe, v2_copy)
    frames = []
    for sec in stamps:
        safe_s = min(sec, max(0.1, info["duration_sec"] - 0.15))
        fp = _extract_frame(ffmpeg, v2_copy, safe_s, OUT_ROOT / f"office_v2_{sec:.1f}s.jpg")
        frames.append((sec, fp))

    sheet = Image.new("RGB", (len(frames) * 288, 512 + 34), (10, 18, 30))
    sd = ImageDraw.Draw(sheet)
    for i, (sec, fp) in enumerate(frames):
        im = Image.open(fp).convert("RGB").resize((288, 512), Image.Resampling.LANCZOS)
        sheet.paste(im, (i * 288, 0))
        sd.text((i * 288 + 144, 529), f"{sec:04.1f}s", fill=(250, 204, 21), font=_font(22), anchor="mm")
    sheet_path = QA_DIR / "office_v2_5frames.jpg"
    sheet.save(sheet_path, "JPEG", quality=90)

    qa_rep = json.loads((proj_dir / ".build_tmp" / "vi" / "qa_report.json").read_text(encoding="utf-8"))
    return {
        "mp4": str(v2_copy),
        "sheet": str(sheet_path),
        "probe": info,
        "shots": sum(len(s.get("shots", [])) for s in project["scenes"]),
        "scenes": len(project["scenes"]),
        "qa_status": qa_rep.get("status"),
        "creative_score": qa_rep.get("creative", {}).get("score"),
        "weakest_scene": min((r.get("score", 100) for r in qa_rep.get("creative", {}).get("scenes", [])), default=100),
        "warnings": len(qa_rep.get("issues", [])),
    }


def render_freeship_before_after(ffmpeg: str, ffprobe: str) -> dict[str, Any]:
    lines = [
        "Tiết kiệm mười lăm nghìn. Mất thêm một trăm nghìn!",
        "Giỏ hàng đang một trăm chín mươi chín nghìn, phí ship mười lăm nghìn.",
        "Nhưng mua thêm một trăm nghìn là được miễn phí vận chuyển.",
        "Thế là bấm mua thêm một món vô dụng, thấy mình quá thông minh.",
        "Hóa đơn từ hai trăm mười bốn nghìn vọt lên hai trăm chín mươi chín nghìn.",
        "Shipper giao cả đống hàng, nhìn lại ví trống rỗng.",
        "Lỗ thêm tám mươi lăm nghìn để được miễn phí, đúng kiểu...",
    ]

    # AFTER (V2) first so we generate clean voices once and copy exact same WAV/MP3s to BEFORE (V1)
    after_dir = OUT_ROOT / "freeship_after"
    if after_dir.exists():
        shutil.rmtree(after_dir)
    (after_dir / "scenes").mkdir(parents=True)
    p_after = local_project("Bẫy Freeship V2", lines)
    p_after["scenes"][-1]["loop_ending"] = True
    p_after["scenes"][-1]["beat"] = "loop_ending"
    p_after["scenes"][-1]["pause_after_ms"] = 380
    p_after["scenes"][-2]["bgm_mode"] = "comedy_silence"
    direct(p_after, after_dir / "scenes", topic="freeship", add_payoff=True)
    atomic_json(after_dir / "project.json", p_after)
    after_mp4 = render_short.render_project(after_dir / "project.json", lang="vi", force=False)
    after_copy = OUT_ROOT / "freeship_after.mp4"
    shutil.copy2(after_mp4, after_copy)

    # BEFORE (V1): single flat navy background, 1 angle per scene, static pose, no card animations, no comedy_silence
    before_dir = OUT_ROOT / "freeship_before"
    if before_dir.exists():
        shutil.rmtree(before_dir)
    (before_dir / "scenes").mkdir(parents=True)
    flat_bg = before_dir / "scenes" / "flat_navy.png"
    Image.new("RGB", (1080, 1920), (20, 34, 58)).save(flat_bg, "PNG")
    p_before = local_project("Bẫy Freeship V1", lines)
    p_before.pop("audio", None)
    for sc in p_before["scenes"]:
        sc["media"] = "flat_navy.png"
        sc["subtitle_y_ratio"] = 0.78
        sc["lock_subtitle_axis"] = False
        sc["auto_foley_sfx"] = False
        sc["stickman_overlay"] = [{"character_id": "host", "pose": "standing", "position": "center", "expression": "neutral"}]
    atomic_json(before_dir / "project.json", p_before)
    _copy_cached_voices(after_dir / ".build_tmp" / "vi", before_dir / ".build_tmp" / "vi")
    before_mp4 = render_short.render_project(before_dir / "project.json", lang="vi", force=False)
    before_copy = OUT_ROOT / "freeship_before.mp4"
    shutil.copy2(before_mp4, before_copy)

    # Build side-by-side Before vs After comparison sheet at 4 key timestamps
    bi = _probe_info(ffprobe, before_copy)
    ai = _probe_info(ffprobe, after_copy)
    stamps = [0.25, 3.0, 8.5, max(0.5, min(bi["duration_sec"], ai["duration_sec"]) - 1.2)]
    sheet = Image.new("RGB", (len(stamps) * 288, 512 * 2 + 64), (10, 18, 30))
    sd = ImageDraw.Draw(sheet)
    for i, sec in enumerate(stamps):
        fb = _extract_frame(ffmpeg, before_copy, min(sec, bi["duration_sec"] - 0.1), OUT_ROOT / f"fs_b_{i}.jpg")
        fa = _extract_frame(ffmpeg, after_copy, min(sec, ai["duration_sec"] - 0.1), OUT_ROOT / f"fs_a_{i}.jpg")
        sheet.paste(Image.open(fb).convert("RGB").resize((288, 512), Image.Resampling.LANCZOS), (i * 288, 0))
        sd.text((i * 288 + 144, 528), f"V1 · {sec:.1f}s", fill=(148, 163, 184), font=_font(18), anchor="mm")
        sheet.paste(Image.open(fa).convert("RGB").resize((288, 512), Image.Resampling.LANCZOS), (i * 288, 544))
        sd.text((i * 288 + 144, 1072), f"V2 · {sec:.1f}s", fill=(250, 204, 21), font=_font(18), anchor="mm")
    sheet_path = QA_DIR / "freeship_before_after.jpg"
    sheet.save(sheet_path, "JPEG", quality=88)

    qa_b = json.loads((before_dir / ".build_tmp" / "vi" / "qa_report.json").read_text(encoding="utf-8"))
    qa_a = json.loads((after_dir / ".build_tmp" / "vi" / "qa_report.json").read_text(encoding="utf-8"))
    return {
        "before": {"mp4": str(before_copy), "probe": bi, "qa_status": qa_b.get("status"), "creative_score": qa_b.get("creative", {}).get("score"), "shots": len(lines)},
        "after": {"mp4": str(after_copy), "probe": ai, "qa_status": qa_a.get("status"), "creative_score": qa_a.get("creative", {}).get("score"),
                  "shots": sum(len(s.get("shots", [])) for s in p_after["scenes"])},
        "sheet": str(sheet_path),
    }


def main() -> None:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    ffmpeg = render_short.find_binary("ffmpeg")
    ffprobe = render_short.find_binary("ffprobe")
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    result: dict[str, Any] = {}
    if mode in ("all", "assets"):
        print("[GATE A] Generating 30-location, 32-expression+8-view, 60-action sheets...", flush=True)
        result["gate_a"] = make_gate_a_sheets()
    if mode in ("all", "office"):
        print("[GATE B] Rendering Office V2 (1080x1920) + 5 frames...", flush=True)
        result["gate_b"] = render_office_v2(ffmpeg, ffprobe)
    if mode in ("all", "freeship"):
        print("[GATE C] Rendering Bẫy Freeship Before vs After (1080x1920)...", flush=True)
        result["gate_c"] = render_freeship_before_after(ffmpeg, ffprobe)
    atomic_json(OUT_ROOT / f"verify_{mode}.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
