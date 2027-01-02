"""Build, 2D-bank archive, 100-pt per-scene QA gate, and export all 5 Vietnamese Shorts episodes.

Episodes (6 unique scenes each = 30 custom 2D vector backgrounds archived to data/library + studio.db):
1. pepsi_harrier_700k      — Kẻ gửi séc 700.000 đô đòi Pepsi giao máy bay chiến đấu
2. sieu_thi_gach_nho       — Bí mật viên gạch nhỏ dưới chân ở siêu thị
3. hang_ben_canh_nhanh     — Vì sao hàng bên cạnh LUÔN chạy nhanh hơn hàng bạn đứng?
4. bay_ghe_quan_an_nhanh   — Cái bẫy trong chiếc ghế ở quán ăn nhanh
5. hieu_ung_canh_cua       — Vì sao vừa bước qua cửa phòng là quên sạch mình định lấy gì?

Zero paid API cost ($0): VieNeu-TTS offline + Pillow/NumPy 2D + FFmpeg + local 100-pt scene QA.
"""
from __future__ import annotations

import json
import math
import sqlite3
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "scripts"))

import quality_check
import render_short
from audio_pipeline import resolve_timeline
from creative_bgs_5pack import BG_REGISTRY, DB_PATH, LIBRARY_DIR, build_and_archive_bg
from stickman_animator import compute_rms_mouth_levels
from stickman_compositor import SCALE_BY_SHOT, render_stickman_rgba
from stickman_layout import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    GROUND_LEVEL_RATIO_FULLBODY,
    SUBTITLE_Y_RATIO,
    subtitle_safe_box,
)

W, H = CANVAS_WIDTH, CANVAS_HEIGHT  # 1080, 1920
FPS = 30
GROUND_Y = int(round(H * GROUND_LEVEL_RATIO_FULLBODY))  # 1258px
SUB_BOX = subtitle_safe_box(W, H)  # (97, 1363, 983, 1478)
ORANGE_HOODY = "#F97316"
FONT_BOLD = ROOT / "assets" / "fonts" / "BeVietnamPro-ExtraBold.ttf"
QA_DIR = ROOT / "docs" / "qa_2d"
QA_DIR.mkdir(parents=True, exist_ok=True)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if FONT_BOLD.is_file():
        return ImageFont.truetype(str(FONT_BOLD), max(12, int(size)))
    return ImageFont.load_default()


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def _ease_out_cubic(u: float) -> float:
    t = _clamp01(u)
    return 1.0 - (1.0 - t) ** 3


def _scene_spec(
    sid: str,
    bg_key: str,
    narration: str,
    subtitle_text: str,
    highlight_words: dict[str, str],
    *,
    beat: str,
    phase: str,
    shot_type: str = "medium_scene",
    expression: str = "neutral",
    pose: str = "standing",
    position: str = "left",
    facing: str = "front",
    prop: str = "none",
    bgm_mode: str = "normal",
    sfx: str = "whoosh_fast",
    sfx_cues: list[dict[str, Any]] | None = None,
    comedy_anchor: str | None = None,
    pause_after_ms: int = 160,
    chip_text: str | None = None,
    chip_color: tuple[int, int, int, int] = (250, 204, 21, 255),
) -> dict[str, Any]:
    is_macro = shot_type == "macro_object_only"
    overlay = [] if is_macro else [
        {
            "character_id": "nguoi_que_giai_ma",
            "expression": expression,
            "pose": pose,
            "position": position,
            "facing": facing,
            "prop": prop,
        }
    ]
    sc: dict[str, Any] = {
        "id": sid,
        "beat": beat,
        "phase": phase,
        "bg_key": bg_key,
        "location_id": bg_key,
        "location_key": bg_key,
        "narration": narration,
        "subtitle_text": subtitle_text,
        "highlight_words": highlight_words,
        "shot_type": shot_type,
        "camera_angle": "close_up" if shot_type == "close_reaction" else ("macro" if is_macro else "medium"),
        "layout_type": "standard",
        "subtitle_y_ratio": SUBTITLE_Y_RATIO,
        "subtitle_force_caps": True,
        "transition": "cut",
        "pause_after_ms": pause_after_ms,
        "bgm_mode": bgm_mode,
        "sfx": sfx,
        "sfx_cues": sfx_cues or [{"type": "entry", "sfx": sfx}],
        "character_ids": [] if is_macro else ["nguoi_que_giai_ma"],
        "cast_ids": [] if is_macro else ["nguoi_que_giai_ma"],
        "active_speaker_id": "" if is_macro else "nguoi_que_giai_ma",
        "ground_level_ratio": GROUND_LEVEL_RATIO_FULLBODY,
        "stickman_overlay": overlay,
        "chip_text": chip_text,
        "chip_color": chip_color,
        "visual": {"mode": "camera", "motion": "static", "apply_motion": False},
        "motion": "static",
    }
    if comedy_anchor:
        sc["comedy_silence_anchor_word"] = comedy_anchor
    return sc


