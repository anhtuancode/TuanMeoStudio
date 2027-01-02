"""Generate a renderer-compatible Vietnamese cinematic storyboard via a 3-phase pipeline:
Step A (Vietnamese Script Writer) -> Step A.5 (Critic Gate) -> Step B (Storyboard Director).
"""
import argparse
import http.client
import json
import re
import urllib.error
from pathlib import Path

from phase2_common import (
    ROOT,
    STRING,
    STRINGS,
    MOTIONS,
    TRANSITIONS,
    HttpJsonError,
    object_schema,
    gemini_json,
    get_script_critic_models,
    get_script_writer_models,
    get_storyboard_models,
    seed,
    safe_name,
    atomic_json,
    digest,
)
from edit_styles import DEFAULT_EDIT_STYLE, EDIT_STYLE_IDS, apply_anti_monotony_motions, normalize_counter_badge_spec
from director_skill_router import (
    DEFAULT_DIRECTOR_SKILL,
    HOOK_TYPES,
    LAYOUT_TYPES,
    MAX_INFOGRAPHIC_SLIDES,
    build_director_router_prompt_block,
    enforce_infographic_slide_limit,
    director_catalog,
    DIRECTOR_SKILLS,
    load_director_skills,
    load_recent_projects_from_db,
    normalize_layout_type,
    select_director_skill,
)
from style_analyzer import validate_style
from stickman_archetypes import ARCHETYPES, resolve_archetype

BGM_MODES = ("normal", "build_tension", "comedy_silence")
SFX_CUE_TYPES = ("entry", "beat")

PROFILE = object_schema({key: STRING for key in ("id", "appearance", "hair", "outfit", "proportions")})
PROFILE["properties"]["name"] = STRING
PROFILE["properties"]["accessories"] = STRING
PROFILE["properties"]["role"] = STRING

STORY_BLUEPRINT = object_schema(
    {
        "archetype": STRING,
        "hook_paradox": STRING,
        "core_visual_metaphor": STRING,
        "twist_payoff": STRING,
        "loop_bridge_check": STRING,
    }
)

COUNTER_BADGE = object_schema(
    {
        "label": STRING,
        "start_value": {"type": "integer"},
        "end_value": {"type": "integer"},
        "suffix": STRING,
    }
)

SFX_CUE = object_schema(
    {
        "type": {"type": "string", "enum": list(SFX_CUE_TYPES)},
        "sfx": STRING,
        "anchor_word": STRING,
    }
)

# Clean scene schema (diagram_type, diagram_items, scene_style removed to avoid FSA state explosion)
SCENE = object_schema(
    {
        "id": STRING,
        "phase": STRING,
        "narration": STRING,
        "character_ids": STRINGS,
        "image_prompt": STRING,
        "motion": STRING,
        "transition": STRING,
        "highlight_words": STRINGS,
    }
)
SCENE["properties"]["subtitle_text"] = STRING
SCENE["properties"]["counter_badge"] = COUNTER_BADGE
SCENE["properties"]["location_key"] = STRING
SCENE["properties"]["cast_ids"] = STRINGS
SCENE["properties"]["required_props"] = STRINGS
SCENE["properties"]["visual_action"] = STRING
SCENE["properties"]["is_hero_candidate"] = {"type": "boolean"}
SCENE["properties"]["video_prompt"] = STRING
SCENE["properties"]["animate"] = {"type": "boolean"}
SCENE["properties"]["hero_reason"] = STRING
SCENE["properties"]["sfx"] = STRING
SCENE["properties"]["sfx_cues"] = {"type": "array", "items": SFX_CUE}
SCENE["properties"]["pause_after_ms"] = {"type": "integer"}
SCENE["properties"]["bgm_mode"] = {"type": "string", "enum": list(BGM_MODES)}
SCENE["properties"]["reaction_icon"] = STRING

SCHEMA = object_schema(
    {
        "story_blueprint": STORY_BLUEPRINT,
        "title": STRING,
        "character_profiles": {"type": "array", "items": PROFILE},
        "scenes": {"type": "array", "items": SCENE},
    }
)

LOCATION_BIBLE_ITEM = object_schema(
    {
        "id": STRING,
        "name": STRING,
        "environment": STRING,
        "lighting": STRING,
        "palette_notes": STRING,
    }
)
STICKMAN_CAST_ITEM = object_schema(
    {
        "id": STRING,
        "character_archetype": {"type": "string", "enum": list(ARCHETYPES)},
        "outfit_type": STRING,
        "outfit_color": STRING,
        "headgear": STRING,
        "facial_hair": STRING,
    }
)
STICKMAN_OVERLAY_ITEM = object_schema(
    {
        "character_id": STRING,
        "expression": STRING,
        "pose": STRING,
        "position": STRING,
        "facing": STRING,
        "prop": STRING,
    }
)
STICKMAN_OVERLAY_ITEM["properties"]["opening_pose"] = STRING
STICKMAN_SCENE = {
    **SCENE,
    "properties": {
        **SCENE["properties"],
        "location_id": STRING,
        "shot_type": STRING,
        "ground_level_ratio": {"type": "number"},
        "scene_mood_light": STRING,
        "camera_angle": STRING,
        "stickman_overlay": {"type": "array", "items": STICKMAN_OVERLAY_ITEM},
    },
    "required": [*SCENE["required"], "shot_type", "scene_mood_light", "stickman_overlay"],
}
STICKMAN_SCHEMA = object_schema(
    {
        "story_blueprint": STORY_BLUEPRINT,
        "title": STRING,
        "character_profiles": {"type": "array", "items": PROFILE},
        "location_bible": {"type": "array", "items": LOCATION_BIBLE_ITEM},
        "stickman_cast": {"type": "array", "items": STICKMAN_CAST_ITEM},
        "scenes": {"type": "array", "items": STICKMAN_SCENE},
    }
)

# --- 3-PHASE SCHEMAS ---
# Step A: story_blueprint MUST appear BEFORE scenes in property order.
STEP_A_SCENE = object_schema(
    {
        "id": STRING,
        "phase": STRING,
        "narration": STRING,
        "subtitle_text": STRING,
        "highlight_words": STRINGS,
        "location_key": STRING,
        "cast_ids": STRINGS,
        "required_props": STRINGS,
        "visual_action": STRING,
        "is_hero_candidate": {"type": "boolean"},
        "pause_after_ms": {"type": "integer"},
        "bgm_mode": {"type": "string", "enum": list(BGM_MODES)},
        "sfx_cues": {"type": "array", "items": SFX_CUE},
    }
)
STEP_A_SCENE["properties"]["active_speaker_id"] = STRING
STEP_A_SCENE["properties"]["counter_badge"] = COUNTER_BADGE

CONTENT_ANALYSIS = object_schema(
    {
        "core_angle": STRING,
        "twist_point": STRING,
        "retention_plan": STRING,
        "cta_strategy": STRING,
    }
)

STEP_A_SCHEMA = object_schema(
    {
        "angle_options": {"type": "array", "items": object_schema({
            "angle": STRING, "audience": STRING, "payoff": STRING, "reason": STRING,
            "score": {"type": "integer"},
        })},
        "edit_style": {"type": "string", "enum": list(EDIT_STYLE_IDS)},
        "director_skill": {"type": "string", "enum": list(director_catalog().keys())},
        "hook_type": {"type": "string", "enum": list(HOOK_TYPES)},
        "flow_hook_prompt": STRING,
        "story_blueprint": STORY_BLUEPRINT,
        "content_analysis": CONTENT_ANALYSIS,
        "hook_candidates": STRINGS,
        "title": STRING,
        "scenes": {"type": "array", "items": STEP_A_SCENE},
    }
)

CRITIC_SCHEMA = object_schema(
    {
        "passed": {"type": "boolean"},
        "issues": STRINGS,
    }
)

STEP_B_LEGACY_SCENE = object_schema(
    {
        "id": STRING,
        "character_ids": STRINGS,
        "image_prompt": STRING,
        "video_prompt": STRING,
        "motion": STRING,
        "transition": STRING,
        "sfx": STRING,
    }
)
STEP_B_LEGACY_SCENE["properties"]["animate"] = {"type": "boolean"}
STEP_B_LEGACY_SCENE["properties"]["hero_reason"] = STRING
STEP_B_LEGACY_SCENE["properties"]["reaction_icon"] = STRING
STEP_B_LEGACY_SCENE["properties"]["style_override"] = STRING
STEP_B_LEGACY_SCENE["properties"]["layout_type"] = STRING
STEP_B_LEGACY_SCENE["properties"]["skill_override"] = STRING

STEP_B_LEGACY_SCHEMA = object_schema(
    {
        "character_profiles": {"type": "array", "items": PROFILE},
        "scenes": {"type": "array", "items": STEP_B_LEGACY_SCENE},
    }
)

STEP_B_STICKMAN_SCENE = object_schema(
    {
        "id": STRING,
        "character_ids": STRINGS,
        "location_id": STRING,
        "shot_type": STRING,
        "camera_angle": STRING,
        "scene_mood_light": STRING,
        "stickman_overlay": {"type": "array", "items": STICKMAN_OVERLAY_ITEM},
        "image_prompt": STRING,
        "video_prompt": STRING,
        "motion": STRING,
        "transition": STRING,
        "sfx": STRING,
    }
)
STEP_B_STICKMAN_SCENE["properties"]["active_speaker_id"] = STRING
STEP_B_STICKMAN_SCENE["properties"]["ground_level_ratio"] = {"type": "number"}
STEP_B_STICKMAN_SCENE["properties"]["animate"] = {"type": "boolean"}
STEP_B_STICKMAN_SCENE["properties"]["hero_reason"] = STRING
STEP_B_STICKMAN_SCENE["properties"]["reaction_icon"] = STRING
STEP_B_STICKMAN_SCENE["properties"]["style_override"] = STRING
STEP_B_STICKMAN_SCENE["properties"]["layout_type"] = STRING
STEP_B_STICKMAN_SCENE["properties"]["skill_override"] = STRING
STEP_B_STICKMAN_SCENE["properties"]["board_title"] = STRING
STEP_B_STICKMAN_SCENE["properties"]["board_diagram"] = STRINGS
STEP_B_STICKMAN_SCENE["properties"]["board_bullets"] = STRINGS
STEP_B_STICKMAN_SCENE["properties"]["reuse_bg_from"] = STRING

STEP_B_STICKMAN_SCHEMA = object_schema(
    {
        "character_profiles": {"type": "array", "items": PROFILE},
        "location_bible": {"type": "array", "items": LOCATION_BIBLE_ITEM},
        "stickman_cast": {"type": "array", "items": STICKMAN_CAST_ITEM},
        "scenes": {"type": "array", "items": STEP_B_STICKMAN_SCENE},
    }
)

# --- PROMPTS & CONSTANTS ---
STEP_A_SYSTEM_INSTRUCTION = """Bạn là Biên kịch Trưởng của kênh YouTube Shorts "Người Que Giải Mã" (giải mã tâm lý đời thường, chuyện thật lách luật/lịch sử và bí mật công nghệ).
Phong cách: 60% thông minh, bất ngờ, sắc bén + 40% hài hước đời thường, gần gũi. Xưng hô tự nhiên ("bạn"), tuyệt đối không viết kiểu tóm tắt báo chí, không giáo điều, không lan man.

LUẬT SẮT BẮT BUỘC:
1. HOOK 1.5 GIÂY ĐẦU: Cấm tuyệt đối mở đầu bằng "Năm XXXX", "Xin chào", "Bạn có biết", "Hôm nay", "Sự thật là", "Trong video này". Phải ném người xem thẳng vào Nghịch lý / Con số sốc / Tình huống nhột đồng cảm gắt.
2. NHỊP NÉN-XẢ: Ưu tiên câu ngắn, đối lập, hỏi-đáp dứt khoát ("Cái giá? Ba mươi ngày!", "Kẹt một chỗ: làm sao bóc kịp?").
3. ẨN DỤ TRỰC QUAN: Phần rising_tension bắt buộc có ít nhất 1 cảnh biến cơ chế trừu tượng thành hình ảnh hài hước cụ thể (ví dụ: người que trong não giật cầu dao tắt micro, máy đánh bạc thả viên dopamine, chiếc đèn sân khấu chỉ rọi một người).
4. TÁCH RẠCH RÒI NARRATION VÀ SUBTITLE:
   - narration: Thuần chữ tiếng Việt cho TTS đọc trơn tru. Cấm chữ số Ả Rập và ký hiệu (viết "mười hai nghìn hộp", "hai lăm xu", "chín chín phần trăm", "ba nghìn đô").
   - subtitle_text: Chữ in gọn hiển thị màn hình điện thoại, ưu tiên con số nổi bật ("12.000 HỘP", "25 XU", "99%"). Dùng dấu "|" để chia cụm 2-4 chữ có nghĩa, cấm chặt đôi từ ghép.
   - highlight_words: 1-2 cụm đắt giá nhất, phải nằm NGUYÊN VĂN bên trong subtitle_text.
5. KHỚP 1-1 THOẠI VÀ HÌNH: Trường visual_action, location_key, cast_ids và required_props (tối đa 2 đạo cụ) phải minh họa ĐÚNG thứ narration đang nói. Không để nhân vật cầm 2 vật giống nhau trên 2 tay.
6. VÒNG LẶP HOÀN HẢO (LOOP): Ghép scene cuối (loop_ending) + scene đầu (hook) phải thành 1 câu tiếng Việt tự nhiên, đúng ngữ pháp. Đặt pause_after_ms >= 350 cho cảnh cuối.
7. ĐIỀU KHIỂN ÂM THANH & PHONG CÁCH DỰNG (AI DIRECTOR): Chỉ dùng bgm_mode = "comedy_silence" tại đúng 1 cảnh cú lật hài nhất (khi nhân vật sụp vai/bất lực/tím mặt). Dùng counter_badge khi cảnh có mốc thời gian, con số nhảy vọt hoặc số thứ tự sự thật. Chọn edit_style phù hợp nhất trong 5 phong cách: comedy_fast | mystery_thriller | science_explainer | debunk_shock | story_emotional."""

STEP_A_FEW_SHOT_EXAMPLES = """[3 MẪU FEW-SHOT TIẾNG VIỆT]
MẪU 1 (archetype: "true_story_twist" — Chuyện thật lách luật):
- Hook: "Anh kỹ sư mua sạch mười hai nghìn hộp bánh để bay miễn phí cả đời!" | Subtitle: "MUA SẠCH | 12.000 HỘP BÁNH | BAY MIỄN PHÍ!"
- Rising Tension (nhịp ngắn + số): "Mỗi hộp chỉ hai lăm xu — rẻ hơn mua vé thật cả chục lần!" | Subtitle: "CHỈ 25 XU | RẺ HƠN CHỤC LẦN!"
- Twist (cú lật + comedy_silence): "Sếp hãng bay tím mặt bất lực, nhưng chịu thua vì anh chơi đúng luật." | bgm_mode: "comedy_silence"
- Loop Ending: "Lần tới thấy khuyến mãi nhớ bấm máy tính nhé — như huyền thoại về..." (nối mượt về: "Anh kỹ sư mua sạch...")

MẪU 2 (archetype: "psychology_relatable" — Tâm lý đời thường):
- Hook: "Sao lúc cãi nhau thì đứng hình, mà vào phòng tắm lại nói như luật sư?" | Subtitle: "CÃI NHAU ĐỨNG HÌNH | VÀO TẮM THÀNH LUẬT SƯ?"
- Rising Tension (ẩn dụ trực quan): "Khi bị công kích bất ngờ, não lập tức giật cầu dao cắt điện khu ngôn ngữ!" | visual_action: "Người que nhỏ trong phòng điều khiển não hoảng loạn kéo cần gạt cầu dao làm tia lửa điện xẹt ra"
- Twist (cú lật hài + comedy_silence): "Tiếc là dợt xong bài phản biện cực gắt, thì cuộc cãi nhau đã qua mất rồi." | visual_action: "Người que hùng hồn chỉ chai dầu gội rồi khựng lại xụ vai trước phòng tắm trống"
- Loop Ending: "Lần sau lỡ đứng hình thì cứ bình tĩnh, chứ đừng thắc mắc..." (nối mượt về: "Sao lúc cãi nhau...")

MẪU 3 (archetype: "everyday_secret" — Bí mật công nghệ / đồ vật):
- Hook: "Chín chín phần trăm rồi mà đứng im cả năm phút — thanh tải này đang lừa bạn?" | Subtitle: "KẸT 99% | THANH TẢI ĐANG LỪA BẠN?"
- Rising Tension (ẩn dụ trực quan): "Sau màn hình, nhân viên dữ liệu chạy vèo lên chín chín rồi đâm sầm vào cánh cửa kiểm lỗi!" | visual_action: "Người que xanh lá ôm thùng dữ liệu chạy nước rút trên băng chuyền rồi tông thẳng cánh cửa sắt có ổ khóa"
- Twist: "Con số đó chỉ là lời nói dối dịu dàng để bạn đỡ sốt ruột rút nguồn giữa chừng."
- Loop Ending: "Lần tới thấy kẹt ở vạch cuối, khoan hẵng đập máy — dù vẫn tức vì..." (nối mượt về: "Chín chín phần trăm...")"""

