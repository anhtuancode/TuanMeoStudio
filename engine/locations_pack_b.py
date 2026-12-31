"""Reusable cool 3-layer 2D location pack B (32 episode-specific locations, $0 local)."""
from __future__ import annotations

import math
from typing import Any

from PIL import ImageDraw

LOADING_FAKE_SPEC_ROWS: tuple[tuple[str, str, str, str, str, str, str, str], ...] = (
    ("server_latency_lab", "tech", "server_lab", "#22d3ee", "#12263d", "#0b192c", "Phòng máy chủ", "máy chủ tốc độ cao phản hồi 0.2s"),
    ("app_checkout_glass", "shopping", "checkout_glass", "#38bdf8", "#1c334a", "#102236", "Màn hình thanh toán", "app ngân hàng đặt xe đang quay chờ"),
    ("elevator_panel_xray", "tech", "elevator_xray", "#2dd4bf", "#162d3d", "#0e1f2d", "Mặt cắt thang máy", "nút đóng cửa không nối mạch"),
    ("crosswalk_placebo_box", "transport", "crosswalk_box", "#38bdf8", "#1f3548", "#132638", "Nút xin đường", "hộp bấm qua đường phố đêm"),
    ("security_scan_arch", "tech", "scan_arch", "#22d3ee", "#102238", "#091728", "Cổng quét bảo mật", "cổng ánh sáng kiểm tra giao dịch giả"),
    ("ux_psychology_desk", "psychology", "ux_desk", "#38bdf8", "#1a3046", "#102234", "Bàn thiết kế UX", "sơ đồ tâm lý người dùng chờ đợi"),
    ("mint_ux_studio", "science", "mint_ux", "#0ea5e9", "#92b0ba", "#e2f0f5", "Studio UX sáng", "bảng hướng dẫn xanh băng tối giản"),
    ("loading_bar_loop", "tech", "loading_loop", "#22d3ee", "#0e1f33", "#081426", "Vòng chờ đối xứng", "thanh tiến trình 99% studio tối loop"),
)

AC_MYTH_SPEC_ROWS: tuple[tuple[str, str, str, str, str, str, str, str], ...] = (
    ("ac_bedroom_heat", "home", "ac_room", "#38bdf8", "#21364a", "#142638", "Phòng ngủ máy lạnh", "điều hòa treo tường phòng mùa nóng"),
    ("compressor_cutaway_lab", "science", "compressor_lab", "#2dd4bf", "#142b3c", "#0c1e2e", "Mặt cắt cục nóng", "máy nén điều hòa chạy hết công suất"),
    ("thermostat_wall_macro", "tech", "thermo_macro", "#22d3ee", "#193044", "#102234", "Bảng nhiệt độ", "nút bấm 16 độ vs 25 độ cận cảnh"),
    ("ice_meter_room", "finance", "ice_meter", "#38bdf8", "#162d42", "#0d1f32", "Công tơ điện lạnh", "đồng hồ kWh quay tít vì 16 độ"),
    ("dry_skin_fan_corner", "home", "fan_corner", "#2dd4bf", "#1c3448", "#112436", "Góc phòng khô lạnh", "luồng gió lạnh gắt khô da ban đêm"),
    ("power_grid_night", "tech", "power_grid", "#38bdf8", "#102338", "#091728", "Trạm điện đêm", "cột điện cao thế tải nặng mùa hè"),
    ("cool_home_guide_light", "home", "cool_guide", "#0ea5e9", "#9ab5bf", "#e4f2f7", "Phòng mát sáng", "không gian 25 độ dịu nhẹ sáng băng"),
    ("ac_remote_loop", "home", "ac_loop", "#22d3ee", "#0f2035", "#081426", "Remote khép vòng", "điều khiển máy lạnh ánh viền xanh loop"),
)