EPISODES: list[dict[str, Any]] = [
    {
        "slug": "pepsi_harrier_700k",
        "title": "Kẻ gửi séc 700.000 đô đòi Pepsi giao máy bay chiến đấu",
        "scenes": [
            _scene_spec(
                "scene_01", "pepsi_01_sky_jet",
                "Một sinh viên từng gửi tấm séc bảy trăm nghìn đô cho hãng nước ngọt, chỉ để đòi giao tận nhà một chiếc máy bay tiêm kích!",
                "GỬI SÉC 700.000 ĐÔ ĐÒI HÃNG NƯỚC NGỌT GIAO MÁY BAY TIÊM KÍCH!",
                {"700.000 ĐÔ": "#FFD020", "MÁY BAY TIÊM KÍCH!": "#00F0FF"},
                beat="hook", phase="hook_horror", shot_type="medium_scene",
                expression="shocked", pose="panicking", position="left", facing="right",
                sfx="whoosh_fast", sfx_cues=[{"type": "entry", "sfx": "whoosh_fast"}, {"type": "beat", "sfx": "coin_money", "anchor_word": "bảy trăm"}],
                pause_after_ms=220, chip_text="1996 • CÓ THẬT",
            ),
            _scene_spec(
                "scene_02", "pepsi_02_tv_ad_room",
                "Vào năm 1996, quảng cáo tivi đùa rằng tích đủ bảy triệu điểm sẽ đổi được máy bay chiến đấu.",
                "QUẢNG CÁO TV 1996 ĐÙA: 7.000.000 ĐIỂM ĐỔI MÁY BAY CHIẾN ĐẤU.",
                {"1996": "#00F0FF", "7.000.000 ĐIỂM": "#FFD020"},
                beat="setup", phase="tension", shot_type="medium_scene",
                expression="suspicious", pose="pointing_side", position="left", facing="right",
                bgm_mode="build_tension", sfx="ding_idea",
                chip_text="7.000.000 ĐIỂM",
            ),
            _scene_spec(
                "scene_03", "pepsi_03_fine_print_macro",
                "Cậu sinh viên đọc kỹ điều khoản nhỏ và phát hiện: ai cũng được mua thẳng điểm với giá mười xu một điểm!",
                "ĐIỀU KHOẢN NHỎ: AI CŨNG ĐƯỢC MUA THẲNG 10 XU MỘT ĐIỂM!",
                {"10 XU": "#FFD020", "MUA THẲNG": "#00F0FF"},
                beat="rising_tension", phase="tension", shot_type="macro_object_only",
                bgm_mode="build_tension", sfx="pop",
                chip_text="LỖ HỔNG: 10¢ / ĐIỂM",
            ),
            _scene_spec(
                "scene_04", "pepsi_04_checkbook_desk",
                "Nhẩm ra chỉ tốn bảy trăm nghìn đô, rẻ hơn cả chục lần giá thật, cậu gom tiền viết séc đòi giao hàng ngay!",
                "CHỈ TỐN 700.000 ĐÔ, RẺ HƠN CHỤC LẦN, CẬU VIẾT SÉC ĐÒI GIAO HÀNG!",
                {"700.000 ĐÔ": "#00F0FF", "ĐÒI GIAO HÀNG!": "#FFD020"},
                beat="rising_tension", phase="tension", shot_type="medium_scene",
                expression="smug", pose="pointing_up", position="right", facing="left", prop="magnifier",
                bgm_mode="build_tension", sfx="coin_money",
                chip_text="RẺ HƠN 45 LẦN",
            ),
            _scene_spec(
                "scene_05", "pepsi_05_courtroom",
                "Hoảng quá, hãng nước ngọt phải kéo nhau ra tòa chỉ để chứng minh câu quảng cáo kia chẳng hề nghiêm túc.",
                "HÃNG PHẢI RA TÒA CHỨNG MINH QUẢNG CÁO CHẲNG HỀ NGHIÊM TÚC.",
                {"RA TÒA": "#FF4D4D", "CHẲNG HỀ": "#FFD020"},
                beat="twist", phase="twist", shot_type="close_reaction",
                expression="angry_purple", pose="panicking", position="center", facing="front",
                bgm_mode="comedy_silence", comedy_anchor="chẳng hề",
                sfx="heavy_stomp", sfx_cues=[{"type": "entry", "sfx": "heavy_stomp"}, {"type": "beat", "sfx": "comic_cut", "anchor_word": "chẳng hề"}],
                pause_after_ms=320, chip_text="TÒA: CHỈ LÀ ĐÙA!", chip_color=(239, 68, 68, 255),
            ),
            _scene_spec(
                "scene_06", "pepsi_06_disclaimer_sky",
                "Sau vụ đó, hãng nâng giá điểm lên bảy trăm triệu kèm dòng chữ miễn trừ, bạn có dám gửi séc không?",
                "HÃNG NÂNG LÊN 700.000.000 ĐIỂM. BẠN DÁM GỬI SÉC KHÔNG?",
                {"700.000.000 ĐIỂM": "#00F0FF", "DÁM GỬI SÉC": "#FFD020"},
                beat="loop_ending", phase="twist", shot_type="medium_scene",
                expression="wink", pose="pointing_side", position="left", facing="front",
                sfx="whoosh_fast", pause_after_ms=220, chip_text="700 TRIỆU ĐIỂM",
            ),
        ],
    },
    {
        "slug": "sieu_thi_gach_nho",
        "title": "Bí mật viên gạch nhỏ dưới chân ở siêu thị",
        "scenes": [
            _scene_spec(
                "scene_01", "tile_01_windowless_store",
                "Đố bạn nhớ được: siêu thị bạn hay đi có cái đồng hồ hay cửa sổ nào không? Chắc chắn là không hề có!",
                "SIÊU THỊ BẠN HAY ĐI CÓ ĐỒNG HỒ HAY CỬA SỔ KHÔNG? KHÔNG HỀ CÓ!",
                {"ĐỒNG HỒ": "#00F0FF", "KHÔNG HỀ CÓ!": "#FFD020"},
                beat="hook", phase="hook_horror", shot_type="medium_scene",
                expression="suspicious", pose="pointing_up", position="left", facing="right", prop="magnifier",
                sfx="whoosh_fast", pause_after_ms=220, chip_text="KHÔNG CỬA SỔ • 0 ĐỒNG HỒ",
            ),
            _scene_spec(
                "scene_02", "tile_02_big_tiles_lane",
                "Không thấy trời tối nên bạn quên giờ về. Đã thế, lối đi thường luôn lát gạch thật to để xe đẩy lăn êm ru.",
                "LỐI ĐI THƯỜNG LÁT GẠCH TO ĐỂ XE ĐẨY LĂN ÊM RU.",
                {"GẠCH TO": "#00F0FF", "ÊM RU": "#FFD020"},
                beat="setup", phase="tension", shot_type="medium_scene",
                expression="neutral", pose="pointing_side", position="left", facing="right",
                bgm_mode="build_tension", sfx="pop",
                chip_text="GẠCH LỚN = ĐI NHANH",
            ),
            _scene_spec(
                "scene_03", "tile_03_small_tiles_macro",
                "Nhưng hễ bước sang khu hàng đắt tiền, bạn để ý đi: người ta lại cố tình lát những viên gạch nhỏ xíu!",
                "SANG KHU ĐẮT TIỀN, NGƯỜI TA LẠI CỐ TÌNH LÁT GẠCH NHỎ XÍU!",
                {"KHU ĐẮT TIỀN": "#FFD020", "GẠCH NHỎ XÍU!": "#00F0FF"},
                beat="rising_tension", phase="tension", shot_type="macro_object_only",
                bgm_mode="build_tension", sfx="ding_idea",
                chip_text="MẸO TÂM LÝ",
            ),
            _scene_spec(
                "scene_04", "tile_04_sound_wave_floor",
                "Gạch nhỏ khiến bánh xe đẩy kêu cọc cọc liên tục, đánh lừa bộ não rằng bạn đang đi quá nhanh!",
                "GẠCH NHỎ KHIẾN BÁNH XE KÊU CỌC CỌC, ĐÁNH LỪA NÃO ĐI QUÁ NHANH!",
                {"CỌC CỌC": "#FFD020", "ĐÁNH LỪA NÃO": "#00F0FF"},
                beat="rising_tension", phase="tension", shot_type="medium_scene",
                expression="sweating", pose="standing", position="left", facing="right",
                bgm_mode="build_tension", sfx="ui_click",
                chip_text="TẦN SỐ ÂM TĂNG 4X",
            ),
            _scene_spec(
                "scene_05", "tile_05_luxury_shelf",
                "Kết quả là tay bạn tự động đẩy chậm lại, chẳng hề hay biết mình đang soi kỹ từng món hàng đắt đỏ.",
                "BẠN TỰ ĐỘNG ĐI CHẬM, CHẲNG HỀ BIẾT ĐANG SOI MÓN ĐẮT ĐỎ.",
                {"CHẲNG HỀ": "#FF4D4D", "MÓN ĐẮT ĐỎ": "#FFD020"},
                beat="twist", phase="twist", shot_type="close_reaction",
                expression="shocked", pose="panicking", position="center", facing="front",
                bgm_mode="comedy_silence", comedy_anchor="chẳng hề",
                sfx="heavy_stomp", sfx_cues=[{"type": "entry", "sfx": "heavy_stomp"}, {"type": "beat", "sfx": "comic_cut", "anchor_word": "chẳng hề"}],
                pause_after_ms=320, chip_text="TỰ ĐỘNG CHẬM LẠI!", chip_color=(239, 68, 68, 255),
            ),
            _scene_spec(
                "scene_06", "tile_06_checkout_exit",
                "Lần tới đi siêu thị, thử cúi xuống nhìn gạch dưới chân xem bạn có đang bước vào khu rút ví không nhé!",
                "LẦN TỚI THỬ NHÌN GẠCH DƯỚI CHÂN XEM CÓ VÀO KHU RÚT VÍ KHÔNG!",
                {"GẠCH DƯỚI CHÂN": "#00F0FF", "KHU RÚT VÍ": "#FFD020"},
                beat="loop_ending", phase="twist", shot_type="medium_scene",
                expression="happy", pose="pointing_up", position="left", facing="front",
                sfx="success_chime", pause_after_ms=240, chip_text="TỈNH THỨC KHI MUA",
            ),
        ],
    },
    {
        "slug": "hang_ben_canh_nhanh",
        "title": "Vì sao hàng bên cạnh LUÔN chạy nhanh hơn hàng bạn đứng?",
        "scenes": [
            _scene_spec(
                "scene_01", "queue_01_three_lanes",
                "Đứng chờ ở quầy nào cũng thấy hàng bên cạnh trôi vèo vèo, còn hàng mình đứng yên. Không phải tại bạn đen đâu!",
                "HÀNG BÊN CẠNH TRÔI VÈO VÈO, HÀNG MÌNH ĐỨNG YÊN. KHÔNG PHẢI TẠI BẠN ĐEN!",
                {"VÈO VÈO": "#00F0FF", "KHÔNG PHẢI TẠI BẠN ĐEN!": "#FFD020"},
                beat="hook", phase="hook_horror", shot_type="medium_scene",
                expression="sweating", pose="panicking", position="center", facing="front",
                sfx="whoosh_fast", pause_after_ms=220, chip_text="3 LÀN THU NGÂN",
            ),
            _scene_spec(
                "scene_02", "queue_02_probability_board",
                "Đó là toán học thuần túy: có ba hàng thì xác suất hàng bạn nhanh nhất chỉ là một phần ba mà thôi.",
                "CÓ 3 HÀNG, XÁC SUẤT HÀNG BẠN NHANH NHẤT CHỈ LÀ 1/3.",
                {"3 HÀNG": "#00F0FF", "1/3": "#FFD020"},
                beat="setup", phase="tension", shot_type="macro_object_only",
                bgm_mode="build_tension", sfx="ding_idea",
                chip_text="TOÁN HỌC: 1/3 vs 2/3",
            ),
            _scene_spec(
                "scene_03", "queue_03_snail_vs_rocket",
                "Tức là sáu mươi bảy phần trăm thời gian, chắc chắn luôn có ít nhất một hàng bên cạnh nhanh hơn bạn.",
                "67% THỜI GIAN, CHẮC CHẮN CÓ HÀNG BÊN CẠNH NHANH HƠN BẠN.",
                {"67%": "#FFD020", "NHANH HƠN": "#00F0FF"},
                beat="rising_tension", phase="tension", shot_type="medium_scene",
                expression="suspicious", pose="pointing_side", position="left", facing="right",
                bgm_mode="build_tension", sfx="pop",
                chip_text="67% THẤY CHẬM HƠN",
            ),
            _scene_spec(
                "scene_04", "queue_04_switching_maze",
                "Càng sốt ruột nhảy sang hàng khác, bạn lại càng dễ đâm thẳng vào đúng lúc hàng mới bắt đầu kẹt lại.",
                "CÀNG NHẢY HÀNG, BẠN CÀNG DỄ ĐÂM ĐÚNG LÚC HÀNG MỚI KẸT LẠI.",
                {"NHẢY HÀNG": "#FFD020", "KẸT LẠI": "#FF4D4D"},
                beat="rising_tension", phase="tension", shot_type="medium_scene",
                expression="angry_purple", pose="leaning", position="right", facing="left",
                bgm_mode="build_tension", sfx="ui_click",
                chip_text="ĐỔI HÀNG = RỦI RO",
            ),
            _scene_spec(
                "scene_05", "queue_05_stopwatch_cafe",
                "Chưa kể, não bạn nhớ cực dai lúc bị kẹt nhưng chẳng hề để ý những lần hàng mình về đích trước!",
                "NÃO NHỚ DAI LÚC KẸT NHƯNG CHẲNG HỀ ĐỂ Ý LÚC VỀ ĐÍCH TRƯỚC!",
                {"CHẲNG HỀ": "#FF4D4D", "VỀ ĐÍCH TRƯỚC!": "#FFD020"},
                beat="twist", phase="twist", shot_type="close_reaction",
                expression="shocked", pose="pointing_up", position="center", facing="front",
                bgm_mode="comedy_silence", comedy_anchor="chẳng hề",
                sfx="heavy_stomp", sfx_cues=[{"type": "entry", "sfx": "heavy_stomp"}, {"type": "beat", "sfx": "comic_cut", "anchor_word": "chẳng hề"}],
                pause_after_ms=320, chip_text="THIÊN LỆCH TRÍ NHỚ!", chip_color=(239, 68, 68, 255),
            ),
            _scene_spec(
                "scene_06", "queue_06_zen_lane",
                "Muốn hết bực thì cứ đứng im một hàng thôi. Bạn thuộc team đứng chờ hay team đổi hàng liên tục?",
                "MUỐN HẾT BỰC CỨ ĐỨNG IM. BẠN TEAM ĐỨNG CHỜ HAY ĐỔI HÀNG?",
                {"ĐỨNG IM": "#00F0FF", "TEAM ĐỔI HÀNG": "#FFD020"},
                beat="loop_ending", phase="twist", shot_type="medium_scene",
                expression="bliss_smile", pose="celebrating", position="center", facing="front",
                sfx="success_chime", pause_after_ms=240, chip_text="ĐỨNG IM = NHANH HƠN",
            ),
        ],
    },
    {
        "slug": "bay_ghe_quan_an_nhanh",
        "title": "Cái bẫy trong chiếc ghế ở quán ăn nhanh",
        "scenes": [
            _scene_spec(
                "scene_01", "chair_01_split_restaurants",
                "Nếu ngồi quán ăn nhanh mà thấy cái ghế cứng ngắc, hơi chúi về trước, chúc mừng: bạn đang bị đuổi khéo đấy!",
                "GHẾ CỨNG NGẮC, CHÚI VỀ TRƯỚC: BẠN ĐANG BỊ ĐUỔI KHÉO ĐẤY!",
                {"CỨNG NGẮC": "#00F0FF", "ĐUỔI KHÉO ĐẤY!": "#FFD020"},
                beat="hook", phase="hook_horror", shot_type="medium_scene",
                expression="shocked", pose="panicking", position="left", facing="right",
                sfx="whoosh_fast", pause_after_ms=220, chip_text="GHẾ CỨNG vs GHẾ ÊM",
            ),
            _scene_spec(
                "scene_02", "chair_02_tilted_geometry",
                "Một số mẫu ghế cố tình nghiêng xuống mười ba độ, khiến đùi bạn phải gồng nhẹ để khỏi bị trượt ra ngoài.",
                "GHẾ CỐ TÌNH NGHIÊNG 13 ĐỘ KHIẾN ĐÙI PHẢI GỒNG ĐỂ KHỎI TRƯỢT.",
                {"13 ĐỘ": "#FFD020", "KHỎI TRƯỢT": "#00F0FF"},
                beat="setup", phase="tension", shot_type="macro_object_only",
                bgm_mode="build_tension", sfx="ding_idea",
                chip_text="GÓC NGHIÊNG 13°",
            ),
            _scene_spec(
                "scene_03", "chair_03_turnover_timer",
                "Quán ăn nhanh bán tốc độ xoay bàn: ăn gọn trong mười hai phút để còn nhường chỗ cho lượt khách tiếp theo.",
                "QUÁN ĂN NHANH XOAY BÀN TRONG 12 PHÚT CHO LƯỢT KHÁCH TIẾP THEO.",
                {"12 PHÚT": "#FFD020", "XOAY BÀN": "#00F0FF"},
                beat="rising_tension", phase="tension", shot_type="medium_scene",
                expression="sweating", pose="pointing_side", position="left", facing="right",
                bgm_mode="build_tension", sfx="ui_click",
                chip_text="MỤC TIÊU: 12 PHÚT",
            ),
            _scene_spec(
                "scene_04", "chair_04_cozy_cafe_interior",
                "Ngược lại, quán cà phê lại đầu tư ghế êm, đèn vàng ấm và nhạc nhẹ để bạn ngồi thật lâu không muốn về.",
                "QUÁN CÀ PHÊ LẠI ĐẦU TƯ GHẾ ÊM, ĐÈN ẤM ĐỂ BẠN NGỒI THẬT LÂU.",
                {"GHẾ ÊM": "#00F0FF", "NGỒI THẬT LÂU": "#FFD020"},
                beat="rising_tension", phase="tension", shot_type="medium_scene",
                expression="bliss_smile", pose="standing", position="right", facing="left", prop="coffee",
                bgm_mode="build_tension", sfx="pop",
                chip_text="THIẾT KẾ GIỮ CHÂN",
            ),
            _scene_spec(
                "scene_05", "chair_05_cup_multiplier",
                "Ngồi càng lâu bạn càng dễ khát, và tự tay gọi thêm ly thứ hai mà chẳng hề nhận ra cái bẫy!",
                "NGỒI LÂU DỄ GỌI THÊM LY THỨ 2 MÀ CHẲNG HỀ NHẬN RA!",
                {"CHẲNG HỀ": "#FF4D4D", "LY THỨ 2": "#FFD020"},
                beat="twist", phase="twist", shot_type="close_reaction",
                expression="smug", pose="pointing_up", position="center", facing="front", prop="coffee",
                bgm_mode="comedy_silence", comedy_anchor="chẳng hề",
                sfx="heavy_stomp", sfx_cues=[{"type": "entry", "sfx": "heavy_stomp"}, {"type": "beat", "sfx": "comic_cut", "anchor_word": "chẳng hề"}],
                pause_after_ms=320, chip_text="DOANH THU X2!", chip_color=(239, 68, 68, 255),
            ),
            _scene_spec(
                "scene_06", "chair_06_smart_choice_hall",
                "Chiếc ghế nào cũng có mục đích kinh doanh cả. Giờ bạn đã hiểu vì sao quán gà rán luôn làm bạn ê mông chưa?",
                "CHIẾC GHẾ NÀO CŨNG CÓ MỤC ĐÍCH. HIỂU VÌ SAO Ê MÔNG CHƯA?",
                {"MỤC ĐÍCH": "#00F0FF", "Ê MÔNG": "#FFD020"},
                beat="loop_ending", phase="twist", shot_type="medium_scene",
                expression="wink", pose="pointing_side", position="center", facing="front",
                sfx="success_chime", pause_after_ms=240, chip_text="ĐỪNG BỊ ĐUỔI KHÉO",
            ),
        ],
    },
    {
        "slug": "hieu_ung_canh_cua",
        "title": "Vì sao vừa bước qua cửa phòng là quên sạch mình định lấy gì?",
        "scenes": [
            _scene_spec(
                "scene_01", "door_01_glowing_doorway",
                "Vừa bước từ phòng khách vào bếp, đầu bạn tự dưng trống rỗng. Không phải tại não cá vàng đâu!",
                "BƯỚC TỪ PHÒNG KHÁCH VÀO BẾP, ĐẦU TỰ DƯNG TRỐNG RỖNG. KHÔNG PHẢI NÃO CÁ VÀNG!",
                {"TRỐNG RỖNG": "#00F0FF", "NÃO CÁ VÀNG": "#FFD020"},
                beat="hook", phase="hook_horror", shot_type="medium_scene",
                expression="shocked", pose="panicking", position="left", facing="right",
                sfx="whoosh_fast", pause_after_ms=220, chip_text="BẠN CÓ BỊ SUỐT?",
            ),
            _scene_spec(
                "scene_02", "door_02_brain_ram_reset",
                "Các nhà khoa học gọi đây là hiệu ứng cánh cửa: trí nhớ ngắn hạn của bạn bị xóa sạch như thanh RAM.",
                "ĐÂY LÀ HIỆU ỨNG CÁNH CỬA: TRÍ NHỚ BỊ XÓA NHƯ THANH RAM.",
                {"HIỆU ỨNG CÁNH CỬA": "#00F0FF", "RAM": "#FFD020"},
                beat="setup", phase="tension", shot_type="macro_object_only",
                bgm_mode="build_tension", sfx="ding_idea",
                chip_text="DOORWAY EFFECT",
            ),
            _scene_spec(
                "scene_03", "door_03_two_rooms_folder",
                "Bộ não coi mỗi khung cửa như nút lưu và mở thư mục mới, tự tay cất dữ liệu của phòng cũ đi.",
                "KHUNG CỬA LÀ NÚT LƯU & MỞ THƯ MỤC MỚI, CẤT DỮ LIỆU PHÒNG CŨ.",
                {"LƯU & MỞ THƯ MỤC": "#00F0FF", "PHÒNG CŨ": "#FFD020"},
                beat="rising_tension", phase="tension", shot_type="medium_scene",
                expression="neutral", pose="pointing_up", position="left", facing="right",
                bgm_mode="build_tension", sfx="ui_click",
                chip_text="PHÒNG A → PHÒNG B",
            ),
            _scene_spec(
                "scene_04", "door_04_empty_kitchen",
                "Thế là bạn đứng ngơ ngác trước cánh tủ lạnh đang mở, đầu óc trắng tinh chẳng nhớ định cầm thứ gì.",
                "ĐỨNG NGƠ NGÁC TRƯỚC TỦ LẠNH, ĐẦU ÓC TRẮNG TINH KHÔNG NHỚ GÌ.",
                {"TỦ LẠNH": "#00F0FF", "TRẮNG TINH": "#FFD020"},
                beat="rising_tension", phase="tension", shot_type="medium_scene",
                expression="sweating", pose="standing", position="right", facing="left",
                bgm_mode="build_tension", sfx="pop",
                chip_text="LOADING... 0%",
            ),
            _scene_spec(
                "scene_05", "door_05_rewind_arrow",
                "Mẹo chữa cực lạ: đừng cố rặn nhớ, hãy bước ngược qua cánh cửa cũ, ký ức chẳng hề mất mà tự hiện về!",
                "ĐỪNG CỐ NHỚ, BƯỚC NGƯỢC QUA CỬA CŨ, KÝ ỨC CHẲNG HỀ MẤT!",
                {"BƯỚC NGƯỢC": "#FFD020", "CHẲNG HỀ": "#FF4D4D"},
                beat="twist", phase="twist", shot_type="close_reaction",
                expression="happy", pose="pointing_side", position="center", facing="front", prop="bulb",
                bgm_mode="comedy_silence", comedy_anchor="chẳng hề",
                sfx="heavy_stomp", sfx_cues=[{"type": "entry", "sfx": "heavy_stomp"}, {"type": "beat", "sfx": "comic_cut", "anchor_word": "chẳng hề"}],
                pause_after_ms=320, chip_text="MẸO: BƯỚC NGƯỢC LẠI!", chip_color=(16, 185, 129, 255),
            ),
            _scene_spec(
                "scene_06", "door_06_memory_restored",
                "Cứ thử quay về đúng chỗ vừa nghĩ ra ý định xem, hiệu quả bất ngờ đấy! Bạn hay quên nhất khi bước vào phòng nào?",
                "THỬ QUAY LẠI CHỖ CŨ XEM! BẠN HAY QUÊN Ở PHÒNG NÀO NHẤT?",
                {"QUAY LẠI": "#00F0FF", "PHÒNG NÀO": "#FFD020"},
                beat="loop_ending", phase="twist", shot_type="medium_scene",
                expression="wink", pose="celebrating", position="center", facing="front",
                sfx="success_chime", pause_after_ms=240, chip_text="KÝ ỨC PHỤC HỒI!",
            ),
        ],
    },
]


