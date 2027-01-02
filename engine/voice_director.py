"""Local Vietnamese narration. Directives live outside the subtitle text."""
import os
import re
import tempfile
import threading
from pathlib import Path

import numpy as np
import soundfile as sf
from pydantic import BaseModel, Field, model_validator

from render_short import fingerprint, synthesize_vieneu

import personal_voice as personal

VOICES = (personal.NAME, "Thiện Minh", "Thanh Bình", "Hải Đăng")
STYLES = {
    "Bình thường": (100, 180, 0),
    "Tò mò": (96, 300, .5),
    "Bí ẩn": (92, 450, -1),
    "Suy nghĩ": (90, 550, -.7),
    "Vui vẻ": (105, 150, .7),
    "Hài hước": (103, 350, .4),
    "Mỉa mai": (96, 300, .3),
    "Lo lắng": (106, 160, .6),
    "Hoảng loạn": (112, 120, 1),
    "Buồn": (88, 600, -1.2),
    "Nghiêm túc": (95, 300, -.3),
    "Cao trào": (108, 400, 1),
}
RULES = {
    "Buồn": r"qua đời|mất đi|đau buồn|tang lễ|khóc|vĩnh biệt|tin dữ|đau lòng",
    "Hoảng loạn": r"chạy mau|cứu tôi|cháy rồi|chạy đi|la hét|hoảng loạn",
    "Suy nghĩ": r"tự hỏi|suy nghĩ|ngẫm|băn khoăn|phân vân|hay là|lẽ nào",
    "Mỉa mai": r"hay thật|tuyệt vời quá|đúng là thiên tài|thông minh quá",
    "Hài hước": r"bật cười|cười ngất|hài hước|buồn cười|nghỉ làm",
    "Lo lắng": r"lo lắng|lo sợ|bất an|cạn kiệt|mất sóng|đừng xuống|hết nước|không còn|rung lên",
    "Bí ẩn": r"bí mật|bí ẩn|bóng tối|đêm hôm|im lặng|tắt lịm|dấu vết|tiếng động",
    "Cao trào": r"đột ngột|bất ngờ|ngay lúc đó|đúng lúc|hóa ra|bỗng nhiên|ngay lập tức",
    "Nghiêm túc": r"bản án|sử chép|sử sách|ghi lại|theo sử|chứng cứ|cần lưu ý",
    "Vui vẻ": r"vui mừng|hạnh phúc|may quá|mỉm cười|vui vẻ|tươi cười",
}
LOCK = threading.Lock()
HZ = 44100

class Direction(BaseModel):
    emotion: str = ""
    speed: int | None = Field(default=None, ge=80, le=120)
    pause: int | None = Field(default=None, ge=0, le=800)
    emphasis: str = Field(default="", max_length=90)
    before: int = Field(default=0, ge=0, le=600)
    cue: str = ""

    @model_validator(mode="after")
    def validate_choices(self):
        if self.emotion and self.emotion not in STYLES or self.cue not in ("", "cười", "thở dài"):
            raise ValueError("Chỉ dẫn giọng chưa hợp lệ")
        return self

class Profile(BaseModel):
    voice: str = "Thiện Minh"
    style: str = "Kể chuyện"
    names: dict[str, str] = Field(default_factory=dict, max_length=80)
    expression: int = Field(default=100, ge=0, le=150)
    reference: str = ""
    edits: dict[str, Direction] = Field(default_factory=dict, max_length=1500)

    @model_validator(mode="after")
    def choices(self):
        if self.reference and self.reference not in personal.STYLES:
            raise ValueError("Chọn mẫu giọng phù hợp")
        if self.voice not in VOICES or self.style not in ("Kể chuyện", "Điện ảnh", "Hài hước", "Sinh tồn"):
            raise ValueError("Chọn giọng và phong cách có sẵn")
        if any(not a.strip() or not b.strip() or max(len(a),len(b)) > 80 for a,b in self.names.items()):
            raise ValueError("Kiểm tra từ điển phát âm")
        return self

def emotion(line):
    for label, pattern in RULES.items():
        if re.search(r"\b(?:" + pattern + r")\b", line, re.I):
            return label
    if line.endswith("?"):
        return "Tò mò"
    return "Vui vẻ" if line.endswith("!") else "Bình thường"

def plan(text, profile, scene=""):
    sentences = re.split(r"(?<=[.!?…])\s+|\n+", text.strip())
    out = []
    for n, line in enumerate(sentences):
        if not line.strip():
            continue
        edit = profile.edits.get(f"{scene}:{n}", Direction())
        mood = edit.emotion or emotion(line)
        speed, pause, gain = STYLES[mood]
        if profile.style == "Điện ảnh":
            speed -= 2
            pause += 60
        elif profile.style == "Sinh tồn" and mood in ("Lo lắng","Cao trào"):
            speed += 2
        elif profile.style == "Hài hước" and mood == "Hài hước":
            pause += 100
        if profile.voice == personal.NAME:
            if not edit.emotion and re.search(r"\b(giữ kín|phục kích|bí mật|ẩn dưới|không hề hay biết)\b",line,re.I):
                mood = "Bí ẩn"
            elif not edit.emotion and re.search(r"\b(chiến thuyền|xung trận|đại thắng|phản công)\b",line,re.I):
                mood = "Cao trào"
            speed, pause, gain = STYLES[mood]
            strength = profile.expression/100
            speed = round(100+(speed-100)*strength)
            pause = round(180+(pause-180)*strength)
            gain *= strength
            if profile.style == "Điện ảnh":
                pause += 35
            if line.endswith("?") and not edit.emotion:
                pause = max(pause,350)
        out.append(dict(text=line, emotion=mood, speed=edit.speed or speed,
                        pause=edit.pause if edit.pause is not None else pause, gain=gain,
                        emphasis=edit.emphasis.strip(), before=edit.before, cue=edit.cue))
    return out

