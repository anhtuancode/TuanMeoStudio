"""Rebuild v2 episode 'Trả góp 0%' (8 tight scenes, ~28-30s) verifying all 8 root-cause fixes."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = ROOT / "engine"
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from locations_2d import render_location_bg
from render_short import check_subtitle_narration_parity, render_project
from vision_qa import build_contact_sheet, check_bg_host_contrast, validate_anti_repeat_backgrounds

PROJ_DIR = ROOT / "projects" / "tra_gop_0pct_v2"
SCENES_DIR = PROJ_DIR / "scenes"


def build_v2_project() -> dict:
    scenes = [
        {
            "id": "scene_01",
            "beat": "hook",
            "phase": "hook",
            "shot_type": "medium_scene",
            "location_id": "supermarket",
            "view": "wide",
            "lighting": "cool_studio",
            "narration": "Trả góp không phần trăm, vậy sao túi tiền bạn vẫn hụt ba triệu?",
            "subtitle_text": "Trả góp 0%, vậy sao túi tiền bạn vẫn hụt 3 triệu?",
            "highlight_words": ["0%", "3 triệu"],
            "overlay_labels": ["TRẢ GÓP 0%"],
            "card_template": "badge_callout",
            "motion": "punch_in",
            "entry_sfx": "shock_hit",
            "stickman_overlay": [
                {"character_id": "host_cam", "position": "center", "facing": "front", "expression": "shocked", "pose": "panicking"}
            ],
            "pause_after_ms": 180,
            "bgm_mode": "normal",
        },
        {
            "id": "scene_02",
            "beat": "setup",
            "phase": "setup",
            "shot_type": "medium_scene",
            "location_id": "convenience_store",
            "view": "counter_or_desk",
            "lighting": "cool_studio",
            "narration": "Điện thoại hai mươi triệu mời chào trả góp không lãi, bạn gật đầu quẹt thẻ chốt ngay.",
            "subtitle_text": "Điện thoại 20 triệu mời chào trả góp không lãi, bạn gật đầu quẹt thẻ chốt ngay.",
            "highlight_words": ["20 triệu", "chốt ngay"],
            "overlay_labels": ["CHỐT TRẢ GÓP", "MÁY 20TR"],
            "card_template": "badge_callout",
            "motion": "slow_zoom_in",
            "stickman_overlay": [
                {"character_id": "host_cam", "position": "left", "facing": "right", "expression": "hopeful", "pose": "standing"},
                {"character_id": "boss_suit", "position": "right", "facing": "left", "expression": "smug", "pose": "pointing_side"},
            ],
            "pause_after_ms": 150,
            "bgm_mode": "normal",
        },
        {
            "id": "scene_03",
            "beat": "rising_tension",
            "phase": "rising_tension",
            "shot_type": "medium_scene",
            "location_id": "bank",
            "view": "wide",
            "lighting": "cool_studio",
            "narration": "Nhưng nhãn không phần trăm khiến bạn quên kiểm tra phí ẩn trong hóa đơn.",
            "subtitle_text": "Nhưng nhãn 0% khiến bạn quên kiểm tra phí ẩn trong hóa đơn.",
            "highlight_words": ["0%", "phí ẩn"],
            "overlay_labels": ["PHÍ ẨN?", "SOI HÓA ĐƠN"],
            "card_template": "badge_callout",
            "motion": "zoom_in",
            "stickman_overlay": [
                {"character_id": "host_cam", "position": "center", "facing": "right", "expression": "suspicious", "pose": "leaning", "prop": "invoice"}
            ],
            "pause_after_ms": 150,
            "bgm_mode": "build_tension",
        },
        {
            "id": "scene_04",
            "beat": "twist",
            "phase": "twist",
            "shot_type": "close_reaction",
            "location_id": "mind_void",
            "view": "wide",
            "lighting": "night",
            "narration": "Hóa đơn cộng thêm một triệu phí chuyển đổi, tổng lên hai mươi mốt triệu!",
            "subtitle_text": "Hóa đơn cộng thêm 1 triệu phí chuyển đổi, tổng lên 21 triệu!",
            "highlight_words": ["1 triệu", "21 triệu"],
            "overlay_labels": ["GIÁ 20TR", "PHÍ 1TR", "TỔNG 21TR"],
            "card_template": "breakdown_3",
            "motion": "shake",
            "sfx": "comic_cut",
            "bgm_mode": "comedy_silence",
            "stickman_overlay": [
                {"character_id": "host_cam", "position": "center", "facing": "front", "expression": "angry_purple", "pose": "panicking"}
            ],
            "pause_after_ms": 200,
        },
        {
            "id": "scene_05",
            "beat": "payoff",
            "phase": "payoff",
            "shot_type": "medium_scene",
            "location_id": "shopping_mall",
            "view": "wide",
            "lighting": "cool_studio",
            "narration": "Trong khi nếu trả thẳng, cửa hàng giảm hai triệu chỉ còn mười tám triệu.",
            "subtitle_text": "Trong khi nếu trả thẳng, cửa hàng giảm 2 triệu chỉ còn 18 triệu.",
            "highlight_words": ["giảm 2 triệu", "18 triệu"],
            "overlay_labels": ["20TR", "CÒN 18TR"],
            "card_template": "strike_reveal",
            "motion": "pan_right",
            "sfx": "calc_beep",
            "reaction_icon": "sparkle",
            "stickman_overlay": [
                {"character_id": "host_cam", "position": "center", "facing": "front", "expression": "explaining", "pose": "pointing_up"}
            ],
            "pause_after_ms": 150,
            "bgm_mode": "normal",
        },
        {
            "id": "scene_06",
            "beat": "payoff",
            "phase": "payoff",
            "shot_type": "medium_scene",
            "location_id": "atm_booth",
            "view": "wide",
            "lighting": "cool_studio",
            "narration": "So sánh trực tiếp: trả thẳng mười tám triệu rẻ hơn trả góp hai mươi mốt triệu đúng ba triệu.",
            "subtitle_text": "So sánh trực tiếp: trả thẳng 18 triệu rẻ hơn trả góp 21 triệu đúng 3 triệu.",
            "highlight_words": ["18 triệu", "21 triệu", "3 triệu"],
            "overlay_labels": ["TRẢ THẲNG 18TR", "TRẢ GÓP 21TR", "CHÊNH 3TR"],
            "card_template": "compare_2",
            "motion": "slow_zoom_in",
            "sfx": "chime_success",
            "stickman_overlay": [
                {"character_id": "host_cam", "position": "center", "facing": "front", "expression": "confident", "pose": "pointing_up"}
            ],
            "pause_after_ms": 150,
            "bgm_mode": "normal",
        },
        {
            "id": "scene_07",
            "beat": "tip",
            "phase": "tip",
            "shot_type": "medium_scene",
            "location_id": "trading_desk",
            "view": "wide",
            "lighting": "cool_studio",
            "narration": "Mẹo né bẫy: luôn cộng tổng tiền cuối rồi so với giá trả thẳng trước khi ký.",
            "subtitle_text": "Mẹo né bẫy: luôn cộng tổng tiền cuối rồi so với giá trả thẳng trước khi ký.",
            "highlight_words": ["cộng tổng", "giá trả thẳng"],
            "overlay_labels": ["MẸO NÉ BẪY", "SO TỔNG CUỐI ✓"],
            "card_template": "badge_callout",
            "motion": "slow_zoom_in",
            "sfx": "chime_success",
            "stickman_overlay": [
                {"character_id": "host_cam", "position": "center", "facing": "front", "expression": "confident", "pose": "pointing_up"}
            ],
            "pause_after_ms": 150,
            "bgm_mode": "normal",
        },
        {
            "id": "scene_08",
            "beat": "loop_ending",
            "phase": "loop_ending",
            "shot_type": "close_reaction",
            "location_id": "inner_stage",
            "view": "wide",
            "lighting": "night",
            "narration": "Tránh mất tiền oan từ những ưu đãi đó, bởi vì câu hỏi lớn nhất vẫn là...",
            "subtitle_text": "Tránh mất tiền oan từ những ưu đãi đó, bởi vì câu hỏi lớn nhất vẫn là...",
            "highlight_words": ["mất tiền oan", "câu hỏi lớn nhất"],
            "overlay_labels": ["BẠN CHỌN GÌ?"],
            "card_template": "badge_callout",
            "motion": "slow_zoom_in",
            "stickman_overlay": [
                {"character_id": "host_cam", "position": "center", "facing": "front", "expression": "wink", "pose": "shrug"}
            ],
            "pause_after_ms": 380,
            "bgm_mode": "normal",
            "loop_ending": True,
        },
    ]

    SCENES_DIR.mkdir(parents=True, exist_ok=True)
    bg_paths: list[Path] = []
    for sc in scenes:
        # Strict subtitle parity check before rendering
        parity = check_subtitle_narration_parity(sc["narration"], sc["subtitle_text"])
        assert parity["passed"], f"{sc['id']} subtitle mismatch: {parity}"
        bg_out = SCENES_DIR / f"{sc['id']}_bg.png"
        bg_img = render_location_bg(sc["location_id"], sc["view"], sc["lighting"], 1080, 1920)
        contrast = check_bg_host_contrast(bg_img)
        assert contrast["passed"], f"{sc['id']} bg contrast failed: {contrast}"
        bg_img.save(bg_out, format="PNG")
        comp_out = SCENES_DIR / f"{sc['id']}.png"
        bg_img.save(comp_out, format="PNG")
        from PIL import Image as _PILImage
        fg_out = SCENES_DIR / f"{sc['id']}_fg.png"
        _PILImage.new("RGBA", (1080, 1920), (0, 0, 0, 0)).save(fg_out, format="PNG")
        sc["visual"] = {"mode": "image", "image_path": f"scenes/{comp_out.name}"}
        bg_paths.append(bg_out)

    anti_rep = validate_anti_repeat_backgrounds(scenes, bg_paths)
    assert anti_rep["passed"], f"Anti-repeat failed: {anti_rep}"
    print(f"[PRECHECK] 8 cool bgs PASS, anti_repeat={anti_rep}", flush=True)

    project = {
        "title": "Trả góp 0% — Bẫy phí ẩn (v2)",
        "style_ref": "stickman_2d_on_3d",
        "director_skill": "fast_mythbuster",
        "edit_style": "debunk_shock",
        "meta": {
            "width": 1080,
            "height": 1920,
            "fps": 30,
            "voice": "vieneu:Hải Đăng",
            "voiceRate": "+16%",
            "bgmVolumeDb": -22.0,
        },
        "stickman_cast": [
            {"id": "host_cam", "character_archetype": "host_cam", "outfit_type": "hoodie", "outfit_color": "#F97316", "headgear": "glasses"},
            {"id": "boss_suit", "character_archetype": "boss_suit", "outfit_type": "suit", "outfit_color": "#1E293B", "headgear": "none"},
        ],
        "scenes": scenes,
    }
    proj_json = PROJ_DIR / "project.json"
    proj_json.write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    return project


def main() -> None:
    proj = build_v2_project()
    media = [[SCENES_DIR / f"{sc['id']}.png"] for sc in proj["scenes"]]
    # Clear stale video clip caches only (keep cached VieNeu-TTS voice files)
    for old_clip in (PROJ_DIR / ".build_tmp").glob("clip_*.mp4"):
        old_clip.unlink(missing_ok=True)
    for old_meta in (PROJ_DIR / ".build_tmp").glob("clip_*.json"):
        old_meta.unlink(missing_ok=True)
    out_mp4 = render_project(PROJ_DIR / "project.json", validated_media=media, force=False)
    import shutil
    v3_mp4 = PROJ_DIR / "video_tragop_v3.mp4"
    shutil.copy2(out_mp4, v3_mp4)
    from render_short import find_binary
    import subprocess
    ff = find_binary("ffmpeg")
    sheet = PROJ_DIR / "contact_sheet_v3.jpg"
    subprocess.check_call([ff, "-y", "-v", "error", "-i", str(v3_mp4), "-vf", "fps=8/28.2,scale=360:640,tile=4x2", "-frames:v", "1", "-q:v", "3", str(sheet)])
    print(f"[DONE] v3 MP4: {v3_mp4}", flush=True)
    print(f"[DONE] Contact sheet: {sheet}", flush=True)


if __name__ == "__main__":
    main()