def _draw_callout_chip(canvas: Image.Image, text: str, bg_rgba: tuple[int, int, int, int], progress: float) -> None:
    if not text:
        return
    u = _ease_out_cubic(min(1.0, progress * 3.2))
    scale = 0.85 + 0.15 * u
    y_off = int(round((1.0 - u) * -28))
    f = _font(38)
    tmp = ImageDraw.Draw(canvas)
    bb = tmp.textbbox((0, 0), text, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    cw, ch = tw + 60, th + 30
    chip = Image.new("RGBA", (cw + 12, ch + 12), (0, 0, 0, 0))
    cd = ImageDraw.Draw(chip)
    cd.rounded_rectangle((6, 6, cw + 6, ch + 6), radius=(ch // 2), fill=bg_rgba, outline=(15, 23, 42, 255), width=6)
    fg = (15, 23, 42, 255) if (bg_rgba[0] * 0.299 + bg_rgba[1] * 0.587 + bg_rgba[2] * 0.114) > 140 else (248, 250, 252, 255)
    cd.text(((cw + 12) // 2, (ch + 12) // 2), text, fill=fg, font=f, anchor="mm")
    if abs(scale - 1.0) > 0.01:
        chip = chip.resize((max(8, int(chip.width * scale)), max(8, int(chip.height * scale))), Image.Resampling.BILINEAR)
    cx = (W - chip.width) // 2
    cy = 152 + y_off
    canvas.alpha_composite(chip, (cx, cy))


def _load_wav_samples(path: Path) -> tuple[np.ndarray, int]:
    if not path.is_file():
        return np.zeros(1600, dtype=np.float32), 16000
    try:
        with wave.open(str(path), "rb") as wf:
            sr = wf.getframerate()
            raw = wf.readframes(wf.getnframes())
            nch = wf.getnchannels()
        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if nch > 1:
            arr = arr.reshape(-1, nch).mean(axis=1)
        return arr, sr
    except Exception:
        return np.zeros(1600, dtype=np.float32), 16000


def _decode_audio_rms(ff: str, path: Path) -> tuple[float, float, np.ndarray]:
    """Decode any audio file via ffmpeg to 16kHz mono float32 and compute (rms_db, peak, samples)."""
    if not path.is_file():
        return -90.0, 0.0, np.zeros(1600, dtype=np.float32)
    raw = subprocess.check_output(
        [ff, "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
        stderr=subprocess.DEVNULL,
    )
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if arr.size == 0:
        return -90.0, 0.0, np.zeros(1600, dtype=np.float32)
    rms = float(np.sqrt(np.mean(arr * arr)))
    peak = float(np.max(np.abs(arr)))
    rms_db = 20.0 * math.log10(max(rms, 1e-6))
    return rms_db, peak, arr


def _render_scene_mp4(
    ff: str,
    bg_png: Path,
    out_mp4: Path,
    scene: dict[str, Any],
    frames: int,
    mouth_levels: list[int],
) -> dict[str, Any]:
    """Composite & pipe 1080x1920 30fps scene frames directly into H.264 MP4."""
    bg_base = Image.open(bg_png).convert("RGBA")
    is_macro = scene.get("shot_type") == "macro_object_only"
    actors = scene.get("stickman_overlay") or []
    actor = actors[0] if actors and not is_macro else None

    # Pre-render mascot sprite cache: (blink, talk_open) -> RGBA
    sprites: dict[tuple[bool, bool], Image.Image] = {}
    shoe_bottom_y = 0
    if actor is not None:
        shot_key = scene.get("shot_type", "medium_scene")
        target_h = int(round(H * SCALE_BY_SHOT.get(shot_key, 0.31)))
        # Keep head + shoes strictly inside safe band above SUB_BOX (y <= 1320)
        spec = {
            "id": "nguoi_que_giai_ma",
            "outfit_type": "hoodie",
            "outfit_color": ORANGE_HOODY,
            "headgear": "glasses",
            "expression": actor.get("expression", "neutral"),
            "pose": actor.get("pose", "standing"),
            "facing": actor.get("facing", "front"),
            "prop": actor.get("prop", "none"),
        }
        for blink in (False, True):
            for talk_open in (False, True):
                sp = render_stickman_rgba(spec, target_height=target_h, supersample=2, blink=blink, talk_open=talk_open)
                sprites[(blink, talk_open)] = sp
        base_sp = sprites[(False, False)]
        shoe_bottom_y = GROUND_Y

    pos_map = {"left": int(W * 0.27), "center": int(W * 0.50), "right": int(W * 0.73)}
    char_cx = pos_map.get(actor.get("position", "left") if actor else "center", W // 2)

    # Pre-render soft contact shadow oval
    shadow_img = None
    if actor is not None:
        shadow_img = Image.new("RGBA", (320, 64), (0, 0, 0, 0))
        ImageDraw.Draw(shadow_img).ellipse((30, 12, 290, 52), fill=(8, 12, 24, 92))
        shadow_img = shadow_img.filter(ImageFilter.GaussianBlur(radius=10))

    cmd = [
        ff, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None
    try:
        for i in range(frames):
            t = i / float(FPS)
            u = i / float(max(1, frames - 1))
            # Smooth subtle zoompan (1.00 -> 1.045) for crisp living 2D motion
            zoom = 1.0 + 0.045 * u
            cw, ch = int(round(W / zoom)), int(round(H / zoom))
            x0, y0 = (W - cw) // 2, (H - ch) // 2
            frame = bg_base.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.Resampling.BILINEAR)

            if actor is not None:
                # Subtle breathing bob & audio-RMS lip-sync + natural blink
                bob_y = int(round(math.sin(t * 4.2) * 5.0))
                blink = (i % 78) in (74, 75, 76)
                ml = mouth_levels[i] if i < len(mouth_levels) else 0
                talk_open = ml >= 1
                sp = sprites[(blink, talk_open)]
                if shadow_img is not None:
                    frame.alpha_composite(shadow_img, (char_cx - 160, GROUND_Y - 28))
                px = char_cx - sp.width // 2
                # Strictly anchor bottom of sprite at GROUND_Y (1258px), >=105px above SUB_BOX (1363px)!
                py = GROUND_Y - sp.height + bob_y
                frame.alpha_composite(sp, (px, py))

            chip_text = scene.get("chip_text")
            if chip_text:
                _draw_callout_chip(frame, str(chip_text), tuple(scene.get("chip_color") or (250, 204, 21, 255)), u)

            proc.stdin.write(frame.convert("RGB").tobytes())
    finally:
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg encode failed for {out_mp4} (rc={ret})")

    return {
        "shoe_bottom_y": shoe_bottom_y,
        "subtitle_top_y": SUB_BOX[1],
        "has_actor": actor is not None,
    }


def _ffprobe_info(fp: str, path: Path) -> dict[str, Any]:
    out = subprocess.check_output(
        [fp, "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration",
         "-of", "json", str(path)],
        text=True,
    )
    return json.loads(out)


def _scene_motion_and_luma(ff: str, mp4_path: Path) -> tuple[float, float, float]:
    """Sample 5 gray 80x80 frames across the scene clip to verify non-blank & visible motion."""
    raw = subprocess.check_output(
        [ff, "-v", "error", "-i", str(mp4_path), "-an", "-vf", "fps=2,scale=80:80:flags=area,format=gray", "-f", "rawvideo", "-"],
        stderr=subprocess.DEVNULL,
    )
    size = 80 * 80
    frames = [np.frombuffer(raw[i * size:(i + 1) * size], dtype=np.uint8).astype(np.float32)
              for i in range(len(raw) // size)]
    if not frames:
        return 0.0, 0.0, 0.0
    stds = [float(f.std()) for f in frames]
    diffs = [float(np.abs(a - b).mean()) for a, b in zip(frames, frames[1:])]
    return min(stds), float(np.mean(frames[0])), max(diffs, default=0.0)


def _check_bg_archived(sha256_hex: str) -> bool:
    if not (LIBRARY_DIR / f"{sha256_hex}.png").is_file():
        return False
    conn = sqlite3.connect(str(DB_PATH))
    try:
        row = conn.execute("SELECT state FROM library_assets WHERE sha256 = ?", (sha256_hex,)).fetchone()
        return bool(row and row[0] == "approved")
    finally:
        conn.close()


def _score_scene(
    ff: str,
    fp: str,
    scene: dict[str, Any],
    timing: dict[str, Any],
    bg_info: dict[str, str],
    bg_png: Path,
    scene_mp4: Path,
    render_meta: dict[str, Any],
    seen_shas: set[str],
    parity_errs: list[dict[str, Any]],
    rig_errs: list[dict[str, Any]],
    voice_path: Path,
) -> dict[str, Any]:
    """Strict 100-point rubric: 5 pillars x 20 points. Must equal 100 to pass."""
    issues: list[str] = []
    # 1. AUDIO (20)
    a_pts = 20
    rms_db, peak, _ = _decode_audio_rms(ff, voice_path)
    expected_dur = (timing["end_frame"] - timing["start_frame"]) / float(FPS)
    words = len(str(scene.get("narration") or "").split())
    wps = words / max(0.2, expected_dur)
    if not voice_path.is_file() or expected_dur < 0.8:
        a_pts -= 10
        issues.append("audio_missing_or_too_short")
    if rms_db < -38.0 or rms_db > -5.0:
        a_pts -= 5
        issues.append(f"audio_rms_out_of_range:{rms_db:.1f}dB")
    if peak >= 0.999:
        a_pts -= 5
        issues.append(f"audio_clipping:{peak:.3f}")
    if wps > 8.5:
        a_pts -= 5
        issues.append(f"speech_too_fast:{wps:.1f}wps")
    a_pts = max(0, a_pts)

    # 2. BACKGROUND & 2D BANK ARCHIVE (20)
    b_pts = 20
    bg_img = Image.open(bg_png).convert("RGB")
    bg_arr = np.asarray(bg_img, dtype=np.float32)
    if bg_img.size != (W, H):
        b_pts -= 6
        issues.append(f"bg_bad_size:{bg_img.size}")
    if float(bg_arr.std()) < 16.0:
        b_pts -= 6
        issues.append(f"bg_low_detail_std:{float(bg_arr.std()):.1f}")
    sha = bg_info["sha256"]
    if sha in seen_shas:
        b_pts -= 8
        issues.append("bg_duplicate_sha")
    if not _check_bg_archived(sha):
        b_pts -= 6
        issues.append("bg_not_in_2d_library_db")
    seen_shas.add(sha)
    b_pts = max(0, b_pts)

    # 3. VISUAL COMPOSITION & RIG (20)
    v_pts = 20
    min_std, _, max_motion = _scene_motion_and_luma(ff, scene_mp4)
    if min_std < 8.0:
        v_pts -= 8
        issues.append(f"visual_blank_or_flat:{min_std:.1f}")
    if max_motion < 0.05:
        v_pts -= 6
        issues.append(f"visual_static_no_motion:{max_motion:.3f}")
    if render_meta.get("has_actor") and render_meta.get("shoe_bottom_y", 0) >= render_meta.get("subtitle_top_y", SUB_BOX[1]):
        v_pts -= 6
        issues.append("visual_actor_overlaps_subtitle")
    sc_rig = [e for e in rig_errs if e.get("scene_id") == scene["id"]]
    if sc_rig:
        v_pts -= 6
        issues.append(f"rig_error:{sc_rig[0]}")
    v_pts = max(0, v_pts)

    # 4. SUBTITLE & PARITY (20)
    s_pts = 20
    sc_par = [e for e in parity_errs if e.get("scene_id") == scene["id"]]
    if sc_par:
        s_pts -= 10
        issues.append(f"subtitle_parity:{sc_par[0]}")
    if abs(float(scene.get("subtitle_y_ratio", 0.0)) - SUBTITLE_Y_RATIO) > 0.01:
        s_pts -= 5
        issues.append("subtitle_y_unlocked")
    if not str(scene.get("subtitle_text") or "").strip():
        s_pts -= 5
        issues.append("subtitle_empty")
    s_pts = max(0, s_pts)

    # 5. TECHNICAL FFPROBE (20)
    t_pts = 20
    info = _ffprobe_info(fp, scene_mp4)
    vstream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    actual_dur = float(info.get("format", {}).get("duration") or 0.0)
    if not vstream or vstream.get("codec_name") != "h264":
        t_pts -= 10
        issues.append("tech_not_h264")
    if not vstream or (vstream.get("width"), vstream.get("height")) != (W, H):
        t_pts -= 5
        issues.append("tech_bad_dims")
    if abs(actual_dur - expected_dur) > 0.15:
        t_pts -= 5
        issues.append(f"tech_dur_drift:{actual_dur:.2f}vs{expected_dur:.2f}")
    t_pts = max(0, t_pts)

    total = a_pts + b_pts + v_pts + s_pts + t_pts
    return {
        "scene_id": scene["id"],
        "bg_key": scene["bg_key"],
        "bg_sha256": sha[:12],
        "duration_s": round(actual_dur, 3),
        "rms_db": round(rms_db, 1),
        "wps": round(wps, 2),
        "motion": round(max_motion, 3),
        "scores": {"audio": a_pts, "background": b_pts, "visual": v_pts, "subtitle": s_pts, "technical": t_pts},
        "total": total,
        "issues": issues,
    }


def _make_contact_sheet(ff: str, mp4_path: Path, timeline: dict[str, Any], out_jpg: Path) -> None:
    """Capture 1 mid-point frame per scene into a crisp 3x2 contact sheet JPG."""
    tiles: list[Image.Image] = []
    tw, th = 360, 640
    for sc in timeline["scenes"]:
        mid_s = ((sc["start_frame"] + sc["end_frame"]) * 0.5) / float(FPS)
        raw = subprocess.check_output(
            [ff, "-v", "error", "-ss", f"{mid_s:.3f}", "-i", str(mp4_path),
             "-frames:v", "1", "-vf", f"scale={tw}:{th}", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
            stderr=subprocess.DEVNULL,
        )
        tile = Image.frombytes("RGB", (tw, th), raw)
        d = ImageDraw.Draw(tile)
        d.rectangle((0, 0, tw, 30), fill=(15, 23, 42))
        d.text((10, 15), f"{sc['id']} @ {mid_s:.1f}s", fill=(250, 204, 21), font=_font(17), anchor="lm")
        tiles.append(tile)
    sheet = Image.new("RGB", (tw * 3, th * 2), (10, 16, 28))
    for i, tile in enumerate(tiles[:6]):
        sheet.paste(tile, ((i % 3) * tw, (i // 3) * th))
    sheet.save(out_jpg, "JPEG", quality=88)


def build_episode(ep: dict[str, Any], ff: str, fp: str) -> dict[str, Any]:
    slug = ep["slug"]
    proj_dir = ROOT / "projects" / slug
    scenes_dir = proj_dir / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)

    proj = {
        "engine": "media",
        "meta": {
            "title": ep["title"],
            "voice": "vieneu:Thiện Minh",
            "voiceRate": "+12%",
            "width": W,
            "height": H,
            "fps": FPS,
            "style": "stickman_2d_on_3d",
            "lang": "vi",
        },
        "audio": {
            "bgm_intro": "bgm/upbeat_quirky.mp3",
            "bgm_twist": "bgm/emotional_warm.mp3",
            "bgm_volume_db": -25,
        },
        "pipeline": {
            "image": {"provider": "manual"},
            "i2v": {"driver": "web_dropin", "missing_clip_policy": "camera_fallback"},
            "budget": {"max_project_cost": 0},
        },
        "stickman_cast": [
            {
                "id": "nguoi_que_giai_ma",
                "character_archetype": "host_cam",
                "outfit_type": "hoodie",
                "outfit_color": ORANGE_HOODY,
                "headgear": "glasses",
            }
        ],
        "scenes": ep["scenes"],
        "localizations": {
            "vi": {
                "scenes_text": {
                    sc["id"]: {
                        "narration": sc["narration"],
                        "subtitle_text": sc["subtitle_text"],
                        "highlight_words": sc["highlight_words"],
                    }
                    for sc in ep["scenes"]
                }
            }
        },
    }
    p_path = proj_dir / "project.json"
    p_path.write_text(json.dumps(proj, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n========== [{slug}] ==========", flush=True)
    # Pre-check parity & rig
    parity_errs = quality_check.check_audio_subtitle_parity(proj["scenes"])
    rig_errs = quality_check.validate_expression_rig(proj["scenes"])

    # Step 1: Resolve VieNeu-TTS timeline
    work_dir = proj_dir / ".build_tmp" / "vi"
    work_dir.mkdir(parents=True, exist_ok=True)
    timeline, _ = resolve_timeline(proj, work_dir, ff, fp, fps=FPS, save_timeline=False)
    print(f"  [TTS] Total duration: {round(sum((s['end_frame'] - s['start_frame'])/FPS for s in timeline['scenes']), 2)}s", flush=True)

    # Step 2: Build & archive 6 creative 2D backgrounds + render & score each scene
    seen_shas: set[str] = set()
    scene_scores: list[dict[str, Any]] = []
    for idx, (sc, timing) in enumerate(zip(proj["scenes"], timeline["scenes"])):
        sid = sc["id"]
        bg_png = scenes_dir / f"{sid}_bg.png"
        bg_info = build_and_archive_bg(sc["bg_key"], bg_png, source_tag=slug)

        frames = max(12, int(timing["end_frame"] - timing["start_frame"]))
        cand = timing.get("audio_path") or timing.get("voice_file") or timing.get("audio_file")
        voice_wav = Path(cand) if cand else (work_dir / f"voice_{idx:02d}.mp3")
        if not voice_wav.is_file():
            voice_wav = work_dir / f"voice_{idx:02d}.mp3"
        _, _, samples = _decode_audio_rms(ff, voice_wav)
        mouth_levels = compute_rms_mouth_levels(samples, sample_rate=16000, fps=FPS, window_ms=80)

        out_mp4 = scenes_dir / f"{sid}.mp4"
        render_meta = _render_scene_mp4(ff, bg_png, out_mp4, sc, frames, mouth_levels)

        score = _score_scene(
            ff, fp, sc, timing, bg_info, bg_png, out_mp4, render_meta,
            seen_shas, parity_errs, rig_errs, voice_wav,
        )
        scene_scores.append(score)
        status = "PASS" if score["total"] == 100 else f"FAIL ({score['issues']})"
        print(f"  [SCENE QA] {sid} ({sc['bg_key']}): {score['total']}/100 {status} | {score['scores']}", flush=True)

    all_passed = all(s["total"] == 100 for s in scene_scores)
    if not all_passed:
        raise RuntimeError(f"Episode {slug} blocked by scene QA gate: {[s for s in scene_scores if s['total'] < 100]}")

    # Step 3: Stitch & export final MP4 via render_short.py
    print(f"  [EXPORT] Rendering final MP4 -> projects/{slug}/output_vi.mp4", flush=True)
    render_short.render_project(p_path, lang="vi", subtitle="ass")
    final_mp4 = proj_dir / "output_vi.mp4"
    if not final_mp4.is_file():
        raise RuntimeError(f"Missing final MP4: {final_mp4}")

    # Step 4: Final MP4 FFprobe + Audio check + Contact Sheet
    info = _ffprobe_info(fp, final_mp4)
    vstream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    astream = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), {})
    final_dur = float(info.get("format", {}).get("duration") or 0.0)
    final_rms, final_peak, _ = _decode_audio_rms(ff, final_mp4)
    sheet_path = QA_DIR / f"{slug}_contact_sheet.jpg"
    _make_contact_sheet(ff, final_mp4, timeline, sheet_path)

    report = {
        "slug": slug,
        "title": ep["title"],
        "output_mp4": str(final_mp4),
        "contact_sheet": str(sheet_path),
        "duration_s": round(final_dur, 2),
        "size_mb": round(final_mp4.stat().st_size / (1024 * 1024), 2),
        "video": f"{vstream.get('width')}x{vstream.get('height')} {vstream.get('codec_name')} {vstream.get('r_frame_rate')}",
        "audio": f"{astream.get('codec_name')} rms={final_rms:.1f}dB peak={final_peak:.3f}",
        "scene_scores": scene_scores,
        "episode_score": round(sum(s["total"] for s in scene_scores) / len(scene_scores), 1),
    }
    (QA_DIR / f"{slug}_qa_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  [DONE] {slug}: {report['episode_score']}/100 | {report['duration_s']}s | {report['size_mb']}MB | {report['video']} | {report['audio']}", flush=True)
    return report


def main() -> None:
    ff = render_short.find_binary("ffmpeg")
    fp = render_short.find_binary("ffprobe")
    only_slugs = set(sys.argv[1:])
    targets = [ep for ep in EPISODES if not only_slugs or ep["slug"] in only_slugs]
    reports = []
    for ep in targets:
        reports.append(build_episode(ep, ff, fp))
    print("\n================ FINAL SUMMARY ================", flush=True)
    for r in reports:
        print(f"  {r['slug']:24s} | {r['episode_score']:5.1f}/100 | {r['duration_s']:5.2f}s | {r['size_mb']:5.2f}MB | {r['audio']}", flush=True)


if __name__ == "__main__":
    main()
