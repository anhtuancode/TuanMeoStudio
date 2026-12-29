"""Offline Vietnamese story planning for the shared 2D-on-3D renderer."""
import re
import unicodedata

from shots import local_project

# The catalog identifiers follow remotion/src/stage3d. Keep stable across project revisions.
PLACES = {
    "cafe":"quán cà phê|quán cafe|cà phê|cafe|quầy pha chế",
    "living":"phòng khách|sofa|ghế sô pha|ở nhà|về nhà|nhà mình",
    "bedroom":"phòng ngủ|giường|mất ngủ|thức khuya|chăn|gối",
    "kitchen":"nhà bếp|nấu ăn|bếp", "desk":"bàn làm việc|bàn học",
    "balcony":"ban công", "office":"văn phòng|công sở|công ty|đi làm",
    "meeting":"phòng họp|cuộc họp|họp nhóm", "boss":"phòng giám đốc",
    "lift":"thang máy", "market":"siêu thị", "shop":"cửa hàng tiện lợi|cửa hàng",
    "mall":"trung tâm thương mại", "checkout":"quầy thanh toán|quầy thu ngân",
    "restaurant":"nhà hàng", "streetfood":"vỉa hè|quán phở",
    "street":"đường phố|đường đi|trên đường|xe máy|xe đạp",
    "junction":"ngã tư|đèn đỏ", "parking":"bãi xe|gửi xe", "fuel":"cây xăng|đổ xăng",
    "car":"ô tô|xe hơi|trong xe|lên xe|lái xe", "bus":"xe buýt", "taxi":"taxi",
    "bank":"ngân hàng", "atm":"cây atm|rút tiền|atm",
    "school":"lớp học|trường học", "library":"thư viện", "park":"công viên",
    "hospital":"bệnh viện", "airport":"sân bay",
}
ACTIONS = {
    "drink":"uống cà phê|uống nước|uống ly|nhấp ngụm|uống",
    "put_down":"đặt ly|đặt cốc", "wallet":"mở ví|lấy ví|rút ví|ví trống",
    "cash":"đưa tiền|trả tiền mặt|tiền mặt", "card":"quẹt thẻ|thanh toán thẻ|trả bằng thẻ",
    "scan":"quét mã|quét qr|mã qr|qr", "take_phone":"lấy điện thoại|rút điện thoại|mở điện thoại|mở máy",
    "scroll":"lướt|xem điện thoại|xem số dư|số dư|tài khoản|tin nhắn|thông báo|mua hàng online|giỏ hàng|freeship|miễn phí vận chuyển|đặt hàng",
    "call":"gọi điện|nghe điện thoại|nghe máy", "typing":"gõ phím|gõ máy|đánh máy|laptop",
    "delivery":"nhận hàng|giao hàng|nhận hộp|nhận bưu kiện", "unbox":"mở hộp|bóc hộp|khui hàng",
    "door":"mở cửa|đóng cửa", "chair":"kéo ghế|ngồi xuống|ngồi trên|ngồi vào",
    "enter_car":"lên xe hơi|lên ô tô|vào xe|lên xe", "drive":"lái xe|lái ô tô|lái xe hơi",
    "ride":"đi xe máy|chạy xe máy|lái xe máy", "handshake":"bắt tay",
    "handover":"trao đồ|đưa điện thoại|đưa đồ", "eat":"ăn bánh|ăn sáng|ăn cơm|ăn trưa",
}
MOTIONS = {
    "walk":"đi bộ|bước vào|bước tới|bước đi|vào thư viện|ghé cây xăng|về nhà", "run":"chạy bộ|chạy nhanh|chạy",
    "jump":"nhảy", "sit":"ngồi", "stand":"đứng dậy|đứng lên", "point":"chỉ tay|chỉ vào",
    "wave":"vẫy tay", "fold":"khoanh tay", "head_hold":"ôm đầu", "sigh":"thở dài|thở phào",
    "think":"suy nghĩ|phân vân|tự hỏi|mất ngủ", "laugh":"cười lớn|bật cười", "cry":"khóc",
    "greet":"chào", "nod":"gật đầu", "disagree":"lắc đầu", "look":"nhìn quanh",
    "startle":"giật mình|sốc|bất ngờ", "explain":"giải thích|vì sao|tại sao",
}
MOODS = {10:"sốc|hết tiền|mất tiền|bị trừ|giật mình",9:"bất ngờ|ngạc nhiên",
         18:"phân vân|tại sao|vì sao|thắc mắc",7:"buồn|thất vọng",12:"lo lắng|căng thẳng",
         17:"tức giận|nổi giận",21:"buồn ngủ|mất ngủ|mệt mỏi",29:"thở phào|nhẹ nhõm",
         5:"háo hức|phấn khích",3:"cười|vui|mừng",27:"nhận ra|chợt hiểu"}
PEOPLE = {2:"nhân viên văn phòng|anh nhân viên",3:"nữ nhân viên|cô nhân viên",
          4:"sinh viên nam",5:"sinh viên nữ",6:"chú hùng",7:"cô mai",8:"bà lan|bà cụ",
          11:"giám đốc|sếp",12:"tài xế",13:"doanh nhân"}