DEFAULT_RENDER_MODE = "sprite_overlay"

EMPTY_SCENE_NO_CHARS_TAIL = (
    "EMPTY SCENE WITHOUT CHARACTERS. Strictly NO people, NO stickmen, NO characters, NO faces, NO hands, "
    "NO silhouettes anywhere in the frame. Strictly no text, no letters, no numbers, no rubber stamp lettering, "
    "no hex codes, no logos, no watermarks."
)

LOCKED_MASCOT_DESC = (
    "2D flat hand-drawn white stickman with thick crisp black outlines, completely bald smooth round white head "
    "with strictly zero hair strands, head resting directly on the hoodie with no visible neck, "
    "simple black round-framed glasses, solid bright orange pullover hoodie with plain fabric "
    "(zero text or codes), black pants."
)

INTEGRATED_MASCOT_DESC = (
    "2D flat hand-drawn white stickman with thick crisp black outlines, completely bald smooth round white head "
    "with strictly zero hair strands, head resting directly on the hoodie with no visible neck, "
    "simple black round-framed glasses, solid bright orange pullover hoodie with plain fabric and front pocket "
    "(zero text or codes), black pants, interacting naturally with the 3D environment with matching directional rim lighting "
    "and grounded floor shadow."
)

NO_TEXT_TAIL = "Strictly no text, no letters, no numbers, no rubber stamp lettering, no signs, no hex codes, no logos, no watermarks."
SHORT_NO_TEXT_TAIL = "Strictly no text, no letters, no rubber stamp lettering, no signs, no hex codes, no watermarks."

