from pathlib import Path
import tempfile

import soundfile as sf
from fastapi import APIRouter, HTTPException, Body
from fastapi.responses import Response
from pydantic import BaseModel, Field

import personal_voice as personal
from voice_director import LOCK, VOICES, STYLES, Profile, plan, render, HZ

router = APIRouter(prefix="/api/voice")
CACHE = Path(tempfile.gettempdir()) / "tuanmeo-voice"

class Reading(BaseModel):
    text: str = Field(min_length=1, max_length=12000)
    profile: Profile
    scene: str = Field(default="", max_length=80)

@router.get("")
def catalog():
    refs = personal.references()
    return {"voices": VOICES if "Kể chuyện" in refs else VOICES[1:], "styles": list(STYLES),
            "references": refs, "options": personal.STYLES}

@router.post("/reference")
def add_reference(style: str, data: bytes = Body(media_type="application/octet-stream")):
    import io
    if len(data)>16_000_000:
        raise HTTPException(413,"Tệp vượt quá 16 MB")
    try:
        with LOCK:
            personal.enroll(io.BytesIO(data),style)
    except (ValueError, sf.LibsndfileError) as error:
        raise HTTPException(422,"Kiểm tra file WAV hoặc MP3 và độ dài 3–60 giây") from error
    return catalog()

@router.post("/audit")
def audit(body: Reading):
    try:
        samples = render(CACHE, analyze(body), body.profile)
        with LOCK:
            return personal.audit(samples,HZ,body.text)
    except (ImportError, FileNotFoundError, RuntimeError, ValueError) as error:
        raise HTTPException(422,"Kiểm tra mẫu giọng và bộ nhận dạng tiếng Việt trên máy") from error

@router.post("/plan")
def analyze(body: Reading):
    return plan(body.text, body.profile, body.scene)

@router.post("/listen")
def listen(body: Reading, mp3: bool = False):
    import io
    try:
        rows = analyze(body)
        samples = render(CACHE, rows, body.profile)
        stream = io.BytesIO()
        sf.write(stream, samples, HZ, format="MP3" if mp3 else "WAV")
        return Response(stream.getvalue(), media_type="audio/mpeg" if mp3 else "audio/wav")
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except Exception as error:
        raise HTTPException(503, "Kiểm tra VieNeu và FFmpeg trên máy.") from error

