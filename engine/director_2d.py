"""Opt-in direction for local 2D dialogue. Keeps user narration and locked shots."""
import re
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from shots import validate_shots

INK = "#152b42"
PAPER = "#fff9ec"
GOLD = "#ffba48"
TEAL = "#127674"
RED = "#c43d3c"


def beats(line, first=False):
    """shortcut: Vietnamese office cues, extend when other settings have artwork."""
    text = line.casefold()
    if first and len(line) <= 42 and re.search(r"phút|giờ|tiếng", text) and re.search(r"mất|tốn|hết", text):
        return [("hook", "")]
    if "đặt lịch" in text:
        return [("boss", ""), ("calendar", "đặt lịch")]
    if "nhắn" in text and "sếp" in text and len(line) <= 46:
        return [("phone", "")]
    if "đồng hồ" in text and "năm phút" in text:
        return [("look", ""), ("clock", "đúng" if "đúng" in text else "đồng hồ")]
    if "sáu mươi" in text and "năm phút" in text and "mười hai người" in text:
        return [("math", "")]
    if re.search(r"\b12 người|mười hai người", text):
        return [("people", "")]
    if "hỏi" in text or "?" in text:
        return [("pair", ""), ("reply", "một dòng" if "một dòng" in text else "")]
    if "sếp" in text:
        return [("boss", "")]
    return [("wide" if first else "host", "")]


def plan(lines):
    return [beats(line, i == 0) for i, line in enumerate(lines)]


