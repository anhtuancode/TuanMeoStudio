"""Generate FFmpeg audio filter graph dump, 2x5 contact sheet, and sample MP4 for QA verification ($0)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

import render_short
from card_animator_2d import render_card_template
from stickman_compositor import compose_layered_frame, crop_close_reaction_sprite, render_stickman_rgba
from vision_qa import build_contact_sheet, render_procedural_cool_fallback_bg

OUT_DIR = Path(r"C:\Users\TUAN\.gemini\antigravity\brain\1ff1a63a-0322-4257-9921-38be2dcbbe90\scratch\renders")
QA_DIR = ROOT / "docs" / "qa_2d"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    proj = OUT_DIR / "growth_qa_proj"
    scenes_dir = proj / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)

    # 1. Dump exact FFmpeg audio filter graph
    graph = render_short.build_audio_filter_graph_summary([(12.026, 12.406)], is_loop_ending=True, total_dur=16.0, bgm_volume_db=-23.5)
    print("=== FFMPEG AUDIO FILTER GRAPH ===")
    for part in graph.split(";"):
        print(" ", part)
    print("=================================")

    # 2. Build 10 crisp 1080x1920 QA frames showing new anatomy, Z-order, waist crop, 6 card templates & procedural fallback
    bg_a = render_procedural_cool_fallback_bg(scenes_dir / "bg_a.png", 1080, 1920, seed_idx=0)
    bg_b = render_procedural_cool_fallback_bg(scenes_dir / "bg_b.png", 1080, 1920, seed_idx=1)
    bg_c = render_procedural_cool_fallback_bg(scenes_dir / "bg_c.png", 1080, 1920, seed_idx=2)
    bgs = [Image.open(p).convert("RGBA") for p in (bg_a, bg_b, bg_c)]

    sp_std = render_stickman_rgba({"character_archetype": "host_cam", "pose": "standing", "expression": "neutral", "facing": "front"}, target_height=760, supersample=2)
    sp_shrug = render_stickman_rgba({"character_archetype": "host_cam", "pose": "shrug", "expression": "hopeful", "facing": "front"}, target_height=760, supersample=2)
    sp_side = render_stickman_rgba({"character_archetype": "host_cam", "pose": "pointing_side", "expression": "focused", "view_id": "side_right"}, target_height=760, supersample=2)
    sp_close = crop_close_reaction_sprite(
        render_stickman_rgba({"character_archetype": "host_cam", "pose": "panicking", "expression": "angry_purple", "facing": "front"}, target_height=1480, supersample=2),
        waist_ratio=0.68,
    )

    frames = [
        ("scene_01", True, False, compose_layered_frame(bgs[0], ambient_tint=(0, 0, 0, 60), vignette_alpha=90, mascot_layers=[(sp_std, (1080 - sp_std.width) // 2, 1550 - sp_std.height)])),
        ("scene_02", True, False, render_card_template("price_compare_3", {"header": "SO SÁNH 3 CỠ"}, bgs[1], 24, 30, 30).convert("RGBA")),
        ("scene_03", True, False, compose_layered_frame(bgs[2], ambient_tint=(0, 0, 0, 70), mascot_layers=[(sp_side, 120, 1550 - sp_side.height)])),
        ("scene_04", True, False, render_card_template("badge_callout", {"value": "LỖ 85K!", "label": "BẪY FREESHIP"}, bgs[0], 24, 30, 30).convert("RGBA")),
        ("scene_05", True, False, render_card_template("strike_reveal", {"strike_text": "TIẾT KIỆM 15K", "reveal_text": "MẤT THÊM 85K"}, bgs[1], 24, 30, 30).convert("RGBA")),
        ("scene_06", True, False, render_card_template("number_counter", {"label": "TỔNG THỜI GIAN", "end_value": 60, "suffix": "P"}, bgs[2], 24, 30, 30).convert("RGBA")),
        ("scene_07", True, False, compose_layered_frame(bgs[0], ambient_tint=(0, 0, 0, 50), mascot_layers=[(sp_shrug, (1080 - sp_shrug.width) // 2, 1550 - sp_shrug.height)])),
        ("scene_08", True, False, render_card_template("chat_mockup", {"header": "SẾP", "message": "HỌP 5'"}, bgs[1], 24, 30, 30).convert("RGBA")),
        ("scene_09", False, True, bgs[2]),  # procedural fallback demonstration
        ("scene_10", True, False, compose_layered_frame(bgs[0], blur_bg_radius=6.0, vignette_alpha=120, mascot_layers=[(sp_close, (1080 - sp_close.width) // 2, 1920 - sp_close.height)])),
    ]

    qa_map = {}
    scenes_meta = []
    for sid, passed, is_fb, img in frames:
        img.convert("RGB").save(scenes_dir / f"{sid}.png", "PNG")
        scenes_meta.append({"id": sid})
        qa_map[sid] = {"passed": passed, "fallback": is_fb}

    sheet = build_contact_sheet(proj, scenes_meta, qa_map, out_path=QA_DIR / "growth_contact_sheet.jpg", cols=5, cell_size=(270, 480))
    print(f"CONTACT_SHEET: {sheet}")

    # 3. Quick 10s H.264 1080x1920 sample MP4 cycling all 10 QA scenes (1s each, hard cut, $0)
    ff = render_short.find_binary("ffmpeg")
    list_txt = OUT_DIR / "growth_concat.txt"
    lines = []
    for sid, _, _, _ in frames:
        p = (scenes_dir / f"{sid}.png").resolve().as_posix()
        lines.append(f"file '{p}'\nduration 1.0")
    lines.append(f"file '{(scenes_dir / 'scene_10.png').resolve().as_posix()}'")
    list_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
    out_mp4 = OUT_DIR / "growth_qa_render.mp4"
    subprocess.run(
        [ff, "-y", "-f", "concat", "-safe", "0", "-i", str(list_txt), "-vf", "fps=30,format=yuv420p",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an", str(out_mp4)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"TEST_MP4: {out_mp4}")


if __name__ == "__main__":
    main()