def spoken(text, names):
    if re.search(r"\[(?:cười|thở dài|hắng giọng)\]", text, re.I):
        raise ValueError("Chọn hiệu ứng bên ngoài lời kể")
    if names:
        keys = sorted(names, key=len, reverse=True)
        text = re.sub(r"(?<!\w)(?:"+"|".join(map(re.escape,keys))+r")(?!\w)",lambda m:names[m[0]],text)
    return text

def voice_key(profile):
    if profile.voice == personal.NAME:
        return [profile.voice,personal.revision(),profile.reference,profile.expression]
    return profile.voice

def raw(cache, text, voice, reference=""):
    cache.mkdir(parents=True,exist_ok=True)
    custom = voice == personal.NAME
    key = [voice,text,reference,personal.revision(),"clone-v1"] if custom else ["vieneu-3.9",voice,text]
    path = cache / (fingerprint(key)+(".wav" if custom else ".mp3"))
    with LOCK:
        for attempt in range(2):
            if not path.exists():
                os.environ["HF_HUB_OFFLINE"] = "1"
                with tempfile.TemporaryDirectory(dir=cache) as folder:
                    tmp = Path(folder)/"line.mp3"
                    if custom:
                        from render_short import _get_vieneu_tts
                        from localization import apply_tts_phonetics
                        engine = _get_vieneu_tts()
                        ref = personal.reference(reference)
                        audio = engine.infer(text=apply_tts_phonetics(text),voice=ref,temperature=.55)
                        tmp = tmp.with_suffix(".wav")
                        import soxr
                        sf.write(tmp,soxr.resample(audio,engine.sample_rate,HZ),HZ)
                    else:
                        synthesize_vieneu(text,"vieneu:"+voice,"+0%",tmp)
                    tmp.replace(path)
            try:
                a,hz = sf.read(path,dtype="float32",always_2d=True)
                a = a.mean(axis=1)
                audible = np.flatnonzero(abs(a)>.006)
                if hz==HZ and len(audible)>1000 and np.isfinite(a).all() and len(a)<HZ*90:
                    return a[max(0,audible[0]-1764):audible[-1]+2205]
            except sf.LibsndfileError:
                pass
            path.unlink(missing_ok=True)
    raise ValueError("Đoạn đọc bị lỗi. Hãy thử câu ngắn hơn.")

def stretch(a, speed):
    if abs(speed-1)<.005:
        return a
    import subprocess
    from render_short import find_binary
    data = subprocess.run([find_binary("ffmpeg"),"-loglevel","error","-f","f32le","-ar",str(HZ),
                           "-i","pipe:0","-af",f"atempo={speed:.6f}","-f","f32le","pipe:1"],
                          input=a.astype("<f4").tobytes(),stdout=subprocess.PIPE,check=True).stdout
    return np.frombuffer(data,dtype="<f4").copy()

def silence(ms):
    return np.zeros(round(HZ*ms/1000),dtype="float32")

def render(cache, rows, profile, tail=True):
    pieces = []
    for i,row in enumerate(rows):
        line = row["text"]
        mark = row["emphasis"]
        match = re.search(r"(?<!\w)"+re.escape(mark)+r"(?!\w)",line,re.I) if mark else None
        if mark and not match:
            raise ValueError("Từ cần nhấn phải có trong câu")
        # shortcut: isolate a selected phrase only for explicit emphasis, until word alignment is reliable.
        parts = [line] if not match else [line[:match.start()],match[0],line[match.end():]]
        for j,part in enumerate(parts):
            if not part.strip():
                continue
            text = spoken(part.strip(),profile.names)
            if row["cue"] and not any(p.strip() for p in parts[:j]):
                text = "["+row["cue"]+"] "+text
            emphasized = match and j==1
            if emphasized:
                pieces.append(silence(row["before"]))
            if profile.voice == personal.NAME:
                style = profile.reference or {"Bí ẩn":"Bí ẩn","Cao trào":"Hào hùng",
                    "Buồn":"Buồn","Hài hước":"Hài hước","Suy nghĩ":"Suy nghĩ"}.get(row["emotion"],"Kể chuyện")
                a = raw(cache,text,profile.voice,style)
            else:
                a = raw(cache,text,profile.voice)
            a = stretch(a,row["speed"]/100*(.96 if emphasized else 1))
            rms = np.sqrt(np.mean(a*a))
            gain = row["gain"] + (1.8 if emphasized else 0)
            a *= min(.95/np.max(abs(a)),.11/rms*10**(gain/20))
            pieces.append(a)
        if tail or i+1<len(rows):
            pieces.append(silence(row["pause"]))
    if not pieces:
        raise ValueError("Nhập lời kể")
    return np.concatenate(pieces)

