"""Reference shots and local style library."""
import json
import re
import subprocess
import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from director_lab import analyze_reference, profile, preview_cameras

router = APIRouter(prefix="/api/director")


class Preview(BaseModel):
    stage3d: dict
    narration: str = Field(max_length=350)


@router.post("/preview")
def preview(body: Preview):
    from stage_qa import validate_scene
    try:
        validate_scene(body.stage3d)
        return preview_cameras(body.stage3d,body.narration)
    except (ValueError,TypeError,KeyError) as exc:
        raise HTTPException(422,"Cảnh 3D chưa hợp lệ.") from exc


def library(request):
    with request.app.state.db._connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS director_refs(id TEXT PRIMARY KEY,name TEXT,data TEXT)")
        return [json.loads(row[0]) for row in db.execute("SELECT data FROM director_refs ORDER BY rowid DESC")]


@router.get("/references")
def references(request: Request):
    return library(request)


@router.post("/references")
def upload(request: Request, file: UploadFile):
    name = Path(file.filename or "").name
    if Path(name).suffix.lower() not in {".mp4",".mov",".webm"}:
        raise HTTPException(422,"Chọn MP4, MOV hoặc WebM.")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "input"
        with path.open("wb") as out:
            while chunk := file.file.read(1024*1024):
                if out.tell()+len(chunk)>150*1024*1024:
                    raise HTTPException(413,"Tối đa 150 MB.")
                out.write(chunk)
        try:
            return analyze_reference(request.app.state.db,path,request.app.state.paths.library_dir/"director",name)
        except (ValueError,KeyError,subprocess.SubprocessError) as exc:
            raise HTTPException(422,"Không đọc được video. Cần video tối đa 180 giây, 4K.") from exc


class Annotation(BaseModel):
    camera: str = Field(default="",max_length=40)
    character: str = Field(default="",max_length=120)
    prop: str = Field(default="",max_length=120)
    setting: str = Field(default="",max_length=120)
    action: str = Field(default="",max_length=120)
    caption: str = Field(default="",max_length=240)
    note: str = Field(default="",max_length=300)


@router.put("/references/{key}/{index}")
def annotate(key: str, index: int, body: Annotation, request: Request):
    with request.app.state.db._connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT data FROM director_refs WHERE id=?",(key,)).fetchone()
        if not row:
            raise HTTPException(404,"Chưa có video.")
        data = json.loads(row[0])
        if not 0<=index<len(data["shots"]):
            raise HTTPException(404,"Không có shot.")
        data["shots"][index].update(body.model_dump())
        data["profile"] = profile(data)
        db.execute("UPDATE director_refs SET data=? WHERE id=?",(json.dumps(data),key))
        db.commit()
        return data


@router.get("/frames/{key}/{index}/{pos}")
def frame(key: str, index: int, pos: int, request: Request):
    if not re.fullmatch(r"[0-9a-f]{64}-4(?:cv)?",key) or pos not in range(3) or index<0:
        raise HTTPException(404)
    path = request.app.state.paths.library_dir/"director"/key/f"{index}-{pos}.jpg"
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path)