MIRROR_OPTICS_SPEC_ROWS: tuple[tuple[str, str, str, str, str, str, str, str], ...] = (
    ("mirror_vanity_cool", "home", "vanity_cool", "#38bdf8", "#1d3448", "#122436", "Gương phòng tắm lạnh", "gương sáng đèn viền xanh phòng hiện đại"),
    ("mirror_axis_lab", "science", "axis_lab", "#22d3ee", "#11263d", "#0a1a2e", "Phòng trục tọa độ", "hệ trục X Y Z 3D trước mặt gương"),
    ("optics_prism_dark", "science", "prism_dark", "#2dd4bf", "#0d1e33", "#081426", "Lăng kính tối", "tia sáng phản xạ chuẩn góc quang học"),
    ("depth_z_corridor", "psychology", "z_corridor", "#38bdf8", "#142a40", "#0b1c30", "Hành lang trục Z", "phối cảnh chiều sâu lật trước sau"),
    ("tilted_mirror_bed", "home", "tilted_mirror", "#22d3ee", "#1b3146", "#102234", "Gương nằm nghiêng", "thí nghiệm nằm ngang soi gương đổi trục"),
    ("brain_rotation_studio", "psychology", "brain_rot", "#2dd4bf", "#162c42", "#0d1e32", "Studio xoay não", "mô hình não tự xoay 180 độ"),
    ("frost_optics_white", "science", "frost_optics", "#0ea5e9", "#9ab2bf", "#e5f0f5", "Phòng quang học sáng", "bảng kính sáng xanh băng sắc nét"),
    ("infinity_mirror_loop", "science", "infinity_loop", "#38bdf8", "#0c1b30", "#071224", "Gương vô cực loop", "khung gương lồng sâu đối xứng khép vòng"),
)

YAWN_CHALLENGE_SPEC_ROWS: tuple[tuple[str, str, str, str, str, str, str, str], ...] = (
    ("fourth_wall_stage", "psychology", "wall_stage", "#38bdf8", "#12253d", "#0a182b", "Sân khấu tương tác", "nhân vật phá bức tường thứ 4 nói thẳng"),
    ("sleepy_moon_room", "home", "moon_room", "#22d3ee", "#162a42", "#0e1d30", "Phòng ngủ ánh trăng", "trăng lưỡi liềm xanh dịu tạo cơn buồn ngủ"),
    ("mirror_neuron_radar", "science", "neuron_radar", "#2dd4bf", "#0f263a", "#081a2b", "Mạng neuron gương", "nút tín hiệu đồng cảm phát sáng xanh"),
    ("cinema_dim_row", "life", "cinema_row", "#38bdf8", "#18283c", "#0f1c2e", "Rạp chiếu tối", "hàng ghế rạp ngáp lây dây chuyền"),
    ("dog_owner_couch", "life", "dog_couch", "#2dd4bf", "#1d3546", "#122534", "Sofa và cún cưng", "chủ ngáp chó cũng ngáp lây bên sofa"),
    ("empathy_wave_lab", "psychology", "empathy_lab", "#38bdf8", "#142c42", "#0c1f32", "Sóng đồng cảm", "vòng sóng kết nối giữa hai tâm trí"),
    ("daylight_awake_studio", "life", "awake_light", "#0ea5e9", "#98b4bd", "#e3f2f6", "Phòng tỉnh táo sáng", "ánh nắng sớm xanh băng sảng khoái"),
    ("yawn_spotlight_loop", "psychology", "yawn_loop", "#38bdf8", "#0c1b30", "#071224", "Đèn sân khấu loop", "mặt kính thử thách đối xứng khép vòng"),
)

PACK_B_IDS: frozenset[str] = frozenset(
    r[0] for r in (*LOADING_FAKE_SPEC_ROWS, *AC_MYTH_SPEC_ROWS, *MIRROR_OPTICS_SPEC_ROWS, *YAWN_CHALLENGE_SPEC_ROWS)
)

_LIGHT_IDS = {"mint_ux_studio", "cool_home_guide_light", "frost_optics_white", "daylight_awake_studio"}
_DARK_IDS = {
    "server_latency_lab", "security_scan_arch", "loading_bar_loop",
    "power_grid_night", "ac_remote_loop", "optics_prism_dark",
    "infinity_mirror_loop", "fourth_wall_stage", "yawn_spotlight_loop",
}


def pack_b_palette(loc_id: str) -> dict[str, tuple[int, int, int]] | None:
    if loc_id in _LIGHT_IDS:
        return {
            "top": (226, 240, 246),
            "bot": (192, 216, 228),
            "floor": (122, 152, 168),
            "accent": (14, 165, 233),
            "window": (246, 252, 255),
        }
    if loc_id in _DARK_IDS:
        return {
            "top": (7, 17, 34),
            "bot": (11, 24, 46),
            "floor": (14, 28, 46),
            "accent": (56, 189, 248),
            "window": (32, 68, 108),
        }
    return None