@lru_cache(maxsize=12)
def font(size):
    for name in ("arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    raise ValueError("Cần font Arial Bold hoặc DejaVu Sans Bold cho chữ tiếng Việt.")


def label(draw, text, y, size, color=PAPER):
    while size > 22 and draw.textlength(text, font=font(size)) > 552:
        size -= 2
    draw.text((332, y), text, fill=color, font=font(size), anchor="mm")


def clock(d, x, y, r, minute):
    import math
    d.ellipse((x-r,y-r,x+r,y+r), PAPER, INK, 10)
    for i in range(12):
        a = math.tau*i/12
        dx, dy = math.sin(a), -math.cos(a)
        d.line((x+dx*r*.76,y+dy*r*.76,x+dx*r*.9,y+dy*r*.9), INK, 6)
    d.line((x,y,x+r*.41,y), INK, 15)
    a = math.tau*minute/60
    d.line((x,y,x+r*.71*math.sin(a),y-r*.71*math.cos(a)), RED, 11)
    d.ellipse((x-12,y-12,x+12,y+12), INK)


def cover(line):
    img = Image.new("RGB", (720,1280), INK)
    d = ImageDraw.Draw(img)
    d.ellipse((-100,75,764,939), "#204459")
    parts = re.split(r"[,;.!?]", line, maxsplit=1)
    label(d, parts[0].upper(), 212, 68)
    clock(d,332,510,195,5 if "năm phút" in line.casefold() else 0)
    label(d,parts[-1].strip(" !.").upper(), 826, 76, GOLD)
    return img

def card(view, line):
    img = Image.new("RGB", (720,1280), INK)
    d = ImageDraw.Draw(img)
    if view in ("phone","calendar"):
        d.rounded_rectangle((86,122,578,915),66,"#0b1a29", "#65949e",8)
        d.rounded_rectangle((105,144,559,894),48,PAPER)
        d.rounded_rectangle((257,151,407,175),12,INK)
        if view == "phone":
            label(d,"TIN NHẮN",265,40,TEAL)
            d.rounded_rectangle((132,359,524,640),38,TEAL)
            words = line.split(",",1)
            label(d,words[0].strip(),428,42)
            if len(words) > 1:
                label(d,words[-1].strip(),523,38)
            label(d,"•••",749,58,INK)
        else:
            label(d,"LỊCH MỚI",257,48,RED)
            d.rounded_rectangle((151,342,513,624),20,"#f1e1cc")
            d.rectangle((151,342,513,406),RED)
            for x in range(192,490,65):
                for y in range(450,604,57):
                    d.ellipse((x-15,y-15,x+15,y+15),TEAL if (x,y)==(322,507) else "#c2baa9")
            label(d,"HỌP",747,64,INK)
    elif view == "clock":
        clock(d,332,497,243,5)
        label(d,"5 PHÚT",823,86,GOLD)
    elif view == "people":
        d.rounded_rectangle((234,136,430,882),78,"#d8ad70","#fac878",6)
        for x in (141,523):
            for i in range(6):
                y = 197 + i*125
                d.rounded_rectangle((x-44,y-40,x+44,y+40),21,TEAL)
                d.ellipse((x-31,y-31,x+31,y+31),PAPER,INK,4)
                d.rectangle((x+100 if x<300 else x-140,y-22,x+140 if x<300 else x-100,y+22),PAPER)
        d.ellipse((268,429,396,557),GOLD,INK,4)
        label(d,"12",493,74,INK)
    elif view == "math":
        label(d,"12 NGƯỜI",265,68)
        label(d,"× 5 PHÚT",473,70,GOLD)
        d.line((95,585,565,585),PAPER,5)
        label(d,"60 PHÚT",746,92,GOLD)
    return img


def office(view):
    img = Image.new("RGB", (720,1280), "#d5e9e4")
    d = ImageDraw.Draw(img)
    d.polygon([(0,785),(720,785),(720,1280),(0,1280)],"#c7a482")
    for i in range(0,800,120):
        d.line((i,785,360+(i-360)*2,1280),"#b59373",4)
    d.rectangle((0,764,720,792),"#84a9a5")
    if view == "boss":
        d.rounded_rectangle((60,120,644,565),22,INK)
        d.rectangle((76,137,628,548),"#28625f")
        for i in range(3):
            d.line((122,222+i*78,300+i*42,222+i*78),"#a2d6c6",12)
        d.rectangle((490,210,570,279),GOLD)
    else:
        x = 245 if view in ("look","reply") else 42
        d.rectangle((x,100,x+448,570),INK)
        d.rectangle((x+13,115,x+435,554),"#9bd8ed")
        for i in range(5):
            y=340-(i*73)%188
            d.rectangle((x+20+82*i,y,x+93+82*i,553),"#639cb4")
            for j in range(y+20,534,40):
                d.rectangle((x+33+82*i,j,x+75+82*i,j+14),"#b4dbdb")
        d.rectangle((x+218,115,x+231,554),INK)
        d.rectangle((x,316,x+448,331),INK)
    for x in (56,662):
        d.rounded_rectangle((x-40,690,x+40,802),16,"#aa6245")
        for dx in (-50,-24,0,24,50):
            d.ellipse((x+dx-19,560+abs(dx),x+dx+19,720),TEAL)
    return img


def cast(view):
    host = dict(character_id="host",pose="standing",facing="right",position="center")
    boss = dict(character_id="boss",pose="standing",facing="left",position="center")
    if view == "pair":
        return [dict(host,position="left",expression="suspicious"),dict(boss,position="right")]
    if view == "boss":
        return [dict(boss,expression="smug")]
    return [dict(host,expression={"look":"suspicious","reply":"sweating"}.get(view,"neutral"))]


def direct(project, folder):
    """Create editable shots in the standard local project. Preserve already edited scenes."""
    from hashlib import sha256
    from io import BytesIO
    import tempfile

    scenes = project["scenes"]
    if not scenes or any(s.get("shots") for s in scenes):
        return
    project["stickman_cast"].append({"id":"boss","character_archetype":"boss_suit"})
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    images = {}
    lines = [s["narration"] for s in scenes]
    for scene, views in zip(scenes, plan(lines)):
        scene.update(subtitle_y_ratio=.775, auto_foley_sfx=False, macro_spotlight=False)
        if scene["subtitle_text"] == scene["narration"]:
            scene["subtitle_text"] = re.sub(r"(?<=[,.!?])\s+", " | ", scene["narration"])
        for view, phrase in views:
            if view in ("phone", "calendar", "clock"):
                scene["sfx_cues"] = [cue(folder.parent, view, phrase)]
        shots = []
        for view, phrase in views:
            line = scene["narration"]
            key = (view, line if view in ("hook","phone") else "")
            if key not in images:
                if view == "hook":
                    img = cover(line)
                elif view in ("clock","math","phone","calendar","people"):
                    img = card(view,line)
                else:
                    img = office(view)
                buf = BytesIO()
                img.save(buf,format="PNG")
                payload = buf.getvalue()
                name = "office_" + sha256(payload).hexdigest()[:20]+".png"
                if not (folder/name).exists():
                    with tempfile.NamedTemporaryFile(dir=folder,delete=False) as tmp:
                        tmp.write(payload)
                    Path(tmp.name).replace(folder/name)
                images[key] = name
            shot = dict(id=view,image=images[key],motion="slow_zoom_in")
            if phrase:
                shot["cut_before"] = {"phrase":phrase}
            if view in ("hook","calendar","people","phone","math","clock"):
                shot.update(shot_type="macro_object_only",motion={"hook":"punch_in","people":"zoom_out","math":"slow_zoom_in"}.get(view,"zoom_in"))
            else:
                shot.update(layered=True,stickman_overlay=cast(view),motion="static",
                            shot_type="wide_world" if view in ("pair","wide") else "medium_scene")
                if view in ("look","reply","boss"):
                    shot.update(acting={"from":"neutral","at":.35},view_id="side" if view=="look" else "front")
                    if view=="reply":
                        shot.update(shot_type="medium_scene",motion="slow_zoom_in")
                        shot["stickman_overlay"][0].update(scale=1.05,y_anchor=.62)
                if view == "boss":
                    shot["motion"] = "zoom_in"
                if view in ("look","pair"):
                    scene["action_tracks"] = [dict(actor="host",action="check_watch" if view=="look" else "shrug",
                                                   start=0,end=.76)]
            shots.append(shot)
        scene["shots"] = validate_shots(shots)
        scene["motion"] = shots[0]["motion"]
    # Keep the first render and subsequent shot edits on the same voice-cache keys.
    from localization import ensure_localizations
    ensure_localizations(project)


def cue(root, view, phrase):
    import math
    import struct
    import wave

    # Short percussive notification, synthesized locally.
    frequency = {"phone":880,"calendar":660,"clock":440}[view]
    name = f"office_tap_{frequency}.wav"
    folder = root / "audio"
    folder.mkdir(exist_ok=True)
    path = folder/name
    if not path.exists():
        with wave.open(str(path), "wb") as audio:
            audio.setparams((1,2,24000,0,"NONE",""))
            audio.writeframes(b"".join(struct.pack("<h",round(16000*math.sin(math.tau*frequency*i/24000)
                                                   *math.exp(-i/850))) for i in range(3600)))
    return {"type":"beat" if phrase else "entry","anchor_word":phrase,"sfx":name}