HEX_COLOR_MAP: dict[str, str] = {
    "#F97316": "bright orange",
    "#0F172A": "deep navy",
    "#EAB308": "golden yellow",
    "#38BDF8": "bright cyan",
    "#DC2626": "bright red",
    "#22C55E": "bright green",
    "#0EA5E9": "bright sky blue",
    "#14B8A6": "bright teal",
    "#FFFFFF": "pure white",
}
_HEX_TOKEN_RE = re.compile(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b")
_FORBIDDEN_NARRATION_RE = re.compile(r"[0-9$%¢]")
_FORBIDDEN_HOOK_RE = re.compile(
    r"^\s*(?:năm\s+(?:\d{4}|một\s+nghìn|hai\s+nghìn)|xin\s+chào|bạn\s+có\s+biết|có\s+bao\s+giờ\s+bạn|hôm\s+nay|sự\s+thật\s+là|trong\s+video\s+này)\b",
    re.IGNORECASE,
)

BG_HARD_EMPTY_TAIL = (
    "EMPTY SCENE WITHOUT CHARACTERS. Strictly NO people, NO stickmen, NO characters, NO faces, NO hands, "
    "NO silhouettes. Strictly no text, no letters, no numbers, no signage writing, no rubber stamp lettering, "
    "no hex codes, no logos, no watermarks."
)
_PROMPT_LEAK_RE = re.compile(
    r"\b(?:orange|cam|hoodie|stickman|stickmen|stick\s+figure|glasses|kính|character|characters|person|people|face|faces|hand|hands|silhouette|silhouettes|neon\s+pink)\b",
    re.IGNORECASE,
)


def sanitize_bg_image_prompt(prompt: str, *, max_len: int | None = None) -> str:
    """Prompt-Leakage Sanitizer for BG_IMAGE_PROMPT (sprite_overlay).

    Removes #HEX codes and leaked character/outfit tokens (orange/cam/hoodie/stickman/glasses/etc.)
    and ALWAYS appends the hard empty-scene + no-text tail.
    """
    cleaned = _sanitize_visual_prompt(prompt, require_no_text_tail=False)
    cleaned = _PROMPT_LEAK_RE.sub("", cleaned)
    cleaned = re.sub(r"\s*,\s*(?=[,.;])", "", cleaned)
    cleaned = re.sub(r"\(\s*\)", "", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,.;")
    if max_len and len(cleaned) + len(BG_HARD_EMPTY_TAIL) + 2 > max_len:
        budget = max(0, max_len - len(BG_HARD_EMPTY_TAIL) - 2)
        cleaned = cleaned[:budget].rstrip(" ,.;")
    return f"{cleaned}. {BG_HARD_EMPTY_TAIL}" if cleaned else BG_HARD_EMPTY_TAIL


def is_grammatical_loop(last_narration: str, first_narration: str) -> bool:
    """Verify scenes[-1].narration + ' ' + scenes[0].narration forms a clean, non-stuttering Vietnamese loop."""
    tail = str(last_narration or "").strip()
    head = str(first_narration or "").strip()
    if not tail or not head:
        return False
    tail_low = re.sub(r"[\s.…]+$", "", tail.casefold())
    head_low = re.sub(r"^[\s.…]+", "", head.casefold())
    if not tail_low or not head_low:
        return False
    # Reject repeated question words across seam ("vì sao ... vì sao", "tại sao ... tại sao")
    for qword in ("vì sao", "tại sao"):
        if tail_low.endswith(qword) or (qword in tail_low.split()[-3:] and head_low.startswith(qword)):
            return False
    tail_words = re.findall(r"\w+", tail_low)
    head_words = re.findall(r"\w+", head_low)
    if not tail_words or not head_words or tail_words[-1] == head_words[0]:
        return False
    # Reject dangling conjunctions ending in punctuation-free stubs of <= 1 word
    if len(tail_words) < 3:
        return False
    return True


def fallback_close_sentence(last_narration: str) -> str:
    """Convert a broken loop fragment into a complete standalone Vietnamese closing sentence."""
    cleaned = re.sub(r"(?:,\s*|\s+—\s*|\s+)(?:đúng\s+kiểu|và|nên|vì\s+sao|tại\s+sao|mà|rồi|để)[\s.…]*$", "", str(last_narration or "").strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"[\s.,;…—-]+$", "", cleaned).strip()
    return f"{cleaned}." if cleaned else "Đó chính là sự thật bạn cần nhớ."


def _sanitize_visual_prompt(prompt: str, *, require_no_text_tail: bool = True, max_len: int | None = None) -> str:
    """Replace hex color codes with natural English color names and ensure anti-text tail."""
    raw = str(prompt or "").strip()
    if not raw:
        return ""

    def _replace_hex(match: re.Match[str]) -> str:
        code = match.group(1).upper()
        if len(code) == 3:
            code = "".join(ch * 2 for ch in code)
        return HEX_COLOR_MAP.get(f"#{code}", "")

    cleaned = _HEX_TOKEN_RE.sub(_replace_hex, raw)
    # Clean dangling punctuation/spaces created when unknown hex codes are stripped
    cleaned = re.sub(r"\(\s*\)", "", cleaned)
    cleaned = re.sub(r",\s*(?=[,.;])", "", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    cleaned = re.sub(r"\s+([,.;:])", r"\1", cleaned)

    if require_no_text_tail:
        low = cleaned.lower()
        has_tail = "no hex codes" in low and "no text" in low and "no watermark" in low
        if not has_tail:
            tail = SHORT_NO_TEXT_TAIL
            if max_len and len(cleaned) + len(tail) + 2 > max_len:
                budget = max(0, max_len - len(tail) - 2)
                cleaned = cleaned[:budget].rstrip(" ,.;")
            cleaned = f"{cleaned.rstrip('. ')}. {tail}" if cleaned else tail
    elif max_len and len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rstrip(" ,.;")
    return cleaned


def is_stickman_composite_style(style: dict | None, style_name: str = "") -> bool:
    if style_name == "stickman_2d_on_3d":
        return True
    s = style or {}
    visual = s.get("visual_style") if isinstance(s.get("visual_style"), dict) else {}
    return s.get("composite_mode") == "stickman_2d_over_3d_bg" or visual.get("composite_mode") == "stickman_2d_over_3d_bg"


DEFAULT_VI_VOICE = "vieneu:Hải Đăng"
DEFAULT_VI_RATE = "+12%"
MAX_NARRATION_WORDS = 24

VERTICAL_FLOW_PREFIX = (
    "Generate a strictly vertical 9:16 portrait video (aspect ratio 9:16, DO NOT switch to 16:9 landscape). "
    "Animate directly from the uploaded image as the exact first frame, keeping all characters fully inside the vertical frame. "
)


def ensure_vertical_flow_prompt(vp: str) -> str:
    """Ensure every Google Flow video_prompt locks vertical 9:16 portrait and exact first frame."""
    cleaned = str(vp or "").strip()
    if not cleaned:
        return ""
    lower = cleaned.lower()
    if "9:16" in lower and "first frame" in lower:
        return cleaned
    return VERTICAL_FLOW_PREFIX + cleaned


def word_budget_for_duration(duration: int) -> tuple[int, int, int]:
    """Return (min_target, max_target, hard_max) Vietnamese words/scene tuned for vieneu:Thiện Minh (+12%)."""
    if duration <= 35:
        return (13, 17, 19)
    if duration <= 50:
        return (15, 18, 22)
    return (17, 20, 24)


def scene_plan_for_duration(duration: int) -> tuple[int, int, int, list[str]]:
    """Return (scene_count, total_min_words, total_max_words, beat_plan) for 30s/45s/60s Shorts."""
    if duration <= 35:
        return (
            8,
            115,
            150,
            ["hook", "setup", "setup", "rising_tension", "rising_tension", "twist", "twist", "loop_ending"],
        )
    if duration <= 50:
        return (
            10,
            155,
            180,
            [
                "hook",
                "setup",
                "setup",
                "rising_tension",
                "rising_tension",
                "rising_tension",
                "twist",
                "twist",
                "twist",
                "loop_ending",
            ],
        )
    return (
        12,
        225,
        250,
        [
            "hook",
            "setup",
            "setup",
            "rising_tension",
            "rising_tension",
            "rising_tension",
            "rising_tension",
            "twist",
            "twist",
            "twist",
            "twist",
            "loop_ending",
        ],
    )


LEGACY_PHASES = {"hook_horror", "tension", "twist", "flashback"}
CINEMATIC_BEATS = {"hook", "setup", "rising_tension", "twist", "loop_ending"}
ALLOWED_PHASES = LEGACY_PHASES | CINEMATIC_BEATS

BEAT_TO_AUDIO_PHASE = {
    "hook": "hook_horror",
    "hook_horror": "hook_horror",
    "setup": "tension",
    "rising_tension": "tension",
    "tension": "tension",
    "twist": "twist",
    "loop_ending": "twist",
    "flashback": "flashback",
}

MOTION_CAMERA_TEXT = {
    "zoom_in": "slow cinematic push-in close-up camera move",
    "zoom_out": "smooth pull-back wide reveal camera move",
    "pan_left": "gentle horizontal tracking pan left",
    "pan_right": "gentle horizontal tracking pan right",
    "shake": "subtle handheld suspense tremor camera",
    "static": "locked tripod framing with natural subtle breathing motion",
}


def _character_desc(name: str, profile: dict) -> str:
    parts = [profile[k].strip() for k in ("appearance", "hair", "outfit", "proportions") if str(profile.get(k) or "").strip()]
    if str(profile.get("accessories") or "").strip():
        parts.append(f"accessories: {profile['accessories'].strip()}")
    label = str(profile.get("name") or name).strip()
    return f"{label} ({name}): " + "; ".join(parts)


def _palette_text(palette: list) -> str:
    names: list[str] = []
    for item in palette or []:
        cleaned = _sanitize_visual_prompt(str(item or ""), require_no_text_tail=False)
        if cleaned and cleaned not in names:
            names.append(cleaned)
    return ", ".join(names)


def locked_prompt(style, profiles, scene, location_bible=None, render_mode: str | None = None):
    visual = style["visual_style"]
    pal_str = _palette_text(visual.get("palette") or [])
    eff_mode = str(render_mode or scene.get("render_mode") or style.get("render_mode") or "").strip().lower()
    if eff_mode == "integrated_ai":
        scene_desc = _sanitize_visual_prompt(str(scene.get("image_prompt") or ""), require_no_text_tail=False).rstrip(".")
        parts = []
        cast_ids = scene.get("cast_ids") if isinstance(scene.get("cast_ids"), list) else scene.get("character_ids") or []
        has_mascot = "nguoi_que_giai_ma" in cast_ids
        if has_mascot and "bright orange pullover hoodie" not in scene_desc.lower():
            parts.append(f"Main character: {INTEGRATED_MASCOT_DESC}")
        if scene_desc:
            parts.append(scene_desc + ".")
        parts.append(f"Vertical 9:16 portrait composition, crisp directional lighting, palette: {pal_str}.")
        return _sanitize_visual_prompt(" ".join(parts), require_no_text_tail=True, max_len=2048)

    if is_stickman_composite_style(style):
        from stickman_compositor import enforce_stickman_bg_prompt

        prefix = str(visual.get("style_prefix") or style.get("style_prefix") or "").strip()
        scene_desc = sanitize_bg_image_prompt(str(scene.get("image_prompt") or "")).replace(BG_HARD_EMPTY_TAIL, "").strip(" .")
        if len(scene_desc) > 420:
            scene_desc = scene_desc[:420].rsplit(" ", 1)[0].rstrip(" ,.;")
        parts = []
        if prefix:
            parts.append(prefix.rstrip(".") + ".")
        if scene_desc:
            parts.append(f"Scene: {scene_desc}.")
        parts.append(f"Lighting: {visual['lighting']}; palette: {pal_str}.")
        neg = str(visual.get("negative_prompt") or "").strip()
        if neg:
            parts.append(f"Avoid: {neg}.")
        enforced = enforce_stickman_bg_prompt(
            scene,
            location_bible=location_bible,
            prompt_override=" ".join(parts),
        )
        cleaned = _sanitize_visual_prompt(enforced, require_no_text_tail=False, max_len=2048)
        if "empty scene without characters" not in cleaned.lower():
            tail = EMPTY_SCENE_NO_CHARS_TAIL
            if len(cleaned) + len(tail) + 2 > 2048:
                cleaned = cleaned[: max(0, 2048 - len(tail) - 2)].rstrip(" ,.;")
            cleaned = f"{cleaned.rstrip('. ')}. {tail}"
        return cleaned

    characters = [_character_desc(name, profiles[name]) for name in scene["character_ids"]]
    prefix = str(visual.get("style_prefix") or style.get("style_prefix") or "").strip()
    suffix = str(visual.get("style_suffix") or style.get("style_suffix") or "").strip()
    if prefix or suffix:
        is_2d_stickman = "2d" in prefix.lower() and "stick-figure" in prefix.lower()
        char_label = "Locked 2D characters:" if is_2d_stickman else "Locked characters:"
        parts = []
        if prefix:
            parts.append(prefix.rstrip(".") + ".")
        parts.append(f"Lighting: {visual['lighting']}; palette: {', '.join(visual['palette'])}.")
        parts.append(f"{char_label} {' | '.join(characters) or 'none'}.")
        parts.append(f"Scene: {scene['image_prompt'].rstrip('.')}.")
        if suffix:
            parts.append(suffix.rstrip(".") + ".")
        parts.append(f"Avoid: {visual['negative_prompt']}.")
        return " ".join(parts)
    return (
        f"Style: {visual['graphics']}; lighting: {visual['lighting']}; palette: {', '.join(visual['palette'])}. "
        f"Locked characters: {' | '.join(characters) or 'none'}. "
        f"Scene: {scene['image_prompt']}. "
        "vertical 9:16 aspect ratio, portrait composition, keep important subjects in central safe crop, "
        "crisp 3D render, blank glowing abstract interface on any screen or tablet, "
        "strictly no text, no letters, no words, no numbers, no logos, no watermark. "
        f"Avoid: {visual['negative_prompt']}."
    )


def default_video_prompt(scene: dict, profiles: dict, style: dict | None = None) -> str:
    cam = MOTION_CAMERA_TEXT.get(scene.get("motion") or "zoom_in", "slow cinematic push-in")
    chars = ", ".join(str(profiles[cid].get("name") or cid) for cid in scene.get("character_ids") or [] if cid in profiles)
    action = _sanitize_visual_prompt(str(scene.get("image_prompt") or ""), require_no_text_tail=False).rstrip(".")
    actor_clause = f"featuring {chars}, " if chars else ""
    video_rules = str((style or {}).get("video_prompt_rules") or "").strip()
    if video_rules:
        style_prefix = str(((style or {}).get("visual_style") or {}).get("style_prefix") or (style or {}).get("style_prefix") or "").lower()
        anim_label = (
            "mixed-media 2D-on-3D animation"
            if is_stickman_composite_style(style) or ("2d" in style_prefix and "stick-figure" in style_prefix)
            else "stylized 3D CGI animation"
        )
        return _sanitize_visual_prompt(
            f"Vertical 9:16 {anim_label}, {actor_clause}{action}. "
            f"Camera: {cam}. {video_rules.rstrip('.')}. No text, no watermark.",
            require_no_text_tail=False,
        )
    return _sanitize_visual_prompt(
        f"Vertical 9:16 cinematic 3D animation, {actor_clause}{action}. "
        f"Camera: {cam}. Natural character motion, subtle ambient particles and lighting flicker, "
        "smooth physics, no text, no watermark.",
        require_no_text_tail=False,
    )


def _select_hero_indices(scenes: list[dict], motion_mode: str) -> dict[int, str]:
    """Return {scene_index: hero_reason_vi} prioritizing hook, rising_tension metaphor, and twist beats."""
    n = len(scenes)
    if motion_mode == "full_motion":
        reasons: dict[int, str] = {}
        for idx, sc in enumerate(scenes):
            beat = sc.get("beat") or sc.get("phase") or ""
            if idx == 0 or beat in {"hook", "hook_horror"}:
                reasons[idx] = "Mở đầu hút mắt"
            elif beat == "twist":
                reasons[idx] = "Cú lật Twist"
            elif beat == "loop_ending" or idx == n - 1:
                reasons[idx] = "Kết lặp ấn tượng"
            elif idx >= max(1, n // 2) and beat in {"rising_tension", "tension"}:
                reasons[idx] = "Cao trào"
            else:
                reasons[idx] = "Chuyển động toàn cảnh"
        return reasons

    def _reason_for(idx: int, sc: dict) -> str:
        beat = sc.get("beat") or sc.get("phase") or ""
        custom = str(sc.get("hero_reason") or "").strip()
        if custom:
            return custom
        if idx == 0 or beat in {"hook", "hook_horror"}:
            return "Mở đầu hút mắt"
        if beat == "twist":
            return "Cú lật Twist"
        if beat == "loop_ending" or idx == n - 1:
            return "Kết lặp ấn tượng"
        return "Cao trào"

    # Hybrid mode: select 3-4 hero scenes prioritizing is_hero_candidate / animate flags:
    # scene_01 (hook) -> rising_tension metaphor -> 1-2 twist scenes -> loop_ending
    chosen: dict[int, str] = {}

    def _is_flagged(sc: dict) -> bool:
        return sc.get("is_hero_candidate") is True or sc.get("animate") is True

    hook_cands = [i for i, s in enumerate(scenes) if (i == 0 or (s.get("beat") or s.get("phase")) in {"hook", "hook_horror"}) and _is_flagged(s)]
    rt_cands = [i for i, s in enumerate(scenes) if (s.get("beat") or s.get("phase")) in {"rising_tension", "tension"} and _is_flagged(s)]
    twist_cands = [i for i, s in enumerate(scenes) if (s.get("beat") or s.get("phase")) == "twist" and _is_flagged(s)]
    other_cands = [i for i, s in enumerate(scenes) if _is_flagged(s) and i not in hook_cands + rt_cands + twist_cands]

    for idx in (*hook_cands[:1], *rt_cands[:1], *twist_cands[:2], *other_cands):
        if len(chosen) >= 4:
            break
        if idx not in chosen:
            chosen[idx] = _reason_for(idx, scenes[idx])

    # Fallback slots if fewer than 3 scenes were flagged
    priority_slots = [
        (0, "Mở đầu hút mắt"),
        (next((i for i, s in enumerate(scenes) if (s.get("beat") or s.get("phase")) == "rising_tension"), max(1, n // 2)), "Cao trào"),
        (next((i for i, s in enumerate(scenes) if (s.get("beat") or s.get("phase")) == "twist"), max(1, n - 2)), "Cú lật Twist"),
        (n - 1, "Kết lặp ấn tượng"),
    ]
    for idx, reason in priority_slots:
        if len(chosen) >= 4:
            break
        if idx not in chosen and 0 <= idx < n:
            chosen[idx] = reason
            if len(chosen) >= 3 and idx == priority_slots[-1][0]:
                break

    if len(chosen) < 3:
        for idx in range(n):
            if idx not in chosen:
                chosen[idx] = "Cao trào"
            if len(chosen) >= 3:
                break
    return chosen


def _norm_subtitle_match_key(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").replace("|", " ")).strip().lower()


def _normalize_highlight_words(raw_highlights, subtitle_text: str) -> list[str]:
    sub_key = _norm_subtitle_match_key(subtitle_text)
    if not sub_key:
        return []
    kept: list[str] = []
    if isinstance(raw_highlights, list):
        for hw in raw_highlights:
            if not isinstance(hw, str):
                continue
            cleaned = hw.strip()
            hw_key = _norm_subtitle_match_key(cleaned)
            if hw_key and hw_key in sub_key and cleaned not in kept:
                kept.append(cleaned)
            if len(kept) >= 3:
                break
    if not kept:
        from hook_linter import auto_pick_highlight

        kept = auto_pick_highlight(subtitle_text)
    return kept


def _normalize_counter_badge(raw) -> dict | None:
    return normalize_counter_badge_spec(raw)


def _normalize_sfx_cues(raw) -> list[dict]:
    if not isinstance(raw, list):
        return []
    cues: list[dict] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        sfx_name = str(item.get("sfx") or "").strip()
        if not sfx_name:
            continue
        ctype = str(item.get("type") or "entry").strip().lower()
        if ctype not in SFX_CUE_TYPES:
            ctype = "entry"
        cues.append(
            {
                "type": ctype,
                "sfx": sfx_name,
                "anchor_word": str(item.get("anchor_word") or "").strip(),
                **({"offset_sec": item["offset_sec"]} if item.get("offset_sec") is not None else {}),
                **({"volume": item["volume"]} if item.get("volume") is not None else {}),
            }
        )
        if len(cues) >= 2:
            break
    return cues


def normalize(data, style, style_name, lang="vi", duration=45, motion_mode: str = "hybrid", render_mode: str | None = None):
    if lang != "vi":
        raise ValueError("Phiên bản thuần Việt chỉ hỗ trợ Tiếng Việt ('vi'). Nhánh tiếng Anh ('en') đã được gỡ bỏ.")
    if motion_mode not in {"hybrid", "full_motion"}:
        raise ValueError("motion_mode must be 'hybrid' or 'full_motion'")
    if not isinstance(data, dict) or not isinstance(data.get("title"), str) or not data["title"].strip():
        raise ValueError("Missing title")
    # Preserve explicit render_mode or data['render_mode']; default to legacy sprite_overlay ONLY when absent for backward compat.
    eff_render_mode = str(render_mode or data.get("render_mode") or "").strip().lower()
    if eff_render_mode not in {"integrated_ai", "sprite_overlay"}:
        eff_render_mode = ""
    is_integrated = eff_render_mode == "integrated_ai"

    profiles = {}
    raw_profiles = data.get("character_profiles")
    if not isinstance(raw_profiles, list) or not raw_profiles:
        raise ValueError("character_profiles must be a nonempty array")
    for profile in raw_profiles:
        if not isinstance(profile, dict) or any(
            not isinstance(profile.get(k), str) or not profile[k].strip() for k in ("id", "appearance", "hair", "outfit", "proportions")
        ):
            raise ValueError("Incomplete character profile")
        name = safe_name(profile["id"])
        if name in profiles:
            raise ValueError(f"Duplicate character {name}")
        profiles[name] = {**profile, "locked": True, "seed": seed(profile)}

    is_stickman = is_stickman_composite_style(style, style_name)
    mascot = style.get("brand_mascot") if is_stickman and isinstance(style.get("brand_mascot"), dict) else None
    mascot_id = safe_name(mascot["id"]) if mascot else ""
    if mascot:
        base = {k: v for k, v in mascot.items() if k not in ("outfit_type", "outfit_color", "headgear")}
        profiles = {
            mascot_id: {**base, "id": mascot_id, "locked": True, "seed": seed(base)},
            **{k: v for k, v in profiles.items() if k != mascot_id},
        }

    scenes = data.get("scenes")
    max_allowed_scenes = 13 if duration > 50 else 12
    if not isinstance(scenes, list) or not 8 <= len(scenes) <= max_allowed_scenes:
        raise ValueError(f"Expected 8–{max_allowed_scenes} scenes")

    normalized_locations: list[dict] = []
    if is_stickman:
        raw_locs = data.get("location_bible")
        if isinstance(raw_locs, list):
            for li, loc in enumerate(raw_locs):
                if not isinstance(loc, dict):
                    continue
                normalized_locations.append(
                    {
                        "id": str(loc.get("id") or f"loc_{li + 1}").strip(),
                        "name": str(loc.get("name") or f"Location {li + 1}").strip(),
                        "environment": str(loc.get("environment") or "").strip(),
                        "lighting": str(loc.get("lighting") or "").strip(),
                        "palette_notes": str(loc.get("palette_notes") or "").strip(),
                    }
                )

    from stickman_compositor import SCENE_MOOD_LIGHTS, SHOT_TYPES

    _, _, hard_max_words = word_budget_for_duration(duration)
    prepped: list[dict] = []
    for i, scene in enumerate(scenes, 1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {i} must be an object")
        for key in ("id", "phase", "narration", "image_prompt", "motion", "transition"):
            if not isinstance(scene.get(key), str) or not scene[key].strip():
                raise ValueError(f"Scene {i} missing {key}")
        if scene["id"] != f"scene_{i:02d}":
            raise ValueError(f"Scene {i} has wrong id")
        raw_phase = scene["phase"].strip()
        if raw_phase not in ALLOWED_PHASES:
            raise ValueError(f"Scene {i} invalid phase")
        if scene["motion"] not in MOTIONS or scene["transition"] not in TRANSITIONS:
            raise ValueError(f"Scene {i} invalid motion or transition")
        ids = scene.get("character_ids")
        if not isinstance(ids, list) or any(not isinstance(x, str) or x not in profiles for x in ids):
            raise ValueError(f"Scene {i} unknown character")
        raw_highlights = scene.get("highlight_words")
        if not isinstance(raw_highlights, list) or any(not isinstance(x, str) for x in raw_highlights):
            raise ValueError(f"Scene {i} invalid highlight_words")
        word_count = len([w for w in scene["narration"].strip().split() if w])
        reject_max_words = hard_max_words + 4
        if word_count > reject_max_words:
            raise ValueError(f"Scene {i} narration has {word_count} words; keep <= {reject_max_words} words for tight Shorts pacing")
        if word_count > hard_max_words:
            print(f"[WARN] Scene {i} narration has {word_count} words (target <= {hard_max_words}); keeping draft for user review.", flush=True)

        subtitle_text = str(scene.get("subtitle_text") or "").strip() or scene["narration"].strip()
        highlight_words = _normalize_highlight_words(raw_highlights, subtitle_text)

        audio_phase = BEAT_TO_AUDIO_PHASE.get(raw_phase, "tension")
        scene_for_prompt = dict(scene)
        stickman_meta: dict = {}
        if is_stickman:
            raw_ov = scene.get("stickman_overlay")
            raw_shot = str(scene.get("shot_type") or "").strip().lower()
            if raw_shot in SHOT_TYPES:
                shot_type = raw_shot
            elif isinstance(raw_ov, list) and len(raw_ov) == 0:
                shot_type = "macro_object_only"
            else:
                shot_type = "medium_scene"

            raw_mood = str(scene.get("scene_mood_light") or "").strip().lower()
            if raw_mood in SCENE_MOOD_LIGHTS:
                scene_mood_light = raw_mood
            elif raw_phase in {"twist", "loop_ending"}:
                scene_mood_light = "dramatic_dusk"
            else:
                scene_mood_light = "daylight"

            # Single ground_level_ratio clamp [0.78, 0.81] BEFORE building prompts or coordinates
            default_ground = 0.79 if shot_type == "wide_world" else 0.80
            raw_ground = scene.get("ground_level_ratio")
            try:
                ground_val = float(raw_ground) if raw_ground is not None else default_ground
            except (TypeError, ValueError):
                ground_val = default_ground
            ground_level_ratio = round(max(0.78, min(0.81, ground_val)), 3)

            loc_id = str(scene.get("location_id") or scene.get("location_key") or "").strip()
            stickman_meta = {
                "shot_type": shot_type,
                "scene_mood_light": scene_mood_light,
                "ground_level_ratio": ground_level_ratio,
                **({"location_id": loc_id} if loc_id else {}),
            }
            scene_for_prompt.update(stickman_meta)
            # Hard post-check: macro_object_only MUST never carry any stickman overlay
            if shot_type == "macro_object_only":
                scene_for_prompt["stickman_overlay"] = []

        prompt = locked_prompt(
            style,
            profiles,
            scene_for_prompt,
            location_bible=normalized_locations or None,
            render_mode=eff_render_mode or None,
        )
        if len(prompt) > 2048:
            raise ValueError(f"Scene {i} combined image prompt exceeds 2048 characters; shorten descriptions")

        raw_vp = str(scene.get("video_prompt") or "").strip()
        video_prompt = ensure_vertical_flow_prompt(
            _sanitize_visual_prompt(
                raw_vp if raw_vp else default_video_prompt(scene, profiles, style=style),
                require_no_text_tail=False,
            )
        )
        raw_bgm = str(scene.get("bgm_mode") or "normal").strip().lower()
        bgm_mode = raw_bgm if raw_bgm in BGM_MODES else "normal"
        sfx_cues = _normalize_sfx_cues(scene.get("sfx_cues"))
        raw_sfx = str(scene.get("sfx") or "").strip()
        if not raw_sfx or raw_sfx.lower() == "none":
            entry = next((cue for cue in sfx_cues if cue["type"] == "entry" and "offset_sec" not in cue), None)
            if entry:
                raw_sfx = entry["sfx"]

        prepped.append(
            {
                **scene,
                **stickman_meta,
                "beat": raw_phase,
                "phase": audio_phase,
                "subtitle_text": subtitle_text,
                "highlight_words": highlight_words,
                "counter_badge": _normalize_counter_badge(scene.get("counter_badge")),
                "location_key": str(scene.get("location_key") or stickman_meta.get("location_id") or "").strip(),
                "cast_ids": (
                    []
                    if stickman_meta.get("shot_type") == "macro_object_only"
                    else [str(x).strip() for x in (scene.get("cast_ids") if isinstance(scene.get("cast_ids"), list) else ids) if str(x).strip()]
                ),
                "required_props": [str(x).strip() for x in (scene.get("required_props") or []) if str(x).strip()][:2],
                "visual_action": str(scene.get("visual_action") or "").strip(),
                "is_hero_candidate": bool(scene.get("is_hero_candidate", scene.get("animate") is True)),
                "bgm_mode": bgm_mode,
                "sfx_cues": sfx_cues,
                **({"sfx": raw_sfx} if raw_sfx else {}),
                "image_prompt": prompt,
                "video_prompt": video_prompt,
                "image_prompt_context": {
                    "description": (
                        _sanitize_visual_prompt(scene["image_prompt"], require_no_text_tail=False)
                        if is_stickman
                        else scene["image_prompt"]
                    ),
                    "visual_style": style["visual_style"],
                    "original_prompt_hash": digest(prompt),
                },
            }
        )

    hero_map = _select_hero_indices(prepped, motion_mode)
    from style_presets import DEFAULT_STYLE_PRESETS

    crowd_ids = {c.get("id") for c in data.get("stickman_cast") or []
                 if isinstance(c, dict) and c.get("character_archetype") == "crowd_npc"}
    valid_icons = {"none", "question", "exclamation", "bulb", "bolt", "cross", "check"}
    output = []
    for idx, sc in enumerate(prepped):
        is_hero = idx in hero_map
        sc["animate"] = is_hero
        sc["hero_reason"] = hero_map.get(idx, "")
        existing_visual = sc.get("visual") if isinstance(sc.get("visual"), dict) else {}
        sc["visual"] = {
            **existing_visual,
            "mode": "i2v" if is_hero else "camera",
            "motion_prompt": sc["video_prompt"],
        }
        if sc.get("pause_after_ms") is not None:
            try:
                sc["pause_after_ms"] = max(0, min(800, int(sc["pause_after_ms"])))
            except (TypeError, ValueError):
                sc["pause_after_ms"] = 0
        if sc.get("reaction_icon") is not None:
            ri = str(sc.get("reaction_icon") or "none").strip().lower()
            sc["reaction_icon"] = ri if ri in valid_icons else "none"
        # Backward-compat handling for scene_style AFTER LLM call (removed from schema)
        raw_scene_style = str(sc.get("scene_style") or "").strip()
        if is_stickman and raw_scene_style == "whiteboard_sketch":
            raw_scene_style = ""
            sc["scene_style"] = style_name
        if raw_scene_style:
            style_file = ROOT / "styles" / f"{raw_scene_style}.json"
            if raw_scene_style in DEFAULT_STYLE_PRESETS or style_file.is_file():
                sc["scene_style"] = raw_scene_style
                if raw_scene_style != style_name and raw_scene_style != "whiteboard_sketch":
                    alt_style = (
                        json.loads(style_file.read_text(encoding="utf-8-sig"))
                        if style_file.is_file()
                        else DEFAULT_STYLE_PRESETS[raw_scene_style]
                    )
                    alt_prompt = locked_prompt(alt_style, profiles, {**sc, "image_prompt": sc["image_prompt_context"]["description"]})
                    if len(alt_prompt) <= 2048:
                        sc["image_prompt"] = alt_prompt
                        sc["image_prompt_context"] = {
                            "description": sc["image_prompt_context"]["description"],
                            "visual_style": alt_style["visual_style"],
                            "original_prompt_hash": digest(alt_prompt),
                        }
            else:
                sc.pop("scene_style", None)
        # Guard: disallow tilted/airborne faceplant poses from normal grounded scenes
        if is_stickman:
            from stickman_compositor import resolve_prop_name, resolve_pose_name

            if sc.get("shot_type") == "macro_object_only":
                sc["stickman_overlay"] = []
            else:
                raw_ov = sc.get("stickman_overlay")
                if isinstance(raw_ov, list):
                    crowd = [o for o in raw_ov if isinstance(o, dict) and o.get("character_id") in crowd_ids]
                    leads = [o for o in raw_ov if isinstance(o, dict) and o not in crowd]
                    for actor in leads + crowd:
                        for key, resolve, default in (("pose", resolve_pose_name, "standing"), ("prop", resolve_prop_name, "none")):
                            value = actor.get(key)
                            if value and resolve(value) == default and value != default:
                                sc.setdefault("visual_warnings", []).append(f"Chưa hỗ trợ {value}. Chọn góc cận hoặc đổi tư thế, đạo cụ.")
                    sc["stickman_overlay"] = [
                        {
                            "character_id": str(o.get("character_id") or o.get("id") or ""),
                            "expression": str(o.get("expression") or "neutral"),
                            **({"opening_pose": o["opening_pose"]} if o.get("opening_pose") else {}),
                            "pose": resolve_pose_name(o.get("pose")),
                            "position": str(o.get("position") or "center"),
                            "facing": str(o.get("facing") or "right"),
                            "prop": resolve_prop_name(o.get("prop")),
                            **({"scale": float(o["scale"])} if o.get("scale") else {}),
                        }
                        for o in leads[:2] + crowd[:1]
                    ]
                    # Prevent duplicate bulb (hand-held bulb + floating bulb reaction_icon together)
                    if sc.get("reaction_icon") == "bulb" and any(o.get("prop") == "bulb" for o in sc["stickman_overlay"]):
                        sc["reaction_icon"] = "none"
                else:
                    cids = [str(x) for x in (sc.get("character_ids") or [])][:2]
                    pos_list = ["center"] if len(cids) == 1 else ["left", "right"]
                    sc["stickman_overlay"] = [
                        {
                            "character_id": cid,
                            "expression": "neutral",
                            "pose": "standing",
                            "position": pos_list[ci],
                            "facing": "right" if pos_list[ci] == "left" else ("left" if pos_list[ci] == "right" else "front"),
                            "scale": 0.86 if len(cids) == 1 else 0.74,
                        }
                        for ci, cid in enumerate(cids)
                    ]
        output.append(sc)

    # Anti-monotony guardrails ($0)
    if is_stickman:
        # 1) Ensure at least 2 distinct location_id values when location_bible has >= 2 entries
        if len(normalized_locations) >= 2:
            distinct_locs = {str(sc.get("location_id") or "").strip() for sc in output if str(sc.get("location_id") or "").strip()}
            if len(distinct_locs) < 2:
                alt_loc_id = next(
                    (loc["id"] for loc in normalized_locations if loc["id"] not in distinct_locs),
                    normalized_locations[1]["id"],
                )
                pivot_idx = next(
                    (i for i, sc in enumerate(output) if sc.get("beat") in {"twist", "rising_tension"}),
                    max(0, len(output) // 2),
                )
                output[pivot_idx]["location_id"] = alt_loc_id
                if not output[pivot_idx].get("location_key"):
                    output[pivot_idx]["location_key"] = alt_loc_id

        # 2) Forbid 2 consecutive scenes sharing (location_id, shot_type, pose, expression)
        for idx in range(1, len(output)):
            prev_sc, cur_sc = output[idx - 1], output[idx]
            prev_ov = prev_sc.get("stickman_overlay") or []
            cur_ov = cur_sc.get("stickman_overlay") or []
            if not prev_ov or not cur_ov:
                continue
            prev_sig = (
                str(prev_sc.get("location_id") or ""),
                str(prev_sc.get("shot_type") or ""),
                str(prev_ov[0].get("pose") or ""),
                str(prev_ov[0].get("expression") or ""),
            )
            cur_sig = (
                str(cur_sc.get("location_id") or ""),
                str(cur_sc.get("shot_type") or ""),
                str(cur_ov[0].get("pose") or ""),
                str(cur_ov[0].get("expression") or ""),
            )
            if prev_sig == cur_sig:
                cur_shot = str(cur_sc.get("shot_type") or "medium_scene")
                cur_sc["shot_type"] = "close_reaction" if cur_shot == "medium_scene" else "medium_scene"
                cur_sc["camera_angle"] = "close_up" if cur_sc["shot_type"] == "close_reaction" else "medium"

    # Guarantee brand mascot appears in the first character-capable scene
    if mascot_id and not any(o.get("character_id") == mascot_id for sc in output for o in sc.get("stickman_overlay") or []):
        for sc in output:
            if sc.get("shot_type") != "macro_object_only" and isinstance(sc.get("stickman_overlay"), list):
                others = sc["stickman_overlay"][:1]
                pos = "left" if others else "center"
                sc["stickman_overlay"] = [
                    {
                        "character_id": mascot_id,
                        "expression": "happy",
                        "pose": "pointing_side",
                        "position": pos,
                        "facing": "right" if others else "front",
                        "scale": 0.74 if others else 0.86,
                    },
                    *[{**o, "position": "right", "facing": "left"} for o in others],
                ]
                break

    # Audio & Loop safety locks
    silence_indices = [i for i, sc in enumerate(output) if sc.get("bgm_mode") == "comedy_silence"]
    if len(silence_indices) > 1:
        keep_idx = next((i for i in silence_indices if output[i].get("beat") == "twist"), silence_indices[0])
        for i in silence_indices:
            if i != keep_idx:
                output[i]["bgm_mode"] = "normal"

    for idx in range(len(output) - 1):
        cur_sc, nxt_sc = output[idx], output[idx + 1]
        if not str(cur_sc.get("narration") or "").strip():
            continue
        cur_beat = str(cur_sc.get("beat") or cur_sc.get("phase") or "").strip().lower()
        nxt_beat = str(nxt_sc.get("beat") or nxt_sc.get("phase") or "").strip().lower()
        if (cur_beat and nxt_beat and cur_beat != nxt_beat) or str(cur_sc.get("layout_type") or "").strip().lower() == "whiteboard_side":
            cur_sc["pause_after_ms"] = max(int(cur_sc.get("pause_after_ms") or 0), 150)

    if output and output[-1].get("beat") == "loop_ending":
        output[-1]["pause_after_ms"] = max(int(output[-1].get("pause_after_ms") or 0), 350)

    voice = str(style["audio_subtitle"].get("voice") or "").strip()
    if not voice.lower().startswith(("vi-", "vieneu:")):
        voice = DEFAULT_VI_VOICE
    voice_rate = str(style["audio_subtitle"].get("voiceRate") or DEFAULT_VI_RATE).strip()
    if is_stickman:
        for sc in output:
            sc["transition"] = str(sc.get("transition") or "cut")
            if sc["transition"] == "fade":
                sc["transition"] = "cut"

    raw_edit_style = str(data.get("edit_style") or "").strip().lower()
    edit_style = raw_edit_style if raw_edit_style in EDIT_STYLE_IDS else DEFAULT_EDIT_STYLE
    apply_anti_monotony_motions(output, edit_style=edit_style)
    if is_stickman:
        enforce_infographic_slide_limit(output, max_slides=MAX_INFOGRAPHIC_SLIDES)
        for sc in output:
            sc["layout_type"] = normalize_layout_type(sc.get("layout_type"))
            raw_sk_ov = str(sc.get("skill_override") or "").strip().lower()
            if raw_sk_ov in director_catalog():
                sc["skill_override"] = raw_sk_ov
            else:
                sc.pop("skill_override", None)

    raw_dir_skill = str(data.get("director_skill") or "").strip().lower()
    skills_pool = director_catalog()
    director_skill = raw_dir_skill if raw_dir_skill in skills_pool else DEFAULT_DIRECTOR_SKILL
    raw_hook_type = str(data.get("hook_type") or "").strip().lower()
    hook_type = raw_hook_type if raw_hook_type in HOOK_TYPES else ""
    flow_hook_prompt = str(data.get("flow_hook_prompt") or "").strip()

    raw_title = str(data["title"]).strip()
    if "|" in raw_title:
        left_part = raw_title.split("|", 1)[0].strip()
        if left_part:
            raw_title = left_part

    project = {
        "engine": "media",
        "style_ref": style_name,
        "edit_style": edit_style,
        "director_skill": director_skill,
        "hook_type": hook_type,
        "flow_hook_prompt": flow_hook_prompt,
        "meta": {
            "title": raw_title,
            "language": "vi",
            "voice": voice,
            "voiceRate": voice_rate,
            "targetDurationSec": duration,
            "motion_mode": motion_mode,
        },
        "pipeline": {
            "i2v": {
                "missing_clip_policy": "camera_fallback",
            }
        },
        "audio": (
            {
                "bgm_intro": "bgm/upbeat_quirky.mp3",
                "bgm_twist": "bgm/emotional_warm.mp3",
                "bgm_volume_db": -21,
            }
            if is_stickman
            else {}
        ),
        "character_profiles": profiles,
        "scenes": output,
    }
    if isinstance(data.get("story_blueprint"), dict):
        bp = data["story_blueprint"]
        project["story_blueprint"] = {
            "archetype": str(bp.get("archetype") or "").strip(),
            "hook_paradox": str(bp.get("hook_paradox") or "").strip(),
            "core_visual_metaphor": str(bp.get("core_visual_metaphor") or "").strip(),
            "twist_payoff": str(bp.get("twist_payoff") or "").strip(),
            "loop_bridge_check": str(bp.get("loop_bridge_check") or "").strip(),
        }
    if eff_render_mode:
        project["render_mode"] = eff_render_mode
    if is_stickman:
        from stickman_compositor import OUTFIT_TYPES

        color_name_to_hex = {
            "white": "#F8FAFC",
            "black": "#0F172A",
            "orange": "#F97316",
            "red": "#DC2626",
            "green": "#22C55E",
            "blue": "#0EA5E9",
            "navy": "#1E3A8A",
            "gray": "#64748B",
            "grey": "#64748B",
            "yellow": "#EAB308",
            "purple": "#7C3AED",
            "cyan": "#38BDF8",
            "teal": "#14B8A6",
        }
        outfit_aliases = {"shirt": "suit", "dress_shirt": "suit", "button_up": "suit", "blazer": "suit"}

        def _norm_cast_color(raw_c) -> str:
            val = str(raw_c or "").strip()
            if re.fullmatch(r"#[0-9a-fA-F]{6}", val):
                return val.upper()
            if re.fullmatch(r"[0-9a-fA-F]{6}", val):
                return f"#{val.upper()}"
            return color_name_to_hex.get(val.lower(), "#0EA5E9")

        def _norm_cast_outfit(raw_o) -> str:
            val = str(raw_o or "").strip().lower()
            val = outfit_aliases.get(val, val)
            return val if val in OUTFIT_TYPES else "tshirt"

        def _infer_role_defaults(cid: str, profile: dict | None) -> tuple[str, str, str]:
            """Map civilian roles deterministically — NEVER default civilian roles to security_cap/uniform."""
            blob = f"{cid} {(profile or {}).get('role', '')} {(profile or {}).get('name', '')} {(profile or {}).get('outfit', '')}".lower()
            if any(k in blob for k in ("architect", "kien_truc", "kiến trúc", "designer", "engineer")):
                return ("suit", "#1E293B", "glasses")
            if any(k in blob for k in ("car_owner", "chu_sieu_xe", "chu_xe", "chủ xe", "civilian", "khach", "khách")):
                return ("tshirt", "#0EA5E9", "short_hair")
            if any(k in blob for k in ("investor", "boss", "chu_dau_tu", "chủ đầu tư", "ceo", "sếp")):
                return ("suit", "#1E3A8A", "none")
            if any(k in blob for k in ("police", "guard", "security", "cảnh sát", "bảo vệ")):
                return ("uniform", "#1E40AF", "security_cap")
            return ("tshirt", "#64748B", "none")

        project["composite_mode"] = "stickman_2d_over_3d_bg"
        if normalized_locations:
            project["location_bible"] = normalized_locations
        raw_cast = data.get("stickman_cast")
        if isinstance(raw_cast, list) and raw_cast:
            fixed_cast = []
            for ci, c in enumerate(raw_cast):
                if not isinstance(c, dict):
                    continue
                cid = str(c.get("id") or f"char_{ci + 1}")
                prof = profiles.get(cid)
                def_outfit, def_color, def_hat = _infer_role_defaults(cid, prof)
                archetype = c.get("character_archetype")
                if archetype:
                    if archetype not in ARCHETYPES:
                        archetype = "host_cam"
                    preset = resolve_archetype(archetype)
                    fixed_cast.append({"id": cid, "character_archetype": archetype,
                                       "outfit_type": preset.outfit_type, "outfit_color": preset.outfit_color,
                                       "headgear": preset.headgear, "facial_hair": "none"})
                    continue
                raw_o = str(c.get("outfit_type") or "").strip().lower()
                raw_h = str(c.get("headgear") or "").strip().lower()
                is_civilian = def_hat != "security_cap"
                # Prevent accidental police/security fallback on civilian roles (e.g. architect)
                if is_civilian and (raw_o == "uniform" or raw_h in {"security_cap", "engineer_hat"}):
                    eff_outfit, eff_color, eff_hat = def_outfit, def_color, def_hat
                else:
                    eff_outfit = _norm_cast_outfit(raw_o or def_outfit)
                    eff_color = _norm_cast_color(c.get("outfit_color") or def_color)
                    eff_hat = raw_h or def_hat
                fixed_cast.append(
                    {
                        "id": cid,
                        "outfit_type": eff_outfit,
                        "outfit_color": eff_color,
                        "headgear": eff_hat,
                        "facial_hair": str(c.get("facial_hair") or "none"),
                    }
                )
            project["stickman_cast"] = fixed_cast
        else:
            project["stickman_cast"] = [
                {
                    "id": cid,
                    "outfit_type": _infer_role_defaults(cid, profiles.get(cid))[0],
                    "outfit_color": _infer_role_defaults(cid, profiles.get(cid))[1],
                    "headgear": _infer_role_defaults(cid, profiles.get(cid))[2],
                }
                for cid in profiles.keys()
            ]
        if mascot_id:
            project["stickman_cast"] = [
                {"id": mascot_id, "character_archetype": "host_cam", "outfit_type": mascot["outfit_type"], "outfit_color": mascot["outfit_color"], "headgear": mascot["headgear"]},
                *[c for c in project["stickman_cast"] if c["id"] != mascot_id],
            ]
        cast_by_id = {c["id"]: c for c in project["stickman_cast"]}
        for sc in output:
            overlay = sc.get("stickman_overlay") or []
            leads = [o for o in overlay if cast_by_id.get(o["character_id"], {}).get("character_archetype") != "crowd_npc"]
            speaker = sc.get("active_speaker_id")
            if speaker and not any(o["character_id"] == speaker for o in leads):
                sc.pop("active_speaker_id", None)
            elif speaker and len(leads) == 2:
                for actor, pos, facing in zip(leads, ("left", "right"), ("right", "left")):
                    actor.update(position=pos, facing=facing)
    from localization import ensure_localizations
    ensure_localizations(project)
    return project


# ======================================================================
# 3-PHASE CONTENT ENGINE: STEP A -> STEP A.5 (CRITIC) -> STEP B
# ======================================================================

def _generate_vietnamese_script(
    idea: str,
    duration: int,
    style: dict,
    feedback_issues: list[str] | None = None,
    skill_selection: dict | None = None,
) -> tuple[dict, str]:
    """Step A: Pure Vietnamese scriptwriter using SCRIPT_WRITER_MODEL at temperature 0.78."""
    scene_count, total_min, total_max, beat_plan = scene_plan_for_duration(duration)
    min_w, max_w, hard_max_w = word_budget_for_duration(duration)
    candidates = get_script_writer_models()
    used_meta: dict = {}
    from sfx_catalog import list_sfx_cues

    cue_ids = [c["id"] for c in list_sfx_cues()]
    mascot = style.get("brand_mascot") if isinstance(style.get("brand_mascot"), dict) else None
    mascot_id = str(mascot.get("id") or "nguoi_que_giai_ma") if mascot else ""

    fix_block = ""
    if feedback_issues:
        bullets = "\n".join(f"- {iss}" for iss in feedback_issues if str(iss).strip())
        fix_block = (
            f"\n\nSỬA LỖI BẮT BUỘC TỪ BƯỚC KIỂM DUYỆT:\n{bullets}\n"
            f"Chú ý rút gọn đúng các cảnh bị báo vượt số từ sao cho MỖI CẢNH <= {max_w} từ (tuyệt đối không vượt {hard_max_w} từ).\n"
        )

    user_prompt = (
        f"Ý tưởng gốc: {idea}\n"
        "Trước khi viết, đề xuất đúng 5 góc kể khác nhau trong angle_options. "
        "Mỗi góc ghi angle (tình huống cụ thể), audience (ai gặp vấn đề này), payoff (câu trả lời), "
        "reason (lý do xem tiếp và hình ảnh minh họa), score (0–10). "
        "Chấm mỗi tiêu chí 0–2 điểm gồm độ gần gũi, mới lạ, khả năng minh họa, giá trị câu chốt và căn cứ. "
        "Loại góc cần bịa số liệu hoặc hứa quá mức. Chọn góc có điểm cao nhất, "
        "chép nguyên văn angle vào content_analysis.core_angle và viết toàn bộ kịch bản theo góc đó.\n"
        f"Thời lượng mục tiêu: {duration}s | Số cảnh: ĐÚNG {scene_count} cảnh (id tuần tự scene_01..scene_{scene_count:02d}).\n"
        f"Phân bổ beat BẮT BUỘC theo đúng thứ tự: {beat_plan}\n"
        f"Ngân sách từ narration (chuẩn giọng Hải Đăng +12%): {min_w}–{max_w} từ/cảnh (hard_max {hard_max_w} từ), "
        f"tổng toàn kịch bản {total_min}–{total_max} từ.\n"
        "Trước tiên chốt story_blueprint (archetype, hook_paradox, core_visual_metaphor, twist_payoff, loop_bridge_check), "
        "viết thêm content_analysis (core_angle, twist_point, retention_plan, cta_strategy bằng tiếng Việt ngắn gọn), "
        "hook_candidates (ĐÚNG 3 câu mở đầu 1.5s khác góc tiếp cận: số liệu, nghịch lý, câu hỏi trực diện), "
        "title ngắn gọn <= 55 ký tự cho mobile Shorts, KHÔNG dùng dấu '|' và KHÔNG gắn đuôi tên kênh, "
        "sau đó mới viết title và scenes.\n"
        + (f"Nhân vật chính (người dẫn chuyện) dùng cast_id '{mascot_id}'. Cảnh đặc tả đồ vật không người thì cast_ids = [].\n" if mascot_id else "")
        + "Trong 3 giây đầu, mở bằng một hành động hoặc bằng chứng cụ thể. Các hook thay thế phải khớp hành động này.\n"
        + "Mỗi cảnh đối thoại có một người nói. Ghi active_speaker_id bằng ID trong cast_ids, dùng chuỗi rỗng cho lời dẫn. Đổi người nói ở cảnh kế tiếp.\n"
        + (f"Gợi ý vai nhân vật theo phong cách, chỉ dùng {list(ARCHETYPES)}. Giữ cùng một ID xuyên suốt.\n"
           if is_stickman_composite_style(style) else "")
        + "Quy ước pause_after_ms: hook 250-300; setup/rising_tension 0-100 (riêng cảnh chuyển beat hoặc whiteboard_side >= 150); twist 300-450; loop_ending >= 350.\n"
        + "Viết dấu hỏi, dấu cảm và dấu chấm đúng ngữ điệu. Dùng dấu … cho khoảng dừng trước phát hiện. "
        "Mỗi cụm highlight_words phải xuất hiện nguyên văn trong narration để nhấn giọng. "
        "Đặt SFX beat đúng động từ hành động, ví dụ 'bấm nút', 'lật trang', 'đóng dấu'.\n"
        f"Quy ước bgm_mode: 'normal' | 'build_tension' | 'comedy_silence' (chỉ đúng 1 cảnh twist hài nhất dùng 'comedy_silence').\n"
        f"Quy ước sfx_cues (tối đa 2 cue/cảnh): sfx chọn từ {cue_ids}. Dùng entry khi vào cảnh, beat khi đọc đúng cụm anchor_word trong narration.\n"
        f"counter_badge chỉ điền khi cảnh có con số nhảy vọt (label, start_value, end_value, suffix).\n\n"
        + (f"{build_director_router_prompt_block(skill_selection)}\n\n" if skill_selection else "")
        + f"{STEP_A_FEW_SHOT_EXAMPLES}"
        f"{fix_block}"
    )

    from phase2_common import load_voice_profile
    voice_profile = load_voice_profile()
    sys_instr = (
        f"{STEP_A_SYSTEM_INSTRUCTION}\n\n[HỒ SƠ GIỌNG KÊNH config/voice.md]\n{voice_profile}"
        if voice_profile
        else STEP_A_SYSTEM_INSTRUCTION
    )
    data = gemini_json(
        [{"text": user_prompt}],
        STEP_A_SCHEMA,
        system_instruction=sys_instr,
        temperature=0.78,
        model_candidates=candidates,
        used_model_out=used_meta,
    )
    return data, str(used_meta.get("model") or candidates[0])


def _rank_angles(options: list) -> list[dict]:
    ranked = []
    seen = set()
    for option in options:
        if not isinstance(option, dict) or type(option.get("score")) is not int or not 0 <= option["score"] <= 10:
            continue
        fields = ("angle", "audience", "payoff", "reason")
        if not all(isinstance(option.get(k), str) and option[k].strip() for k in fields):
            continue
        key = " ".join(option["angle"].casefold().split())
        if key not in seen:
            ranked.append(option)
            seen.add(key)
    return sorted(ranked, key=lambda item: item["score"], reverse=True)


def _deterministic_script_issues(step_a_data: dict, duration: int) -> list[str]:
    issues: list[str] = []
    if not isinstance(step_a_data, dict):
        return ["Step A trả về dữ liệu không phải object JSON."]
    scenes = step_a_data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        return ["Thiếu mảng scenes."]
    if "angle_options" in step_a_data:
        options = step_a_data["angle_options"]
        ranked = _rank_angles(options) if isinstance(options, list) else []
        if len(ranked) != 5:
            issues.append("Cần đúng 5 góc kể khác nhau, đủ đối tượng, câu chốt, lý do và điểm từ 0 đến 10.")
        if ranked:
            analysis = step_a_data.get("content_analysis")
            angle = str(analysis.get("core_angle") or "").strip() if isinstance(analysis, dict) else ""
            if angle != ranked[0]["angle"].strip():
                issues.append(f"Viết lại theo góc điểm cao nhất: {ranked[0]['angle']}. Câu chốt: {ranked[0]['payoff']}.")
        seen_lines = {}
        for idx, scene in enumerate(scenes, 1):
            line = " ".join(str(scene.get("narration") or "").casefold().split())
            if line and line in seen_lines:
                issues.append(f"scene_{idx:02d} lặp nguyên lời scene_{seen_lines[line]:02d}. Thay bằng thông tin mới.")
            seen_lines[line] = idx

    scene_count, total_min, total_max, _ = scene_plan_for_duration(duration)
    _, _, hard_max_w = word_budget_for_duration(duration)
    if not (8 <= len(scenes) <= (13 if duration > 50 else 12)):
        issues.append(f"Số cảnh ({len(scenes)}) nằm ngoài khoảng hợp lệ (mục tiêu {scene_count} cảnh).")

    first_nar = str(scenes[0].get("narration") or "").strip()
    if _FORBIDDEN_HOOK_RE.search(first_nar):
        issues.append(f"Hook dính mở đầu bị cấm: '{first_nar}'")
    from hook_linter import score_hook
    hs = score_hook(first_nar)
    if not hs["passed"] and hs["score"] < 50:
        issues.append(f"Hook điểm thấp ({hs['score']}/100): {'; '.join(hs['issues'][:2])}")

    total_words = 0
    awkward_phrases = ("chảy nhem nhuốc", "đáng kinh nhất")
    prev_has_giant = False
    for idx, sc in enumerate(scenes, 1):
        nar = str(sc.get("narration") or "").strip()
        nar_low = nar.lower()
        wc = len([w for w in nar.split() if w])
        total_words += wc
        if _FORBIDDEN_NARRATION_RE.search(nar):
            issues.append(f"scene_{idx:02d} narration chứa chữ số Ả Rập hoặc ký hiệu ($, %, ¢): '{nar}'")
        if wc > hard_max_w:
            issues.append(f"scene_{idx:02d} narration dài {wc} từ (vượt hard_max {hard_max_w}).")
        for bad in awkward_phrases:
            if bad in nar_low:
                issues.append(f"scene_{idx:02d} dùng từ chưa tự nhiên: '{bad}'")
        has_giant = "khổng lồ" in nar_low
        if has_giant and prev_has_giant:
            issues.append(f"scene_{idx:02d} lặp tính từ 'khổng lồ' ở 2 cảnh kề nhau.")
        prev_has_giant = has_giant

    if total_words < total_min - 15 or total_words > total_max + 15:
        issues.append(f"Tổng số từ narration là {total_words} (mục tiêu {total_min}–{total_max} từ cho {duration}s).")
    from quality_check import check_hook_body_redundancy, check_number_fact_sync
    for idx, sc in enumerate(scenes, 1):
        nar = str(sc.get("narration") or "").strip()
        sub = str(sc.get("subtitle_text") or "").strip()
        for msg in check_number_fact_sync(nar, sub):
            issues.append(f"scene_{idx:02d} {msg}")
    for red in check_hook_body_redundancy(scenes, threshold=0.50):
        issues.append(
            f"{red['scene_id']} lặp {int(red['overlap_ratio'] * 100)}% từ khóa với Hook "
            f"({', '.join(red['shared_keywords'][:5])}); hãy viết lại cảnh này với góc nhìn hoặc bước giải thích mới."
        )
    if len(scenes) >= 2:
        from director_skill_router import check_loop_word_repeat
        issues.extend(check_loop_word_repeat(first_nar, str(scenes[-1].get("narration") or "")))
    return issues


_TRANSIENT_LLM_ERRORS = (
    HttpJsonError,
    TimeoutError,
    urllib.error.URLError,
    http.client.HTTPException,
    ConnectionError,
    RuntimeError,
)


def _critique_vietnamese_script(step_a_data: dict, duration: int, writer_model_used: str | None = None) -> tuple[dict, str]:
    """Step A.5: Automatic Critic gate with cross-model check."""
    det_issues = _deterministic_script_issues(step_a_data, duration)
    if det_issues:
        print(f"[CRITIC] Fast deterministic fail ({len(det_issues)} issues) -> skip LLM critic call", flush=True)
        return {"passed": False, "issues": det_issues}, "deterministic_fast"
    _, total_min, total_max, _ = scene_plan_for_duration(duration)
    scenes = step_a_data.get("scenes") if isinstance(step_a_data, dict) else []
    total_words = sum(len([w for w in str(s.get("narration") or "").split() if w]) for s in scenes if isinstance(s, dict))
    candidates = get_script_critic_models()
    exclude = [writer_model_used] if writer_model_used else None
    used_meta: dict = {}

    critic_sys = (
        "Bạn là Giám khảo kiểm duyệt kịch bản YouTube Shorts 'Người Que Giải Mã'. "
        "Trả về JSON {passed, issues}. Mỗi lỗi nêu ID cảnh, trích câu yếu và gợi ý sửa cụ thể. "
        "Chỉ trả passed=true khi issues rỗng."
    )
    critic_prompt = (
        f"Kiểm duyệt kịch bản {duration}s (tổng từ hiện tại: {total_words}, ngân sách: {total_min}–{total_max} từ):\n"
        "1. Ghép scenes[-1].narration + ' ' + scenes[0].narration có tạo thành 1 câu tiếng Việt tự nhiên, đúng ngữ pháp không?\n"
        "2. scenes[0].narration có dính mở đầu bị cấm ('Năm XXXX', 'Xin chào', 'Bạn có biết', 'Hôm nay', 'Sự thật là') hoặc yếu, thiếu nghịch lý không?\n"
        "3. Tổng số từ narration có nằm trong ngân sách và KHÔNG chứa chữ số Ả Rập hay ký hiệu ($, %, ¢) không?\n"
        "4. Phần rising_tension có ít nhất 1 ẩn dụ hình ảnh cụ thể và phần twist có cú lật rõ nghĩa không?\n"
        "5. visual_action, location_key, cast_ids của từng cảnh có khớp 1-1 với narration không (không lệch bối cảnh hay thiếu nhân vật phụ được nhắc trong thoại)?\n"
        "6. Góc kể đã chọn có đúng nhu cầu người xem? Cảnh nào lặp ý, thiếu ví dụ hoặc có thể bỏ mà vẫn hiểu?\n"
        "7. Nêu lời hứa của hook và cảnh trả lời. Kiểm tra cả hook thay thế, loại câu hứa quá mức hoặc lệch hình. "
        "Câu chốt phải giải quyết câu hỏi trước CTA. Chỉ ra số liệu hoặc khẳng định thiếu căn cứ cần xác minh.\n"
        f"\nKịch bản cần duyệt:\n{json.dumps(step_a_data, ensure_ascii=False)}"
    )
    try:
        result = gemini_json(
            [{"text": critic_prompt}],
            CRITIC_SCHEMA,
            system_instruction=critic_sys,
            temperature=0.1,
            model_candidates=candidates,
            exclude_models=exclude,
            used_model_out=used_meta,
        )
    except _TRANSIENT_LLM_ERRORS as exc:
        print(
            f"[WARN] [CRITIC] LLM unavailable ({type(exc).__name__}: {exc}) -> fallback to deterministic critic",
            flush=True,
        )
        return {"passed": not det_issues, "issues": det_issues}, "deterministic_fallback"
    llm_issues = [str(x).strip() for x in (result.get("issues") or []) if str(x).strip()] if isinstance(result, dict) else []
    merged_issues = [*det_issues, *[x for x in llm_issues if x not in det_issues]]
    passed = isinstance(result, dict) and result.get("passed") is True and not merged_issues
    if not passed and not merged_issues:
        merged_issues.append("Kiểm tra lại lời hứa của hook, câu chốt và các cảnh lặp ý.")
    return {"passed": passed, "issues": merged_issues}, str(used_meta.get("model") or candidates[0])


def _direct_storyboard_from_script(
    step_a_data: dict,
    style: dict,
    style_name: str,
    duration: int,
    motion_mode: str,
    render_mode: str = DEFAULT_RENDER_MODE,
    skill_selection: dict | None = None,
) -> tuple[dict, str]:
    """Step B: Storyboard Director using STORYBOARD_MODEL (gemini-3.5-flash-lite) at temperature 0.25."""
    is_stickman = is_stickman_composite_style(style, style_name)
    is_integrated = render_mode == "integrated_ai"
    candidates = get_storyboard_models()
    used_meta: dict = {}
    from sfx_catalog import list_sfx_cues

    cue_ids = [c["id"] for c in list_sfx_cues()]
    camera_list = ", ".join(style.get("camera_rules") or [])
    mascot = style.get("brand_mascot") if isinstance(style.get("brand_mascot"), dict) else None
    mascot_id = str(mascot.get("id") or "nguoi_que_giai_ma") if mascot else ""

    mascot_rule = (
        f"1. LOCKED BRAND MASCOT ({mascot_id or 'nguoi_que_giai_ma'}) — INTEGRATED FULL-FRAME: "
        f"Embed this EXACT description verbatim inside image_prompt for every scene containing '{mascot_id or 'nguoi_que_giai_ma'}': "
        f"\"{INTEGRATED_MASCOT_DESC}\"\n"
        if is_integrated
        else (
            f"1. LOCKED BRAND MASCOT ({mascot_id or 'nguoi_que_giai_ma'}): \"{LOCKED_MASCOT_DESC}\" "
            "(Use this description ONLY in character_profiles and video_prompt. NEVER draw or mention the mascot, "
            "any stickman, any person, hoodie, glasses, face, mustache, or hands inside image_prompt — the image is an "
            "EMPTY 2D cartoon background ONLY because stickman_compositor pastes characters later from stickman_overlay!)\n"
        )
    )
    sys_inst = (
        "You are the Visual Storyboard Director for the YouTube Shorts channel 'Người Que Giải Mã'. "
        "Your ONLY job is to convert the approved Vietnamese script JSON into location_bible, character_profiles, "
        + ("stickman_cast, " if is_stickman else "")
        + "and scene visual directions (English image_prompt and video_prompt). "
        "DO NOT rewrite or modify narration, subtitle_text, highlight_words, counter_badge, beat, pause_after_ms, or bgm_mode.\n\n"
        "MANDATORY RULES:\n"
        + mascot_rule
        + "2. 1-TO-1 MATCH: Match visual_action, location_key, cast_ids, and required_props EXACTLY. "
        "If cast_ids includes side characters (architect, car_owner, investor, boss, volunteer), describe their EXACT civilian outfit inside image_prompt "
        "(e.g., architect = black turtleneck sweater, square glasses, holding rolled blue blueprints, strictly NO cap, NO police uniform, NO badge). "
        "Never use hex color words in outfit_color (must be 6-char hex like #F8FAFC).\n"
        + (
            "3. INTEGRATED FULL-FRAME: Draw characters naturally interacting with props/environment in one cohesive 9:16 frame (grounded contact shadows, directional rim light, NO empty-floor-placeholder rule needed).\n"
            if is_integrated
            else "3. FOREGROUND CLEARANCE (2D-on-3D layering): Every 3D/2D-on-3D background image_prompt with characters MUST contain: "
            "\"clear open empty floor space in the foreground at [left/center/right] along the lower floor plane for clean character placement; "
            "never place tables, counters, chairs, or shopping carts blocking the character's legs\". "
            "Structure 9:16 frames in 3 vertical zones: atmospheric upper header (0-28%), a clear story focal object offset opposite the character in mid-frame (28-72%), and a slightly darker clean lower floor plane (72-100%) for grounded character feet and crisp subtitle contrast.\n"
        )
        + "4. LIGHTING & FINISHING PASS: Separate warm and cool lighting zones cleanly (never mix red + cyan onto faces). "
        "Add subtle natural finishing touches (dust motes, gentle steam, subtle paper grain).\n"
        "5. STRICTLY NO HEX COLOR CODES (#F97316, #38BDF8, etc.) in image_prompt or video_prompt — use natural English color names only "
        "(bright orange, cyan, deep navy, golden yellow). End EVERY image_prompt with: "
        f"\"{NO_TEXT_TAIL}\"\n"
        "6. macro_object_only / diagram scenes (empty stickman_overlay=[]): "
        "MUST use strictly vertical 9:16 top-to-bottom stacked composition with generous 20% empty margins on both left and right edges; "
        "never draw horizontal wide flowcharts, rubber stamp lettering, seals with text, or license plates with characters; use clean text-free physical objects/icons only (zero text, zero English labels, zero letters). "
        "For physics/architecture metaphors, handcrafted 3D layered cardstock diorama style (tactile paper shadows, dark navy studio background) is encouraged. "
        "When visual_action specifies physical damage or geometry (melted plastic, sizzling egg in pan, concave inward curve, sun louvers), state it explicitly with contrast exclusions (e.g., 'visibly warped melted plastic drooping like wax, NOT glossy or intact'; 'concave inward-curving facade, NOT convex'). "
        "Never render plain solid green chroma-key monitor screens (use soft glowing blue/teal abstract UI lines with zero text). "
        "When a character scene includes a desk/table/laptop or ground prop (frying pan, box, cart), position the character cleanly to the LEFT or RIGHT beside it (never legs overlapping through the prop) OR use shot_type='close_reaction'.\n"
        "7. SMART [HERO] SELECTION: Prioritize 3-4 scenes with is_hero_candidate=true in order: scene_01 (hook) + 1 rising_tension metaphor + 1-2 twist reaction scenes. "
        f"{'Mark animate=true for ALL scenes.' if motion_mode == 'full_motion' else 'Mark animate=true for those 3-4 hero scenes.'}\n"
        "8. Choose shots by story beat. Open on a specific visual clue, then use punch_in on its highlighted words. "
        "Establish the setting with zoom_out, then cut to the clue while preserving screen direction. "
        "Hold the reaction before the reveal, then hard-cut to the evidence. For comedy, leave space for the reaction. "
        "For explainers, reveal each step as it is spoken. Echo the opening composition in the loop ending with one changed detail. "
        "Use arc_dolly_in for depth when it helps reveal a detail, and counter_badge for key numbers. "
        "Avoid repeating the same motion more than twice in a row. "
        f"You may set optional 'style_override' (one of {list(EDIT_STYLE_IDS)}) on a single dramatic plot-twist scene to shift color/pacing/subtitle mood sharply; otherwise omit or leave empty."
        + (
            f"\n9. DIRECTOR SKILL & LAYOUT DIVERSITY: Set 'layout_type' in {list(LAYOUT_TYPES)} per scene "
            f"('split_screen' for POV comparison, 'whiteboard_side' for concise explanation beside the orange mascot, "
            f"'retro_tv' for midnight flashback, 'standard' otherwise). Maximum {MAX_INFOGRAPHIC_SLIDES} pure infographic/diagram slide per video. "
            f"When layout_type == 'whiteboard_side', you MUST provide 'board_title' AND at least 2-3 short items in 'board_diagram' or 'board_bullets' (otherwise use 'standard'). "
            f"Optional 'skill_override' only on 1 pivotal twist scene if needed. "
            + (f"Active skill background mood: {skill_selection['skill'].get('bg_image_style_prompt', '')}" if skill_selection and skill_selection.get("skill") else "")
            + "\n10. BACKGROUND DIVERSITY CHECK: NEVER assign the same 'location_id' (e.g., control room) to more than 2 scenes in a single video. "
            "location_bible MUST include 3-4 distinct environments mixing at least 1-2 everyday real-life settings (coffee shop, street corner, bedroom, office) with abstract/metaphor rooms for visual contrast."
            + "\n11. BG PROMPT EMPTY STAGE RULE: For sprite-overlay scenes, 'image_prompt' (background) MUST describe ONLY an empty physical environment/stage with ZERO people, ZERO humans, ZERO characters, ZERO character actions (NEVER write 'shop owner holding a map' or 'man standing'), and ZERO readable text/signage (write 'blank unpainted wooden board' instead of 'rustic sign')."
            + "\n12. LOCATION CONTINUITY: When 2 scenes in the same episode take place in the exact same recurring location (same 'location_id', e.g., courtroom), prefer setting 'reuse_bg_from' to the earlier scene ID (e.g., 'scene_05') and vary camera framing via FFmpeg motion ('zoom_out', 'slow_zoom_in', 'pan_left', 'pan_right') instead of generating a second mismatched AI background."
        )
    )

    extra = ""
    if is_stickman:
        extra = (
            "Generate location_bible (2-4 concrete recurring environments matching the script's location_key values) "
            f"and stickman_cast (matching character_profiles ids; choose one character_archetype per ID from {list(ARCHETYPES)}; "
            "outfit_type in "
            "[hoodie, vest, uniform, suit, tshirt, open_jacket, apron, fancy_vest]; headgear in "
            "[none, security_cap, antenna, glasses, engineer_hat, top_hat, cowboy_hat, bowler_hat, chef_hat, captain_cap, pirate_hat, bandana, short_hair, ponytail, headphones, iron_helmet]; "
            "facial_hair in [none, mustache, handlebar, beard, stubble]). "
            "For every scene set location_id, shot_type in [wide_world, medium_scene, close_reaction, macro_object_only], "
            "camera_angle in [wide, medium, close_up, low_angle, over_shoulder, window_frame], "
            "ground_level_ratio in [0.78, 0.81], scene_mood_light in [daylight, warm_indoor, cool_tech_clean, dramatic_dusk, night_blue], "
            "Use active_speaker_id from Step A, empty string for voice-over. Two actors face each other. "
            "and stickman_overlay (max 2 speaking actors plus one optional crowd_npc background; expression in [neutral, smug, suspicious, angry_purple, shocked, sweating, happy, wink, cold_bot, grit_teeth, bliss_smile]; "
            "pose in [standing, pointing_up, pointing_side, pushing, celebrating, panicking, leaning, lying_down, shrug]; "
            "Use opening_pose for the anticipation before the highlighted phrase, then pose for the reaction. "
            "Keep the listener facing the speaker. Use shrug for uncertainty, pointing for a visible clue, "
            "a close reaction for a reveal and a wide shot to establish a new setting. "
            "position in [left, center, right]; facing in [left, right, front]; "
            "prop in [none, magnifier, bulb, phone, book, coffee, stamp, invoice, remote, wallet, money, receipt, card] — NEVER default to magnifier, security_cap, or pointer_stick when the script does not explicitly call for them; prefer prop='none' with expressive poses (hands_on_head, panicking, pointing_side), and never combine prop='bulb' with reaction_icon='bulb'). "
            f"Shot rules: {camera_list}. Always prefer 'cut' (hard_cut, 0s) transitions — never crossfade infographic scenes."
        )

    user_prompt = (
        f"Convert this approved Vietnamese script ({duration}s) into a storyboard.\n"
        f"Allowed motions: {MOTIONS}; transitions: {TRANSITIONS}; valid sfx cues: {cue_ids}.\n"
        f"{extra}\n"
        f"{build_director_router_prompt_block(skill_selection) if skill_selection else ''}\n"
        "Use sequential scene_01 IDs matching the input script exactly.\n"
        "Each video_prompt MUST start with vertical 9:16 framing, animate directly from the first frame, and match image_prompt 1-to-1.\n\n"
        f"APPROVED SCRIPT:\n{json.dumps(step_a_data, ensure_ascii=False)}"
    )

    schema = STEP_B_STICKMAN_SCHEMA if is_stickman else STEP_B_LEGACY_SCHEMA
    data = gemini_json(
        [{"text": user_prompt}],
        schema,
        system_instruction=sys_inst,
        temperature=0.25,
        model_candidates=candidates,
        used_model_out=used_meta,
    )
    return data, str(used_meta.get("model") or candidates[0])


def _merge_step_a_and_b(step_a: dict, step_b: dict, style: dict, style_name: str) -> dict:
    """Merge Step B visual fields onto Step A locked script fields (Step B cannot alter script text/timing/audio)."""
    if not isinstance(step_a, dict) or not isinstance(step_b, dict):
        raise ValueError("Invalid Step A or Step B payload")
    a_scenes = step_a.get("scenes")
    b_scenes = step_b.get("scenes")
    if not isinstance(a_scenes, list) or not isinstance(b_scenes, list) or not a_scenes:
        raise ValueError("Missing scenes in Step A or Step B output")
    if len(a_scenes) != len(b_scenes):
        raise ValueError(f"Scene count mismatch between Step A ({len(a_scenes)}) and Step B ({len(b_scenes)})")

    is_stickman = is_stickman_composite_style(style, style_name)
    mascot_id = str((style.get("brand_mascot") or {}).get("id") or "") if is_stickman else ""
    b_by_id = {str(sc.get("id") or ""): sc for sc in b_scenes if isinstance(sc, dict)}

    profiles = step_b.get("character_profiles")
    valid_profile_ids = {
        str(p.get("id") or "").strip() for p in (profiles if isinstance(profiles, list) else []) if isinstance(p, dict)
    }
    if mascot_id:
        valid_profile_ids.add(mascot_id)

    merged_scenes: list[dict] = []
    for i, a_sc in enumerate(a_scenes, 1):
        sid = f"scene_{i:02d}"
        b_sc = b_by_id.get(sid) or (b_scenes[i - 1] if isinstance(b_scenes[i - 1], dict) else {})
        a_cast = [str(x).strip() for x in (a_sc.get("cast_ids") or []) if str(x).strip()]
        b_cids = [str(x).strip() for x in (b_sc.get("character_ids") or []) if str(x).strip() in valid_profile_ids]
        locked_cids = [c for c in a_cast if c in valid_profile_ids]
        eff_cids = b_cids if b_cids else locked_cids

        merged: dict = {
            **b_sc,
            # HARD-LOCKED FROM STEP A:
            "id": sid,
            "phase": a_sc.get("phase"),
            "narration": a_sc.get("narration"),
            "subtitle_text": a_sc.get("subtitle_text"),
            "highlight_words": a_sc.get("highlight_words") if isinstance(a_sc.get("highlight_words"), list) else [],
            "counter_badge": a_sc.get("counter_badge"),
            "location_key": a_sc.get("location_key") or b_sc.get("location_id") or "",
            "cast_ids": a_cast,
            "required_props": a_sc.get("required_props") if isinstance(a_sc.get("required_props"), list) else [],
            "visual_action": a_sc.get("visual_action") or "",
            "is_hero_candidate": bool(a_sc.get("is_hero_candidate", False)),
            "pause_after_ms": a_sc.get("pause_after_ms"),
            **({"voice_direction": a_sc["voice_direction"]} if a_sc.get("voice_direction") else {}),
            "bgm_mode": a_sc.get("bgm_mode") or "normal",
            "sfx_cues": a_sc.get("sfx_cues") if isinstance(a_sc.get("sfx_cues"), list) else [],
            "character_ids": eff_cids,
        }
        if not merged.get("location_id") and merged.get("location_key"):
            merged["location_id"] = merged["location_key"]
        if not is_stickman:
            merged.pop("stickman_overlay", None)
            merged.pop("active_speaker_id", None)
        elif "active_speaker_id" in a_sc:
            merged["active_speaker_id"] = a_sc["active_speaker_id"]
        if str(b_sc.get("reuse_bg_from") or "").strip():
            merged["reuse_bg_from"] = str(b_sc["reuse_bg_from"]).strip()
        merged_scenes.append(merged)

    combined: dict = {
        "edit_style": step_a.get("edit_style") or DEFAULT_EDIT_STYLE,
        "director_skill": step_a.get("director_skill") or DEFAULT_DIRECTOR_SKILL,
        "hook_type": step_a.get("hook_type") or "",
        "flow_hook_prompt": step_a.get("flow_hook_prompt") or "",
        "story_blueprint": step_a.get("story_blueprint"),
        "title": step_a.get("title"),
        "character_profiles": profiles,
        "scenes": merged_scenes,
    }
    if is_stickman:
        if isinstance(step_b.get("location_bible"), list):
            combined["location_bible"] = step_b["location_bible"]
        if isinstance(step_b.get("stickman_cast"), list):
            combined["stickman_cast"] = step_b["stickman_cast"]
    return combined


REGENERATE_HOOKS_SCHEMA = object_schema(
    {
        "hooks": {
            "type": "array",
            "items": object_schema({"narration": STRING, "subtitle_text": STRING}),
        },
        "title": STRING,
    }
)


def _clean_short_title(raw_title: str) -> str:
    from title_linter import lint_packaging

    cleaned = str(raw_title or "").strip()
    if "|" in cleaned:
        left = cleaned.split("|", 1)[0].strip()
        if left:
            cleaned = left
    if not cleaned:
        return ""
    linted = lint_packaging(cleaned)
    if linted["main_len"] > 60 or not linted["passed"]:
        return str(linted["suggested_title"] or cleaned).strip()
    return cleaned


def regenerate_hook_candidates(project: dict, *, llm_fn=None) -> dict:
    """Single lightweight LLM call to generate 3 fresh, front-loaded Vietnamese hooks + subtitle + short title."""
    from hook_linter import score_hook

    meta = project.get("meta") if isinstance(project.get("meta"), dict) else {}
    duration = int(meta.get("targetDurationSec") or meta.get("durationSec") or 45)
    min_w, max_w, hard_max_w = word_budget_for_duration(duration)
    scenes = project.get("scenes") if isinstance(project.get("scenes"), list) else []
    cur_hook = str((scenes[0] if scenes else {}).get("narration") or "").strip()
    next_nar = str((scenes[1] if len(scenes) > 1 else {}).get("narration") or "").strip()
    last_nar = str((scenes[-1] if len(scenes) > 1 else {}).get("narration") or "").strip()
    cur_issues = score_hook(cur_hook)["issues"] if cur_hook else []
    ca = project.get("content_analysis") if isinstance(project.get("content_analysis"), dict) else {}
    bp = project.get("story_blueprint") if isinstance(project.get("story_blueprint"), dict) else {}
    core_angle = str(ca.get("core_angle") or bp.get("hook_paradox") or "").strip()
    twist_point = str(ca.get("twist_point") or bp.get("twist_payoff") or "").strip()
    cur_title = str(meta.get("title") or "").strip()

    prompt = (
        "Bạn là Biên kịch Trưởng kênh YouTube Shorts 'Người Que Giải Mã'.\n"
        f"Hãy viết lại ĐÚNG 3 câu Hook mở đầu 1.5s MỚI cho video {duration}s này theo 3 góc khác nhau:\n"
        "1) Nghịch lý / đối lập gắt\n"
        "2) Con số cụ thể (trong narration viết bằng chữ tiếng Việt)\n"
        "3) Câu hỏi trực diện đánh trúng người xem\n\n"
        "QUY TẮC BẮT BUỘC:\n"
        "- Từ khóa gây tò mò hoặc điểm neo (tại sao, vì sao, con số, nghịch lý, không ai, đừng, dấu '?') "
        "PHẢI nằm trong 8 TỪ ĐẦU TIÊN để đạt 90–100 điểm Hook.\n"
        f"- Độ dài mỗi câu narration: {min_w}–{max_w} từ (tuyệt đối <= {hard_max_w} từ), KHÔNG dùng chữ số Ả Rập hay ký hiệu ($, %, ¢).\n"
        "- CẤM mở đầu kiểu 'Xin chào', 'Bạn có biết', 'Hôm nay', 'Sự thật là', 'Năm XXXX'.\n"
        "- subtitle_text phải khớp 1-1 với narration, in hoa ngắn gọn, chia cụm bằng dấu '|' (2–4 chữ/cụm).\n"
        "- Ghép sau cảnh cuối phải mượt (loop), và dẫn tự nhiên sang cảnh 2.\n"
        "- title: 1 tiêu đề Shorts mobile <= 55 ký tự, KHÔNG có dấu '|', KHÔNG gắn đuôi tên kênh, KHÔNG lặp >75% từ với hook.\n\n"
        f"Ngữ cảnh video:\n"
        f"- Góc nhìn chính: {core_angle}\n"
        f"- Twist: {twist_point}\n"
        f"- Hook hiện tại: {cur_hook}\n"
        f"- Điểm cần khắc phục của Hook cũ: {'; '.join(cur_issues) if cur_issues else 'Làm sắc bén và cuốn hơn trong 8 từ đầu'}\n"
        f"- Cảnh 2 tiếp theo: {next_nar}\n"
        f"- Cảnh cuối (loop bridge): {last_nar}\n"
        f"- Tiêu đề hiện tại: {cur_title}\n"
    )

    used_meta: dict = {}
    if llm_fn is not None:
        raw = llm_fn([{"text": prompt}], REGENERATE_HOOKS_SCHEMA)
    else:
        raw = gemini_json(
            [{"text": prompt}],
            REGENERATE_HOOKS_SCHEMA,
            temperature=0.85,
            model_candidates=get_script_writer_models(),
            used_model_out=used_meta,
        )

    raw_hooks = raw.get("hooks") if isinstance(raw, dict) and isinstance(raw.get("hooks"), list) else []
    seen: set[str] = set()
    scored: list[dict] = []
    for item in raw_hooks:
        if isinstance(item, dict):
            nar = str(item.get("narration") or "").strip()
            sub = str(item.get("subtitle_text") or "").strip() or nar
        else:
            nar = str(item or "").strip()
            sub = nar
        norm_key = re.sub(r"\s+", " ", nar.lower())
        if not nar or norm_key in seen:
            continue
        seen.add(norm_key)
        sc = score_hook(nar)
        sc["subtitle_text"] = sub
        scored.append(sc)

    scored.sort(key=lambda r: (1 if r["passed"] else 0, r["score"]), reverse=True)
    suggested_title = _clean_short_title((raw.get("title") if isinstance(raw, dict) else "") or cur_title)
    return {
        "hook_candidates": scored[:3],
        "best": scored[0] if scored else None,
        "suggested_title": suggested_title,
        "model": str(used_meta.get("model") or ""),
    }


def create_project(
    idea,
    style_name,
    slug,
    lang="vi",
    duration=45,
    motion_mode: str = "hybrid",
    director_mix: bool = False,  # noqa: ARG001
    render_mode: str = DEFAULT_RENDER_MODE,
    locked_scenes: list[dict] | None = None,
    preserve_script: bool = False,
    max_project_cost: float = 0,
    recent_projects: list[dict] | None = None,
    director_skill: str | None = None,
):
    safe_name(slug)
    safe_name(style_name)
    if lang != "vi":
        raise ValueError("Phiên bản thuần Việt chỉ hỗ trợ Tiếng Việt ('vi'). Nhánh tiếng Anh ('en') đã được gỡ bỏ.")
    if motion_mode not in {"hybrid", "full_motion"}:
        raise ValueError("motion_mode must be 'hybrid' or 'full_motion'")
    if render_mode not in {"integrated_ai", "sprite_overlay"}:
        raise ValueError("render_mode must be 'integrated_ai' or 'sprite_overlay'")
    if not str(idea or "").strip() and not locked_scenes:
        raise ValueError("Provide an idea or locked_scenes")
    if not 30 <= duration <= 60:
        raise ValueError("Provide duration 30–60 seconds")
    destination = ROOT / "projects" / slug / "project.json"
    if destination.exists():
        raise ValueError(f"Project already exists: {destination}")
    style = validate_style(json.loads((ROOT / "styles" / f"{style_name}.json").read_text(encoding="utf-8-sig")))
    recent_history = recent_projects if recent_projects is not None else load_recent_projects_from_db(limit=2)
    stickman = is_stickman_composite_style(style, style_name) and render_mode == "sprite_overlay"
    skill_selection = select_director_skill(str(idea or slug), recent_history, stickman=stickman,
                                            director_skill=director_skill,
                                            skills=None if stickman else load_director_skills())
    learning = {}
    if not locked_scenes and not preserve_script:
        from retention_analyzer import feedback_for_script

        reports = recent_projects if recent_projects is not None else load_recent_projects_from_db(retention=True)
        learning = feedback_for_script(reports, style_name, duration, str(idea or ""))
        if learning:
            hook = learning["hook_type"]
            if hook in HOOK_TYPES and hook in skill_selection["skill"].get("allowed_hooks", []) and hook not in skill_selection["banned_hooks"]:
                from director_skill_router import _FLOW_HOOK_TEMPLATES
                skill_selection["hook_type"] = hook
                skill_selection["flow_hook_prompt"] = _FLOW_HOOK_TEMPLATES[hook]
            else:
                learning["hook_type"] = ""
            skill_selection["retention_note"] = (
                f"Giữ chân trung vị trên {learning['sample_size']} video tương tự của kênh "
                f"ở giây 3 là {learning['hook_retention_3s']}%, cuối video {learning['end_pct']}%. "
                f"{learning['advice']} Dùng để biên tập, không đưa số liệu này vào lời kể.\n"
            )
    print(
        f"[DIRECTOR] Selected skill='{skill_selection['director_skill']}' hook='{skill_selection['hook_type']}' "
        f"(banned_skills={skill_selection['banned_skills']}, banned_hooks={skill_selection['banned_hooks']})",
        flush=True,
    )

    # --- STEP A / LOCKED SCRIPT BYPASS ---
    if locked_scenes:
        normalized_locked = []
        for idx, raw_sc in enumerate(locked_scenes, 1):
            normalized_locked.append(
                {
                    **raw_sc,
                    "id": str(raw_sc.get("id") or f"scene_{idx:02d}"),
                    "phase": str(raw_sc.get("beat") or raw_sc.get("phase") or "setup"),
                    "highlight_words": raw_sc.get("highlight_words") if isinstance(raw_sc.get("highlight_words"), list) else [],
                    "cast_ids": raw_sc.get("cast_ids") if isinstance(raw_sc.get("cast_ids"), list) else [],
                    "required_props": raw_sc.get("required_props") if isinstance(raw_sc.get("required_props"), list) else [],
                    "sfx_cues": raw_sc.get("sfx_cues") if isinstance(raw_sc.get("sfx_cues"), list) else [],
                    "bgm_mode": str(raw_sc.get("bgm_mode") or "normal"),
                }
            )
        step_a_data = {
            "story_blueprint": {
                "archetype": "locked_script",
                "hook_paradox": str(normalized_locked[0].get("narration") or "")[:120],
                "core_visual_metaphor": "",
                "twist_payoff": "",
                "loop_bridge_check": "",
            },
            "title": str(idea or slug).strip()[:80] or slug,
            "scenes": normalized_locked,
        }
        writer_model_used = "locked_script"
        critic_model_used = "skipped_locked"
        print(f"[SCRIPT] Using locked_scenes ({len(normalized_locked)} scenes) verbatim — skipping Step A rewrite.", flush=True)
    else:
        # --- STEP A: Vietnamese Script Writer ---
        step_a_data, writer_model_used = _generate_vietnamese_script(
            idea, duration, style, skill_selection=skill_selection
        )
        print(f"[SCRIPT] Step A completed with model '{writer_model_used}'.", flush=True)

        # --- STEP A.5: Automatic Critic Gate (retry Step A at most 1 time) ---
        critic_result, critic_model_used = _critique_vietnamese_script(
            step_a_data, duration, writer_model_used=writer_model_used
        )
        print(
            f"[CRITIC] Step A.5 ({critic_model_used}) passed={critic_result['passed']} issues={critic_result['issues']}",
            flush=True,
        )
        if not critic_result["passed"] and not preserve_script:
            try:
                step_a_data, writer_model_used = _generate_vietnamese_script(
                    idea, duration, style, feedback_issues=critic_result["issues"], skill_selection=skill_selection
                )
                print(f"[SCRIPT] Step A retry completed with model '{writer_model_used}'.", flush=True)
            except _TRANSIENT_LLM_ERRORS as exc:
                if isinstance(step_a_data, dict) and step_a_data.get("scenes"):
                    print(
                        f"[WARN] [SCRIPT] Step A retry failed ({type(exc).__name__}: {exc}) -> keeping initial Step A draft.",
                        flush=True,
                    )
                else:
                    raise

    # Guarantee anti-repetition router choice when Step A omits or repeats a banned skill/hook
    if not locked_scenes and isinstance(step_a_data, dict):
        # Post-analysis content-driven style router (when user didn't force an explicit director_skill)
        from content_intelligence import select_style_from_script
        from director_skill_router import get_director_skill

        routed = select_style_from_script(
            step_a_data,
            explicit_skill=director_skill,
            banned_skills=skill_selection.get("banned_skills"),
        )
        if not director_skill:
            step_a_data["director_skill"] = routed["director_skill"]
            step_a_data["edit_style"] = routed["edit_style"]
            skill_selection = {
                **skill_selection,
                "director_skill": routed["director_skill"],
                "skill": get_director_skill(routed["director_skill"]),
            }
        if str(step_a_data.get("director_skill") or "").strip().lower() in set(skill_selection["banned_skills"]) or not step_a_data.get("director_skill"):
            step_a_data["director_skill"] = skill_selection["director_skill"]
        if str(step_a_data.get("hook_type") or "").strip().lower() in set(skill_selection["banned_hooks"]) or not step_a_data.get("hook_type"):
            step_a_data["hook_type"] = skill_selection["hook_type"]
        if not str(step_a_data.get("flow_hook_prompt") or "").strip():
            step_a_data["flow_hook_prompt"] = skill_selection["flow_hook_prompt"]
    elif locked_scenes and isinstance(step_a_data, dict):
        step_a_data.setdefault("director_skill", skill_selection["director_skill"])
        step_a_data.setdefault("hook_type", skill_selection["hook_type"])
        step_a_data.setdefault("flow_hook_prompt", skill_selection["flow_hook_prompt"])

    if director_skill or (stickman and skill_selection["director_skill"] in DIRECTOR_SKILLS):
        step_a_data["director_skill"] = skill_selection["director_skill"]

    from hook_linter import pick_best_hook, score_hook, update_hook

    scenes_a = step_a_data.get("scenes") or []
    raw_candidates = step_a_data.get("hook_candidates")
    scored_candidates: list[dict] = []
    if not locked_scenes and not preserve_script and isinstance(raw_candidates, list) and scenes_a:
        picked = pick_best_hook(raw_candidates)
        scored_candidates = picked["candidates"]
        current = score_hook(scenes_a[0].get("narration") or "")
        max_words = word_budget_for_duration(duration)[2]
        for candidate in scored_candidates:
            if candidate["score"] >= current["score"] and len(candidate["hook"].split()) <= max_words:
                update_hook(scenes_a[0], candidate["hook"], force_subtitle=True)
                break

    if not locked_scenes:
        final_issues = _deterministic_script_issues(step_a_data, duration)
        if not critic_result["passed"]:
            final_issues.extend(f"Góp ý bản đầu — {issue}" for issue in critic_result["issues"] if issue not in final_issues)

    # --- STEP B: Visual Storyboard Director ---
    last_error = None
    project = None
    storyboard_model_used = ""
    for attempt in range(2):
        try:
            step_b_data, storyboard_model_used = _direct_storyboard_from_script(
                step_a_data, style, style_name, duration, motion_mode,
                render_mode=render_mode, skill_selection=skill_selection,
            )
            print(f"[STORYBOARD] Step B completed with model '{storyboard_model_used}'.", flush=True)
            merged = _merge_step_a_and_b(step_a_data, step_b_data, style, style_name)
            project = normalize(
                merged,
                style,
                style_name,
                "vi",
                duration,
                motion_mode=motion_mode,
                render_mode=render_mode,
            )
            break
        except ValueError as exc:
            last_error = str(exc)
            if "narration has" in last_error:
                break
    if project is None:
        raise ValueError(f"Invalid storyboard after 2 attempts: {last_error}")

    # Hard locked-script guard: prevent LLM Step B from ever inserting filler scenes or rewriting locked lines
    if locked_scenes:
        orig_scenes = list(step_a_data.get("scenes") or [])
        if len(project.get("scenes") or []) != len(orig_scenes):
            raise ValueError(
                f"locked_scenes count mismatch after Step B: expected {len(orig_scenes)}, got {len(project.get('scenes') or [])}"
            )
        for out_sc, src_sc in zip(project["scenes"], orig_scenes):
            for lock_key in (
                "narration", "subtitle_text", "highlight_words", "beat",
                "bgm_mode", "pause_after_ms", "overlay_labels", "card_template", "card_config",
            ):
                if lock_key in src_sc and src_sc[lock_key] is not None:
                    out_sc[lock_key] = src_sc[lock_key]

    if not scored_candidates and project.get("scenes"):
        cur_text = str(project["scenes"][0].get("narration") or "").strip()
        if cur_text:
            scored_candidates = [score_hook(cur_text)]

    final_hook_score = score_hook(str(project["scenes"][0].get("narration") or "")) if project.get("scenes") else score_hook("")

    from content_intelligence import apply_beat_micro_modulation, extract_fact_ledger
    from flow_director import build_flow_pro_prompt

    project["fact_ledger"] = extract_fact_ledger(str(idea or ""))
    apply_beat_micro_modulation(project)
    for sc in project.get("scenes") or []:
        if isinstance(sc, dict) and (sc.get("animate") or (sc.get("visual") or {}).get("mode") == "i2v"):
            sc["flow_pro_prompt"] = build_flow_pro_prompt(sc, mode="full_scene")
            sc["flow_bg_prompt"] = build_flow_pro_prompt(sc, mode="bg_only")

    bp = project.get("story_blueprint") if isinstance(project.get("story_blueprint"), dict) else {}
    raw_ca = step_a_data.get("content_analysis") if isinstance(step_a_data.get("content_analysis"), dict) else {}
    project["content_analysis"] = {
        "core_angle": str(raw_ca.get("core_angle") or bp.get("hook_paradox") or "").strip(),
        "twist_point": str(raw_ca.get("twist_point") or bp.get("twist_payoff") or "").strip(),
        "retention_plan": str(raw_ca.get("retention_plan") or bp.get("core_visual_metaphor") or "").strip(),
        "cta_strategy": str(raw_ca.get("cta_strategy") or bp.get("loop_bridge_check") or "").strip(),
    }
    project["hook_candidates"] = scored_candidates
    project["review_status"] = "draft_script"

    project["generation_meta"] = {
        "writer_model": writer_model_used,
        "critic_model": critic_model_used,
        "storyboard_model": storyboard_model_used,
        "render_mode": render_mode,
        "director_skill": project.get("director_skill"),
        "hook_type": project.get("hook_type"),
        "recommend_flow_hook": bool(project.get("flow_hook_prompt")),
        "hook_score": {
            "score": final_hook_score["score"],
            "passed": final_hook_score["passed"],
            "issues": final_hook_score["issues"],
        },
    }

    if not locked_scenes:
        if learning:
            project["generation_meta"]["retention_feedback"] = learning
        project["generation_meta"]["script_review"] = {
            "angles": _rank_angles(step_a_data.get("angle_options") or []),
            "issues": list(dict.fromkeys(final_issues)),
        }
    (destination.parent / "scenes").mkdir(parents=True, exist_ok=True)
    project.setdefault("pipeline", {}).setdefault("budget", {})["max_project_cost"] = max_project_cost
    atomic_json(destination, project)
    print(f"[DONE] {destination}")
    return destination


def build_longform_outline_prompt(idea: str, duration_min: int = 15, chapters: int = 10) -> str:
    """Tier-1 Showrunner prompt producing a cohesive 15-20+ min Vietnamese storytelling Story Bible."""
    target_words = duration_min * 165
    return (
        f"Bạn là Showrunner viết truyện hoạt hình dài 16:9 (tiết tấu chậm, sâu, giàu chi tiết giác quan & logic sinh tồn).\n"
        f"Ý tưởng gốc: {idea}\n"
        f"Thời lượng mục tiêu: {duration_min} phút (~{target_words} từ tiếng Việt) | Số chương: ĐÚNG {chapters} chương.\n"
        "Trả về JSON gồm:\n"
        "- title: Tiêu đề tiếng Việt hấp dẫn\n"
        "- stickman_cast: 3-5 nhân vật cố định (id, name, outfit_type, outfit_color, headgear, facial_hair, voice trong "
        "['vieneu:Thiện Minh', 'vieneu:Hải Đăng', 'vieneu:Trúc Ly', 'vieneu:Thanh Bình'])\n"
        "- location_bible: 10-15 địa điểm 16:9 tái sử dụng xuyên suốt (id, name, environment, lighting)\n"
        f"- chapters: mảng ĐÚNG {chapters} chương gồm (index, eyebrow, title, subtitle, day_label, resources, summary, "
        "survival_rule, emotional_beat, bgm_mood trong ['dark_suspense', 'upbeat_quirky', 'emotional_warm'], location_ids)."
    )


def build_longform_chapter_prompt(
    story_bible: dict,
    chapter_spec: dict,
    prev_summary: str = "",
    words_per_chapter: int = 260,
    *, survival: bool = False,
) -> str:
    """Tier-2 Chapter Writer prompt producing calm, richly detailed scenes for one chapter."""
    opening = (
        "Bạn là Biên kịch Kể Chuyện dài 16:9 (giọng trầm, chậm, nhấn nhá bằng '...' và '—', KHÔNG viết kiểu tóm tắt Shorts).\n"
        f"Dàn nhân vật cố định: {json.dumps(story_bible.get('stickman_cast') or [], ensure_ascii=False)}\n"
        f"Bối cảnh khả dụng: {json.dumps(story_bible.get('location_bible') or [], ensure_ascii=False)}\n"
        f"Tóm tắt chương trước: {prev_summary or '(Mở đầu câu chuyện)'}\n"
        f"Chương cần viết: {json.dumps(chapter_spec, ensure_ascii=False)}\n"
        f"Ngân sách từ: ~{words_per_chapter} từ.\n"
    )
    if survival:
        return opening
    return opening + (
        "Chia đều cho 1 cảnh mở chương + 3-5 cảnh minh họa (mỗi cảnh 50-80 từ giàu chi tiết).\n"
        "Trả về JSON {summary_after, scenes: [{narration, subtitle_text, location_id, shot_type, scene_mood_light, "
        "motion ('static' hoặc 'slow_zoom_in'), layout_type ('standard' hoặc 'whiteboard_side'), board_title, diagram_steps, "
        "active_speaker_id, stickman_overlay, sfx, pause_after_ms (400-650)}]}."
    )


def create_longform_project(
    idea: str,
    slug: str,
    duration_min: int = 15,
    chapters: int = 10,
    *,
    llm_fn=None,
) -> Path:
    """Generate a 16:9 calm-storytelling long-form project.json ($0 local schema + 2-tier LLM outline/chapters)."""
    safe_name(slug)
    if not str(idea or "").strip():
        raise ValueError("Provide an idea for the long-form project")
    if not 5 <= int(duration_min) <= 30:
        raise ValueError("duration_min must be between 5 and 30 minutes")
    if not 3 <= int(chapters) <= 15:
        raise ValueError("chapters must be between 3 and 15")

    destination = ROOT / "projects" / slug / "project.json"
    if destination.exists():
        raise ValueError(f"Project already exists: {destination}")

    def _call_json(prompt_text: str) -> dict:
        if llm_fn is not None:
            return llm_fn(prompt_text)
        return gemini_json(
            [{"text": prompt_text}],
            {"type": "object"},
            temperature=0.72,
            model_candidates=get_script_writer_models(),
        )

    story_bible = _call_json(build_longform_outline_prompt(idea, duration_min, chapters))
    outline_chapters = list(story_bible.get("chapters") or [])
    if not outline_chapters:
        raise ValueError("Story bible missing chapters list")

    words_per_chap = max(200, min(340, int(round((duration_min * 165) / max(1, len(outline_chapters))))))
    cast = list(story_bible.get("stickman_cast") or [])
    locations = list(story_bible.get("location_bible") or [])
    scenes: list[dict] = []
    bgm_segments: list[dict] = []
    prev_summary = ""
    last_mood = ""
    scene_num = 1

    bgm_file_map = {
        "dark_suspense": "bgm/dark_suspense.mp3",
        "upbeat_quirky": "bgm/upbeat_quirky.mp3",
        "emotional_warm": "bgm/emotional_warm.mp3",
    }

    for ci, ch in enumerate(outline_chapters, 1):
        ch_data = _call_json(build_longform_chapter_prompt(story_bible, ch, prev_summary, words_per_chap))
        prev_summary = str(ch_data.get("summary_after") or ch.get("summary") or prev_summary).strip()
        ch_scenes = list(ch_data.get("scenes") or [])
        if not ch_scenes:
            continue

        mood = str(ch.get("bgm_mood") or "dark_suspense").strip().lower()
        bgm_track = bgm_file_map.get(mood, "bgm/dark_suspense.mp3")
        card_sid = f"scene_{scene_num:02d}"
        if mood != last_mood:
            bgm_segments.append({"track": bgm_track, "start_scene": card_sid})
            last_mood = mood

        first_loc = str(ch.get("location_id") or (ch.get("location_ids") or [""])[0] or (locations[0]["id"] if locations else "")).strip()
        card_accent = {"dark_suspense": "#F97316", "upbeat_quirky": "#38BDF8", "emotional_warm": "#FACC15"}.get(mood, "#F97316")
        card_nar = str(ch.get("card_narration") or f"{ch.get('eyebrow') or f'Chương {ci}'}: {ch.get('title') or ''}.").strip()
        scenes.append({
            "id": card_sid,
            "beat": "setup",
            "phase": "twist" if mood == "emotional_warm" else "tension",
            "location_id": first_loc,
            "calm_story": True,
            "chapter_card": {
                "eyebrow": str(ch.get("eyebrow") or f"CHƯƠNG {ci}").strip(),
                "title": str(ch.get("title") or f"Chương {ci}").strip(),
                "subtitle": str(ch.get("subtitle") or "").strip(),
                "accent": card_accent,
            },
            "narration": card_nar,
            "subtitle_text": str(ch.get("card_subtitle") or card_nar).strip(),
            "sfx": "boom_deep" if ci == 1 else "ui_chime",
            "pause_after_ms": 500,
        })
        scene_num += 1

        hud_day = str(ch.get("day_label") or "").strip()
        hud_res = ch.get("resources") if isinstance(ch.get("resources"), list) else []
        hud_cfg = {"day": hud_day, "resources": [str(r) for r in hud_res[:3]]} if (hud_day or hud_res) else None

        for sc in ch_scenes:
            if not isinstance(sc, dict):
                continue
            sid = f"scene_{scene_num:02d}"
            nar = str(sc.get("narration") or "").strip()
            if not nar:
                continue
            motion = str(sc.get("motion") or "static").strip().lower()
            if motion not in {"static", "slow_zoom_in", "pan_left", "pan_right"}:
                motion = "static"
            entry: dict = {
                "id": sid,
                "beat": "twist" if mood == "emotional_warm" else "setup",
                "phase": "twist" if mood == "emotional_warm" else "tension",
                "location_id": str(sc.get("location_id") or first_loc).strip(),
                "shot_type": str(sc.get("shot_type") or "medium_scene").strip(),
                "scene_mood_light": str(sc.get("scene_mood_light") or "night_blue").strip(),
                "motion": motion,
                "transition": "cut",
                "calm_story": True,
                "narration": nar,
                "subtitle_text": str(sc.get("subtitle_text") or nar).strip(),
                "pause_after_ms": max(380, min(650, int(sc.get("pause_after_ms") or 460))),
            }
            if sc.get("sfx"):
                entry["sfx"] = str(sc["sfx"]).strip()
            if hud_cfg:
                entry["survival_hud"] = hud_cfg
            if sc.get("layout_type") == "whiteboard_side":
                entry["layout_type"] = "whiteboard_side"
                entry["board_title"] = str(sc.get("board_title") or "").strip()
                steps = sc.get("diagram_steps") or sc.get("board_diagram") or []
                entry["board_diagram"] = list(steps)
                entry["diagram_steps"] = list(steps)
                entry["board_hide_bullets"] = True
            if sc.get("active_speaker_id"):
                entry["active_speaker_id"] = str(sc["active_speaker_id"]).strip()
            if isinstance(sc.get("stickman_overlay"), list):
                entry["stickman_overlay"] = sc["stickman_overlay"]
            scenes.append(entry)
            scene_num += 1

    project = {
        "engine": "media",
        "style_ref": "stickman_2d_on_3d",
        "director_skill": "skill_whiteboard_explainer",
        "meta": {
            "title": str(story_bible.get("title") or idea).strip(),
            "language": "vi",
            "aspect_ratio": "16:9",
            "format": "long_16_9",
            "pacing": "storytelling",
            "width": 1920,
            "height": 1080,
            "voice": "vieneu:Thiện Minh",
            "voiceRate": "-2%",
            "targetDurationSec": int(duration_min) * 60,
        },
        "pipeline": {
            "i2v": {"missing_clip_policy": "camera_fallback"},
            "budget": {"max_project_cost": 0.0},
        },
        "audio": {
            "bgm_volume_db": -23,
            "bgm_segments": bgm_segments or [{"track": "bgm/dark_suspense.mp3", "start_scene": "scene_01"}],
        },
        "stickman_cast": cast,
        "location_bible": locations,
        "scenes": scenes,
    }
    (destination.parent / "scenes").mkdir(parents=True, exist_ok=True)
    atomic_json(destination, project)
    print(f"[DONE] Long-form project: {destination} ({len(outline_chapters)} chapters, {len(scenes)} scenes)")
    return destination


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--idea", required=True)
    parser.add_argument("--style", required=True)
    parser.add_argument("--slug", required=True)
    parser.add_argument("--lang", default="vi")
    parser.add_argument("--duration", type=int, default=45)
    parser.add_argument("--motion-mode", choices=["hybrid", "full_motion"], default="hybrid")
    parser.add_argument("--director-mix", action="store_true")
    parser.add_argument("--director-skill", choices=director_catalog())
    args = parser.parse_args()
    create_project(args.idea, args.style, args.slug, args.lang, args.duration, motion_mode=args.motion_mode, director_mix=args.director_mix, director_skill=args.director_skill)


if __name__ == "__main__":
    main()