PAIR = {"cash","delivery","handover","handshake"}
UNSUPPORTED = "phi thuyền|du hành vũ trụ|khủng long|tàu ngầm|máy bay chiến đấu|bơi lội|đánh đàn|trượt tuyết|cưỡi ngựa|đánh nhau|cầm súng|hút thuốc"


def normalize(text):
    value = unicodedata.normalize("NFD", text.casefold()).replace("đ", "d")
    return "".join(c for c in value if not unicodedata.combining(c))


def matches(text, choices):
    result = []
    for key, words in choices.items():
        for token in words.split("|"):
            for match in re.finditer(r"(?<!\w)" + re.escape(normalize(token)) + r"(?!\w)", text):
                result.append((match.start(), -len(token), key))
    end = -1
    for start, length, key in sorted(result):
        if start >= end:
            yield key
            end = start - length


def shopping_context(content):
    from quality_check import parse_vietnamese_number_spans
    text = normalize(content)
    if not re.search(r"\b(tien ship|phi ship|phi van chuyen|freeship)\b", text):
        return None
    # A bare "trăm nghìn" is a common spoken abbreviation for "một trăm nghìn".
    spans = parse_vietnamese_number_spans(content)
    amounts = {int(s["value"]) for s in spans if s["value"] >= 1000}
    for match in re.finditer(r"\btrăm\s+nghìn\b", content, flags=re.I):
        if not any(s["start_char"] <= match.start() < s["end_char"] for s in spans):
            amounts.add(100000)
    if len(amounts)<2:
        return None
    extra = max(amounts)
    shipping = r"\b(?:tien ship|phi ship|phi van chuyen)\b"
    fees = set()
    for span in spans:
        before = normalize(content[:span["start_char"]]).strip()
        after = normalize(content[span["end_char"]:]).strip()
        if re.match(shipping, after) or re.search(shipping + r"(?: la)?$", before):
            fees.add(int(span["value"]))
    if len(fees) != 1 or not re.search(r"mua (them|do)|chi them|moi them",text):
        return None
    fee = fees.pop()
    if fee <= 0 or fee >= extra or amounts - {fee, extra, extra-fee}:
        return None
    return fee,extra


def shopping_beat(text, prices):
    fee,extra = prices
    money = lambda n: f"{n:,}".replace(",",".")+"đ"
    diff = money(extra-fee)
    title, note, prefer, motion, mood = "Giỏ hàng", "Bạn chọn cách nào?", None, "shrug", 18
    if "mien phi van chuyen" in text or "freeship" in text:
        title,note,motion,mood = "Miễn phí vận chuyển", "Thêm món vào giỏ", "scroll", 5
    elif "gia khong dong" in text or "hieu ung" in text:
        title,note,motion,mood = "Hiệu ứng giá 0 đồng", "Miễn phí vẫn có thể tốn tiền", "head_hold", 10
    elif "dau vi" in text or "mat trang" in text:
        title,note,motion,mood = "Phí giao hàng", "Chỉ trả phí, không thêm món", "wallet", 7
    elif "keo hoi" in text or "ao giac" in text:
        title,note,motion,mood = "Ưu đãi", "Mua thêm để được freeship", "thumb", 26
    elif "lo " in text or "moi them" in text:
        title,note,prefer,motion,mood = "Chi thêm", "Tốn thêm "+diff, "right", "startle", 10
    elif "tra thang" in text or "tiet kiem" in text:
        title,note,prefer,motion,mood = "Chọn trả phí ship", "Tiết kiệm "+diff, "right", "point", 27
    elif "vi" in text and "mua" in text:
        title,note,motion,mood = "Trước khi thanh toán", "Bạn có cần món đó không?", "wallet", 18
    elif "mua" not in text and "ship" not in text:
        return None
    mode = {"scroll":"cart","head_hold":"zero","thumb":"offer","wallet":"wallet",
            "startle":"difference","point":"saving"}.get(motion,"choice")
    return ({"title":title,"left":money(extra),"right":money(fee),"note":note,"prefer":prefer,
             "mode":mode}, motion,mood)


