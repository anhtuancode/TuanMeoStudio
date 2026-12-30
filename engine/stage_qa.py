"""Validate the authored scene before synthesis and audit the rendered sequence."""
import math
from stage3d import PLACES, PAIR, ACTIONS

MOTION_ORDER = "idle breathe blink look weight nod tilt stretch walk run jump back turn sidestep sneak skip stop step sit stand bend crouch kneel lean point wave fold scratch reach raise shrug clap thumb count startle recoil head_hold sigh laugh cry cheer shiver relax think agree disagree explain listen greet argue phone drink grab release type scroll pay open eat carry".split()
MOTIONS = set(MOTION_ORDER)


def validate_scene(spec):
    actors = spec.get("actors", [])
    if not 1 <= len(actors) <= 5 or any(type(a) is not int or a not in range(16) for a in actors):
        raise ValueError("Thiếu nhân vật hoặc mã nhân vật sai.")
    if len(set(actors)) != len(actors):
        raise ValueError("Một nhân vật bị lặp trong cảnh.")
    if spec.get("location") not in PLACES or spec.get("light") not in {"day","night","rain","sunset"}:
        raise ValueError("Thiếu bối cảnh hoặc ánh sáng.")
    card = spec.get("comparison")
    if card is not None and (not isinstance(card,dict) or any(
            not isinstance(card.get(k),str) or not 1<=len(card[k])<=64 for k in ("title","left","right","note"))
            or card.get("prefer") not in (None,"left","right")
            or card.get("mode") not in (None,"wallet","cart","offer","zero","saving","difference","choice")):
        raise ValueError("Bảng so sánh không hợp lệ.")
    camera = spec.get("camera")
    if "director" in spec:
        rules = spec["director"]
        if not isinstance(rules,dict) or type(rules.get("shot_sec")) not in (int,float) or not .8<=rules["shot_sec"]<=3:
            raise ValueError("Nhịp dựng không hợp lệ.")
        if any(type(rules.get(key)) is not bool for key in ("wide","reaction")):
            raise ValueError("Phong cách không hợp lệ.")
    overrides = spec.get("shot_cameras",{})
    if not isinstance(overrides,dict) or any(k not in {"0","1"} or type(v) is not int or v not in range(15) for k,v in overrides.items()):
        raise ValueError("Góc shot không hợp lệ.")
    for override in overrides.values():
        validate_scene({**spec,"camera":override,"shot_cameras":{}})
    if type(camera) is not int or camera not in range(15):
        raise ValueError("Góc máy không hợp lệ.")
    if camera in {4,12} and len(actors)!=2:
        raise ValueError("Góc này cần hai nhân vật.")
    if len(spec.get("actions",[])) != len(actors) or not spec.get("acting"):
        raise ValueError("Thiếu động tác hoặc biểu cảm.")
    for face in spec["acting"]:
        if face.get("mood",0) not in range(30):
            raise ValueError("Biểu cảm không hợp lệ.")
    for action in spec["actions"]:
        kind = action.get("interaction")
        if kind is not None and kind not in ACTIONS:
            raise ValueError("Tương tác chưa hỗ trợ.")
        if kind in PAIR and (len(actors)!=2 or any(a.get("interaction")!=kind for a in spec["actions"])):
            raise ValueError("Tương tác cần hai người cùng tham gia.")
        if not kind and action.get("motion") not in MOTIONS:
            raise ValueError("Động tác chưa hỗ trợ.")
        if action.get("empty") and kind=="drink":
            raise ValueError("Không thể uống từ ly rỗng.")
        if camera in {6,7} and kind not in {"scan","take_phone","scroll"}:
            raise ValueError("Góc cận điện thoại cần hành động dùng điện thoại.")
        if not math.isfinite(action.get("distance",0)) or abs(action.get("distance",0))>2:
            raise ValueError("Quãng đường vượt giới hạn khung.")
    if spec.get("vehicle",0) not in range(8):
        raise ValueError("Phương tiện không hợp lệ.")


def validate_plan(clips, timeline):
    if not clips or sum(c["frames"] for c in clips)!=timeline["total_frames"]-5:
        raise ValueError("Thời lượng hình lệch giọng.")
    prior = None
    for clip in clips:
        validate_scene(clip)
        if not 0<=clip["from"]<=clip["to"]<=1 or clip["frames"]<=0:
            raise ValueError("Mốc chuyển động sai.")
        if clip["from"] and (not prior or prior["to"]>=clip["from"] or prior["actors"]!=clip["actors"]):
            raise ValueError("Chuyển góc làm mất liên tục hành động.")
        prior = clip
