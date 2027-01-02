"""Procedural 2D layered location library: 30 unique locations x 6 views x 3 lighting variants = 540 combos.

Zero external API cost ($0). Full-bleed native 1080x1920 with cool/contrasting
depth-of-field palettes (never solid orange/red walls behind the orange hoodie mascot).
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from stickman_layout import CANVAS_HEIGHT, CANVAS_WIDTH

VIEWS_6: tuple[str, ...] = (
    "exterior",
    "wide",
    "counter_or_desk",
    "over_shoulder",
    "top_down",
    "window_side",
)

LIGHTINGS_3: tuple[str, ...] = ("day", "night", "cool_studio")


@dataclass(frozen=True)
class LocationSpec:
    id: str
    theme: str
    motif: str
    accent_hex: str
    floor_hex: str
    wall_hex: str
    label_vi: str = ""
    tags_vi: str = ""


LOCATIONS_30: tuple[LocationSpec, ...] = (
    # Mua sắm (3)
    LocationSpec("supermarket", "shopping", "shelves", "#14b8a6", "#334155", "#1e3a4c", "Siêu thị", "siêu thị mua sắm kệ hàng giảm giá giỏ"),
    LocationSpec("convenience_store", "shopping", "cooler", "#38bdf8", "#3b4d5f", "#1a3b52", "Cửa hàng tiện lợi", "tiện lợi tủ mát nước ngọt 24h"),
    LocationSpec("shopping_mall", "shopping", "mall", "#22d3ee", "#475569", "#1e2f46", "Trung tâm thương mại", "trung tâm thương mại thang cuốn"),
    # Tài chính (3)
    LocationSpec("bank", "finance", "bank", "#10b981", "#334155", "#16353a", "Ngân hàng", "ngân hàng quầy giao dịch tiền thẻ tín dụng"),
    LocationSpec("atm_booth", "finance", "atm", "#38bdf8", "#1e293b", "#132c44", "Cây ATM", "atm rút tiền quét mã thẻ"),
    LocationSpec("trading_desk", "finance", "trading", "#2dd4bf", "#1f2937", "#0f2437", "Bàn giao dịch", "chứng khoán đầu tư biểu đồ nến"),
    # Công sở (3)
    LocationSpec("office_open", "office", "desk", "#14b8a6", "#425866", "#1d3d4a", "Văn phòng mở", "văn phòng công sở đồng nghiệp bàn làm việc"),
    LocationSpec("meeting_room", "office", "meeting", "#22d3ee", "#3c5261", "#173342", "Phòng họp", "phòng họp sếp thuyết trình lịch"),
    LocationSpec("boss_office", "office", "window_city", "#0ea5e9", "#2f3f52", "#14273c", "Phòng sếp", "phòng sếp cửa kính lương thưởng"),
    # Ăn uống (3)
    LocationSpec("cafe", "food", "cafe", "#2dd4bf", "#4b3f3c", "#1f3a3f", "Quán cà phê", "cà phê cafe quán đồ uống quầy"),
    LocationSpec("restaurant", "food", "restaurant", "#34d399", "#374151", "#1a343b", "Nhà hàng", "nhà hàng ăn uống bàn tiệc hóa đơn"),
    LocationSpec("street_eatery", "food", "eatery", "#22d3ee", "#475569", "#1d3647", "Quán ăn vỉa hè", "quán ăn vỉa hè mái hiên đèn lồng"),
    # Gia đình (3)
    LocationSpec("living_room", "home", "living", "#38bdf8", "#485665", "#1c3347", "Phòng khách", "phòng khách sofa nhà freeship điện thoại"),
    LocationSpec("bedroom", "home", "bed", "#818cf8", "#364155", "#182442", "Phòng ngủ", "phòng ngủ giường khuya thức đêm"),
    LocationSpec("kitchen", "home", "kitchen", "#2dd4bf", "#435361", "#1b3944", "Nhà bếp", "nhà bếp nấu ăn tủ bếp"),
    # Giao thông (4)
    LocationSpec("city_street", "transport", "street", "#38bdf8", "#334155", "#152b42", "Đường phố", "đường phố shipper giao hàng đèn đường"),
    LocationSpec("car_interior", "transport", "car", "#22d3ee", "#1e293b", "#112236", "Trong ô tô", "ô tô lái xe vô lăng kính chắn gió"),
    LocationSpec("bus_interior", "transport", "bus", "#14b8a6", "#2f3e4e", "#173140", "Trên xe buýt", "xe buýt công cộng tay vịn cửa sổ"),
    LocationSpec("airport", "transport", "airport", "#60a5fa", "#3d4c5c", "#142b44", "Sân bay", "sân bay bảng chuyến bay du lịch"),
    # Công nghệ (2)
    LocationSpec("computer_room", "tech", "pc", "#22d3ee", "#1e293b", "#0e2238", "Phòng máy tính", "máy tính code ai laptop công nghệ"),
    LocationSpec("data_center", "tech", "datacenter", "#10b981", "#162030", "#0b192c", "Trung tâm dữ liệu", "server dữ liệu mạng cloud ai"),
    # Giáo dục (2)
    LocationSpec("classroom", "education", "classroom", "#34d399", "#465564", "#1b3b42", "Lớp học", "lớp học bảng xanh học tập bài giảng"),
    LocationSpec("library", "education", "library", "#60a5fa", "#3e4c5a", "#192d42", "Thư viện", "thư viện sách đọc đèn bàn"),
    # Y tế (2)
    LocationSpec("clinic", "medical", "clinic", "#2dd4bf", "#4c5d6b", "#1b4049", "Phòng khám", "phòng khám bác sĩ sức khỏe thuốc"),
    LocationSpec("hospital_hall", "medical", "hospital", "#38bdf8", "#435666", "#163547", "Hành lang bệnh viện", "bệnh viện hành lang cấp cứu"),
    # Tâm lý (2)
    LocationSpec("mind_void", "psychology", "mind", "#38bdf8", "#0d1a2d", "#0b1628", "Không gian tâm lý", "tâm lý não bộ suy nghĩ trừu tượng"),
    LocationSpec("inner_stage", "psychology", "stage", "#22d3ee", "#11243a", "#0e1e33", "Sân khấu nội tâm", "nội tâm rạp hát đèn rọi cảm xúc"),
    # Khoa học (2)
    LocationSpec("science_lab", "science", "lab", "#2dd4bf", "#2e414f", "#12323d", "Phòng thí nghiệm", "thí nghiệm khoa học bình tam giác"),
    LocationSpec("factory_floor", "science", "factory", "#38bdf8", "#2d3748", "#172536", "Nhà máy", "nhà máy sản xuất băng chuyền công nghiệp"),
    # Đời sống (1)
    LocationSpec("city_park", "life", "trees", "#34d399", "#284c47", "#153642", "Công viên", "công viên cây xanh đời sống chạy bộ"),
)

# Episode-specific cool 3-layer storytelling locations (kept separate from LOCATIONS_30 for 30x6x3=540 compat)
EPISODE_LOCATIONS: tuple[LocationSpec, ...] = (
    LocationSpec("xray_studio", "tech", "xray", "#38bdf8", "#102136", "#0b1a30", "Studio X-quang", "mổ xẻ ruột linh kiện mặt cắt thiết bị"),
    LocationSpec("appliance_showroom", "shopping", "showroom", "#38bdf8", "#243b52", "#16324a", "Showroom điện máy", "siêu thị điện máy máy in lọc nước cà phê"),
    LocationSpec("home_desk_new", "home", "desk_new", "#38bdf8", "#2d4354", "#1f3b4f", "Bàn làm việc mới", "mang máy về nhà bàn làm việc phòng khách"),
    LocationSpec("home_device_alert", "home", "device_alert", "#ef4444", "#1a2533", "#142230", "Góc máy báo lỗi", "hết mực lõi lọc bẩn đèn cảnh báo"),
    LocationSpec("consumables_counter", "shopping", "consumables", "#2dd4bf", "#1a3342", "#0f2d3d", "Quầy phụ kiện", "quầy thu ngân hộp mực lõi thay định kỳ"),
    LocationSpec("dramatic_twist_void", "psychology", "twist_void", "#38bdf8", "#0c192b", "#081426", "Sân khấu cú lật", "hóa đơn trả góp lịch tháng spotlight"),
    LocationSpec("mint_smart_calc", "science", "mint_calc", "#14b8a6", "#7eaea9", "#d8f3ec", "Góc nghiên cứu sáng", "mẹo thông minh tính toán xanh bạc hà"),
    LocationSpec("showroom_loop_close", "shopping", "loop_showroom", "#38bdf8", "#1c3147", "#0f2439", "Showroom khép vòng", "loop kết về mở đầu xóa phông sâu"),
)

# Braess's Paradox / Urban Traffic episode-specific 3-layer cool locations
BRAESS_LOCATIONS: tuple[LocationSpec, ...] = (
    LocationSpec("city_junction_night", "transport", "junction", "#38bdf8", "#162436", "#0b1a2e", "Ngã tư đêm", "ngã tư giao lộ kẹt xe thành phố đêm"),
    LocationSpec("dual_road_overview", "transport", "dual_road", "#2dd4bf", "#1c3347", "#12293d", "Hai nhánh đường", "bản đồ hai tuyến đường thoáng song song"),
    LocationSpec("shortcut_bridge_dawn", "transport", "bridge", "#38bdf8", "#203a4f", "#143047", "Cầu nối tắt", "cầu vượt đường tắt mới xây đô thị"),
    LocationSpec("gridlock_overpass_alert", "transport", "gridlock", "#ef4444", "#182130", "#121a28", "Cổ chai kẹt cứng", "tắc nghẽn đèn phanh đỏ cầu vượt cổ chai"),
    LocationSpec("seoul_stream_night", "life", "seoul_stream", "#2dd4bf", "#173340", "#0e2636", "Suối Seoul", "Cheonggyecheon phá cao tốc công viên xanh"),
    LocationSpec("urban_blueprint_lab", "science", "urban_lab", "#38bdf8", "#14263b", "#0d1f33", "Phòng quy hoạch", "bản vẽ quy hoạch mạng lưới giao thông"),
    LocationSpec("mint_transit_studio", "science", "mint_transit", "#14b8a6", "#7daead", "#d8f3ec", "Studio giao thông sáng", "mẹo giao thông thông minh xanh bạc hà"),
    LocationSpec("driver_cabin_loop", "transport", "cabin_loop", "#38bdf8", "#111f31", "#0a1729", "Góc lái xe khép vòng", "trong cabin nhìn ra đường phố bokeh đêm"),
)

# Hostile Architecture / Urban Design episode-specific 3-layer cool locations
HOSTILE_ARCH_LOCATIONS: tuple[LocationSpec, ...] = (
    LocationSpec("hostile_park_bench", "life", "park_bench", "#38bdf8", "#233544", "#122436", "Ghế công viên", "ghế sắt công viên tay vịn chặn nằm"),
    LocationSpec("bench_tilt_xray", "science", "bench_xray", "#38bdf8", "#13263d", "#0b1b30", "Bản vẽ ghế nghiêng", "mặt cắt kỹ thuật ghế dốc về trước"),
    LocationSpec("airport_metal_gate", "transport", "airport_seat", "#22d3ee", "#2c3f50", "#182e42", "Cửa chờ sân bay", "ghế sắt lạnh chia ô sân bay"),
    LocationSpec("fastfood_glare_booth", "food", "fastfood_glare", "#38bdf8", "#264454", "#173c4d", "Quán nhanh đèn gắt", "quán ăn nhanh đèn xanh gắt ghế cứng nhạc nhanh"),
    LocationSpec("bank_bollard_plaza", "finance", "bank_plaza", "#2dd4bf", "#23303d", "#13202e", "Sảnh ngân hàng", "cột thép gờ sắt chống ngồi bậc thềm"),
    LocationSpec("metro_arch_corridor", "transport", "metro_rail", "#22d3ee", "#1a2f40", "#102535", "Hầm tàu điện", "thanh tựa nghiêng chống ngồi lâu ga tàu"),
    LocationSpec("drafting_table_light", "science", "drafting_light", "#0ea5e9", "#8ea3b0", "#e2edf2", "Xưởng bản vẽ sáng", "bàn vẽ kiến trúc sáng xanh băng"),
    LocationSpec("subway_bench_loop", "transport", "subway_loop", "#38bdf8", "#1b2836", "#0e1b29", "Sân ga đối xứng", "ga ngầm ánh đèn dải lạnh ghế sắt cô đơn"),
)

# Skeuomorphic / Engineered Fake Sounds episode-specific 3-layer cool locations
FAKE_SOUND_LOCATIONS: tuple[LocationSpec, ...] = (
    LocationSpec("foley_studio_booth", "tech", "foley_booth", "#38bdf8", "#14273d", "#0b1a2d", "Phòng thu foley", "phòng thu âm bọt tiêu âm micro thu giả lập"),
    LocationSpec("smartphone_camera_macro", "tech", "camera_macro", "#22d3ee", "#1a3348", "#0f2236", "Cận cụm camera", "ống kính điện thoại cảm biến điện tử im lặng"),
    LocationSpec("japan_metro_shutter", "transport", "metro_shutter", "#38bdf8", "#23394d", "#142638", "Tàu điện Nhật Bản", "khoang tàu thép xanh tiếng màn trập bảo mật"),
    LocationSpec("car_door_acoustic_lab", "science", "car_door_lab", "#2dd4bf", "#172d38", "#0e1f2a", "Phòng test cửa xe", "buồng tiêu âm đo tiếng đóng cửa xe hơi nặng"),
    LocationSpec("ev_cabin_speaker", "transport", "ev_speaker", "#38bdf8", "#112238", "#0a1728", "Cabin xe điện", "nội thất xe điện loa phát tiếng động cơ giả"),
    LocationSpec("audio_mixer_desk", "tech", "audio_mixer", "#22d3ee", "#1b2f44", "#102032", "Bàn trộn âm thanh", "console fader đồng hồ mức dB kỹ sư âm thanh"),
    LocationSpec("sound_library_archive", "science", "sound_archive", "#0ea5e9", "#94adb8", "#e0edf2", "Kho lưu trữ âm thanh", "kệ băng cuộn đĩa âm thanh sáng xanh băng"),
    LocationSpec("foley_mic_loop", "tech", "foley_loop", "#38bdf8", "#0f2035", "#091526", "Micro khép vòng", "góc đối xứng micro thu âm ánh viền lạnh loop"),
)

# Deprecated flat warm-cream/corridor backgrounds forbidden from default selection on new episodes
DEPRECATED_CREAM_BG_KEYS: tuple[str, ...] = (
    "pinboard",
    "generic_shelf",
    "window_room",
    "paper_pinboard",
    "paper_shelf",
    "paper_window",
    "kraft_wall",
    "cream_wall",
)

from locations_pack_b import (
    AC_MYTH_SPEC_ROWS,
    LOADING_FAKE_SPEC_ROWS,
    MIRROR_OPTICS_SPEC_ROWS,
    PACK_B_IDS,
    YAWN_CHALLENGE_SPEC_ROWS,
    draw_pack_b_motif,
    pack_b_palette,
)

LOADING_FAKE_LOCATIONS: tuple[LocationSpec, ...] = tuple(LocationSpec(*row) for row in LOADING_FAKE_SPEC_ROWS)
AC_MYTH_LOCATIONS: tuple[LocationSpec, ...] = tuple(LocationSpec(*row) for row in AC_MYTH_SPEC_ROWS)
MIRROR_OPTICS_LOCATIONS: tuple[LocationSpec, ...] = tuple(LocationSpec(*row) for row in MIRROR_OPTICS_SPEC_ROWS)
YAWN_CHALLENGE_LOCATIONS: tuple[LocationSpec, ...] = tuple(LocationSpec(*row) for row in YAWN_CHALLENGE_SPEC_ROWS)

LOCATIONS_BY_ID: dict[str, LocationSpec] = {
    loc.id: loc
    for loc in (
        *LOCATIONS_30, *EPISODE_LOCATIONS, *BRAESS_LOCATIONS,
        *HOSTILE_ARCH_LOCATIONS, *FAKE_SOUND_LOCATIONS,
        *LOADING_FAKE_LOCATIONS, *AC_MYTH_LOCATIONS,
        *MIRROR_OPTICS_LOCATIONS, *YAWN_CHALLENGE_LOCATIONS,
    )
}
assert len(LOCATIONS_30) == 30, f"Expected 30 locations, got {len(LOCATIONS_30)}"

_MEDICAL_LOCATIONS = frozenset({"clinic", "hospital_hall"})
_MEDICAL_KEYWORDS = (
    "bác sĩ", "bac si", "bệnh viện", "benh vien", "thuốc", "thuoc",
    "sức khỏe", "suc khoe", "y tế", "y te", "phòng khám", "phong kham",
    "cấp cứu", "cap cuu", "khám bệnh", "bệnh nhân", "viện phí", "doctor", "hospital", "clinic",
)


def sanitize_location_for_script(location_id: str, script_text: str) -> str:
    """Ban hospital/clinic cross backgrounds from non-medical scripts (remap to clean cool 'library')."""
    lid = str(location_id or "").strip().lower()
    if lid in _MEDICAL_LOCATIONS:
        txt = str(script_text or "").casefold()
        if not any(kw in txt for kw in _MEDICAL_KEYWORDS):
            return "library"
    return lid

TOTAL_COMBINATIONS = len(LOCATIONS_30) * len(VIEWS_6) * len(LIGHTINGS_3)
assert TOTAL_COMBINATIONS == 540


def resolve_episode_location(location_key: str | None, *, fallback: str = "appliance_showroom") -> str:
    """Resolve episode-specific cool 3-layer location; block deprecated flat cream/pinboard defaults."""
    key = str(location_key or "").strip().lower()
    if not key or key in DEPRECATED_CREAM_BG_KEYS or any(d in key for d in ("pinboard", "kraft", "paper_")):
        if key:
            print(f"[BG_GUARD] Blocked deprecated cream background={key!r} -> {fallback!r}", flush=True)
        return fallback
    return key if key in LOCATIONS_BY_ID else fallback


def load_recent_bg_history(history_path: Path | None = None, *, last_n: int = 3) -> set[str]:
    """Return set of background/location IDs used in the last N projects (cross-video anti-repeat)."""
    import json
    path = Path(history_path) if history_path else Path("data/recent_bg_history.json")
    if not path.is_file():
        return set()
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            return set()
        recent = rows[-max(1, int(last_n)):]
        return {str(bg).strip().lower() for row in recent if isinstance(row, dict) for bg in (row.get("bg_ids") or []) if str(bg).strip()}
    except Exception:
        return set()


def record_bg_history(project_id: str, bg_ids: list[str], history_path: Path | None = None, *, keep: int = 10) -> None:
    """Persist a project's background IDs to data/recent_bg_history.json (gitignored)."""
    import json
    path = Path(history_path) if history_path else Path("data/recent_bg_history.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    if path.is_file():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                rows = [r for r in loaded if isinstance(r, dict) and r.get("project_id") != project_id]
        except Exception:
            rows = []
    uniq = list(dict.fromkeys(str(b).strip().lower() for b in bg_ids if str(b).strip()))
    rows.append({"project_id": str(project_id), "bg_ids": uniq})
    path.write_text(json.dumps(rows[-keep:], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def catalog_locations() -> list[dict[str, Any]]:
    return [
        {
            "id": loc.id,
            "theme": loc.theme,
            "label_vi": loc.label_vi or loc.id,
            "tags_vi": loc.tags_vi,
            "accent_hex": loc.accent_hex,
        }
        for loc in LOCATIONS_30
    ]


def catalog_episode_locations() -> list[dict[str, Any]]:
    """Return all 64 episode-specific cool 3-layer backgrounds without altering LOCATIONS_30 compat."""
    base_ids = {loc.id for loc in LOCATIONS_30}
    return [
        {
            "id": loc.id,
            "theme": loc.theme,
            "label_vi": loc.label_vi or loc.id,
            "tags_vi": loc.tags_vi,
            "accent_hex": loc.accent_hex,
        }
        for loc in LOCATIONS_BY_ID.values()
        if loc.id not in base_ids
    ]


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    s = value.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    u = max(0.0, min(1.0, float(t)))
    return (
        int(round(a[0] + (b[0] - a[0]) * u)),
        int(round(a[1] + (b[1] - a[1]) * u)),
        int(round(a[2] + (b[2] - a[2]) * u)),
    )


def _lighting_palette(spec: LocationSpec, lighting: str) -> dict[str, tuple[int, int, int]]:
    wall = _hex_to_rgb(spec.wall_hex)
    floor = _hex_to_rgb(spec.floor_hex)
    accent = _hex_to_rgb(spec.accent_hex)
    pb_pal = pack_b_palette(spec.id)
    if pb_pal is not None:
        return pb_pal
    if spec.id == "sound_library_archive":
        # Bright icy slate-white modern sound archive (crisp contrast behind orange hoodie)
        return {
            "top": (224, 238, 244),
            "bot": (192, 214, 226),
            "floor": (124, 152, 168),
            "accent": (14, 165, 233),
            "window": (244, 250, 253),
        }
    if spec.id == "drafting_table_light":
        # Icy cool slate-white architectural studio (fresh departure from pale mint!)
        return {
            "top": (228, 238, 246),
            "bot": (198, 216, 230),
            "floor": (132, 154, 170),
            "accent": (2, 132, 199),
            "window": (246, 251, 255),
        }
    if spec.id == "fastfood_glare_booth":
        return {
            "top": (18, 58, 78),
            "bot": (24, 72, 94),
            "floor": (34, 58, 72),
            "accent": (56, 189, 248),
            "window": (186, 230, 253),
        }
    if spec.id in {"mint_smart_calc", "mint_transit_studio"}:
        # Pale mint-green & icy white studio (bright crisp contrast behind orange hoodie)
        return {
            "top": (222, 246, 241),
            "bot": (190, 232, 226),
            "floor": (122, 168, 166),
            "accent": (13, 148, 136),
            "window": (244, 253, 252),
        }
    if spec.id in {"dramatic_twist_void", "city_junction_night", "driver_cabin_loop", "subway_bench_loop", "foley_studio_booth", "ev_cabin_speaker", "foley_mic_loop"}:
        return {
            "top": (6, 15, 32),
            "bot": (10, 22, 44),
            "floor": (12, 24, 42),
            "accent": (56, 189, 248),
            "window": (30, 64, 102),
        }
    if spec.id in {"home_device_alert", "gridlock_overpass_alert"}:
        return {
            "top": (16, 24, 38),
            "bot": (22, 30, 44),
            "floor": (24, 34, 46),
            "accent": (239, 68, 68),
            "window": (48, 66, 86),
        }
    if spec.id in {"xray_studio", "urban_blueprint_lab", "bench_tilt_xray"}:
        return {
            "top": (9, 24, 46),
            "bot": (14, 34, 62),
            "floor": (18, 36, 58),
            "accent": (56, 189, 248),
            "window": (125, 211, 252),
        }
    if lighting == "day":
        top = _mix(wall, (36, 68, 96), 0.35)
        bot = _mix(wall, (18, 42, 62), 0.25)
        floor_c = _mix(floor, (74, 96, 114), 0.22)
        window_c = (156, 214, 236)
    elif lighting == "night":
        top = _mix(wall, (6, 12, 26), 0.58)
        bot = _mix(wall, (10, 20, 38), 0.42)
        floor_c = _mix(floor, (12, 18, 30), 0.52)
        window_c = (28, 54, 88)
    else:  # cool_studio
        top = _mix(wall, (16, 36, 58), 0.30)
        bot = _mix(wall, (24, 52, 74), 0.20)
        floor_c = _mix(floor, (38, 56, 74), 0.20)
        window_c = _mix(accent, (180, 228, 240), 0.45)
    return {"top": top, "bot": bot, "floor": floor_c, "accent": accent, "window": window_c}


def _gradient_canvas(width: int, height: int, top: tuple[int, int, int], bot: tuple[int, int, int]) -> Image.Image:
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    t = np.array(top, dtype=np.float32)[None, None, :]
    b = np.array(bot, dtype=np.float32)[None, None, :]
    arr = t * (1.0 - y) + b * y
    arr = np.broadcast_to(arr, (height, width, 3)).copy()
    xs = np.linspace(-1.0, 1.0, width, dtype=np.float32)[None, :, None]
    ys = np.linspace(-1.0, 1.0, height, dtype=np.float32)[:, None, None]
    vig = 1.0 - 0.16 * np.clip(xs * xs * 0.75 + ys * ys * 0.55, 0.0, 1.2)
    arr = np.clip(arr * vig, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


def _draw_light_cone(overlay: ImageDraw.ImageDraw, top_x: float, top_y: float, bot_w: float, bot_y: float, rgb: tuple[int, int, int], alpha: int = 44) -> None:
    overlay.polygon(
        [(top_x - 22, top_y), (top_x + 22, top_y), (top_x + bot_w / 2, bot_y), (top_x - bot_w / 2, bot_y)],
        fill=(rgb[0], rgb[1], rgb[2], alpha),
    )


def _draw_motif(draw: ImageDraw.ImageDraw, spec: LocationSpec, view: str, pal: dict[str, tuple[int, int, int]], w: int, h: int, glow_draw: ImageDraw.ImageDraw | None = None) -> None:
    ink = (15, 28, 44)
    acc = pal["accent"]
    win = pal["window"]
    warm = (254, 240, 138)
    # Layer 3 ground line aligned strictly to ground_level_ratio (78%..81%)
    horizon = int(h * (0.48 if view == "top_down" else 0.79))
    prop_bot = int(h * 0.788)
    shift_x = {
        "exterior": 0, "wide": 0, "counter_or_desk": -int(w * 0.06),
        "over_shoulder": int(w * 0.08), "top_down": 0, "window_side": int(w * 0.10),
    }.get(view, 0)

    if view == "top_down":
        step = max(40, w // 9)
        line_c = _mix(pal["floor"], acc, 0.25)
        for x in range(0, w + step, step):
            draw.line((x, 0, x, h), fill=line_c, width=2)
        for y in range(0, h + step, step):
            draw.line((0, y, w, y), fill=line_c, width=2)
        draw.rounded_rectangle((int(w * 0.12), int(h * 0.14), int(w * 0.88), int(h * 0.64)),
                               radius=32, fill=_mix(pal["top"], acc, 0.16), outline=ink, width=4)
        return

    lid = spec.id
    if lid in PACK_B_IDS and draw_pack_b_motif(draw, lid, pal, w, h, glow_draw=glow_draw):
        return
    # Subtle wall molding wainscoting / ceiling trim below top 10%
    trim_c = _mix(pal["top"], (226, 232, 240), 0.14)
    if lid not in {"city_street", "city_park", "mind_void", "inner_stage", "xray_studio", "dramatic_twist_void", "showroom_loop_close", "city_junction_night", "dual_road_overview", "shortcut_bridge_dawn", "gridlock_overpass_alert", "seoul_stream_night", "driver_cabin_loop", "hostile_park_bench", "bench_tilt_xray", "bank_bollard_plaza", "metro_arch_corridor", "subway_bench_loop", "foley_studio_booth", "smartphone_camera_macro", "japan_metro_shutter", "car_door_acoustic_lab", "ev_cabin_speaker", "audio_mixer_desk", "sound_library_archive", "foley_mic_loop"}:
        draw.line((0, int(h * 0.66), w, int(h * 0.66)), fill=trim_c, width=3)

    # 100% unique 3-layer storytelling silhouette per location (kept clear of top 10% letterbox band)
    if lid == "supermarket":
        draw.line((int(w * 0.24), int(h * 0.11), int(w * 0.24), int(h * 0.16)), fill=ink, width=3)
        draw.line((int(w * 0.76), int(h * 0.11), int(w * 0.76), int(h * 0.16)), fill=ink, width=3)
        draw.rounded_rectangle((int(w * 0.18), int(h * 0.15), int(w * 0.82), int(h * 0.22)), radius=10, fill=acc, outline=ink, width=4)
        if glow_draw:
            for lx in (0.28, 0.72):
                _draw_light_cone(glow_draw, w * lx, h * 0.12, w * 0.36, h * 0.66, (224, 242, 254), 30)
        for row in range(3):
            ry = int(h * (0.31 + row * 0.11))
            draw.rectangle((int(w * 0.08), ry, int(w * 0.92), ry + int(h * 0.018)), fill=ink)
            for col in range(5):
                bx = int(w * (0.11 + col * 0.16))
                bh = int(h * 0.062)
                c = _mix(acc, (226, 232, 240), (col + row) % 3 * 0.28)
                draw.rounded_rectangle((bx, ry - bh, bx + int(w * 0.12), ry), radius=6, fill=c, outline=ink, width=3)
                draw.rectangle((bx + 6, ry + 2, bx + 26, ry + 12), fill=(250, 204, 21))
    elif lid == "convenience_store":
        draw.rectangle((int(w * 0.08), int(h * 0.15), int(w * 0.92), int(h * 0.18)), fill=(56, 189, 248))
        if glow_draw:
            glow_draw.rounded_rectangle((int(w * 0.08), int(h * 0.15), int(w * 0.92), int(h * 0.50)), radius=16, fill=(56, 189, 248, 34))
        for di in range(3):
            dx0 = int(w * (0.10 + di * 0.27))
            draw.rounded_rectangle((dx0, int(h * 0.21), dx0 + int(w * 0.24), int(h * 0.50)), radius=10, fill=_mix(win, pal["top"], 0.45), outline=ink, width=5)
            for r in range(3):
                ry = int(h * (0.28 + r * 0.075))
                draw.line((dx0 + 8, ry, dx0 + int(w * 0.24) - 8, ry), fill=ink, width=3)
                draw.rectangle((dx0 + 18, ry - 18, dx0 + 34, ry - 2), fill=(52, 211, 153))
                draw.rectangle((dx0 + 44, ry - 22, dx0 + 60, ry - 2), fill=(96, 165, 250))
        draw.rectangle((int(w * 0.08), int(h * 0.52), int(w * 0.92), int(h * 0.66)), fill=(51, 65, 85), outline=ink, width=4)
    elif lid == "shopping_mall":
        draw.arc((int(w * 0.14), int(h * 0.11), int(w * 0.86), int(h * 0.44)), 180, 360, fill=_mix(win, pal["top"], 0.35), width=12)
        for lv in (0.31, 0.45):
            draw.rectangle((0, int(h * lv), w, int(h * (lv + 0.04))), fill=_mix(pal["top"], (203, 213, 225), 0.30), outline=ink, width=4)
        draw.line((int(w * 0.22), int(h * 0.65), int(w * 0.72), int(h * 0.33)), fill=acc, width=12)
    elif lid == "bank":
        for px in (0.14, 0.36, 0.64, 0.86):
            draw.rectangle((int(w * px) - 18, int(h * 0.12), int(w * px) + 18, int(h * 0.66)), fill=_mix(pal["top"], (203, 213, 225), 0.35), outline=ink, width=4)
        draw.rounded_rectangle((int(w * 0.12), int(h * 0.42), int(w * 0.88), int(h * 0.66)), radius=12, fill=_mix(acc, (15, 23, 42), 0.5), outline=ink, width=5)
        draw.rectangle((int(w * 0.22), int(h * 0.22), int(w * 0.78), int(h * 0.39)), fill=_mix(win, acc, 0.3), outline=ink, width=4)
    elif lid == "atm_booth":
        draw.rounded_rectangle((int(w * 0.20), int(h * 0.14), int(w * 0.80), int(h * 0.66)), radius=24, fill=_mix(pal["top"], (51, 65, 85), 0.5), outline=ink, width=6)
        draw.rounded_rectangle((int(w * 0.28), int(h * 0.20), int(w * 0.72), int(h * 0.38)), radius=14, fill=(56, 189, 248), outline=ink, width=4)
        if glow_draw:
            glow_draw.ellipse((int(w * 0.20), int(h * 0.14), int(w * 0.80), int(h * 0.48)), fill=(56, 189, 248, 42))
        for r in range(3):
            for c in range(3):
                bx = int(w * (0.35 + c * 0.11))
                by = int(h * (0.43 + r * 0.04))
                draw.rectangle((bx, by, bx + int(w * 0.08), by + int(h * 0.028)), fill=(203, 213, 225), outline=ink, width=2)
    elif lid == "trading_desk":
        draw.rounded_rectangle((int(w * 0.08), int(h * 0.18), int(w * 0.92), int(h * 0.46)), radius=16, fill=(10, 18, 30), outline=acc, width=5)
        candles = [(0.16, 0.36, 0.28, True), (0.27, 0.32, 0.39, False), (0.38, 0.38, 0.26, True),
                   (0.49, 0.30, 0.22, True), (0.60, 0.24, 0.33, False), (0.71, 0.34, 0.21, True), (0.82, 0.25, 0.19, True)]
        for xf, y0f, y1f, up in candles:
            col = (16, 185, 129) if up else (244, 63, 94)
            cx = int(w * xf)
            top_y, bot_y = int(h * min(y0f, y1f)), int(h * max(y0f, y1f))
            draw.line((cx, top_y - 16, cx, bot_y + 16), fill=col, width=3)
            draw.rectangle((cx - 12, top_y, cx + 12, bot_y), fill=col)
        draw.rectangle((int(w * 0.14), int(h * 0.50), int(w * 0.86), int(h * 0.66)), fill=(30, 41, 59), outline=ink, width=4)
    elif lid == "office_open":
        # Ceiling LED strips + large glass window with distant skyline + workstation desk + potted plant + wall clock
        if glow_draw:
            for lx in (0.28, 0.72):
                _draw_light_cone(glow_draw, w * lx, h * 0.12, w * 0.38, h * 0.66, (186, 230, 253), 32)
        draw.rounded_rectangle((int(w * 0.22), int(h * 0.115), int(w * 0.42), int(h * 0.13)), radius=4, fill=(224, 242, 254))
        draw.rounded_rectangle((int(w * 0.58), int(h * 0.115), int(w * 0.78), int(h * 0.13)), radius=4, fill=(224, 242, 254))
        # Large panoramic window with muted skyline
        wx0, wy0, wx1, wy1 = int(w * 0.08) + shift_x, int(h * 0.18), int(w * 0.66) + shift_x, int(h * 0.46)
        draw.rounded_rectangle((wx0, wy0, wx1, wy1), radius=14, fill=_mix(win, pal["top"], 0.35), outline=ink, width=6)
        for i in range(5):
            bx = wx0 + 14 + i * int((wx1 - wx0 - 28) / 5)
            bh = int((wy1 - wy0) * (0.34 + ((i * 29) % 38) / 100.0))
            draw.rectangle((bx, wy1 - bh, bx + int((wx1 - wx0 - 40) / 5) - 6, wy1 - 4), fill=_mix(pal["top"], (30, 58, 92), 0.55))
        draw.line(((wx0 + wx1) // 2, wy0, (wx0 + wx1) // 2, wy1), fill=ink, width=5)
        # Wall clock
        cx_c, cy_c, r_c = int(w * 0.80), int(h * 0.24), int(w * 0.068)
        draw.ellipse((cx_c - r_c, cy_c - r_c, cx_c + r_c, cy_c + r_c), fill=(241, 245, 249), outline=ink, width=4)
        draw.line((cx_c, cy_c, cx_c, cy_c - int(r_c * 0.60)), fill=ink, width=3)
        draw.line((cx_c, cy_c, cx_c + int(r_c * 0.52), cy_c), fill=(239, 68, 68), width=3)
        # Office workstation + dual monitors silhouette + potted plant
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.48), int(w * 0.42), int(h * 0.58)), radius=6, fill=(15, 23, 42), outline=acc, width=4)
        draw.rectangle((int(w * 0.27), int(h * 0.58), int(w * 0.31), int(h * 0.61)), fill=(100, 116, 139))
        draw.rectangle((int(w * 0.08), int(h * 0.60), int(w * 0.68), int(h * 0.66)), fill=(51, 65, 85), outline=ink, width=4)
        # Potted plant on right side
        px_p, py_p = int(w * 0.84), int(h * 0.62)
        draw.polygon([(px_p - 26, py_p), (px_p + 26, py_p), (px_p + 20, prop_bot - int(h * 0.11)), (px_p - 20, prop_bot - int(h * 0.11))], fill=(180, 83, 9), outline=ink, width=4)
        for ox, oy, rr in ((-22, -26, 26), (18, -28, 24), (0, -48, 28)):
            draw.ellipse((px_p + ox - rr, py_p + oy - rr, px_p + ox + rr, py_p + oy + rr), fill=(16, 185, 129), outline=ink, width=3)
    elif lid == "meeting_room":
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.45, h * 0.12, w * 0.65, h * 0.60, (186, 230, 253), 26)
        draw.rounded_rectangle((int(w * 0.10) + shift_x, int(h * 0.18), int(w * 0.78) + shift_x, int(h * 0.44)), radius=14, fill=(15, 36, 48), outline=acc, width=5)
        for i, hf in enumerate((0.08, 0.15, 0.11, 0.19)):
            bx = int(w * (0.18 + i * 0.14)) + shift_x
            by1 = int(h * 0.40)
            draw.rectangle((bx, by1 - int(h * hf), bx + int(w * 0.08), by1), fill=acc if i % 2 == 0 else (250, 204, 21))
        cx_c, cy_c = int(w * 0.85), int(h * 0.22)
        r_c = int(w * 0.065)
        draw.ellipse((cx_c - r_c, cy_c - r_c, cx_c + r_c, cy_c + r_c), fill=(241, 245, 249), outline=ink, width=4)
        draw.line((cx_c, cy_c, cx_c, cy_c - int(r_c * 0.65)), fill=ink, width=3)
        draw.line((cx_c, cy_c, cx_c + int(r_c * 0.50), cy_c), fill=(220, 38, 38), width=3)
        draw.rounded_rectangle((int(w * 0.10), int(h * 0.56), int(w * 0.90), int(h * 0.66)), radius=10, fill=(51, 65, 85), outline=ink, width=4)
    elif lid == "boss_office":
        wx0, wx1 = int(w * 0.12), int(w * 0.88)
        wy0, wy1 = int(h * 0.12), int(h * 0.48)
        draw.rounded_rectangle((wx0, wy0, wx1, wy1), radius=16, fill=win, outline=ink, width=6)
        bw = max(36, (wx1 - wx0) // 6)
        for i in range(6):
            bh = int((wy1 - wy0) * (0.30 + ((i * 37) % 45) / 100.0))
            bx0 = wx0 + 8 + i * bw
            draw.rectangle((bx0, wy1 - bh, bx0 + bw - 10, wy1 - 4), fill=_mix(win, pal["top"], 0.55))
        draw.line(((wx0 + wx1) // 2, wy0, (wx0 + wx1) // 2, wy1), fill=ink, width=5)
        draw.rectangle((int(w * 0.20), int(h * 0.54), int(w * 0.80), int(h * 0.66)), fill=(51, 65, 85), outline=ink, width=4)
    elif lid == "cafe":
        for lx in (0.26, 0.50, 0.74):
            draw.line((int(w * lx), int(h * 0.10), int(w * lx), int(h * 0.19)), fill=ink, width=4)
            draw.pieslice((int(w * lx) - 34, int(h * 0.17), int(w * lx) + 34, int(h * 0.24)), 180, 360, fill=(250, 204, 21), outline=ink, width=3)
            if glow_draw:
                _draw_light_cone(glow_draw, w * lx, h * 0.22, w * 0.28, h * 0.62, warm, 38)
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.28), int(w * 0.84), int(h * 0.43)), radius=14, fill=(17, 24, 39), outline=acc, width=5)
        for i in range(3):
            draw.line((int(w * 0.24), int(h * (0.32 + i * 0.038)), int(w * (0.64 + (i % 2) * 0.10)), int(h * (0.32 + i * 0.038))), fill=(226, 232, 240), width=5)
        draw.rectangle((int(w * 0.08), int(h * 0.54), int(w * 0.92), int(h * 0.66)), fill=(92, 64, 51), outline=ink, width=5)
    elif lid == "restaurant":
        # Arched evening windows + warm pendant lamps + glowing cones + dressed dining table with wine glasses & candle
        for wx in (0.12, 0.58):
            draw.rounded_rectangle((int(w * wx), int(h * 0.15), int(w * (wx + 0.30)), int(h * 0.44)), radius=90, fill=_mix(win, (15, 23, 42), 0.35), outline=ink, width=5)
            draw.line((int(w * (wx + 0.15)), int(h * 0.15), int(w * (wx + 0.15)), int(h * 0.44)), fill=ink, width=4)
        for lx in (0.27, 0.50, 0.73):
            draw.line((int(w * lx), int(h * 0.10), int(w * lx), int(h * 0.22)), fill=ink, width=4)
            draw.pieslice((int(w * lx) - 32, int(h * 0.20), int(w * lx) + 32, int(h * 0.27)), 180, 360, fill=(253, 224, 71), outline=ink, width=3)
            if glow_draw:
                _draw_light_cone(glow_draw, w * lx, h * 0.24, w * 0.30, h * 0.68, warm, 42)
        # Dining table draped in crisp cloth + 2 wine glasses + glowing candle
        tx0, tx1, ty0 = int(w * 0.14), int(w * 0.86), int(h * 0.55)
        draw.rounded_rectangle((tx0, ty0, tx1, int(h * 0.67)), radius=14, fill=(226, 232, 240), outline=ink, width=5)
        draw.rectangle((tx0, ty0, tx1, ty0 + 24), fill=(248, 250, 252), outline=ink, width=3)
        # Twin wine glasses
        for gx in (0.32, 0.68):
            cx_g = int(w * gx)
            draw.line((cx_g, ty0 - 4, cx_g, ty0 - 34), fill=(203, 213, 225), width=4)
            draw.line((cx_g - 14, ty0 - 4, cx_g + 14, ty0 - 4), fill=(203, 213, 225), width=4)
            draw.pieslice((cx_g - 14, ty0 - 60, cx_g + 14, ty0 - 28), 0, 180, fill=(190, 24, 93), outline=(226, 232, 240), width=3)
        # Center candle + warm glow
        cx_k = w // 2
        draw.rectangle((cx_k - 7, ty0 - 32, cx_k + 7, ty0), fill=(254, 249, 195), outline=ink, width=2)
        draw.ellipse((cx_k - 6, ty0 - 48, cx_k + 6, ty0 - 30), fill=(250, 204, 21))
        if glow_draw:
            glow_draw.ellipse((cx_k - 55, ty0 - 80, cx_k + 55, ty0 + 18), fill=(250, 204, 21, 56))
    elif lid == "street_eatery":
        for i in range(6):
            ax0 = int(w * (i / 6.0))
            col_a = (20, 184, 166) if i % 2 == 0 else (240, 253, 250)
            draw.rectangle((ax0, int(h * 0.14), ax0 + int(w / 6.0) + 2, int(h * 0.25)), fill=col_a, outline=ink, width=3)
        for lx in (0.22, 0.50, 0.78):
            draw.ellipse((int(w * lx) - 22, int(h * 0.29), int(w * lx) + 22, int(h * 0.36)), fill=(250, 204, 21), outline=ink, width=3)
            if glow_draw:
                glow_draw.ellipse((int(w * lx) - 64, int(h * 0.26), int(w * lx) + 64, int(h * 0.42)), fill=(250, 204, 21, 44))
    elif lid == "living_room":
        # Curtained window + framed wall painting + plush sofa + standing floor lamp + low coffee table
        wx0, wy0, wx1, wy1 = int(w * 0.08), int(h * 0.14), int(w * 0.44), int(h * 0.40)
        draw.rounded_rectangle((wx0, wy0, wx1, wy1), radius=12, fill=win, outline=ink, width=5)
        draw.line(((wx0 + wx1) // 2, wy0, (wx0 + wx1) // 2, wy1), fill=ink, width=4)
        draw.line((wx0, (wy0 + wy1) // 2, wx1, (wy0 + wy1) // 2), fill=ink, width=4)
        # Side curtains
        draw.rectangle((wx0 - 12, wy0 - 6, wx0 + 22, wy1 + 18), fill=(51, 65, 85), outline=ink, width=3)
        draw.rectangle((wx1 - 22, wy0 - 6, wx1 + 12, wy1 + 18), fill=(51, 65, 85), outline=ink, width=3)
        # Framed landscape painting
        px0, py0, px1, py1 = int(w * 0.54), int(h * 0.17), int(w * 0.86), int(h * 0.34)
        draw.rounded_rectangle((px0, py0, px1, py1), radius=8, fill=(241, 245, 249), outline=ink, width=6)
        draw.polygon([(px0 + 10, py1 - 10), (px0 + 66, py0 + 38), (px1 - 10, py1 - 10)], fill=_mix(acc, (30, 58, 92), 0.35))
        draw.ellipse((px1 - 54, py0 + 22, px1 - 26, py0 + 50), fill=(250, 204, 21))
        # Standing floor lamp on right casting warm glow cone
        lx_f = int(w * 0.88)
        draw.line((lx_f, int(h * 0.33), lx_f, int(h * 0.65)), fill=ink, width=7)
        draw.polygon([(lx_f - 36, int(h * 0.34)), (lx_f + 36, int(h * 0.34)), (lx_f + 24, int(h * 0.25)), (lx_f - 24, int(h * 0.25))], fill=(254, 240, 138), outline=ink, width=4)
        if glow_draw:
            _draw_light_cone(glow_draw, lx_f, h * 0.30, w * 0.42, h * 0.72, warm, 48)
        # Plush multi-cushion sofa
        sx0, sx1, sy0, sy1 = int(w * 0.12), int(w * 0.78), int(h * 0.47), int(h * 0.65)
        draw.rounded_rectangle((sx0, sy0, sx1, sy1), radius=24, fill=(45, 78, 108), outline=ink, width=5)
        draw.rounded_rectangle((sx0 - 16, sy0 + 46, sx0 + 24, sy1), radius=14, fill=(36, 62, 88), outline=ink, width=4)
        draw.rounded_rectangle((sx1 - 24, sy0 + 46, sx1 + 16, sy1), radius=14, fill=(36, 62, 88), outline=ink, width=4)
        draw.rounded_rectangle((sx0 + 28, sy0 + 18, (sx0 + sx1) // 2 - 4, sy0 + 82), radius=14, fill=(56, 189, 248), outline=ink, width=3)
        draw.rounded_rectangle(((sx0 + sx1) // 2 + 4, sy0 + 18, sx1 - 28, sy0 + 82), radius=14, fill=(56, 189, 248), outline=ink, width=3)
    elif lid == "bedroom":
        # Night window with crescent moon & stars + headboard + bed with 2 fluffy pillows & folded duvet + bedside lamp
        wx0, wy0, wx1, wy1 = int(w * 0.10), int(h * 0.14), int(w * 0.48), int(h * 0.39)
        draw.rounded_rectangle((wx0, wy0, wx1, wy1), radius=16, fill=(15, 23, 52), outline=ink, width=6)
        mx_c, my_c = wx0 + 70, wy0 + 72
        draw.ellipse((mx_c - 30, my_c - 30, mx_c + 30, my_c + 30), fill=(254, 240, 138))
        draw.ellipse((mx_c - 16, my_c - 34, mx_c + 40, my_c + 22), fill=(15, 23, 52))
        for st_x, st_y in ((0.70, 0.24), (0.82, 0.48), (0.48, 0.62), (0.76, 0.72)):
            sx_p, sy_p = int(wx0 + (wx1 - wx0) * st_x), int(wy0 + (wy1 - wy0) * st_y)
            draw.ellipse((sx_p - 4, sy_p - 4, sx_p + 4, sy_p + 4), fill=(224, 242, 254))
        draw.line(((wx0 + wx1) // 2, wy0, (wx0 + wx1) // 2, wy1), fill=ink, width=5)
        # Wooden headboard + bed + 2 fluffy pillows + duvet blanket
        bx0, bx1, by0, by1 = int(w * 0.08), int(w * 0.72), int(h * 0.44), int(h * 0.66)
        draw.rounded_rectangle((bx0, by0 - 38, bx1, by0 + 28), radius=18, fill=(71, 55, 48), outline=ink, width=5)
        draw.rounded_rectangle((bx0, by0, bx1, by1), radius=18, fill=(226, 232, 240), outline=ink, width=5)
        # 2 fluffy pillows
        draw.rounded_rectangle((bx0 + 18, by0 + 12, bx0 + int((bx1 - bx0) * 0.46), by0 + 70), radius=16, fill=(248, 250, 252), outline=ink, width=4)
        draw.rounded_rectangle((bx0 + int((bx1 - bx0) * 0.52), by0 + 12, bx1 - 18, by0 + 70), radius=16, fill=(248, 250, 252), outline=ink, width=4)
        # Folded indigo duvet
        draw.rounded_rectangle((bx0, by0 + 62, bx1, by1), radius=16, fill=(67, 56, 202), outline=ink, width=5)
        draw.rectangle((bx0 + 4, by0 + 62, bx1 - 4, by0 + 92), fill=(129, 140, 248))
        # Bedside nightstand + warm glowing lamp
        nx0, nx1, ny0 = int(w * 0.76), int(w * 0.94), int(h * 0.54)
        draw.rounded_rectangle((nx0, ny0, nx1, int(h * 0.66)), radius=10, fill=(71, 55, 48), outline=ink, width=4)
        lx_b = (nx0 + nx1) // 2
        draw.line((lx_b, ny0, lx_b, ny0 - 38), fill=ink, width=5)
        draw.polygon([(lx_b - 34, ny0 - 34), (lx_b + 34, ny0 - 34), (lx_b + 22, ny0 - 80), (lx_b - 22, ny0 - 80)], fill=(254, 240, 138), outline=ink, width=4)
        if glow_draw:
            _draw_light_cone(glow_draw, lx_b, ny0 - 52, w * 0.44, h * 0.72, warm, 54)
    elif lid == "kitchen":
        # Upper cabinets + handles + stainless range hood + backsplash grid + countertop with kettle & pot
        for cx_f in (0.06, 0.34, 0.66):
            rx0, rx1 = int(w * cx_f), int(w * (cx_f + 0.28))
            draw.rounded_rectangle((rx0, int(h * 0.13), rx1, int(h * 0.30)), radius=8, fill=_mix(pal["top"], (203, 213, 225), 0.32), outline=ink, width=4)
            draw.line((rx1 - 24, int(h * 0.22), rx1 - 24, int(h * 0.27)), fill=ink, width=4)
        # Subtle tile backsplash grid
        for gx in range(int(w * 0.06), int(w * 0.94), max(28, w // 14)):
            draw.line((gx, int(h * 0.31), gx, int(h * 0.50)), fill=_mix(pal["top"], (226, 232, 240), 0.18), width=2)
        for gy in range(int(h * 0.32), int(h * 0.50), max(24, h // 28)):
            draw.line((int(w * 0.06), gy, int(w * 0.94), gy), fill=_mix(pal["top"], (226, 232, 240), 0.18), width=2)
        # Stainless range hood + warm under-cabinet light strip
        draw.polygon([(int(w * 0.40), int(h * 0.24)), (int(w * 0.60), int(h * 0.24)), (int(w * 0.70), int(h * 0.36)), (int(w * 0.30), int(h * 0.36))], fill=(148, 163, 184), outline=ink, width=4)
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.50, h * 0.35, w * 0.52, h * 0.60, warm, 34)
        # Countertop + kettle + cooking pot
        cy_t = int(h * 0.50)
        draw.rectangle((int(w * 0.06), cy_t, int(w * 0.94), int(h * 0.66)), fill=_mix(pal["floor"], acc, 0.28), outline=ink, width=5)
        draw.rectangle((int(w * 0.06), cy_t, int(w * 0.94), cy_t + 20), fill=(226, 232, 240), outline=ink, width=3)
        # Cooking pot on left
        draw.rounded_rectangle((int(w * 0.18), cy_t - 48, int(w * 0.34), cy_t), radius=8, fill=(100, 116, 139), outline=ink, width=4)
        draw.arc((int(w * 0.22), cy_t - 62, int(w * 0.30), cy_t - 42), 180, 360, fill=ink, width=4)
        # Kettle with spout + handle on right
        draw.ellipse((int(w * 0.62), cy_t - 54, int(w * 0.78), cy_t), fill=(56, 189, 248), outline=ink, width=4)
        draw.arc((int(w * 0.64), cy_t - 76, int(w * 0.76), cy_t - 34), 180, 360, fill=ink, width=5)
        draw.line((int(w * 0.63), cy_t - 28, int(w * 0.56), cy_t - 42), fill=(56, 189, 248), width=8)
    elif lid == "city_street":
        # 2-layer distant + midground skyline with lit windows + glowing streetlamps + crosswalk
        far_base = int(h * 0.64)
        for i in range(7):
            bh = int(h * (0.28 + (i * 23) % 24 / 100.0))
            bx0 = int(w * (i * 0.145 - 0.02))
            draw.rectangle((bx0, far_base - bh, bx0 + int(w * 0.14), far_base), fill=_mix(pal["top"], (20, 42, 70), 0.65))
        for i in range(5):
            bh = int(h * (0.20 + (i * 19) % 20 / 100.0))
            bx0 = int(w * (0.02 + i * 0.20))
            bw = int(w * 0.17)
            draw.rectangle((bx0, horizon - bh, bx0 + bw, horizon), fill=_mix(pal["top"], (30, 58, 92), 0.45), outline=ink, width=3)
            for wy in range(horizon - bh + 22, horizon - 30, 38):
                for wx in range(bx0 + 16, bx0 + bw - 22, 32):
                    if (wx + wy) % 3 != 0:
                        draw.rectangle((wx, wy, wx + 16, wy + 20), fill=(254, 240, 138))
        # Twin glowing streetlamps with radial halos
        for lx in (0.14, 0.86):
            lxp = int(w * lx)
            draw.line((lxp, int(h * 0.24), lxp, horizon), fill=ink, width=8)
            draw.ellipse((lxp - 26, int(h * 0.21), lxp + 26, int(h * 0.27)), fill=(254, 240, 138), outline=ink, width=3)
            if glow_draw:
                glow_draw.ellipse((lxp - 96, int(h * 0.16), lxp + 96, int(h * 0.33)), fill=(254, 240, 138, 44))
                _draw_light_cone(glow_draw, lxp, h * 0.25, w * 0.32, h * 0.74, warm, 24)
    elif lid == "car_interior":
        draw.polygon([(int(w * 0.08), int(h * 0.44)), (int(w * 0.20), int(h * 0.15)), (int(w * 0.80), int(h * 0.15)), (int(w * 0.92), int(h * 0.44))], fill=win, outline=ink)
        draw.rounded_rectangle((int(w * 0.04), int(h * 0.44), int(w * 0.96), int(h * 0.66)), radius=28, fill=(24, 34, 48), outline=ink, width=6)
        draw.ellipse((int(w * 0.18), int(h * 0.40), int(w * 0.44), int(h * 0.56)), outline=(148, 163, 184), width=12)
    elif lid == "bus_interior":
        draw.line((0, int(h * 0.15), w, int(h * 0.15)), fill=(148, 163, 184), width=8)
        for hx in (0.20, 0.40, 0.60, 0.80):
            draw.line((int(w * hx), int(h * 0.15), int(w * hx), int(h * 0.23)), fill=ink, width=4)
            draw.ellipse((int(w * hx) - 12, int(h * 0.23), int(w * hx) + 12, int(h * 0.27)), outline=(250, 204, 21), width=4)
        for wx in (0.06, 0.37, 0.68):
            draw.rounded_rectangle((int(w * wx), int(h * 0.29), int(w * (wx + 0.26)), int(h * 0.54)), radius=14, fill=win, outline=ink, width=5)
        # Continuous horizontal metal trim & backrest rail across full width (no dark side letterbox bars)
        draw.rectangle((0, int(h * 0.56), w, int(h * 0.60)), fill=_mix(pal["accent"], (100, 116, 139), 0.45))
        draw.line((0, int(h * 0.66), w, int(h * 0.66)), fill=(148, 163, 184), width=5)
    elif lid == "airport":
        draw.arc((int(-w * 0.05), int(h * 0.11), int(w * 1.05), int(h * 0.34)), 180, 360, fill=_mix(pal["top"], (148, 163, 184), 0.45), width=8)
        draw.rounded_rectangle((int(w * 0.14), int(h * 0.22), int(w * 0.86), int(h * 0.42)), radius=14, fill=(15, 23, 42), outline=acc, width=5)
        for r in range(4):
            draw.line((int(w * 0.20), int(h * (0.26 + r * 0.04)), int(w * 0.62), int(h * (0.26 + r * 0.04))), fill=(250, 204, 21), width=6)
            draw.line((int(w * 0.68), int(h * (0.26 + r * 0.04)), int(w * 0.80), int(h * (0.26 + r * 0.04))), fill=(56, 189, 248), width=6)
    elif lid == "computer_room":
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.19), int(w * 0.68), int(h * 0.42)), radius=14, fill=(15, 23, 42), outline=acc, width=5)
        draw.rectangle((int(w * 0.20), int(h * 0.23), int(w * 0.64), int(h * 0.38)), fill=(56, 189, 248))
        draw.rectangle((int(w * 0.38), int(h * 0.42), int(w * 0.46), int(h * 0.48)), fill=(100, 116, 139))
        draw.rounded_rectangle((int(w * 0.72), int(h * 0.20), int(w * 0.90), int(h * 0.49)), radius=10, fill=(30, 41, 59), outline=ink, width=4)
        draw.ellipse((int(w * 0.79), int(h * 0.24), int(w * 0.83), int(h * 0.265)), fill=(16, 185, 129))
        draw.rectangle((int(w * 0.10), int(h * 0.48), int(w * 0.92), int(h * 0.66)), fill=(51, 65, 85), outline=ink, width=4)
    elif lid == "data_center":
        for col in range(4):
            rx = int(w * (0.10 + col * 0.21))
            draw.rounded_rectangle((rx, int(h * 0.14), rx + int(w * 0.16), int(h * 0.66)), radius=10, fill=_mix(pal["top"], (15, 23, 42), 0.45), outline=ink, width=4)
            for r in range(8):
                ly = int(h * (0.18 + r * 0.048))
                draw.ellipse((rx + 18, ly, rx + 34, ly + 14), fill=acc if (r + col) % 2 == 0 else (56, 189, 248))
                draw.line((rx + 46, ly + 7, rx + int(w * 0.13), ly + 7), fill=_mix(pal["floor"], acc, 0.35), width=4)
    elif lid == "classroom":
        draw.rounded_rectangle((int(w * 0.08), int(h * 0.17), int(w * 0.92), int(h * 0.44)), radius=12, fill=(20, 83, 65), outline=(120, 80, 50), width=8)
        for i in range(3):
            draw.line((int(w * 0.16), int(h * (0.24 + i * 0.055)), int(w * (0.62 + (i % 2) * 0.14)), int(h * (0.24 + i * 0.055))), fill=(226, 232, 240), width=5)
        draw.rectangle((int(w * 0.22), int(h * 0.52), int(w * 0.78), int(h * 0.66)), fill=(120, 80, 50), outline=ink, width=4)
    elif lid == "library":
        for col in range(3):
            bx0 = int(w * (0.08 + col * 0.30))
            draw.rounded_rectangle((bx0, int(h * 0.14), bx0 + int(w * 0.24), int(h * 0.66)), radius=8, fill=(58, 48, 46), outline=ink, width=4)
            for row in range(4):
                ry = int(h * (0.23 + row * 0.09))
                draw.line((bx0, ry, bx0 + int(w * 0.24), ry), fill=ink, width=4)
                for bi in range(4):
                    sp_c = _mix(acc, (203, 213, 225), ((bi + row + col) % 4) * 0.22)
                    bh = int(h * (0.05 + (bi % 2) * 0.02))
                    draw.rectangle((bx0 + 8 + bi * int(w * 0.05), ry - bh, bx0 + 4 + (bi + 1) * int(w * 0.05), ry), fill=sp_c)
    elif lid == "clinic":
        cx_m, cy_m = w // 2, int(h * 0.25)
        draw.ellipse((cx_m - 64, cy_m - 64, cx_m + 64, cy_m + 64), fill=(240, 253, 250), outline=ink, width=5)
        draw.rectangle((cx_m - 16, cy_m - 42, cx_m + 16, cy_m + 42), fill=(16, 185, 129))
        draw.rectangle((cx_m - 42, cy_m - 16, cx_m + 42, cy_m + 16), fill=(16, 185, 129))
        draw.rounded_rectangle((int(w * 0.12), int(h * 0.48), int(w * 0.88), int(h * 0.66)), radius=12, fill=(203, 213, 225), outline=ink, width=4)
    elif lid == "hospital_hall":
        draw.rectangle((0, int(h * 0.46), w, int(h * 0.50)), fill=acc)
        draw.rounded_rectangle((int(w * 0.28), int(h * 0.22), int(w * 0.72), int(h * 0.66)), radius=10, fill=(203, 213, 225), outline=ink, width=6)
        draw.line((w // 2, int(h * 0.22), w // 2, int(h * 0.66)), fill=ink, width=6)
        for dx in (0.36, 0.56):
            draw.rounded_rectangle((int(w * dx), int(h * 0.28), int(w * (dx + 0.08)), int(h * 0.40)), radius=8, fill=win, outline=ink, width=3)
    elif lid == "mind_void":
        nodes = [(0.22, 0.22), (0.50, 0.17), (0.78, 0.26), (0.30, 0.40), (0.64, 0.36), (0.50, 0.52)]
        edges = [(0, 1), (1, 2), (0, 3), (1, 4), (3, 4), (3, 5), (4, 5), (2, 4)]
        for a, b in edges:
            draw.line((int(w * nodes[a][0]), int(h * nodes[a][1]), int(w * nodes[b][0]), int(h * nodes[b][1])), fill=_mix(pal["top"], acc, 0.55), width=4)
        for xf, yf in nodes:
            nx, ny = int(w * xf), int(h * yf)
            nr = int(w * 0.036)
            draw.ellipse((nx - nr, ny - nr, nx + nr, ny + nr), fill=acc, outline=(224, 242, 254), width=3)
    elif lid == "inner_stage":
        draw.polygon([(int(w * 0.38), int(h * 0.12)), (int(w * 0.62), int(h * 0.12)), (int(w * 0.84), horizon), (int(w * 0.16), horizon)], fill=_mix(pal["top"], acc, 0.26))
        for side_x in ((0, int(w * 0.18)), (int(w * 0.82), w)):
            draw.rectangle((side_x[0], int(h * 0.12), side_x[1], horizon), fill=(26, 36, 56), outline=ink, width=4)
        draw.ellipse((int(w * 0.20), horizon - 20, int(w * 0.80), horizon + 30), fill=_mix(pal["floor"], acc, 0.38))
    elif lid == "science_lab":
        draw.rounded_rectangle((int(w * 0.12), int(h * 0.16), int(w * 0.88), int(h * 0.42)), radius=20, fill=_mix(pal["top"], acc, 0.18), outline=ink, width=6)
        for i in range(5):
            fx = int(w * (0.20 + i * 0.15))
            draw.polygon([(fx, int(h * 0.28)), (fx - 26, int(h * 0.39)), (fx + 26, int(h * 0.39))], fill=_mix(acc, (224, 242, 254), 0.3), outline=ink)
    elif lid == "factory_floor":
        draw.rectangle((int(w * 0.06), int(h * 0.15), int(w * 0.94), int(h * 0.20)), fill=(51, 65, 85), outline=ink, width=4)
        for i in range(7):
            sx = int(w * (0.06 + i * 0.13))
            draw.polygon([(sx, int(h * 0.20)), (sx + 26, int(h * 0.20)), (sx + 10, int(h * 0.23)), (sx - 16, int(h * 0.23))], fill=(250, 204, 21) if i % 2 == 0 else ink)
        draw.rectangle((int(w * 0.06), int(h * 0.50), int(w * 0.94), int(h * 0.55)), fill=(71, 85, 105), outline=ink, width=4)
        for rx in range(7):
            cx = int(w * (0.14 + rx * 0.12))
            draw.ellipse((cx - 14, int(h * 0.515), cx + 14, int(h * 0.54)), fill=(203, 213, 225), outline=ink, width=2)
    elif lid == "xray_studio":
        # Deep navy X-ray studio: overhead spotlight + cutaway printer/core blueprint silhouettes
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.50, h * 0.04, w * 0.82, h * 0.72, (125, 211, 252), 34)
        # Subtle cyan blueprint grid behind cutaway
        gc = _mix(pal["top"], acc, 0.24)
        for gx in range(int(w * 0.10), int(w * 0.92), max(48, w // 12)):
            draw.line((gx, int(h * 0.14), gx, int(h * 0.64)), fill=gc, width=2)
        for gy in range(int(h * 0.16), int(h * 0.66), max(48, h // 20)):
            draw.line((int(w * 0.08), gy, int(w * 0.92), gy), fill=gc, width=2)
        # Translucent cutaway appliance shell showing internal cartridge & rollers
        px0, py0, px1, py1 = int(w * 0.18), int(h * 0.22), int(w * 0.82), int(h * 0.50)
        draw.rounded_rectangle((px0, py0, px1, py1), radius=26, fill=_mix(pal["top"], acc, 0.16), outline=acc, width=5)
        draw.rounded_rectangle((int(w * 0.28), int(h * 0.15), int(w * 0.72), py0 + 8), radius=10, fill=_mix(pal["top"], (224, 242, 254), 0.18), outline=acc, width=3)
        # Inner glowing ink cartridge core block + dual rollers (no yellow ring!)
        draw.rounded_rectangle((int(w * 0.34), int(h * 0.28), int(w * 0.66), int(h * 0.40)), radius=14, fill=_mix(acc, (224, 242, 254), 0.35), outline=(224, 242, 254), width=4)
        for rx in (0.31, 0.69):
            draw.ellipse((int(w * rx) - 24, int(h * 0.42) - 24, int(w * rx) + 24, int(h * 0.42) + 24), outline=acc, width=4)
        draw.line((int(w * 0.31), int(h * 0.42), int(w * 0.69), int(h * 0.42)), fill=acc, width=4)
        # Paper output tray bottom
        draw.polygon([(int(w * 0.28), py1), (int(w * 0.72), py1), (int(w * 0.78), int(h * 0.55)), (int(w * 0.22), int(h * 0.55))], fill=_mix(pal["top"], (224, 242, 254), 0.14), outline=acc, width=3)
    elif lid == "appliance_showroom":
        # Steel-blue modern electronics showroom: ceiling light strips + 3 appliance plinths
        for lx in (0.20, 0.50, 0.80):
            draw.rounded_rectangle((int(w * (lx - 0.10)), int(h * 0.08), int(w * (lx + 0.10)), int(h * 0.105)), radius=8, fill=(224, 242, 254))
            if glow_draw:
                _draw_light_cone(glow_draw, w * lx, h * 0.10, w * 0.34, h * 0.76, (186, 230, 253), 26)
        # Back glass wall panels
        for bx in (0.06, 0.36, 0.66):
            draw.rounded_rectangle((int(w * bx), int(h * 0.18), int(w * (bx + 0.28)), int(h * 0.62)), radius=14, fill=_mix(pal["top"], (148, 163, 184), 0.16), outline=_mix(pal["top"], acc, 0.35), width=3)
        # Display plinths with blurred silhouettes: printer (left), water purifier (mid), coffee maker (right)
        plinths = [(0.19, 0.56, 0.20), (0.50, 0.53, 0.18), (0.81, 0.56, 0.20)]
        for cx_f, top_f, bw_f in plinths:
            x0, x1 = int(w * (cx_f - bw_f / 2)), int(w * (cx_f + bw_f / 2))
            draw.rounded_rectangle((x0, int(h * top_f), x1, prop_bot), radius=10, fill=_mix(pal["floor"], (226, 232, 240), 0.22), outline=ink, width=3)
            draw.rectangle((x0, int(h * top_f), x1, int(h * top_f) + 8), fill=acc)
        # Printer silhouette
        draw.rounded_rectangle((int(w * 0.11), int(h * 0.45), int(w * 0.27), int(h * 0.56)), radius=12, fill=(203, 213, 225), outline=ink, width=3)
        draw.rectangle((int(w * 0.14), int(h * 0.41), int(w * 0.24), int(h * 0.46)), fill=(241, 245, 249))
        # Tall water purifier silhouette
        draw.rounded_rectangle((int(w * 0.44), int(h * 0.34), int(w * 0.56), int(h * 0.53)), radius=18, fill=(224, 242, 254), outline=ink, width=3)
        draw.rounded_rectangle((int(w * 0.465), int(h * 0.39), int(w * 0.535), int(h * 0.45)), radius=8, fill=acc)
        # Coffee espresso maker silhouette
        draw.rounded_rectangle((int(w * 0.74), int(h * 0.41), int(w * 0.88), int(h * 0.56)), radius=14, fill=(148, 163, 184), outline=ink, width=3)
        draw.rounded_rectangle((int(w * 0.77), int(h * 0.48), int(w * 0.85), int(h * 0.55)), radius=6, fill=(51, 65, 85))
    elif lid == "home_desk_new":
        # Cool slate-blue modern living/desk nook with distant soft warm desk lamp + fresh appliance
        draw.rounded_rectangle((int(w * 0.08), int(h * 0.14), int(w * 0.52), int(h * 0.46)), radius=14, fill=_mix(pal["top"], (186, 230, 253), 0.32), outline=ink, width=5)
        draw.line((int(w * 0.30), int(h * 0.14), int(w * 0.30), int(h * 0.46)), fill=ink, width=4)
        # Floating minimalist wall shelf with small potted plant
        draw.rounded_rectangle((int(w * 0.62), int(h * 0.25), int(w * 0.90), int(h * 0.275)), radius=6, fill=(51, 65, 85))
        draw.rectangle((int(w * 0.70), int(h * 0.20), int(w * 0.76), int(h * 0.25)), fill=(100, 116, 139))
        draw.ellipse((int(w * 0.68), int(h * 0.155), int(w * 0.78), int(h * 0.21)), fill=(20, 184, 166))
        # Desk surface far behind actor
        draw.rounded_rectangle((int(w * 0.06), int(h * 0.54), int(w * 0.94), int(h * 0.575)), radius=8, fill=_mix(pal["floor"], (148, 163, 184), 0.25), outline=ink, width=3)
        draw.rectangle((int(w * 0.12), int(h * 0.575), int(w * 0.155), prop_bot), fill=(30, 41, 59))
        draw.rectangle((int(w * 0.845), int(h * 0.575), int(w * 0.88), prop_bot), fill=(30, 41, 59))
        # Brand-new printer neatly resting on left edge of desk
        draw.rounded_rectangle((int(w * 0.14), int(h * 0.465), int(w * 0.34), int(h * 0.54)), radius=12, fill=(226, 232, 240), outline=ink, width=3)
        draw.rectangle((int(w * 0.18), int(h * 0.485), int(w * 0.30), int(h * 0.50)), fill=(56, 189, 248))
        # Distant warm desk lamp on far right edge
        draw.line((int(w * 0.80), int(h * 0.54), int(w * 0.80), int(h * 0.41)), fill=(71, 85, 105), width=6)
        draw.polygon([(int(w * 0.73), int(h * 0.42)), (int(w * 0.87), int(h * 0.42)), (int(w * 0.84), int(h * 0.365)), (int(w * 0.76), int(h * 0.365))], fill=(253, 230, 138), outline=ink, width=3)
        if glow_draw:
            glow_draw.ellipse((int(w * 0.68), int(h * 0.34), int(w * 0.92), int(h * 0.55)), fill=(253, 224, 71, 34))
    elif lid == "home_device_alert":
        # Deep slate moody home corner with distant dim red error glow + spent ink/filter trays
        # Dark shuttered background wall panels
        for wx in (0.08, 0.56):
            draw.rounded_rectangle((int(w * wx), int(h * 0.14), int(w * (wx + 0.36)), int(h * 0.44)), radius=12, fill=(24, 36, 52), outline=ink, width=4)
        # Counter shelf holding old depleted appliance + spent cartridge/filter cylinders
        draw.rounded_rectangle((int(w * 0.08), int(h * 0.52), int(w * 0.92), int(h * 0.56)), radius=8, fill=(38, 48, 64), outline=ink, width=3)
        # Printer/filter box with dim red error indicator LED on upper right
        draw.rounded_rectangle((int(w * 0.58), int(h * 0.41), int(w * 0.84), int(h * 0.52)), radius=12, fill=(51, 65, 85), outline=ink, width=3)
        draw.ellipse((int(w * 0.77), int(h * 0.435), int(w * 0.805), int(h * 0.455)), fill=(239, 68, 68))
        # Spent ink cartridge & dirty water filter core resting left side
        draw.rounded_rectangle((int(w * 0.16), int(h * 0.45), int(w * 0.28), int(h * 0.52)), radius=8, fill=(71, 85, 105), outline=ink, width=3)
        draw.rounded_rectangle((int(w * 0.32), int(h * 0.39), int(w * 0.40), int(h * 0.52)), radius=12, fill=(82, 74, 70), outline=ink, width=3)
        if glow_draw:
            # Subtle distant crimson warning ambient wash (zero yellow ring!)
            glow_draw.ellipse((int(w * 0.54), int(h * 0.26), int(w * 1.05), int(h * 0.58)), fill=(239, 68, 68, 42))
            glow_draw.ellipse((int(w * 0.68), int(h * 0.37), int(w * 0.90), int(h * 0.50)), fill=(248, 113, 113, 46))
    elif lid == "consumables_counter":
        # Dark teal-navy retail accessories counter with tiered ink/filter refill boxes behind counter
        if glow_draw:
            for lx in (0.28, 0.72):
                _draw_light_cone(glow_draw, w * lx, h * 0.08, w * 0.42, h * 0.68, (153, 246, 228), 28)
        # Overhead pendant bars
        for lx in (0.28, 0.72):
            draw.rounded_rectangle((int(w * (lx - 0.12)), int(h * 0.08), int(w * (lx + 0.12)), int(h * 0.105)), radius=6, fill=(204, 251, 241))
        # Tiered refill display shelves (neat repeated rows of teal/blue/slate cartridge boxes)
        shelf_ys = (0.24, 0.34, 0.44)
        box_cols = ((20, 184, 166), (56, 189, 248), (100, 116, 139), (14, 165, 233))
        for si, sy in enumerate(shelf_ys):
            sy_px = int(h * sy)
            draw.rectangle((int(w * 0.08), sy_px, int(w * 0.92), sy_px + 12), fill=(30, 58, 72), outline=ink, width=2)
            for bi in range(6):
                bx0 = int(w * (0.11 + bi * 0.132))
                col = box_cols[(bi + si) % len(box_cols)]
                draw.rounded_rectangle((bx0, sy_px - int(h * 0.068), bx0 + int(w * 0.105), sy_px), radius=6, fill=col, outline=ink, width=3)
                draw.rectangle((bx0 + 10, sy_px - int(h * 0.052), bx0 + int(w * 0.075), sy_px - int(h * 0.036)), fill=(224, 242, 254))
        # Sleek retail checkout counter across midground
        draw.rounded_rectangle((int(w * 0.04), int(h * 0.56), int(w * 0.96), prop_bot), radius=14, fill=_mix(pal["floor"], (15, 23, 42), 0.12), outline=ink, width=4)
        draw.rectangle((int(w * 0.04), int(h * 0.56), int(w * 0.96), int(h * 0.585)), fill=acc)
    elif lid == "dramatic_twist_void":
        # Dramatic deep navy studio void with strong central cone & receding monthly bill sheets
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.50, h * 0.02, w * 0.72, h * 0.80, (125, 211, 252), 34)
        # Faint receding vertical calendar/invoice sheets symbolizing endless recurring bills
        sheet_specs = [(0.12, 0.24, 0.18, 0.18), (0.72, 0.20, 0.18, 0.19), (0.20, 0.36, 0.16, 0.17), (0.64, 0.37, 0.17, 0.17), (0.40, 0.18, 0.20, 0.21)]
        for sx_f, sy_f, sw_f, sh_f in sheet_specs:
            x0, y0 = int(w * sx_f), int(h * sy_f)
            x1, y1 = x0 + int(w * sw_f), y0 + int(h * sh_f)
            draw.rounded_rectangle((x0, y0, x1, y1), radius=10, fill=_mix(pal["top"], (148, 163, 184), 0.16), outline=_mix(pal["top"], acc, 0.32), width=3)
            draw.rectangle((x0, y0, x1, y0 + 18), fill=_mix(pal["top"], (239, 68, 68), 0.38))
            for li in range(3):
                ly = y0 + 38 + li * 26
                if ly < y1 - 14:
                    draw.line((x0 + 16, ly, x1 - 24, ly), fill=_mix(pal["top"], (203, 213, 225), 0.24), width=4)
    elif lid == "mint_smart_calc":
        # Bright pale mint-green & icy white research studio with clean architectural window & soft grid
        draw.rounded_rectangle((int(w * 0.08), int(h * 0.11), int(w * 0.48), int(h * 0.47)), radius=16, fill=(244, 253, 252), outline=(148, 198, 194), width=5)
        draw.line((int(w * 0.28), int(h * 0.11), int(w * 0.28), int(h * 0.47)), fill=(148, 198, 194), width=4)
        draw.line((int(w * 0.08), int(h * 0.29), int(w * 0.48), int(h * 0.29)), fill=(148, 198, 194), width=4)
        # Clean glass whiteboard/drafting frame right side (subtle icy checklist lines, zero gibberish text)
        bx0, by0, bx1, by1 = int(w * 0.56), int(h * 0.16), int(w * 0.92), int(h * 0.44)
        draw.rounded_rectangle((bx0, by0, bx1, by1), radius=14, fill=(240, 253, 250), outline=(45, 212, 191), width=4)
        for ri in range(4):
            ry = by0 + int((by1 - by0) * (0.22 + ri * 0.19))
            draw.ellipse((bx0 + 26, ry - 10, bx0 + 46, ry + 10), fill=(20, 184, 166))
            draw.line((bx0 + 62, ry, bx1 - 30, ry), fill=(153, 218, 210), width=6)
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.28, h * 0.12, w * 0.64, h * 0.72, (255, 255, 255), 55)
    elif lid == "showroom_loop_close":
        # Symmetrical deep-DOF steel-navy showroom closing shot looping seamlessly back to scene_01/02
        for lx in (0.26, 0.50, 0.74):
            draw.rounded_rectangle((int(w * (lx - 0.08)), int(h * 0.09), int(w * (lx + 0.08)), int(h * 0.115)), radius=8, fill=(186, 230, 253))
            if glow_draw:
                _draw_light_cone(glow_draw, w * lx, h * 0.11, w * 0.30, h * 0.76, (125, 211, 252), 24)
        # Symmetrical soft-blurred receding showroom arches & display silhouettes
        for side_x in ((0.06, 0.28), (0.72, 0.94)):
            draw.rounded_rectangle((int(w * side_x[0]), int(h * 0.20), int(w * side_x[1]), prop_bot), radius=18, fill=_mix(pal["top"], (100, 116, 139), 0.18), outline=_mix(pal["top"], acc, 0.28), width=3)
        draw.rounded_rectangle((int(w * 0.34), int(h * 0.24), int(w * 0.66), int(h * 0.56)), radius=20, fill=_mix(pal["top"], acc, 0.14), outline=_mix(pal["top"], acc, 0.36), width=4)
    elif lid == "city_junction_night":
        # Deep navy urban night skyline + sweeping overhead highway overpass bokeh
        for bx_f, bh_f, bw_f in ((0.05, 0.38, 0.14), (0.21, 0.48, 0.16), (0.40, 0.32, 0.14), (0.58, 0.52, 0.17), (0.78, 0.42, 0.18)):
            x0, y0 = int(w * bx_f), int(h * (0.64 - bh_f))
            x1, y1 = x0 + int(w * bw_f), int(h * 0.64)
            draw.rounded_rectangle((x0, y0, x1, y1), radius=8, fill=(14, 28, 48), outline=(28, 52, 82), width=3)
            for ry in range(y0 + 26, y1 - 24, 34):
                for rx in range(x0 + 18, x1 - 22, 28):
                    if (rx + ry) % 3 != 0:
                        draw.rectangle((rx, ry, rx + 12, ry + 14), fill=(125, 211, 252))
        # Sweeping elevated viaduct & traffic bokeh streaks (cyan + muted crimson taillights)
        draw.polygon([(0, int(h * 0.53)), (w, int(h * 0.46)), (w, int(h * 0.52)), (0, int(h * 0.60))], fill=(30, 48, 72), outline=ink, width=3)
        for lx_f, col in ((0.18, (56, 189, 248)), (0.38, (248, 113, 113)), (0.62, (248, 113, 113)), (0.82, (56, 189, 248))):
            ly = int(h * (0.54 - lx_f * 0.06))
            draw.ellipse((int(w * lx_f) - 22, ly - 10, int(w * lx_f) + 22, ly + 10), fill=col)
            if glow_draw:
                glow_draw.ellipse((int(w * lx_f) - 56, ly - 32, int(w * lx_f) + 56, ly + 32), fill=(*col, 48))
    elif lid == "dual_road_overview":
        # Clean cool slate-blue diamond network map showing 2 smooth parallel highway routes (S->A->E and S->B->E)
        gc = _mix(pal["top"], acc, 0.16)
        for gx in range(0, w, max(60, w // 10)):
            draw.line((gx, 0, gx, int(h * 0.78)), fill=gc, width=2)
        for gy in range(0, int(h * 0.78), max(60, h // 16)):
            draw.line((0, gy, w, gy), fill=gc, width=2)
        pts_s = (int(w * 0.50), int(h * 0.55))
        pts_a = (int(w * 0.22), int(h * 0.34))
        pts_b = (int(w * 0.78), int(h * 0.34))
        pts_e = (int(w * 0.50), int(h * 0.14))
        for p1, p2 in ((pts_s, pts_a), (pts_a, pts_e), (pts_s, pts_b), (pts_b, pts_e)):
            draw.line((p1, p2), fill=(30, 58, 78), width=42)
            draw.line((p1, p2), fill=(45, 212, 191), width=6)
        # Moving calm cyan/emerald car dots evenly split on both routes
        for fx, fy in ((0.36, 0.44), (0.36, 0.24), (0.64, 0.44), (0.64, 0.24)):
            cx, cy = int(w * fx), int(h * fy)
            draw.ellipse((cx - 14, cy - 14, cx + 14, cy + 14), fill=(224, 242, 254), outline=ink, width=3)
        for nx, ny in (pts_s, pts_a, pts_b, pts_e):
            draw.ellipse((nx - 24, ny - 24, nx + 24, ny + 24), fill=(16, 185, 129), outline=(224, 242, 254), width=4)
    elif lid == "shortcut_bridge_dawn":
        # Steel-blue urban horizon with gleaming new red-accent cable-stayed shortcut bridge linking A & B
        if glow_draw:
            glow_draw.ellipse((int(w * 0.15), int(h * 0.08), int(w * 0.85), int(h * 0.42)), fill=(56, 189, 248, 36))
        # Distant twin road towers A & B
        for tx in (0.24, 0.76):
            draw.rounded_rectangle((int(w * (tx - 0.04)), int(h * 0.18), int(w * (tx + 0.04)), int(h * 0.56)), radius=8, fill=(51, 82, 108), outline=ink, width=3)
            # Diagonal cable stays
            for dy in (0.21, 0.27, 0.33):
                draw.line((int(w * tx), int(h * dy), int(w * 0.50), int(h * 0.44)), fill=(186, 230, 253), width=3)
        # Bold crimson-cyan new shortcut bridge deck across midground
        draw.rounded_rectangle((int(w * 0.08), int(h * 0.43), int(w * 0.92), int(h * 0.48)), radius=10, fill=(226, 232, 240), outline=ink, width=4)
        draw.rectangle((int(w * 0.08), int(h * 0.465), int(w * 0.92), int(h * 0.48)), fill=(239, 68, 68))
    elif lid == "gridlock_overpass_alert":
        # Deep slate bottleneck overpass jam with stacked cars & dim crimson brake-light wash (zero yellow ring!)
        draw.rounded_rectangle((int(w * 0.06), int(h * 0.14), int(w * 0.94), int(h * 0.46)), radius=14, fill=(18, 28, 44), outline=(45, 62, 84), width=4)
        # Red congested diagonal bottleneck bridge in center
        draw.line((int(w * 0.16), int(h * 0.22), int(w * 0.84), int(h * 0.38)), fill=(239, 68, 68), width=36)
        # Stacked bumper-to-bumper brake-light cars stuck in the bottleneck
        for ci in range(7):
            cx = int(w * (0.18 + ci * 0.105))
            cy = int(h * (0.225 + ci * 0.025))
            draw.rounded_rectangle((cx - 24, cy - 12, cx + 24, cy + 12), radius=7, fill=(71, 85, 105), outline=ink, width=2)
            draw.ellipse((cx - 20, cy - 6, cx - 10, cy + 6), fill=(248, 113, 113))
            draw.ellipse((cx + 10, cy - 6, cx + 20, cy + 6), fill=(248, 113, 113))
        if glow_draw:
            glow_draw.ellipse((int(w * 0.12), int(h * 0.14), int(w * 0.88), int(h * 0.50)), fill=(239, 68, 68, 52))
            glow_draw.ellipse((int(w * 0.32), int(h * 0.22), int(w * 0.68), int(h * 0.40)), fill=(248, 113, 113, 46))
    elif lid == "seoul_stream_night":
        # Cheonggyecheon Seoul inspired cool teal river park replacing elevated highway, framed by city towers
        for bx_f, bh_f in ((0.03, 0.44), (0.18, 0.52), (0.70, 0.50), (0.85, 0.40)):
            x0, y0 = int(w * bx_f), int(h * (0.58 - bh_f))
            draw.rounded_rectangle((x0, y0, x0 + int(w * 0.13), int(h * 0.58)), radius=8, fill=(18, 44, 64), outline=(45, 92, 116), width=3)
        # Lush dark-teal riverbank trees
        for tx_f in (0.16, 0.28, 0.72, 0.84):
            cx = int(w * tx_f)
            draw.ellipse((cx - 48, int(h * 0.44), cx + 48, int(h * 0.55)), fill=(13, 148, 136), outline=ink, width=3)
        # Open calm flowing cyan-teal stream down the center where highway once stood
        draw.polygon([(int(w * 0.34), int(h * 0.42)), (int(w * 0.66), int(h * 0.42)), (int(w * 0.82), int(h * 0.78)), (int(w * 0.18), int(h * 0.78))], fill=(14, 116, 144))
        for ri in range(6):
            ry = int(h * (0.46 + ri * 0.05))
            hw = int(w * (0.10 + ri * 0.02))
            draw.line((int(w * 0.50) - hw, ry, int(w * 0.50) + hw, ry), fill=(153, 246, 228), width=4)
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.50, h * 0.08, w * 0.72, h * 0.74, (94, 234, 212), 28)
    elif lid == "urban_blueprint_lab":
        # Deep navy urban-planning lab with crisp cyan graph network lines on glass drafting wall
        gc = _mix(pal["top"], acc, 0.22)
        for gx in range(int(w * 0.08), int(w * 0.92), max(54, w // 11)):
            draw.line((gx, int(h * 0.12), gx, int(h * 0.62)), fill=gc, width=2)
        for gy in range(int(h * 0.14), int(h * 0.62), max(54, h // 18)):
            draw.line((int(w * 0.08), gy, int(w * 0.92), gy), fill=gc, width=2)
        nodes = [(0.50, 0.16), (0.22, 0.32), (0.78, 0.32), (0.50, 0.48)]
        for a, b in ((0, 1), (0, 2), (1, 3), (2, 3), (1, 2)):
            p1 = (int(w * nodes[a][0]), int(h * nodes[a][1]))
            p2 = (int(w * nodes[b][0]), int(h * nodes[b][1]))
            draw.line((p1, p2), fill=(239, 68, 68) if (a, b) == (1, 2) else acc, width=6)
        for xf, yf in nodes:
            nx, ny = int(w * xf), int(h * yf)
            draw.ellipse((nx - 18, ny - 18, nx + 18, ny + 18), fill=(224, 242, 254), outline=acc, width=4)
    elif lid == "mint_transit_studio":
        # Pale mint-green & icy white smart urban transit planning board
        draw.rounded_rectangle((int(w * 0.08), int(h * 0.11), int(w * 0.48), int(h * 0.45)), radius=16, fill=(244, 253, 252), outline=(148, 198, 194), width=5)
        # Clean stylized route forks inside window frame
        draw.line((int(w * 0.16), int(h * 0.38), int(w * 0.28), int(h * 0.20)), fill=(20, 184, 166), width=8)
        draw.line((int(w * 0.40), int(h * 0.38), int(w * 0.28), int(h * 0.20)), fill=(14, 165, 233), width=8)
        draw.ellipse((int(w * 0.28) - 16, int(h * 0.20) - 16, int(w * 0.28) + 16, int(h * 0.20) + 16), fill=(13, 148, 136))
        bx0, by0, bx1, by1 = int(w * 0.56), int(h * 0.16), int(w * 0.92), int(h * 0.44)
        draw.rounded_rectangle((bx0, by0, bx1, by1), radius=14, fill=(240, 253, 250), outline=(45, 212, 191), width=4)
        for ri in range(3):
            ry = by0 + int((by1 - by0) * (0.26 + ri * 0.24))
            draw.ellipse((bx0 + 26, ry - 11, bx0 + 48, ry + 11), fill=(20, 184, 166))
            draw.line((bx0 + 64, ry, bx1 - 30, ry), fill=(153, 218, 210), width=7)
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.28, h * 0.12, w * 0.64, h * 0.72, (255, 255, 255), 55)
    elif lid == "driver_cabin_loop":
        # Dark blue windshield view looking out at soft bokeh street lights looping back to scene_01
        for lx_f, ly_f, r, col in ((0.18, 0.26, 34, (56, 189, 248)), (0.34, 0.30, 26, (248, 113, 113)), (0.50, 0.22, 42, (125, 211, 252)), (0.68, 0.32, 30, (248, 113, 113)), (0.82, 0.25, 36, (56, 189, 248))):
            cx, cy = int(w * lx_f), int(h * ly_f)
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=_mix(pal["top"], col, 0.45))
            if glow_draw:
                glow_draw.ellipse((cx - r * 2, cy - r * 2, cx + r * 2, cy + r * 2), fill=(*col, 42))
        # Subtle windshield pillar framing left & right edges
        draw.polygon([(0, 0), (int(w * 0.10), 0), (int(w * 0.04), int(h * 0.78)), (0, int(h * 0.78))], fill=(10, 20, 36))
        draw.polygon([(w, 0), (int(w * 0.90), 0), (int(w * 0.96), int(h * 0.78)), (w, int(h * 0.78))], fill=(10, 20, 36))
    elif lid == "hostile_park_bench":
        # Twilight rain-washed park: distant lamppost cones, dark trees, concrete bench with 3 center iron armrests
        for tx_f in (0.14, 0.32, 0.72, 0.88):
            cx = int(w * tx_f)
            draw.rectangle((cx - 14, int(h * 0.36), cx + 14, int(h * 0.64)), fill=(22, 34, 48))
            draw.ellipse((cx - 64, int(h * 0.22), cx + 64, int(h * 0.44)), fill=(20, 56, 68), outline=ink, width=3)
        # Tall cool streetlamp right
        draw.line((int(w * 0.82), int(h * 0.14), int(w * 0.82), prop_bot), fill=(51, 65, 85), width=10)
        draw.rounded_rectangle((int(w * 0.74), int(h * 0.13), int(w * 0.88), int(h * 0.16)), radius=8, fill=(224, 242, 254))
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.80, h * 0.15, w * 0.48, h * 0.76, (186, 230, 253), 30)
        # Iconic concrete bench with hostile center iron divider bars blocking lying down
        bx0, bx1, by0, by1 = int(w * 0.12), int(w * 0.88), int(h * 0.50), int(h * 0.58)
        draw.rounded_rectangle((bx0, by0 - int(h * 0.065), bx1, by0 - 6), radius=8, fill=(71, 85, 105), outline=ink, width=4)
        draw.rounded_rectangle((bx0, by0, bx1, by0 + 26), radius=6, fill=(100, 116, 139), outline=ink, width=4)
        for lx_f in (0.18, 0.82):
            draw.rectangle((int(w * lx_f) - 10, by0 + 26, int(w * lx_f) + 10, by1 + 26), fill=(30, 41, 59))
        # Hostile crimson-accented steel center dividers!
        for dx_f in (0.36, 0.50, 0.64):
            dx = int(w * dx_f)
            draw.rounded_rectangle((dx - 8, by0 - 44, dx + 8, by0 + 10), radius=5, fill=(239, 68, 68), outline=ink, width=3)
    elif lid == "bench_tilt_xray":
        # Deep CAD blueprint studio showing a side cross-section of a 10-degree forward-tilted bench + slide arrows
        gc = _mix(pal["top"], acc, 0.24)
        for gx in range(int(w * 0.08), int(w * 0.92), max(54, w // 11)):
            draw.line((gx, int(h * 0.12), gx, int(h * 0.64)), fill=gc, width=2)
        for gy in range(int(h * 0.14), int(h * 0.64), max(54, h // 18)):
            draw.line((int(w * 0.08), gy, int(w * 0.92), gy), fill=gc, width=2)
        # Side-profile bench tilted aggressively downward to the right
        draw.line((int(w * 0.22), int(h * 0.20), int(w * 0.26), int(h * 0.44)), fill=acc, width=12)
        draw.polygon([(int(w * 0.26), int(h * 0.36)), (int(w * 0.78), int(h * 0.47)), (int(w * 0.76), int(h * 0.51)), (int(w * 0.24), int(h * 0.40))], fill=_mix(pal["top"], acc, 0.25), outline=(224, 242, 254), width=4)
        # Horizontal dashed datum line comparing flat vs tilted
        for dx in range(int(w * 0.26), int(w * 0.80), 28):
            draw.line((dx, int(h * 0.36), dx + 14, int(h * 0.36)), fill=(148, 163, 184), width=3)
        # Crimson force vector arrows pulling downward along the slope
        for k in range(3):
            ax = int(w * (0.40 + k * 0.14))
            ay = int(h * (0.35 + k * 0.03))
            draw.line((ax, ay, ax + 52, ay + 14), fill=(248, 113, 113), width=6)
            draw.polygon([(ax + 64, ay + 18), (ax + 44, ay + 4), (ax + 40, ay + 22)], fill=(248, 113, 113))
    elif lid == "airport_metal_gate":
        # Cold steel-blue airport waiting terminal with glass facade & perforated metal divided bench row
        draw.rounded_rectangle((int(w * 0.06), int(h * 0.12), int(w * 0.94), int(h * 0.48)), radius=14, fill=(38, 72, 98), outline=ink, width=4)
        for mx_f in (0.28, 0.50, 0.72):
            draw.line((int(w * mx_f), int(h * 0.12), int(w * mx_f), int(h * 0.48)), fill=(22, 42, 62), width=6)
        # Ceiling linear light strips
        for lx_f in (0.24, 0.50, 0.76):
            draw.rounded_rectangle((int(w * (lx_f - 0.10)), int(h * 0.08), int(w * (lx_f + 0.10)), int(h * 0.10)), radius=6, fill=(224, 242, 254))
        # Row of cold brushed-steel individual seats separated by BOLD rigid anti-sleep armrests
        draw.line((int(w * 0.10), int(h * 0.58), int(w * 0.90), int(h * 0.58)), fill=(51, 65, 85), width=14)
        for si in range(4):
            sx0 = int(w * (0.115 + si * 0.198))
            sw_seat = int(w * 0.15)
            draw.rounded_rectangle((sx0, int(h * 0.46), sx0 + sw_seat, int(h * 0.56)), radius=10, fill=(148, 163, 184), outline=ink, width=4)
            # Bold vertical rigid armrest divider rising clearly above cushion with crimson top cap
            ax0 = sx0 + sw_seat + 4
            draw.rounded_rectangle((ax0, int(h * 0.43), ax0 + int(w * 0.032), int(h * 0.575)), radius=6, fill=(30, 41, 59), outline=(224, 242, 254), width=2)
            draw.rounded_rectangle((ax0 - 4, int(h * 0.425), ax0 + int(w * 0.036), int(h * 0.45)), radius=4, fill=(239, 68, 68), outline=ink, width=2)
    elif lid == "fastfood_glare_booth":
        # Stark cyan-white fluorescent fast-food interior: glaring ceiling tubes, hard round stools, acoustic speed arcs
        for lx_f in (0.25, 0.50, 0.75):
            draw.rounded_rectangle((int(w * (lx_f - 0.10)), int(h * 0.09), int(w * (lx_f + 0.10)), int(h * 0.12)), radius=8, fill=(240, 253, 255))
            if glow_draw:
                _draw_light_cone(glow_draw, w * lx_f, h * 0.11, w * 0.36, h * 0.76, (224, 242, 254), 40)
        # Subtle radial sound-wave arcs representing loud 130 BPM fast music
        for r in (90, 140, 190):
            draw.arc((int(w * 0.50) - r, int(h * 0.24) - r, int(w * 0.50) + r, int(h * 0.24) + r), 20, 160, fill=(125, 211, 252), width=5)
        # Crisp glossy counter + backless hard round stools
        draw.rounded_rectangle((int(w * 0.10), int(h * 0.48), int(w * 0.90), int(h * 0.515)), radius=8, fill=(224, 242, 254), outline=ink, width=3)
        for sx_f in (0.24, 0.50, 0.76):
            cx = int(w * sx_f)
            draw.line((cx, int(h * 0.56), cx, prop_bot - 10), fill=(71, 85, 105), width=10)
            draw.rounded_rectangle((cx - 46, int(h * 0.54), cx + 46, int(h * 0.568)), radius=8, fill=(239, 68, 68), outline=ink, width=3)
    elif lid == "bank_bollard_plaza":
        # Dark slate marble bank columns + steel anti-loiter bollards + ledge studs
        for cx_f in (0.14, 0.38, 0.62, 0.86):
            cx = int(w * cx_f)
            draw.rectangle((cx - 34, int(h * 0.12), cx + 34, int(h * 0.54)), fill=(42, 58, 76), outline=ink, width=4)
        # Stepped plaza ledge with aggressive anti-skate / anti-sit metal studs
        draw.rectangle((int(w * 0.04), int(h * 0.52), int(w * 0.96), int(h * 0.58)), fill=(71, 85, 105), outline=ink, width=4)
        for st_i in range(9):
            sx = int(w * (0.10 + st_i * 0.10))
            draw.polygon([(sx - 12, int(h * 0.52)), (sx + 12, int(h * 0.52)), (sx, int(h * 0.485))], fill=(248, 113, 113), outline=ink)
        # Heavy steel security bollards across plaza
        for bx_f in (0.22, 0.50, 0.78):
            bx = int(w * bx_f)
            draw.rounded_rectangle((bx - 16, int(h * 0.56), bx + 16, prop_bot), radius=8, fill=(100, 116, 139), outline=ink, width=3)
            draw.rectangle((bx - 16, int(h * 0.585), bx + 16, int(h * 0.60)), fill=acc)
    elif lid == "metro_arch_corridor":
        # Curved teal-navy underground metro tunnel with minimalist leaning rail (NO empty sign box!)
        for r_scale, col in ((0.46, (20, 48, 66)), (0.36, (16, 40, 56)), (0.26, (12, 32, 46))):
            rx, ry = int(w * r_scale), int(h * r_scale * 0.85)
            draw.arc((int(w * 0.50) - rx, int(h * 0.36) - ry, int(w * 0.50) + rx, int(h * 0.64) + ry), 180, 360, fill=col, width=18)
        # Angled stainless steel leaning bar (you can only lean for 2 min, never sit)
        draw.line((int(w * 0.18), int(h * 0.50), int(w * 0.82), int(h * 0.50)), fill=(186, 230, 253), width=16)
        for px_f in (0.22, 0.50, 0.78):
            draw.line((int(w * px_f), int(h * 0.50), int(w * px_f), prop_bot), fill=(100, 116, 139), width=12)
        # Purposeful circular no-sitting prohibition icon (tiny bench + bold red diagonal slash)
        scx, scy, sr = int(w * 0.50), int(h * 0.23), int(w * 0.085)
        draw.ellipse((scx - sr, scy - sr, scx + sr, scy + sr), fill=(14, 34, 52), outline=(239, 68, 68), width=max(6, int(w * 0.014)))
        draw.rectangle((scx - int(sr * 0.52), scy + int(sr * 0.06), scx + int(sr * 0.52), scy + int(sr * 0.24)), fill=(203, 213, 225))
        draw.rectangle((scx - int(sr * 0.44), scy + int(sr * 0.24), scx - int(sr * 0.28), scy + int(sr * 0.46)), fill=(203, 213, 225))
        draw.rectangle((scx + int(sr * 0.28), scy + int(sr * 0.24), scx + int(sr * 0.44), scy + int(sr * 0.46)), fill=(203, 213, 225))
        draw.line((scx - int(sr * 0.64), scy - int(sr * 0.64), scx + int(sr * 0.64), scy + int(sr * 0.64)), fill=(239, 68, 68), width=max(6, int(w * 0.014)))
    elif lid == "drafting_table_light":
        # Crisp icy slate-white architectural studio with drafting desk & hanging T-square/ruler shapes
        gc = (206, 222, 234)
        for gx in range(0, w, max(64, w // 9)):
            draw.line((gx, int(h * 0.08), gx, int(h * 0.78)), fill=gc, width=2)
        for gy in range(int(h * 0.08), int(h * 0.78), max(64, h // 15)):
            draw.line((0, gy, w, gy), fill=gc, width=2)
        # Large icy blue blueprint frame mounted cleanly on upper wall
        draw.rounded_rectangle((int(w * 0.10), int(h * 0.14), int(w * 0.90), int(h * 0.44)), radius=16, fill=(244, 250, 255), outline=(2, 132, 199), width=5)
        draw.line((int(w * 0.20), int(h * 0.34), int(w * 0.80), int(h * 0.24)), fill=(14, 165, 233), width=8)
        draw.line((int(w * 0.20), int(h * 0.34), int(w * 0.80), int(h * 0.34)), fill=(148, 163, 184), width=4)
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.50, h * 0.06, w * 0.72, h * 0.72, (255, 255, 255), 52)
    elif lid == "subway_bench_loop":
        # Symmetrical lonely steel-navy underground platform with converging overhead light bars
        for lx_f in (0.28, 0.50, 0.72):
            draw.rounded_rectangle((int(w * (lx_f - 0.07)), int(h * 0.09), int(w * (lx_f + 0.07)), int(h * 0.115)), radius=6, fill=(186, 230, 253))
            if glow_draw:
                _draw_light_cone(glow_draw, w * lx_f, h * 0.11, w * 0.28, h * 0.78, (125, 211, 252), 26)
        # Receding platform side pillars
        for side_x in ((0.06, 0.18), (0.82, 0.94)):
            draw.rectangle((int(w * side_x[0]), int(h * 0.16), int(w * side_x[1]), prop_bot), fill=(22, 38, 56), outline=ink, width=3)
        # Distant lonely divided bench silhouetted dead center
        draw.rounded_rectangle((int(w * 0.30), int(h * 0.52), int(w * 0.70), int(h * 0.57)), radius=8, fill=(56, 78, 102), outline=ink, width=3)
        draw.rectangle((int(w * 0.49), int(h * 0.49), int(w * 0.51), int(h * 0.56)), fill=(239, 68, 68))
    elif lid == "foley_studio_booth":
        # Midnight navy acoustic foam studio wall + condenser mic on boom arm + pop filter (no yellow ring!)
        foam_c1, foam_c2 = (16, 34, 56), (26, 48, 76)
        cols, rows = 6, 7
        cw_f, ch_f = int(w * 0.13), int(h * 0.068)
        sx0, sy0 = int(w * 0.11), int(h * 0.12)
        for ri in range(rows):
            for ci in range(cols):
                fx = sx0 + ci * cw_f
                fy = sy0 + ri * ch_f
                draw.rounded_rectangle((fx + 4, fy + 4, fx + cw_f - 4, fy + ch_f - 4), radius=6, fill=foam_c1 if (ri + ci) % 2 == 0 else foam_c2, outline=(10, 22, 38), width=2)
        # Overhead studio spotlight cone (cool ice-cyan)
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.50, h * 0.06, w * 0.68, h * 0.76, (125, 211, 252), 34)
        # Boom arm + studio condenser mic + circular pop filter on right-mid
        draw.line((int(w * 0.88), int(h * 0.14), int(w * 0.60), int(h * 0.28)), fill=(71, 85, 105), width=10)
        draw.rounded_rectangle((int(w * 0.56), int(h * 0.26), int(w * 0.64), int(h * 0.39)), radius=18, fill=(51, 65, 85), outline=(186, 230, 253), width=4)
        for gi in range(4):
            gy = int(h * (0.285 + gi * 0.02))
            draw.line((int(w * 0.57), gy, int(w * 0.63), gy), fill=(148, 163, 184), width=3)
        # Dark pop filter disc slightly left of mic
        draw.ellipse((int(w * 0.48), int(h * 0.27), int(w * 0.55), int(h * 0.36)), fill=(15, 23, 42), outline=(125, 211, 252), width=4)
        # Subtle cyan acoustic wave arcs from mic (NOT yellow concentric target rings)
        for r in (48, 86, 124):
            draw.arc((int(w * 0.50) - r, int(h * 0.32) - r, int(w * 0.50) + r, int(h * 0.32) + r), 135, 225, fill=(56, 189, 248), width=5)
    elif lid == "smartphone_camera_macro":
        # Cool steel-blue smartphone back cutout showing silent glass camera lenses + tiny speaker grille
        px0, py0, px1, py1 = int(w * 0.14), int(h * 0.11), int(w * 0.86), int(h * 0.58)
        draw.rounded_rectangle((px0, py0, px1, py1), radius=48, fill=(28, 52, 74), outline=(125, 211, 252), width=5)
        # Raised camera island module
        ix0, iy0, ix1, iy1 = px0 + int(w * 0.06), py0 + int(h * 0.05), px0 + int(w * 0.38), py0 + int(h * 0.25)
        draw.rounded_rectangle((ix0, iy0, ix1, iy1), radius=32, fill=(14, 28, 46), outline=(56, 189, 248), width=4)
        # Twin silent camera lenses (cool cyan/teal reflections)
        for ly_f in (0.31, 0.70):
            lcx = (ix0 + ix1) // 2
            lcy = int(iy0 + (iy1 - iy0) * ly_f)
            lr = int(w * 0.072)
            draw.ellipse((lcx - lr, lcy - lr, lcx + lr, lcy + lr), fill=(8, 16, 30), outline=(100, 116, 139), width=6)
            draw.ellipse((lcx - int(lr * 0.58), lcy - int(lr * 0.58), lcx + int(lr * 0.58), lcy + int(lr * 0.58)), fill=(14, 62, 92), outline=(34, 211, 238), width=3)
            draw.ellipse((lcx - int(lr * 0.26), lcy - int(lr * 0.32), lcx - int(lr * 0.04), lcy - int(lr * 0.10)), fill=(186, 230, 253))
        # Silent flat microchip schematic + cyan waveform arrow toward bottom speaker grille
        cx0, cy0, cx1, cy1 = int(w * 0.54), int(h * 0.21), int(w * 0.78), int(h * 0.36)
        draw.rounded_rectangle((cx0, cy0, cx1, cy1), radius=14, fill=(16, 40, 62), outline=(45, 212, 191), width=4)
        draw.line((cx0 + 22, (cy0 + cy1) // 2, cx1 - 22, (cy0 + cy1) // 2), fill=(52, 211, 153), width=6)
        # Bottom speaker grille holes emitting tiny cool sound bars
        for hi in range(6):
            hx = int(w * (0.28 + hi * 0.088))
            hy = int(h * 0.50)
            draw.ellipse((hx - 11, hy - 11, hx + 11, hy + 11), fill=(8, 16, 30), outline=(34, 211, 238), width=2)
        for wi, wh_bar in enumerate((18, 34, 50, 34, 20)):
            wx = int(w * (0.34 + wi * 0.08))
            wy = int(h * 0.445)
            draw.line((wx, wy - wh_bar, wx, wy), fill=(56, 189, 248), width=6)
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.50, h * 0.08, w * 0.72, h * 0.68, (34, 211, 238), 28)
    elif lid == "japan_metro_shutter":
        # Cool steel-blue commuter train interior with arched windows, grab straps & phone flash sparkle
        for lx_f in (0.26, 0.74):
            draw.rounded_rectangle((int(w * (lx_f - 0.14)), int(h * 0.08), int(w * (lx_f + 0.14)), int(h * 0.105)), radius=6, fill=(224, 242, 254))
        # Large steel train windows with distant cool night skyline slats
        for wx0_f, wx1_f in ((0.06, 0.45), (0.55, 0.94)):
            draw.rounded_rectangle((int(w * wx0_f), int(h * 0.16), int(w * wx1_f), int(h * 0.42)), radius=18, fill=(14, 32, 54), outline=(148, 163, 184), width=5)
            for si in range(3):
                sx = int(w * (wx0_f + 0.08 + si * 0.11))
                draw.rectangle((sx, int(h * 0.24), sx + int(w * 0.06), int(h * 0.415)), fill=(22, 48, 76))
        # Long brushed steel grab bar + dangling hanging commuter straps
        draw.line((int(w * 0.04), int(h * 0.145), int(w * 0.96), int(h * 0.145)), fill=(203, 213, 225), width=8)
        for st_f in (0.18, 0.34, 0.50, 0.66, 0.82):
            sx = int(w * st_f)
            draw.line((sx, int(h * 0.145), sx, int(h * 0.22)), fill=(148, 163, 184), width=4)
            draw.ellipse((sx - 18, int(h * 0.22), sx + 18, int(h * 0.265)), outline=(226, 232, 240), width=5)
        # Cool slate bench seat along lower wall
        draw.rounded_rectangle((int(w * 0.04), int(h * 0.46), int(w * 0.96), int(h * 0.54)), radius=10, fill=(38, 66, 92), outline=ink, width=4)
        draw.rectangle((int(w * 0.04), int(h * 0.54), int(w * 0.96), int(h * 0.59)), fill=(24, 46, 68), outline=ink, width=3)
        # Subtle cyan privacy shield diamond silhouette on center pillar
        pcx, pcy = int(w * 0.50), int(h * 0.29)
        draw.polygon([(pcx, pcy - 34), (pcx + 28, pcy - 18), (pcx + 22, pcy + 18), (pcx, pcy + 36), (pcx - 22, pcy + 18), (pcx - 28, pcy - 18)], fill=(14, 116, 144), outline=(186, 230, 253), width=3)
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.50, h * 0.08, w * 0.78, h * 0.70, (125, 211, 252), 26)
    elif lid == "car_door_acoustic_lab":
        # Dark slate-teal automotive anechoic chamber + car door cross-section + test mic stand
        # Wedge-panel anechoic acoustic grid
        for ri in range(5):
            wy = int(h * (0.12 + ri * 0.09))
            draw.line((0, wy, w, wy), fill=(26, 52, 66), width=3)
        for ci in range(7):
            wx = int(w * (0.08 + ci * 0.14))
            draw.line((wx, int(h * 0.10), wx, int(h * 0.58)), fill=(24, 48, 62), width=3)
        # Sleek metallic car door silhouette angled center-left
        door_pts = [(int(w * 0.16), int(h * 0.54)), (int(w * 0.16), int(h * 0.29)), (int(w * 0.34), int(h * 0.17)), (int(w * 0.72), int(h * 0.17)), (int(w * 0.76), int(h * 0.54))]
        draw.polygon(door_pts, fill=(44, 72, 92), outline=(186, 230, 253), width=5)
        # Door window cutout
        win_pts = [(int(w * 0.21), int(h * 0.29)), (int(w * 0.36), int(h * 0.195)), (int(w * 0.67), int(h * 0.195)), (int(w * 0.70), int(h * 0.29))]
        draw.polygon(win_pts, fill=(14, 34, 52), outline=(56, 189, 248), width=3)
        # Thick rubber seal strip (teal) + metallic handle + heavy hinge bolts
        draw.line((int(w * 0.16), int(h * 0.31), int(w * 0.16), int(h * 0.53)), fill=(45, 212, 191), width=10)
        draw.rounded_rectangle((int(w * 0.56), int(h * 0.35), int(w * 0.67), int(h * 0.375)), radius=6, fill=(224, 242, 254), outline=ink, width=3)
        for hy in (0.36, 0.47):
            draw.rounded_rectangle((int(w * 0.145), int(h * hy), int(w * 0.185), int(h * (hy + 0.03))), radius=4, fill=(239, 68, 68), outline=ink, width=2)
        # Lab decibel mic stand on right pointing at the door latch
        draw.line((int(w * 0.86), int(h * 0.34), int(w * 0.86), prop_bot), fill=(100, 116, 139), width=8)
        draw.line((int(w * 0.86), int(h * 0.34), int(w * 0.78), int(h * 0.34)), fill=(148, 163, 184), width=8)
        draw.ellipse((int(w * 0.755), int(h * 0.325), int(w * 0.79), int(h * 0.355)), fill=(45, 212, 191))
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.46, h * 0.06, w * 0.74, h * 0.70, (45, 212, 191), 28)
    elif lid == "ev_cabin_speaker":
        # Midnight navy futuristic EV dashboard + steering wheel + glowing door speaker emitting engine waves
        # Windshield arc horizon
        draw.polygon([(0, int(h * 0.10)), (w, int(h * 0.10)), (w, int(h * 0.34)), (0, int(h * 0.34))], fill=(12, 28, 48))
        for lx_f, r, col in ((0.20, 26, (56, 189, 248)), (0.50, 32, (125, 211, 252)), (0.80, 26, (45, 212, 191))):
            cx, cy = int(w * lx_f), int(h * 0.24)
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=_mix(pal["top"], col, 0.42))
            if glow_draw:
                glow_draw.ellipse((cx - r * 2, cy - r * 2, cx + r * 2, cy + r * 2), fill=(*col, 38))
        # Sweeping EV dashboard console
        draw.rounded_rectangle((int(w * 0.04), int(h * 0.33), int(w * 0.96), int(h * 0.49)), radius=28, fill=(22, 42, 64), outline=(56, 189, 248), width=4)
        # Wide panoramic center infotainment screen
        draw.rounded_rectangle((int(w * 0.38), int(h * 0.30), int(w * 0.80), int(h * 0.415)), radius=14, fill=(8, 18, 34), outline=(34, 211, 238), width=4)
        # Minimal cyan waveform on screen representing fake V8 roar!
        pts_ev = []
        for wi in range(13):
            wx = int(w * (0.41 + wi * 0.03))
            wy = int(h * (0.358 + (-0.025 if wi % 2 == 0 else 0.025) * (0.4 + 0.6 * math.sin(wi * 0.7))))
            pts_ev.append((wx, wy))
        draw.line(pts_ev, fill=(34, 211, 238), width=5)
        # Steering wheel silhouette on left
        swx, swy, swr = int(w * 0.22), int(h * 0.41), int(w * 0.095)
        draw.ellipse((swx - swr, swy - swr, swx + swr, swy + swr), outline=(100, 116, 139), width=14)
        draw.ellipse((swx - 24, swy - 24, swx + 24, swy + 24), fill=(30, 41, 59), outline=(148, 163, 184), width=3)
        # Prominent glowing door speaker emitting cool acoustic arcs (NOT yellow ring!)
        spx, spy, spr = int(w * 0.84), int(h * 0.49), int(w * 0.068)
        draw.ellipse((spx - spr, spy - spr, spx + spr, spy + spr), fill=(15, 23, 42), outline=(45, 212, 191), width=5)
        draw.ellipse((spx - spr // 2, spy - spr // 2, spx + spr // 2, spy + spr // 2), fill=(34, 211, 238))
        for r in (spr + 26, spr + 56, spr + 86):
            draw.arc((spx - r, spy - r, spx + r, spy + r), 125, 235, fill=(56, 189, 248), width=5)
    elif lid == "audio_mixer_desk":
        # Cool slate-blue sound engineering studio: illuminated dB meter wall + angled fader console
        # Back wall LED peak meter columns (cyan / emerald / crimson peaks)
        mx0, my0, mx1, my1 = int(w * 0.08), int(h * 0.13), int(w * 0.92), int(h * 0.42)
        draw.rounded_rectangle((mx0, my0, mx1, my1), radius=20, fill=(10, 22, 38), outline=(56, 189, 248), width=4)
        heights = (0.35, 0.62, 0.82, 0.54, 0.90, 0.72, 0.48, 0.78, 0.60, 0.42)
        bar_n = len(heights)
        bw_m = (mx1 - mx0 - 60) / bar_n
        for bi, hf in enumerate(heights):
            bx = mx0 + 30 + bi * bw_m + 6
            segs = max(2, int(hf * 9))
            for si in range(segs):
                sy1 = my1 - 24 - si * 28
                sy0 = sy1 - 20
                col = (16, 185, 129) if si < 5 else ((56, 189, 248) if si < 7 else (239, 68, 68))
                draw.rounded_rectangle((bx, sy0, bx + bw_m - 12, sy1), radius=4, fill=col)
        # Angled fader mixer console below meters
        draw.polygon([(int(w * 0.06), int(h * 0.47)), (int(w * 0.94), int(h * 0.47)), (int(w * 0.98), int(h * 0.62)), (int(w * 0.02), int(h * 0.62))], fill=(30, 52, 74), outline=(148, 163, 184), width=4)
        knob_pos = (0.28, 0.65, 0.44, 0.78, 0.35, 0.58, 0.72)
        for fi, kf in enumerate(knob_pos):
            fx = int(w * (0.14 + fi * 0.12))
            draw.line((fx, int(h * 0.49), fx, int(h * 0.60)), fill=(8, 16, 30), width=8)
            ky = int(h * (0.50 + kf * 0.09))
            draw.rounded_rectangle((fx - 18, ky - 10, fx + 18, ky + 10), radius=4, fill=(224, 242, 254), outline=ink, width=3)
    elif lid == "sound_library_archive":
        # Bright icy slate-white modern sound lab shelves (tape reels, vinyl discs & labeled sound cassettes)
        for ri in range(3):
            ry = int(h * (0.26 + ri * 0.14))
            draw.rounded_rectangle((int(w * 0.08), ry, int(w * 0.92), ry + 18), radius=6, fill=(148, 174, 190), outline=(92, 118, 134), width=2)
        # Row 1: Classic magnetic tape reels
        for rx_f in (0.24, 0.50, 0.76):
            rx, ry, rr = int(w * rx_f), int(h * 0.205), int(w * 0.072)
            draw.ellipse((rx - rr, ry - rr, rx + rr, ry + rr), fill=(244, 250, 253), outline=(14, 116, 144), width=5)
            draw.ellipse((rx - 20, ry - 20, rx + 20, ry + 20), fill=(14, 165, 233))
            for a_deg in (0, 120, 240):
                ar = math.radians(a_deg)
                hx, hy = int(rx + math.cos(ar) * rr * 0.58), int(ry + math.sin(ar) * rr * 0.58)
                draw.ellipse((hx - 10, hy - 10, hx + 10, hy + 10), fill=(180, 206, 222))
        # Row 2: Crisp cool-colored vinyl sleeve spines
        spine_cols = ((14, 165, 233), (20, 184, 166), (56, 189, 248), (15, 118, 110), (2, 132, 199), (100, 116, 139))
        for si, scol in enumerate(spine_cols):
            sx = int(w * (0.14 + si * 0.12))
            draw.rounded_rectangle((sx, int(h * 0.295), sx + int(w * 0.095), int(h * 0.40)), radius=8, fill=scol, outline=(244, 250, 253), width=3)
        # Row 3: Minimal cassette sound-bank boxes
        for ci in range(4):
            cx = int(w * (0.14 + ci * 0.19))
            draw.rounded_rectangle((cx, int(h * 0.445), cx + int(w * 0.15), int(h * 0.54)), radius=10, fill=(224, 242, 254), outline=(14, 116, 144), width=4)
            draw.ellipse((cx + 28, int(h * 0.48), cx + 52, int(h * 0.505)), fill=(14, 165, 233))
            draw.ellipse((cx + int(w * 0.15) - 52, int(h * 0.48), cx + int(w * 0.15) - 28, int(h * 0.505)), fill=(14, 165, 233))
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.50, h * 0.05, w * 0.78, h * 0.72, (255, 255, 255), 54)
    elif lid == "foley_mic_loop":
        # Symmetrical moody midnight-navy recording studio silhouette with cool rim-lit condenser mic (loops smoothly to scene_01)
        if glow_draw:
            _draw_light_cone(glow_draw, w * 0.50, h * 0.06, w * 0.56, h * 0.78, (56, 189, 248), 38)
        # Flanking acoustic baffle panels for strong symmetry
        for sx0_f, sx1_f in ((0.06, 0.22), (0.78, 0.94)):
            draw.rounded_rectangle((int(w * sx0_f), int(h * 0.14), int(w * sx1_f), int(h * 0.62)), radius=14, fill=(18, 36, 58), outline=(34, 211, 238), width=3)
            for li in range(6):
                ly = int(h * (0.19 + li * 0.07))
                draw.line((int(w * (sx0_f + 0.03)), ly, int(w * (sx1_f - 0.03)), ly), fill=(30, 58, 86), width=4)
        # Symmetrical centered hanging condenser mic rim-lit in crisp cyan
        draw.line((int(w * 0.50), 0, int(w * 0.50), int(h * 0.19)), fill=(71, 85, 105), width=8)
        draw.rounded_rectangle((int(w * 0.44), int(h * 0.19), int(w * 0.56), int(h * 0.34)), radius=28, fill=(20, 34, 52), outline=(125, 211, 252), width=5)
        for gi in range(4):
            gy = int(h * (0.22 + gi * 0.025))
            draw.line((int(w * 0.46), gy, int(w * 0.54), gy), fill=(56, 189, 248), width=3)
    else:  # city_park
        for i in range(5):
            tx = int(w * (0.10 + i * 0.20)) + shift_x // 2
            tr = int(w * (0.11 + (i % 2) * 0.02))
            draw.rectangle((tx - 16, horizon - int(h * 0.22), tx + 16, horizon), fill=(64, 52, 48))
            draw.ellipse((tx - tr, horizon - int(h * 0.34), tx + tr, horizon - int(h * 0.16)), fill=_mix(acc, (22, 101, 52), 0.45), outline=ink, width=4)


def render_location_bg(
    location_id: str,
    view: str = "wide",
    lighting: str = "cool_studio",
    width: int = CANVAS_WIDTH,
    height: int = CANVAS_HEIGHT,
    *,
    blur_radius: float = 4.0,
) -> Image.Image:
    """Render a full-bleed 3-layer 2D background aligned to ground_level_ratio=0.79 (0 letterbox)."""
    spec = LOCATIONS_BY_ID[resolve_episode_location(location_id)]
    v = view if view in VIEWS_6 else "wide"
    lt = lighting if lighting in LIGHTINGS_3 else "cool_studio"
    pal = _lighting_palette(spec, lt)

    # Layer 1: Atmosphere gradient + directional glow overlay
    img = _gradient_canvas(width, height, pal["top"], pal["bot"])
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)

    # Layer 2: Storytelling props (moderate DOF blur keeps silhouettes recognizable in 0.5s)
    bg_layer = img.copy()
    bd = ImageDraw.Draw(bg_layer)
    _draw_motif(bd, spec, v, pal, width, height, glow_draw=gd)
    eff_blur = min(float(blur_radius), 2.4) if blur_radius > 0 else 0.0
    if eff_blur > 0:
        bg_layer = bg_layer.filter(ImageFilter.GaussianBlur(radius=eff_blur))

    # Layer 3: Ground plane aligned to GROUND_LEVEL_RATIO_FULLBODY (baseboard molding + AO shadow + subtle perspective)
    from stickman_layout import GROUND_LEVEL_RATIO_FULLBODY
    horizon = int(height * (GROUND_LEVEL_RATIO_FULLBODY if v != "top_down" else 0.72))
    draw = ImageDraw.Draw(bg_layer)
    if v != "top_down":
        # Clean baseboard molding above floor line
        bb_top = max(0, horizon - max(8, int(height * 0.011)))
        draw.rectangle((0, bb_top, width, horizon), fill=_mix(pal["top"], pal["floor"], 0.60))
        draw.rectangle((0, horizon, width, height), fill=pal["floor"])
        draw.line((0, horizon, width, horizon), fill=_mix(pal["floor"], pal["accent"], 0.42), width=max(3, height // 380))
        # Subtle ambient occlusion contact strip directly under baseboard
        ao_h = max(12, int(height * 0.028))
        for step_i in range(ao_h):
            t = 1.0 - step_i / float(ao_h)
            c = _mix(pal["floor"], (8, 14, 24), 0.34 * t)
            draw.line((0, horizon + 2 + step_i, width, horizon + 2 + step_i), fill=c, width=1)
        if spec.id == "city_street":
            # Soft calm night asphalt with subtle center lane dash (no distracting bright crosswalk bars)
            draw.line((0, horizon + int(height * 0.08), width, horizon + int(height * 0.08)), fill=_mix(pal["floor"], (148, 163, 184), 0.16), width=3)
        else:
            line_c = _mix(pal["floor"], (15, 23, 42), 0.28)
            for i in range(-2, 10):
                tx = int(width * i / 7.0)
                bx = int(width * 0.5 + (tx - width * 0.5) * 2.1)
                draw.line((tx, horizon + 4, bx, height), fill=line_c, width=2)

    acc = pal["accent"]
    # Keep soft ambient glow ellipses safely inside frame edges (prevents clipped square glow at corners)
    gd.ellipse((int(width * 0.04), int(height * 0.08), int(width * 0.62), int(height * 0.48)),
               fill=(acc[0], acc[1], acc[2], 18))
    if spec.id != "city_street":
        gd.ellipse((int(width * 0.38), int(height * 0.24), int(width * 0.94), int(height * 0.62)),
                   fill=(acc[0], acc[1], acc[2], 14))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=max(18, int(min(width, height) * 0.045))))
    return Image.alpha_composite(bg_layer.convert("RGBA"), glow).convert("RGB")


def cached_location_png(
    folder: Path,
    location_id: str,
    view: str = "wide",
    lighting: str = "cool_studio",
    width: int = CANVAS_WIDTH,
    height: int = CANVAS_HEIGHT,
    *,
    blur_radius: float = 4.0,
) -> Path:
    """Save and reuse procedural location PNG by deterministic SHA-256 filename."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    key = f"loc2d-v2|{location_id}|{view}|{lighting}|{width}x{height}|b{blur_radius}"
    name = f"loc_{location_id}_{hashlib.sha256(key.encode()).hexdigest()[:12]}.png"
    target = folder / name
    if not target.is_file():
        img = render_location_bg(location_id, view, lighting, width, height, blur_radius=blur_radius)
        img.save(target, "PNG")
    return target