def analyze(content, character=None):
    lines = [s.strip() for s in re.split(r"[\n]+|(?<=[.!?])\s+", content) if s.strip()]
    expanded = []
    for line in lines:
        # Preserve narration while splitting consecutive actions into independent beats.
        parts = re.split(r"(?i)(?<=,)\s+|\s+(?=rồi\b|sau đó\b|tiếp theo\b|và\b)", line)
        for i, part in enumerate(parts):
            if i and not list(matches(normalize(part), {**ACTIONS, **MOTIONS})):
                expanded[-1] += " " + part
            elif i and not list(matches(normalize(expanded[-1]), {**ACTIONS, **MOTIONS})) and not part.lower().startswith(("rồi ","sau đó ","tiếp theo ")):
                expanded[-1] += " " + part
            else:
                expanded.append(part)
    lines = expanded
    if not lines or len(lines) > 40 or any(len(s)>350 for s in lines):
        raise ValueError("Nhập 1–40 câu, tối đa 350 ký tự mỗi câu.")
    full = normalize(content)
    prices = shopping_context(content)
    main = character if character is not None else next(matches(full, PEOPLE), 0)
    if type(main) is not int or not 0 <= main < 16:
        raise ValueError("Nhân vật không hợp lệ.")
    place = next(matches(full, PLACES), "living")
    if place == "living" and "qr" in full and not list(matches(full, PLACES)):
        place = "checkout"
    light = "day"
    result = []
    seated = False
    for line in lines:
        text = normalize(line)
        if next(matches(text, {"unsupported":UNSUPPORTED}), None):
            raise ValueError("Kho chưa có bối cảnh hoặc hành động cho câu này. " + line)
        places = list(matches(text, PLACES))
        if places:
            if place != places[-1]:
                seated = False
            place = places[-1]
        if re.search(r"\b(dem|toi muon|nua dem|mat ngu|thuc khuya)\b", text):
            light = "night"
        elif "hoang hon" in text:
            light = "sunset"
        elif "troi mua" in text:
            light = "rain"
        elif "buoi sang" in text or "ban ngay" in text:
            light = "day"
        mood = next(matches(text, MOODS), 3 if "uống" in line.lower() else 0)
        actions = list(matches(text, ACTIONS))
        motion = next(matches(text, MOTIONS), "explain")
        action = actions[0] if actions else None
        if action in {"chair","enter_car","drive","ride"}:
            seated = True
        elif motion in {"walk","run","stand","jump"} or action in PAIR:
            seated = False
        if action == "scan" and not places and not result:
            place = "checkout"
        actors = [main]
        if action in PAIR:
            partner = 10 if action == "delivery" else 1 if place == "cafe" else 9
            actors.append(partner if main != partner else 0)
        camera = 12 if len(actors)>1 else 3 if action else 13 if mood in (10,9,29) else 0
        if action in {"drink","eat","delivery"} and mood == 0:
            mood = 3
        if action == "scan" and mood == 0:
            mood = 1
        scene = {"location":place,"light":light,"actors":actors,"camera":camera,
                 "acting":[{"mood":mood,"gaze":1 if action else 0}],
                 "actions":[{"interaction":action} if action else {"motion":motion} for _ in actors]}
        if action == "typing" and "mo laptop" in text:
            scene["actions"][0]["opening"] = True
        if action == "wallet" and ("vi trong" in text or "het tien" in text):
            scene["actions"][0]["empty"] = True
            scene["acting"][0]["mood"] = 10
        if seated and action not in {"chair","enter_car"}:
            scene["actions"][0]["seated"] = True
        if motion in {"walk","run"} and not action:
            scene["directions"] = [2]
            scene["actions"][0]["distance"] = 1.15
        if action == "ride":
            scene["vehicle"] = 0
            scene["directions"] = [2]
        beat = shopping_beat(text,prices) if prices else None
        if beat:
            card,gesture,emotion = beat
            scene["comparison"] = card
            scene["camera"] = 3
            scene["move"] = "dolly_in" if gesture in {"head_hold","startle"} else "still"
            scene["actions"] = [{"interaction":gesture} if gesture in {"wallet","scroll"} else {"motion":gesture}]
            scene["actors"] = [main]
            scene["acting"] = [{"mood":emotion,"gaze":1 if gesture in {"scroll","wallet"} else 0}]
            if gesture=="scroll":
                scene["actions"][0]["label"] = "Thêm món"
        result.append({"narration":line,"stage":scene})
    return result


def stage_project(content, character=None):
    rows = analyze(content, character)
    project = local_project(rows[0]["narration"][:100], [row["narration"] for row in rows])
    project["engine"] = "remotion"
    project["director_skill"] = "que-multi-topic"
    project["pipeline"].pop("local_2d")
    project["pipeline"]["stage3d"] = {"version":1,"character":character}
    for scene, row in zip(project["scenes"], rows, strict=True):
        scene.pop("stickman_overlay")
        scene["stage3d"] = row["stage"]
    return project


def usage(project):
    keys = set()
    for scene in project["scenes"]:
        spec = scene["stage3d"]
        keys.add("locations:" + str(list(PLACES).index(spec["location"])))
        keys.add("cameras:" + str(spec["camera"]))
        keys.update("cast:" + str(i) for i in spec["actors"])
        keys.update("expressions:" + str(f["mood"]) for f in spec["acting"])
        if "vehicle" in spec:
            keys.add("vehicles:" + str(spec["vehicle"]))
        for action in spec["actions"]:
            if "interaction" in action:
                keys.add("interactions:" + str(list(ACTIONS).index(action["interaction"])))
            elif "motion" in action:
                from stage_qa import MOTION_ORDER
                keys.add("motions:" + str(MOTION_ORDER.index(action["motion"])))
    return keys
