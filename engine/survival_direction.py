"""Direct shots from events, with explicit overrides for authored or generated stories."""
import re

EVENTS = {
    "blackout": "cả thành phố tắt",
    "message": "anh đừng xuống hầm",
    "call": "tôi bấm gọi lại",
    "knock": "cốc. cốc. cốc",
    "stairs": "ngay cầu thang thoát hiểm",
    "warning": "anh ơi...",
    "inventory": "chúng tôi mở cuốn sổ cũ",
    "tap": "mai thử mở một vòi",
    "map": "mai lấy tờ giấy, vẽ",
    "queue": "trong sân trường",
    "father": "một người cha trong hàng",
    "supply": "tôi nhận sáu chai",
    "signal": "nhấp nháy ba lần. rồi",
    "letter": "nét chữ của mẹ",
    "fan": "chiếc quạt trên trần",
    "power": "một tiếng tách",
    "city": "hàng nghìn ô cửa",
    "reply": "mai gõ ba tiếng",
    "cta": "bình luận bên dưới",
}
DETAILS = {
    "blackout": "blackout", "message": "phone", "call": "call", "inventory": "notebook",
    "tap": "tap", "map": "map", "supply": "water", "signal": "signal", "letter": "letter",
    "fan": "fan", "power": "power", "city": "city", "cta": "cta",
}
ACTIONS = {
    "knock": "knock", "stairs": "rest", "warning": "talk", "reply": "knock",
    "father": "talk", "queue": "wait",
}


def direct(scene, line, sample):
    text = scene["narration"].lower()
    event = line.get("event") or (next((k for k, phrase in EVENTS.items() if phrase in text), "") if sample else "")
    scene["event"] = event
    lead = scene["stickman_overlay"][0]
    state = scene["survival_state"]
    location = scene["location_id"]
    if not sample and "location_id" not in line:
        from locations_2d import LOCATIONS_BY_ID
        from survival_art import PLACES
        for keyword, place in (("rừng","forest"),("bãi biển","beach"),("bếp","kitchen"),("trạm y tế","clinic"),
                               ("đường phố","city_street"),("cầu thang","stairs"),("cửa nhà","door")):
            if keyword in text and (place in LOCATIONS_BY_ID or place in PLACES):
                location = place
                break
    if sample:
        if (scene["chapter"] == 1 and "hành lang" in text) or event in ("knock", "reply"):
            location = "door"
        if event in ("stairs", "warning") or "thang máy" in text:
            location = "stairs"
        elif "ông hải mở" in text or "radio" in text and "ông hải" in text:
            location = "hai"
        elif "bến phà" in text or "xuồng" in text:
            location = "ferry"
        elif "bờ sông" in text or "cửa sổ" in text:
            location = "window"
        elif "cổng trường" in text or "xe bị chậm" in text:
            location = "gate"
        elif scene["chapter"] == 4 and state["location"] == "city_street" and "tôi đi qua" not in text:
            location = "school"
        elif state["location"] == "office_open":
            location = "hall"
        if scene["chapter"] == 1 and ("về nhà" in text or "đôi giày" in text or "vệt nước" in text):
            location = "living_room"
        if event in ("fan", "power", "cta"):
            location = "living_room"
        if event in ("stairs", "reply") and len(scene["stickman_overlay"]) == 1:
            lead["position"] = "left"
            scene["stickman_overlay"].append({"character_id": "mai", "position": "right", "facing": "left"})
    scene["location_id"] = location
    state["location"] = location
    detail = line.get("detail", DETAILS.get(event))
    action = line.get("action", ACTIONS.get(event, ""))
    if not action:
        for name, terms in (
            ("run", "lao ra|chạy về|chạy lên"), ("walk", "đi bộ|đi qua|đi dọc|trở về|đi tới|xuống tầng"),
            ("write", "viết|ghi |kẻ lại|vẽ "), ("carry", "khiêng|mang |xách|nhấc"),
            ("look", "nhìn|quan sát|nghe|đọc"), ("point", "chỉ cho|chỉ vào|chỉ về"),
        ):
            if re.search(terms, text):
                action = name
                break
    if not detail and sample:
        for name, terms in (
            ("water", "mười hai chai|gạch một nét|đếm lại|chúng tôi dùng thêm"),
            ("tap", "hứng nước|ùng ục trong đường ống"), ("radio", "radio|bản tin"), ("clock", "kim giây|đồng hồ|báo thức"),
            ("signal", "đốm sáng xuất hiện|ba nhịp chớp"), ("calendar", "đến giữa tháng|ngày thứ hai mươi"),
            ("note", "mảnh giấy|tờ danh sách|dòng chữ|dấu hỏi"), ("river", "bên kia sông|đốm sáng đã biến mất"),
        ):
            if re.search(terms, text):
                detail = name
                break
    if state["day"] == 30:
        scene["scene_mood_light"] = "night_blue" if event == "fan" else "warm_lit"
    if event == "cta":
        scene["pause_after_ms"] = 1800
    if event == "reply":
        scene["pause_after_ms"] = 1000
    if scene.get("chapter_card"):
        return
    scene["action"] = action
    if action in ("look","point","write"):
        scene["background_view"] = "window_side" if action == "look" else "over_shoulder"
    if line.get("motion"):
        scene["motion"] = line["motion"]
    if detail:
        scene.update(detail=detail, shot_type="macro_object_only", motion="slow_zoom_in")
        return
    if event in ("warning", "stairs", "reply") or "mai đọc" in text:
        mai = scene["stickman_overlay"][-1]
        if mai["character_id"] == "mai":
            mai.update(expression={"stairs":"exhausted","warning":"scared","reply":"happy"}.get(event,"teary"),
                       pose="sitting" if event == "stairs" else "standing")
            lead["facing"] = "right"
    if event == "reply":
        scene["stickman_overlay"][-1]["pose"] = "pointing_side"
    if event == "knock":
        lead.update(expression="scared", pose="pointing_side", facing="right")
    elif action in ("walk", "run"):
        lead.update(pose="standing", facing="right")
    elif action in ("write", "look", "point", "carry"):
        lead["pose"] = {"write":"leaning", "look":"leaning", "point":"pointing_side", "carry":"standing"}[action]
        lead["facing"] = "right"
        if action == "write":
            lead["prop"] = "book"
    elif "?" in text or "tôi hỏi" in text:
        lead.update(pose="shrug", expression="confused")
    if "bật cười" in text or "nhẹ nhõm" in text:
        lead["expression"] = "happy"
    if event == "warning" or (action=="look" and not state.get("partner")):
        scene["shot_type"] = "close_reaction"
    elif action in ("walk", "run", "carry"):
        scene.update(shot_type="wide_world", motion="pan_right")
    elif action in ("look", "write", "point") or event in ("knock", "reply"):
        scene["motion"] = "slow_zoom_in"
    elif scene["chapter"] == 1 and "chìa khóa" in text:
        scene["action"] = "run"
    if location in ("school", "gate", "hall", "ferry"):
        scene["background_view"] = "wide"