def _cone(gd: Any, tx: float, ty: float, bw: float, by: float, rgb: tuple[int, int, int], alpha: int = 32) -> None:
    if gd is not None:
        gd.polygon([(tx - 22, ty), (tx + 22, ty), (tx + bw / 2, by), (tx - bw / 2, by)], fill=(*rgb, alpha))


def draw_pack_b_motif(
    draw: ImageDraw.ImageDraw,
    lid: str,
    pal: dict[str, tuple[int, int, int]],
    w: int,
    h: int,
    glow_draw: Any = None,
) -> bool:
    """Draw a crisp recognizable 3-layer silhouette for any PACK_B_IDS location. Return True if handled."""
    if lid not in PACK_B_IDS:
        return False
    ink = (14, 26, 42)
    acc = pal["accent"]
    cyan = (56, 189, 248)
    teal = (45, 212, 191)
    red = (239, 68, 68)
    em = (16, 185, 129)
    ice = (224, 242, 254)

    # --- Video #1: Fake Loading & Placebo Buttons ---
    if lid == "server_latency_lab":
        for i in range(4):
            x0 = int(w * (0.08 + i * 0.22))
            draw.rounded_rectangle((x0, int(h * 0.12), x0 + int(w * 0.17), int(h * 0.58)), radius=12, fill=(18, 36, 58), outline=cyan, width=3)
            for ri in range(6):
                ry = int(h * (0.17 + ri * 0.065))
                draw.rounded_rectangle((x0 + 18, ry, x0 + int(w * 0.17) - 18, ry + 18), radius=4, fill=(10, 22, 38))
                draw.ellipse((x0 + 26, ry + 4, x0 + 36, ry + 14), fill=em if (i + ri) % 3 else cyan)
        _cone(glow_draw, w * 0.50, h * 0.06, w * 0.66, h * 0.64, cyan, 32)
    elif lid == "app_checkout_glass":
        draw.rounded_rectangle((int(w * 0.20), int(h * 0.11), int(w * 0.80), int(h * 0.58)), radius=42, fill=(16, 34, 54), outline=ice, width=5)
        draw.rounded_rectangle((int(w * 0.26), int(h * 0.20), int(w * 0.74), int(h * 0.30)), radius=16, fill=(28, 52, 76), outline=cyan, width=3)
        draw.rounded_rectangle((int(w * 0.26), int(h * 0.37), int(w * 0.74), int(h * 0.42)), radius=14, fill=(40, 62, 86))
        draw.rounded_rectangle((int(w * 0.26), int(h * 0.37), int(w * 0.66), int(h * 0.42)), radius=14, fill=teal)
        _cone(glow_draw, w * 0.50, h * 0.08, w * 0.70, h * 0.64, cyan, 26)
    elif lid == "elevator_panel_xray":
        draw.rounded_rectangle((int(w * 0.08), int(h * 0.11), int(w * 0.48), int(h * 0.58)), radius=10, fill=(28, 48, 68), outline=ink, width=4)
        draw.rounded_rectangle((int(w * 0.52), int(h * 0.11), int(w * 0.92), int(h * 0.58)), radius=10, fill=(24, 44, 64), outline=ink, width=4)
        # Button panel with disconnected dangling wire!
        draw.rounded_rectangle((int(w * 0.38), int(h * 0.20), int(w * 0.62), int(h * 0.52)), radius=16, fill=(14, 28, 44), outline=teal, width=4)
        for bi in range(3):
            by = int(h * (0.27 + bi * 0.09))
            draw.ellipse((int(w * 0.46), by - 22, int(w * 0.54), by + 22), fill=red if bi == 2 else (44, 68, 92), outline=ice, width=3)
        draw.line((int(w * 0.50), int(h * 0.52), int(w * 0.50), int(h * 0.57)), fill=red, width=6)
        draw.line((int(w * 0.50), int(h * 0.57), int(w * 0.58), int(h * 0.60)), fill=red, width=5)
    elif lid == "crosswalk_placebo_box":
        for si in range(5):
            sy = int(h * (0.48 + si * 0.032))
            draw.rectangle((int(w * 0.12), sy, int(w * 0.88), sy + 20), fill=(68, 88, 108))
        draw.rectangle((int(w * 0.72), int(h * 0.12), int(w * 0.76), int(h * 0.64)), fill=(51, 65, 85), outline=ink, width=3)
        draw.rounded_rectangle((int(w * 0.64), int(h * 0.26), int(w * 0.84), int(h * 0.44)), radius=14, fill=(24, 48, 70), outline=cyan, width=4)
        draw.ellipse((int(w * 0.70), int(h * 0.32), int(w * 0.78), int(h * 0.38)), fill=red, outline=ice, width=3)
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.14), int(w * 0.44), int(h * 0.36)), radius=18, fill=(14, 28, 44), outline=ice, width=4)
        draw.ellipse((int(w * 0.24), int(h * 0.17), int(w * 0.36), int(h * 0.25)), fill=red)
        draw.ellipse((int(w * 0.24), int(h * 0.26), int(w * 0.36), int(h * 0.34)), fill=(30, 56, 74))
    elif lid == "security_scan_arch":
        for rx_f in (0.14, 0.28, 0.72, 0.86):
            draw.rounded_rectangle((int(w * rx_f) - 22, int(h * 0.14), int(w * rx_f) + 22, int(h * 0.60)), radius=12, fill=(16, 36, 58), outline=cyan, width=4)
        draw.line((int(w * 0.14), int(h * 0.36), int(w * 0.86), int(h * 0.36)), fill=em, width=6)
        pcx, pcy = int(w * 0.50), int(h * 0.26)
        draw.polygon([(pcx, pcy - 54), (pcx + 48, pcy - 28), (pcx + 38, pcy + 28), (pcx, pcy + 58), (pcx - 38, pcy + 28), (pcx - 48, pcy - 28)], fill=(14, 116, 144), outline=ice, width=4)
        _cone(glow_draw, w * 0.50, h * 0.08, w * 0.74, h * 0.64, cyan, 32)
    elif lid == "ux_psychology_desk":
        for gx in range(0, w, max(64, w // 9)):
            draw.line((gx, int(h * 0.10), gx, int(h * 0.64)), fill=(28, 52, 76), width=2)
        for bi in range(3):
            bx0 = int(w * (0.10 + bi * 0.28))
            draw.rounded_rectangle((bx0, int(h * 0.20), bx0 + int(w * 0.22), int(h * 0.36)), radius=16, fill=(22, 46, 70), outline=cyan if bi != 2 else em, width=4)
            if bi < 2:
                draw.line((bx0 + int(w * 0.22), int(h * 0.28), bx0 + int(w * 0.28), int(h * 0.28)), fill=ice, width=5)
        draw.rounded_rectangle((int(w * 0.08), int(h * 0.50), int(w * 0.92), int(h * 0.56)), radius=10, fill=(38, 60, 82), outline=ink, width=4)
    elif lid == "mint_ux_studio":
        for xi in (0.14, 0.52):
            draw.rounded_rectangle((int(w * xi), int(h * 0.16), int(w * (xi + 0.34)), int(h * 0.44)), radius=16, fill=(246, 252, 255), outline=(14, 116, 144), width=5)
            draw.rounded_rectangle((int(w * (xi + 0.05)), int(h * 0.29), int(w * (xi + 0.29)), int(h * 0.33)), radius=10, fill=(14, 165, 233) if xi < 0.3 else em)
        _cone(glow_draw, w * 0.50, h * 0.05, w * 0.78, h * 0.64, (255, 255, 255), 52)
    elif lid == "loading_bar_loop":
        for side in ((0.06, 0.18), (0.82, 0.94)):
            draw.rounded_rectangle((int(w * side[0]), int(h * 0.16), int(w * side[1]), int(h * 0.60)), radius=14, fill=(18, 36, 58), outline=cyan, width=3)
        draw.rounded_rectangle((int(w * 0.26), int(h * 0.29), int(w * 0.74), int(h * 0.34)), radius=18, fill=(24, 46, 70), outline=ice, width=4)
        draw.rounded_rectangle((int(w * 0.26), int(h * 0.29), int(w * 0.70), int(h * 0.34)), radius=18, fill=cyan)
        _cone(glow_draw, w * 0.50, h * 0.06, w * 0.62, h * 0.64, cyan, 36)

    # --- Video #3: AC 16C Myth ---
    elif lid == "ac_bedroom_heat":
        # Sleek wall-mounted AC unit blasting cool cyan airflow
        draw.rounded_rectangle((int(w * 0.18), int(h * 0.14), int(w * 0.82), int(h * 0.26)), radius=20, fill=ice, outline=ink, width=4)
        draw.line((int(w * 0.24), int(h * 0.23), int(w * 0.76), int(h * 0.23)), fill=cyan, width=8)
        for fi in range(5):
            fx = int(w * (0.26 + fi * 0.12))
            draw.line((fx, int(h * 0.27), fx + (fi - 2) * 18, int(h * 0.44)), fill=cyan, width=5)
        draw.rounded_rectangle((int(w * 0.10), int(h * 0.48), int(w * 0.90), int(h * 0.60)), radius=16, fill=(44, 68, 92), outline=ink, width=4)
        draw.rounded_rectangle((int(w * 0.14), int(h * 0.44), int(w * 0.36), int(h * 0.50)), radius=12, fill=ice, outline=ink, width=3)
    elif lid == "compressor_cutaway_lab":
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.16), int(w * 0.84), int(h * 0.54)), radius=20, fill=(24, 48, 66), outline=teal, width=5)
        fcx, fcy, fr = int(w * 0.42), int(h * 0.35), int(w * 0.17)
        draw.ellipse((fcx - fr, fcy - fr, fcx + fr, fcy + fr), fill=(12, 26, 40), outline=ice, width=5)
        for ang in (0, 120, 240):
            ar = math.radians(ang)
            draw.line((fcx, fcy, int(fcx + math.cos(ar) * fr * 0.84), int(fcy + math.sin(ar) * fr * 0.84)), fill=cyan, width=18)
        draw.rounded_rectangle((int(w * 0.66), int(h * 0.24), int(w * 0.78), int(h * 0.48)), radius=18, fill=(56, 78, 96), outline=red, width=4)
        _cone(glow_draw, w * 0.50, h * 0.06, w * 0.68, h * 0.64, teal, 28)
    elif lid == "thermostat_wall_macro":
        draw.rounded_rectangle((int(w * 0.22), int(h * 0.14), int(w * 0.78), int(h * 0.54)), radius=32, fill=(14, 28, 46), outline=cyan, width=5)
        draw.rounded_rectangle((int(w * 0.28), int(h * 0.20), int(w * 0.72), int(h * 0.34)), radius=16, fill=(8, 18, 34), outline=teal, width=4)
        # Clean twin thermometer bars (cold cyan vs red overwork)
        draw.rounded_rectangle((int(w * 0.36), int(h * 0.40), int(w * 0.44), int(h * 0.48)), radius=10, fill=cyan)
        draw.rounded_rectangle((int(w * 0.56), int(h * 0.40), int(w * 0.64), int(h * 0.48)), radius=10, fill=red)
    elif lid == "ice_meter_room":
        mcx, mcy, mr = int(w * 0.50), int(h * 0.31), int(w * 0.22)
        draw.ellipse((mcx - mr, mcy - mr, mcx + mr, mcy + mr), fill=(12, 26, 44), outline=cyan, width=8)
        for ti in range(9):
            a = math.radians(150 + ti * 30)
            draw.line((int(mcx + math.cos(a) * mr * 0.72), int(mcy + math.sin(a) * mr * 0.72), int(mcx + math.cos(a) * mr * 0.88), int(mcy + math.sin(a) * mr * 0.88)), fill=ice if ti < 6 else red, width=5)
        draw.line((mcx, mcy, mcx + int(mr * 0.62), mcy - int(mr * 0.28)), fill=red, width=10)
        draw.ellipse((mcx - 16, mcy - 16, mcx + 16, mcy + 16), fill=ice)
    elif lid == "dry_skin_fan_corner":
        for wi in range(4):
            wy = int(h * (0.20 + wi * 0.08))
            draw.arc((int(w * 0.14), wy, int(w * 0.86), wy + 70), 190, 350, fill=cyan, width=5)
        # Ice snowflakes silhouette (minimal geometric stars)
        for sx_f, sy_f in ((0.24, 0.22), (0.76, 0.30), (0.50, 0.44)):
            sx, sy = int(w * sx_f), int(h * sy_f)
            for ang in (0, 60, 120):
                ar = math.radians(ang)
                draw.line((sx - int(math.cos(ar) * 26), sy - int(math.sin(ar) * 26), sx + int(math.cos(ar) * 26), sy + int(math.sin(ar) * 26)), fill=ice, width=4)
    elif lid == "power_grid_night":
        for px_f in (0.26, 0.74):
            px = int(w * px_f)
            draw.polygon([(px - 56, int(h * 0.60)), (px + 56, int(h * 0.60)), (px + 14, int(h * 0.14)), (px - 14, int(h * 0.14))], outline=cyan, width=5)
            draw.line((px - 74, int(h * 0.26), px + 74, int(h * 0.26)), fill=ice, width=6)
        draw.arc((int(w * 0.26), int(h * 0.20), int(w * 0.74), int(h * 0.38)), 10, 170, fill=teal, width=4)
        _cone(glow_draw, w * 0.50, h * 0.06, w * 0.72, h * 0.64, cyan, 26)
    elif lid == "cool_home_guide_light":
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.14), int(w * 0.84), int(h * 0.28)), radius=22, fill=(250, 253, 255), outline=(14, 116, 144), width=5)
        draw.line((int(w * 0.26), int(h * 0.24), int(w * 0.74), int(h * 0.24)), fill=em, width=8)
        for bi in range(3):
            by = int(h * (0.36 + bi * 0.065))
            draw.rounded_rectangle((int(w * 0.22), by, int(w * 0.78), by + 32), radius=14, fill=(224, 242, 254), outline=em if bi == 0 else (14, 165, 233), width=3)
        _cone(glow_draw, w * 0.50, h * 0.05, w * 0.80, h * 0.64, (255, 255, 255), 52)
    elif lid == "ac_remote_loop":
        draw.rounded_rectangle((int(w * 0.34), int(h * 0.14), int(w * 0.66), int(h * 0.58)), radius=36, fill=(18, 36, 56), outline=cyan, width=5)
        draw.rounded_rectangle((int(w * 0.39), int(h * 0.20), int(w * 0.61), int(h * 0.32)), radius=14, fill=(8, 22, 38), outline=teal, width=3)
        for ry in (0.38, 0.45, 0.52):
            for rx in (0.43, 0.57):
                draw.ellipse((int(w * rx) - 18, int(h * ry) - 18, int(w * rx) + 18, int(h * ry) + 18), fill=(44, 68, 92), outline=ice, width=2)
        _cone(glow_draw, w * 0.50, h * 0.06, w * 0.58, h * 0.64, cyan, 36)

    # --- Video #4: Mirror Left-Right vs Z-Axis ---
    elif lid == "mirror_vanity_cool":
        draw.rounded_rectangle((int(w * 0.18), int(h * 0.12), int(w * 0.82), int(h * 0.54)), radius=28, fill=(28, 56, 78), outline=ice, width=8)
        draw.line((int(w * 0.24), int(h * 0.46), int(w * 0.62), int(h * 0.16)), fill=(186, 230, 253), width=18)
        draw.line((int(w * 0.34), int(h * 0.48), int(w * 0.72), int(h * 0.18)), fill=(186, 230, 253), width=8)
        _cone(glow_draw, w * 0.50, h * 0.08, w * 0.70, h * 0.64, ice, 30)
    elif lid == "mirror_axis_lab":
        for gx in range(0, w, max(60, w // 10)):
            draw.line((gx, int(h * 0.10), gx, int(h * 0.64)), fill=(22, 46, 72), width=2)
        for gy in range(int(h * 0.10), int(h * 0.64), max(60, h // 16)):
            draw.line((0, gy, w, gy), fill=(22, 46, 72), width=2)
        ocx, ocy = int(w * 0.50), int(h * 0.36)
        draw.line((ocx, ocy + 140, ocx, ocy - 180), fill=em, width=8)  # Y axis
        draw.line((ocx - 200, ocy, ocx + 200, ocy), fill=cyan, width=8)  # X axis
        draw.line((ocx - 140, ocy + 120, ocx + 140, ocy - 120), fill=red, width=8)  # Z axis
        draw.ellipse((ocx - 16, ocy - 16, ocx + 16, ocy + 16), fill=ice)
    elif lid == "optics_prism_dark":
        tri = [(int(w * 0.50), int(h * 0.17)), (int(w * 0.28), int(h * 0.49)), (int(w * 0.72), int(h * 0.49))]
        draw.polygon(tri, fill=(18, 42, 68), outline=ice, width=5)
        draw.line((0, int(h * 0.35), int(w * 0.38), int(h * 0.35)), fill=cyan, width=8)
        draw.line((int(w * 0.62), int(h * 0.35), w, int(h * 0.27)), fill=teal, width=7)
        draw.line((int(w * 0.62), int(h * 0.35), w, int(h * 0.44)), fill=red, width=7)
        _cone(glow_draw, w * 0.50, h * 0.16, w * 0.64, h * 0.62, cyan, 30)
    elif lid == "depth_z_corridor":
        for k in range(5):
            pad_x = int(w * (0.06 + k * 0.085))
            pad_y = int(h * (0.10 + k * 0.055))
            y1_k = max(pad_y + 4, int(h * (0.62 - k * 0.045)))
            draw.rectangle((pad_x, pad_y, w - pad_x, y1_k), outline=cyan if k % 2 == 0 else teal, width=4)
        draw.line((int(w * 0.50), int(h * 0.46), int(w * 0.50), int(h * 0.24)), fill=red, width=8)
    elif lid == "tilted_mirror_bed":
        # Horizontal bed + mirror frame rotated visually
        draw.rounded_rectangle((int(w * 0.10), int(h * 0.46), int(w * 0.90), int(h * 0.58)), radius=18, fill=(38, 62, 86), outline=ink, width=4)
        draw.rounded_rectangle((int(w * 0.22), int(h * 0.14), int(w * 0.78), int(h * 0.40)), radius=20, fill=(24, 52, 74), outline=ice, width=6)
        draw.line((int(w * 0.32), int(h * 0.27), int(w * 0.68), int(h * 0.27)), fill=em, width=8)
    elif lid == "brain_rotation_studio":
        bcx, bcy = int(w * 0.50), int(h * 0.31)
        draw.ellipse((bcx - 140, bcy - 92, bcx + 140, bcy + 92), fill=(26, 52, 78), outline=cyan, width=5)
        draw.arc((bcx - 190, bcy - 130, bcx + 190, bcy + 130), 200, 340, fill=teal, width=8)
        draw.polygon([(bcx + 192, bcy - 16), (bcx + 162, bcy - 54), (bcx + 218, bcy - 44)], fill=teal)
    elif lid == "frost_optics_white":
        for k in range(3):
            x0 = int(w * (0.14 + k * 0.24))
            draw.rounded_rectangle((x0, int(h * 0.16), x0 + int(w * 0.18), int(h * 0.50)), radius=18, fill=(244, 251, 255), outline=(14, 165, 233), width=4)
        draw.line((int(w * 0.08), int(h * 0.33), int(w * 0.92), int(h * 0.33)), fill=cyan, width=6)
        _cone(glow_draw, w * 0.50, h * 0.05, w * 0.78, h * 0.64, (255, 255, 255), 54)
    elif lid == "infinity_mirror_loop":
        for k in range(6):
            pad_x = int(w * (0.08 + k * 0.068))
            pad_y = int(h * (0.11 + k * 0.042))
            y1_k = max(pad_y + 4, int(h * (0.60 - k * 0.040)))
            draw.rounded_rectangle((pad_x, pad_y, w - pad_x, y1_k), radius=max(6, int(w * 0.022)), outline=cyan if k % 2 == 0 else (56, 189, 248), width=5 - min(3, k // 2))
        _cone(glow_draw, w * 0.50, h * 0.08, w * 0.58, h * 0.64, cyan, 34)

    # --- Video #5: Fourth-Wall Yawn Challenge ---
    elif lid == "fourth_wall_stage":
        # Theater curtain pillars + cool stage spotlight
        for sx in ((0.0, 0.14), (0.86, 1.0)):
            draw.rectangle((int(w * sx[0]), int(h * 0.08), int(w * sx[1]), int(h * 0.64)), fill=(16, 36, 58), outline=cyan, width=3)
        _cone(glow_draw, w * 0.50, h * 0.05, w * 0.72, h * 0.64, cyan, 42)
    elif lid == "sleepy_moon_room":
        draw.rounded_rectangle((int(w * 0.18), int(h * 0.12), int(w * 0.82), int(h * 0.44)), radius=20, fill=(10, 22, 42), outline=ice, width=5)
        mx, my, mr = int(w * 0.62), int(h * 0.25), 58
        draw.ellipse((mx - mr, my - mr, mx + mr, my + mr), fill=(186, 230, 253))
        draw.ellipse((mx - mr + 28, my - mr - 8, mx + mr + 28, my + mr - 8), fill=(10, 22, 42))
        for sx_f, sy_f in ((0.28, 0.19), (0.42, 0.26), (0.34, 0.34), (0.72, 0.36)):
            sx, sy = int(w * sx_f), int(h * sy_f)
            draw.ellipse((sx - 6, sy - 6, sx + 6, sy + 6), fill=ice)
    elif lid == "mirror_neuron_radar":
        nodes = [(0.22, 0.24), (0.50, 0.18), (0.78, 0.26), (0.30, 0.44), (0.70, 0.42)]
        for a, b in ((0, 1), (1, 2), (0, 3), (2, 4), (1, 3), (1, 4), (3, 4)):
            draw.line((int(w * nodes[a][0]), int(h * nodes[a][1]), int(w * nodes[b][0]), int(h * nodes[b][1])), fill=teal, width=4)
        for nx_f, ny_f in nodes:
            nx, ny = int(w * nx_f), int(h * ny_f)
            draw.ellipse((nx - 22, ny - 22, nx + 22, ny + 22), fill=cyan, outline=ice, width=4)
    elif lid == "cinema_dim_row":
        for row_i, ry_f in enumerate((0.36, 0.46, 0.56)):
            for col_i in range(5):
                sx = int(w * (0.10 + col_i * 0.175))
                draw.rounded_rectangle((sx, int(h * ry_f), sx + int(w * 0.13), int(h * (ry_f + 0.08))), radius=12, fill=(24 + row_i * 8, 46 + row_i * 10, 68 + row_i * 12), outline=ink, width=3)
        _cone(glow_draw, w * 0.50, h * 0.06, w * 0.78, h * 0.56, cyan, 32)
    elif lid == "dog_owner_couch":
        draw.rounded_rectangle((int(w * 0.10), int(h * 0.42), int(w * 0.90), int(h * 0.58)), radius=22, fill=(32, 58, 82), outline=ink, width=4)
        draw.rounded_rectangle((int(w * 0.14), int(h * 0.34), int(w * 0.86), int(h * 0.45)), radius=18, fill=(44, 74, 100), outline=ink, width=4)
        # Cute sleepy moon lamp silhouette
        draw.ellipse((int(w * 0.72), int(h * 0.16), int(w * 0.86), int(h * 0.24)), fill=(186, 230, 253))
    elif lid == "empathy_wave_lab":
        for side_x in (0.26, 0.74):
            cx = int(w * side_x)
            draw.ellipse((cx - 42, int(h * 0.24), cx + 42, int(h * 0.34)), fill=(22, 46, 70), outline=cyan, width=4)
        for r in (60, 105, 150):
            draw.arc((int(w * 0.50) - r, int(h * 0.29) - r // 2, int(w * 0.50) + r, int(h * 0.29) + r // 2), 200, 340, fill=teal, width=5)
    elif lid == "daylight_awake_studio":
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.14), int(w * 0.84), int(h * 0.46)), radius=22, fill=(246, 252, 255), outline=(14, 165, 233), width=5)
        for si in range(3):
            sx = int(w * (0.28 + si * 0.22))
            draw.line((sx, int(h * 0.14), sx - 40, int(h * 0.46)), fill=(224, 242, 254), width=16)
        _cone(glow_draw, w * 0.50, h * 0.05, w * 0.80, h * 0.64, (255, 255, 255), 54)
    elif lid == "yawn_spotlight_loop":
        for side in ((0.08, 0.20), (0.80, 0.92)):
            draw.rounded_rectangle((int(w * side[0]), int(h * 0.14), int(w * side[1]), int(h * 0.58)), radius=14, fill=(16, 36, 58), outline=cyan, width=3)
        _cone(glow_draw, w * 0.50, h * 0.06, w * 0.58, h * 0.64, cyan, 40)

    return True
